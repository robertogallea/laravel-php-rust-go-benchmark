"""Costs outside request handling: image size, cold start, idle memory, clean build time."""

import re

_STEP = re.compile(r"^#(\d+) (\[.*)$")
_DONE = re.compile(r"^#(\d+) DONE ([\d.]+)s$")
_CACHED = re.compile(r"^#(\d+) CACHED$")
_LINE = re.compile(r"^#(\d+) ([\d.]+) (.*)$")


def parse_build_log(log: str, app_marker: str | None = None) -> dict:
    """Step durations from `docker build --progress=plain`. With `app_marker` (a regex, see Source.app_build_marker),
    the step whose output first matches it is split there: before it, downloads and dependency build; after it,
    the app build and link. A marker that matches a step header instead (a build that prints nothing, like
    `go build`) makes that whole step the app build; what comes before it is then the sum of the steps before it
    in the same stage."""
    names, seconds, cached, compiling, header_hit = {}, {}, set(), {}, None
    order = []
    for line in log.splitlines():
        if m := _DONE.match(line):
            seconds[m[1]] = float(m[2])
        elif m := _CACHED.match(line):
            cached.add(m[1])
        elif m := _STEP.match(line):
            if m[1] not in names:  # BuildKit repeats a step's header when other output interleaves
                order.append(m[1])
            names[m[1]] = m[2]
            if app_marker and header_hit is None and re.search(app_marker, m[2]):
                header_hit = m[1]
        elif (m := _LINE.match(line)) and app_marker and re.search(app_marker, m[3]):
            compiling.setdefault(m[1], float(m[2]))
    steps = [{"name": names[i], "seconds": seconds.get(i), "cached": i in cached} for i in order]
    split = None
    for step_id, offset in compiling.items():
        total = seconds[step_id]
        split = {"before_app_crate_s": offset, "app_crate_s": round(total - offset, 3), "step_s": total}
    if split is None and header_hit in seconds:
        stage = names[header_hit].split(" ")[0]  # "[builder"
        before = sum(seconds.get(i, 0.0) for i in order[:order.index(header_hit)] if names[i].startswith(stage + " "))
        split = {"before_app_crate_s": round(before, 3), "app_crate_s": seconds[header_hit],
                 "step_s": seconds[header_hit]}
    return {"steps": steps, "split": split}


