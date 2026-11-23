"""Additive W17 APIs. Photon and endpoint policy remain explicitly opt-in."""

from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from backend.app.endpoint_policy import EndpointError, validate_and_resolve_endpoints
from backend.app.geocoding import normalize_query
from backend.app.geocoding_schemas import (
    PackCapabilitiesResponse,
    ResolveRequest,
    ResolveResponse,
    SearchResponse,
)
from backend.app.schemas import ApiErrorEnvelope

router = APIRouter(
    prefix="/api/v1",
    tags=["endpoint-discovery"],
    responses={status: {"model": ApiErrorEnvelope} for status in (404, 409, 422, 429, 503)},
)


@router.get("/geocoding/search", response_model=SearchResponse)
async def search(
    request: Request,
    data_pack: str = Query(min_length=1, max_length=100),
    q: str = Query(max_length=1000),
    limit: int = Query(default=5, ge=1, le=5),
    lang: Literal["en", "ru", "de", "nl", "fr"] = "en",
):
    try:
        query = normalize_query(q)
    except ValueError:
        raise HTTPException(422, detail={"reason_code": "invalid_query", "field": "q"}) from None
    context = request.app.state.pack_catalog.search_context(data_pack)
    if request.app.state.geocoding_error and data_pack != "dev-mini":
        raise EndpointError(503, "geocoder_configuration_invalid")
    service = request.app.state.geocoding_service
    if service is None:
        raise EndpointError(503, "geocoder_not_configured", retryable=False)
    return asdict(await service.search(context, query, lang, limit))


@router.post("/route-endpoints/resolve", response_model=ResolveResponse)
def resolve(payload: ResolveRequest, request: Request):
    snapshot = request.app.state.pack_catalog.snapshot(payload.data_pack)
    policy = request.app.state.router_registry.endpoint_policies.get(payload.data_pack)
    if policy is None:
        raise EndpointError(
            503, "endpoint_policy_unavailable", data_pack=payload.data_pack, retryable=False
        )
    return validate_and_resolve_endpoints(
        snapshot,
        payload,
        policy,
        expected_identity={
            "graph_version": payload.graph_version,
            "network_release_id": payload.network_release_id,
            "endpoint_policy_version": payload.endpoint_policy_version,
        },
    )


@router.get("/data-packs/{pack_id}/capabilities", response_model=PackCapabilitiesResponse)
async def capabilities(request: Request, pack_id: str):
    return await request.app.state.capability_service.describe(pack_id, request)
