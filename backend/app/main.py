"""FastAPI application factory for the Python foundation."""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from backend.app.schemas import ApiErrorEnvelope, HealthLiveResponse

logger = logging.getLogger(__name__)
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,128}")
ERROR_RESPONSES = {
    403: {"model": ApiErrorEnvelope, "description": "Browser origin not allowed"},
    404: {"model": ApiErrorEnvelope, "description": "Resource not found"},
    409: {"model": ApiErrorEnvelope, "description": "Version or context conflict"},
    422: {"model": ApiErrorEnvelope, "description": "Invalid request"},
    500: {"model": ApiErrorEnvelope, "description": "Internal server error"},
    503: {"model": ApiErrorEnvelope, "description": "Required service unavailable"},
}


class RequestIdMiddleware:
    """Attach one validated request ID without BaseHTTPMiddleware buffering."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw_headers = dict(scope.get("headers", []))
        supplied = raw_headers.get(b"x-request-id", b"").decode("ascii", errors="ignore")
        request_id = supplied if REQUEST_ID_PATTERN.fullmatch(supplied) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                if not any(name.lower() == b"x-request-id" for name, _value in headers):
                    headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_request_id)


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

    from fastapi import HTTPException, Request, status
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from starlette.exceptions import HTTPException as StarletteHTTPException

    from backend.app import db
    from backend.app.api.v1.router import router as v1_router
    from backend.app.risk import build_risk_service
    from backend.app.routing import build_router_registry
    from backend.app.settings import env_value

    app = FastAPI(
        title="Freight Disruption Radar",
        version="1.0.0",
        responses=ERROR_RESPONSES,
    )
    app.state.router_registry = build_router_registry()
    app.state.risk_service = build_risk_service()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        expose_headers=["X-Scenario-Result-ID"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestIdMiddleware)

    def error_response(
        request: Request,
        *,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", uuid.uuid4().hex)
        payload = ApiErrorEnvelope.model_validate(
            {
                "error": {
                    "code": code,
                    "message": message,
                    "details": details or {},
                    "request_id": request_id,
                }
            }
        )
        return JSONResponse(
            status_code=status_code,
            content=payload.model_dump(mode="json"),
            headers={"X-Request-ID": request_id, **(headers or {})},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = [
            {"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]}
            for item in exc.errors()
        ]
        return error_response(
            request,
            status_code=422,
            code="invalid_request",
            message="Request validation failed",
            details={"errors": errors},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        code = {
            403: "forbidden",
            404: "not_found",
            409: "context_conflict",
            422: "invalid_request",
            503: "service_unavailable",
        }.get(exc.status_code, "http_error")
        if isinstance(exc.detail, dict):
            message = {
                404: "Resource not found",
                409: "Requested versions are incompatible",
                422: "Request validation failed",
                503: "Required service is unavailable",
            }.get(exc.status_code, "Request failed")
            details = exc.detail
        else:
            message = str(exc.detail)
            details = {}
        return error_response(
            request,
            status_code=exc.status_code,
            code=code,
            message=message,
            details=details,
            headers=dict(exc.headers or {}),
        )

    @app.exception_handler(db.DatabaseUnavailable)
    async def database_exception_handler(request: Request, exc: db.DatabaseUnavailable):
        logger.warning("Database dependency unavailable: %s", type(exc.__cause__).__name__)
        return error_response(
            request,
            status_code=503,
            code="service_unavailable",
            message="Database is unavailable",
        )

    @app.exception_handler(Exception)
    async def unexpected_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled API error", exc_info=exc)
        return error_response(
            request,
            status_code=500,
            code="internal_error",
            message="Internal server error",
        )

    @app.get("/health/live", response_model=HealthLiveResponse)
    def live() -> HealthLiveResponse:
        return HealthLiveResponse(status="ok")

    @app.get("/health/ready")
    def ready() -> dict[str, Any]:
        database = db.ready_status()
        registry = app.state.router_registry
        native_error = None
        try:
            registry.check_native_ready()
            native_ready = True
        except Exception as exc:  # pragma: no cover - deployment diagnostic
            native_ready = False
            native_error = type(exc).__name__

        risk_service = app.state.risk_service
        artifact_ready = hasattr(risk_service, "bundle")
        feature_source = env_value("RISK_FEATURE_SOURCE") or "json"
        repository = getattr(risk_service, "repository", None)
        postgres_features_ready = (
            feature_source != "postgres"
            or repository.__class__.__name__ == "PostgresFeatureRepository"
        )
        checks = {
            "database": database,
            "native_week7": {"ok": native_ready, "error": native_error},
            "model_artifact": {
                "ok": artifact_ready,
                "model_version": getattr(
                    getattr(risk_service, "bundle", None), "model_version", None
                ),
            },
            "feature_source": {
                "ok": postgres_features_ready,
                "source": feature_source,
            },
        }
        readiness = {
            "ok": bool(
                database["ok"] and native_ready and artifact_ready and postgres_features_ready
            ),
            "checks": checks,
        }
        if not readiness["ok"]:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=readiness,
            )
        return readiness

    from backend.app.international import router as international_router
    from backend.app.mvp import router as mvp_router
    from backend.app.route_diagnostics import router as diagnostics_router
    from backend.app.scenarios import router as scenarios_router

    app.include_router(international_router)
    app.include_router(mvp_router)
    app.include_router(scenarios_router)
    app.include_router(diagnostics_router)
    app.include_router(v1_router)

    return app


try:
    app = create_app()
except RuntimeError:
    app = None
