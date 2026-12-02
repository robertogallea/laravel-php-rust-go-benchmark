"""Parity check: do the variants do the same work on the four workloads?

Runs each workload's fixed request against a variant, records status, response size and the value a visitor
reads back (computed code, decoded fields, people rows), and compares it with what the codice fiscale rules
and the seeded data require. A variant that disagrees is a mismatch.
"""

import json
from pathlib import Path

from .workloads import WORKLOADS, replay_check


def collect(variant: str, client, *, replay_times: int = 50) -> dict:
    """Observe every workload on one running variant (`client` talks to its container)."""
    out = {}
    for name, workload in WORKLOADS.items():
        request = workload.request(variant, client)
        response = client.send(request)
        entry = {"status": response.status, "bytes": response.size, "method": request.method, "path": request.path}
        if workload.observe:
            entry["observed"] = workload.observe(response.body)
        if workload.prepare:
            try:
                entry["replays"] = replay_check(client, request, replay_times)
            except AssertionError as e:  # a report names it; it does not abort the other variants
                entry["replays"], entry["replay_error"] = 0, str(e)
        out[name] = entry
    return out


def find_mismatches(observations: dict) -> list[str]:
    problems = []
    for variant, workloads in observations.items():
        for name, entry in workloads.items():
            if not 200 <= entry["status"] < 300:
                problems.append(f"{variant} {name}: status {entry['status']}")
            if entry.get("replay_error"):
                problems.append(f"{variant} {name}: replay failed, {entry['replay_error']}")
            workload = WORKLOADS[name]
            if workload.observe and entry.get("observed") != workload.expected:
                problems.append(f"{variant} {name}: got {entry.get('observed')!r}, expected {workload.expected!r}")
    return problems


def render_table(observations: dict) -> str:
    variants = list(observations)
    lines = ["| workload | " + " | ".join(variants) + " |", "|---|" + "---|" * len(variants)]
    for name in WORKLOADS:
        cells = [f"{observations[v][name]['bytes']:,} B" for v in variants]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_report(observations: dict, mismatches: list[str], path: Path, commits: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"commits": commits, "variants": observations, "mismatches": mismatches},
                               indent=1, sort_keys=True) + "\n")
