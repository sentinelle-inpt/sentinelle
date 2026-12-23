"""FastAPI application (owner: M1). Swagger UI: http://localhost:8000/docs"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import agents, auth, executions, fx, projects
from .core.config import settings
from .core.db import check_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    check_database()
    yield


app = FastAPI(title="Sentinelle API", version="2.0.0a0", lifespan=lifespan,
              description="Competitive Intelligence platform — projects, executions, results.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(executions.router)
app.include_router(fx.router)
app.include_router(agents.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
