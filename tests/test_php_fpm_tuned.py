"""The php-fpm-tuned variant: the same PHP source and version as php-fpm-deployed, only configuration differs."""

from pathlib import Path

from bench.protocol import Cell, Protocol
from bench.runner import Harness, Result, build_argv, run_cell
from bench.sources import ROOT, Lock
from bench.variants import get_variant

LOCK = Lock(commits={"rust-showcase": "7f59eb9701d9197dd9d5339162edf2a4efb43506",
                     "php-showcase": "ba601b0af96c7372cce924b74d457bf2f547dcee"})


def test_tuned_builds_from_the_same_php_source_as_deployed():
    tuned, deployed = get_variant("php-fpm-tuned"), get_variant("php-fpm-deployed")
    assert tuned.source == deployed.source == "php-showcase"
    assert tuned.port == deployed.port
    assert LOCK.image_tag("php-fpm-tuned") == "bench/php-fpm-tuned:ba601b0"


def test_tuned_env_differs_from_deployed_only_in_session_and_cache_drivers():
    tuned, deployed = get_variant("php-fpm-tuned").env, get_variant("php-fpm-deployed").env
    changed = {k for k in tuned.keys() | deployed.keys() if tuned.get(k) != deployed.get(k)}
    assert changed == {"SESSION_DRIVER", "CACHE_STORE"}
    assert tuned["SESSION_DRIVER"] == "file" and tuned["CACHE_STORE"] == "file"


def test_tuned_image_is_an_overlay_on_the_deployed_image_not_a_second_build_of_the_app():
    argv = build_argv("php-fpm-tuned", LOCK, build_root=Path("/b"))
    assert argv[argv.index("-t") + 1] == "bench/php-fpm-tuned:ba601b0"
    assert "BASE=bench/php-fpm-deployed:ba601b0" in argv[argv.index("--build-arg") + 1]
    dockerfile = Path(argv[argv.index("-f") + 1])
    assert dockerfile == ROOT / "overlays" / "php-fpm-tuned" / "Dockerfile"
    assert dockerfile.exists()
    assert "--secret" not in argv  # no vendor install happens in the overlay that needs credentials
    assert argv[-1] == str(ROOT / "overlays" / "php-fpm-tuned")


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, argv, timeout=None):
        self.calls.append(list(argv))
        if argv[0] == "oha" and "json" in argv:
            import json
            return Result(0, json.dumps({"summary": {"requestsPerSec": 1.0, "sizePerRequest": 1},
                                         "latencyPercentiles": {"p50": 0.1, "p95": 0.1, "p99": 0.1},
                                         "statusCodeDistribution": {"200": 1}, "errorDistribution": {}}), "")
        return Result(0, "", "")


def _docker_run_for(profile, tmp_path):
    runner = Recorder()
    h = Harness(runner=runner, probe=lambda u: 200, sleep=lambda s: None, host_port=28000)
    run_cell(Cell("php-fpm-tuned", "home", profile, 10), 1,
             Protocol(warmup_s=1, measured_s=1, concurrencies=(10,), runs=1), h, LOCK, out_dir=tmp_path)
    return next(c for c in runner.calls if c[:2] == ["docker", "run"])


def test_each_cpu_profile_gets_its_own_fpm_sizing(tmp_path):
    free, cpu1 = _docker_run_for("free", tmp_path), _docker_run_for("cpu1", tmp_path)
    assert "PHP_FPM_PM=static" in free and "PHP_FPM_PM=static" in cpu1
    free_n = next(a for a in free if a.startswith("PHP_FPM_MAX_CHILDREN="))
    cpu1_n = next(a for a in cpu1 if a.startswith("PHP_FPM_MAX_CHILDREN="))
    assert int(free_n.split("=")[1]) < int(cpu1_n.split("=")[1])


def test_variants_without_profile_env_get_none(tmp_path):
    runner = Recorder()
    h = Harness(runner=runner, probe=lambda u: 200, sleep=lambda s: None, host_port=28000)
    run_cell(Cell("php-fpm-deployed", "home", "free", 10), 1,
             Protocol(warmup_s=1, measured_s=1, concurrencies=(10,), runs=1), h, LOCK, out_dir=tmp_path)
    run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert not any(a.startswith("PHP_FPM") for a in run)


