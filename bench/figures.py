"""Every figure for the post, the cover and the alt texts, regenerated from raw records by `bench figures`."""

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from . import figdata as fd  # noqa: E402
from . import lang as L  # noqa: E402
from .records import load_records  # noqa: E402
from .summary import summarize_records  # noqa: E402

# Variant colours: dataviz reference palette, dark steps, validated with validate_palette.js against the card surface.
# Rust, the two FPM images and Octane keep the slots they had in the published figures (orange, blue, aqua, violet).
# Go takes the magenta hue (slot 5) re-stepped darker and more violet, #bb42a4 (OKLCH L 0.58, hue 336), because the
# palette's own magenta step #e24d8b fails once five colours are on screen: only dE 0.4 from the tuned FPM under
# deuteranopia and 14.4 from Rust in normal vision (floor 15). No documented step of any other hue works either
# (yellow, green and red all sit within CVD dE 3.5 of Rust or 11 of the tuned FPM). #bb42a4 measured against the four
# others: worst CVD dE 9.9 (tuned FPM; target 8), worst normal-vision dE 17.4 (Octane; floor 15), contrast 3.0:1 or
# better on the card; adjacent pairs in the legend order pass. Figure order is Rust, Go, FPM deployed, FPM tuned,
# Octane (figdata.PRESENTATION_ORDER); adjacent pairs measured with the validator on the card #262a31: Rust-Go CVD 21.6 /
# normal 21.9, Go-FPM deployed CVD 11.7 / normal 24.3, FPM deployed-tuned 18.3 / 19.4, FPM tuned-Octane 15.1 / 23.7, so
# no colour needed re-stepping for the reorder. The one pair that still fails the all-pairs check is
# FPM deployed vs Octane (CVD 1.4, normal 10.9), unchanged from the published figures and not adjacent in any chart, so
# the legend and the value labels carry identity there.
# `go` is reserved for the Laravel Go variant; a variant takes its colour from this table by name.
COLORS = {"rust": "#e76624", "php-fpm-deployed": "#338ced", "php-fpm-tuned": "#00a888", "php-octane-frankenphp": "#9887ef",
          "go": "#bb42a4"}
FALLBACK_COLOR = "#8a8f98"
COVER_TEXT = {lang: (L.TEXT[lang]["cover_title"], L.TEXT[lang]["cover_subtitle"]) for lang in L.LANGS}
COVER_TITLE, COVER_SUBTITLE = COVER_TEXT["en"]
# A mid-dark neutral card, opaque, so the text and marks keep their contrast on both the light and the dark site theme.
CARD = "#262a31"
INK = "#efefef"
INK2 = "#b4b8c0"
GRID = "#3d424b"
DPI = 200


def _style():
    return plt.rc_context({
        "figure.facecolor": CARD, "axes.facecolor": CARD, "savefig.facecolor": CARD, "text.color": INK,
        "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID,
        "axes.titlecolor": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans", "font.size": 10,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
        "legend.labelcolor": INK,
    })


def _compact(x: float, lang: str = "en") -> str:
    if x >= 10000:
        text = f"{x / 1000:.0f}k"
    elif x >= 1000:
        text = f"{x / 1000:.1f}k"
    else:
        text = f"{x:.0f}" if x >= 10 else (f"{x:.1f}" if x >= 1 else f"{x:.2f}")
    return L.number(text, lang)


def color(variant: str) -> str:
    return COLORS.get(variant, FALLBACK_COLOR)


def _variant_legend(fig, variants, y=0.965, ncol=None, fontsize=9, lang="en"):
    handles = [Patch(facecolor=color(v), label=fd.label(v, lang)) for v in variants]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, y), ncol=ncol or len(handles), fontsize=fontsize,
               handlelength=1, columnspacing=1.2 if len(handles) > 4 else 1.6)


def _log_floor(values) -> float:
    """Lower limit of a log axis: the decade below half the smallest value, so the smallest bar is never a sliver."""
    return 10 ** math.floor(math.log10(min(values) / 2))


