"""
Run execution and results endpoints.
"""

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from app import run_store
from app.config import Settings
from app.dependencies import get_run_lock, get_settings, get_store
from app.errors import NotFoundError
from app.loaders import load_config, load_requests
from app.models import RequestSpec, RunEvent, RunMeta, RunRecord, Server, SimConfig
from app.redis_store import ServerStore
from app.simulation.engine import Simulator, summarize
from app.simulation.trace import read_trace, write_trace

router = APIRouter(prefix="/runs", tags=["runs"])

SettingsDep = Annotated[Settings, Depends(get_settings)]
StoreDep = Annotated[ServerStore, Depends(get_store)]
LockDep = Annotated[asyncio.Lock, Depends(get_run_lock)]


def _fingerprint(servers: list[Server], requests: list[RequestSpec], config: SimConfig) -> str:
    payload = {
        "servers": [server.model_dump() for server in servers],
        "requests": [request.model_dump() for request in requests],
        "config": config.model_dump(),
    }
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _read_run_meta(path: Path) -> RunMeta | None:
    if not path.is_file():
        return None
    return RunMeta.model_validate_json(path.read_text(encoding="utf-8"))


def _write_run_meta(path: Path, meta: RunMeta) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(meta.model_dump_json(indent=2), encoding="utf-8")


@router.post("")
async def create_run(settings: SettingsDep, store: StoreDep, lock: LockDep) -> dict:
    """Run the simulation on the current inputs, overwrite run.jsonl, and persist history."""
    async with lock:
        servers = await store.list()
        requests = load_requests(settings.requests_path)
        config = load_config(settings)

        events = Simulator().run(servers, requests, config)
        write_trace(settings.run_path, events)

        generated_at = datetime.now(UTC)
        meta = RunMeta(
            generated_at=generated_at.isoformat(),
            fingerprint=_fingerprint(servers, requests, config),
            event_count=len(events),
            summary=summarize(events),
        )
        _write_run_meta(settings.run_meta_path, meta)

        run_id = run_store.new_run_id()
        run_store.save_run(settings.runs_path, run_id, events, meta, servers, requests)

    return {"id": run_id, "summary": meta.summary.model_dump(), "event_count": meta.event_count}


@router.get("/latest", response_model=RunMeta)
async def get_latest(settings: SettingsDep) -> RunMeta:
    """Return the latest run's summary, event count, timestamp, and input fingerprint."""
    meta = _read_run_meta(settings.run_meta_path)
    if meta is None:
        raise NotFoundError("no run yet")
    return meta


@router.get("/latest/events")
async def get_latest_events(
    settings: SettingsDep,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Return a page of trace rows from the latest run, in file order."""
    if not settings.run_path.is_file():
        raise NotFoundError("no run yet")
    events = read_trace(settings.run_path)
    page = events[offset : offset + limit]
    return {
        "items": [event.model_dump(exclude_none=True) for event in page],
        "total": len(events),
    }


@router.get("/latest/download")
async def get_latest_download(settings: SettingsDep) -> FileResponse:
    """Return the raw run.jsonl as a downloadable attachment."""
    if not settings.run_path.is_file():
        raise NotFoundError("no run yet")
    return FileResponse(
        settings.run_path,
        media_type="application/x-ndjson",
        filename="run.jsonl",
    )


@router.get("", response_model=list[RunRecord])
async def list_run_history(settings: SettingsDep) -> list[RunRecord]:
    """List all persisted runs, newest first."""
    return run_store.list_runs(settings.runs_path)


def _get_run_record(settings: Settings, run_id: str) -> RunRecord:
    if not run_store.is_valid_run_id(run_id):
        raise NotFoundError("run not found")
    meta = run_store.read_run_meta(settings.runs_path, run_id)
    if meta is None:
        raise NotFoundError("run not found")
    return RunRecord(
        id=run_id,
        generated_at=meta.generated_at,
        fingerprint=meta.fingerprint,
        event_count=meta.event_count,
        summary=meta.summary,
    )


def _get_run_events(settings: Settings, run_id: str) -> list[RunEvent]:
    if not run_store.is_valid_run_id(run_id):
        raise NotFoundError("run not found")
    events = run_store.read_run_events(settings.runs_path, run_id)
    if events is None:
        raise NotFoundError("run not found")
    return events


@router.get("/{run_id}", response_model=RunRecord)
async def get_run(run_id: str, settings: SettingsDep) -> RunRecord:
    """Return a single persisted run's metadata."""
    return _get_run_record(settings, run_id)


@router.get("/{run_id}/events")
async def get_run_events(
    run_id: str,
    settings: SettingsDep,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Return a page of trace rows from a persisted run, in file order."""
    events = _get_run_events(settings, run_id)
    page = events[offset : offset + limit]
    return {
        "items": [event.model_dump(exclude_none=True) for event in page],
        "total": len(events),
    }


@router.get("/{run_id}/download")
async def get_run_download(run_id: str, settings: SettingsDep) -> FileResponse:
    """Return a persisted run's raw run.jsonl as a downloadable attachment."""
    if not run_store.is_valid_run_id(run_id):
        raise NotFoundError("run not found")
    path = run_store.run_dir(settings.runs_path, run_id) / run_store.TRACE_FILE
    if not path.is_file():
        raise NotFoundError("run not found")
    return FileResponse(
        path,
        media_type="application/x-ndjson",
        filename=f"run-{run_id}.jsonl",
    )


@router.get("/{run_id}/servers", response_model=list[Server])
async def get_run_servers(run_id: str, settings: SettingsDep) -> list[Server]:
    """Return the server snapshot used for a persisted run."""
    if not run_store.is_valid_run_id(run_id) or run_store.read_run_meta(settings.runs_path, run_id) is None:
        raise NotFoundError("run not found")
    return run_store.read_run_servers(settings.runs_path, run_id) or []


@router.get("/{run_id}/requests", response_model=list[RequestSpec])
async def get_run_requests(run_id: str, settings: SettingsDep) -> list[RequestSpec]:
    """Return the request snapshot used for a persisted run."""
    if not run_store.is_valid_run_id(run_id) or run_store.read_run_meta(settings.runs_path, run_id) is None:
        raise NotFoundError("run not found")
    return run_store.read_run_requests(settings.runs_path, run_id) or []
