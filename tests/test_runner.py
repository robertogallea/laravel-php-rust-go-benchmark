import json
from pathlib import Path

import pytest

from bench.protocol import Cell, Protocol
from bench.records import load_records
from bench.runner import Harness, Result, build_argv, run_cell
from bench.sources import SOURCES, Lock

LOCK = Lock(commits={"rust-showcase": "7f59eb9701d9197dd9d5339162edf2a4efb43506",
                     "php-showcase": "ba601b0af96c7372cce924b74d457bf2f547dcee"})
OHA_JSON = json.dumps({
    "summary": {"requestsPerSec": 50.0, "sizePerRequest": 100},
    "latencyPercentiles": {"p50": 0.01, "p95": 0.02, "p99": 0.03},
    "statusCodeDistribution": {"200": 10},
    "errorDistribution": {},
})
FAST = Protocol(warmup_s=1, measured_s=2, concurrencies=(10,), runs=1)


MIB = 1024 * 1024


class CountingRead:
    """A cgroup that gains 100 periods, 40 throttled periods and 8 ms of throttling per read."""

    def __init__(self):
        self.n = 0

    def __call__(self):
        self.n += 1
        return {"current": 50 * MIB, "anon": 30 * MIB, "inactive_file": 10 * MIB, "cpu_usec": 5,
                "nr_throttled": 40 * self.n, "nr_periods": 100 * self.n, "throttled_usec": 8_000 * self.n}


def FAKE_READ():
    return {"current": 50 * MIB, "anon": 30 * MIB, "inactive_file": 10 * MIB, "cpu_usec": 5, "nr_throttled": 0,
            "nr_periods": 0, "throttled_usec": 0}


class FakeRunner:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def __call__(self, argv, timeout=None):
        self.calls.append(list(argv))
        if self.fail_on and self.fail_on in argv:
            return Result(1, "", "boom")
        if "oha" in argv[:4] and "json" in argv:
            return Result(0, OHA_JSON, "")
        return Result(0, "", "")


def harness(runner, statuses=(200,)):
    seq = iter(statuses)
    return Harness(runner=runner, probe=lambda url: next(seq, statuses[-1]), sleep=lambda s: None,
                   oha="oha", host_port=18000, provenance={"versions": {"oha": "1.17.0"}},
                   memory_reader=lambda name: FAKE_READ, sample_interval_s=0.005,
                   conditions=lambda: {"loadavg": [1.0, 2.0, 3.0], "containers": ["nexus-compose-x-1 img"]})


def test_image_tag_pins_the_source_commit():
    assert LOCK.image_tag("rust") == "bench/rust:7f59eb9"
    assert LOCK.image_tag("php-fpm-deployed") == "bench/php-fpm-deployed:ba601b0"


def test_php_build_passes_composer_auth_as_a_secret_from_its_original_path():
    argv = build_argv("php-fpm-deployed", LOCK, build_root=Path("/b"))
    secret = argv[argv.index("--secret") + 1]
    assert secret.startswith("id=composer_auth,src=")
    assert secret.endswith("auth.json")
    assert argv[-1] == "/b/php-showcase"
    assert argv[argv.index("-t") + 1] == "bench/php-fpm-deployed:ba601b0"
    assert "--secret" not in build_argv("rust", LOCK, build_root=Path("/b"))


def test_sources_name_a_pinned_ref_and_never_a_secret_value():
    assert SOURCES["rust-showcase"].ref == "deps/laravel-rust-0.1.4"
    assert "auth" not in json.dumps({k: v.ref for k, v in SOURCES.items()})


def test_run_cell_starts_a_limited_container_warms_up_measures_and_saves(tmp_path):
    runner = FakeRunner()
    path = run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)

    docker_run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert "--cpus=1" in docker_run
    assert "--memory=512m" not in docker_run
    assert "18000:10000" in docker_run
    assert "bench/rust:7f59eb9" in docker_run
    assert "APP_KEY=base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=" in docker_run

    oha_calls = [c for c in runner.calls if c[0] == "oha"]
    assert len(oha_calls) == 2
    warmup, measured = oha_calls
    assert warmup[warmup.index("-z") + 1] == "1s" and "json" not in warmup
    assert measured[measured.index("-z") + 1] == "2s"
    assert measured[measured.index("-c") + 1] == "10"
    assert measured[-1] == "http://127.0.0.1:18000/"
    # The Rust app answers 400 to any Host but its APP_URL host (TrustHosts), so every request says localhost.
    assert measured[measured.index("-H") + 1] == "Host: localhost"
    assert warmup[warmup.index("-H") + 1] == "Host: localhost"

    assert runner.calls[-1][:3] == ["docker", "rm", "-f"]
    rec = load_records(tmp_path)[0]
    assert path.parent == tmp_path
    assert rec["meta"]["variant"] == "rust"
    assert rec["meta"]["sources"]["rust-showcase"]["commit"].startswith("7f59eb9")
    assert rec["meta"]["versions"]["oha"] == "1.17.0"


