"""Demonstrate routing on a disposable restored DB using the unchanged W14 oracle."""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import verify_week14_routing as w14

TEST_ENDPOINT_POLICIES = w14.ROOT / "backend/tests/fixtures/w16-endpoint-policies.test.json"


def endpoint_policy_context() -> dict:
    """Observe an explicitly configured server; never activate policy from the client."""
    controls = json.loads(
        (w14.ROOT / "data/packs/eu-nl-de-be-2024/routing/control-routes.json").read_text(
            encoding="utf-8"
        )
    )
    caps, _ = w14.ok(f"/api/v1/data-packs/{controls['data_pack']}/capabilities")
    policy = caps.get("endpoint_policy")
    w14.require(
        isinstance(policy, dict) and bool(policy.get("version")),
        "W16 EU coordinate controls require an explicit endpoint policy: configure "
        "ROUTING_ENDPOINT_POLICIES_JSON on the isolated API before starting it; "
        "see backend/tests/fixtures/w16-endpoint-policies.test.json (test-only)",
    )
    graph = caps.get("graph") or {}
    w14.require(
        caps.get("id") == controls["data_pack"]
        and graph.get("graph_version") == controls["graph_version"]
        and graph.get("network_release_id") == str(controls["network_release_id"]),
        "W16 EU endpoint policy graph/network identity changed",
    )
    return {
        "data_pack": controls["data_pack"],
        "graph_version": graph["graph_version"],
        "network_release_id": graph["network_release_id"],
        "endpoint_policy_version": policy["version"],
        "max_snap_distance_m": policy["max_snap_distance_m"],
        "bbox": list(caps["coverage"]["bbox"]),
    }


def road_controls(expected_policy: dict | None = None) -> list[dict]:
    """Exercise packaged Houston and full EU coordinate endpoints, without ML."""
    current_policy = endpoint_policy_context()
    policy = current_policy if expected_policy is None else expected_policy
    w14.require(current_policy == policy, "EU endpoint policy changed during W16")
    identity_headers = {
        "If-Routing-Graph-Version": policy["graph_version"],
        "If-Routing-Network-Release": policy["network_release_id"],
        "If-Endpoint-Policy-Version": policy["endpoint_policy_version"],
    }
    root = w14.ROOT
    houston = json.loads(
        (root / "data/sample/osm-houston-downtown/expected-route.json").read_text(encoding="utf-8")
    )
    controls = json.loads(
        (root / "data/packs/eu-nl-de-be-2024/routing/control-routes.json").read_text(
            encoding="utf-8"
        )
    )
    requests = [
        (
            "houston",
            {key: houston[key] for key in ("data_pack", "origin_node_id", "destination_node_id")},
            "osm-houston-downtown-20261012",
            houston["distance_m"],
            houston["edge_ids"],
        )
    ]
    for case in controls["expected_distances_m"]:
        request = {"data_pack": controls["data_pack"]}
        for key in ("origin", "destination"):
            point = controls["endpoints"][case[key]]["requested_lat_lon"]
            request[key] = dict(zip(("lat", "lon"), point, strict=True))
        requests.append(
            (
                f"eu:{case['origin']}->{case['destination']}",
                request,
                controls["graph_version"],
                case["distance_m"],
                None,
            )
        )
    records = []
    before = w14.database_counts()
    for name, request, version, distance, edges in requests:
        options = {"headers": identity_headers} if "origin" in request else {}
        body, _ = w14.ok("/api/v1/routes/compare", request, **options)
        pair = w14.RouteComparisonResponse.model_validate(body)
        w14.require(
            pair.graph_version == version and pair.shortest.status == "ok",
            f"{name}: graph or route status changed",
        )
        w14.require(
            math.isclose(pair.shortest.distance_m, distance, abs_tol=1e-6, rel_tol=1e-9),
            f"{name}: physical optimum changed",
        )
        w14.require(pair.safest.status == "unavailable", f"{name}: invented ML route")
        if edges is not None:
            w14.require(pair.shortest.edge_ids == edges, "Houston directed path changed")
        else:
            w14.require(
                pair.risk_version == "eu-risk-unavailable-v1",
                "EU base-only risk provenance changed",
            )
        records.append({"case": name, "request": request, "response": body})
    w14.require(before == w14.database_counts(), "base road controls published ML/results")
    w14.require(endpoint_policy_context() == policy, "EU endpoint policy changed during W16")
    return records


