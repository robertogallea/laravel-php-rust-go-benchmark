"""Medians and run-to-run spread per cell of the matrix, derived from the raw records."""

import csv
import io
import statistics
from collections import defaultdict

from .results import parse_oha

MIB = 1024 * 1024
# A cell is flagged when (max - min) / median exceeds this for throughput or p99 latency across its runs.
SPREAD_FLAG = 0.2


def _spread(values: list[float]) -> float:
    med = statistics.median(values)
    return (max(values) - min(values)) / med if med else 0.0


def summarize_records(records: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in records:
        m = r["meta"]
        groups[(m["workload"], m["profile"], m["concurrency"], m["variant"])].append(r)
    rows = []
    for (workload, profile, concurrency, variant), runs in sorted(groups.items()):
        stats = [parse_oha(r["oha"]) for r in runs]
        mem = [r["memory"] for r in runs]
        med = lambda xs: statistics.median(xs)
        timed = [s for s in stats if s.p50_ms is not None]  # a stalled window has no latencies
        rps, p99 = [s.rps for s in stats], [s.p99_ms for s in timed]
        row = {"workload": workload, "profile": profile, "concurrency": concurrency, "variant": variant,
               "runs": len(runs), "stalled_runs": len(stats) - len(timed),
               "p50_ms": med([s.p50_ms for s in timed]), "p95_ms": med([s.p95_ms for s in timed]), "p99_ms": med(p99),
               "rps": med(rps), "rps_min": min(rps), "rps_max": max(rps), "rps_spread": _spread(rps),
               "p99_min_ms": min(p99), "p99_max_ms": max(p99), "p99_spread": _spread(p99),
               "anon_mean_mib": med([m["anon_mean_bytes"] for m in mem]) / MIB,
               "anon_peak_mib": med([m["anon_peak_bytes"] for m in mem]) / MIB,
               "usage_mean_mib": med([m["usage_mean_bytes"] for m in mem]) / MIB,
               "usage_peak_mib": med([m["usage_peak_bytes"] for m in mem]) / MIB,
               "cpu_seconds": med([m.get("cpu_seconds", 0) for m in mem]),
               "bytes_per_response": med([s.bytes_per_response for s in timed]),
               "responses": sum(s.responses for s in stats),
               "non_2xx": sum(s.non_2xx for s in stats), "errors": sum(s.errors for s in stats),
               "aborted": sum(s.aborted for s in stats)}
        row["flag"] = row["stalled_runs"] > 0 or row["rps_spread"] > SPREAD_FLAG or row["p99_spread"] > SPREAD_FLAG
        rows.append(row)
    return rows


def to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return out.getvalue()


def _fmt_ms(ms: float) -> str:
    return f"{ms:,.0f}" if ms >= 100 else f"{ms:.1f}"


def render_markdown(rows: list[dict]) -> str:
    """One table per workload and profile. A `*` after the throughput marks a cell whose runs spread more than
    SPREAD_FLAG (see the spread columns)."""
    out = []
    for (workload, profile) in sorted({(r["workload"], r["profile"]) for r in rows}):
        out += [f"### {workload}, {profile}", "",
                "| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in (r for r in rows if (r["workload"], r["profile"]) == (workload, profile)):
            out.append(f"| {r['concurrency']} | {r['variant']} | {r['rps']:,.1f}{'*' if r['flag'] else ''} | {_fmt_ms(r['p50_ms'])} "
                       f"| {_fmt_ms(r['p95_ms'])} | {_fmt_ms(r['p99_ms'])} | {r['anon_mean_mib']:.0f} / {r['anon_peak_mib']:.0f} "
                       f"| {r['non_2xx']} | {r['errors']} | {r['aborted']} | {r['rps_min']:,.1f}-{r['rps_max']:,.1f} "
                       f"| {_fmt_ms(r['p99_min_ms'])}-{_fmt_ms(r['p99_max_ms'])} |")
        out.append("")
    out.append(f"`*` marks a cell whose three runs spread by more than {SPREAD_FLAG:.0%} of the median in throughput or p99 latency (max minus min, divided by the median).")
    return "\n".join(out) + "\n"
