"""HTTP assertions shared by the W17 gateway and real-runtime rehearsals.

The caller supplies the transport. Fixtures, TestClient/native and live HTTP
therefore run the same assertions without being reported as the same evidence.
"""

from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.request
from copy import deepcopy
from dataclasses import dataclass
from urllib.parse import urlsplit

REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def loopback_origin(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Rehearsal requires an explicit loopback HTTP origin")
    if parsed.port is None:
        raise ValueError("Rehearsal origin must include its dedicated host port")
    return value.rstrip("/")


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict
    raw: bytes

    @property
    def body(self):
        return json.loads(self.raw)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpClient:
    def __init__(self, origin):
        self.origin = loopback_origin(origin)
        # Do not send local rehearsal requests through an inherited HTTP proxy.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def __call__(self, path, payload=None, *, headers=None, timeout=50):
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Expected an origin-relative request path")
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.origin + path,
            data=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Origin": self.origin,
                **(headers or {}),
            },
        )
        try:
            response = self.opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            require(
                len(response.headers.get_all("X-Request-ID", [])) <= 1,
                "Duplicate response request IDs",
            )
            raw = response.read(32 * 1024 * 1024 + 1)
            require(len(raw) <= 32 * 1024 * 1024, "HTTP response exceeded rehearsal limit")
            return Reply(
                response.status, dict((k.lower(), v) for k, v in response.headers.items()), raw
            )


def expect(response, status, *, request_id=None):
    if response.status != status:
        reason = "unknown"
        try:
            error = response.body.get("error", {})
            value = error.get("details", {}).get("reason_code", error.get("code", ""))
            if isinstance(value, str) and re.fullmatch(r"[a-z0-9_]{1,100}", value):
                reason = value
        except (ValueError, AttributeError):
            pass
        raise AssertionError(f"Expected HTTP {status}, received {response.status}; reason={reason}")
    require(
        response.headers.get("content-type", "").startswith("application/json"),
        "API response was replaced with non-JSON content",
    )
    rid = response.headers.get("x-request-id", "")
    require(REQUEST_ID.fullmatch(rid), "Missing or invalid response request ID")
    if request_id is not None:
        require(rid == request_id, "Request identity changed across the gateway")
    body = response.body
    if status >= 400:
        require(body["error"]["request_id"] == rid, "Error body and header identities differ")
    return body


def identity_headers(request):
    return {
        "If-Routing-Graph-Version": request["graph_version"],
        "If-Routing-Network-Release": request["network_release_id"],
        "If-Endpoint-Policy-Version": request["endpoint_policy_version"],
    }


def expect_gateway(response):
    require(response.status in {502, 504}, "Unavailable upstream did not produce a gateway error")
    body = expect(response, response.status)
    code = "gateway_timeout" if response.status == 504 else "gateway_unavailable"
    require(
        body["error"]["code"] == code and body["error"]["details"]["source"] == "gateway",
        "Gateway error was confused with a backend response",
    )
    return body


def route_request(request):
    return {key: deepcopy(request[key]) for key in ("data_pack", "origin", "destination")}


