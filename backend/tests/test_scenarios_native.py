"""Native scenario overlays do not mutate a loaded graph."""

import importlib.util
import json
from pathlib import Path

import pytest

from backend.app import routing
from backend.app.routing import RouterRegistry
from backend.app.schemas import Coordinate

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("freight_router_py") is None, reason="native module required"
)
ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("pack", "manifest", "source", "target"),
    [
        ("dev-mini", "data/sample/dev-mini/manifest.yaml", 1, 6),
        (
            "osm-houston-downtown",
            "data/sample/osm-houston-downtown/manifest.yaml",
            8719227769, 10038109778,
        ),
        (
            "eu-nl-de-be-2024",
            "data/sample/eu-osm-offline/manifest.yaml",
            None, None,
        ),
    ],
)
def test_blocked_edge_is_request_scoped_for_each_ready_graph(pack, manifest, source, target):
    registry = RouterRegistry.from_data_packs({pack: ROOT / manifest})
    if source is None:
        expected = json.loads(
            (ROOT / "data/sample/eu-osm-offline/expected-route.json").read_text(encoding="utf-8")
        )
        snapshot = registry.entry_for(pack).snapshot
        origin = Coordinate(**expected["request"]["origin"])
        destination = Coordinate(**expected["request"]["destination"])
        source = routing._resolve_node(snapshot, explicit_node_id=None, coordinate=origin)
        target = routing._resolve_destination(
            snapshot, explicit_node_id=None, coordinate=destination
        )
    graph = registry.entry_for(pack).graph
    targets = list(target) if isinstance(target, tuple) else [target]
    baseline = graph.scenario_path(source, targets, [], [], [], 0, False)
    assert baseline["status"] == "ok" and baseline["edges"]
    blocked = int(baseline["edges"][0])
    scenario = graph.scenario_path(source, targets, [blocked], [], [], 0, False)
    after = graph.scenario_path(source, targets, [], [], [], 0, False)
    assert scenario["status"] in {"ok", "unreachable"}
    assert blocked not in scenario["edges"]
    assert after == baseline


def test_scenario_native_rejects_invalid_and_duplicate_blocked_ids():
    registry = RouterRegistry.from_data_packs(
        {"dev-mini": ROOT / "data/sample/dev-mini/manifest.yaml"}
    )
    graph = registry.entry_for("dev-mini").graph
    with pytest.raises(ValueError, match="duplicate"):
        graph.scenario_path(1, [6], [101, 101], [], [], 0, False)
    with pytest.raises(ValueError, match="unknown"):
        graph.scenario_path(1, [6], [999999], [], [], 0, False)
    with pytest.raises(ValueError, match="signed"):
        graph.scenario_path(1, [6], [True], [], [], 0, False)
