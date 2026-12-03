"""Drives Docker and oha for one cell of the matrix."""

import subprocess
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .memory import MemorySampler
from .protocol import PROFILES, Cell, Protocol
from .records import build_record, write_record
from .sources import BUILD_ROOT, ROOT, SECRET_PATHS, SOURCES, Lock
from .variants import get_variant
from .workloads import get_workload


# TrustHosts in the Rust app answers 400 to any Host but its APP_URL's, so every request names localhost.
HOST_HEADER = "Host: localhost"
# oha asks for compressed bodies by default; FrankenPHP's Caddy then compresses (zstd) while nginx and the Rust
# server do not. Asking for identity everywhere keeps the work and the bytes the same in every variant.
ENCODING_HEADER = "Accept-Encoding: identity"


@dataclass
class Result:
    returncode: int
    stdout: str = ""
    stderr: str = ""


def subprocess_runner(argv, timeout=None) -> Result:
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    return Result(p.returncode, p.stdout, p.stderr)


def http_probe(url: str) -> int:
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status
    except Exception as e:  # HTTPError carries a code, a refused connection is 0
        return getattr(e, "code", 0)


@dataclass
class Harness:
    runner: Callable = subprocess_runner
    probe: Callable = http_probe
    sleep: Callable = None
    oha: str = "oha"
    host_port: int = 18000
    name_prefix: str = "bench"  # container names are <prefix>-<variant>; parallel runs use their own
    provenance: dict = field(default_factory=dict)
    client_factory: Callable = None  # base url -> HTTP client, for workloads that need a session
    prepare_request: Callable = None  # (workload, variant, client) -> Request
    replay_check: Callable = None  # (client, request, times) -> times, raises when a replay fails
    replay_times: int = 50
    cpuset: str | None = None  # --cpuset-cpus for the container, e.g. "6,8"; None leaves scheduling to the kernel
    oha_cpuset: str | None = None  # taskset CPUs for oha, disjoint from `cpuset`; None leaves oha unpinned
    memory_reader: Callable = None  # container name -> callable returning one cgroup sample
    sample_interval_s: float = 1.0
    conditions: Callable = None  # () -> dict: load average and running containers at the time of a run

    def __post_init__(self):
        from .http import Client
        from .workloads import replay_check

        self.client_factory = self.client_factory or Client
        self.prepare_request = self.prepare_request or (lambda workload, variant, client: workload.request(variant, client))
        self.replay_check = self.replay_check or replay_check
        self.memory_reader = self.memory_reader or self._cgroup_reader
        if self.sleep is None:
            import time

            self.sleep = time.sleep


    def _cgroup_reader(self, name: str):
        from .memory import cgroup_reader

        res = self.runner(["docker", "inspect", "-f", "{{.Id}}", name])
        return cgroup_reader(res.stdout.strip())


def build_argv(variant_name: str, lock: Lock, build_root: Path = BUILD_ROOT, *, no_cache: bool = False,
               tag: str | None = None) -> list[str]:
    """`docker build` words. `no_cache` ignores every cached layer (and prints plain step timings); it never
    adds --pull, so base images already on the machine are reused. `tag` overrides the image tag."""
    v = get_variant(variant_name)
    if v.image_of:
        raise ValueError(f"{variant_name} has no build of its own: it runs the image of {v.image_of}")
    tag = tag or lock.image_tag(variant_name)
    argv = ["docker", "build"]
    if no_cache:
        argv += ["--no-cache", "--progress=plain"]
    for secret_id, source in v.build_secrets.items():
        argv += ["--secret", f"id={secret_id},src={SECRET_PATHS[source]}"]
    if v.overlay:
        overlay_dir = ROOT / "overlays" / v.overlay
        base = lock.image_tag(v.base_variant)
        return argv + ["-f", str(overlay_dir / "Dockerfile"), "--build-arg", f"BASE={base}",
                       "-t", tag, str(overlay_dir)]
    if v.dockerfile:
        argv += ["-f", str(ROOT / v.dockerfile)]
    for name, path in v.build_contexts.items():
        argv += ["--build-context", f"{name}={path if '://' in path else ROOT / path}"]
    return argv + ["-t", tag, str(build_root / v.source)]


def container_name(variant: str, prefix: str = "bench") -> str:
    return f"{prefix}-{variant}"


def _docker_run_argv(variant: str, profile: str, lock: Lock, host_port: int, prefix: str = "bench",
                     cpuset: str | None = None) -> list[str]:
    v = get_variant(variant)
    argv = ["docker", "run", "-d", "--name", container_name(variant, prefix), *PROFILES[profile].docker_args()]
    if cpuset:
        argv.append(f"--cpuset-cpus={cpuset}")
    argv += ["-p", f"{host_port}:{v.port}", *v.docker_args]
    for k, val in {**v.env, **v.profile_env.get(profile, {})}.items():
        argv += ["-e", f"{k}={val}"]
    return argv + [lock.image_tag(variant)]


def _oha_argv(h: Harness, url: str, seconds: int, concurrency: int, *, json_out: bool, request=None) -> list[str]:
    argv = ["taskset", "-c", h.oha_cpuset] if h.oha_cpuset else []
    argv += [h.oha, "-z", f"{seconds}s", "-c", str(concurrency), "--no-tui", "-H", HOST_HEADER, "-H", ENCODING_HEADER]
    if request is not None and request.method != "GET":
        argv += ["-m", request.method]
        for name, value in request.headers:
            argv += ["-H", f"{name}: {value}"]
        if request.body is not None:
            argv += ["-d", request.body]
    argv += ["--output-format", "json"] if json_out else ["--output-format", "quiet"]
    return argv + [url]


