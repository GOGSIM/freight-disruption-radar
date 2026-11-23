"""Validate handoff data against source identities and current error/ID conventions."""

import json
import re
from pathlib import Path

import pytest
import yaml

from backend.app.geocoding_schemas import (
    PackCapabilitiesResponse,
    ResolveRequest,
    ResolveResponse,
    SearchResponse,
)
from backend.app.schemas import ApiErrorEnvelope

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "contracts/drafts/examples"


def read(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def node_id(value):
    assert isinstance(value, str) and re.fullmatch(r"0|[1-9]\d*|-[1-9]\d*", value)
    assert -(2**63) <= int(value) < 2**63


def capability(value):
    assert value["state"] in {"ready", "unavailable", "unknown", "unsupported"}
    assert (value["state"] == "ready") == (value["reasons"] == [])
    for reason in value["reasons"]:
        assert set(reason) == {"code", "message"} and all(reason.values())


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_draft_example_wire_invariants(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    if "error" in obj:
        ApiErrorEnvelope.model_validate(obj)
        assert obj["error"]["details"]["reason_code"]
    elif "capabilities" in obj:
        assert set(obj) == {"id", "ready", "graph", "coverage", "endpoint_policy", "capabilities"}
        caps = obj["capabilities"]
        assert set(caps) == {"routing", "analytics", "ml", "scenarios", "geocoding"}
        for name in ("routing", "analytics", "ml", "geocoding"):
            capability(caps[name])
        assert set(caps["scenarios"]) == {"read", "write", "blocking", "manual_risk"}
        for value in caps["scenarios"].values():
            capability(value)
        assert obj["ready"] == (caps["routing"]["state"] == "ready")
        node_id(obj["graph"]["network_release_id"])
        assert int(obj["graph"]["network_release_id"]) > 0
    elif "candidates" in obj:
        assert set(obj) == {"data_pack", "query", "provider", "candidates"}
        assert 0 <= len(obj["candidates"]) <= 5
        for candidate in obj["candidates"]:
            assert -90 <= candidate["lat"] <= 90 and -180 <= candidate["lon"] <= 180
            assert candidate["coverage"] in {"inside", "outside", "unknown"}
            assert candidate["label"] and isinstance(candidate["source"]["object_id"], str)
    else:
        node_id(obj["network_release_id"])
        if "valid" in obj:
            for side in ("origin", "destination"):
                endpoint = obj[side]
                node_id(endpoint["physical_node_id"])
                for value in endpoint["node_ids"]:
                    node_id(value)
                assert endpoint["snap_distance_m"] <= endpoint["max_snap_distance_m"]


def test_eu_resolve_preserves_control_identity_and_all_arrival_states():
    controls = json.loads(
        (ROOT / "data/packs/eu-nl-de-be-2024/routing/control-routes.json").read_text()
    )
    resolved = read("w17-route-endpoints-eu-resolved.json")
    request = read("w17-route-endpoints-request.json")
    assert resolved["graph_version"] == controls["graph_version"] == request["graph_version"]
    assert resolved["network_release_id"] == str(controls["network_release_id"])
    for side, key in (("origin", "rotterdam"), ("destination", "ruhr-duisburg")):
        endpoint, control = resolved[side], controls["endpoints"][key]
        assert endpoint["physical_node_id"] == control["physical_node_id"]
        assert endpoint["input"] == request[side]
        expected = [control["node_id"]] if side == "origin" else control["target_node_ids"]
        assert endpoint["node_ids"] == expected
    assert controls["endpoints"]["ruhr-duisburg"]["node_id"] in resolved["destination"]["node_ids"]
    assert resolved["destination"]["snap_distance_m"] > 500


@pytest.mark.parametrize("pack", ["dev-mini", "osm-houston-downtown"])
def test_pack_drafts_use_actual_manifest_identity_and_preserve_ml_guards(pack):
    fixture = read(f"w17-capabilities-{pack}.json")
    manifest = yaml.safe_load(
        (ROOT / f"data/sample/{pack}/manifest.yaml").read_text(encoding="utf-8")
    )
    assert fixture["graph"]["graph_version"] == manifest["graph_version"]
    if "network_release_id" in manifest:
        assert fixture["graph"]["network_release_id"] == str(manifest["network_release_id"])
    assert fixture["capabilities"]["ml"]["state"] != "ready"
    assert fixture["endpoint_policy"] is None


def test_eu_and_missing_dependencies_never_imply_full_readiness():
    eu = read("w17-capabilities-eu-partial.json")
    assert eu["ready"] is True
    assert eu["capabilities"]["ml"]["state"] == "unsupported"
    assert eu["capabilities"]["analytics"]["state"] == "unavailable"
    missing = read("w17-capabilities-native-missing.json")
    assert missing["ready"] is False
    assert missing["capabilities"]["scenarios"]["blocking"]["state"] == "unavailable"


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.json")), ids=lambda p: p.stem)
def test_draft_fixtures_remain_compatible_with_implemented_candidate_models(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    if "error" in obj:
        model = ApiErrorEnvelope
    elif "capabilities" in obj:
        model = PackCapabilitiesResponse
    elif "candidates" in obj:
        model = SearchResponse
    elif "valid" in obj:
        model = ResolveResponse
    else:
        model = ResolveRequest
    model.model_validate(obj)
