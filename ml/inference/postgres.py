"""PostgreSQL-backed Week 8 risk feature repository."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, time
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
with impacted as (
    select distinct edge_id from analytics.hazard_road_impacts where run_id=%s
), baseline as (
    select m.edge_id, sum(m.tonnage)::double precision as baseline_tonnage,
           count(distinct m.commodity_id)::int as commodity_count,
           m.freight_release_id, max(m.period_end) as period_end
    from analytics.mv_edge_freight_load m
    join impacted i on i.edge_id=m.edge_id
    join meta.dataset_releases freight_release on freight_release.id=m.freight_release_id
    where m.network_release_id=%s and m.graph_version=%s
      and m.assignment_version='dev-mini-shortest-v1'
      and freight_release.synthetic_key='dev-mini-freight-v1'
      and m.period_start='2025-01-01' and m.period_end='2026-01-01'
    group by m.edge_id, m.freight_release_id
), route_edges as (
    select distinct re.assignment_id, re.edge_id
    from analytics.od_route_edges re
    join impacted i on i.edge_id=re.edge_id
), route_values as (
    select re.edge_id, f.source_release_id as freight_release_id,
           sum(f.monetary_value)::double precision as baseline_value_usd
    from route_edges re
    join analytics.od_route_assignments a on a.id=re.assignment_id and a.status='ok'
    join core.freight_flows f on f.origin_zone_id=a.origin_zone_id
        and f.destination_zone_id=a.destination_zone_id
    join core.transport_modes mode on mode.id=f.transport_mode_id and mode.code='road'
    where a.network_release_id=%s and a.graph_version=%s
      and a.assignment_version='dev-mini-shortest-v1'
      and f.period_start='2025-01-01' and f.period_end='2026-01-01'
    group by re.edge_id, f.source_release_id
)
select b.edge_id, b.baseline_tonnage, b.commodity_count,
       b.freight_release_id, b.period_end, v.baseline_value_usd
from baseline b
left join route_values v on v.edge_id=b.edge_id
    and v.freight_release_id=b.freight_release_id
"""

BASELINE_METADATA_QUERY = """
/* risk-feature-baseline-metadata */
select distinct m.freight_release_id, m.period_end
from analytics.mv_edge_freight_load m
join meta.dataset_releases freight_release on freight_release.id=m.freight_release_id
where m.network_release_id=%s and m.graph_version=%s
  and m.assignment_version='dev-mini-shortest-v1'
  and freight_release.synthetic_key='dev-mini-freight-v1'
  and m.period_start='2025-01-01' and m.period_end='2026-01-01'
"""


class PostgresFeatureRepository:
    """Read approved v1 inference features from the integrated Week 4–6 schema.

    The synthetic ``dev-mini`` release uses exact edge, graph, assignment, freight
    release and period identities. Other packs need an approved source contract.
    """

    def __init__(self, database_url: str, *, query_runner: QueryRunner | None = None) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL is required for PostgreSQL risk features")
        self.database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        self._query_runner = query_runner
        self.query_observer: Callable[[str], None] | None = None

    @contextmanager
    def _snapshot_queries(self) -> Iterator[QueryRunner]:
        """Use one read-only snapshot for the entire feature calculation."""
        if self._query_runner is not None:
            def observed_query(query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
                if self.query_observer is not None:
                    self.query_observer(query)
                return self._query_runner(query, params)

            yield observed_query
            return
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ModuleNotFoundError as exc:  # pragma: no cover - deployment dependency
            raise RiskFeaturesUnavailable("psycopg is required for PostgreSQL features") from exc
        try:
            with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

                def run_query(query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
                    if self.query_observer is not None:
                        self.query_observer(query)
                    return list(connection.execute(query, params).fetchall())

                yield run_query
        except psycopg.Error as exc:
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
                "other freight releases are not yet approved"
            )
        expected_prefix = f"{data_pack}:"
        if not hazard_id.startswith(expected_prefix):
            raise RiskContextMismatch("hazard identity does not match the requested data pack")

        with self._snapshot_queries() as run_query:
            return self._features_for_snapshot(
                data_pack=data_pack,
                hazard_id=hazard_id,
                graph_version=graph_version,
                impact_version=impact_version,
                run_query=run_query,
            )

    def _features_for_snapshot(
        self,
        *,
        data_pack: str,
        hazard_id: str,
        graph_version: str,
        impact_version: str,
        run_query: QueryRunner,
    ) -> list[RiskFeatureVector]:
        hazards = run_query(HAZARD_QUERY, (hazard_id,))
        if not hazards:
            raise RiskEntityNotFound(f"unknown hazard: {hazard_id}")
        if len(hazards) != 1:
            raise RiskContextMismatch(f"duplicate hazard identity: {hazard_id}")
        hazard = hazards[0]

        runs = run_query(RUNS_QUERY, (hazard["id"],))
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

        rows = run_query(FEATURES_QUERY, (run["id"],))
        if not rows:
            return []
        metadata = run_query(
            BASELINE_METADATA_QUERY,
            (run["network_release_id"], run["graph_version"]),
        )
        if not metadata:
            raise RiskFeaturesUnavailable("synthetic freight baseline is unavailable for dev-mini")
        freight_releases = {item["freight_release_id"] for item in metadata}
        period_ends = {item["period_end"] for item in metadata}
        if len(freight_releases) != 1 or len(period_ends) != 1:
            raise RiskContextMismatch("freight baseline versions are inconsistent")
        baselines = run_query(
            BASELINE_QUERY,
            (run["id"], run["network_release_id"], run["graph_version"],
             run["network_release_id"], run["graph_version"]),
        )
        baseline_by_edge = {str(item["edge_id"]): item for item in baselines}
        if len(baseline_by_edge) != len(baselines):
            raise RiskContextMismatch("duplicate edge freight baseline")
        freight_release_id = freight_releases.pop()
        freight_feature_at = datetime.combine(period_ends.pop(), time.min, tzinfo=UTC)
        if hazard.get("severity") is None or hazard.get("geometry_confidence") is None:
            raise RiskFeaturesUnavailable("hazard features are incomplete")

        observation_time = hazard["start_at"]
        if freight_feature_at > observation_time:
            raise RiskContextMismatch("freight release period exceeds hazard observation time")
        seen: set[str] = set()
        features: list[RiskFeatureVector] = []
        for row in rows:
            if row.get("edge_id") is None or row.get("road_class") is None:
                raise RiskContextMismatch("impact result references an unknown road edge")
            edge_id = str(row["edge_id"])
            if edge_id in seen:
                raise RiskContextMismatch(f"duplicate prediction edge: {edge_id}")
            seen.add(edge_id)
            baseline = baseline_by_edge.get(edge_id)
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
                    source_release_ids=[hazard["source_release_id"], freight_release_id],
                    hazard_type=hazard["hazard_type"],
                    hazard_severity=hazard["severity"],
                    geometry_confidence=hazard["geometry_confidence"],
                    impact_method=run["method"],
                    buffer_m=run["buffer_m"],
                    road_class=row["road_class"],
                    edge_length_m=row["edge_length_m"],
                    event_month=observation_time.month,
                    baseline_tonnage=baseline["baseline_tonnage"] if baseline else 0.0,
                    baseline_value_usd=baseline["baseline_value_usd"] if baseline else 0.0,
                    commodity_count=baseline["commodity_count"] if baseline else 0,
                    freight_feature_at=freight_feature_at,
                )
            )
        return features
