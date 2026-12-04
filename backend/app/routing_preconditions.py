"""Optional resolve-to-route identity preconditions, shared by both HTTP routes."""

from fastapi import Header, HTTPException

from backend.app.schemas import _is_canonical_int64_string


def routing_preconditions(
    graph: str | None = Header(
        None, alias="If-Routing-Graph-Version", min_length=1, max_length=200
    ),
    release: str | None = Header(
        None, alias="If-Routing-Network-Release", min_length=1, max_length=20
    ),
    policy: str | None = Header(
        None, alias="If-Endpoint-Policy-Version", min_length=1, max_length=200
    ),
):
    values = {
        "graph_version": graph,
        "network_release_id": release,
        "endpoint_policy_version": policy,
    }
    if any(
        v is not None and (not v.strip() or any(ord(c) < 32 for c in v)) for v in values.values()
    ):
        raise HTTPException(422, detail={"reason_code": "invalid_routing_precondition"})
    if release is not None and (not _is_canonical_int64_string(release) or int(release) <= 0):
        raise HTTPException(422, detail={"reason_code": "invalid_routing_precondition"})
    return {k: v for k, v in values.items() if v is not None}
