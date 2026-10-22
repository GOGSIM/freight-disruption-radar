from __future__ import annotations

import json
import math
import warnings
from pathlib import Path

import numpy as np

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

    overlay_ids = [103, 109]
    overlay_probabilities = [0.9, 0.1]
    shortest_with_risk = router.shortest_path_with_risk(
        1, 6, overlay_ids, overlay_probabilities
    )
    safest = router.risk_aware_path(1, 6, overlay_ids, overlay_probabilities, 2.0)
    assert shortest_with_risk["edges"] == [101, 103, 105]
    assert math.isclose(shortest_with_risk["weighted_risk"], 0.3733333333, rel_tol=1e-6)
    assert math.isclose(shortest_with_risk["max_edge_risk"], 0.9, rel_tol=1e-6)
    assert safest["edges"] == [107, 109, 111]
    assert safest["distance_m"] == 3600.0
    assert math.isclose(safest["weighted_risk"], 0.15, rel_tol=1e-6)
    assert math.isclose(safest["max_edge_risk"], 0.2, rel_tol=1e-6)
    assert router.risk_aware_path(1, 6, overlay_ids, overlay_probabilities, 0.0) == shortest_with_risk
    numpy_safest = router.risk_aware_path(
        1,
        6,
        np.asarray(overlay_ids, dtype=np.int64),
        np.asarray(overlay_probabilities, dtype=np.float32),
        2.0,
    )
    assert numpy_safest == safest

    def expect_value_error(callable_object, message: str | None = None) -> None:
        try:
            callable_object()
        except ValueError as error:
            if message is not None:
                assert message in str(error), str(error)
            return
        raise AssertionError("invalid native input must raise ValueError")

    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103], []))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103, 103], [0.1, 0.2]))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [999], [0.1]))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103.0], [0.1]))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [True], [0.1]))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [[103]], [0.1]))
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103], [[0.1]]))
    expect_value_error(
        lambda: router.shortest_path_with_risk(
            1, 6, np.asarray([[103]], dtype=np.int64), np.asarray([0.1])
        )
    )
    expect_value_error(
        lambda: router.shortest_path_with_risk(
            1, 6, np.asarray([103]), np.asarray([[0.1]], dtype=np.float32)
        )
    )
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103], [True]))
    # NumPy bool/complex scalars can implement lossy __float__ conversions.
    # Validate both entry points, ndarray dtypes, object arrays and scalar lists.
    for invalid_probability in (
        np.bool_(True), np.bool_(False),
        complex(0.5, 7), complex(0.5, 0),
        np.complex64(0.5 + 7j), np.complex128(0.5 + 7j),
        np.clongdouble(0.5 + 7j), np.complex128(0.5 + 0j),
    ):
        for probabilities in (
            [invalid_probability],
            np.asarray([invalid_probability]),
            np.asarray([invalid_probability], dtype=object),
        ):
            expect_value_error(
                lambda: router.shortest_path_with_risk(1, 6, [103], probabilities),
                "risk probability must be a real number",
            )
            expect_value_error(
                lambda: router.risk_aware_path(1, 6, [103], probabilities, 2.0),
                "risk probability must be a real number",
            )
    for real_type in (float, np.float16, np.float32, np.float64, np.longdouble):
        for probabilities in ([real_type(0.5)], np.asarray([0.5], dtype=real_type)):
            assert router.shortest_path_with_risk(1, 6, [103], probabilities) == (
                router.shortest_path_with_risk(1, 6, [103], [0.5])
            )
            assert router.risk_aware_path(1, 6, [103], probabilities, 2.0) == (
                router.risk_aware_path(1, 6, [103], [0.5], 2.0)
            )

    class FloatOnly:
        def __float__(self):
            raise AssertionError("unsupported numeric conversion must never run")

    class IndexOnly:
        def __index__(self):
            raise AssertionError("real inputs must not fall back to __index__")

    def object_sequence(value):
        # np.asarray([array]) can unpack a 0-D value and hide the regression.
        values = np.empty(1, dtype=object)
        values[0] = value
        return values

    invalid_real_values = (
        True, False, np.bool_(True), np.bool_(False),
        complex(0.5, 0), np.complex128(0.5 + 7j),
        np.array(True), np.array(False), np.array(0.5),
        np.array(1, dtype=np.int64), np.array(0.5 + 7j),
        np.array([True]), np.array([0.5]), np.array([[0.5]]),
        np.array(np.array(True), dtype=object),
        np.ma.array(0.5, mask=True), np.ma.masked,
        np.datetime64("2026-10-16"), np.timedelta64(1, "D"),
        "0.5", b"0.5", None, [], {}, FloatOnly(), IndexOnly(),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for value in invalid_real_values:
            for probabilities in ([value], (value,), object_sequence(value)):
                expect_value_error(
                    lambda: router.shortest_path_with_risk(1, 6, [103], probabilities),
                    "risk probability must be a real number",
                )
                for target in (1, 6, 999):
                    expect_value_error(
                        lambda: router.risk_aware_path(1, target, [103], probabilities, 2.0),
                        "risk probability must be a real number",
                    )
            for target in (1, 6, 999):
                expect_value_error(
                    lambda: router.risk_aware_path(1, target, [], [], value),
                    "risk lambda must be a real number",
                )

        # Validate the whole overlay, including values after a valid entry.
        for call in (
            router.shortest_path_with_risk,
            lambda source, target, ids, values: router.risk_aware_path(
                source, target, ids, values, 2.0
            ),
        ):
            expect_value_error(lambda: call(1, 6, [103, 109], [0.1, np.array(True)]))
            assert call(1, 6, overlay_ids, overlay_probabilities)["status"] == "ok"

    for real_type in (
        int, float, np.int8, np.int16, np.int32, np.int64,
        np.uint8, np.uint16, np.uint32, np.uint64,
        np.float16, np.float32, np.float64, np.longdouble,
    ):
        for value in (0, 1):
            scalar = real_type(value)
            for probabilities in ([scalar], (scalar,), np.asarray([scalar]), object_sequence(scalar)):
                for risk_lambda in (0.0, 2.0):
                    assert router.risk_aware_path(1, 6, [103], probabilities, risk_lambda) == (
                        router.risk_aware_path(1, 6, [103], [float(value)], risk_lambda)
                    )
            assert router.risk_aware_path(1, 6, overlay_ids, overlay_probabilities, scalar) == (
                router.risk_aware_path(1, 6, overlay_ids, overlay_probabilities, float(value))
            )
    for invalid_real in (-math.inf, math.nan, math.inf, 10**1000):
        for call in (
            lambda: router.shortest_path_with_risk(1, 6, [103], [invalid_real]),
            lambda: router.risk_aware_path(1, 6, [], [], invalid_real),
        ):
            expect_value_error(call)
    # Linux longdouble can exceed double precision/range; validate before narrowing.
    above_one = np.nextafter(np.longdouble(1), np.longdouble(2))
    below_zero = np.nextafter(np.longdouble(0), np.longdouble(-1))
    for value in (above_one, below_zero):
        expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103], [value]))
        expect_value_error(lambda: router.risk_aware_path(1, 6, [103], [value], 2.0))
    expect_value_error(lambda: router.risk_aware_path(1, 6, [], [], below_zero))
    assert router.shortest_path(1, 6) == result
    expect_value_error(lambda: router.shortest_path_with_risk(1, 6, [103], [1.00000001]))
    expect_value_error(
        lambda: router.shortest_path_with_risk(1, 6, [(2**63)], [0.1])
    )
    for invalid_probability in (-0.1, 1.1, math.nan, math.inf):
        expect_value_error(
            lambda value=invalid_probability: router.shortest_path_with_risk(
                1, 6, [103], [value]
            )
        )
    for invalid_lambda in (-1.0, math.nan, math.inf):
        expect_value_error(
            lambda value=invalid_lambda: router.risk_aware_path(1, 6, [], [], value)
        )
        expect_value_error(
            lambda value=invalid_lambda: router.risk_aware_path(1, 1, [], [], value)
        )

    boundary_router = freight_router_py.RouterGraph(
        "signed-int64",
        "signed-int64-v1",
        1,
        [-(2**63), 0, (2**63) - 1],
        [0.0, 0.0, 0.0],
        [0.0, 0.1, 0.2],
        [-1, 0],
        [-(2**63), 0],
        [0, (2**63) - 1],
        [1.0, 1.0],
        [0.0, 0.0],
    )
    boundary_result = boundary_router.shortest_path_with_risk(
        -(2**63), (2**63) - 1, [-1, 0], [0.25, 0.75]
    )
    assert boundary_result["edges"] == [-1, 0]
    assert boundary_result["weighted_risk"] == 0.5

    class IndexValue:
        def __init__(self, value: int) -> None:
            self.value = value

        def __index__(self) -> int:
            return self.value

    class InvalidIndex:
        def __index__(self):
            return "not an integer"

    class RaisingIndex:
        def __index__(self):
            raise RuntimeError("invalid index implementation")

    # Include nodes 0 and 1: bool must fail type validation, not merely node lookup.
    endpoint_args = (
        "endpoint-types", "endpoint-types-v1", 1,
        [0, 1, 2], [0.0, 0.0, 0.0], [0.0, 0.1, 0.2],
        [1, 2], [0, 1], [1, 2], [1.0, 1.0], [0.0, 0.0],
    )
    endpoint_router = freight_router_py.RouterGraph(*endpoint_args)
    endpoint_calls = (
        endpoint_router.shortest_path,
        endpoint_router.astar_path,
        lambda source, target: endpoint_router.shortest_path_with_risk(source, target, [], []),
        lambda source, target: endpoint_router.risk_aware_path(source, target, [], [], 2.0),
        lambda source, target: freight_router_py.shortest_path_from_snapshot(*endpoint_args, source, target),
        lambda source, target: freight_router_py.astar_path_from_snapshot(*endpoint_args, source, target),
    )
    for call in endpoint_calls:
        expected_route = call(0, 2)
        assert expected_route["nodes"] == [0, 1, 2]
        assert call(np.int64(0), np.int32(2)) == expected_route
        assert call(IndexValue(0), IndexValue(2)) == expected_route
        assert call(IndexValue(999), 2)["status"] == "invalid_source"
        assert call(0, IndexValue(999))["status"] == "invalid_target"
        for invalid_endpoint in (
            True, False, 0.0, "0", None, 2**63, -(2**63) - 1,
            np.bool_(True), np.bool_(False), np.array(0), np.array(True),
            InvalidIndex(), RaisingIndex(), object(),
        ):
            expect_value_error(lambda: call(invalid_endpoint, 2), "source node ID")
            expect_value_error(lambda: call(0, invalid_endpoint), "target node ID")
        assert call(0, 2) == expected_route

    for invalid_id in (np.bool_(True), np.bool_(False), np.array(0), np.array(True)):
        for ids in ([invalid_id], object_sequence(invalid_id)):
            expect_value_error(
                lambda: endpoint_router.shortest_path_with_risk(0, 2, ids, [0.5]),
                "risk edge ID",
            )
            expect_value_error(
                lambda: endpoint_router.risk_aware_path(0, 2, ids, [0.5], 2.0),
                "risk edge ID",
            )

    for call in (
        boundary_router.shortest_path,
        boundary_router.astar_path,
        lambda source, target: boundary_router.shortest_path_with_risk(source, target, [], []),
        lambda source, target: boundary_router.risk_aware_path(source, target, [], [], 2.0),
    ):
        assert call(IndexValue(-(2**63)), np.int64(2**63 - 1))["edges"] == [-1, 0]
        assert call(np.int64(0), IndexValue(2**63 - 1))["edges"] == [0]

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
    same_node_with_risk = router.risk_aware_path(1, 1, [], [], 2.0)
    assert same_node_with_risk["edges"] == []
    assert same_node_with_risk["distance_m"] == 0.0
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
