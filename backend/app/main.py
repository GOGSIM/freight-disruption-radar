"""FastAPI application factory for the Python foundation."""

from __future__ import annotations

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

    from backend.app.api.v1.router import router as v1_router

    app = FastAPI(title="Freight Disruption Radar", version="0.0.0")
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

    app.include_router(v1_router)

    return app


try:
    app = create_app()
except RuntimeError:
    app = None
