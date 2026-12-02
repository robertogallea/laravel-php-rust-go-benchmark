from datetime import datetime, timezone

import pytest

from bench.chart import cell_medians, render_latency_chart
from bench.protocol import Cell
from bench.records import build_record


def rec(variant, run, p50, workload="home", profile="cpu1", c=10, non2xx=0):
    oha = {
        "summary": {"requestsPerSec": 1000 / p50, "sizePerRequest": 10},
        "latencyPercentiles": {"p50": p50 / 1000, "p95": p50 * 2 / 1000, "p99": p50 * 3 / 1000},
        "statusCodeDistribution": {"200": 100, **({"500": non2xx} if non2xx else {})},
        "errorDistribution": {},
    }
    return build_record(Cell(variant, workload, profile, c), run, oha, {}, measured_s=60, warmup_s=30,
                        now=datetime(2026, 12, 2, tzinfo=timezone.utc))


RECORDS = [rec("rust", 1, 1.0), rec("rust", 2, 3.0), rec("rust", 3, 2.0),
           rec("php-fpm-deployed", 1, 40.0), rec("php-fpm-deployed", 2, 50.0), rec("php-fpm-deployed", 3, 60.0),
           rec("rust", 1, 99.0, workload="people")]


def test_cell_medians_groups_runs_by_variant_for_one_cell():
    med = cell_medians(RECORDS, workload="home", profile="cpu1", concurrency=10)
    assert med["rust"].p50_ms == 2.0
    assert med["php-fpm-deployed"].p50_ms == 50.0
    assert med["php-fpm-deployed"].p99_ms == 150.0
    assert set(med) == {"rust", "php-fpm-deployed"}


def test_cell_medians_with_no_matching_records_is_an_error():
    with pytest.raises(ValueError, match="no records"):
        cell_medians(RECORDS, workload="decode", profile="cpu1", concurrency=10)


def test_render_latency_chart_writes_a_png(tmp_path):
    out = tmp_path / "figures" / "latency.png"
    render_latency_chart(RECORDS, out, workload="home", profile="cpu1", concurrency=10)
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert out.stat().st_size > 5000