_UNITS = {"B": 1, "kB": 1000, "KB": 1000, "MB": 1000 ** 2, "GB": 1000 ** 3,
          "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3}


def parse_mem_usage(text: str) -> int:
    """`docker stats` MemUsage ("45.5MiB / 512MiB") -> bytes of the used part."""
    used = text.split("/")[0].strip()
    m = re.fullmatch(r"([\d.]+)\s*([A-Za-z]+)", used)
    return int(float(m[1]) * _UNITS[m[2]])


def parse_cgroup_anon(stat: str) -> int | None:
    """Anonymous memory (the closest cgroup v2 figure to RSS) from memory.stat."""
    for line in stat.splitlines():
        key, _, value = line.partition(" ")
        if key == "anon":
            return int(value)
    return None


def summarize(values: list[float]) -> dict:
    import statistics

    return {"median": statistics.median(values), "raw": list(values), "min": min(values), "max": max(values)}


def time_build(variant: str, lock, runner, *, clock, rep: int, app_marker: str | None = None) -> dict:
    """One build with every cache ignored, tagged `bench-timing/<variant>:<rep>` so the benchmarked images are
    untouched, and that tag removed afterwards. Wall-clock seconds around `docker build`."""
    from .runner import build_argv

    tag = f"bench-timing/{variant}:{rep}"
    start = clock()
    try:
        res = runner(build_argv(variant, lock, no_cache=True, tag=tag))
        seconds = clock() - start
        if res.returncode:
            raise RuntimeError(f"docker build failed: {res.stderr[-2000:]}")
        parsed = parse_build_log(res.stderr, app_marker)
        return {"seconds": seconds, **parsed}
    finally:
        runner(["docker", "rmi", "-f", tag])


def _image_size(runner, tag: str) -> int:
    res = runner(["docker", "image", "inspect", "-f", "{{.Size}}", tag])
    if res.returncode:
        raise RuntimeError(f"cannot inspect {tag}: {res.stderr}")
    return int(res.stdout.strip())


def measure_image(variant: str, lock, runner) -> dict:
    """Stored size (`docker image inspect`, uncompressed, all layers) and the size of `docker save | gzip`."""
    from .variants import get_variant

    tag = lock.image_tag(variant)
    size = _image_size(runner, tag)
    saved = runner(["sh", "-c", f"docker save {tag} | gzip -c | wc -c"])
    if saved.returncode:
        raise RuntimeError(f"cannot save {tag}: {saved.stderr}")
    base = get_variant(variant).base_variant
    added = size - _image_size(runner, lock.image_tag(base)) if base else None
    return {"image": tag, "size_bytes": size, "compressed_bytes": int(saved.stdout.strip()), "added_bytes": added}


def http_get_status(url: str) -> int:
    """Status of a GET with `Host: localhost` (the Rust app answers 400 to other hosts); 0 when nothing answers."""
    import urllib.request

    req = urllib.request.Request(url, headers={"Host": "localhost"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            r.read()
            return r.status
    except Exception as e:
        return getattr(e, "code", 0)


def _first_200(get, url: str, clock, start: float, timeout_s: float, pause=lambda s: None) -> float:
    while True:
        status = get(url)
        elapsed = clock() - start
        if status == 200:
            return elapsed
        if elapsed > timeout_s:
            raise TimeoutError(f"{url} did not return 200 within {timeout_s}s (last status {status})")
        pause(0.02)


def measure_cold_start(variant: str, profile: str, h, lock, *, get=http_get_status, clock=None,
                       timeout_s: float = 180, settle_s: float = 2) -> dict:
    """Start a container and time it from the `docker run` call to the first 200 on /up, then to the first 200
    on / (both measured from the same start; `/` is requested right after `/up` answers). Then sample idle
    memory after that one real request. The container is always removed."""
    import time

    from .runner import _docker_run_argv, container_name
    from .variants import get_variant

    clock = clock or time.monotonic
    v = get_variant(variant)
    name = container_name(variant, h.name_prefix)
    base = f"http://127.0.0.1:{h.host_port}"
    h.runner(["docker", "rm", "-f", name])
    try:
        start = clock()
        started = h.runner(_docker_run_argv(variant, profile, lock, h.host_port, h.name_prefix, h.cpuset))
        if started.returncode:
            raise RuntimeError(f"docker run failed: {started.stderr}")
        up = _first_200(get, base + v.health_path, clock, start, timeout_s, h.sleep)
        home = _first_200(get, base + "/", clock, start, timeout_s, h.sleep)
        h.sleep(settle_s)
        stats = h.runner(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name])
        stat = h.runner(["docker", "exec", name, "cat", "/sys/fs/cgroup/memory.stat"])
        return {"up_s": up, "home_s": home,
                "memory_bytes": parse_mem_usage(stats.stdout) if stats.returncode == 0 and stats.stdout.strip() else None,
                "anon_bytes": parse_cgroup_anon(stat.stdout) if stat.returncode == 0 else None}
    finally:
        h.runner(["docker", "rm", "-f", name])


def collect_runs(variants, profiles, reps: int, measure, *, conditions) -> list[dict]:
    """Every (variant, profile) once per repetition, repetition by repetition, so slow drift on the machine
    touches all of them alike. `measure(variant, profile, rep)` returns a dict; the conditions snapshot is
    attached to each run."""
    runs = []
    for rep in range(1, reps + 1):
        for variant in variants:
            for profile in profiles:
                runs.append({"variant": variant, "profile": profile, "rep": rep,
                             **measure(variant, profile, rep), "conditions": conditions()})
    return runs


def summarize_runs(runs: list[dict], fields: list[str]) -> list[dict]:
    groups: dict = {}
    for r in runs:
        groups.setdefault((r["variant"], r["profile"]), []).append(r)
    rows = []
    for (variant, profile), group in groups.items():
        row = {"variant": variant, "profile": profile}
        for f in fields:
            values = [r[f] for r in group if r.get(f) is not None]
            row[f] = summarize(values) if values else None
        rows.append(row)
    return rows


def _mb(n) -> str:
    return "-" if n is None else f"{n / 1e6:.1f} MB"


def _mib(cell) -> str:
    return "-" if cell is None else f"{cell['median'] / 1024 ** 2:.1f} MiB"


def _s(cell) -> str:
    return "-" if cell is None else f"{cell['median']:.2f} s"


def _minutes(cell) -> str:
    total = round(cell["median"])
    return f"{total // 60} min {total % 60} s" if total >= 60 else f"{total} s"


def render_tables(images, cold, build) -> str:
    out = ["| Variant | Stored size | gzip of docker save | Added over its base |", "|---|---|---|---|"]
    for i in images:
        out.append(f"| {i['variant']} | {_mb(i['size_bytes'])} | {_mb(i['compressed_bytes'])} | {_mb(i['added_bytes'])} |")
    out += ["", "| Variant | Profile | First 200 on /up | First 200 on / | Idle memory (docker stats) | Idle anon memory |",
            "|---|---|---|---|---|---|"]
    for c in cold:
        out.append(f"| {c['variant']} | {c['profile']} | {_s(c['up_s'])} | {_s(c['home_s'])} | "
                   f"{_mib(c['memory_bytes'])} | {_mib(c['anon_bytes'])} |")
    out += ["", "| Variant | Clean build |", "|---|---|"]
    for b in build:
        out.append(f"| {b['variant']} | {_minutes(b['seconds'])} |")
    return "\n".join(out) + "\n"
