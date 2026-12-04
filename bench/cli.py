"""Command line: lock, prepare, build, run, chart."""

import argparse
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .lang import LANGS
from .protocol import PROFILES, PROTOCOL, Cell, Protocol, matrix
from .runner import Harness, build_argv, subprocess_runner
from .sources import BUILD_ROOT, LOCK_PATH, ROOT, SOURCES, Lock, export_argv, resolve_lock
from .variants import DIAGNOSTIC_VARIANTS, VARIANTS
from .workloads import WORKLOADS, ready_workloads

RAW_DIR = ROOT / "results" / "raw"
FIGURES_DIR = ROOT / "figures"
STATIC_DIR = ROOT / "results" / "static"
RENDER_DIR = ROOT / "results" / "render"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bench", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("lock", help="pin each showcase ref to a commit in sources.lock.json")
    sub.add_parser("prepare", help="export the pinned sources into build/")
    b = sub.add_parser("build", help="docker build variants from the pinned sources")
    b.add_argument("variants", nargs="*", metavar="VARIANT")

    r = sub.add_parser("run", help="run the cells of the matrix (defaults: the full protocol)")
    r.add_argument("--variants", nargs="+", choices=[*VARIANTS, *DIAGNOSTIC_VARIANTS])
    r.add_argument("--workloads", nargs="+", choices=list(WORKLOADS))
    r.add_argument("--profiles", nargs="+", choices=list(PROFILES))
    r.add_argument("--concurrencies", nargs="+", type=int)
    r.add_argument("--quick", action="store_true",
                   help="the compressed protocol (10 s warm-up, 15 s windows, warm containers); writes to results/quick/raw")
    r.add_argument("--runs", type=int, default=PROTOCOL.runs)
    r.add_argument("--warmup", type=int, default=PROTOCOL.warmup_s, help="seconds")
    r.add_argument("--duration", type=int, default=PROTOCOL.measured_s, help="measured seconds")
    r.add_argument("--port", type=int, default=18000, help="host port for the container")
    r.add_argument("--prefix", default="bench", help="container name prefix")
    r.add_argument("--cpuset", default=None, help="pin the container to these CPUs (--cpuset-cpus), e.g. 6,8")
    r.add_argument("--oha-cpuset", default=None, help="pin oha to these CPUs (taskset -c), disjoint from --cpuset")
    r.add_argument("--out", type=Path, default=RAW_DIR)

    q = sub.add_parser("parity", help="check that the variants compute and show the same things on every workload")
    q.add_argument("--variants", nargs="+", choices=list(VARIANTS))
    q.add_argument("--profile", default="cpu1", choices=list(PROFILES))
    q.add_argument("--port", type=int, default=18000, help="host port for the container")
    q.add_argument("--prefix", default="bench", help="container name prefix")
    q.add_argument("--cpuset", default=None, help="pin the container to these CPUs (--cpuset-cpus), e.g. 6,8")
    q.add_argument("--replays", type=int, default=50, help="times the calculate request is replayed")
    q.add_argument("--out", type=Path, default=ROOT / "results" / "parity.json")

    lk = sub.add_parser("leakcheck", help="check a running variant for request state leaking between clients")
    lk.add_argument("url", help="base URL, e.g. http://127.0.0.1:38001")
    lk.add_argument("--samples", type=int, default=20)

    v = sub.add_parser("verify", help="check opcache/JIT/caches inside a running php-fpm-tuned container")
    v.add_argument("--container", required=True)

    m = sub.add_parser("machine", help="record the machine specs and tool versions into results/machine.json")
    m.add_argument("--out", type=Path, default=ROOT / "results" / "machine.json")

    st = sub.add_parser("static", help="non-load metrics: image size, cold start, idle memory, clean build time")
    st.add_argument("what", choices=["images", "coldstart", "build", "report"])
    st.add_argument("--variants", nargs="+", choices=list(VARIANTS))
    st.add_argument("--profiles", nargs="+", choices=list(PROFILES), help="coldstart only")
    st.add_argument("--runs", type=int, default=PROTOCOL.runs)
    st.add_argument("--cpuset", default=None, help="pin the containers to these CPUs (coldstart); builds are not pinned")
    st.add_argument("--port", type=int, default=18300, help="host port for the container")
    st.add_argument("--prefix", default="bench-static", help="container name prefix")
    st.add_argument("--out", type=Path, default=STATIC_DIR)

    sm = sub.add_parser("summarize", help="raw records -> medians, spread and flags (CSV, JSON, markdown tables)")
    sm.add_argument("--raw", type=Path, default=RAW_DIR)
    sm.add_argument("--out", type=Path, default=ROOT / "results")
    sm.add_argument("--prefix", default="load-", help="output file name prefix (load-summary.csv ...)")

    an = sub.add_parser("anchor", help="compare a re-run of one variant with the original records, cell by cell")
    an.add_argument("--old", type=Path, default=RAW_DIR, help="the original records")
    an.add_argument("--new", type=Path, required=True, help="the re-run records")
    an.add_argument("--variant", default="rust", choices=list(VARIANTS))
    an.add_argument("--md", type=Path, default=ROOT / "docs" / "anchor.md")
    an.add_argument("--json", type=Path, default=ROOT / "results" / "anchor.json")

    rd = sub.add_parser("render", help="light probes of the live Render services: cold start, sequential warm latency")
    rd.add_argument("what", choices=["check", "cold", "warm", "report"])
    rd.add_argument("--idle-min", type=float, default=17, help="cold: minutes without our traffic before each probe")
    rd.add_argument("--target", type=int, default=3, help="cold: cold samples wanted per service")
    rd.add_argument("--max-rounds", type=int, default=8, help="cold: give up after this many rounds")
    rd.add_argument("-n", type=int, default=30, help="warm: sequential requests per workload and service")
    rd.add_argument("--out", type=Path, default=None, help="default: results/render/<what>.json")
    rd.add_argument("--dir", type=Path, default=RENDER_DIR, help="where the JSON records live")

    fg = sub.add_parser("figures", help="raw records + static/render results -> every figure, the cover, ALT.md and tables.md")
    fg.add_argument("--dataset", choices=["quick", "full", "full-five"], required=True)
    fg.add_argument("--results", type=Path, default=ROOT / "results", help="results directory (raw/ or quick/raw/, static/, render/)")
    fg.add_argument("--out", type=Path, default=None, help="default: figures/<dataset>")
    fg.add_argument("--lang", choices=LANGS, default="en",
                    help="language of the words and numbers in the figures; Italian outputs are written beside the English ones as <name>.it.<ext>")

    c = sub.add_parser("chart", help="raw JSON -> PNG latency chart")
    c.add_argument("--workload", default="home", choices=list(WORKLOADS))
    c.add_argument("--profile", default="cpu1", choices=list(PROFILES))
    c.add_argument("--concurrency", type=int, default=10)
    c.add_argument("--raw", type=Path, default=RAW_DIR)
    c.add_argument("--out", type=Path, default=None)
    return p


