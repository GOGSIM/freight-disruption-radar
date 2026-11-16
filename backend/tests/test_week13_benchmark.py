"""Measurement methodology tests plus a fresh-process real-native smoke."""

import copy
import json
import math
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.benchmark_router import cases_for, peak_bytes, run, signed_id, summaries, verify

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "values,median,p95",
    [([0], 0, 0), ([1, 4], 2.5, 4), (list(range(1, 21)), 10.5, 19), ([3, 1, 2], 2, 3)],
)
def test_median_and_nearest_rank(values, median, p95):
    assert summaries(values) == {"median_ms": median, "p95_ms": p95}


@pytest.mark.parametrize("values", [[], [math.nan], [math.inf], [-1]])
def test_reject_invalid_samples(values):
    with pytest.raises(ValueError):
        summaries(values)


@pytest.mark.parametrize("value", [0, True, "01", "-0", "1.0", str(2**63), str(-(2**63) - 1)])
def test_reject_noncanonical_ids(value):
    with pytest.raises(ValueError):
        signed_id(value)


def test_memory_and_signed_limits():
    assert peak_bytes() > 0
    assert signed_id(str(-(2**63))) == -(2**63)
    assert signed_id(str(2**63 - 1)) == 2**63 - 1


def test_extracted_tree_does_not_claim_parent_repository_revision(monkeypatch, tmp_path):
    import scripts.benchmark_router as benchmark

    monkeypatch.setattr(benchmark, "ROOT", tmp_path)
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=str(tmp_path.parent))
    )
    assert benchmark.source_revision() == (None, None)


def test_context_unknown_nodes_and_missing_optimum_are_rejected():
    from etl.providers.road_graph import load_road_graph_snapshot

    snapshot = load_road_graph_snapshot(ROOT / "data/sample/dev-mini/manifest.yaml")
    spec = json.loads((ROOT / "docs/benchmarks/cases/dev-mini.json").read_text())
    assert len(cases_for(spec, snapshot)) == 3
    for modify in (
        lambda s: s.update(graph_version="foreign"),
        lambda s: s["cases"][0].update(source="999999"),
        lambda s: s["cases"][0].update(targets=[]),
        lambda s: s["cases"][0].update(expected_distance_m=None),
        lambda s: s["cases"][1].update(name="forward"),
    ):
        bad = copy.deepcopy(spec)
        modify(bad)
        with pytest.raises(ValueError):
            cases_for(bad, snapshot)


def test_published_eu_control_format_preserves_all_arrival_states():
    spec = json.loads(
        (ROOT / "data/packs/eu-nl-de-be-2024/routing/control-routes.json").read_text()
    )
    ids = {
        signed_id(value)
        for endpoint in spec["endpoints"].values()
        for value in [endpoint["node_id"], *endpoint["target_node_ids"]]
    }
    snapshot = SimpleNamespace(
        data_pack_id=spec["data_pack"],
        graph_version=spec["graph_version"],
        network_release_id=spec["network_release_id"],
        node_count=spec["node_count"],
        edge_count=spec["edge_count"],
        nodes=[SimpleNamespace(node_id=n) for n in ids],
    )
    cases = cases_for(spec, snapshot)
    assert len(cases) == 6
    assert cases[0]["targets"] == spec["endpoints"]["ruhr-duisburg"]["target_node_ids"]


def test_unreachable_validation_and_timeout(monkeypatch, tmp_path):
    case = {"source": "1", "targets": ["2"], "expected_status": "unreachable"}
    result = {
        "status": "unreachable",
        "nodes": [],
        "edges": [],
        "distance_m": None,
        "weighted_risk": None,
        "max_edge_risk": None,
        "expanded_nodes": 1,
    }
    verify(result, {}, case)
    with pytest.raises(ValueError):
        verify({**result, "distance_m": 0}, {}, case)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 1)

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        run(
            SimpleNamespace(
                native_dir=tmp_path,
                manifest=tmp_path,
                cases=tmp_path,
                iterations=1,
                warmup=0,
                smoke=True,
                order="dijkstra-first",
                timeout=1,
            )
        )


@pytest.mark.parametrize("order", ["dijkstra-first", "astar-first"])
def test_real_native_isolated_workers_and_failed_configuration(tmp_path, order):
    native = pytest.importorskip("freight_router_py")
    native_dir = Path(native.__file__).resolve().parent
    command = [
        sys.executable,
        "-m",
        "scripts.benchmark_router",
        "--native-dir",
        str(native_dir),
        "--manifest",
        str(ROOT / "data/sample/dev-mini/manifest.yaml"),
        "--cases",
        str(ROOT / "docs/benchmarks/cases/dev-mini.json"),
        "--iterations",
        "2",
        "--warmup",
        "1",
        "--output",
        str(tmp_path / "result.json"),
        "--smoke",
        "--order",
        order,
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    report = json.loads((tmp_path / "result.json").read_text())
    before, after = report["workers"]
    assert before["worker_id"] != after["worker_id"]
    assert report["purpose"] == "smoke"
    assert report["execution_order"] == (
        ["dijkstra", "astar"] if order == "dijkstra-first" else ["astar", "dijkstra"]
    )
    assert before["binary_sha256"] == after["binary_sha256"]
    assert all(w["memory"]["after_searches_peak_bytes"] > 0 for w in report["workers"])
    for worker in report["workers"]:
        assert len(worker["cases"]) == 3
        assert all(len(c["samples_ms"]) == 2 for c in worker["cases"])
        assert worker["cases"][2]["distance_m"] == 0
    command[command.index("--iterations") + 1] = "0"
    assert subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60).returncode != 0


def test_real_native_unreachable_and_signed_zero(tmp_path):
    native = pytest.importorskip("freight_router_py")
    (tmp_path / "manifest.yaml").write_text(
        "name: benchmark-test\nversion: 1\ntype: synthetic\ngraph_version: test-v1\n"
        "spatial_scope: test\ntemporal_scope: test\n"
        "sources:\n  - id: synthetic\n    upstream_version: local-v1\n",
        encoding="utf-8",
    )
    (tmp_path / "road_nodes.csv").write_text(
        "node_id,lat,lon\n-1,0,0\n0,0,0.0001\n9,1,1\n", encoding="utf-8"
    )
    (tmp_path / "road_edges.csv").write_text(
        "edge_id,from_node,to_node,distance_m,fixture_risk,road_class,geometry\n"
        '0,-1,0,100,0.1,synthetic,"[[0,0],[0.0001,0]]"\n',
        encoding="utf-8",
    )
    spec = {
        "data_pack": "benchmark-test",
        "graph_version": "test-v1",
        "network_release_id": 1,
        "cases": [
            {
                "name": "zero-id",
                "source": "-1",
                "targets": ["0"],
                "expected_status": "ok",
                "expected_distance_m": 100,
            },
            {
                "name": "unreachable",
                "source": "0",
                "targets": ["9"],
                "expected_status": "unreachable",
            },
        ],
    }
    (tmp_path / "cases.json").write_text(json.dumps(spec))
    command = [
        sys.executable,
        "-m",
        "scripts.benchmark_router",
        "--native-dir",
        str(Path(native.__file__).parent),
        "--manifest",
        str(tmp_path / "manifest.yaml"),
        "--cases",
        str(tmp_path / "cases.json"),
        "--output",
        str(tmp_path / "result.json"),
        "--iterations",
        "1",
        "--warmup",
        "0",
        "--smoke",
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    report = json.loads((tmp_path / "result.json").read_text())
    assert all(w["cases"][1]["status"] == "unreachable" for w in report["workers"])
