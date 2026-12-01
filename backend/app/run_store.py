"""
Disk-backed storage for run history.

Each run is written to its own directory (named by its UUIDv7 id) under the
runs path:

    <runs_path>/<run_id>/run.jsonl
    <runs_path>/<run_id>/run_meta.json
    <runs_path>/<run_id>/servers.json
    <runs_path>/<run_id>/requests.json

This keeps a durable copy of every run (including the input snapshot used to
render the resource view) so history survives restarts, while the top-level
``run.jsonl`` / ``run_meta.json`` continue to hold only the latest run.
"""

import json
import uuid
from pathlib import Path

from app.models import RequestSpec, RunEvent, RunMeta, RunRecord, Server
from app.simulation.trace import read_trace, write_trace

TRACE_FILE = "run.jsonl"
META_FILE = "run_meta.json"
SERVERS_FILE = "servers.json"
REQUESTS_FILE = "requests.json"


def new_run_id() -> str:
    """Return a UUIDv7 run id (time-ordered, unique, and filesystem-safe)."""
    return str(uuid.uuid7())


def is_valid_run_id(run_id: str) -> bool:
    """Return True when `run_id` is a canonical UUIDv7 string."""
    try:
        parsed = uuid.UUID(run_id)
    except ValueError:
        return False
    return parsed.version == 7 and str(parsed) == run_id


def run_dir(runs_path: Path, run_id: str) -> Path:
    """Return the directory holding one run's files."""
    return runs_path / run_id


def save_run(
    runs_path: Path,
    run_id: str,
    events: list[RunEvent],
    meta: RunMeta,
    servers: list[Server],
    requests: list[RequestSpec],
) -> None:
    """Persist a run's trace, metadata, and input snapshot under its run directory."""
    directory = run_dir(runs_path, run_id)
    write_trace(directory / TRACE_FILE, events)
    (directory / META_FILE).write_text(meta.model_dump_json(indent=2), encoding="utf-8")
    (directory / SERVERS_FILE).write_text(
        json.dumps([server.model_dump() for server in servers], indent=2), encoding="utf-8"
    )
    (directory / REQUESTS_FILE).write_text(
        json.dumps([request.model_dump() for request in requests], indent=2), encoding="utf-8"
    )


def list_runs(runs_path: Path) -> list[RunRecord]:
    """List all persisted runs, newest first."""
    if not runs_path.is_dir():
        return []

    records: list[RunRecord] = []
    for entry in runs_path.iterdir():
        if not entry.is_dir() or not is_valid_run_id(entry.name):
            continue
        meta = read_run_meta(runs_path, entry.name)
        if meta is None:
            continue
        records.append(_to_record(entry.name, meta))

    records.sort(key=lambda record: record.id, reverse=True)
    return records


def read_run_meta(runs_path: Path, run_id: str) -> RunMeta | None:
    """Read one run's metadata, or None when it doesn't exist."""
    path = run_dir(runs_path, run_id) / META_FILE
    if not path.is_file():
        return None
    return RunMeta.model_validate_json(path.read_text(encoding="utf-8"))


def read_run_events(runs_path: Path, run_id: str) -> list[RunEvent] | None:
    """Read one run's trace, or None when it doesn't exist."""
    path = run_dir(runs_path, run_id) / TRACE_FILE
    if not path.is_file():
        return None
    return read_trace(path)


def read_run_servers(runs_path: Path, run_id: str) -> list[Server] | None:
    """Read one run's server snapshot, or None when it doesn't exist."""
    path = run_dir(runs_path, run_id) / SERVERS_FILE
    if not path.is_file():
        return None
    return [Server.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def read_run_requests(runs_path: Path, run_id: str) -> list[RequestSpec] | None:
    """Read one run's request snapshot, or None when it doesn't exist."""
    path = run_dir(runs_path, run_id) / REQUESTS_FILE
    if not path.is_file():
        return None
    return [RequestSpec.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def _to_record(run_id: str, meta: RunMeta) -> RunRecord:
    return RunRecord(
        id=run_id,
        generated_at=meta.generated_at,
        fingerprint=meta.fingerprint,
        event_count=meta.event_count,
        summary=meta.summary,
    )