def test_free_profile_adds_the_memory_limit(tmp_path):
    runner = FakeRunner()
    run_cell(Cell("php-fpm-deployed", "home", "free", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    docker_run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert "--cpus=0.1" in docker_run and "--memory=512m" in docker_run
    assert "SESSION_DRIVER=database" in docker_run
    # the image's nginx temp dir is root-owned while the image runs as www-data
    assert "/tmp/nginx:uid=82,gid=82,mode=755" in docker_run


def test_run_cell_waits_for_the_health_path_before_load(tmp_path):
    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner, statuses=(0, 502, 200)), LOCK, out_dir=tmp_path)
    assert any(c[0] == "oha" for c in runner.calls)


def test_container_is_removed_even_when_the_load_run_fails(tmp_path):
    runner = FakeRunner(fail_on="json")
    with pytest.raises(RuntimeError, match="oha"):
        run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    assert runner.calls[-1][:3] == ["docker", "rm", "-f"]
    assert load_records(tmp_path) == []


def test_a_container_that_never_becomes_healthy_is_an_error_and_is_removed(tmp_path):
    runner = FakeRunner()
    with pytest.raises(TimeoutError):
        run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner, statuses=(503,)), LOCK,
                 out_dir=tmp_path, health_timeout_s=3)
    assert runner.calls[-1][:3] == ["docker", "rm", "-f"]


def test_rust_container_needs_no_extra_mounts(tmp_path):
    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    assert "--tmpfs" not in next(c for c in runner.calls if c[:2] == ["docker", "run"])