def test_container_name_prefix_is_configurable_so_parallel_runs_do_not_collide(tmp_path):
    runner = Recorder()
    h = Harness(runner=runner, probe=lambda u: 200, sleep=lambda s: None, host_port=28000, name_prefix="t04-")
    run_cell(Cell("rust", "home", "cpu1", 10), 1,
             Protocol(warmup_s=1, measured_s=1, concurrencies=(10,), runs=1), h, LOCK, out_dir=tmp_path)
    run = next(c for c in runner.calls if c[:2] == ["docker", "run"])
    assert run[run.index("--name") + 1] == "t04-rust"
    assert ["docker", "rm", "-f", "t04-rust"] in runner.calls


OVERLAY = ROOT / "overlays" / "php-fpm-tuned"


def _ini(path):
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith(";") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def test_php_ini_turns_on_opcache_without_revalidation_and_jit_in_tracing_mode():
    ini = _ini(OVERLAY / "php-tuned.ini")
    assert ini["opcache.enable"] == "1"
    assert ini["opcache.validate_timestamps"] == "0"
    assert ini["opcache.jit"] == "tracing"
    assert ini["opcache.jit_buffer_size"] == "128M"
    assert int(ini["opcache.max_accelerated_files"]) >= 20000
    assert int(ini["opcache.memory_consumption"]) >= 256
    assert int(ini["opcache.interned_strings_buffer"]) >= 32
    assert ini["zend.assertions"] == "-1"


def test_nginx_drops_per_request_waste():
    conf = (OVERLAY / "nginx.conf").read_text()
    assert "worker_processes 1;" in conf  # `auto` would start one worker per host core, not per cgroup CPU
    assert "access_log off;" in conf
    site = (OVERLAY / "default.conf.template").read_text()
    assert "fastcgi_pass unix:" in site
    assert "fastcgi_buffers" in site  # pages are 50-58 KB, above the 32 KB default that spills to a temp file


def test_image_caches_everything_laravel_can_cache_and_optimizes_the_autoloader():
    dockerfile = (OVERLAY / "Dockerfile").read_text()
    for cmd in ("route:cache", "event:cache", "view:cache", "--classmap-authoritative"):
        assert cmd in dockerfile
    start = (OVERLAY / "start-container").read_text()
    assert "config:cache" in start  # at start, so it captures the container's real environment
    assert "PHP_FPM_MAX_CHILDREN" in start


def test_every_overlay_setting_is_documented():
    docs = (ROOT / "docs" / "variants.md").read_text()
    for key in _ini(OVERLAY / "php-tuned.ini"):
        assert f"`{key}`" in docs, key


GOOD_STATUS = {
    "php": "8.4.24", "sapi": "fpm-fcgi", "opcache_enabled": True, "validate_timestamps": False,
    "cached_scripts": 600, "jit_enabled": True, "jit_on": True, "jit_buffer_size": 134217712,
    "jit_setting": "tracing", "zend_assertions": "-1", "classmap_authoritative": True,
    "cache_files": {"config": True, "routes": True, "events": True, "views": 687},
    "session_driver": "file", "cache_store": "file",
}


def test_a_healthy_tuned_container_reports_no_problems():
    from bench.verify import problems

    assert problems(GOOD_STATUS) == []


def test_each_missing_piece_of_tuning_is_reported_by_name():
    from bench.verify import problems

    bad = {**GOOD_STATUS, "jit_on": False, "validate_timestamps": True, "classmap_authoritative": False,
           "cache_files": {"config": True, "routes": False, "events": True, "views": 0}}
    found = " | ".join(problems(bad))
    for word in ("jit", "validate_timestamps", "classmap", "routes", "views"):
        assert word in found


def test_status_is_read_from_inside_the_container_over_loopback():
    import json

    from bench.verify import fetch_status

    class R:
        def __call__(self, argv, timeout=None):
            self.argv = argv
            return Result(0, json.dumps(GOOD_STATUS), "")

    r = R()
    assert fetch_status(r, "t04-php-fpm-tuned") == GOOD_STATUS
    assert r.argv[:3] == ["docker", "exec", "t04-php-fpm-tuned"]
    assert "http://127.0.0.1:10000/__bench/status" in r.argv


def test_cli_exposes_verify_and_a_container_name_prefix():
    from bench.cli import build_parser

    p = build_parser()
    assert p.parse_args(["verify", "--container", "t04-x"]).container == "t04-x"
    assert p.parse_args(["run", "--name-prefix", "t04-"]).name_prefix == "t04-"
    assert "php-fpm-tuned" in p.parse_args(["run", "--variants", "php-fpm-tuned"]).variants
