"""PostgreSQL-backed Week 8 risk feature repository."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from ml.features.schema import RiskFeatureVector
from ml.inference.service import (
    RiskContextMismatch,
    RiskEntityNotFound,
    RiskFeaturesUnavailable,
)

QueryRunner = Callable[[str, tuple[Any, ...]], list[dict[str, Any]]]

HAZARD_QUERY = """
/* risk-feature-hazard */
select h.id, h.source_record_id, h.source_release_id, h.start_at, h.severity,
       t.code as hazard_type,
       avg(g.confidence)::double precision as geometry_confidence
from core.hazard_events h
join core.hazard_types t on t.id = h.hazard_type_id
left join core.hazard_geometries g on g.hazard_id = h.id
where h.source_record_id = %s
group by h.id, h.source_record_id, h.source_release_id, h.start_at, h.severity, t.code
"""

RUNS_QUERY = """
/* risk-feature-runs */
select id, network_release_id, graph_version, impact_version, method, buffer_m,
       computed_at,
       case when computed_at is null then 'pending' else 'ready' end as status
from analytics.impact_runs
where hazard_id = %s
order by computed_at desc nulls last, id desc
"""

FEATURES_QUERY = """
/* risk-feature-rows */
select i.edge_id, e.road_class, e.length_m as edge_length_m
from analytics.hazard_road_impacts i
left join core.road_edges e
  on e.id = i.edge_id
 and e.network_release_id = i.network_release_id
 and e.graph_version = i.graph_version
where i.run_id = %s
order by i.edge_id
"""

BASELINE_QUERY = """
/* risk-feature-baseline */
select f.total_tonnage::double precision as baseline_tonnage,
       f.total_value_usd::double precision as baseline_value_usd,
       (select count(*)::int from app.freight_summary_commodities c
         where c.data_pack = f.data_pack) as commodity_count
from app.freight_summary f
where f.data_pack = %s
"""


class PostgresFeatureRepository:
    """Read approved v1 inference features from the integrated Week 4–6 schema.

    The current database contract has an approved synthetic freight baseline only
    for ``dev-mini``. Other packs fail explicitly until ``mv_edge_freight_load`` is
    designed and approved by the database owner.
    """

    def __init__(self, database_url: str, *, query_runner: QueryRunner | None = None) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL is required for PostgreSQL risk features")
        self.database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        self._run_query = query_runner or self._query

    def _query(self, query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ModuleNotFoundError as exc:  # pragma: no cover - deployment dependency
            raise RiskFeaturesUnavailable("psycopg is required for PostgreSQL features") from exc
        try:
            with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(query, params)
                    return list(cursor.fetchall())
        except RiskFeaturesUnavailable:
            raise
        except Exception as exc:
            raise RiskFeaturesUnavailable("PostgreSQL feature calculation is unavailable") from exc

    def features_for(
        self,
        *,
        data_pack: str,
        hazard_id: str,
        graph_version: str,
        impact_version: str,
    ) -> list[RiskFeatureVector]:
        if data_pack != "dev-mini":
            raise RiskFeaturesUnavailable(
                "DB-backed risk features currently support only dev-mini; "
                "mv_edge_freight_load is not yet approved"
            )
        expected_prefix = f"{data_pack}:"
        if not hazard_id.startswith(expected_prefix):
            raise RiskContextMismatch("hazard identity does not match the requested data pack")

        hazards = self._run_query(HAZARD_QUERY, (hazard_id,))
        if not hazards:
            raise RiskEntityNotFound(f"unknown hazard: {hazard_id}")
        if len(hazards) != 1:
            raise RiskContextMismatch(f"duplicate hazard identity: {hazard_id}")
        hazard = hazards[0]

        runs = self._run_query(RUNS_QUERY, (hazard["id"],))
        selected = [
            run
            for run in runs
            if run["graph_version"] == graph_version and run["impact_version"] == impact_version
        ]
        if not selected:
            if runs:
                available = sorted(
                    (str(run["graph_version"]), str(run["impact_version"])) for run in runs
                )
                raise RiskContextMismatch(
                    "feature versions do not match the request; "
                    f"requested=({graph_version}, {impact_version}), available={available}"
                )
            raise RiskFeaturesUnavailable(
                f"feature calculation has not started for hazard: {hazard_id}"
            )
        if len(selected) != 1:
            raise RiskContextMismatch("duplicate impact calculation context")
        run = selected[0]
        run_status = str(run.get("status") or "ready")
        if run_status != "ready" or run.get("computed_at") is None:
            reason = run.get("error") or run.get("unavailable_reason") or "not completed"
            raise RiskFeaturesUnavailable(
                f"feature calculation is {run_status} for hazard {hazard_id}: {reason}"
            )

        rows = self._run_query(FEATURES_QUERY, (run["id"],))
        if not rows:
            return []
        baselines = self._run_query(BASELINE_QUERY, (data_pack,))
        if len(baselines) != 1:
            raise RiskFeaturesUnavailable("synthetic freight baseline is unavailable for dev-mini")
        baseline = baselines[0]
        if hazard.get("severity") is None or hazard.get("geometry_confidence") is None:
            raise RiskFeaturesUnavailable("hazard features are incomplete")

        observation_time = hazard["start_at"]
        seen: set[str] = set()
        features: list[RiskFeatureVector] = []
        for row in rows:
            if row.get("edge_id") is None or row.get("road_class") is None:
                raise RiskContextMismatch("impact result references an unknown road edge")
            edge_id = str(row["edge_id"])
            if edge_id in seen:
                raise RiskContextMismatch(f"duplicate prediction edge: {edge_id}")
            seen.add(edge_id)
            features.append(
                RiskFeatureVector(
                    feature_schema_version="risk-features-v1",
                    data_pack=data_pack,
                    observation_time=observation_time,
                    feature_cutoff_at=observation_time,
                    hazard_id=hazard_id,
                    edge_id=edge_id,
                    network_release_id=run["network_release_id"],
                    graph_version=run["graph_version"],
                    impact_version=run["impact_version"],
                    source_release_ids=[hazard["source_release_id"]],
                    hazard_type=hazard["hazard_type"],
                    hazard_severity=hazard["severity"],
                    geometry_confidence=hazard["geometry_confidence"],
                    impact_method=run["method"],
                    buffer_m=run["buffer_m"],
                    road_class=row["road_class"],
                    edge_length_m=row["edge_length_m"],
                    event_month=observation_time.month,
                    baseline_tonnage=baseline["baseline_tonnage"],
                    baseline_value_usd=baseline["baseline_value_usd"],
                    commodity_count=baseline["commodity_count"],
                    freight_feature_at=observation_time - timedelta(days=1),
                )
            )
        return features
