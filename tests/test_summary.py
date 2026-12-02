import csv
import io

from bench.protocol import Cell
from bench.records import build_record
from bench.summary import SPREAD_FLAG, render_markdown, summarize_records, to_csv

MIB = 1024 * 1024


def rec(run, rps, p99, *, anon_mean=20, anon_peak=30, status=None, errors=None, variant="rust", conc=10):
    oha = {"summary": {"requestsPerSec": rps, "sizePerRequest": 1000},
           "latencyPercentiles": {"p50": 0.01, "p95": 0.02, "p99": p99},
           "statusCodeDistribution": status or {"200": 100}, "errorDistribution": errors or {}}
    mem = {"samples": 60, "anon_mean_bytes": anon_mean * MIB, "anon_peak_bytes": anon_peak * MIB,
           "usage_mean_bytes": 40 * MIB, "usage_peak_bytes": 50 * MIB, "cpu_seconds": 55.0, "throttled_periods": 0}
    return build_record(Cell(variant, "home", "cpu1", conc), run, oha, {}, measured_s=60, warmup_s=30, memory=mem, idle={})


def one(records):
    (row,) = summarize_records(records)
    return row


def test_a_cell_row_has_the_median_of_its_runs():
    row = one([rec(1, 100, 0.030), rec(2, 110, 0.050), rec(3, 105, 0.040)])
    assert row["runs"] == 3
    assert row["rps"] == 105
    assert row["p99_ms"] == 40
    assert row["bytes_per_response"] == 1000


def test_a_cell_row_reports_min_max_and_relative_spread_of_throughput_and_p99():
    row = one([rec(1, 100, 0.030), rec(2, 110, 0.050), rec(3, 105, 0.040)])
    assert (row["rps_min"], row["rps_max"]) == (100, 110)
    assert row["rps_spread"] == (110 - 100) / 105
    assert (row["p99_min_ms"], row["p99_max_ms"]) == (30, 50)
    assert row["p99_spread"] == (50 - 30) / 40


def test_a_cell_with_a_large_spread_is_flagged_and_a_tight_one_is_not():
    assert not one([rec(1, 100, 0.030), rec(2, 101, 0.031), rec(3, 99, 0.030)])["flag"]
    assert one([rec(1, 100, 0.030), rec(2, 50, 0.031), rec(3, 99, 0.030)])["flag"]
    assert one([rec(1, 100, 0.030), rec(2, 100, 0.100), rec(3, 100, 0.030)])["flag"]
    assert SPREAD_FLAG == 0.2


def test_memory_is_the_median_across_runs_of_each_runs_mean_and_peak():
    row = one([rec(1, 100, .03, anon_mean=20, anon_peak=30), rec(2, 100, .03, anon_mean=22, anon_peak=50),
               rec(3, 100, .03, anon_mean=21, anon_peak=40)])
    assert row["anon_mean_mib"] == 21 and row["anon_peak_mib"] == 40
    assert row["usage_peak_mib"] == 50


def test_errors_non_2xx_and_deadline_aborts_are_summed_over_runs_and_reported_apart():
    row = one([rec(1, 100, .03, status={"200": 90, "500": 2}, errors={"aborted due to deadline": 10, "connection closed": 1}),
               rec(2, 100, .03, errors={"aborted due to deadline": 10}), rec(3, 100, .03)])
    assert (row["non_2xx"], row["errors"], row["aborted"]) == (2, 1, 20)


def test_cells_are_kept_apart_and_sorted():
    rows = summarize_records([rec(1, 100, .03, variant="rust", conc=50), rec(1, 100, .03, variant="rust", conc=1),
                              rec(1, 100, .03, variant="php-fpm-tuned", conc=1)])
    assert [(r["concurrency"], r["variant"]) for r in rows] == [(1, "php-fpm-tuned"), (1, "rust"), (50, "rust")]


def test_csv_has_one_line_per_cell_and_markdown_names_the_flagged_ones():
    rows = summarize_records([rec(1, 100, .03), rec(2, 50, .03), rec(3, 100, .03)])
    parsed = list(csv.DictReader(io.StringIO(to_csv(rows))))
    assert len(parsed) == 1 and parsed[0]["variant"] == "rust" and parsed[0]["flag"] == "True"
    md = render_markdown(rows)
    assert "rust" in md and "spread" in md.lower() and "*" in md


def test_a_window_without_a_single_response_is_counted_as_stalled_and_kept_out_of_latency_medians():
    dead = rec(2, 0.07, None, status={}, errors={"aborted due to deadline": 1})
    dead["oha"]["latencyPercentiles"] = {k: None for k in ("p50", "p95", "p99")}
    row = one([rec(1, 100, 0.030), dead, rec(3, 110, 0.050)])
    assert row["stalled_runs"] == 1
    assert row["p99_ms"] == 40  # median of the two windows that have latencies
    assert row["rps_min"] == 0.07 and row["flag"]  # the dead window is still in the throughput numbers and the spread
    assert row["runs"] == 3
