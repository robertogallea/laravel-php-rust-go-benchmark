"""The full matrix as a resumable sequence of runs."""

import json
from pathlib import Path

from .protocol import Cell, Protocol
from .records import record_name


def run_order(cells: list[Cell], protocol: Protocol) -> list[tuple[Cell, int]]:
    """Round-robin by run index: every cell gets run 1, then every cell run 2, and so on, so slow drift of
    the machine hits all cells alike. Inside a round the variants of one (workload, profile, concurrency) are
    adjacent, so they are compared under the same conditions."""
    ordered = sorted(cells, key=lambda c: (c.profile, c.workload, c.concurrency))  # stable: variant order kept
    return [(cell, run) for run in range(1, protocol.runs + 1) for cell in ordered]


def _path(out_dir: Path, cell: Cell, run: int) -> Path:
    return Path(out_dir) / record_name({"variant": cell.variant, "workload": cell.workload, "profile": cell.profile,
                                         "concurrency": cell.concurrency, "run": run})


def is_valid_record(path: Path, cell: Cell, run: int, protocol: Protocol) -> bool:
    """A record counts as done when it parses, belongs to this cell and run, was taken with the protocol's
    durations and carries oha's numbers and the memory samples."""
    try:
        rec = json.loads(Path(path).read_text())
        meta, oha = rec["meta"], rec["oha"]
        return (meta["variant"], meta["workload"], meta["profile"], meta["concurrency"], meta["run"]) == \
               (cell.variant, cell.workload, cell.profile, cell.concurrency, run) \
               and meta["warmup_s"] == protocol.warmup_s and meta["measured_s"] == protocol.measured_s \
               and bool(rec.get("memory")) and "requestsPerSec" in oha["summary"] \
               and "p99" in oha["latencyPercentiles"] and "statusCodeDistribution" in oha
    except (OSError, ValueError, KeyError, TypeError):
        return False


def pending(order: list, out_dir: Path, protocol: Protocol) -> list:
    return [(cell, run) for cell, run in order if not is_valid_record(_path(out_dir, cell, run), cell, run, protocol)]


def run_matrix(order: list, out_dir: Path, protocol: Protocol, run_one, log=print, attempts: int = 2) -> list:
    """Run what is not yet recorded. A run that raises is retried once; one that still fails is logged and
    returned, and the matrix carries on. Returns [(cell, run, error)]."""
    todo = pending(order, out_dir, protocol)
    log(f"{len(order) - len(todo)} of {len(order)} runs already recorded, {len(todo)} to go")
    failures = []
    for i, (cell, run) in enumerate(todo, 1):
        label = f"{cell.variant} {cell.workload} {cell.profile} c{cell.concurrency} run{run}"
        for attempt in range(1, attempts + 1):
            try:
                log(f"[{i}/{len(todo)}] {label}" + (f" (retry)" if attempt > 1 else ""))
                run_one(cell, run)
                break
            except Exception as e:
                log(f"FAILED {label}: {type(e).__name__}: {e}")
                if attempt == attempts:
                    failures.append((cell, run, str(e)))
    return failures
