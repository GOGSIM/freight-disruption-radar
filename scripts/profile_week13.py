"""Pinned W13 profiling for API, ETL, and offline inference workloads."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import socket
import statistics
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from time import perf_counter_ns, sleep
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BEFORE_SQL = ROOT / "docs/benchmarks/cases/week13-feature-baseline-before.sql"
BEFORE_SQL_SHA256 = "81529ec39f6d7d8bf8fcbf062f04fbf8a5a3610572e91ca4053a913eea0d05e1"


def sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_before_sql() -> str:
    query = BEFORE_SQL.read_text(encoding="utf-8").replace("\r\n", "\n")
    if hashlib.sha256(query.encode("utf-8")).hexdigest() != BEFORE_SQL_SHA256:
        raise ValueError("W13 baseline SQL has changed")
    return query


def summary(values: list[float]) -> dict[str, float]:
    if not values or any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("timing samples must be finite and nonnegative")
    ordered = sorted(values)
    return {
        "median_ms": statistics.median(ordered),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def timed(call: Callable[[], Any]) -> tuple[Any, float]:
    start = perf_counter_ns()
    result = call()
    return result, (perf_counter_ns() - start) / 1_000_000


def profile_api(args: argparse.Namespace) -> dict:
    payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
    encoded = json.dumps(payload).encode("utf-8")

    def start_server() -> tuple[subprocess.Popen, int]:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:create_app", "--factory",
             "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        for _ in range(300):
            if process.poll() is not None:
                raise RuntimeError(f"API server exited: {process.stderr.read().decode()[:500]}")
            try:
                with urlopen(f"http://127.0.0.1:{port}/health/live", timeout=1):
                    return process, port
            except (URLError, TimeoutError):
                sleep(0.1)
        process.terminate()
        raise TimeoutError("API server did not become ready")

    def stop_server(process: subprocess.Popen) -> None:
        process.terminate()
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()

    def post(port: int) -> dict:
        request = Request(
            f"http://127.0.0.1:{port}{args.endpoint}", data=encoded,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urlopen(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as exc:
            raise ValueError(f"API returned {exc.code}: {exc.read()[:300]!r}") from exc

    cold = []
    for _ in range(args.cold_runs):
        started = perf_counter_ns()
        process, port = start_server()
        try:
            post(port)
            elapsed = (perf_counter_ns() - started) / 1_000_000
        finally:
            stop_server(process)
        cold.append(elapsed)
    process, port = start_server()
    try:
        warm = []
        for index in range(args.warmup + args.iterations):
            _, elapsed = timed(lambda port=port: post(port))
            if index >= args.warmup:
                warm.append(elapsed)
    finally:
        stop_server(process)

    from backend.app.risk import build_risk_service
    from backend.app.routing import build_router_registry

    stages: dict[str, list[float]] = defaultdict(list)
    service = build_risk_service()
    graph_version = build_router_registry().entry_for(payload["data_pack"]).snapshot.graph_version
    query_counts = {"feature": 0, "registry": 0}
    query_samples = {"feature": [], "registry": []}
    if hasattr(service, "repository") and hasattr(service.repository, "query_observer"):
        service.repository.query_observer = lambda _sql: query_counts.__setitem__(
            "feature", query_counts["feature"] + 1
        )
    if hasattr(service, "prediction_store") and service.prediction_store is not None:
        service.prediction_store.query_observer = lambda _sql: query_counts.__setitem__(
            "registry", query_counts["registry"] + 1
        )

    def wrap(obj: Any, method: str, key: str) -> None:
        original = getattr(obj, method)

        def measured(*pos: Any, **kw: Any) -> Any:
            result, elapsed = timed(lambda: original(*pos, **kw))
            stages[key].append(elapsed)
            return result

        setattr(obj, method, measured)

    if hasattr(service, "repository"):
        wrap(service.repository, "features_for", "feature_read_ms")
        wrap(service.bundle, "predict_probabilities", "inference_total_ms")
        wrap(service.bundle.preprocessor, "transform", "preprocess_ms")
        if service.prediction_store is not None:
            wrap(service.prediction_store, "record", "registry_write_ms")
    import ml.inference.explanations as explanation_module

    original_explain = explanation_module.explain_rows

    def measured_explain(*pos: Any, **kw: Any) -> Any:
        result, elapsed = timed(lambda: original_explain(*pos, **kw))
        stages["explanation_ms"].append(elapsed)
        return result

    explanation_module.explain_rows = measured_explain
    try:
        for _ in range(args.iterations):
            query_counts["feature"] = 0
            query_counts["registry"] = 0
            service.predict(
                data_pack=payload["data_pack"], hazard_id=payload.get("hazard_id")
                or payload["risk_context"]["hazard_id"],
                graph_version=graph_version,
                impact_version=payload.get("impact_version")
                or payload["risk_context"]["impact_version"],
            )
            for name in query_counts:
                query_samples[name].append(query_counts[name])
    finally:
        explanation_module.explain_rows = original_explain
    return {
        "workload": "api", "endpoint": args.endpoint,
        "payload_sha256": sha256(args.payload),
        "cold_scope": "fresh Uvicorn process startup plus first HTTP request",
        "cold_ms": cold, "cold_summary": summary(cold),
        "warm_ms": warm, "warm_summary": summary(warm),
        "stage_scope": "separate direct RiskModelService calls in profiler process",
        "sql_query_counts": query_samples,
        "stage_samples_ms": dict(stages),
        "stage_summary": {key: summary(values) for key, values in stages.items()},
    }


def profile_etl(args: argparse.Namespace) -> dict:
    from etl.providers.gdacs_geojson import GdacsGeoJsonProvider
    from ml.features.builder import build_dataset
    from ml.features.io import read_jsonl

    samples: dict[str, list[float]] = defaultdict(list)
    counts = None
    for index in range(args.warmup + args.iterations):
        provider = GdacsGeoJsonProvider(args.gdacs_manifest, args.gdacs_input)
        raw, extract = timed(provider.extract)
        validation, validate = timed(lambda provider=provider, raw=raw: provider.validate(raw))
        if not validation.ok:
            raise ValueError(f"GDACS input failed validation: {validation.issues}")
        normalized, normalize = timed(lambda provider=provider, raw=raw: provider.normalize(raw))
        loaded, load = timed(
            lambda provider=provider, normalized=normalized: provider.load(normalized)
        )
        source, read_features = timed(lambda: read_jsonl(args.feature_source))
        observations, build_features = timed(lambda source=source: build_dataset(source))
        counts = {
            "gdacs_normalized": len(normalized), "gdacs_loaded": loaded.skipped_count,
            "feature_observations": len(observations),
        }
        if index >= args.warmup:
            for name, value in (
                ("extract_ms", extract), ("validate_ms", validate),
                ("normalize_ms", normalize), ("load_ms", load),
                ("feature_read_ms", read_features), ("feature_build_ms", build_features),
            ):
                samples[name].append(value)
    return {
        "workload": "etl", "gdacs_manifest_sha256": sha256(args.gdacs_manifest),
        "gdacs_input_sha256": sha256(args.gdacs_input),
        "feature_source_sha256": sha256(args.feature_source),
        "load_scope": "dry run with no database store",
        "counts": counts, "samples_ms": dict(samples),
        "summary": {key: summary(values) for key, values in samples.items()},
    }


def profile_batch(args: argparse.Namespace) -> dict:
    from backend.app.risk import build_risk_service
    from ml.inference.service import RiskInferenceContext, RiskModelService

    service = build_risk_service()
    if not isinstance(service, RiskModelService):
        raise ValueError(service.reason)
    store_configured = service.prediction_store is not None
    # Houston approval is checked by the normal service builder before timing.
    # This workload compares model strategies; registry I/O is measured separately.
    service.prediction_store = None
    contexts_json = json.loads(Path(args.contexts).read_text(encoding="utf-8"))
    if not isinstance(contexts_json, list) or not contexts_json:
        raise ValueError("nonempty JSON context array required")
    contexts = [RiskInferenceContext.model_validate(item) for item in contexts_json]
    samples = {"sequential_ms": [], "batched_ms": []}
    for index in range(args.warmup + args.iterations):
        sequential, before = timed(
            lambda: [service.predict(**context.model_dump()) for context in contexts]
        )
        batched, after = timed(lambda: service.predict_many(contexts))
        def comparable(batch):
            return [item.model_dump() for item in batch.edge_risks]
        if [comparable(item) for item in sequential] != [comparable(item) for item in batched]:
            raise ValueError("batch probabilities differ from sequential inference")
        if index >= args.warmup:
            samples["sequential_ms"].append(before)
            samples["batched_ms"].append(after)
    return {
        "workload": "batch", "contexts_sha256": sha256(args.contexts),
        "context_count": len(contexts),
        "persistence": "disabled after trusted service initialization for timing",
        "store_configured_at_initialization": store_configured,
        "samples_ms": samples,
        "summary": {key: summary(values) for key, values in samples.items()},
    }


def profile_sql(args: argparse.Namespace) -> dict:
    import psycopg
    from psycopg.rows import dict_row

    from ml.inference.postgres import (
        BASELINE_QUERY,
        FEATURES_QUERY,
        HAZARD_QUERY,
        RUNS_QUERY,
    )

    old_query = load_before_sql()
    with psycopg.connect(args.database_url, row_factory=dict_row) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        hazards = connection.execute(HAZARD_QUERY, (args.hazard_id,)).fetchall()
        if len(hazards) != 1:
            raise ValueError("SQL profile requires exactly one known hazard")
        runs = connection.execute(RUNS_QUERY, (hazards[0]["id"],)).fetchall()
        selected = [
            row for row in runs
            if row["graph_version"] == args.graph_version
            and row["impact_version"] == args.impact_version
            and row["computed_at"] is not None
        ]
        if len(selected) != 1:
            raise ValueError("SQL profile requires exactly one ready impact run")
        run = selected[0]
        impacted = connection.execute(FEATURES_QUERY, (run["id"],)).fetchall()
        impacted_ids = {row["edge_id"] for row in impacted}
        common = (run["network_release_id"], run["graph_version"])
        old_params = (*common, *common)
        new_params = (run["id"], *common, *common)

        def normalized(query, params):
            rows = [
                row for row in connection.execute(query, params).fetchall()
                if row["edge_id"] in impacted_ids
            ]
            return sorted(
                (tuple(sorted(row.items())) for row in rows),
                key=lambda row: str(row),
            )

        if normalized(old_query, old_params) != normalized(BASELINE_QUERY, new_params):
            raise ValueError("optimized baseline SQL changed feature values")
        samples = {"old_ms": [], "new_ms": []}
        plans = {}
        for index in range(args.warmup + args.iterations):
            order = ("old", "new") if index % 2 == 0 else ("new", "old")
            for name in order:
                query, params = (
                    (old_query, old_params) if name == "old"
                    else (BASELINE_QUERY, new_params)
                )
                plan = connection.execute(
                    "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query, params
                ).fetchone()["QUERY PLAN"][0]
                if index >= args.warmup:
                    samples[f"{name}_ms"].append(plan["Execution Time"])
                    plans[name] = plan
    return {
        "workload": "sql", "hazard_id": args.hazard_id,
        "graph_version": args.graph_version, "impact_version": args.impact_version,
        "run_id": run["id"], "impacted_edges": len(impacted),
        "old_query_source": str(BEFORE_SQL.relative_to(ROOT)),
        "old_query_sha256": BEFORE_SQL_SHA256,
        "new_query_sha256": hashlib.sha256(BASELINE_QUERY.encode("utf-8")).hexdigest(),
        "result_equivalent": True, "isolation": "repeatable read, read only",
        "samples_ms": samples,
        "summary": {key: summary(values) for key, values in samples.items()},
        "explain_plans": plans,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--iterations", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=3)
    sub = parser.add_subparsers(dest="workload", required=True)
    api = sub.add_parser("api")
    api.add_argument("--endpoint", required=True, choices=[
        "/api/v1/risk/predict", "/api/v1/routes/compare-diagnostics",
    ])
    api.add_argument("--payload", required=True)
    api.add_argument("--cold-runs", type=int, default=3)
    etl = sub.add_parser("etl")
    etl.add_argument("--gdacs-manifest", required=True)
    etl.add_argument("--gdacs-input", required=True)
    etl.add_argument("--feature-source", required=True)
    batch = sub.add_parser("batch")
    batch.add_argument("--contexts", required=True)
    sql = sub.add_parser("sql")
    sql.add_argument("--database-url", required=True)
    sql.add_argument("--hazard-id", required=True)
    sql.add_argument("--graph-version", required=True)
    sql.add_argument("--impact-version", required=True)
    args = parser.parse_args(argv)
    if args.iterations < 1 or args.warmup < 0 or (args.workload == "api" and args.cold_runs < 1):
        parser.error("iterations and cold-runs must be positive; warmup must be nonnegative")
    results = {
        "api": profile_api, "etl": profile_etl,
        "batch": profile_batch, "sql": profile_sql,
    }[args.workload](args)
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    report = {
        "format": "week13-profile-v1", "code_revision": revision.stdout.strip() or None,
        "tracked_changes_at_measurement": bool(subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
            capture_output=True, text=True, check=False,
        ).stdout.strip()),
        "python": sys.version, "platform": platform.platform(),
        "iterations": args.iterations, "warmup": args.warmup,
        **results,
    }
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"W13 {args.workload} profile ready: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
