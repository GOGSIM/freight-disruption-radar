"""FastAPI application factory for the Python foundation."""

from __future__ import annotations

from typing import Any

from backend.app.schemas import HealthLiveResponse


def create_app():
    """Create the API app once backend dependencies are installed."""
    try:
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "FastAPI is an optional bootstrap dependency. "
            "Install backend extras before running the API."
        ) from exc

    from fastapi import HTTPException, status

    from backend.app import db
    from backend.app.api.v1.router import router as v1_router
    from backend.app.risk import build_risk_service
    from backend.app.routing import build_router_registry

    app = FastAPI(title="Freight Disruption Radar", version="0.0.0")
    app.state.router_registry = build_router_registry()
    app.state.risk_service = build_risk_service()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health/live", response_model=HealthLiveResponse)
    def live() -> HealthLiveResponse:
        return HealthLiveResponse(status="ok")

    @app.get("/health/ready")
    def ready() -> dict[str, Any]:
        readiness = db.ready_status()
        if not readiness["ok"]:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=readiness,
            )
        return readiness

    from backend.app.mvp import router as mvp_router

    app.include_router(mvp_router)
    app.include_router(v1_router)

    return app


try:
    app = create_app()
except RuntimeError:
    app = None
