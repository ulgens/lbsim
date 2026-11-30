"""
Load seed/input data from files.
"""

import csv
import json
from pathlib import Path

from pydantic import ValidationError

from app.config import Settings
from app.errors import InputError
from app.models import RequestSpec, ServersFile, SimConfig


def load_servers_file(path: Path) -> ServersFile | None:
    """Load a servers seed file, or return None when it doesn't exist."""
    if not path.is_file():
        return None
    return ServersFile.model_validate(json.loads(path.read_text()))


def load_requests(path: Path) -> list[RequestSpec]:
    """Load requests.csv, sorted deterministically by (t, request_id)."""
    required = {"t", "request_id", "work_units", "mem_mb"}

    with path.open(newline="") as file:
        reader = csv.DictReader(file)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise InputError(f"{path}: missing columns {sorted(missing)}")

        requests: list[RequestSpec] = []
        for line_number, row in enumerate(reader, start=2):
            try:
                requests.append(RequestSpec.model_validate(row))
            except ValidationError as exc:
                raise InputError(f"{path}:{line_number}: {exc}") from exc

    request_ids = [request.request_id for request in requests]
    if len(request_ids) != len(set(request_ids)):
        raise InputError(f"{path}: duplicate request_id")

    return sorted(requests, key=lambda request: (request.t, request.request_id))


def load_config(settings: Settings) -> SimConfig:
    """Build the immutable engine configuration from settings."""
    return SimConfig(
        tick_seconds=settings.tick_seconds,
        max_ticks=settings.max_ticks,
        strategy=settings.strategy,
    )
