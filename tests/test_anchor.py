from bench.anchor import anchor_report, render_anchor_markdown
from bench.protocol import Cell
from bench.records import build_record


def rec(run, rps, *, variant="rust", workload="home", profile="cpu1", conc=10):
    oha = {"summary": {"requestsPerSec": rps, "sizePerRequest": 1000},
           "latencyPercentiles": {"p50": 0.01, "p95": 0.02, "p99": 0.03},
           "statusCodeDistribution": {"200": 100}, "errorDistribution": {}}
    mem = {"anon_mean_bytes": 1, "anon_peak_bytes": 1, "usage_mean_bytes": 1, "usage_peak_bytes": 1, "cpu_seconds": 1}
    return build_record(Cell(variant, workload, profile, conc), run, oha, {}, measured_s=60, warmup_s=30, memory=mem, idle={})


def runs(*rps, **kw):
    return [rec(i, v, **kw) for i, v in enumerate(rps, 1)]


def only_cell(report):
    (cell,) = report["cells"]
    return cell


def test_a_cell_within_ten_percent_passes_with_its_deviation():
    report = anchor_report(runs(100, 100, 100), runs(105, 105, 105))
    cell = only_cell(report)
    assert (cell["old_rps"], cell["new_rps"]) == (100, 105)
    assert round(cell["deviation_pct"], 6) == 5.0
    assert cell["threshold_pct"] == 10
    assert cell["verdict"] == "PASS"
    assert report["verdict"] == "PASS"


def test_a_cell_beyond_ten_percent_fails_and_fails_the_report():
    report = anchor_report(runs(100, 100, 100), runs(85, 85, 85))
    assert only_cell(report)["verdict"] == "FAIL"
    assert only_cell(report)["deviation_pct"] == -15
    assert report["verdict"] == "FAIL"


def test_a_cell_flagged_for_spread_in_the_original_gets_twenty_percent():
    old = runs(70, 100, 130)  # spread 0.6 of the median, flagged
    report = anchor_report(old, runs(85, 85, 85))
    cell = only_cell(report)
    assert cell["old_flagged"] is True
    assert cell["threshold_pct"] == 20
    assert cell["verdict"] == "PASS"


def test_only_the_anchor_variant_is_compared_and_missing_new_cells_fail():
    old = runs(100, 100, 100) + runs(5, 5, 5, variant="php-fpm-tuned") + runs(50, 50, 50, workload="people")
    new = runs(100, 100, 100) + runs(9, 9, 9, variant="go")
    report = anchor_report(old, new)
    by_workload = {c["workload"]: c for c in report["cells"]}
    assert set(by_workload) == {"home", "people"}
    assert by_workload["people"]["new_rps"] is None
    assert by_workload["people"]["verdict"] == "FAIL"
    assert report["verdict"] == "FAIL"


def test_the_markdown_lists_every_cell_and_the_verdict():
    md = render_anchor_markdown(anchor_report(runs(100, 100, 100), runs(85, 85, 85)))
    assert "| home | cpu1 | 10 | 100.0 | 85.0 | -15.0% | 10% | FAIL |" in md
    assert "Verdict: FAIL" in md
