"""
FastAPI application entrypoint.
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.api.runs import router as runs_router
from app.api.servers import router as servers_router
from app.api.system import router as system_router
from app.config import get_settings
from app.errors import ConflictError, InputError, NotFoundError
from app.loaders import load_servers_file
from app.redis_store import ServerStore

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.settings = settings
    app.state.run_lock = asyncio.Lock()
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    store = ServerStore(client)
    app.state.store = store

    servers_file = load_servers_file(settings.servers_path)
    if servers_file is not None:
        added = await store.seed(servers_file.servers)
        logger.info("Seeded %d server(s) from %s", added, settings.servers_path)

    yield
    await client.aclose()


app = FastAPI(title="LBSim Backend", version="0.1.0", lifespan=lifespan)

# Permissive CORS for local development
# TODO: Should be optimized for production setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotFoundError)
async def not_found_handler(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(ConflictError)
async def conflict_handler(_request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(InputError)
async def input_error_handler(_request: Request, exc: InputError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


app.include_router(servers_router, prefix="/api")
app.include_router(system_router, prefix="/api")
app.include_router(runs_router, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, str]:
    """
    Liveness probe
    """

    return {"status": "OK"}
