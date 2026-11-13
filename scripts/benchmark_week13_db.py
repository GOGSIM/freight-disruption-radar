from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import psycopg

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "database/benchmarks/week-13"


def measure(connection, query, repeats):
    rows = connection.execute(query).fetchall()
    digest = hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()
    connection.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query).fetchone()
    plans = [connection.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query)
             .fetchone()[0][0] for _ in range(repeats)]
    times = sorted(plan["Execution Time"] for plan in plans)
    return {"rows": len(rows), "sha256": digest,
            "median_ms": statistics.median(times),
            "p95_ms": times[math.ceil(len(times) * 0.95) - 1], "plans": plans}


def run(connection, repeats):
    queries = json.loads((INPUT / "queries.json").read_text())
    metadata = connection.execute("SELECT version(),postgis_full_version()").fetchone()
    revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    connection.execute("SET LOCAL statement_timeout = '120s'")
    connection.execute((INPUT / "setup.sql").read_text())
    before = {name: measure(connection, query, repeats) for name, query in queries.items()}
    start = perf_counter()
    candidate = (INPUT / "candidate.sql").read_text().replace("core.road_edges", "w13_roads")
    connection.execute(candidate)
    build_ms = (perf_counter() - start) * 1000
    size = connection.execute("SELECT pg_relation_size('pg_temp.ix_road_edges_geography')")
    index_bytes = size.fetchone()[0]
    connection.execute("ANALYZE w13_roads")
    after = {name: measure(connection, query, repeats) for name, query in queries.items()}
    for name in queries:
        if before[name]["sha256"] != after[name]["sha256"]:
            raise RuntimeError(f"Result changed: {name}")
    if before["distance_selective"]["rows"] == 0:
        raise RuntimeError("Selective fixture must return matches")
    return {"created_at": datetime.now(UTC).isoformat(), "postgres": metadata[0],
            "postgis": metadata[1], "migration": revision, "repeats": repeats,
            "fixture": "synthetic; 100000 roads across 5 graphs; 100000 freight flows",
            "scope": "temporary clones of migrated tables including indexes; no FK/triggers",
            "cache": "warm; one unmeasured query and EXPLAIN per case; before then after",
            "candidate_build_ms": build_ms, "candidate_bytes": index_bytes,
            "before": before, "after": after}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if args.repeats < 2:
        parser.error("--repeats must be at least 2")
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        try:
            result = run(connection, args.repeats)
        finally:
            connection.rollback()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    for name, before in result["before"].items():
        after = result["after"][name]
        print(f"{name}: {before['median_ms']:.3f} -> {after['median_ms']:.3f} ms")


if __name__ == "__main__":
    main()