@dataclass
class Plan:
    cells: list
    protocol: Protocol


def plan_run(args) -> Plan:
    protocol = Protocol(warmup_s=args.warmup, measured_s=args.duration,
                        concurrencies=PROTOCOL.concurrencies, runs=args.runs)
    cells = list(matrix(args.variants, args.workloads, args.profiles, args.concurrencies))
    return Plan(cells, protocol)


def chart_path(args) -> Path:
    return args.out or FIGURES_DIR / f"latency-{args.workload}-{args.profile}-c{args.concurrency}.png"


def collect_versions(runner) -> dict:
    out = {}
    for tool in ("oha", "docker"):
        res = runner([tool, "--version"])
        out[tool] = res.stdout.strip() if not res.returncode else "unknown"
    return out


def parity_command(args, harness: Harness, lock: Lock) -> int:
    """Start each variant in turn, observe it, write the report; 1 when any value differs."""
    from .parity import collect, find_mismatches, render_table, write_report
    from .runner import running

    observations = {}
    for name in args.variants or list(VARIANTS):
        with running(name, args.profile, harness, lock) as base:
            observations[name] = collect(name, harness.client_factory(base), replay_times=harness.replay_times)
    mismatches = find_mismatches(observations)
    write_report(observations, mismatches, args.out, lock.commits)
    print(render_table(observations))
    for m in mismatches:
        print("MISMATCH", m)
    print("parity:", "FAILED" if mismatches else "ok", "->", args.out)
    return 1 if mismatches else 0


def quick_command(args, lock: Lock) -> int:
    from .machine import conditions
    from .matrix import quick_groups, run_groups
    from .protocol import QUICK
    from .runner import run_group

    out = args.out if args.out != RAW_DIR else ROOT / "results" / "quick" / "raw"
    harness = Harness(host_port=args.port, name_prefix=args.prefix, cpuset=args.cpuset, oha_cpuset=args.oha_cpuset,
                      provenance={"versions": collect_versions(subprocess_runner)},
                      conditions=lambda: conditions(subprocess_runner))
    groups = quick_groups(args.variants, args.workloads)
    failures = run_groups(groups, out, QUICK, lambda g: [print("saved", p, flush=True) for p in run_group(g, QUICK, harness, lock, out_dir=out)],
                          log=lambda m: print(time.strftime("%H:%M:%S"), m, flush=True))
    for g, err in failures:
        print("STILL FAILING", g, err)
    return 1 if failures else 0


