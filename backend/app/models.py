"""
Domain models for the load balancer simulation.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Strategy = Literal["fcfs-exclusive"]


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

    @model_validator(mode="after")
    def _check_unique_ids(self) -> "ServersFile":
        ids = [server.id for server in self.servers]
        if len(ids) != len(set(ids)):
            raise ValueError("server ids must be unique")
        return self


class RequestSpec(BaseModel):
    """A request row from requests.csv."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(min_length=1)
    t: int = Field(ge=0)
    work_units: int = Field(gt=0)
    mem_mb: int = Field(gt=0)


class SimConfig(BaseModel):
    """Immutable engine configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tick_seconds: int = Field(default=1, gt=0)
    max_ticks: int = Field(gt=0)
    strategy: Strategy = "fcfs-exclusive"


class RunEvent(BaseModel):
    """A single simulation event emitted to run.jsonl."""

    model_config = ConfigDict(extra="forbid")

    t: int = Field(ge=0)
    event: Literal["REQUEST_ARRIVED", "REQUEST_STARTED", "REQUEST_FINISHED", "REQUEST_DROPPED"]
    request_id: str = Field(min_length=1)
    server_id: str | None = None


class RunSummary(BaseModel):
    """Summary of a simulation run (mirrors the validator's summary)."""

    model_config = ConfigDict(extra="forbid")

    total_requests: int
    started: int
    finished: int
    dropped: int


class RunMeta(BaseModel):
    """Metadata for the latest run (stored in run_meta.json, never in run.jsonl)."""

    model_config = ConfigDict(extra="forbid")

    generated_at: str
    fingerprint: str
    event_count: int
    summary: RunSummary


class RunRecord(BaseModel):
    """A persisted historical run: the RunMeta fields plus a unique UUIDv7 id."""

    model_config = ConfigDict(extra="forbid")

    id: str
    generated_at: str
    fingerprint: str
    event_count: int
    summary: RunSummary
