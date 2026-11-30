"""
Write and read the run.jsonl trace.
"""

import json
import os
from pathlib import Path

from app.models import RunEvent


def serialize_event(event: RunEvent) -> str:
    """Serialize one event as a compact single-line JSON object."""
    return json.dumps(event.model_dump(exclude_none=True), separators=(",", ":"))


def write_trace(path: Path, events: list[RunEvent]) -> None:
    """Atomically write events to `path` as JSONL (one object per line, LF endings)."""
    content = "".join(f"{serialize_event(event)}\n" for event in events)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def read_trace(path: Path) -> list[RunEvent]:
    """Read events back from a JSONL trace file (blank lines ignored)."""
    events: list[RunEvent] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            events.append(RunEvent.model_validate_json(line))
    return events