def _grouped(ax, data: dict, *, ylabel: str, log=True, label_size=7, lang="en"):
    """data: workload -> variant -> value. One cluster per workload, one bar per variant in fixed order."""
    workloads = list(data)
    width = 0.8 / len(fd.variant_order())
    for i, v in enumerate(fd.variant_order()):
        xs, ys = [], []
        for j, w in enumerate(workloads):
            if v in data[w]:
                xs.append(j + (i - (len(fd.variant_order()) - 1) / 2) * width)
                ys.append(data[w][v])
        bars = ax.bar(xs, ys, width * 0.88, color=color(v))
        ax.bar_label(bars, labels=[_compact(y, lang) for y in ys], fontsize=label_size, padding=2, color=INK)
    ax.set_xticks(range(len(workloads)), workloads)
    if log:
        ax.set_yscale("log")
        top = max(y for d in data.values() for y in d.values())
        low = min(y for d in data.values() for y in d.values())
        ax.set_ylim(bottom=_log_floor([low]), top=top * 2.2)
    ax.set_ylabel(ylabel)
    ax.grid(axis="x", visible=False)


def _footer(fig, text):
    fig.text(0.015, 0.012, text, fontsize=7.5, color=INK2, ha="left", va="bottom")


def _save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor=CARD)
    plt.close(fig)
    return path


def draw_headline(ax, data, label_size=7, lang="en"):
    _grouped(ax, data, ylabel=L.t(lang, "ylabel_rps"), label_size=label_size, lang=lang)


def fig_headline(rows, foot, out, lang="en"):
    data = fd.per_workload(rows, "rps", profile="cpu1", concurrency=10)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    draw_headline(ax, data, lang=lang)
    fig.text(0.02, 0.945, L.t(lang, "headline_title"), fontsize=13, fontweight="bold", va="center")
    _variant_legend(fig, [v for v in fd.variant_order() if any(v in d for d in data.values())], y=0.90, lang=lang)
    fig.subplots_adjust(top=0.80, bottom=0.12, left=0.1, right=0.98)
    _footer(fig, L.t(lang, "headline_foot", foot=foot))
    _save(fig, out)
    return fd.alt_headline(data, lang=lang)


def fig_latency(rows, foot, out, lang="en"):
    p50 = fd.per_workload(rows, "p50_ms", profile="cpu1", concurrency=10)
    p99 = fd.per_workload(rows, "p99_ms", profile="cpu1", concurrency=10)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    _grouped(axes[0], p50, ylabel=L.t(lang, "ylabel_latency"), label_size=6.5, lang=lang)
    axes[0].set_title(L.t(lang, "p50_title"))
    _grouped(axes[1], p99, ylabel="", label_size=6.5, lang=lang)
    axes[1].set_ylim(bottom=_log_floor([y for d in (p50, p99) for vals in d.values() for y in vals.values()]))
    axes[1].set_title(L.t(lang, "p99_title"))
    _variant_legend(fig, fd.variant_order(), y=0.99, lang=lang)
    fig.subplots_adjust(top=0.82, bottom=0.12, left=0.08, right=0.98, wspace=0.08)
    _footer(fig, L.t(lang, "latency_foot", foot=foot))
    _save(fig, out)
    return fd.alt_latency(p50, p99, lang)


def fig_scaling(rows, foot, out, profile="cpu1", lang="en"):
    workloads = list(fd.per_workload(rows, "rps", profile=profile, concurrency=10)) or ["home"]
    n = len(workloads)
    cols = 2 if n > 1 else 1
    nrows = (n + cols - 1) // cols
    fig, axes = plt.subplots(nrows, cols, figsize=(9, 3.6 * nrows + 0.6), squeeze=False)
    alts = []
    for ax, w in zip(axes.flat, workloads):
        series = fd.scaling_series(rows, w, profile=profile)
        concs = sorted({c for pts in series.values() for c, _ in pts})
        for v, pts in series.items():
            ax.plot([concs.index(c) for c, _ in pts], [y for _, y in pts], color=color(v), lw=2, marker="o", ms=8,
                    mec=CARD, mew=2)
        ax.set_xticks(range(len(concs)), [str(c) for c in concs])
        ax.set_yscale("log")
        ax.set_title(w)
        ax.grid(axis="x", visible=False)
        ax.set_xlabel(L.t(lang, "scaling_xlabel"))
        ax.set_ylabel(L.t(lang, "ylabel_rps"))
        alts.append(fd.alt_scaling(series, w, lang))
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    _variant_legend(fig, fd.variant_order(), y=0.995, lang=lang)
    fig.tight_layout(rect=(0, 0.03, 1, 0.94))
    _footer(fig, L.t(lang, "scaling_foot", foot=foot))
    _save(fig, out)
    return " ".join(alts)


