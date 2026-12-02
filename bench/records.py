"""Raw run records: oha's JSON plus the metadata that identifies the run."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .protocol import Cell


def build_record(cell: Cell, run: int, oha: dict, provenance: dict, *, measured_s: int, warmup_s: int, now=None,
                 memory: dict | None = None, idle: dict | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    meta = {
        "variant": cell.variant,
        "workload": cell.workload,
        "profile": cell.profile,
        "concurrency": cell.concurrency,
        "run": run,
        "warmup_s": warmup_s,
        "measured_s": measured_s,
        "timestamp": now.isoformat(),
        **provenance,
    }
    return {"meta": meta, "oha": oha, "memory": memory, "idle": idle}


def record_name(meta: dict) -> str:
    return f"{meta['variant']}__{meta['workload']}__{meta['profile']}__c{meta['concurrency']}__run{meta['run']}.json"


def write_record(directory: Path, record: dict) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / record_name(record["meta"])
    path.write_text(json.dumps(record, indent=1) + "\n")
    return path


def load_records(directory: Path) -> list[dict]:
    directory = Path(directory)
    if not directory.is_dir():
        return []
    return [json.loads(p.read_text()) for p in sorted(directory.glob("*.json"))]