def write_json(path: Path, doc: dict) -> Path:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1) + "\n")
    return path


def static_images(variants, lock: Lock, runner) -> list[dict]:
    from .static import measure_image

    return [{"variant": v, **measure_image(v, lock, runner)} for v in variants]


def static_command(args, lock: Lock) -> int:
    import json
    import time

    from . import static
    from .machine import conditions
    from .variants import get_variant

    variants = args.variants or list(VARIANTS)
    out = args.out
    if args.what == "report":
        load = lambda name: json.loads((out / f"{name}.json").read_text())
        print(static.render_tables(load("images")["images"], load("coldstart")["summary"], load("build")["summary"]))
        return 0
    now = lambda: conditions(subprocess_runner)
    if args.what == "images":
        doc = {"kind": "images", "conditions": now(), "images": static_images(variants, lock, subprocess_runner)}
    elif args.what == "coldstart":
        profiles = args.profiles or list(PROFILES)
        harness = Harness(host_port=args.port, name_prefix=args.prefix, cpuset=args.cpuset)
        runs = static.collect_runs(variants, profiles, args.runs,
                                   lambda v, p, rep: static.measure_cold_start(v, p, harness, lock), conditions=now)
        doc = {"kind": "coldstart", "cpuset": args.cpuset, "protocol": "docker run -> first 200 on /up, then on /",
               "runs": runs,
               "summary": static.summarize_runs(runs, ["up_s", "home_s", "memory_bytes", "anon_bytes"])}
    else:
        def measure(v, _profile, rep):
            r = static.time_build(v, lock, subprocess_runner, clock=time.monotonic, rep=rep,
                                  app_marker=SOURCES[get_variant(v).source].app_build_marker)
            split = r.pop("split")
            return {**r, "before_app_crate_s": split and split["before_app_crate_s"],
                    "app_crate_s": split and split["app_crate_s"]}

        runs = static.collect_runs(variants, [None], args.runs, measure, conditions=now)
        doc = {"kind": "build", "method": "docker build --no-cache --progress=plain (no --pull), throwaway tag", "runs": runs,
               "summary": static.summarize_runs(runs, ["seconds", "before_app_crate_s", "app_crate_s"])}
    print("wrote", write_json(out / f"{args.what}.json", doc))
    return 0


def render_command(args) -> int:
    import json
    import time
    from dataclasses import asdict

    from . import render
    from .http import Client
    from .workloads import get_workload, replay_check
    from urllib.parse import urlparse

    out = args.out or args.dir / f"{args.what}.json"
    clock = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    probe = lambda url, request=None: render.probe(url, request, runner=subprocess_runner, clock=clock)
    header = {"started_at": clock(), "curl": subprocess_runner(["curl", "--version"]).stdout.splitlines()[0],
              "services": render.SERVICES, "cold_threshold_s": render.COLD_THRESHOLD_S,
              "note": "egress located only through the Cloudflare colo in cf-ray; times are curl's, cumulative per request"}
    if args.what == "report":
        print(render.render_report(args.dir))
        return 0
    if args.what == "check":
        samples = {s: [asdict(probe(base + path)) for path in ("/up", "/")] for s, base in render.SERVICES.items()}
        print("wrote", write_json(out, {**header, "kind": "check", "samples": samples}))
        return 0
    if args.what == "cold":
        records = []

        def keep(record):
            records.append(record)
            print(clock(), record["service"], "round", record["round"], "idle", record["idle_s"], "cold", record["cold"],
                  "up_ttfb", record["up"].ttfb_s, flush=True)
            write_json(out, {**header, "kind": "cold", "idle_min": args.idle_min, "target": args.target,
                             "complete": False, "records": [_dump(r) for r in records]})

        done = render.cold_campaign(render.SERVICES, probe, time.sleep, time.monotonic, idle_s=args.idle_min * 60,
                                    target=args.target, max_rounds=args.max_rounds, on_record=keep)
        print("wrote", write_json(out, {**header, "kind": "cold", "idle_min": args.idle_min, "target": args.target,
                                        "complete": True, "records": [_dump(r) for r in done]}))
        return 0

    def client_for(service):
        base = render.SERVICES[service]
        return Client(base, host=urlparse(base).hostname)

    targets = render.warm_targets(client_for)
    for (service, workload), (_url, request) in targets.items():  # warm both services and check calculate is right
        if workload == "calculate":
            replay_check(client_for(service), request, 3)
    rows = render.warm_run(targets, probe, args.n)
    doc = {**header, "kind": "warm", "n": args.n, "summary": render.summarize_warm(rows),
           "samples": [{**r, "sample": asdict(r["sample"])} for r in rows]}
    print("wrote", write_json(out, doc))
    return 0


