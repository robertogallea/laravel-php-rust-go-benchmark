"""Data shaping for the figures: summary rows and static/render JSON in, plain values, tables and alt text out.

Rendering lives in figures.py; everything here is pure so it can be tested without matplotlib.
"""

import statistics

from . import lang as L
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


def label(variant: str, lang: str = "en") -> str:
    v = get_variant(variant)
    return L.VARIANT_LABELS.get(L.check(lang), {}).get(variant) or v.label or v.name


def _wl_key(w):
    return WORKLOAD_ORDER.index(w) if w in WORKLOAD_ORDER else len(WORKLOAD_ORDER)


def fmt_rate(x: float, lang: str = "en") -> str:
    return L.number(f"{x:,.0f}" if x >= 100 else f"{x:.1f}", lang)


def fmt_ms(ms: float, lang: str = "en") -> str:
    if ms >= 100:
        return L.number(f"{ms:,.0f}", lang)
    return L.number(f"{ms:.1f}" if ms >= 1 else f"{ms:.2f}", lang)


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


def _fmt_duration(s, lang="en"):
    if s is None:
        return "n/a"
    return L.t(lang, "minutes", m=int(s // 60), s=round(s % 60)) if s >= 60 else L.number(f"{s:.1f} s", lang)


def images_table(costs: dict, lang: str = "en") -> str:
    rows = ["| " + " | ".join(L.TEXT[L.check(lang)]["images_header"]) + " |", "|---|---|---|---|---|---|"]
    for v, c in costs.items():
        mb = lambda k: L.number(f"{c[k]:.1f} MB", lang) if k in c else "n/a"
        sec = lambda k: L.number(f"{c[k]:.2f} s", lang) if k in c else "n/a"
        rows.append(f"| {label(v, lang)} | {mb('image_mb')} | {mb('gzip_mb')} | {_fmt_duration(c.get('build_s'), lang)} "
                    f"| {sec('cold_cpu1_s')} | {sec('cold_free_s')} |")
    return "\n".join(rows) + "\n"


def render_tables(cold: dict | None, warm: dict | None, lang: str = "en") -> str:
    parts = []
    if cold:
        by: dict = {}
        for r in cold["records"]:
            if r["cold"]:
                by.setdefault(r["service"], []).append(r)
        rows = ["| " + " | ".join(L.TEXT[L.check(lang)]["render_cold_header"]) + " |", "|---|---|---|---|"]
        for svc, rs in by.items():
            up = statistics.median(r["up"]["ttfb_s"] for r in rs)
            home = statistics.median(r["home"]["total_s"] for r in rs)
            rows.append(f"| {SERVICE_LABELS.get(svc, svc)} | {len(rs)} | {L.number(f'{up:.1f}', lang)} s | {L.number(f'{home * 1000:,.0f}', lang)} ms |")
        parts.append("\n".join(rows))
    if warm:
        svcs = list(warm["summary"])
        wls = sorted({w for s in warm["summary"].values() for w in s}, key=_wl_key)
        rows = [f"| {L.t(lang, 'render_warm_first')} | " + " | ".join(L.t(lang, "render_warm_median", service=SERVICE_LABELS.get(s, s)) for s in svcs) + " |",
                "|---|" + "---|" * len(svcs)]
        for w in wls:
            cells = [f"{L.number(format(warm['summary'][s][w]['total_s']['median'] * 1000, ',.0f'), lang)} ms" if w in warm["summary"][s] else "n/a" for s in svcs]
            rows.append(f"| {w} | " + " | ".join(cells) + " |")
        parts.append("\n".join(rows))
    return "\n\n".join(parts) + ("\n" if parts else "")


def provenance(records: list[dict], lang: str = "en") -> str:
    runs = max(r["meta"]["run"] for r in records)
    window = max(r["meta"]["measured_s"] for r in records)
    return L.t(lang, "run_one" if runs == 1 else "run_many", n=runs, w=window)


def alt_headline(data: dict, metric=None, lang: str = "en") -> str:
    unit = L.t(lang, "rate_unit")
    parts = []
    for w, vals in data.items():
        parts.append(f"{w}: " + ", ".join(f"{label(v, lang)} {fmt_rate(x, lang)} {unit}" for v, x in vals.items()))
    return L.t(lang, "alt_headline", unit=metric or unit) + "; ".join(parts) + "."


def alt_scaling(series: dict, workload: str, lang: str = "en") -> str:
    parts = [f"{label(v, lang)} " + ", ".join(L.t(lang, "alt_scaling_at", rate=fmt_rate(y, lang), conc=x) for x, y in pts)
             for v, pts in series.items()]
    return L.t(lang, "alt_scaling", workload=workload, unit=L.t(lang, "rate_unit")) + "; ".join(parts) + "."


def alt_latency(p50: dict, p99: dict, lang: str = "en") -> str:
    def part(d):
        return "; ".join(f"{w}: " + ", ".join(f"{label(v, lang)} {fmt_ms(x, lang)} ms" for v, x in vals.items()) for w, vals in d.items())
    return L.t(lang, "alt_latency", p50=part(p50), p99=part(p99))


def alt_free(rps: dict, p99: dict, lang: str = "en") -> str:
    def part(d, f, unit):
        return "; ".join(f"{w}: " + ", ".join(f"{label(v, lang)} {f(x, lang)}{unit}" for v, x in vals.items()) for w, vals in d.items())
    return L.t(lang, "alt_free", rps=part(rps, fmt_rate, " " + L.t(lang, "rate_unit")), p99=part(p99, fmt_ms, " ms"))


def alt_memory(mem: dict, lang: str = "en") -> str:
    parts = [L.t(lang, "alt_memory_part", label=label(v, lang), idle=f"{m['idle']:.0f}", mean=f"{m['mean']:.0f}", peak=f"{m['peak']:.0f}")
             for v, m in mem.items()]
    return L.TEXT[L.check(lang)]["alt_memory"] + "; ".join(parts) + "."


def alt_costs(costs: dict, lang: str = "en") -> str:
    def part(key, f):
        return ", ".join(f"{label(v, lang)} {L.number(f(c[key]), lang)}" for v, c in costs.items() if key in c)
    return L.t(lang, "alt_costs", image=part("image_mb", lambda x: f"{x:.1f} MB"), build=part("build_s", lambda x: f"{x:.0f} s"),
               cold=part("cold_cpu1_s", lambda x: f"{x:.2f} s"))


RENDER_CAPTIONS = {lang: L.TEXT[lang]["render_caption"] for lang in L.LANGS}
RENDER_CAPTION = RENDER_CAPTIONS["en"]