def fig_free(rows, foot, out, lang="en"):
    rps = fd.per_workload(rows, "rps", profile="free", concurrency=10)
    p99 = fd.per_workload(rows, "p99_ms", profile="free", concurrency=10)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    _grouped(axes[0], rps, ylabel=L.t(lang, "ylabel_rps"), label_size=6.5, lang=lang)
    axes[0].set_title(L.t(lang, "free_rps_title"))
    _grouped(axes[1], p99, ylabel=L.t(lang, "ylabel_p99"), label_size=6.5, lang=lang)
    axes[1].set_title(L.t(lang, "free_p99_title"))
    _variant_legend(fig, fd.variant_order(), y=0.99, lang=lang)
    fig.subplots_adjust(top=0.82, bottom=0.12, left=0.08, right=0.98, wspace=0.22)
    _footer(fig, L.t(lang, "free_foot", foot=foot))
    _save(fig, out)
    return fd.alt_free(rps, p99, lang)


def fig_memory(mem, foot, out, lang="en"):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    variants = [v for v in fd.variant_order() if v in mem]
    alphas = {"idle": 0.4, "mean": 0.75, "peak": 1.0}
    width = 0.8 / 3
    for j, v in enumerate(variants):
        for k, key in enumerate(("idle", "mean", "peak")):
            x = j + (k - 1) * width
            bar = ax.bar(x, mem[v][key], width * 0.88, color=color(v), alpha=alphas[key])
            ax.bar_label(bar, labels=[f"{mem[v][key]:.0f}"], fontsize=8, padding=2, color=INK)
    ax.set_xticks(range(len(variants)), [L.tick_label(fd.label(v, lang), lang) for v in variants], fontsize=8.5)
    ax.set_ylabel(L.t(lang, "ylabel_memory"))
    fig.text(0.02, 0.945, L.t(lang, "memory_title"), fontsize=13, fontweight="bold", va="center")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Patch(facecolor=INK2, alpha=alphas[k], label=l) for k, l in
                       (("idle", L.t(lang, "memory_idle")), ("mean", L.t(lang, "memory_mean")), ("peak", L.t(lang, "memory_peak")))],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=9)
    fig.subplots_adjust(top=0.82, bottom=0.14, left=0.1, right=0.98)
    _footer(fig, L.t(lang, "memory_foot", foot=foot))
    _save(fig, out)
    return fd.alt_memory(mem, lang)


def fig_costs(costs, out, lang="en"):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    variants = [v for v in fd.variant_order() if v in costs]
    panels = (("image_mb", L.t(lang, "costs_image"), "{:.0f}"), ("build_s", L.t(lang, "costs_build"), "{:.0f}"),
              ("cold_cpu1_s", L.t(lang, "costs_cold"), "{:.2f}"))
    for ax, (key, title, f) in zip(axes, panels):
        vs = [v for v in variants if key in costs[v]]
        bars = ax.barh(range(len(vs)), [costs[v][key] for v in vs], color=[color(v) for v in vs], height=0.62)
        ax.bar_label(bars, labels=[L.number(f.format(costs[v][key]), lang) for v in vs], fontsize=8.5, padding=3, color=INK)
        ax.set_yticks(range(len(vs)), [fd.label(v, lang) for v in vs] if ax is axes[0] else [""] * len(vs), fontsize=8.5)
        ax.invert_yaxis()
        ax.set_title(title, fontsize=10.5)
        if lang != "en":
            ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: L.number(f"{x:g}", lang)))
        ax.grid(axis="y", visible=False)
        ax.margins(x=0.18)
    fig.subplots_adjust(left=0.17, right=0.985, top=0.88, bottom=0.14, wspace=0.12)
    _footer(fig, L.t(lang, "costs_foot"))
    _save(fig, out)
    return fd.alt_costs(costs, lang)


def fig_cover(rows, out, title=None, subtitle=None, lang="en"):
    title, subtitle = title or COVER_TEXT[lang][0], subtitle or COVER_TEXT[lang][1]
    data = fd.per_workload(rows, "rps", profile="cpu1", concurrency=10)
    with plt.rc_context({"figure.facecolor": CARD}):
        fig = plt.figure(figsize=(16, 9), dpi=100)
        fig.text(0.05, 0.9, title, fontsize=46, fontweight="bold", color=INK, va="center")
        fig.text(0.05, 0.815, subtitle, fontsize=26, color=INK2, va="center")
        ax = fig.add_axes((0.08, 0.1, 0.89, 0.55))
        draw_headline(ax, data, label_size=12, lang=lang)
        ax.tick_params(labelsize=13)
        ax.yaxis.label.set_size(12)
        _variant_legend(fig, [v for v in fd.variant_order() if any(v in d for d in data.values())], y=0.73, fontsize=13, lang=lang)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=100, facecolor=CARD, pil_kwargs={"quality": 92})
        plt.close(fig)
    return L.t(lang, "alt_cover", title=title, subtitle=subtitle) + fd.alt_headline(data, lang=lang)


