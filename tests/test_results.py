import json
from pathlib import Path

import pytest

from bench.results import Stats, median_stats, parse_oha

FIXTURE = Path(__file__).parent / "fixtures" / "oha_sample.json"


def test_parse_oha_extracts_latency_in_milliseconds_and_throughput():
    stats = parse_oha(json.loads(FIXTURE.read_text()))
    assert stats.p50_ms == pytest.approx(15.8)
    assert stats.p95_ms == pytest.approx(30.6)
    assert stats.p99_ms == pytest.approx(38.5)
    assert stats.rps == pytest.approx(113.5)
    assert stats.bytes_per_response == 26796


def test_parse_oha_counts_non_2xx_and_errors_but_not_the_end_of_run_abort():
    stats = parse_oha(json.loads(FIXTURE.read_text()))
    assert stats.responses == 225
    assert stats.non_2xx == 5
    assert stats.errors == 1  # "aborted due to deadline" is oha stopping, not a failure
    assert stats.error_rate == pytest.approx(6 / 226)


def _stats(p50, rps=100.0):
    return Stats(p50_ms=p50, p95_ms=p50 * 2, p99_ms=p50 * 3, rps=rps, bytes_per_response=1,
                 responses=10, non_2xx=0, errors=0)


def test_median_stats_takes_the_median_of_each_metric_independently():
    out = median_stats([_stats(10, 300), _stats(30, 100), _stats(20, 200)])
    assert out.p50_ms == 20
    assert out.p95_ms == 40
    assert out.rps == 200


def test_median_of_an_even_number_of_runs_averages_the_middle_two():
    assert median_stats([_stats(10), _stats(20)]).p50_ms == 15


def test_median_of_nothing_is_an_error():
    with pytest.raises(ValueError):
        median_stats([])


def test_the_end_of_run_abort_is_counted_on_its_own():
    stats = parse_oha(json.loads(FIXTURE.read_text()))
    assert stats.aborted > 0
    assert stats.aborted + stats.errors == sum(json.loads(FIXTURE.read_text())["errorDistribution"].values())
