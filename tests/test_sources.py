from pathlib import Path

from bench.sources import ROOT, showcases_root


def test_showcases_root_comes_from_the_environment_when_set():
    assert showcases_root({"BENCH_SHOWCASES_DIR": "/srv/showcases"}) == Path("/srv/showcases")


def test_showcases_root_defaults_to_the_directory_next_to_the_repo():
    assert showcases_root({}) == ROOT.parent
