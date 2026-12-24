"""FastAPI application (owner: M1). Swagger UI: http://localhost:8000/docs"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import agents, alerts, auth, dashboards, documents, executions, fx, projects, sources
from .core.config import settings
from .core.db import check_database


async def _tick() -> None:
    from .agents import recover
    from .delivery import tick as send_messages
    from .documents import purge_all
    from .scheduling import tick
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(tick)
            await asyncio.to_thread(purge_all)
            await asyncio.to_thread(send_messages)
            await asyncio.to_thread(recover)
        except Exception:
            logging.getLogger("sentinelle").exception("the schedule tick failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    check_database()
    ticker = asyncio.create_task(_tick()) if settings.celery_eager else None      # no-Docker mode has no beat process
    yield
    if ticker:
        ticker.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await ticker


app = FastAPI(title="Sentinelle API", version="2.0.0a0", lifespan=lifespan,
              description="Competitive Intelligence platform — projects, executions, results.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(executions.router)
app.include_router(fx.router)
app.include_router(agents.router)
app.include_router(sources.router)
app.include_router(documents.router)
app.include_router(alerts.router)
app.include_router(dashboards.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
