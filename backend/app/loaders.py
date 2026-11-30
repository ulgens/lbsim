"""
Load seed/input data from files.
"""

import json
from pathlib import Path

from app.models import ServersFile


def load_servers_file(path: Path) -> ServersFile | None:
    """Load a servers seed file, or return None when it doesn't exist."""
    if not path.is_file():
        return None
    return ServersFile.model_validate(json.loads(path.read_text()))
