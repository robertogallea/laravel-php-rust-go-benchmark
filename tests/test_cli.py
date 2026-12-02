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
