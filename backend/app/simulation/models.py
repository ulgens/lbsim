"""
Internal simulation state.
"""

from dataclasses import dataclass


@dataclass
class RunningRequest:
    """A request currently executing on a server (several may run concurrently)."""

    request_id: str
    start_t: int
    mem_mb: int
    remaining_work: int
