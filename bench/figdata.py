"""Data shaping for the figures: summary rows and static/render JSON in, plain values, tables and alt text out.

Rendering lives in figures.py; everything here is pure so it can be tested without matplotlib.
"""

import statistics

from .render import RENDER_SERVICES
from .variants import VARIANTS, get_variant

MIB = 1024 * 1024
WORKLOAD_ORDER = ["home", "calculate", "decode", "people"]
SERVICE_LABELS = {name: s.label for name, s in RENDER_SERVICES.items()}


# Presentation order only: the two compiled ports sit next to each other. The run plan keeps the order of
# variants.VARIANTS, so recorded experiments are not reordered. A variant not listed here follows, in VARIANTS order.
PRESENTATION_ORDER = ["rust", "go", "php-fpm-deployed", "php-fpm-tuned", "php-octane-frankenphp"]


def variant_order() -> list[str]:
    """Variants in figure and table order."""
    return [v for v in PRESENTATION_ORDER if v in VARIANTS] + [v for v in VARIANTS if v not in PRESENTATION_ORDER]


def label(variant: str) -> str:
    v = get_variant(variant)
    return v.label or v.name


def _wl_key(w):
    return WORKLOAD_ORDER.index(w) if w in WORKLOAD_ORDER else len(WORKLOAD_ORDER)


def fmt_rate(x: float) -> str:
    return f"{x:,.0f}" if x >= 100 else f"{x:.1f}"


def fmt_ms(ms: float) -> str:
    if ms >= 100:
        return f"{ms:,.0f}"
    return f"{ms:.1f}" if ms >= 1 else f"{ms:.2f}"


def per_workload(rows, metric, *, profile, concurrency) -> dict:
    """workload -> variant -> metric, for one cell of (profile, concurrency); variants in fixed order."""
    out: dict = {}
    for r in rows:
        if r["profile"] == profile and r["concurrency"] == concurrency:
            out.setdefault(r["workload"], {})[r["variant"]] = r[metric]
    return {w: {v: out[w][v] for v in variant_order() if v in out[w]} for w in sorted(out, key=_wl_key)}


def scaling_series(rows, workload, *, profile, metric="rps") -> dict:
    """variant -> [(concurrency, value)] sorted by concurrency."""
    out: dict = {}
    for r in rows:
        if r["workload"] == workload and r["profile"] == profile:
            out.setdefault(r["variant"], []).append((r["concurrency"], r[metric]))
    return {v: sorted(out[v]) for v in variant_order() if v in out}


def memory_rows(rows, idle: dict, *, profile, concurrency) -> dict:
    """variant -> idle, mean and peak anonymous MiB; under-load figures are the worst workload of the cell."""
    out = {}
    for v in variant_order():
        cells = [r for r in rows if r["variant"] == v and r["profile"] == profile and r["concurrency"] == concurrency]
        if not cells or v not in idle:
            continue
        out[v] = {"idle": idle[v], "mean": max(r["anon_mean_mib"] for r in cells),
                  "peak": max(r["anon_peak_mib"] for r in cells)}
    return out


def idle_anon_mib(cold: dict, profile="cpu1") -> dict:
    by: dict = {}
    for r in cold["runs"]:
        if r["profile"] == profile:
            by.setdefault(r["variant"], []).append(r["anon_bytes"] / MIB)
    return {v: statistics.median(x) for v, x in by.items()}


def _median_by(runs, key, *, where=lambda r: True) -> dict:
    by: dict = {}
    for r in runs:
        if where(r):
            by.setdefault(r["variant"], []).append(r[key])
    return {v: statistics.median(x) for v, x in by.items()}


def costs_table(images: dict, build: dict, cold: dict) -> dict:
    """variant -> image_mb, gzip_mb, build_s, cold_cpu1_s, cold_free_s. A variant built on another's image (an overlay)
    adds the base build time to its own."""
    build_s = _median_by(build["runs"], "seconds")
    for v in VARIANTS.values():
        if v.base_variant and v.name in build_s and v.base_variant in build_s:
            build_s[v.name] += build_s[v.base_variant]
    cpu1 = _median_by(cold["runs"], "home_s", where=lambda r: r["profile"] == "cpu1")
    free = _median_by(cold["runs"], "home_s", where=lambda r: r["profile"] == "free")
    imgs = {i["variant"]: i for i in images["images"]}
    out = {}
    for v in variant_order():
        entry = {}
        if v in imgs:
            entry["image_mb"] = round(imgs[v]["size_bytes"] / 1e6, 1)
            entry["gzip_mb"] = round(imgs[v]["compressed_bytes"] / 1e6, 1)
        for k, src in (("build_s", build_s), ("cold_cpu1_s", cpu1), ("cold_free_s", free)):
            if v in src:
                entry[k] = round(src[v], 2) if k != "build_s" else round(src[v], 1)
        if entry:
            out[v] = entry
    return out


def _fmt_duration(s):
    if s is None:
        return "n/a"
    return f"{int(s // 60)} min {round(s % 60)} s" if s >= 60 else f"{s:.1f} s"


