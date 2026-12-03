"""Light probes of the live Render services: cold start after spin-down and sequential warm latency.

Each probe is one curl process, so every request opens a fresh connection. The time fields are curl's own and
cumulative from the start of the request: dns <= connect <= tls <= ttfb <= total.
"""

import json
from dataclasses import dataclass

MARKER = "@@TIMING@@"


@dataclass(frozen=True)
class Sample:
    url: str
    at: str
    status: int
    dns_s: float
    connect_s: float
    tls_s: float
    ttfb_s: float
    total_s: float
    size: int
    cf_ray: str | None
    colo: str | None


def parse_probe(stdout: str, url: str, at: str) -> Sample:
    """Turn `curl -D - -w '\\n@@TIMING@@%{json}'` output (headers, then timing) into a Sample."""
    headers, _, timing = stdout.partition(MARKER)
    t = json.loads(timing)
    cf_ray = None
    for line in headers.splitlines():
        name, _, value = line.partition(":")
        if name.strip().lower() == "cf-ray":
            cf_ray = value.strip()
    return Sample(url=url, at=at, status=t["http_code"], dns_s=t["time_namelookup"], connect_s=t["time_connect"],
                  tls_s=t["time_appconnect"], ttfb_s=t["time_starttransfer"], total_s=t["time_total"],
                  size=t["size_download"], cf_ray=cf_ray, colo=cf_ray.rsplit("-", 1)[1] if cf_ray and "-" in cf_ray else None)


# A warm request over the internet is a fraction of a second; a service waking from spin-down needs many seconds.
COLD_THRESHOLD_S = 2.0


def is_cold(first: Sample, threshold_s: float = COLD_THRESHOLD_S) -> bool:
    return first.ttfb_s > threshold_s


def stats(values) -> dict:
    """Median, p90 (linear interpolation between ranks) and max of a list of seconds."""
    v = sorted(values)

    def at(q):
        pos = (len(v) - 1) * q
        lo = int(pos)
        hi = min(lo + 1, len(v) - 1)
        return v[lo] + (v[hi] - v[lo]) * (pos - lo)

    return {"n": len(v), "median": round(at(0.5), 6), "p90": round(at(0.9), 6), "max": v[-1]}


def cold_campaign(services: dict, probe, sleep, now, idle_s: float, target: int = 3, max_rounds: int = 8,
                  on_record=lambda record: None) -> list[dict]:
    """Probe each service after at least `idle_s` without traffic from us, interleaved, until each has `target` cold samples.

    One round = wait until every pending service has been idle `idle_s`, then time `/up` and `/` on each in turn.
    A sample is cold when its first request (`/up`) took seconds (see `is_cold`); warm ones are kept and marked.
    `probe(url)` returns a Sample; `sleep` and `now` are injected so the waiting is testable.
    """
    last_traffic = {name: now() for name in services}
    cold_count = {name: 0 for name in services}
    out = []
    for rnd in range(1, max_rounds + 1):
        pending = [n for n in services if cold_count[n] < target]
        if not pending:
            break
        wait = max(idle_s - (now() - last_traffic[n]) for n in pending)
        if wait > 0:
            sleep(wait)
        for name in pending:
            idle = now() - last_traffic[name]
            up = probe(services[name] + "/up")
            home = probe(services[name] + "/")
            last_traffic[name] = now()
            cold = is_cold(up)
            cold_count[name] += cold
            out.append({"service": name, "round": rnd, "idle_s": round(idle, 1), "cold": cold, "up": up, "home": home})
            on_record(out[-1])
    return out


def curl_argv(url: str, request, max_time_s: int = 120) -> list[str]:
    """One curl invocation: body discarded, response headers then timing JSON on stdout."""
    argv = ["curl", "-s", "-o", "/dev/null", "-D", "-", "--max-time", str(max_time_s),
            "-X", request.method if request else "GET", "-H", "Accept-Encoding: identity"]
    if request:
        for name, value in request.headers:
            argv += ["-H", f"{name}: {value}"]
        if request.body is not None:
            argv += ["--data-raw", request.body]
    return argv + ["-w", "\n" + MARKER + "%{json}", url]


def probe(url: str, request, runner, clock) -> Sample:
    """Time one request. `runner(argv, timeout=)` runs a process; `clock()` gives an ISO-8601 UTC timestamp."""
    at = clock()
    res = runner(curl_argv(url, request), timeout=150)
    if res.returncode:
        raise RuntimeError(f"curl {url} failed ({res.returncode}): {res.stderr.strip()}")
    return parse_probe(res.stdout, url=url, at=at)