def demonstrate(output: Path, candidate: str, freeze: Path) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", candidate):
        raise ValueError("candidate must be a full checkout commit SHA")
    inventory = json.loads(freeze.read_text(encoding="utf-8"))
    w14.require(
        inventory.get("format") == "router-component-freeze-v1"
        or (
            inventory.get("format") == "w17-component-candidate-v1"
            and inventory.get("status") == "component-candidate"
            and inventory.get("component") == "router"
        ),
        "unknown freeze file; export the checked W17 router candidate before rehearsal",
    )
    policy_context = endpoint_policy_context()
    with TemporaryDirectory() as temporary:
        checkpoint_path = Path(temporary) / "checkpoint.json"
        # Adds the original four ML-aware cases and base forward/reverse/zero controls.
        w14.capture(checkpoint_path)
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        for name, overrides in (
            ("block-103", [{"edge_id": "103", "blocked": True}]),
            ("manual-zero-103", [{"edge_id": "103", "risk_override": 0}]),
        ):
            sid = w14.publish(overrides)
            body, headers = w14.ok(
                "/api/v1/routes/compare-diagnostics",
                {
                    **w14.ROUTE,
                    "risk_context": w14.RISK,
                    "scenario_id": sid,
                },
            )
            pair = w14.validate_pair(body, checkpoint["roads"])
            w14.require(
                pair.baseline.comparison.shortest.edge_ids == ["101", "103", "105"],
                "scenario changed the physical baseline",
            )
            if name == "block-103":
                w14.require(
                    pair.scenario.comparison.shortest.edge_ids == ["107", "109", "111"],
                    "physical route did not avoid blocked 103",
                )
            else:
                segment = next(s for s in pair.scenario.segments.shortest if s.edge_id == "103")
                w14.require(
                    segment.manual_risk == segment.effective_risk == 0
                    and segment.source == "scenario",
                    "manual zero lost in physical trace",
                )
                w14.require(
                    all(s.manual_risk is None for s in pair.baseline.segments.shortest),
                    "manual override leaked into baseline",
                )
            rid = headers["x-scenario-result-id"]
            stored, _ = w14.ok(f"/api/v1/scenarios/{sid}/results/{rid}")
            w14.require(stored["response"] == body, "immutable saved result differs")
            edge = pair.baseline.segments.shortest[0]
            explanation, _ = w14.ok(
                f"/api/v1/risk/explanations/{pair.context.batch_fingerprint}/{edge.edge_id}"
            )
            parsed = w14.RiskExplanationResponse.model_validate(explanation)
            w14.require(
                parsed.batch_fingerprint == pair.context.batch_fingerprint
                and parsed.model_version == pair.context.model_version
                and parsed.graph_version == pair.context.graph_version
                and parsed.network_release_id == pair.context.network_release_id
                and parsed.data_pack == pair.context.data_pack
                and parsed.hazard_id == pair.context.hazard_id
                and parsed.impact_version == pair.context.impact_version
                and parsed.edge_id == edge.edge_id
                and abs(parsed.probability - edge.model_risk) < 1e-7,
                "explanation does not belong to the captured prediction",
            )
            checkpoint["records"].append(
                {
                    "case": name,
                    "scenario_id": sid,
                    "result_id": rid,
                    "overrides": overrides,
                    "stored": stored,
                    "explanation": explanation,
                }
            )
        checkpoint["counts"] = w14.database_counts()
        checkpoint_path.write_text(json.dumps(checkpoint, sort_keys=True), encoding="utf-8")
        # All six pairs are re-read, with no inference/publication during verification.
        w14.verify(checkpoint_path)
        physical = road_controls(policy_context)
        report = {
            "format": "week16-router-rehearsal-v1",
            "status": "ok",
            "candidate_commit": candidate,
            "checked_at": datetime.now(UTC).isoformat(),
            "freeze_sha256": w14.digest(freeze),
            "component_sha256": inventory["component_sha256"],
            "pending_integrations": inventory["pending_integrations"],
            "environment": "disposable restored target; supplemental new calculations",
            "endpoint_policy": policy_context,
            "checkpoint": checkpoint,
            "road_controls": physical,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
    print(f"W16 demonstration: 6 native/ML pairs, immutable reads, full CSV oracle; {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--freeze", required=True, type=Path)
    args = parser.parse_args()
    demonstrate(args.output, args.candidate, args.freeze)


if __name__ == "__main__":
    main()
