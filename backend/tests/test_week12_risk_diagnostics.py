"""Real native W12 boundary; no graph adapter or production predictions mocked here."""

from concurrent.futures import ThreadPoolExecutor

import pytest

native = pytest.importorskip("freight_router_py")
np = pytest.importorskip("numpy")


def graph(first_id=10):
    return native.RouterGraph(
        "oracle",
        "v1",
        1,
        np.array([1, 2, 3, 4], dtype=np.int64),
        np.zeros(4),
        np.zeros(4),
        np.array([first_id, 11, 20, 21], dtype=np.int64),
        np.array([1, 2, 1, 3], dtype=np.int64),
        np.array([2, 4, 3, 4], dtype=np.int64),
        np.array([100, 100, 150, 150], dtype=np.float64),
        np.full(4, 0.1, dtype=np.float32),
    )


def calculate(
    g,
    manual_ids=(),
    manual=(),
    blocked=(),
    model_ids=(10, 11, 20, 21),
    model=(0.9, 0.9, 0.1, 0.1),
    targets=(4,),
    risk_lambda=2,
):
    return g.compare_diagnostics(
        1, targets, model_ids, model, manual_ids, manual, blocked, risk_lambda
    )


def test_oracle_native_model_manual_provenance_and_isolation():
    g = graph()
    original = calculate(g)
    assert original["baseline"]["shortest"]["route"]["edges"] == [10, 11]
    assert original["baseline"]["safest"]["route"]["edges"] == [20, 21]
    assert original["baseline"]["safest"]["objective_cost"] == pytest.approx(360)
    zero = calculate(g, [10, 11], [0, 0])
    assert zero["scenario"]["safest"]["route"]["edges"] == [10, 11]
    segment = zero["scenario"]["safest"]["segments"][0]
    assert segment["source"] == "scenario" and segment["effective_risk"] == 0
    assert segment["model_risk"] == pytest.approx(0.9)
    equal = calculate(g, [10], [0.9])
    assert equal["scenario"]["shortest"]["segments"][0]["source"] == "scenario"
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda block: calculate(g, blocked=block), [[], [10], [10, 20], []])
        )
    assert results[1]["scenario"]["shortest"]["route"]["edges"] == [20, 21]
    assert results[2]["scenario"]["shortest"]["segments"] == []
    assert results[2]["scenario"]["shortest"]["objective_cost"] is None
    assert all(r["baseline"] == original["baseline"] for r in results)
    assert calculate(g) == original


@pytest.mark.parametrize("edge_id", [-(2**63), 2**63 - 1, 0, -1])
def test_known_signed_ids_and_zero_path(edge_id):
    g = graph(edge_id)
    result = calculate(g, model_ids=[edge_id], model=[0.9], blocked=[edge_id])
    assert result["baseline"]["shortest"]["segments"][0]["edge_id"] == edge_id
    assert result["scenario"]["shortest"]["route"]["edges"] == [20, 21]
    zero = calculate(g, model_ids=[], model=[], targets=[1])["scenario"]["safest"]
    assert zero["segments"] == [] and zero["objective_cost"] == 0


@pytest.mark.parametrize(
    "change",
    [
        {"model_ids": [10, 10], "model": [0.1, 0.2]},
        {"model_ids": [999], "model": [0.1]},
        {"manual_ids": [999], "manual": [0]},
        {"manual_ids": [10, 10], "manual": [0, 0]},
        {"manual_ids": [10], "manual": [True]},
        {"manual_ids": [10], "manual": ["0"]},
        {"manual_ids": [10], "manual": [float("nan")]},
        {"model_ids": [True], "model": [0.1]},
        {"model_ids": [2**63], "model": [0.1]},
        {"blocked": [999]},
        {"blocked": [10, 10]},
        {"blocked": [True]},
        {"model_ids": np.array([[10]]), "model": [0.1]},
        {"model_ids": [10], "model": np.array([[0.1]])},
        {"risk_lambda": True},
        {"risk_lambda": -1},
        {"risk_lambda": float("inf")},
    ],
)
def test_reject_before_even_zero_route(change):
    g = graph()
    with pytest.raises((ValueError, TypeError)):
        calculate(g, targets=[1], **change)
    assert calculate(g)["scenario"]["shortest"]["route"]["edges"] == [10, 11]


def test_partial_and_empty_batch_source_and_lambda_zero():
    partial = calculate(graph(), model_ids=[10], model=[0.9])
    assert partial["baseline"]["shortest"]["segments"][1]["source"] == "base"
    assert partial["baseline"]["safest"]["route"]["edges"] == [20, 21]
    empty = calculate(graph(), model_ids=[], model=[])
    assert empty["baseline"]["safest"]["route"]["edges"] == [10, 11]
    zero = calculate(graph(), risk_lambda=0)
    assert zero["baseline"]["safest"]["route"] == zero["baseline"]["shortest"]["route"]
