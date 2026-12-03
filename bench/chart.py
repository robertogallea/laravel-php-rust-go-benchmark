"""Charts from raw run records."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .results import median_stats, parse_oha  # noqa: E402

# One colour per variant, kept stable across every figure.
# Legacy latency chart (`bench chart`): the figures use the palette in figures.py.
COLORS = {"rust": "#c2410c", "php-fpm-deployed": "#2563eb", "php-fpm-tuned": "#0891b2", "php-octane-frankenphp": "#7c3aed",
          "go": "#be185d"}


def cell_medians(records: list[dict], *, workload: str, profile: str, concurrency: int) -> dict:
    """variant -> median Stats over the runs of one cell."""
    runs: dict[str, list] = {}
    for r in records:
        m = r["meta"]
        if (m["workload"], m["profile"], m["concurrency"]) == (workload, profile, concurrency):
            runs.setdefault(m["variant"], []).append(parse_oha(r["oha"]))
    if not runs:
        raise ValueError(f"no records for workload={workload} profile={profile} concurrency={concurrency}")
    return {v: median_stats(s) for v, s in runs.items()}


def render_latency_chart(records: list[dict], out: Path, *, workload: str, profile: str, concurrency: int) -> Path:
    med = cell_medians(records, workload=workload, profile=profile, concurrency=concurrency)
    variants = sorted(med)
    labels = ["p50", "p95", "p99"]
    width = 0.8 / len(variants)
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    for i, v in enumerate(variants):
        s = med[v]
        values = [s.p50_ms, s.p95_ms, s.p99_ms]
        xs = [j + (i - (len(variants) - 1) / 2) * width for j in range(3)]
        bars = ax.bar(xs, values, width * 0.92, label=v, color=COLORS.get(v, "#666666"))
        ax.bar_label(bars, labels=[f"{x:.1f}" for x in values], fontsize=8, padding=2)
    ax.set_xticks(range(3), labels)
    ax.set_yscale("log")
    ax.set_ylabel("latency (ms, log scale)")
    ax.set_title(f"GET {workload}: latency, {profile}, {concurrency} connections (median of runs)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out
