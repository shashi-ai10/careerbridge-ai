"""CareerBridge FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import admin, auth, evidence, interviews, jobs, learning, system
from app.core.config import get_settings
from app.core.database import Base, engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure database tables exist cleanly without inventing fake student/employer records
    Base.metadata.create_all(bind=engine)
    # Safe SQLite column migration for P1.1 mastery columns on existing DBs
    if engine.dialect.name == "sqlite":
        from sqlalchemy import text
        with engine.begin() as conn:
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(topic_mastery)")).fetchall()}
            if cols and "first_attempt_accuracy_pct" not in cols:
                conn.execute(text("ALTER TABLE topic_mastery ADD COLUMN first_attempt_accuracy_pct FLOAT NOT NULL DEFAULT 0.0"))
            if cols and "latest_attempt_accuracy_pct" not in cols:
                conn.execute(text("ALTER TABLE topic_mastery ADD COLUMN latest_attempt_accuracy_pct FLOAT NOT NULL DEFAULT 0.0"))
            ia_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(interview_attempts)")).fetchall()}
            if ia_cols and "parent_attempt_id" not in ia_cols:
                conn.execute(text("ALTER TABLE interview_attempts ADD COLUMN parent_attempt_id INTEGER"))
    settings = get_settings()
    try:
        settings.upload_path.mkdir(parents=True, exist_ok=True)
        settings.export_path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CareerBridge API",
        description="AI Career Readiness & Evidence Intelligence Platform (Nexus AI Powered)",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_prefix = "/api/v1"
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(evidence.router, prefix=api_prefix)
    app.include_router(jobs.router, prefix=api_prefix)
    app.include_router(learning.router, prefix=api_prefix)
    app.include_router(interviews.router, prefix=api_prefix)
    app.include_router(system.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)

    @app.get("/api/v1/health", tags=["Health"])
    def health_check():
        return {"status": "ok"}

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"detail": f"Internal server error: {type(exc).__name__}: {exc}"},
        )

    return app


app = create_app()