def _dump(record: dict) -> dict:
    from dataclasses import asdict

    return {**record, "up": asdict(record["up"]), "home": asdict(record["home"])}


def _lock() -> Lock:
    if not LOCK_PATH.exists():
        sys.exit("sources.lock.json is missing: run `bench lock` first")
    return Lock.load(LOCK_PATH)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "lock":
        lock = resolve_lock(subprocess_runner)
        lock.save()
        print(lock.commits)
    elif args.command == "prepare":
        lock = _lock()
        for name, commit in lock.commits.items():
            dest = BUILD_ROOT / name
            if dest.exists():
                import shutil

                shutil.rmtree(dest)
            res = subprocess_runner(export_argv(name, commit, dest))
            if res.returncode:
                sys.exit(res.stderr)
            print(f"exported {name}@{commit[:7]} -> {dest}")
    elif args.command == "build":
        lock = _lock()
        for name in args.variants or list(VARIANTS):
            print("+", " ".join(build_argv(name, lock)))
            import subprocess

            subprocess.run(build_argv(name, lock), check=True)
    elif args.command == "run":
        from .matrix import run_matrix, run_order
        from .machine import conditions
        from .runner import run_cell

        lock = _lock()
        if args.quick:
            return quick_command(args, lock)
        plan = plan_run(args)
        harness = Harness(host_port=args.port, name_prefix=args.prefix, cpuset=args.cpuset, oha_cpuset=args.oha_cpuset,
                          provenance={"versions": collect_versions(subprocess_runner)},
                          conditions=lambda: conditions(subprocess_runner))

        def run_one(cell, run):
            print("saved", run_cell(cell, run, plan.protocol, harness, lock, out_dir=args.out), flush=True)

        failures = run_matrix(run_order(plan.cells, plan.protocol), args.out, plan.protocol, run_one,
                              log=lambda m: print(time.strftime("%H:%M:%S"), m, flush=True))
        for cell, run, err in failures:
            print("STILL FAILING", cell, run, err)
        return 1 if failures else 0
    elif args.command == "parity":
        return parity_command(args, Harness(host_port=args.port, name_prefix=args.prefix, replay_times=args.replays, cpuset=args.cpuset),
                              _lock())
    elif args.command == "leakcheck":
        from .leakcheck import check_leaks, check_livewire

        findings = check_leaks(args.url, args.samples) + check_livewire(args.url)
        print("\n".join(findings) if findings else "no leaks found; livewire ok")
        return 1 if findings else 0
    elif args.command == "verify":
        import json

        from .verify import fetch_status, problems

        status = fetch_status(subprocess_runner, args.container)
        print(json.dumps(status, indent=1))
        found = problems(status)
        for line in found:
            print("PROBLEM:", line)
        return 1 if found else 0
    elif args.command == "machine":
        from .machine import collect_machine

        print("wrote", write_json(args.out, collect_machine(subprocess_runner)))
    elif args.command == "static":
        return static_command(args, _lock())
    elif args.command == "render":
        return render_command(args)
    elif args.command == "summarize":
        import json

        from .records import load_records
        from .summary import render_markdown, summarize_records, to_csv

        rows = summarize_records(load_records(args.raw))
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.prefix}summary.json").write_text(json.dumps(rows, indent=1) + "\n")
        (args.out / f"{args.prefix}summary.csv").write_text(to_csv(rows))
        (args.out / f"{args.prefix}tables.md").write_text(render_markdown(rows))
        print(f"{len(rows)} cells -> {args.out}")
    elif args.command == "anchor":
        import json

        from .anchor import anchor_report, render_anchor_markdown
        from .records import load_records

        report = anchor_report(load_records(args.old), load_records(args.new), args.variant)
        for path in (args.md, args.json):
            path.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1) + "\n")
        args.md.write_text(render_anchor_markdown(report))
        print(f"anchor {report['verdict']}: {report['failed']} of {len(report['cells'])} cells fail")
        return 1 if report["verdict"] == "FAIL" else 0
    elif args.command == "figures":
        from .figures import build_figures

        out = args.out or FIGURES_DIR / args.dataset
        for path in build_figures(args.dataset, results=args.results, out=out, lang=args.lang):
            print("wrote", path)
    elif args.command == "chart":
        from .chart import render_latency_chart
        from .records import load_records

        out = chart_path(args)
        render_latency_chart(load_records(args.raw), out, workload=args.workload, profile=args.profile,
                             concurrency=args.concurrency)
        print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
