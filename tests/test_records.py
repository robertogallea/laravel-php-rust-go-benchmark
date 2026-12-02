import json
from datetime import datetime, timezone

from bench.protocol import Cell
from bench.records import build_record, load_records, write_record

CELL = Cell("rust", "home", "cpu1", 10)
PROVENANCE = {"sources": {"rust-showcase": {"commit": "7f59eb9"}}, "versions": {"oha": "1.17.0"}}
OHA = {"summary": {"requestsPerSec": 1.0}}
NOW = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


def test_record_carries_the_cell_run_index_provenance_and_raw_oha_output():
    rec = build_record(CELL, 2, OHA, PROVENANCE, measured_s=60, warmup_s=30, now=NOW)
    assert rec["meta"]["variant"] == "rust"
    assert rec["meta"]["workload"] == "home"
    assert rec["meta"]["profile"] == "cpu1"
    assert rec["meta"]["concurrency"] == 10
    assert rec["meta"]["run"] == 2
    assert rec["meta"]["measured_s"] == 60
    assert rec["meta"]["timestamp"] == "2026-12-02T10:00:00+00:00"
    assert rec["meta"]["sources"]["rust-showcase"]["commit"] == "7f59eb9"
    assert rec["meta"]["versions"]["oha"] == "1.17.0"
    assert rec["oha"] == OHA


def test_write_then_load_roundtrips_and_names_files_by_cell(tmp_path):
    rec = build_record(CELL, 1, OHA, PROVENANCE, measured_s=60, warmup_s=30, now=NOW)
    path = write_record(tmp_path, rec)
    assert path.name == "rust__home__cpu1__c10__run1.json"
    assert json.loads(path.read_text())["meta"]["run"] == 1
    assert load_records(tmp_path) == [rec]


def test_rewriting_the_same_run_replaces_the_file(tmp_path):
    rec = build_record(CELL, 1, OHA, PROVENANCE, measured_s=60, warmup_s=30, now=NOW)
    write_record(tmp_path, rec)
    write_record(tmp_path, rec)
    assert len(load_records(tmp_path)) == 1


def test_load_records_of_a_missing_directory_is_empty(tmp_path):
    assert load_records(tmp_path / "nope") == []
