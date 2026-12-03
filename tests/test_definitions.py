import pytest

from bench.sources import Lock

from bench.protocol import PROTOCOL, PROFILES, Cell, matrix
from bench.variants import VARIANTS, get_variant
from bench.workloads import WORKLOADS, get_workload, ready_workloads


def test_protocol_defaults_match_the_agreed_run_protocol():
    assert PROTOCOL.warmup_s == 30
    assert PROTOCOL.measured_s == 60
    assert PROTOCOL.concurrencies == (1, 10, 50)
    assert PROTOCOL.runs == 3


def test_cpu_profiles_translate_to_docker_limits():
    assert PROFILES["free"].docker_args() == ["--cpus=0.1", "--memory=512m"]
    assert PROFILES["cpu1"].docker_args() == ["--cpus=1"]


def test_starting_variants_are_rust_and_php_fpm_deployed():
    assert {"rust", "php-fpm-deployed"} <= set(VARIANTS)
    for variant in VARIANTS.values():
        assert variant.health_path == "/up"
        assert variant.port > 0


def test_php_deployed_env_matches_render_yaml():
    env = get_variant("php-fpm-deployed").env
    assert env["SESSION_DRIVER"] == "database"
    assert env["CACHE_STORE"] == "database"
    assert env["APP_ENV"] == "production"
    assert env["QUEUE_CONNECTION"] == "sync"
    assert "APP_KEY" in env


def test_unknown_variant_is_an_error_that_names_the_choices():
    with pytest.raises(KeyError, match="rust"):
        get_variant("nope")


def test_workloads_are_defined_once_and_share_fixed_inputs_across_variants():
    home = get_workload("home")
    assert home.path_for("rust") == home.path_for("php-fpm-deployed") == "/"
    decode = get_workload("decode")
    assert decode.path_for("rust") == decode.path_for("php-fpm-deployed")
    assert decode.path_for("rust").startswith("/?mode=decode&cf=")


def test_workload_names():
    assert {"home", "decode", "people"} <= set(WORKLOADS)


def test_a_workload_without_a_request_for_a_variant_says_so():
    from bench.workloads import Workload

    with pytest.raises(NotImplementedError, match="calculate"):
        get_workload("calculate").path_for("rust")  # no plain GET: it is prepared per container
    with pytest.raises(NotImplementedError, match="nothing"):
        Workload("nothing").path_for("rust")


def test_matrix_is_the_full_cross_product_of_its_axes():
    cells = list(matrix(["rust", "php-fpm-deployed"], ["home"], ["free", "cpu1"]))
    assert len(cells) == 2 * 1 * 2 * 3
    assert Cell("rust", "home", "cpu1", 10) in cells


def test_matrix_defaults_cover_everything_defined():
    cells = list(matrix())
    assert len(cells) == len(VARIANTS) * len(ready_workloads()) * len(PROFILES) * 3


def test_decode_input_is_marios_known_code():
    assert "cf=RSSMRA85D12F205O" in get_workload("decode").path_for("rust")


def test_octane_variant_builds_from_the_php_source_with_an_overlay_dockerfile():
    v = get_variant("php-octane-frankenphp")
    assert v.source == "php-showcase"
    assert v.health_path == "/up"
    assert v.build_secrets == {"composer_auth": "php-showcase"}
    assert v.dockerfile == "overlays/php-octane/Dockerfile"
    assert v.build_contexts == {"overlay": "overlays/php-octane"}


def test_octane_production_env_and_per_profile_worker_sizing():
    v = get_variant("php-octane-frankenphp")
    assert v.env["APP_ENV"] == "production" and v.env["APP_DEBUG"] == "false"
    assert v.env["OCTANE_SERVER"] == "frankenphp"
    assert v.env["SESSION_DRIVER"] == "file" and v.env["CACHE_STORE"] == "file"
    assert v.profile_env["free"]["OCTANE_WORKERS"] == "1"
    assert v.profile_env["cpu1"]["OCTANE_WORKERS"] == "1"


def test_the_matrix_has_five_variants_and_go_comes_last():
    assert list(VARIANTS)[-1] == "go"
    assert len(VARIANTS) == 5
    go = get_variant("go")
    assert go.label == "Go" and go.source == "go-showcase" and go.port == 10000
    assert go.env["APP_ENV"] == "production" and go.env["PORT"] == "10000" and go.env["SERVER_HOST"] == "0.0.0.0"
    assert go.env["APP_KEY"].startswith("base64:")


def test_go_calculate_is_prepared_like_rust():
    from bench.workloads import CALCULATE_PREPARE, prepare_rust_calculate

    assert CALCULATE_PREPARE["go-showcase"] is prepare_rust_calculate


def test_the_gomaxprocs1_diagnostic_is_defined_but_outside_the_default_matrix_and_the_figures():
    from bench.figdata import label, variant_order
    from bench.matrix import quick_groups
    from bench.variants import DIAGNOSTIC_VARIANTS

    d = get_variant("go-gomaxprocs1")
    assert "go-gomaxprocs1" in DIAGNOSTIC_VARIANTS and "go-gomaxprocs1" not in VARIANTS
    assert d.env == {**get_variant("go").env, "GOMAXPROCS": "1"} and d.image_of == "go" and d.source == "go-showcase"
    assert "diagnostic" in label("go-gomaxprocs1").lower() and "GOMAXPROCS=1" in label("go-gomaxprocs1")
    assert "go-gomaxprocs1" not in variant_order()
    assert "go-gomaxprocs1" not in {c.variant for c in matrix()}
    assert "go-gomaxprocs1" not in {g.variant for g in quick_groups()}
    assert [c.variant for c in matrix(["go-gomaxprocs1"], ["home"], ["cpu1"], [10])] == ["go-gomaxprocs1"]


def test_the_diagnostic_has_no_build_of_its_own():
    from bench.runner import build_argv

    with pytest.raises(ValueError, match="go"):
        build_argv("go-gomaxprocs1", Lock(commits={"go-showcase": "a46a903" + "0" * 33}))
