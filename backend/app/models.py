"""
Domain models for the load balancer simulation.
"""

from pydantic import BaseModel, ConfigDict, Field


class Server(BaseModel):
    """A server in the cluster."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    cpu_units_per_tick: int = Field(gt=0)
    mem_mb: int = Field(gt=0)
    rate_limit_per_sec: int = Field(ge=1)


class ServersFile(BaseModel):
    """Seed file structure: a tick length plus the server list."""

    model_config = ConfigDict(extra="forbid")

    tick_seconds: int = Field(gt=0)
    servers: list[Server]