def _read_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


# Where each dataset's records and static results live under the results directory. A dataset is a list of
# (raw directory, variants taken from it or None for all of them); the parts are concatenated, nothing is copied.
# full-five: the original 288-run records for everything except go (the Rust anchor re-run in full-go passed, so the
# original Rust numbers stay), default go from full-go, the statics of the five-variant session and the three-service Render probe.
DATASETS = {
    "quick": {"raw": [("quick/raw", None)], "static": "static", "render": "render"},
    "full": {"raw": [("raw", None)], "static": "static", "render": "render"},
    "full-five": {"raw": [("raw", None), ("full-go/raw", {"go"})], "static": "static-five", "render": "render-go"},
}


def load_dataset_records(results: Path, dataset: str) -> list[dict]:
    out = []
    for sub, variants in DATASETS[dataset]["raw"]:
        out += [r for r in load_records(Path(results) / sub) if variants is None or r["meta"]["variant"] in variants]
    return out


def build_figures(dataset: str, *, results: Path, out: Path, lang: str = "en") -> list[Path]:
    """Write every figure, the cover, ALT.md and tables.md into `out`. Italian outputs carry an `.it` suffix
    (headline.it.png, ALT.it.md) and sit beside the English ones, which are never touched."""
    lang = L.check(lang)
    sfx = L.suffix(lang)
    results, out = Path(results), Path(out)
    records = load_dataset_records(results, dataset)
    if not records:
        raise SystemExit(f"no raw records for dataset {dataset} in {results}")
    rows = summarize_records(records)
    provenance = fd.provenance(records, lang)
    foot = L.sentence(provenance, lang)  # as the end of a footer line
    written, alts = [], {}

    def add(name, path, alt):
        written.append(path)
        alts[name] = alt

    with _style():
        add("headline", out / f"headline{sfx}.png", fig_headline(rows, foot, out / f"headline{sfx}.png", lang))
        add("latency", out / f"latency{sfx}.png", fig_latency(rows, foot, out / f"latency{sfx}.png", lang))
        add("scaling", out / f"scaling{sfx}.png", fig_scaling(rows, foot, out / f"scaling{sfx}.png", lang=lang))
        if fd.per_workload(rows, "rps", profile="free", concurrency=10):
            add("free", out / f"free{sfx}.png", fig_free(rows, foot, out / f"free{sfx}.png", lang))
        images, build, cold = (_read_json(results / DATASETS[dataset]["static"] / f"{n}.json") for n in ("images", "build", "coldstart"))
        if cold:
            mem = fd.memory_rows(rows, fd.idle_anon_mib(cold), profile="cpu1", concurrency=10)
            if mem:
                add("memory", out / f"memory{sfx}.png", fig_memory(mem, foot, out / f"memory{sfx}.png", lang))
        tables = []
        if images and build and cold:
            costs = fd.costs_table(images, build, cold)
            add("costs", out / f"costs{sfx}.png", fig_costs(costs, out / f"costs{sfx}.png", lang))
            tables += [L.t(lang, "tables_images"), "", fd.images_table(costs, lang)]
        render = fd.render_tables(_read_json(results / DATASETS[dataset]["render"] / "cold.json"), _read_json(results / DATASETS[dataset]["render"] / "warm.json"), lang)
        if render:
            tables += [L.t(lang, "tables_render"), "", fd.RENDER_CAPTIONS[lang], "", render]
        add("cover", out / f"cover{sfx}.jpg", fig_cover(rows, out / f"cover{sfx}.jpg", lang=lang))
    if tables:
        (out / f"tables{sfx}.md").write_text("\n".join(tables))
        written.append(out / f"tables{sfx}.md")
    alt = [L.t(lang, "alt_title", dataset=dataset, foot=provenance), ""]
    for name, text in alts.items():
        alt += [f"## {name}", "", text, ""]
    (out / f"ALT{sfx}.md").write_text("\n".join(alt))
    written.append(out / f"ALT{sfx}.md")
    return written
