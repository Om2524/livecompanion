"""FastAPI application entry."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from planner import router as planner_router
from realtime import get_realtime_manager, router as realtime_router
from session import router as session_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Live Companion Backend", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url, "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(planner_router)
    app.include_router(session_router)
    app.include_router(realtime_router)

    @app.get("/")
    async def root() -> dict:
        return {
            "service": "live-companion-backend",
            "version": "0.1.0",
            "endpoints": [
                "/planner/skills",
                "/planner/extract-intent",
                "/planner/build-workflow",
                "/planner/next-action",
                "/planner/build-prompt",
                "/planner/evaluate",
                "/planner/replan",
                "/sessions",
                "/sessions/{id}",
                "/sessions/{id}/next-action",
                "/sessions/{id}/browser-step",
                "/sessions/{id}/evaluate",
                "/sessions/{id}/end",
                "/realtime/config",
            ],
        }

    @app.get("/realtime/config")
    async def realtime_config() -> dict:
        mgr = get_realtime_manager()
        return {
            "model": mgr.get_model(),
            "voice": "alloy",
            "system_prompt": mgr.get_system_prompt(),
            "tools": mgr.get_tools(),
        }

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()