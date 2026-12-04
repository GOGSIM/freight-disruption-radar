"""Origin harness guards and full-backend bbox semantics, without public calls."""

import json
import os
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import scenario_store
from backend.app.schemas import RouteCompareRequest
from backend.tests.w17_helpers import fixture_app, fixture_policy, fixture_registry
from scripts import verify_w17_origin as rehearsal
from scripts.w17_origin_checks import Reply, expect, identity_headers, loopback_origin


@pytest.mark.parametrize(
    "value",
    [
        "https://127.0.0.1:18083",
        "http://example.com:18083",
        "http://localhost",
        "http://user:pass@localhost:18083",
        "http://localhost:18083/api/v1",
        "http://localhost:18083?x=1",
        "//localhost:18083",
        "http://localhost:18083/#x",
    ],
)
def test_rehearsal_refuses_nonisolated_origins(value):
    with pytest.raises(ValueError):
        loopback_origin(value)


@pytest.mark.parametrize(
    "value", ["http://127.0.0.1:18083", "http://localhost:18084/", "http://[::1]:18083"]
)
def test_rehearsal_accepts_explicit_loopback_origin(value):
    assert loopback_origin(value) == value.rstrip("/")


def test_child_environment_drops_personal_configuration_without_mutating_parent():
    personal = {
        "DATABASE_URL": "private",
        "POSTGRES_PASSWORD": "private",
        "PGSERVICE": "private",
        "ROUTING_ENDPOINT_POLICIES_JSON": "private",
        "COMPOSE_PROJECT_NAME": "user-project",
        "VITE_API_URL": "private",
        "API_PORT": "8000",
        "PATH": "keep",
    }
    with patch.dict(os.environ, personal, clear=True):
        env = rehearsal.clean_environment()
        assert env["PATH"] == "keep" and env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
        assert not set(personal).difference({"PATH"}).intersection(env)
        assert os.environ["DATABASE_URL"] == "private"


@pytest.mark.parametrize(
    "args",
    [
        ["--project", "user-project"],
        ["--frontend-port", "800"],
        ["--api-port", "18083"],
        ["--postgres-port", "70000"],
    ],
)
def test_cli_refuses_unrelated_projects_and_unsafe_ports(args):
    with pytest.raises(SystemExit):
        rehearsal.arguments(["--phase", "native", *args])


def test_compose_override_is_scoped_and_does_not_activate_default_policy():
    args = rehearsal.arguments(["--phase", "native"])
    policy = [{"version": "test-only"}]
    compose = rehearsal.Compose(args, policy)
    assert compose.env["ROUTING_ENDPOINT_POLICIES_JSON"] == json.dumps(policy)
    assert compose.env["VITE_API_URL"] == "/api/v1"
    assert compose.base["services"]["api"]["image"] == "fdr-w17-p3-d3-api"
    assert compose.base["services"]["bootstrap"]["image"] == "fdr-w17-p3-d3-api"
    assert all(s["labels"][rehearsal.OWNER_LABEL] == "1" for s in compose.base["services"].values())
    assert "W17_WIRE_FIXTURE" not in compose.base["services"]["api"].get("environment", {})
    assert rehearsal.Compose(args, [], wire=True).project == "fdr-w17-p3-d3-wire"


