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

from app.config import Settings
from app.dependencies import get_run_lock, get_settings, get_store
from app.errors import NotFoundError
from app.loaders import load_config, load_requests
from app.models import RequestSpec, RunMeta, Server, SimConfig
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
    """Run the simulation on the current inputs and overwrite run.jsonl atomically."""
    async with lock:
        servers = await store.list()
        requests = load_requests(settings.requests_path)
        config = load_config(settings)

        events = Simulator().run(servers, requests, config)
        write_trace(settings.run_path, events)

        meta = RunMeta(
            generated_at=datetime.now(UTC).isoformat(),
            fingerprint=_fingerprint(servers, requests, config),
            event_count=len(events),
            summary=summarize(events),
        )
        _write_run_meta(settings.run_meta_path, meta)

    return {"summary": meta.summary.model_dump(), "event_count": meta.event_count}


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
