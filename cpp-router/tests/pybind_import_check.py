from __future__ import annotations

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

    assert result["status"] == "ok"
    assert result["edges"] == [101, 103, 105]
    assert result["distance_m"] == 3000.0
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
            "invalid", "invalid-v1", 1,
            [1, 1], [29.75, 29.75], [-95.4, -95.4],
            [], [], [], [], [],
        )
    except freight_router_py.GraphLoadError:
        pass
    else:
        raise AssertionError("invalid duplicate node IDs must raise GraphLoadError")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
