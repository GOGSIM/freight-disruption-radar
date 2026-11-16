import json

from ml.cli import main
from ml.evaluation.week13 import validation_error_report
from ml.features.io import write_observations
from ml.tests.test_week12 import rows
from ml.training.pipeline import save_artifact, sha256_file
from ml.training.week12 import HOUSTON_GRAPH, HOUSTON_NETWORK, train_week12


def test_error_report_uses_validation_and_preserves_w12_f1_threshold():
    result = train_week12(rows(), dataset_sha256="a" * 64,
                          candidates=("logistic_regression",))
    report = validation_error_report(result.winner, result.split.validation)
    assert report["partition"] == "validation"
    assert report["threshold_matches_w12"]
    assert report["overall"]["rows"] == len(result.split.validation)
    assert report["validation_f1_optimum"]["f1"] == result.threshold_f1
    assert sum(report["overall"][key] for key in ("tp", "fp", "fn", "tn")) == len(
        result.split.validation
    )
    validation_ids = {row.hazard_id for row in result.split.validation}
    assert {item["hazard_id"] for item in report["errors"]} <= validation_ids
    assert {row.hazard_id for row in result.split.test}.isdisjoint(validation_ids)


def test_error_cli_rejects_mismatched_artifact_and_writes_validation_only(tmp_path):
    observations = rows()
    dataset = tmp_path / "history.jsonl"
    write_observations(dataset, observations)
    digest = sha256_file(dataset)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "data_pack": "osm-houston-downtown", "graph_version": HOUSTON_GRAPH,
        "network_release_id": HOUSTON_NETWORK, "dataset_sha256": digest,
        "row_count": len(observations), "source": "synthetic test fixture",
        "provenance_kind": "external", "upstream_version": "test-only",
        "retrieved_at": "2026-11-10T00:00:00Z", "source_release_ids": [11, 12],
    }))
    model = train_week12(observations, dataset_sha256=digest,
                         candidates=("logistic_regression",))
    artifact = tmp_path / "artifact"
    save_artifact(model.winner, artifact, dataset_sha256=digest, report=model.report())
    report_path = tmp_path / "report.json"
    assert main([
        "week13-errors", "--dataset", str(dataset), "--manifest", str(manifest),
        "--artifact-dir", str(artifact), "--report", str(report_path),
    ]) == 0
    report = json.loads(report_path.read_text())
    assert report["partition"] == "validation"
    assert report["threshold_matches_w12"]
