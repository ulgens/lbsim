"""
Internal simulation state.
"""

from dataclasses import dataclass


@dataclass
class RunningRequest:
    """A request currently running on a server."""

    request_id: str
    remaining_work: int
    mem_mb: int