def warm_run(targets: dict, probe_fn, n: int) -> list[dict]:
    """`n` rounds; each round sends every (service, workload) target once, in the order given.

    `targets` maps (service, workload) -> (url, Request or None). Order is workload-major with the services
    next to each other, so the services see the same network conditions at the same moment.
    """
    out = []
    for i in range(1, n + 1):
        for (service, workload), (url, request) in targets.items():
            out.append({"service": service, "workload": workload, "i": i, "sample": probe_fn(url, request)})
    return out


def summarize_warm(rows: list[dict]) -> dict:
    groups: dict = {}
    for r in rows:
        groups.setdefault(r["service"], {}).setdefault(r["workload"], []).append(r["sample"])
    return {svc: {wl: {"total_s": stats([s.total_s for s in ss]), "ttfb_s": stats([s.ttfb_s for s in ss]),
                       "size_min": min(s.size for s in ss), "size_max": max(s.size for s in ss),
                       "statuses": sorted({s.status for s in ss}), "colos": sorted({s.colo for s in ss if s.colo})}
                  for wl, ss in wls.items()} for svc, wls in groups.items()}


@dataclass(frozen=True)
class RenderService:
    url: str
    label: str
    variant: str  # local variant whose request shape the live app shares


# The live services probed on Render. Adding one is adding an entry here.
RENDER_SERVICES = {
    "rust": RenderService("https://laravel-codicefiscale-rs-showcase.onrender.com", "Rust", "rust"),
    "php": RenderService("https://laravel-codicefiscale-showcase.onrender.com", "PHP", "php-fpm-deployed"),
    "go": RenderService("https://laravel-codicefiscale-go-showcase.onrender.com", "Go", "go"),
}
SERVICES = {name: s.url for name, s in RENDER_SERVICES.items()}
VARIANT_OF = {name: s.variant for name, s in RENDER_SERVICES.items()}
WORKLOAD_ORDER = ("home", "calculate", "decode", "people")


def warm_targets(client_for, services=SERVICES) -> dict:
    """(service, workload) -> (url, Request or None), with the local workload definitions.

    `client_for(service)` gives the HTTP client used to prepare calculate (session, CSRF token, snapshot) from the live `/`.
    """
    from .workloads import get_workload

    targets = {}
    for name in WORKLOAD_ORDER:
        w = get_workload(name)
        for service, base in services.items():
            req = w.request(VARIANT_OF[service], client_for(service)) if w.prepare else None
            targets[(service, name)] = (base + (req.path if req else w.path_for(VARIANT_OF[service])), req)
    return targets


def render_report(directory) -> str:
    """Markdown tables from `cold.json` and `warm.json` in `directory` (whichever exist)."""
    from pathlib import Path

    d = Path(directory)
    parts = []
    if (d / "cold.json").exists():
        rows = ["| service | round | flag | idle s | /up ttfb s | /up total s | dns s | connect s | tls s | / ttfb s | / total s | colo |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in json.loads((d / "cold.json").read_text())["records"]:
            up, home = r["up"], r["home"]
            rows.append(f"| {r['service']} | {r['round']} | {'cold' if r['cold'] else 'warm'} | {r['idle_s']:.0f} | "
                        f"{up['ttfb_s']:.3f} | {up['total_s']:.3f} | {up['dns_s']:.3f} | {up['connect_s']:.3f} | {up['tls_s']:.3f} | "
                        f"{home['ttfb_s']:.3f} | {home['total_s']:.3f} | {up['colo']} |")
        parts.append("\n".join(rows))
    if (d / "warm.json").exists():
        rows = ["| service | workload | n | median s | p90 s | max s | size B | ttfb median s | ttfb p90 s | colo |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        for svc, wls in json.loads((d / "warm.json").read_text())["summary"].items():
            for wl, s in wls.items():
                t, f = s["total_s"], s["ttfb_s"]
                size = str(s["size_min"]) if s["size_min"] == s["size_max"] else f"{s['size_min']}-{s['size_max']}"
                rows.append(f"| {svc} | {wl} | {t['n']} | {t['median']:.3f} | {t['p90']:.3f} | {t['max']:.3f} | {size} | "
                            f"{f['median']:.3f} | {f['p90']:.3f} | {','.join(s['colos'])} |")
        parts.append("\n".join(rows))
    return "\n\n".join(parts)
