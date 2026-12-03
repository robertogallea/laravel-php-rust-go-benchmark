import json
from datetime import datetime, timezone

from PIL import Image

from bench.cli import main
from bench.figdata import variant_order
from bench.figures import build_figures
from bench.protocol import Cell
from bench.records import build_record, write_record


def oha(rps, p50):
    return {"summary": {"requestsPerSec": rps, "sizePerRequest": 100},
            "latencyPercentiles": {"p50": p50 / 1000, "p95": p50 * 2 / 1000, "p99": p50 * 3 / 1000},
            "statusCodeDistribution": {"200": 10}, "errorDistribution": {}}


def make_results(root, dataset, with_free=True, with_render=False):
    raw = root / ("quick/raw" if dataset == "quick" else "raw")
    for i, v in enumerate(variant_order()):
        for w in ("home", "calculate"):
            cells = [("cpu1", c) for c in (1, 10, 50)] + ([("free", 10)] if with_free else [])
            for profile, c in cells:
                for run in (1, 2, 3):
                    mem = {"anon_mean_bytes": 20e6, "anon_peak_bytes": 25e6, "usage_mean_bytes": 30e6,
                           "usage_peak_bytes": 35e6, "cpu_seconds": 1}
                    rec = build_record(Cell(v, w, profile, c), run, oha(5000 / (i + 1) * (c ** 0.3), 1 + i * 5), {},
                                       measured_s=15, warmup_s=5, memory=mem, now=datetime(2026, 12, 2, tzinfo=timezone.utc))
                    write_record(raw, rec)
    static = root / "static"
    static.mkdir(parents=True)
    (static / "images.json").write_text(json.dumps({"images": [
        {"variant": v, "size_bytes": 1e8 + i * 3e7, "compressed_bytes": 4e7 + i * 1e7, "added_bytes": None} for i, v in enumerate(variant_order())]}))
    (static / "build.json").write_text(json.dumps({"runs": [{"variant": v, "seconds": 30 + 20 * i} for i, v in enumerate(variant_order())]}))
    (static / "coldstart.json").write_text(json.dumps({"runs": [
        {"variant": v, "profile": p, "up_s": 0.3, "home_s": 0.4 * (3 if p == "free" else 1), "anon_bytes": 20e6 + i * 1e7}
        for i, v in enumerate(variant_order()) for p in ("cpu1", "free") for _ in range(3)]}))
    if with_render:
        render = root / "render"
        render.mkdir()
        (render / "cold.json").write_text(json.dumps({"records": [
            {"service": s, "cold": True, "up": {"ttfb_s": 30.0, "total_s": 30.1}, "home": {"ttfb_s": 1, "total_s": 1.2}} for s in ("rust", "php")]}))
        (render / "warm.json").write_text(json.dumps({"summary": {s: {"home": {"total_s": {"n": 30, "median": 0.2, "p90": 0.3, "max": 0.4}}} for s in ("rust", "php")}}))


def test_build_figures_writes_every_figure_the_cover_alt_text_and_tables(tmp_path):
    make_results(tmp_path / "results", "quick", with_render=True)
    out = tmp_path / "figures" / "quick"
    written = build_figures("quick", results=tmp_path / "results", out=out)
    names = {p.name for p in written}
    assert {"headline.png", "latency.png", "scaling.png", "free.png", "memory.png", "costs.png", "cover.jpg",
            "tables.md", "ALT.md"} <= names
    cover = Image.open(out / "cover.jpg")
    assert cover.format == "JPEG" and cover.size == (1600, 900)
    assert Image.open(out / "headline.png").width >= 1400  # 2x
    alt = (out / "ALT.md").read_text()
    for name in ("headline", "latency", "scaling", "free", "memory", "costs", "cover"):
        assert f"## {name}" in alt
    assert "req/s" in alt
    tables = (out / "tables.md").read_text()
    assert "Render" in tables and "pulled from GHCR" in tables


def test_missing_free_profile_and_render_skip_those_figures(tmp_path):
    make_results(tmp_path / "results", "full", with_free=False)
    out = tmp_path / "f"
    names = {p.name for p in build_figures("full", results=tmp_path / "results", out=out)}
    assert "free.png" not in names and "headline.png" in names


def test_figures_command_takes_a_dataset(tmp_path):
    make_results(tmp_path / "results", "quick")
    out = tmp_path / "o"
    assert main(["figures", "--dataset", "quick", "--results", str(tmp_path / "results"), "--out", str(out)]) == 0
    assert (out / "cover.jpg").exists()


def test_five_variants_fit_the_legend_and_the_figures(tmp_path, monkeypatch):
    import matplotlib.pyplot as plt

    from bench import figures
    from bench.variants import VARIANTS, Variant

    monkeypatch.setitem(VARIANTS, "go", Variant(name="go", source="go-showcase", port=10000, label="Go (Laravel Go)"))
    names = variant_order()
    assert len(names) == 5 and len(set(figures.color(v) for v in names)) == 5
    with figures._style():
        for width, fontsize in ((12, 9), (16, 13)):
            fig = plt.figure(figsize=(width, 6), dpi=100)
            figures._variant_legend(fig, names, fontsize=fontsize)
            fig.canvas.draw()
            box = fig.legends[0].get_window_extent(fig.canvas.get_renderer())
            assert box.x0 >= 0 and box.x1 <= fig.bbox.x1, (width, box)
            plt.close(fig)
    make_results(tmp_path / "results", "quick")
    assert any(p.name == "cover.jpg" for p in figures.build_figures("quick", results=tmp_path / "results", out=tmp_path / "o"))


def test_the_cover_title_is_a_parameter(tmp_path):
    from bench import figures

    make_results(tmp_path / "results", "quick")
    rows = figures.summarize_records(figures.load_records(tmp_path / "results" / "quick" / "raw"))
    alt = figures.fig_cover(rows, tmp_path / "c.jpg", title="Title X", subtitle="Sub Y")
    assert "Title X" in alt and "Sub Y" in alt
    assert figures.COVER_TITLE == "Laravel for Rust, first look"
