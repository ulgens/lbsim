"""
Internal simulation state.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RunningRequest:
    """A request currently running on a server (fcfs-exclusive: at most one per server)."""

    request_id: str
    finish_t: int
