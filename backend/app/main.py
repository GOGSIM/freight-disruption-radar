"""Minimal FastAPI application factory for Week 0 bootstrap."""


def create_app():
    """Create the API app once backend dependencies are installed."""
    try:
        from fastapi import FastAPI
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "FastAPI is an optional bootstrap dependency. "
            "Install backend extras before running the API."
        ) from exc

    app = FastAPI(title="Freight Disruption Radar", version="0.0.0")

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    return app


try:
    app = create_app()
except RuntimeError:
    app = None

