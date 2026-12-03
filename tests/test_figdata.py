from bench.figdata import (variant_order, label, per_workload, scaling_series, memory_rows, images_table, costs_table,
                           render_tables, provenance, alt_headline, alt_scaling, fmt_rate, fmt_ms)


def row(variant, workload="home", profile="cpu1", c=10, rps=100.0, p50=1.0, p99=3.0, mean=20.0, peak=25.0):
    return {"variant": variant, "workload": workload, "profile": profile, "concurrency": c, "rps": rps,
            "p50_ms": p50, "p99_ms": p99, "anon_mean_mib": mean, "anon_peak_mib": peak, "runs": 3}


ROWS = [row("php-fpm-tuned", rps=500), row("rust", rps=4000), row("php-fpm-deployed", rps=100),
        row("php-octane-frankenphp", rps=900), row("rust", workload="calculate", rps=2000),
        row("rust", c=1, rps=800), row("rust", c=50, rps=4500), row("rust", profile="free", rps=60)]


def test_variants_have_a_fixed_order_and_human_labels():
    assert variant_order() == ["rust", "go", "php-fpm-deployed", "php-fpm-tuned", "php-octane-frankenphp"]
    assert label("go") == "Go"
    assert label("php-fpm-deployed") == "PHP-FPM (as deployed)"
    assert label("php-octane-frankenphp") == "Octane (FrankenPHP)"


def test_a_new_variant_definition_joins_the_order_and_the_tables(monkeypatch):
    from bench.variants import VARIANTS, Variant

    monkeypatch.setitem(VARIANTS, "go", Variant(name="go", source="go-showcase", port=10000, label="Go"))
    assert label("go") == "Go"
    data = per_workload([row("go", rps=3000), row("rust", rps=4000)], "rps", profile="cpu1", concurrency=10)
    assert list(data["home"]) == ["rust", "go"]
    assert "Go" in alt_headline(data)


def test_figure_order_puts_the_compiled_ports_together_without_touching_the_run_plan(monkeypatch):
    from bench.variants import VARIANTS, Variant

    run_plan = list(VARIANTS)
    assert run_plan == ["rust", "php-fpm-deployed", "php-fpm-tuned", "php-octane-frankenphp", "go"]
    monkeypatch.setitem(VARIANTS, "zig", Variant(name="zig", source="go-showcase", port=10000, label="Zig"))
    assert variant_order() == ["rust", "go", "php-fpm-deployed", "php-fpm-tuned", "php-octane-frankenphp", "zig"]


def test_per_workload_picks_one_cell_and_keeps_variant_order():
    data = per_workload(ROWS, "rps", profile="cpu1", concurrency=10)
    assert list(data) == ["home", "calculate"]
    assert list(data["home"]) == [v for v in variant_order() if v != "go"]  # ROWS holds no Go record
    assert data["home"]["rust"] == 4000
    assert data["calculate"] == {"rust": 2000}


def test_scaling_series_is_sorted_by_concurrency():
    s = scaling_series(ROWS, "home", profile="cpu1")
    assert s["rust"] == [(1, 800), (10, 4000), (50, 4500)]
    assert s["php-fpm-deployed"] == [(10, 100)]


def test_memory_rows_combine_idle_and_worst_workload_under_load():
    rows = ROWS + [row("rust", workload="calculate", mean=30, peak=41)]
    idle = {"rust": 20.1, "php-fpm-deployed": 21.4}
    m = memory_rows(rows, idle, profile="cpu1", concurrency=10)
    assert m["rust"] == {"idle": 20.1, "mean": 30, "peak": 41}
    assert m["php-fpm-deployed"]["idle"] == 21.4


STATIC_IMAGES = {"images": [{"variant": "rust", "size_bytes": 130230052, "compressed_bytes": 46136403, "added_bytes": None},
                            {"variant": "php-fpm-tuned", "size_bytes": 174081739, "compressed_bytes": 56480295, "added_bytes": 6960120}]}