def wait_healthy(h: Harness, url: str, timeout_s: int) -> None:
    waited = 0
    while h.probe(url) != 200:
        if waited >= timeout_s:
            raise TimeoutError(f"{url} did not return 200 within {timeout_s}s")
        h.sleep(1)
        waited += 1


@contextmanager
def running(variant_name: str, profile: str, h: Harness, lock: Lock, *, health_timeout_s: int = 120):
    """Start the variant's container, wait for its health path, yield its base URL, always remove it."""
    variant = get_variant(variant_name)
    base = f"http://127.0.0.1:{h.host_port}"
    name = container_name(variant_name, h.name_prefix)
    h.runner(["docker", "rm", "-f", name])  # a leftover from an interrupted run
    started = h.runner(_docker_run_argv(variant_name, profile, lock, h.host_port, h.name_prefix, h.cpuset))
    if started.returncode:
        raise RuntimeError(f"docker run failed: {started.stderr}")
    try:
        wait_healthy(h, base + variant.health_path, health_timeout_s)
        yield base
    finally:
        h.runner(["docker", "rm", "-f", name])


def prepare_workload(workload_name: str, variant: str, base: str, h: Harness):
    """The fixed request for this workload on this variant. A workload that needs a session is replayed
    `h.replay_times` times first, so a request that only works once never reaches the load run."""
    workload = get_workload(workload_name)
    if not workload.prepare:
        return workload.request(variant, None)
    client = h.client_factory(base)
    request = h.prepare_request(workload, variant, client)
    h.replay_check(client, request, h.replay_times)
    return request


def _measure(cell: Cell, run: int, protocol: Protocol, h: Harness, lock: Lock, url: str, request, read, idle, out_dir: Path) -> Path:
    """One measured window against a warm container: sample memory around oha, save the record."""
    import json

    sampler = MemorySampler(read, h.sample_interval_s)
    sampler.start()
    try:
        res = h.runner(_oha_argv(h, url, protocol.measured_s, cell.concurrency, json_out=True, request=request))
    finally:
        memory = sampler.stop()
    if res.returncode:
        raise RuntimeError(f"oha run failed: {res.stderr}")
    provenance = {"sources": lock.sources_meta(), "image": lock.image_tag(cell.variant), "cpuset": h.cpuset,
                  "oha_cpuset": h.oha_cpuset, "conditions": h.conditions() if h.conditions else None,
                  "protocol": protocol.name, **h.provenance}
    record = build_record(cell, run, json.loads(res.stdout), provenance,
                          measured_s=protocol.measured_s, warmup_s=protocol.warmup_s, memory=memory, idle=idle)
    return write_record(out_dir, record)


def _idle_reading(read) -> dict:
    try:
        return read()
    except Exception as e:
        raise RuntimeError(f"cannot read container memory: {e}") from e


def run_cell(cell: Cell, run: int, protocol: Protocol, h: Harness, lock: Lock, *, out_dir: Path,
             health_timeout_s: int = 120) -> Path:
    """Start the variant's container, warm up, measure once, save the raw record, remove the container."""
    with running(cell.variant, cell.profile, h, lock, health_timeout_s=health_timeout_s) as base:
        request = prepare_workload(cell.workload, cell.variant, base, h)
        url = base + request.path
        read = h.memory_reader(container_name(cell.variant, h.name_prefix))
        idle = _idle_reading(read)
        warm = h.runner(_oha_argv(h, url, protocol.warmup_s, cell.concurrency, json_out=False, request=request))
        if warm.returncode:
            raise RuntimeError(f"oha warm-up failed: {warm.stderr}")
        return _measure(cell, run, protocol, h, lock, url, request, read, idle, out_dir)


def run_group(group, protocol: Protocol, h: Harness, lock: Lock, *, out_dir: Path, health_timeout_s: int = 120) -> list[Path]:
    """Quick protocol: one container for the group's cells, one warm-up (at the middle concurrency), then the
    measured windows interleaved c1,c10,c50,c1,... for `protocol.runs` rounds. Windows already recorded are
    skipped, and a group with nothing left starts no container."""
    from .matrix import is_valid_record, _path

    todo = [(Cell(group.variant, group.workload, group.profile, c), run)
            for run in range(1, protocol.runs + 1) for c in group.concurrencies]
    todo = [(cell, run) for cell, run in todo if not is_valid_record(_path(out_dir, cell, run), cell, run, protocol)]
    if not todo:
        return []
    saved = []
    with running(group.variant, group.profile, h, lock, health_timeout_s=health_timeout_s) as base:
        request = prepare_workload(group.workload, group.variant, base, h)
        url = base + request.path
        read = h.memory_reader(container_name(group.variant, h.name_prefix))
        idle = _idle_reading(read)
        middle = sorted(group.concurrencies)[len(group.concurrencies) // 2]
        warm = h.runner(_oha_argv(h, url, protocol.warmup_s, middle, json_out=False, request=request))
        if warm.returncode:
            raise RuntimeError(f"oha warm-up failed: {warm.stderr}")
        for cell, run in todo:
            saved.append(_measure(cell, run, protocol, h, lock, url, request, read, idle, out_dir))
    return saved