def images_table(costs: dict) -> str:
    rows = ["| Variant | Stored size | Compressed (docker save, gzip) | Clean build | Cold start, 1 CPU | Cold start, 0.1 CPU |",
            "|---|---|---|---|---|---|"]
    for v, c in costs.items():
        mb = lambda k: f"{c[k]:.1f} MB" if k in c else "n/a"
        sec = lambda k: f"{c[k]:.2f} s" if k in c else "n/a"
        rows.append(f"| {label(v)} | {mb('image_mb')} | {mb('gzip_mb')} | {_fmt_duration(c.get('build_s'))} "
                    f"| {sec('cold_cpu1_s')} | {sec('cold_free_s')} |")
    return "\n".join(rows) + "\n"


def render_tables(cold: dict | None, warm: dict | None) -> str:
    parts = []
    if cold:
        by: dict = {}
        for r in cold["records"]:
            if r["cold"]:
                by.setdefault(r["service"], []).append(r)
        rows = ["| Service | Cold samples | First byte of `/up` after spin-down (median) | `/` right after (median) |",
                "|---|---|---|---|"]
        for svc, rs in by.items():
            up = statistics.median(r["up"]["ttfb_s"] for r in rs)
            home = statistics.median(r["home"]["total_s"] for r in rs)
            rows.append(f"| {SERVICE_LABELS.get(svc, svc)} | {len(rs)} | {up:.1f} s | {home * 1000:,.0f} ms |")
        parts.append("\n".join(rows))
    if warm:
        svcs = list(warm["summary"])
        wls = sorted({w for s in warm["summary"].values() for w in s}, key=_wl_key)
        rows = ["| Workload | " + " | ".join(f"{SERVICE_LABELS.get(s, s)} median" for s in svcs) + " |",
                "|---|" + "---|" * len(svcs)]
        for w in wls:
            cells = [f"{warm['summary'][s][w]['total_s']['median'] * 1000:,.0f} ms" if w in warm["summary"][s] else "n/a" for s in svcs]
            rows.append(f"| {w} | " + " | ".join(cells) + " |")
        parts.append("\n".join(rows))
    return "\n\n".join(parts) + ("\n" if parts else "")


def provenance(records: list[dict]) -> str:
    runs = max(r["meta"]["run"] for r in records)
    window = max(r["meta"]["measured_s"] for r in records)
    return f"median of {runs} run{'s' if runs != 1 else ''}, {window} s measured window"


def alt_headline(data: dict, metric="req/s") -> str:
    parts = []
    for w, vals in data.items():
        parts.append(f"{w}: " + ", ".join(f"{label(v)} {fmt_rate(x)} req/s" for v, x in vals.items()))
    return (f"Grouped bar chart on a log scale of throughput in {metric} per workload at one CPU and 10 connections. "
            + "; ".join(parts) + ".")


def alt_scaling(series: dict, workload: str) -> str:
    parts = [f"{label(v)} " + ", ".join(f"{fmt_rate(y)} at {x}" for x, y in pts) for v, pts in series.items()]
    return (f"Line chart on a log scale of {workload} throughput in req/s against concurrency (connections), one CPU. "
            + "; ".join(parts) + ".")


def alt_latency(p50: dict, p99: dict) -> str:
    def part(d):
        return "; ".join(f"{w}: " + ", ".join(f"{label(v)} {fmt_ms(x)} ms" for v, x in vals.items()) for w, vals in d.items())
    return ("Two bar panels on a log scale of latency in milliseconds per workload at one CPU and 10 connections. "
            f"Median (p50): {part(p50)}. 99th percentile (p99): {part(p99)}.")


def alt_free(rps: dict, p99: dict) -> str:
    def part(d, f, unit):
        return "; ".join(f"{w}: " + ", ".join(f"{label(v)} {f(x)}{unit}" for v, x in vals.items()) for w, vals in d.items())
    return ("Two bar panels on a log scale for the free-tier profile (0.1 CPU, 512 MB) at 10 connections. "
            f"Throughput: {part(rps, fmt_rate, ' req/s')}. 99th percentile latency: {part(p99, fmt_ms, ' ms')}.")


def alt_memory(mem: dict) -> str:
    parts = [f"{label(v)} idle {m['idle']:.0f} MiB, mean under load {m['mean']:.0f} MiB, peak {m['peak']:.0f} MiB" for v, m in mem.items()]
    return ("Grouped bar chart of anonymous memory in MiB per variant at one CPU: idle after start, then mean and peak under "
            "10-connection load (the highest of the workloads). " + "; ".join(parts) + ".")


def alt_costs(costs: dict) -> str:
    def part(key, f):
        return ", ".join(f"{label(v)} {f(c[key])}" for v, c in costs.items() if key in c)
    return ("Three horizontal bar panels per variant. Image size: " + part("image_mb", lambda x: f"{x:.1f} MB")
            + ". Clean build time: " + part("build_s", lambda x: f"{x:.0f} s")
            + " (the tuned image includes the deployed build it sits on). Local cold start to the first page at one CPU: "
            + part("cold_cpu1_s", lambda x: f"{x:.2f} s") + ".")


RENDER_CAPTION = ("Cold start is mostly platform time: instance scheduling, image pull and boot. "
                  "Render builds the PHP service from a Dockerfile, and the Rust and Go services are pulled from GHCR. "
                  "Latencies are curl timings from one probe location over the internet (one new connection per request).")