def verify_address_pair(call, request, policy, *, forward_status=200, reverse_status=None):
    """Check original coordinates against HTTP/native, independent of provider provenance.

    Positive forward routes must be nonzero. Only reverse reachability may be
    observational; a negative case requires the actual native unreachable message.
    The caller records each completed pair before searching another.
    """
    from backend.app.geocoding_schemas import ResolveResponse
    from backend.app.schemas import RouteComparisonResponse

    resolution = call("/api/v1/route-endpoints/resolve", request)
    resolved = expect(resolution, 200)
    ResolveResponse.model_validate(resolved)
    require(resolved["valid"], "Address endpoints did not resolve")
    identity = {
        key: request[key]
        for key in ("data_pack", "graph_version", "network_release_id", "endpoint_policy_version")
    }
    require(all(resolved[k] == v for k, v in identity.items()), "Resolver identity changed")
    a, b, c, d = policy["bbox"]
    for side in ("origin", "destination"):
        point, endpoint = request[side], resolved[side]
        require(a <= point["lon"] <= c and b <= point["lat"] <= d, "Original outside bbox")
        require(endpoint["valid"] and endpoint["input"] == point, "Original coordinate changed")
        require(
            endpoint["max_snap_distance_m"] == policy["max_snap_distance_m"]
            and math.isfinite(endpoint["snap_distance_m"])
            and 0 <= endpoint["snap_distance_m"] <= policy["max_snap_distance_m"],
            "Address snap exceeds pinned test policy",
        )
    require(
        resolved["origin"]["physical_node_id"] != resolved["destination"]["physical_node_id"],
        "Address demonstration requires different physical endpoints",
    )
    reverse_request = {
        **request,
        "origin": request["destination"],
        "destination": request["origin"],
    }
    reverse_resolution = call("/api/v1/route-endpoints/resolve", reverse_request)
    reverse_resolved = expect(reverse_resolution, 200)
    ResolveResponse.model_validate(reverse_resolved)
    require(
        reverse_resolved["valid"] and all(reverse_resolved[k] == v for k, v in identity.items()),
        "Reverse resolver identity changed",
    )
    for side, other in (("origin", "destination"), ("destination", "origin")):
        require(
            reverse_resolved[side]["input"] == request[other]
            and reverse_resolved[side]["physical_node_id"] == resolved[other]["physical_node_id"]
            and reverse_resolved[side]["snap_distance_m"] == resolved[other]["snap_distance_m"],
            "Reverse resolver changed the original endpoint",
        )
    route = route_request(request)
    forward = call("/api/v1/routes/compare", route, headers=identity_headers(request))
    reverse = call(
        "/api/v1/routes/compare",
        {**route, "origin": route["destination"], "destination": route["origin"]},
        headers=identity_headers(request),
    )
    outcome = {
        "identity": identity,
        "selected_coordinates": route,
        "resolve_status": resolution.status,
        "resolve_request_id": resolution.headers.get("x-request-id"),
        "reverse_resolve_request_id": reverse_resolution.headers.get("x-request-id"),
        "snap_distance_m": {
            side: resolved[side]["snap_distance_m"] for side in ("origin", "destination")
        },
        "physical_node_ids": {
            side: resolved[side]["physical_node_id"] for side in ("origin", "destination")
        },
        "forward_status": forward.status,
        "reverse_status": reverse.status,
        "request_id": forward.headers.get("x-request-id"),
        "reverse_request_id": reverse.headers.get("x-request-id"),
    }
    for name, response, expected, source, target in (
        ("forward", forward, forward_status, resolved["origin"], resolved["destination"]),
        (
            "reverse",
            reverse,
            reverse_status,
            reverse_resolved["origin"],
            reverse_resolved["destination"],
        ),
    ):
        body = expect(response, expected if expected is not None else response.status)
        if response.status == 404:
            # EU coordinate targets are the complete tuple, even for a singleton.
            target_id = (
                tuple(int(n) for n in target["node_ids"])
                if target["mode"] == "arrival-state-set"
                else int(target["node_ids"][0])
            )
            require(
                body["error"]["code"] == "not_found"
                and body["error"]["message"]
                == f"Route is unreachable: {int(source['node_ids'][0])} -> {target_id}",
                "404 is not native route unreachability for the resolved endpoints",
            )
            outcome[name + "_distance_m"] = None
        else:
            require(response.status == 200, "Unexpected address route failure")
            RouteComparisonResponse.model_validate(body)
            shortest = body["shortest"]
            require(body["graph_version"] == request["graph_version"], "Route graph changed")
            require(
                shortest["status"] == "ok"
                and shortest["distance_m"] > 0
                and shortest["edge_ids"]
                and shortest["geometry"] is not None,
                "Positive address route requires nonzero distance, edges and LineString",
            )
            outcome[name + "_distance_m"] = shortest["distance_m"]
            outcome[name + "_edge_count"] = len(shortest["edge_ids"])
            outcome[name + "_geometry_points"] = len(shortest["geometry"]["coordinates"])
    return outcome


