from pathlib import Path

from bench.sources import ROOT, showcases_root


def test_showcases_root_comes_from_the_environment_when_set():
    assert showcases_root({"BENCH_SHOWCASES_DIR": "/srv/showcases"}) == Path("/srv/showcases")


def test_showcases_root_defaults_to_the_directory_next_to_the_repo():
    assert showcases_root({}) == ROOT.parent


def test_the_go_showcase_is_a_source_with_its_own_clone_directory():
    from bench.sources import SOURCES

    go = SOURCES["go-showcase"]
    assert go.repo.name == "laravel-codicefiscale-go-showcase"
    assert go.ref