def test_oha_replays_a_post_workload_with_its_headers_and_body(tmp_path):
    from bench.workloads import Request

    prepared = Request("POST", "/calculate", (("Cookie", "s=1"), ("X-CSRF-TOKEN", "T")), "a=1&b=2")
    runner = FakeRunner()
    h = harness(runner)
    h.client_factory = lambda base: object()
    h.prepare_request = lambda workload, variant, client: prepared
    h.replay_check = lambda client, request, times: times
    run_cell(Cell("rust", "calculate", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    for oha in (c for c in runner.calls if c[0] == "oha"):
        assert oha[oha.index("-m") + 1] == "POST"
        assert oha[oha.index("-d") + 1] == "a=1&b=2"
        sent = [oha[i + 1] for i, w in enumerate(oha) if w == "-H"]
        assert sent == ["Host: localhost", "Accept-Encoding: identity", "Cookie: s=1", "X-CSRF-TOKEN: T"]
        assert oha[-1] == "http://127.0.0.1:18000/calculate"


def test_a_get_workload_sends_no_method_or_body_flags(tmp_path):
    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    oha = next(c for c in runner.calls if c[0] == "oha")
    assert "-m" not in oha and "-d" not in oha


def test_calculate_is_replayed_many_times_before_load_and_a_stale_token_aborts_the_run(tmp_path):
    from bench.workloads import Request

    runner = FakeRunner()
    h = harness(runner)
    h.client_factory = lambda base: object()
    h.prepare_request = lambda workload, variant, client: Request("POST", "/calculate")
    checked = []
    h.replay_check = lambda client, request, times: checked.append(times) or times
    run_cell(Cell("rust", "calculate", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    assert checked == [h.replay_times] and h.replay_times >= 50

    def failing(client, request, times):
        raise AssertionError("repetition 7: status 419")

    h.replay_check = failing
    with pytest.raises(AssertionError, match="419"):
        run_cell(Cell("rust", "calculate", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    assert runner.calls[-1][:3] == ["docker", "rm", "-f"]


def test_container_names_and_host_port_are_configurable_so_parallel_runs_do_not_collide(tmp_path):
    runner = FakeRunner()
    h = harness(runner)
    h.host_port, h.name_prefix = 18042, "t03"
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    docker_run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert docker_run[docker_run.index("--name") + 1] == "t03-rust"
    assert "18042:10000" in docker_run
    assert all("bench-rust" not in c for c in runner.calls)


def test_octane_build_uses_the_overlay_dockerfile_and_context_with_the_secret():
    argv = build_argv("php-octane-frankenphp", LOCK, build_root=Path("/b"))
    assert argv[argv.index("-f") + 1].endswith("overlays/php-octane/Dockerfile")
    assert argv[argv.index("--build-context") + 1].startswith("overlay=")
    assert argv[argv.index("--build-context") + 1].endswith("overlays/php-octane")
    assert argv[argv.index("--secret") + 1].startswith("id=composer_auth,src=")
    assert argv[-1] == "/b/php-showcase"
    assert "-f" not in build_argv("rust", LOCK, build_root=Path("/b"))


def test_per_profile_env_sizes_octane_workers(tmp_path):
    for profile, workers in (("free", "1"), ("cpu1", "1")):
        runner = FakeRunner()
        run_cell(Cell("php-octane-frankenphp", "home", profile, 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
        docker_run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
        assert f"OCTANE_WORKERS={workers}" in docker_run



def test_a_cpuset_pins_the_container_and_is_absent_by_default(tmp_path):
    runner = FakeRunner()
    h = harness(runner)
    h.cpuset = "6,8"
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    docker_run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert "--cpuset-cpus=6,8" in docker_run and "--cpus=1" in docker_run

    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    assert not any(a.startswith("--cpuset-cpus") for a in next(c for c in runner.calls if c[:2] == ["docker", "run"]))


def test_run_takes_a_cpuset_option():
    from bench.cli import build_parser

    args = build_parser().parse_args(["run", "--cpuset", "6,8"])
    assert args.cpuset == "6,8"
    assert build_parser().parse_args(["run"]).cpuset is None


def test_run_record_carries_memory_sampled_during_the_measured_run_and_the_idle_reading(tmp_path):
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(FakeRunner()), LOCK, out_dir=tmp_path)
    rec = load_records(tmp_path)[0]
    assert rec["memory"]["anon_peak_bytes"] == 30 * MIB
    assert rec["memory"]["usage_mean_bytes"] == 40 * MIB
    assert rec["memory"]["samples"] >= 1
    assert rec["idle"]["anon"] == 30 * MIB


def test_run_record_carries_the_conditions_at_the_time_of_the_run(tmp_path):
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(FakeRunner()), LOCK, out_dir=tmp_path)
    meta = load_records(tmp_path)[0]["meta"]
    assert meta["conditions"]["loadavg"] == [1.0, 2.0, 3.0]
    assert meta["conditions"]["containers"] == ["nexus-compose-x-1 img"]


def test_oha_is_pinned_to_its_own_cpus_when_asked_and_the_record_says_so(tmp_path):
    runner = FakeRunner()
    h = harness(runner)
    h.oha_cpuset = "0,1,3"
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    for oha in (c for c in runner.calls if "oha" in c):
        assert oha[:3] == ["taskset", "-c", "0,1,3"] and oha[3] == "oha"
    assert load_records(tmp_path)[0]["meta"]["oha_cpuset"] == "0,1,3"

    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    assert all(c[0] == "oha" for c in runner.calls if "oha" in c)


def test_container_without_a_readable_cgroup_fails_the_run_instead_of_saving_it_without_memory(tmp_path):
    h = harness(FakeRunner())

    def broken():
        raise OSError("no cgroup")

    h.memory_reader = lambda name: broken
    with pytest.raises(RuntimeError, match="memory"):
        run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    assert load_records(tmp_path) == []


def test_run_takes_an_oha_cpuset_option_and_a_plan_in_round_robin_order():
    from bench.cli import build_parser, plan_run
    from bench.matrix import run_order
    from bench.variants import VARIANTS

    args = build_parser().parse_args(["run", "--oha-cpuset", "0,1,3", "--runs", "2", "--concurrencies", "10",
                                      "--workloads", "home", "--profiles", "cpu1"])
    assert args.oha_cpuset == "0,1,3"
    assert build_parser().parse_args(["run"]).oha_cpuset is None
    plan = plan_run(args)
    assert [r for _, r in run_order(plan.cells, plan.protocol)] == [1] * len(VARIANTS) + [2] * len(VARIANTS)


def test_every_request_asks_for_an_uncompressed_body_so_no_variant_spends_cpu_compressing(tmp_path):
    # oha sends Accept-Encoding by default; FrankenPHP (Caddy) then answers zstd (50.7 KB became 7.5 KB) while nginx and the Rust server do not.
    runner = FakeRunner()
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, harness(runner), LOCK, out_dir=tmp_path)
    for oha in (c for c in runner.calls if c[0] == "oha"):
        sent = [oha[i + 1] for i, w in enumerate(oha) if w == "-H"]
        assert "Accept-Encoding: identity" in sent


def test_the_php_fpm_images_are_built_on_a_pinned_php_patch_release_through_a_named_context():
    for name in ("php-fpm-deployed",):
        argv = build_argv(name, LOCK, build_root=Path("/b"))
        ctx = [argv[i + 1] for i, w in enumerate(argv) if w == "--build-context"]
        assert "php:8.4-fpm-alpine=docker-image://php:8.4.28-fpm-alpine" in ctx


def quick_harness(runner):
    return harness(runner)


def test_a_group_starts_one_container_warms_up_once_and_interleaves_the_concurrencies(tmp_path):
    from bench.matrix import Group
    from bench.protocol import QUICK
    from bench.runner import run_group

    runner = FakeRunner()
    run_group(Group("rust", "home", "cpu1", (1, 10, 50)), QUICK, harness(runner), LOCK, out_dir=tmp_path)
    assert len([c for c in runner.calls if c[:2] == ["docker", "run"]]) == 1
    oha = [c for c in runner.calls if c[0] == "oha"]
    assert len(oha) == 1 + 9
    warm, measured = oha[0], oha[1:]
    assert warm[warm.index("-z") + 1] == "10s" and warm[warm.index("-c") + 1] == "10"
    assert [m[m.index("-c") + 1] for m in measured] == ["1", "10", "50"] * 3
    assert all(m[m.index("-z") + 1] == "15s" for m in measured)
    recs = load_records(tmp_path)
    assert len(recs) == 9
    assert {r["meta"]["protocol"] for r in recs} == {"quick"}
    assert sorted((r["meta"]["concurrency"], r["meta"]["run"]) for r in recs) == [(c, r) for c in (1, 10, 50) for r in (1, 2, 3)]
    assert all(r["memory"]["samples"] >= 1 for r in recs)
    assert runner.calls[-1][:3] == ["docker", "rm", "-f"]


def test_a_group_only_measures_the_runs_that_are_not_yet_recorded(tmp_path):
    from bench.matrix import Group
    from bench.protocol import QUICK
    from bench.runner import run_group

    g = Group("rust", "home", "cpu1", (1, 10))
    run_group(g, QUICK, harness(FakeRunner()), LOCK, out_dir=tmp_path)
    (tmp_path / "rust__home__cpu1__c10__run2.json").unlink()
    runner = FakeRunner()
    run_group(g, QUICK, harness(runner), LOCK, out_dir=tmp_path)
    measured = [c for c in runner.calls if c[0] == "oha"][1:]
    assert len(measured) == 1 and measured[0][measured[0].index("-c") + 1] == "10"
    runner = FakeRunner()
    run_group(g, QUICK, harness(runner), LOCK, out_dir=tmp_path)
    assert runner.calls == []  # nothing left: not even a container is started


def test_a_group_replays_the_calculate_request_once_before_any_load(tmp_path):
    from bench.matrix import Group
    from bench.protocol import QUICK
    from bench.runner import run_group
    from bench.workloads import Request

    h = harness(FakeRunner())
    h.client_factory = lambda base: object()
    h.prepare_request = lambda workload, variant, client: Request("POST", "/calculate")
    checked = []
    h.replay_check = lambda client, request, times: checked.append(times) or times
    run_group(Group("rust", "calculate", "free", (10,)), QUICK, h, LOCK, out_dir=tmp_path)
    assert checked == [h.replay_times]


def test_run_quick_takes_a_flag_and_defaults_to_its_own_directory():
    from bench.cli import build_parser

    args = build_parser().parse_args(["run", "--quick"])
    assert args.quick is True
    assert str(args.out).endswith("results/raw")  # main() swaps in results/quick/raw for --quick


def test_the_record_stores_the_cfs_throttling_delta_over_the_measured_window(tmp_path):
    h = harness(FakeRunner())
    read = CountingRead()
    h.memory_reader = lambda name: read
    run_cell(Cell("rust", "home", "cpu1", 10), 1, FAST, h, LOCK, out_dir=tmp_path)
    mem = load_records(tmp_path)[0]["memory"]
    # the idle reading before warm-up is not part of the window: the delta starts at the sampler's first read
    assert mem["periods"] == 100 * (mem["samples"] - 1)
    assert mem["throttled_periods"] == 40 * (mem["samples"] - 1)
    assert mem["throttled_usec"] == 8_000 * (mem["samples"] - 1)


def test_the_gomaxprocs1_diagnostic_runs_the_go_image_with_the_variable_set(tmp_path):
    lock = Lock(commits={"go-showcase": "a46a903" + "0" * 33})
    runner = FakeRunner()
    run_cell(Cell("go-gomaxprocs1", "home", "cpu1", 10), 1, FAST, harness(runner), lock, out_dir=tmp_path)
    docker_run = next(c for c in runner.calls if c[:3] == ["docker", "run", "-d"])
    assert docker_run[-1] == "bench/go:a46a903"
    assert "GOMAXPROCS=1" in docker_run and "--name" in docker_run and "bench-go-gomaxprocs1" in docker_run
    assert load_records(tmp_path)[0]["meta"]["variant"] == "go-gomaxprocs1"
