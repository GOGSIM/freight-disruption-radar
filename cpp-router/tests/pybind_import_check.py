from __future__ import annotations

import json
import math
from pathlib import Path

import freight_router_py


def main() -> int:
    snapshot_args = (
        "dev-mini",
        "dev-mini-v1",
        1,
        [1, 2, 3, 4, 5, 6],
        [29.75, 29.75, 29.75, 29.77, 29.77, 29.75],
        [-95.4, -95.38, -95.36, -95.38, -95.36, -95.34],
        [101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112],
        [1, 2, 2, 3, 3, 6, 1, 4, 4, 5, 5, 6],
        [2, 1, 3, 2, 6, 3, 4, 1, 5, 4, 6, 5],
        [
            1000.0,
            1000.0,
            1000.0,
            1000.0,
            1000.0,
            1000.0,
            1200.0,
            1200.0,
            1200.0,
            1200.0,
            1200.0,
            1200.0,
        ],
        [0.1, 0.1, 0.81, 0.81, 0.12, 0.12, 0.15, 0.15, 0.18, 0.18, 0.2, 0.2],
    )

    router = freight_router_py.RouterGraph(*snapshot_args)
    result = router.shortest_path(1, 6)
    expected = json.loads(
        (Path(__file__).resolve().parents[2] / "contracts" / "examples" / "route-result.json")
        .read_text(encoding="utf-8")
    )

    assert result["status"] == expected["status"]
    assert result["nodes"] == expected["nodes"]
    assert result["edges"] == expected["edges"]
    assert result["distance_m"] == expected["distance_m"]
    assert math.isclose(result["weighted_risk"], expected["weighted_risk"], rel_tol=1e-6)
    assert math.isclose(result["max_edge_risk"], expected["max_edge_risk"], rel_tol=1e-6)
    assert result["expanded_nodes"] == expected["expanded_nodes"]
    astar_result = router.astar_path(1, 6)
    assert astar_result["distance_m"] == result["distance_m"]
    assert astar_result["edges"] == result["edges"]
    assert freight_router_py.astar_path_from_snapshot(*snapshot_args, 1, 6) == astar_result
    compatible_result = freight_router_py.shortest_path_from_snapshot(*snapshot_args, 1, 6)
    assert compatible_result == result
    same_node = freight_router_py.shortest_path_from_snapshot(
        "dev-mini",
        "dev-mini-v1",
        1,
        [1],
        [29.75],
        [-95.4],
        [],
        [],
        [],
        [],
        [],
        1,
        1,
    )
    assert same_node["status"] == "ok"
    assert same_node["edges"] == []
    assert same_node["distance_m"] == 0.0
    assert same_node["weighted_risk"] == 0.0
    assert same_node["max_edge_risk"] == 0.0
    assert router.shortest_path(999, 6)["status"] == "invalid_source"
    assert router.shortest_path(1, 999)["status"] == "invalid_target"

    disconnected = freight_router_py.RouterGraph(
        "native-check",
        "native-check-v1",
        1,
        [1, 2, 3],
        [29.75, 29.75, 29.76],
        [-95.4, -95.39, -95.38],
        [1],
        [1],
        [2],
        [100.0],
        [0.0],
    )
    assert disconnected.shortest_path(1, 3)["status"] == "unreachable"

    try:
        freight_router_py.RouterGraph(
            "invalid",
            "invalid-v1",
            1,
            [1, 1],
            [29.75, 29.75],
            [-95.4, -95.4],
            [],
            [],
            [],
            [],
            [],
        )
    except freight_router_py.GraphLoadError:
        pass
    else:
        raise AssertionError("invalid duplicate node IDs must raise GraphLoadError")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
