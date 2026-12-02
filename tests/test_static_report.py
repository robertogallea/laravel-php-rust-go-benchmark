from bench.static import collect_runs, render_tables, summarize_runs


def test_runs_are_taken_rep_by_rep_across_variants_so_drift_hits_all_alike():
    order = []

    def measure(variant, profile, rep):
        order.append((variant, profile, rep))
        return {"up_s": 1.0 + rep}

    runs = collect_runs(["rust", "php"], ["free", "cpu1"], 2, measure, conditions=lambda: {"nproc": 22})
    assert order == [("rust", "free", 1), ("rust", "cpu1", 1), ("php", "free", 1), ("php", "cpu1", 1),
                     ("rust", "free", 2), ("rust", "cpu1", 2), ("php", "free", 2), ("php", "cpu1", 2)]
    assert runs[0] == {"variant": "rust", "profile": "free", "rep": 1, "up_s": 2.0, "conditions": {"nproc": 22}}


def test_summary_groups_by_variant_and_profile_with_raw_values_and_median():
    runs = [{"variant": "v", "profile": "p", "rep": r, "up_s": x} for r, x in enumerate([3.0, 1.0, 2.0], 1)]
    [row] = summarize_runs(runs, ["up_s"])
    assert row["variant"] == "v" and row["profile"] == "p"
    assert row["up_s"] == {"median": 2.0, "raw": [3.0, 1.0, 2.0], "min": 1.0, "max": 3.0}


def test_none_values_are_left_out_of_a_summary():
    runs = [{"variant": "v", "profile": None, "rep": 1, "anon_bytes": None}]
    assert summarize_runs(runs, ["anon_bytes"])[0]["anon_bytes"] is None


def test_tables_show_each_variant_with_sizes_in_mb_and_times_in_seconds():
    images = [{"image": "bench/rust:x", "variant": "rust", "size_bytes": 130_000_000, "compressed_bytes": 45_000_000,
               "added_bytes": None}]
    cold = [{"variant": "rust", "profile": "free", "up_s": {"median": 1.234}, "home_s": {"median": 2.5},
             "memory_bytes": {"median": 20 * 1024 ** 2}, "anon_bytes": {"median": 15 * 1024 ** 2}}]
    build = [{"variant": "rust", "profile": None, "seconds": {"median": 245.6}}]
    text = render_tables(images, cold, build)
    assert "| rust | 130.0 MB | 45.0 MB |" in text
    assert "| rust | free | 1.23 s | 2.50 s | 20.0 MiB | 15.0 MiB |" in text
    assert "| rust | 4 min 6 s |" in text
