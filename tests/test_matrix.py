import json

from bench.matrix import is_valid_record, pending, run_matrix, run_order
from bench.protocol import Cell, Protocol, matrix
from bench.records import build_record, record_name, write_record

P = Protocol(warmup_s=30, measured_s=60, concurrencies=(1, 10), runs=2)
OHA = {"summary": {"requestsPerSec": 5.0, "sizePerRequest": 9}, "latencyPercentiles": {"p50": 0.1, "p95": 0.2, "p99": 0.3},
       "statusCodeDistribution": {"200": 3}, "errorDistribution": {}}
MEM = {"samples": 3, "anon_peak_bytes": 1, "anon_mean_bytes": 1, "usage_peak_bytes": 1, "usage_mean_bytes": 1}


def save(tmp_path, cell, run, *, warmup=30, measured=60, memory=MEM, oha=OHA):
    rec = build_record(cell, run, oha, {}, measured_s=measured, warmup_s=warmup, memory=memory, idle={})
    return write_record(tmp_path, rec)


def cells():
    return list(matrix(["rust", "php-fpm-deployed"], ["home", "people"], ["cpu1"], [1, 10]))


def test_run_order_finishes_every_cell_once_before_any_cell_gets_its_next_run():
    order = run_order(cells(), P)
    assert len(order) == 8 * 2
    assert {run for _, run in order[:8]} == {1} and {run for _, run in order[8:]} == {2}
    assert sorted(order[:8], key=str) == sorted(((c, 1) for c in cells()), key=str)


def test_run_order_puts_the_variants_of_one_workload_next_to_each_other_so_drift_hits_all_alike():
    order = run_order(cells(), P)
    first_two = order[:2]
    assert {c.variant for c, _ in first_two} == {"rust", "php-fpm-deployed"}
    assert len({(c.workload, c.profile, c.concurrency) for c, _ in first_two}) == 1


def test_a_complete_record_is_valid(tmp_path):
    cell = Cell("rust", "home", "cpu1", 1)
    assert is_valid_record(save(tmp_path, cell, 1), cell, 1, P)


def test_missing_truncated_mismatched_or_memoryless_records_are_not_valid(tmp_path):
    cell = Cell("rust", "home", "cpu1", 1)
    assert not is_valid_record(tmp_path / record_name({"variant": "rust", "workload": "home", "profile": "cpu1",
                                                      "concurrency": 1, "run": 1}), cell, 1, P)
    path = save(tmp_path, cell, 1)
    path.write_text(path.read_text()[:40])
    assert not is_valid_record(path, cell, 1, P)
    assert not is_valid_record(save(tmp_path, cell, 1, measured=15), cell, 1, P)  # a smoke-length record
    assert not is_valid_record(save(tmp_path, cell, 1, memory=None), cell, 1, P)
    assert not is_valid_record(save(tmp_path, cell, 1, oha={"summary": {}}), cell, 1, P)


def test_pending_skips_the_runs_that_already_have_a_valid_record(tmp_path):
    todo = run_order(cells(), P)
    done = todo[3]
    save(tmp_path, *[done[0], done[1]])
    left = pending(todo, tmp_path, P)
    assert len(left) == len(todo) - 1 and done not in left


def test_run_matrix_resumes_retries_once_and_reports_what_still_fails(tmp_path):
    todo = run_order(cells(), P)
    ran, attempts = [], {}

    def run_one(cell, run):
        attempts[(cell, run)] = attempts.get((cell, run), 0) + 1
        if cell == todo[0][0] and run == 1:
            raise RuntimeError("always broken")
        if cell == todo[1][0] and run == 1 and attempts[(cell, run)] == 1:
            raise RuntimeError("flaky")
        ran.append((cell, run))
        save(tmp_path, cell, run)

    failures = run_matrix(todo, tmp_path, P, run_one, log=lambda m: None)
    assert [(c, r) for c, r, _ in failures] == [todo[0]]
    assert todo[1] in ran and attempts[todo[1]] == 2 and attempts[todo[0]] == 2
    assert len(ran) == len(todo) - 1

    # a second invocation only does the work that is left
    ran.clear()
    run_matrix(todo, tmp_path, P, run_one, log=lambda m: None)
    assert ran == []  # the one failing cell still fails, nothing else is repeated
    assert attempts[todo[2]] == 1


def test_the_full_protocol_is_the_default_and_quick_is_its_own_named_protocol():
    from bench.protocol import PROTOCOL, QUICK

    assert PROTOCOL.name == "full" and (PROTOCOL.warmup_s, PROTOCOL.measured_s, PROTOCOL.runs) == (30, 60, 3)
    assert QUICK.name == "quick" and (QUICK.warmup_s, QUICK.measured_s, QUICK.runs) == (10, 15, 3)


def test_quick_groups_cover_cpu1_at_three_concurrencies_and_free_at_ten_with_variants_adjacent():
    from bench.matrix import quick_groups

    groups = quick_groups(["rust", "php-fpm-deployed"], ["home", "people"])
    assert len(groups) == 2 * 2 * 2
    by_profile = {(g.profile, g.concurrencies) for g in groups}
    assert by_profile == {("cpu1", (1, 10, 50)), ("free", (10,))}
    assert [g.profile for g in groups] == ["cpu1"] * 4 + ["free"] * 4
    assert [g.variant for g in groups[:2]] == ["rust", "php-fpm-deployed"] and groups[0].workload == groups[1].workload


def test_a_full_run_record_is_not_valid_for_the_quick_protocol_and_the_other_way_round(tmp_path):
    from bench.protocol import QUICK

    cell = Cell("rust", "home", "cpu1", 1)
    quick = Protocol(name="quick", warmup_s=30, measured_s=60, concurrencies=(1,), runs=3)  # same durations, other name
    path = save(tmp_path, cell, 1)  # a record without a protocol field is a full-protocol record
    assert is_valid_record(path, cell, 1, Protocol(warmup_s=30, measured_s=60))
    assert not is_valid_record(path, cell, 1, quick)