def verify_pairs(call, cases, measurements):
    """Use prepared source coordinates, never pretend these are Photon results."""
    results = {}
    for case in cases:
        request = case["resolve_request"]
        rid = "w17-" + case["id"]
        headers = {**case["optional_route_headers"], "X-Request-ID": rid}
        resolved = expect(
            call("/api/v1/route-endpoints/resolve", request, headers=headers), 200, request_id=rid
        )
        require(resolved["valid"], "Prepared pair failed endpoint validation")
        for field in (
            "data_pack",
            "graph_version",
            "network_release_id",
            "endpoint_policy_version",
        ):
            require(
                resolved[field] == request[field], "Resolve identity differs from pinned inputs"
            )
        pair = next(pair for pair in measurements["pairs"] if pair["id"] == case["id"])
        for side in ("origin", "destination"):
            expected = measurements["points"][pair[side]]["measurement"]
            actual = resolved[side]
            require(actual["input"] == request[side], "Original coordinate was replaced")
            require(actual["physical_node_id"] == expected["physical_node_id"], "Endpoint changed")
            targets = (
                expected["target_node_ids"]
                if side == "destination"
                else [expected["origin_node_id"]]
            )
            require(set(actual["node_ids"]) == set(targets), "EU neutral/arrival set was truncated")
            require(
                abs(actual["snap_distance_m"] - expected["snap_distance_m"]) <= 0.000001,
                "Snap distance differs from offline measurement",
            )
        route = route_request(request)
        body = expect(call("/api/v1/routes/compare", route, headers=headers), 200, request_id=rid)
        shortest = body["shortest"]
        zero = case["offline_expectation"]["same_physical_endpoint"]
        if zero:
            require(
                shortest["distance_m"] == 0
                and shortest["edge_ids"] == []
                and shortest["geometry"] is None,
                "Zero-length route geometry/metrics changed",
            )
        else:
            require(
                shortest["distance_m"] > 0 and shortest["edge_ids"], "Expected nonzero C++ route"
            )
        reverse = {**route, "origin": route["destination"], "destination": route["origin"]}
        reverse_status = 200 if case["offline_expectation"]["reverse_reachable"] else 404
        expect(
            call("/api/v1/routes/compare", reverse, headers=headers), reverse_status, request_id=rid
        )
        stale = {**headers, "If-Endpoint-Policy-Version": "w17-stale-test-policy"}
        expect(call("/api/v1/routes/compare", route, headers=stale), 409, request_id=rid)
        malformed = {**headers, "If-Routing-Network-Release": "1.0"}
        expect(call("/api/v1/routes/compare", route, headers=malformed), 422, request_id=rid)
        results[case["id"]] = body
    return results


def publish_scenario(call, request, overrides, name):
    headers = identity_headers(request)
    selection = expect(
        call(
            "/api/v1/scenarios/resolve-edges",
            {
                "data_pack": request["data_pack"],
                "graph_version": request["graph_version"],
                "edge_ids": [item["edge_id"] for item in overrides],
            },
            headers=headers,
        ),
        200,
    )
    require(
        str(selection["network_release_id"]) == request["network_release_id"],
        "Scenario release differs from resolver",
    )
    created = expect(
        call(
            "/api/v1/scenarios",
            {
                "name": name,
                "data_pack": request["data_pack"],
                "graph_version": request["graph_version"],
                "network_release_id": selection["network_release_id"],
                "overrides": overrides,
            },
            headers=headers,
        ),
        201,
    )
    require(UUID.fullmatch(created["id"]), "Invalid published scenario UUID")
    return created["id"]


