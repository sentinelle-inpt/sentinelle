"""FastAPI application (owner: P1). Swagger UI: http://localhost:8000/docs"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, executions, projects
from .core.config import settings
from .core.db import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Sentinelle API", version="1.0.0", lifespan=lifespan,
              description="Competitive Intelligence platform — projects, executions, results.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(executions.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
