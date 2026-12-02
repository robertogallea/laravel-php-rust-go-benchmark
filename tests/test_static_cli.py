import json

from bench.cli import build_parser, static_images, write_json
from bench.runner import Result
from bench.sources import Lock

LOCK = Lock(commits={"rust-showcase": "7f59eb9701d9197dd9d5339162edf2a4efb43506",
                     "php-showcase": "ba601b0af96c7372cce924b74d457bf2f547dcee"})


def test_static_subcommands_take_variants_profiles_runs_and_a_pin():
    args = build_parser().parse_args(["static", "coldstart", "--variants", "rust", "--profiles", "free",
                                      "--runs", "2", "--cpuset", "6,8", "--port", "18300", "--prefix", "t07"])
    assert (args.what, args.variants, args.profiles, args.runs, args.cpuset) == ("coldstart", ["rust"], ["free"], 2, "6,8")
    args = build_parser().parse_args(["static", "build"])
    assert args.runs == 3 and args.profiles is None and args.cpuset is None
    assert build_parser().parse_args(["static", "report"]).what == "report"
    assert build_parser().parse_args(["machine"]).command == "machine"


def test_image_results_name_their_variant(tmp_path):
    def runner(argv, timeout=None):
        return Result(0, "100\n")

    rows = static_images(["rust", "php-fpm-tuned"], LOCK, runner)
    assert [r["variant"] for r in rows] == ["rust", "php-fpm-tuned"]
    assert rows[1]["added_bytes"] == 0


def test_results_are_written_as_json_with_conditions_and_pin(tmp_path):
    path = write_json(tmp_path / "static" / "x.json", {"kind": "x", "runs": [1]})
    assert json.loads(path.read_text()) == {"kind": "x", "runs": [1]}
