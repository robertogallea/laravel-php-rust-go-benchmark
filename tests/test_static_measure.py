import itertools

import pytest

from bench.runner import Harness, Result
from bench.sources import Lock
from bench.static import (measure_cold_start, measure_image, parse_cgroup_anon, parse_mem_usage, summarize,
                          time_build)

LOCK = Lock(commits={"rust-showcase": "7f59eb9701d9197dd9d5339162edf2a4efb43506",
                     "php-showcase": "ba601b0af96c7372cce924b74d457bf2f547dcee"})


class Script:
    """Answers docker commands from a table keyed on a distinctive word of the command."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, argv, timeout=None):
        self.calls.append(list(argv))
        flat = " ".join(argv)
        for key, res in self.answers.items():
            if key in flat:
                return res
        return Result(0, "", "")


def ticking(step):
    c = itertools.count()
    return lambda: next(c) * step


def test_memory_usage_strings_become_bytes():
    assert parse_mem_usage("45.5MiB / 512MiB") == int(45.5 * 1024 ** 2)
    assert parse_mem_usage("1.2GiB / 31GiB") == int(1.2 * 1024 ** 3)
    assert parse_mem_usage("900kB / 1GiB") == 900_000
    assert parse_mem_usage("0B / 0B") == 0


def test_anonymous_memory_is_read_from_the_cgroup_stat():
    assert parse_cgroup_anon("anon 12345\nfile 999\nkernel 5\n") == 12345
    assert parse_cgroup_anon("file 1\n") is None


def test_cold_start_is_the_time_from_docker_run_to_the_first_200_on_up_and_on_home():
    run = Script({"docker stats": Result(0, "40MiB / 512MiB\n"),
                  "memory.stat": Result(0, "anon 30000000\nfile 1\n")})
    statuses = {"/up": iter([0, 503, 200]), "/": iter([500, 200])}
    seen = []

    def get(url):
        path = "/" + url.split("/", 3)[3]
        seen.append(path)
        return next(statuses[path])

    h = Harness(runner=run, sleep=lambda s: None, host_port=18100, name_prefix="t07", cpuset="6,8")
    out = measure_cold_start("rust", "free", h, LOCK, get=get, clock=ticking(1.0))
    # the clock ticks 1 s per reading: start=0, then one reading per probe
    assert out["up_s"] == 3.0
    assert out["home_s"] == 5.0
    assert seen == ["/up"] * 3 + ["/"] * 2
    assert out["memory_bytes"] == 40 * 1024 ** 2 and out["anon_bytes"] == 30_000_000
    docker_run = next(c for c in run.calls if c[:2] == ["docker", "run"])
    assert "--cpus=0.1" in docker_run and "--cpuset-cpus=6,8" in docker_run
    assert run.calls[-1][:3] == ["docker", "rm", "-f"]


def test_a_start_that_never_serves_home_fails_and_the_container_is_removed():
    run = Script({})
    h = Harness(runner=run, sleep=lambda s: None, name_prefix="t07")
    with pytest.raises(TimeoutError):
        measure_cold_start("rust", "cpu1", h, LOCK, get=lambda url: 200 if url.endswith("/up") else 500,
                           clock=ticking(10.0), timeout_s=100)
    assert run.calls[-1][:3] == ["docker", "rm", "-f"]


def test_image_size_is_the_stored_size_and_the_gzipped_save_stream():
    run = Script({"image inspect": Result(0, "167000000\n"), "docker save": Result(0, "61000000\n")})
    out = measure_image("php-fpm-deployed", LOCK, run)
    assert out == {"image": "bench/php-fpm-deployed:ba601b0", "size_bytes": 167_000_000,
                   "compressed_bytes": 61_000_000, "added_bytes": None}


def test_a_layer_variant_reports_what_it_adds_to_its_base():
    run = Script({"bench/php-fpm-tuned": Result(0, "174000000\n"), "bench/php-fpm-deployed": Result(0, "167000000\n"),
                  "docker save": Result(0, "62000000\n")})
    out = measure_image("php-fpm-tuned", LOCK, run)
    assert out["size_bytes"] == 174_000_000 and out["added_bytes"] == 7_000_000


def test_a_timed_build_uses_a_throwaway_tag_and_removes_it_even_on_failure():
    ok = Script({"docker build": Result(0, "", "#1 [a 1/1] RUN x\n#1 DONE 4.0s\n")})
    out = time_build("rust", LOCK, ok, clock=ticking(30.0), rep=2)
    assert out["seconds"] == 30.0 and out["steps"][0]["seconds"] == 4.0
    build = ok.calls[0]
    assert "--no-cache" in build and build[build.index("-t") + 1] == "bench-timing/rust:2"
    assert ok.calls[-1] == ["docker", "rmi", "-f", "bench-timing/rust:2"]

    bad = Script({"docker build": Result(1, "", "boom")})
    with pytest.raises(RuntimeError, match="boom"):
        time_build("rust", LOCK, bad, clock=ticking(1.0), rep=1)
    assert bad.calls[-1][:2] == ["docker", "rmi"]


def test_summary_keeps_the_raw_values_and_reports_the_median():
    assert summarize([3.2, 1.0, 2.0]) == {"median": 2.0, "raw": [3.2, 1.0, 2.0], "min": 1.0, "max": 3.2}
