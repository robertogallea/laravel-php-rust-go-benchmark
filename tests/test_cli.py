from bench.cli import build_parser, chart_path, collect_versions, plan_run
from bench.runner import Result


def test_run_defaults_to_the_agreed_protocol():
    args = build_parser().parse_args(["run"])
    assert (args.warmup, args.duration, args.runs) == (30, 60, 3)
    assert args.profiles is None and args.concurrencies is None


def test_run_accepts_the_one_cell_smoke_configuration():
    args = build_parser().parse_args(
        ["run", "--variants", "rust", "php-fpm-deployed", "--workloads", "home", "--profiles", "cpu1",
         "--concurrencies", "10", "--runs", "1", "--warmup", "5", "--duration", "10"])
    plan = plan_run(args)
    assert [(c.variant, c.workload, c.profile, c.concurrency) for c in plan.cells] == [
        ("rust", "home", "cpu1", 10), ("php-fpm-deployed", "home", "cpu1", 10)]
    assert (plan.protocol.warmup_s, plan.protocol.measured_s, plan.protocol.runs) == (5, 10, 1)


def test_chart_command_takes_a_cell_and_an_output():
    args = build_parser().parse_args(["chart", "--workload", "home", "--profile", "cpu1", "--concurrency", "10"])
    out = chart_path(args)
    assert out.parent.name == "figures"
    assert out.name == "latency-home-cpu1-c10.png"


def test_collect_versions_reads_tool_versions_through_the_runner():
    def fake(argv, timeout=None):
        return Result(0, {"oha": "oha 1.17.0\n", "docker": "Docker version 29.10.1, build x\n"}[argv[0]])

    assert collect_versions(fake) == {"oha": "oha 1.17.0", "docker": "Docker version 29.10.1, build x"}


def test_summarize_writes_csv_json_and_markdown_tables_from_the_raw_records(tmp_path):
    import json

    from bench.cli import main
    from bench.protocol import Cell
    from bench.records import build_record, write_record

    oha = {"summary": {"requestsPerSec": 5.0, "sizePerRequest": 9}, "latencyPercentiles": {"p50": 0.1, "p95": 0.2, "p99": 0.3},
           "statusCodeDistribution": {"200": 3}, "errorDistribution": {}}
    mem = {"anon_mean_bytes": 1, "anon_peak_bytes": 2, "usage_mean_bytes": 3, "usage_peak_bytes": 4}
    raw = tmp_path / "raw"
    write_record(raw, build_record(Cell("rust", "home", "cpu1", 10), 1, oha, {}, measured_s=60, warmup_s=30, memory=mem))
    out = tmp_path / "out"
    assert main(["summarize", "--raw", str(raw), "--out", str(out)]) == 0
    assert json.loads((out / "load-summary.json").read_text())[0]["variant"] == "rust"
    assert (out / "load-summary.csv").read_text().startswith("workload,")
    assert "### home, cpu1" in (out / "load-tables.md").read_text()


def test_render_commands_default_to_the_agreed_probe_settings():
    args = build_parser().parse_args(["render", "cold"])
    assert (args.what, args.idle_min, args.target, args.dir.name) == ("cold", 17, 3, "render")
    args = build_parser().parse_args(["render", "warm"])
    assert (args.n, args.out) == (30, None)


def test_anchor_writes_markdown_and_json_and_exits_nonzero_on_fail(tmp_path):
    import json

    from bench.cli import main
    from bench.protocol import Cell
    from bench.records import build_record, write_record

    def put(directory, rps):
        oha = {"summary": {"requestsPerSec": rps, "sizePerRequest": 9}, "latencyPercentiles": {"p50": 0.1, "p95": 0.2, "p99": 0.3},
               "statusCodeDistribution": {"200": 3}, "errorDistribution": {}}
        mem = {"anon_mean_bytes": 1, "anon_peak_bytes": 2, "usage_mean_bytes": 3, "usage_peak_bytes": 4}
        for run in (1, 2, 3):
            write_record(directory, build_record(Cell("rust", "home", "cpu1", 10), run, oha, {}, measured_s=60, warmup_s=30, memory=mem))

    old, new, out = tmp_path / "old", tmp_path / "new", tmp_path / "out"
    put(old, 100.0)
    put(new, 120.0)
    args = ["anchor", "--old", str(old), "--new", str(new), "--md", str(out / "anchor.md"), "--json", str(out / "anchor.json")]
    assert main(args) == 1
    assert json.loads((out / "anchor.json").read_text())["verdict"] == "FAIL"
    assert "Verdict: FAIL" in (out / "anchor.md").read_text()
