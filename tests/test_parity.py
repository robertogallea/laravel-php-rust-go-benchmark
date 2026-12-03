import json
from pathlib import Path

import pytest

from bench.http import Response
from bench.parity import collect, find_mismatches, render_table
from bench.workloads import get_workload

FIX = Path(__file__).parent / "fixtures"


def page(name):
    return (FIX / name).read_text()


class FakeApp:
    """A variant's HTTP surface, answering from canned pages."""

    def __init__(self, app, *, code="RSSMRA85D12F205O", people=None, home="<html>home</html>"):
        self.app, self.code, self.people, self.home = app, code, people, home
        home_page = ('<meta name="csrf-token" content="T">' if app in ("rust", "go")
                     else '<div wire:snapshot="{}" ></div><i data-csrf="T"></i>')
        self.pages = {"/": home_page}

    def get(self, path):
        from bench.workloads import get_workload as w

        if path == "/":
            return Response(200, self.pages["/"] + self.home, {"s": "1"})
        if path == w("decode").path_for("x"):
            return Response(200, page(f"{self.app}_decode.html"), {})
        if path == "/people":
            return Response(200, self.people or page(f"{self.app}_people.html"), {})
        raise AssertionError(path)

    def send(self, request):
        if request.method == "GET":
            return self.get(request.path)
        body = page(f"{self.app}_calculate.html") if self.app in ("rust", "go") else page("php_calculate.json")
        return Response(200, body.replace("RSSMRA85D12F205O", self.code), {})


def clients(**overrides):
    return {"rust": FakeApp("rust", **overrides.get("rust", {})),
            "php-fpm-deployed": FakeApp("php", **overrides.get("php", {})),
            "go": FakeApp("go", **overrides.get("go", {}))}


def test_collect_records_status_size_and_the_observed_value_for_every_workload():
    obs = collect("rust", FakeApp("rust"), replay_times=3)
    assert set(obs) == {"home", "calculate", "decode", "people"}
    assert obs["calculate"]["observed"] == "RSSMRA85D12F205O"
    assert obs["decode"]["observed"]["Birth place"] == "MILANO"
    assert [r[1] for r in obs["people"]["observed"]] == ["BNCGLI90P63F839R", "RSSMRA85D12F205O", "VRDLCU78T01L219R"]
    assert obs["home"]["status"] == 200 and obs["home"]["bytes"] > 0
    assert obs["calculate"]["replays"] == 3


def observations(**overrides):
    return {v: collect(v, c, replay_times=2) for v, c in clients(**overrides).items()}


def test_matching_variants_have_no_mismatches():
    assert find_mismatches(observations()) == []


def test_a_different_computed_code_is_a_mismatch_naming_variant_workload_and_values():
    mismatches = find_mismatches(observations(php={"code": "RSSMRA85D12F205Z"}))
    assert any("php-fpm-deployed" in m and "calculate" in m and "RSSMRA85D12F205Z" in m for m in mismatches)


def test_a_missing_people_row_is_a_mismatch():
    two = page("php_people.html").replace("VRDLCU78T01L219R", "").replace("Luca Verdi", "")
    mismatches = find_mismatches(observations(php={"people": two}))
    assert any("people" in m and "php-fpm-deployed" in m for m in mismatches)


def test_a_non_2xx_answer_is_a_mismatch():
    obs = observations()
    obs["rust"]["home"]["status"] = 500
    assert any("rust" in m and "home" in m and "500" in m for m in find_mismatches(obs))


def test_the_go_variant_is_checked_on_its_own_pages_and_a_wrong_go_code_is_a_mismatch():
    assert find_mismatches({"go": collect("go", FakeApp("go"), replay_times=2)}) == []
    bad = {"go": collect("go", FakeApp("go", code="RSSMRA85D12F205Z"), replay_times=2)}
    assert any(m.startswith("go calculate") for m in find_mismatches(bad))


def test_the_table_lists_bytes_per_workload_per_variant():
    table = render_table(observations())
    assert "rust" in table and "php-fpm-deployed" in table
    for workload in ("home", "calculate", "decode", "people"):
        assert workload in table


def test_run_parity_starts_each_variant_in_turn_checks_it_and_removes_its_container(tmp_path):
    from bench.cli import build_parser, parity_command
    from bench.runner import Harness, Result
    from bench.sources import Lock

    calls = []

    def runner(argv, timeout=None):
        calls.append(list(argv))
        return Result(0)

    served = iter([FakeApp("rust"), FakeApp("php")])
    h = Harness(runner=runner, probe=lambda url: 200, sleep=lambda s: None, host_port=18007, name_prefix="t03",
                client_factory=lambda base: next(served), replay_times=2)
    lock = Lock({"rust-showcase": "7f59eb9" + "0" * 33, "php-showcase": "ba601b0" + "0" * 33})
    args = build_parser().parse_args(["parity", "--variants", "rust", "php-fpm-deployed", "--out", str(tmp_path / "p.json")])
    assert args.profile == "cpu1" and args.prefix == "bench"
    code = parity_command(args, h, lock)
    assert code == 0
    names = [c[c.index("--name") + 1] for c in calls if c[:2] == ["docker", "run"]]
    assert names == ["t03-rust", "t03-php-fpm-deployed"]
    assert [c[3] for c in calls if c[:3] == ["docker", "rm", "-f"]][-1] == "t03-php-fpm-deployed"
    report = json.loads((tmp_path / "p.json").read_text())
    assert report["mismatches"] == [] and set(report["variants"]) == {"rust", "php-fpm-deployed"}


def test_the_parity_command_exits_non_zero_on_a_value_mismatch(tmp_path):
    from bench.cli import build_parser, parity_command
    from bench.runner import Harness, Result
    from bench.sources import Lock

    served = iter([FakeApp("rust", code="XXXXXX00X00X000X")])
    h = Harness(runner=lambda argv, timeout=None: Result(0), probe=lambda url: 200, sleep=lambda s: None,
                client_factory=lambda base: next(served), replay_times=1)
    lock = Lock({"rust-showcase": "7f59eb9" + "0" * 33, "php-showcase": "ba601b0" + "0" * 33})
    args = build_parser().parse_args(["parity", "--variants", "rust", "--out", str(tmp_path / "p.json")])
    assert parity_command(args, h, lock) == 1
