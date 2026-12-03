"""The anchor check: the same variant re-run in a later session, compared cell by cell with the original records."""

from .summary import summarize_records

TOLERANCE_PCT = 10
FLAGGED_TOLERANCE_PCT = 20


def anchor_report(old_records: list[dict], new_records: list[dict], variant: str = "rust") -> dict:
    """Per cell of `variant` in the original records: old and new median req/s, deviation, threshold and verdict.
    A cell flagged for spread in the original gets the wider tolerance. A cell without new records fails."""
    pick = lambda records: [r for r in records if r["meta"]["variant"] == variant]
    key = lambda row: (row["workload"], row["profile"], row["concurrency"])
    new_rows = {key(r): r for r in summarize_records(pick(new_records))}
    cells = []
    for old in summarize_records(pick(old_records)):
        new = new_rows.get(key(old))
        threshold = FLAGGED_TOLERANCE_PCT if old["flag"] else TOLERANCE_PCT
        deviation = None if new is None else (new["rps"] - old["rps"]) / old["rps"] * 100
        cells.append({"workload": old["workload"], "profile": old["profile"], "concurrency": old["concurrency"],
                      "old_rps": old["rps"], "new_rps": None if new is None else new["rps"],
                      "deviation_pct": deviation, "old_flagged": old["flag"], "threshold_pct": threshold,
                      "verdict": "PASS" if deviation is not None and abs(deviation) <= threshold else "FAIL"})
    failed = [c for c in cells if c["verdict"] == "FAIL"]
    return {"variant": variant, "tolerance_pct": TOLERANCE_PCT, "flagged_tolerance_pct": FLAGGED_TOLERANCE_PCT,
            "cells": cells, "failed": len(failed), "verdict": "FAIL" if failed or not cells else "PASS"}


def render_anchor_markdown(report: dict) -> str:
    out = ["| workload | profile | c | old req/s | new req/s | deviation | threshold | verdict |",
           "|---|---|---|---|---|---|---|---|"]
    for c in report["cells"]:
        new = "missing" if c["new_rps"] is None else f"{c['new_rps']:.1f}"
        dev = "n/a" if c["deviation_pct"] is None else f"{c['deviation_pct']:+.1f}%"
        out.append(f"| {c['workload']} | {c['profile']} | {c['concurrency']} | {c['old_rps']:.1f} | {new} | {dev} "
                   f"| {c['threshold_pct']}%{'*' if c['old_flagged'] else ''} | {c['verdict']} |")
    out += ["", f"Verdict: {report['verdict']} ({len(report['cells']) - report['failed']} of {len(report['cells'])} cells pass)"]
    return "\n".join(out) + "\n"