def verify_boundaries(call, cases, routes, *, counts=lambda: None):
    for pack, coordinate, reason in (
        ("osm-houston-downtown", {"lat": 29.758, "lon": -95.365}, "snap_distance_exceeded"),
        ("eu-nl-de-be-2024", {"lat": 51.5, "lon": 5.5}, "snap_distance_exceeded"),
        ("eu-nl-de-be-2024", {"lat": 52.000001, "lon": 6.0}, "outside_coverage"),
    ):
        case = next(c for c in cases if c["resolve_request"]["data_pack"] == pack)
        request = deepcopy(case["resolve_request"])
        edge = routes[case["id"]]["shortest"]["edge_ids"][0]
        scenario_id = publish_scenario(
            call, request, [{"edge_id": edge, "blocked": True}], "W17 origin boundary"
        )
        request["origin"] = coordinate
        route = route_request(request)
        before = counts()
        for path, payload in (
            ("/api/v1/route-endpoints/resolve", request),
            ("/api/v1/routes/compare", route),
            ("/api/v1/routes/compare", {**route, "scenario_id": scenario_id}),
            ("/api/v1/routes/compare-diagnostics", route),
            ("/api/v1/routes/compare-diagnostics", {**route, "scenario_id": scenario_id}),
        ):
            body = expect(call(path, payload, headers=identity_headers(request)), 422)
            actual = body["error"]["details"]["resolution"]["origin"]
            require(
                actual["reason"]["code"] == reason and actual["node_ids"] == [],
                "Direct route bypassed bbox/distance policy",
            )
        require(before == counts(), "Rejected endpoints caused DB publications")
    request = deepcopy(cases[0]["resolve_request"])
    request["origin"] = {"lat": 29.748, "lon": -95.377}
    expect(call("/api/v1/route-endpoints/resolve", request), 200)


def verify_scenarios(call, demo_policy, *, counts=lambda: None):
    request = {
        "data_pack": "dev-mini",
        "graph_version": demo_policy["graph_version"],
        "network_release_id": demo_policy["network_release_id"],
        "endpoint_policy_version": demo_policy["version"],
    }
    headers = identity_headers(request)
    route = {
        "data_pack": "dev-mini",
        "origin_node_id": "1",
        "destination_node_id": "6",
        "risk_context": {
            "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            "impact_version": "intersects-v1",
            "risk_lambda": 2,
        },
    }
    baseline = expect(call("/api/v1/routes/compare", route, headers=headers), 200)
    require(baseline["shortest"]["edge_ids"] == ["101", "103", "105"], "Baseline changed")
    require(baseline["safest"]["edge_ids"] == ["107", "109", "111"], "Synthetic ML control changed")
    captured = []
    for edges, status in ((["103"], 200), (["101", "107"], 404)):
        sid = publish_scenario(
            call, request, [{"edge_id": e, "blocked": True} for e in edges], "W17 origin rehearsal"
        )
        response = call("/api/v1/routes/compare", {**route, "scenario_id": sid}, headers=headers)
        body = expect(response, status)
        result_id = response.headers.get("x-scenario-result-id", "")
        require(UUID.fullmatch(result_id), "Missing scenario result header")
        if status == 200:
            require(body["shortest"]["edge_ids"] == ["107", "109", "111"], "Block did not detour")
        path = f"/api/v1/scenarios/{sid}/results/{result_id}"
        before = counts()
        first = expect(call(path), 200)
        second = expect(call(path), 200)
        require(first == second and first["id"] == result_id, "Saved result changed on GET")
        require(first["status"] == ("ok" if status == 200 else "unreachable"), "Wrong saved status")
        if status == 200:
            require(first["response"] == body, "Saved result differs from original response")
        else:
            # Legacy unreachable persistence stores the reason, not a request-scoped envelope.
            require(
                first["response"]["reason"] == body["error"]["message"],
                "Saved unreachable reason differs from the HTTP error",
            )
        require(before == counts(), "Immutable GET caused new DB publications")
        diagnostics = call(
            "/api/v1/routes/compare-diagnostics", {**route, "scenario_id": sid}, headers=headers
        )
        expect(diagnostics, 200)
        require(
            UUID.fullmatch(diagnostics.headers.get("x-scenario-result-id", "")),
            "Diagnostics lost result identity",
        )
        captured.append(path)
        expect(
            call(
                "/api/v1/scenarios/resolve-edges",
                {
                    "data_pack": "dev-mini",
                    "graph_version": request["graph_version"],
                    "edge_ids": ["103"],
                },
                headers={"Origin": "https://foreign.example", "X-Forwarded-Host": "localhost"},
            ),
            403,
        )
    require(
        expect(call("/api/v1/routes/compare", route, headers=headers), 200) == baseline,
        "Scenario mutated the shared baseline",
    )
    return captured