def test_native_pytest_isolation_reaches_container_without_reconfiguring_api(monkeypatch):
    """Host env cleanup alone cannot isolate pytest launched through docker exec."""
    compose = rehearsal.Compose(rehearsal.arguments(["--phase", "native"]), [])
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, json.loads(kwargs["data"])))
        return SimpleNamespace(stdout="7 passed")

    def client(path, **_kwargs):
        status = 404 if "/missing/" in path else 503 if "/geocoding/" in path else 200
        body = {"ready": True, "endpoint_policy": {"version": "w17-p1-test-bbox-v1"}}
        if status >= 400:
            body = {"error": {"request_id": "fixture-native"}}
        return Reply(
            status,
            {"content-type": "application/json", "x-request-id": "fixture-native"},
            json.dumps(body).encode(),
        )

    monkeypatch.setattr(rehearsal, "run", fake_run)
    monkeypatch.setattr(compose, "guard", lambda **_kwargs: None)
    monkeypatch.setattr(rehearsal, "HttpClient", lambda _origin: client)
    monkeypatch.setattr(rehearsal, "wait_http", lambda *_args, **_kwargs: client("/health/ready"))
    monkeypatch.setattr(rehearsal, "verify_pairs", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(rehearsal, "verify_boundaries", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(rehearsal, "verify_scenarios", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(rehearsal, "verify_ml_rejections", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(rehearsal, "database_regressions", lambda _compose: None)
    rehearsal.native_phase(
        compose,
        {
            "resolve-cases.json": [],
            "measurements.json": {},
            "endpoint-policies.test.json": [{"data_pack": "dev-mini"}],
        },
    )

    pytest_commands = [command for command, _ in calls if "-c" in command]
    assert len(pytest_commands) == 3
    for command in pytest_commands:
        api_index = command.index("api")
        exec_env = dict(
            command[i + 1].split("=", 1)
            for i in range(api_index)
            if command[i] == "-e"
        )
        assert exec_env == {
            "WEEK8_DISPOSABLE_TEST_DB": "1",
            "ROUTING_EU_GRAPH_MANIFEST": "",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
    for _, override in calls:
        api_env = override["services"]["api"]["environment"]
        assert "ROUTING_EU_GRAPH_MANIFEST" not in api_env
        assert "PYTEST_DISABLE_PLUGIN_AUTOLOAD" not in api_env


def test_existing_unowned_project_is_rejected_before_mutation(monkeypatch):
    compose = rehearsal.Compose(rehearsal.arguments(["--phase", "native"]), [])
    calls = []

    def fake_run(command, **_kwargs):
        calls.append(command)
        return SimpleNamespace(
            stdout="existing-container\n" if command[1] == "ps" else "user-owned\n"
        )

    monkeypatch.setattr(rehearsal, "run", fake_run)
    with pytest.raises(AssertionError, match="not owned"):
        compose.guard(starting=True)
    assert len(calls) == 2


def test_personal_dotenv_is_rejected_before_loading_evidence_or_backend_settings(
    tmp_path, monkeypatch
):
    (tmp_path / ".env").write_text("DATABASE_URL=private\n", encoding="utf-8")
    monkeypatch.setattr(rehearsal, "ROOT", tmp_path)
    monkeypatch.setattr(rehearsal, "git_bytes", lambda _: pytest.fail("read beyond checkout guard"))
    with pytest.raises(AssertionError, match="clean checkout"):
        rehearsal.load_evidence(rehearsal.P1_REF)


def test_error_envelope_request_identity_and_original_status_are_required():
    body = {"error": {"request_id": "rid", "code": "service_unavailable"}}
    response = Reply(
        503, {"content-type": "application/json", "x-request-id": "rid"}, json.dumps(body).encode()
    )
    assert expect(response, 503, request_id="rid") == body
    with pytest.raises(AssertionError, match="HTTP 503"):
        expect(replace(response, status=200), 503)
    with pytest.raises(AssertionError, match="identities differ"):
        expect(replace(response, headers={**response.headers, "x-request-id": "other"}), 503)
    with pytest.raises(AssertionError, match="non-JSON"):
        expect(replace(response, headers={**response.headers, "content-type": "text/html"}), 503)


def test_identity_headers_keep_large_signed_integer_strings():
    headers = identity_headers(
        {
            "graph_version": "graph",
            "network_release_id": "9223372036854775807",
            "endpoint_policy_version": "policy",
        }
    )
    assert headers["If-Routing-Network-Release"] == "9223372036854775807"


def test_original_inside_bbox_can_snap_outside_without_clipping_graph():
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    # Both endpoints are outside this narrow bbox; original points are inside.
    policy = fixture_policy(
        snapshot, bbox=(-95.3999, 29.75, -95.3401, 29.751), max_snap_distance_m=100
    )
    app = fixture_app(registry=registry, policies={"dev-mini": policy})
    request = {
        "data_pack": "dev-mini",
        "graph_version": snapshot.graph_version,
        "network_release_id": str(snapshot.network_release_id),
        "endpoint_policy_version": policy.version,
        "origin": {"lat": 29.75, "lon": -95.3999},
        "destination": {"lat": 29.75, "lon": -95.3401},
    }
    with TestClient(app) as client:
        response = client.post("/api/v1/route-endpoints/resolve", json=request)
        assert response.status_code == 200
        resolved = response.json()
        assert resolved["origin"]["snapped"]["lon"] < policy.bbox[0]
        assert resolved["destination"]["snapped"]["lon"] > policy.bbox[2]
        direct = client.post(
            "/api/v1/routes/compare",
            json={k: request[k] for k in ("data_pack", "origin", "destination")},
        )
        assert direct.status_code == 200
        outside = {**request, "origin": {"lat": 29.75, "lon": -95.4}}
        response = client.post("/api/v1/route-endpoints/resolve", json=outside)
        assert response.status_code == 422
        assert (
            response.json()["error"]["details"]["resolution"]["origin"]["reason"]["code"]
            == "outside_coverage"
        )


def test_saved_get_ignores_current_policy_and_never_invokes_prediction_or_router():
    app = fixture_app()
    sid, rid = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
    record = {
        "id": rid,
        "scenario_id": sid,
        "status": "unreachable",
        "graph_version": "dev-mini-v1",
        "risk_version": "old-model",
        "request": {},
        "response": {"reason": "historical"},
        "created_at": "2026-11-24T00:00:00Z",
    }
    app.state.router_registry.endpoint_policies = {}
    with (
        patch("backend.app.scenarios._enabled"),
        patch.object(scenario_store, "get_result", return_value=record),
        patch.object(
            app.state.router_registry, "entry_for", side_effect=AssertionError("native touched")
        ),
        patch.object(
            app.state.risk_service, "predict", side_effect=AssertionError("inference touched")
        ),
        TestClient(app) as client,
    ):
        assert (
            client.get(f"/api/v1/scenarios/{sid}/results/{rid}").json()["response"]
            == record["response"]
        )


def test_strict_coordinate_validation_is_preserved():
    with pytest.raises(ValueError):
        RouteCompareRequest(
            data_pack="dev-mini", origin={"lat": True, "lon": -95.4}, destination_node_id="6"
        )


def test_live_pair_finishes_before_next_search_failure_and_rechecks_reverse(capsys):
    """Fixture transport checks sequencing; it is not live-provider evidence."""
    from urllib.parse import parse_qs, urlsplit

    points = [
        {"id": key, "address": "fixture-" + key, "pack": "dev-mini"} for key in ("a", "b", "c")
    ]
    identity = {
        "data_pack": "dev-mini",
        "graph_version": "dev-mini-v1",
        "network_release_id": "1",
        "endpoint_policy_version": "test-only",
    }
    evidence = {
        "address-inputs.json": {
            "points": points,
            "pairs": [
                {"id": "first", "origin": "a", "destination": "b"},
                {"id": "second", "origin": "b", "destination": "c"},
            ],
        },
        "endpoint-policies.test.json": [
            {
                "data_pack": "dev-mini",
                "bbox": [-95.4, 29.75, -95.34, 29.77],
                "max_snap_distance_m": 500,
            }
        ],
        "resolve-cases.json": [
            {
                "id": key,
                "resolve_request": identity,
                "offline_expectation": {"reverse_reachable": False},
            }
            for key in ("first", "second")
        ],
    }
    searches, selections = [], []

    def reply(status, body):
        return Reply(
            status,
            {"content-type": "application/json", "x-request-id": "fixture-id"},
            json.dumps(body).encode(),
        )

    def call(path, payload=None, **_kwargs):
        if "/search?" in path:
            query = parse_qs(urlsplit(path).query)["q"][0]
            searches.append(query)
            if query == "fixture-c":
                return reply(
                    503,
                    {
                        "error": {
                            "request_id": "fixture-id",
                            "details": {"reason_code": "geocoder_timeout"},
                        }
                    },
                )
            return reply(
                200,
                {
                    "candidates": [
                        {
                            "id": query,
                            "lat": 29.75,
                            "lon": -95.4 if query == "fixture-a" else -95.34,
                            "synthetic": False,
                            "coverage": "inside",
                            "source": {
                                "provider": "photon",
                                "object_id": query,
                                "attribution": "fixture",
                            },
                        }
                    ]
                },
            )
        if path.endswith("/resolve"):
            return reply(
                200,
                {
                    **identity,
                    "valid": True,
                    "origin": resolved_endpoint(
                        payload["origin"],
                        "1" if payload["origin"]["lon"] == -95.4 else "6",
                        12.5 if payload["origin"]["lon"] == -95.4 else 7.0,
                    ),
                    "destination": resolved_endpoint(
                        payload["destination"],
                        "6" if payload["destination"]["lon"] == -95.34 else "1",
                        7.0 if payload["destination"]["lon"] == -95.34 else 12.5,
                    ),
                },
            )
        # Both directions are reachable here, despite the offline expectation.
        return reply(200, positive_route())

    def choose(_prompt):
        selected = searches[-1]
        selections.append(selected)
        return selected

    with pytest.raises(AssertionError, match="geocoder_timeout"):
        rehearsal.run_live_pairs(call, evidence, choose=choose, pause=lambda _: None)
    outcomes = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    completed = [row for row in outcomes if "pair" in row]
    assert len(completed) == 1 and completed[0]["pair"] == "first"
    assert completed[0]["forward_status"] == completed[0]["reverse_status"] == 200
    assert completed[0]["forward_distance_m"] == completed[0]["reverse_distance_m"] == 123.0
    assert completed[0]["snap_distance_m"] == {"origin": 12.5, "destination": 7.0}
    assert completed[0]["identity"] == identity
    assert completed[0]["provider_evidence"]["origin"]["source"]["provider"] == "photon"
    assert searches == ["fixture-a", "fixture-b", "fixture-c"]
    assert selections == ["fixture-a", "fixture-b"]  # no implicit first-candidate selection


def resolved_endpoint(point, node_id, distance):
    return {
        "valid": True,
        "input": point,
        "snapped": point,
        "snap_distance_m": distance,
        "max_snap_distance_m": 500,
        "physical_node_id": node_id,
        "node_ids": [node_id],
        "mode": "node",
        "reason": None,
    }


def positive_route():
    return {
        "graph_version": "dev-mini-v1",
        "risk_version": "fixture-v1",
        "shortest": {
            "status": "ok",
            "edge_ids": ["101"],
            "distance_m": 123.0,
            "weighted_risk": 0,
            "max_edge_risk": 0,
            "geometry": {"type": "LineString", "coordinates": [[-95.4, 29.75], [-95.34, 29.75]]},
        },
        "safest": {"status": "unavailable", "reason": "no risk context"},
    }


def test_address_matrix_preserves_negative_and_has_separate_positive_selection():
    fixture = json.loads(
        (rehearsal.ROOT / "backend/tests/fixtures/geocoding/w17-address-smoke-v2.json").read_text(
            encoding="utf-8"
        )
    )
    matrix = rehearsal.address_evidence(
        {"endpoint-policies.test.json": []},
        ["hou-2-d4-unreachable", "hou-ymca-cathedral"],
        recorded=True,
    )
    negative, positive = matrix["resolve-cases.json"]
    assert negative["forward_status"] == negative["reverse_status"] == 404
    assert positive["forward_status"] == 200 and positive["reverse_status"] is None
    assert negative["resolve_request"]["origin"] == positive["resolve_request"]["origin"]
    assert negative["resolve_request"]["destination"] == {"lat": 29.7551974, "lon": -95.3718963}
    assert "hou-2-d4-unreachable" not in fixture["positive_cases"]


@pytest.mark.parametrize(
    "selected", [[], ["unknown"], ["hou-1", "hou-1"], ["hou-2-d4-unreachable"]]
)
def test_bad_live_selection_fails_before_network(selected):
    with pytest.raises(AssertionError):
        rehearsal.address_evidence({"endpoint-policies.test.json": []}, selected)


@pytest.mark.parametrize(
    "options",
    [
        ["--phase", "live", "--live-case", "unknown"],
        ["--phase", "live", "--live-case", "hou-1", "--live-case", "hou-1"],
        ["--phase", "houston", "--live-case", "hou-1"],
    ],
)
def test_invalid_cli_selection_is_rejected(options):
    with pytest.raises(SystemExit):
        rehearsal.arguments(options)


@pytest.mark.parametrize(
    "status,message",
    [
        (404, "Unknown data pack"),
        (422, "Route is unreachable: 1 -> 6"),
        (503, "Route is unreachable: 1 -> 6"),
        (502, "Route is unreachable: 1 -> 6"),
        (504, "Route is unreachable: 1 -> 6"),
        (404, "Route is unreachable: 9 -> 10"),
    ],
)
def test_negative_gate_does_not_confuse_other_errors_with_unreachable(status, message):
    with pytest.raises(AssertionError):
        address_transport_check(status=status, message=message, expected=404)


def address_transport_check(*, status=200, message="", expected=200, mutate=None):
    from scripts.w17_origin_checks import verify_address_pair

    request = {
        "data_pack": "dev-mini",
        "graph_version": "dev-mini-v1",
        "network_release_id": "1",
        "endpoint_policy_version": "test-only",
        "origin": {"lat": 29.75, "lon": -95.4},
        "destination": {"lat": 29.75, "lon": -95.34},
    }

    def call(path, payload=None, **kwargs):
        if path.endswith("/resolve"):
            body = {
                **{k: v for k, v in request.items() if k not in {"origin", "destination"}},
                "valid": True,
                "origin": resolved_endpoint(
                    payload["origin"],
                    "1" if payload["origin"]["lon"] == -95.4 else "6",
                    12.5 if payload["origin"]["lon"] == -95.4 else 7.0,
                ),
                "destination": resolved_endpoint(
                    payload["destination"],
                    "6" if payload["destination"]["lon"] == -95.34 else "1",
                    7.0 if payload["destination"]["lon"] == -95.34 else 12.5,
                ),
            }
            actual_status = 200
        else:
            assert kwargs["headers"] == identity_headers(request)
            assert payload["origin"] in (request["origin"], request["destination"])
            body = (
                positive_route()
                if status == 200
                else {"error": {"request_id": "rid", "code": "not_found", "message": message}}
            )
            if mutate and status == 200:
                mutate(body)
            actual_status = status
        return Reply(
            actual_status,
            {"content-type": "application/json", "x-request-id": "rid"},
            json.dumps(body).encode(),
        )

    return verify_address_pair(
        call,
        request,
        {"bbox": [-95.4, 29.75, -95.34, 29.77], "max_snap_distance_m": 500},
        forward_status=expected,
    )


@pytest.mark.parametrize(
    "mutate",
    [
        lambda body: body["shortest"].update(distance_m=0, edge_ids=[], geometry=None),
        lambda body: body["shortest"].update(distance_m=float("nan")),
        lambda body: body["shortest"].update(edge_ids=[]),
        lambda body: body["shortest"].update(geometry=None),
        lambda body: body.update(graph_version="wrong-graph"),
    ],
)
def test_positive_gate_rejects_zero_invalid_geometry_and_identity(mutate):
    with pytest.raises((AssertionError, ValueError)):
        address_transport_check(mutate=mutate)


def test_empty_live_matrix_cannot_pass_vacuously():
    with pytest.raises(AssertionError, match="Empty"):
        rehearsal.run_live_pairs(
            lambda *_: pytest.fail("network"),
            {"address-inputs.json": {"points": []}, "resolve-cases.json": []},
        )
