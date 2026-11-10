"""Real W11 native boundary: owned inputs, statuses and shared-graph isolation."""

from concurrent.futures import ThreadPoolExecutor

import pytest

native = pytest.importorskip("freight_router_py")
np = pytest.importorskip("numpy")


def graph(first_edge_id=-1):
    return native.RouterGraph(
        "scenario-test",
        "v1",
        1,
        np.array([1, 2, 3, 4], dtype=np.int64),
        np.zeros(4),
        np.zeros(4),
        np.array([first_edge_id, 0, 3, 4, 5], dtype=np.int64),
        np.array([1, 2, 1, 3, 2], dtype=np.int64),
        np.array([2, 4, 3, 4, 1], dtype=np.int64),
        np.array([10, 10, 15, 15, 10], dtype=np.float64),
        np.array([0.1, 0.1, 0.2, 0.2, 0.1], dtype=np.float32),
    )


def path(g, blocked=(), ids=(), risks=(), aware=False, source=1, targets=(4,)):
    return g.scenario_overlay_path(source, targets, blocked, ids, risks, 2, aware)


def test_scenario_overlay_changes_paths_and_preserves_baseline_and_prediction():
    g = graph()
    before = g.shortest_path(1, 4)
    assert before["edges"] == [-1, 0]
    assert path(g, [-1])["edges"] == [3, 4]
    assert path(g, [-1], [-1], [0.0], True)["edges"] == [3, 4]
    assert path(g, [], [-1, 0], [0.9, 0.9], True)["edges"] == [3, 4]
    assert path(g, [], [-1, 0], [0, 0], True)["edges"] == [-1, 0]
    assert g.shortest_path(1, 4) == before
    assert path(g, [-1, 3])["status"] == "unreachable"
    zero = path(g, [-1, 3], source=1, targets=[1])
    assert zero["edges"] == [] and zero["distance_m"] == zero["weighted_risk"] == 0
    assert path(g, [-1], targets=[2, 4])["edges"] == [3, 4]


@pytest.mark.parametrize("edge_id", [-(2**63), 2**63 - 1])
def test_blocked_edge_accepts_both_known_signed_int64_endpoints(edge_id):
    g = graph(first_edge_id=edge_id)
    assert path(g)["edges"] == [edge_id, 0]
    assert path(g, [edge_id])["edges"] == [3, 4]


def test_http_facing_scenario_path_is_the_production_boundary_without_an_adapter():
    descriptors = vars(native.RouterGraph)
    assert descriptors["scenario_path"] is descriptors["scenario_overlay_path"]
    g = graph()
    assert g.scenario_path(1, [4], [-1], [], [], 2, False) == path(g, [-1])
    # A legacy bool-coercing implementation would accept this value instead.
    with pytest.raises(ValueError, match="boolean"):
        g.scenario_path(1, [4], [], [], [], 2, 1)


@pytest.mark.parametrize(
    "blocked", [[-1, -1], [999], [True], ["-1"], [1.5], [2**63], np.array([[-1]]), np.array(-1)]
)
def test_invalid_blocked_ids_are_rejected_before_even_zero_route(blocked):
    with pytest.raises((ValueError, TypeError)):
        path(graph(), blocked, targets=[1])


@pytest.mark.parametrize("value", [0, 1, "false", None, np.bool_(True)])
def test_aware_is_a_strict_boolean(value):
    with pytest.raises(ValueError, match="boolean"):
        path(graph(), aware=value)


def test_invalid_risk_or_lambda_does_not_poison_later_requests():
    g = graph()
    for ids, risks in [
        ([-1, -1], [0, 0]),
        ([999], [0.5]),
        ([-1], [float("nan")]),
        ([-1], [1.000000001]),
        ([-1], [True]),
    ]:
        with pytest.raises(ValueError):
            path(g, [-1], ids, risks, targets=[1])
    with pytest.raises(ValueError):
        g.scenario_overlay_path(1, [1], [], [], [], float("inf"), False)
    assert path(g)["edges"] == [-1, 0]


def test_shared_native_graph_parallel_calls_release_gil_and_keep_owned_overlays():
    g = graph()

    def run(blocked):
        expected = [3, 4] if blocked == [-1] else [-1, 0]
        return all(path(g, blocked)["edges"] == expected for _ in range(100))

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(pool.map(run, [[-1], [3], [], [-1]]))
    assert g.shortest_path(1, 4)["edges"] == [-1, 0]