STATIC_BUILD = {"runs": [{"variant": "rust", "seconds": 121.7}, {"variant": "rust", "seconds": 114.9}, {"variant": "rust", "seconds": 122.4},
                         {"variant": "php-fpm-tuned", "seconds": 2.7}, {"variant": "php-fpm-deployed", "seconds": 58.4}]}
STATIC_COLD = {"runs": [{"variant": "rust", "profile": "cpu1", "up_s": 0.26, "home_s": 0.27, "anon_bytes": 21082112},
                        {"variant": "rust", "profile": "cpu1", "up_s": 0.41, "home_s": 0.5, "anon_bytes": 21082112},
                        {"variant": "rust", "profile": "cpu1", "up_s": 0.30, "home_s": 0.31, "anon_bytes": 20000000},
                        {"variant": "rust", "profile": "free", "up_s": 1.59, "home_s": 1.69, "anon_bytes": 17300000}]}


def test_costs_table_has_medians_and_the_tuned_build_includes_its_base():
    t = costs_table(STATIC_IMAGES, STATIC_BUILD, STATIC_COLD)
    assert t["rust"]["image_mb"] == 130.2
    assert t["rust"]["build_s"] == 121.7
    assert t["rust"]["cold_cpu1_s"] == 0.31
    assert t["rust"]["cold_free_s"] == 1.69
    assert round(t["php-fpm-tuned"]["build_s"], 1) == 61.1  # deployed 58.4 + overlay 2.7


def test_images_table_is_markdown_with_a_row_per_variant():
    md = images_table(costs_table(STATIC_IMAGES, STATIC_BUILD, STATIC_COLD))
    assert md.splitlines()[0].startswith("| Variant")
    assert "| Rust | 130.2 MB |" in md


def test_fmt_helpers():
    assert fmt_rate(4530.6) == "4,531"
    assert fmt_rate(12.34) == "12.3"
    assert fmt_ms(0.55) == "0.55"
    assert fmt_ms(2205.3) == "2,205"


COLD = {"records": [
    {"service": "rust", "cold": True, "up": {"ttfb_s": 20.0, "total_s": 20.1}, "home": {"ttfb_s": 0.4, "total_s": 0.5}},
    {"service": "rust", "cold": True, "up": {"ttfb_s": 30.0, "total_s": 30.1}, "home": {"ttfb_s": 0.4, "total_s": 0.6}},
    {"service": "rust", "cold": False, "up": {"ttfb_s": 0.1, "total_s": 0.1}, "home": {"ttfb_s": 0.4, "total_s": 0.6}},
    {"service": "php", "cold": True, "up": {"ttfb_s": 50.0, "total_s": 50.1}, "home": {"ttfb_s": 2.0, "total_s": 2.5}}]}
WARM = {"summary": {"rust": {"home": {"total_s": {"n": 30, "median": 0.12, "p90": 0.2, "max": 0.4}}},
                    "php": {"home": {"total_s": {"n": 30, "median": 0.31, "p90": 0.5, "max": 0.9}}}}}


def test_render_tables_report_cold_medians_over_cold_samples_only():
    md = render_tables(COLD, WARM)
    assert "| Rust | 2 | 25.0 s |" in md
    assert "| PHP | 1 | 50.0 s |" in md
    assert "| home | 120 ms | 310 ms |" in md


def test_render_tables_say_nothing_measured_when_no_data():
    assert render_tables(None, None) == ""


def test_provenance_states_runs_and_window():
    recs = [{"meta": {"measured_s": 15, "run": 1}}, {"meta": {"measured_s": 15, "run": 3}}]
    assert provenance(recs) == "median of 3 runs, 15 s measured window"


def test_alt_text_states_the_numbers():
    data = per_workload(ROWS, "rps", profile="cpu1", concurrency=10)
    alt = alt_headline(data)
    assert "4,000 req/s" in alt and "Rust" in alt and "log scale" in alt.lower()
    s = alt_scaling(scaling_series(ROWS, "home", profile="cpu1"), "home")
    assert "800" in s and "4,500" in s