def verify_ml_rejections(call, demo_policy, *, counts):
    """Real HTTP/DB guard with a valid ML context, not merely an unsupported pack."""
    identity = {
        "data_pack": "dev-mini",
        "graph_version": demo_policy["graph_version"],
        "network_release_id": demo_policy["network_release_id"],
        "endpoint_policy_version": demo_policy["version"],
    }
    sid = publish_scenario(
        call, identity, [{"edge_id": "103", "blocked": True}], "W17 rejected ML endpoints"
    )
    resolve = {
        **identity,
        "origin": {"lat": 29.76, "lon": -95.37},
        "destination": {"lat": 29.75, "lon": -95.34},
    }
    route = {
        **route_request(resolve),
        "risk_context": {
            "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            "impact_version": "intersects-v1",
            "risk_lambda": 2,
        },
    }
    before = counts()
    for path, payload in (
        ("/api/v1/route-endpoints/resolve", resolve),
        ("/api/v1/routes/compare", route),
        ("/api/v1/routes/compare", {**route, "scenario_id": sid}),
        ("/api/v1/routes/compare-diagnostics", route),
        ("/api/v1/routes/compare-diagnostics", {**route, "scenario_id": sid}),
    ):
        body = expect(call(path, payload, headers=identity_headers(identity)), 422)
        endpoint = body["error"]["details"]["resolution"]["origin"]
        require(
            endpoint["reason"]["code"] == "snap_distance_exceeded" and endpoint["node_ids"] == [],
            "Trusted ML request bypassed endpoint validation",
        )
        require(counts() == before, "Rejected ML endpoints published scenario/result/predictions")

    # User screenshot regression: both originals are inside the bbox but too far
    # from an admissible endpoint. A visible OSM street/graph segment is not a node.
    resolve.update(
        origin={"lat": 29.769131994115043, "lon": -95.38543786668535},
        destination={"lat": 29.755447257775813, "lon": -95.36125785612407},
    )
    route.update(origin=resolve["origin"], destination=resolve["destination"])
    for path, payload in (
        ("/api/v1/route-endpoints/resolve", resolve),
        ("/api/v1/routes/compare", route),
        ("/api/v1/routes/compare", {**route, "scenario_id": sid}),
        ("/api/v1/routes/compare-diagnostics", route),
        ("/api/v1/routes/compare-diagnostics", {**route, "scenario_id": sid}),
    ):
        body = expect(call(path, payload, headers=identity_headers(identity)), 422)
        for side, node, distance in (
            ("origin", "4", 533.6659548901303),
            ("destination", "3", 617.7593003616118),
        ):
            endpoint = body["error"]["details"]["resolution"][side]
            require(
                endpoint["input"] == resolve[side]
                and endpoint["reason"]["code"] == "snap_distance_exceeded"
                and endpoint["physical_node_id"] == node and endpoint["node_ids"] == []
                and endpoint["max_snap_distance_m"] == 500
                and abs(endpoint["snap_distance_m"] - distance) < 1e-6,
                "Demo click rejection lost original coordinates or endpoint distance",
            )
        require(counts() == before, "Rejected Demo clicks caused publications")


def verify_historical_results(call, captured, *, counts):
    """Read exact saved outcomes without publishing a new calculation."""
    require(captured, "Historical result check requires captured outcomes")
    before = counts()
    for path, original in captured.items():
        require(
            expect(call(path), 200) == original and expect(call(path), 200) == original,
            "Historical result changed when compute dependencies changed",
        )
    require(before == counts(), "Historical GET published scenario/result/predictions")
