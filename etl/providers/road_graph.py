"""Road graph provider for the Week 4 routing slice."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from etl.manifest import DataPackManifest, load_manifest
from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult

NODE_COLUMNS = {"node_id", "lat", "lon"}
EDGE_COLUMNS = {"edge_id", "from_node", "to_node", "distance_m", "fixture_risk"}


class RoadNodeRecord(BaseModel):
    node_id: int
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class RoadEdgeRecord(BaseModel):
    edge_id: int
    from_node: int
    to_node: int
    distance_m: float = Field(gt=0.0)
    fixture_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    osm_way_id: int | None = None
    road_class: str = "unclassified"
    geometry: list[tuple[float, float]] | None = None

    @field_validator("osm_way_id", mode="before")
    @classmethod
    def parse_optional_osm_way_id(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("geometry", mode="before")
    @classmethod
    def parse_geometry(cls, value: object) -> object:
        if value is None or value == "":
            return None
        if isinstance(value, str):
            return json.loads(value)
        return value

    @field_validator("geometry")
    @classmethod
    def validate_geometry(
        cls, value: list[tuple[float, float]] | None
    ) -> list[tuple[float, float]] | None:
        if value is None:
            return None
        if len(value) < 2:
            raise ValueError("edge geometry must contain at least two positions")
        for lon, lat in value:
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("edge geometry must use WGS84 longitude/latitude")
        return value


@dataclass(frozen=True)
class RoadCoordinateEndpoint:
    physical_node_id: int
    start_node: RoadNodeRecord
    arrival_node_ids: tuple[int, ...]


def coordinate_endpoints(path: Path, nodes: tuple[RoadNodeRecord, ...]):
    states = json.loads(path.read_text(encoding="utf-8"))
    by_id = {str(n.node_id): n for n in nodes}
    if not isinstance(states, dict) or set(states) != set(by_id):
        raise ValueError("Turn-state metadata does not match graph nodes")
    groups: dict[int, list[tuple[RoadNodeRecord, str]]] = {}
    for key, state in states.items():
        if not isinstance(state, dict):
            raise ValueError("Turn-state metadata entry must be an object")
        physical = state.get("osm_node_id")
        kind = state.get("kind")
        if (
            isinstance(physical, bool)
            or not isinstance(physical, int)
            or not -(2**63) <= physical < 2**63
            or kind not in {"start", "arrival"}
        ):
            raise ValueError("Invalid physical turn-state identity")
        groups.setdefault(physical, []).append((by_id[key], kind))
    endpoints = []
    for physical, group in sorted(groups.items()):
        starts = [node for node, kind in group if kind == "start"]
        if len(starts) != 1 or len({(n.lat, n.lon) for n, _ in group}) != 1:
            raise ValueError("Turn-state endpoint needs one neutral start and coherent coordinates")
        endpoints.append(
            RoadCoordinateEndpoint(physical, starts[0], tuple(sorted(n.node_id for n, _ in group)))
        )
    return tuple(endpoints)


@dataclass(frozen=True)
class RoadGraphSnapshot:
    data_pack_id: str
    graph_version: str
    network_release_id: int
    nodes: tuple[RoadNodeRecord, ...]
    edges: tuple[RoadEdgeRecord, ...]
    road_geometry_source: Literal["file", "postgis"] = "file"
    coordinate_endpoints: tuple[RoadCoordinateEndpoint, ...] = ()

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    @property
    def node_ids(self) -> list[int]:
        return [node.node_id for node in self.nodes]

    @property
    def node_lat(self) -> list[float]:
        return [node.lat for node in self.nodes]

    @property
    def node_lon(self) -> list[float]:
        return [node.lon for node in self.nodes]

    @property
    def edge_ids(self) -> list[int]:
        return [edge.edge_id for edge in self.edges]

    @property
    def edge_from(self) -> list[int]:
        return [edge.from_node for edge in self.edges]

    @property
    def edge_to(self) -> list[int]:
        return [edge.to_node for edge in self.edges]

    @property
    def edge_distance(self) -> list[float]:
        return [edge.distance_m for edge in self.edges]

    @property
    def edge_base_risk(self) -> list[float]:
        return [edge.fixture_risk for edge in self.edges]

    def as_graph_snapshot_payload(self) -> dict[str, Any]:
        return {
            "data_pack_id": self.data_pack_id,
            "graph_version": self.graph_version,
            "network_release_id": self.network_release_id,
            "node_ids": self.node_ids,
            "node_lat": self.node_lat,
            "node_lon": self.node_lon,
            "edge_ids": self.edge_ids,
            "edge_from": self.edge_from,
            "edge_to": self.edge_to,
            "edge_distance": self.edge_distance,
            "edge_base_risk": self.edge_base_risk,
        }


class RoadGraphProvider(BaseProvider):
    def __init__(
        self,
        manifest_path: str | Path,
        nodes_path: str | Path | None = None,
        edges_path: str | Path | None = None,
        database_url: str | None = None,
    ) -> None:
        super().__init__(name="road_graph")
        self.manifest_path = Path(manifest_path)
        self.manifest = load_manifest(self.manifest_path)
        self.nodes_path = (
            Path(nodes_path) if nodes_path else self.manifest_path.with_name("road_nodes.csv")
        )
        self.edges_path = (
            Path(edges_path) if edges_path else self.manifest_path.with_name("road_edges.csv")
        )
        self.snapshot: RoadGraphSnapshot | None = None
        self.database_url = database_url

    def extract(self) -> dict[str, list[dict[str, str]]]:
        return {
            "nodes": _read_csv(self.nodes_path),
            "edges": _read_csv(self.edges_path),
        }

    def validate(self, raw_data: dict[str, list[dict[str, str]]]) -> ValidationResult:
        issues: list[ValidationIssue] = []
        raw_nodes = raw_data.get("nodes", [])
        raw_edges = raw_data.get("edges", [])

        issues.extend(_missing_column_issues("road_nodes.csv", NODE_COLUMNS, raw_nodes))
        issues.extend(_missing_column_issues("road_edges.csv", EDGE_COLUMNS, raw_edges))
        if issues:
            return ValidationResult(issues=issues)

        nodes: list[RoadNodeRecord] = []
        edges: list[RoadEdgeRecord] = []
        node_ids: set[int] = set()
        edge_ids: set[int] = set()

        for index, row in enumerate(raw_nodes, start=2):
            try:
                node = RoadNodeRecord.model_validate(row)
            except Exception as exc:
                issues.append(
                    ValidationIssue(
                        code="ROAD_NODE_INVALID",
                        message=f"invalid node at CSV line {index}: {exc}",
                    )
                )
                continue
            if node.node_id in node_ids:
                issues.append(
                    ValidationIssue(
                        code="ROAD_NODE_DUPLICATE_ID",
                        message=f"duplicate node_id at CSV line {index}: {node.node_id}",
                        field="node_id",
                    )
                )
            node_ids.add(node.node_id)
            nodes.append(node)

        for index, row in enumerate(raw_edges, start=2):
            try:
                edge = RoadEdgeRecord.model_validate(row)
            except Exception as exc:
                issues.append(
                    ValidationIssue(
                        code="ROAD_EDGE_INVALID",
                        message=f"invalid edge at CSV line {index}: {exc}",
                    )
                )
                continue
            if edge.edge_id in edge_ids:
                issues.append(
                    ValidationIssue(
                        code="ROAD_EDGE_DUPLICATE_ID",
                        message=f"duplicate edge_id at CSV line {index}: {edge.edge_id}",
                        field="edge_id",
                    )
                )
            if edge.from_node not in node_ids:
                issues.append(
                    ValidationIssue(
                        code="ROAD_EDGE_MISSING_FROM_NODE",
                        message=(
                            f"edge {edge.edge_id} references missing from_node {edge.from_node}"
                        ),
                        field="from_node",
                    )
                )
            if edge.to_node not in node_ids:
                issues.append(
                    ValidationIssue(
                        code="ROAD_EDGE_MISSING_TO_NODE",
                        message=f"edge {edge.edge_id} references missing to_node {edge.to_node}",
                        field="to_node",
                    )
                )
            if self.manifest.type == "real" and edge.geometry is None:
                issues.append(
                    ValidationIssue(
                        code="ROAD_EDGE_MISSING_GEOMETRY",
                        message=f"real OSM edge {edge.edge_id} has no geometry",
                        field="geometry",
                    )
                )
            edge_ids.add(edge.edge_id)
            edges.append(edge)

        if not nodes:
            issues.append(
                ValidationIssue(code="ROAD_GRAPH_EMPTY_NODES", message="road graph has no nodes")
            )
        if not edges:
            issues.append(
                ValidationIssue(code="ROAD_GRAPH_EMPTY_EDGES", message="road graph has no edges")
            )

        return ValidationResult(issues=issues)

    def normalize(self, raw_data: dict[str, list[dict[str, str]]]) -> RoadGraphSnapshot:
        nodes = tuple(
            sorted(
                (RoadNodeRecord.model_validate(row) for row in raw_data["nodes"]),
                key=lambda node: node.node_id,
            )
        )
        edges = tuple(
            sorted(
                (RoadEdgeRecord.model_validate(row) for row in raw_data["edges"]),
                key=lambda edge: edge.edge_id,
            )
        )
        self.snapshot = RoadGraphSnapshot(
            data_pack_id=self.manifest.name,
            graph_version=(
                self.manifest.graph_version
                or f"{self.manifest.name}-graph-v{self.manifest.version}"
            ),
            network_release_id=self.manifest.network_release_id or self.manifest.version,
            nodes=nodes,
            edges=edges,
            road_geometry_source=self.manifest.road_geometry_source,
            coordinate_endpoints=(
                coordinate_endpoints(
                    self.manifest_path.with_name(self.manifest.turn_state_file), nodes
                )
                if self.manifest.turn_state_file
                else ()
            ),
        )
        return self.snapshot

    def load(self, normalized_data: RoadGraphSnapshot) -> LoadResult:
        if self.database_url:
            return RoadGraphPostgresStore(self.database_url).replace_snapshot(
                normalized_data, self.manifest
            )
        return LoadResult(skipped_count=normalized_data.node_count + normalized_data.edge_count)


class RoadGraphPostgresStore:
    """Idempotently load one validated road snapshot into PostGIS."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)

    def replace_snapshot(
        self, snapshot: RoadGraphSnapshot, manifest: DataPackManifest
    ) -> LoadResult:
        try:
            import psycopg
            from psycopg.types.json import Json
        except ModuleNotFoundError as exc:  # pragma: no cover - deployment dependency
            raise RuntimeError("psycopg is required for --database-url") from exc

        source = manifest.sources[0]
        proposed_source_id = snapshot.network_release_id * 10
        provenance_kind = "synthetic" if manifest.type == "synthetic" else "external"
        synthetic_key = (
            f"{manifest.name}:{source.upstream_version}" if provenance_kind == "synthetic" else None
        )
        source_name = (
            "Synthetic development graph"
            if provenance_kind == "synthetic"
            else "OpenStreetMap via Overpass"
        )
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """select id, ST_X(geom), ST_Y(geom) from core.road_nodes
                       where network_release_id=%s and graph_version=%s order by id""",
                    (snapshot.network_release_id, snapshot.graph_version),
                )
                saved_nodes = cur.fetchall()
                cur.execute(
                    """with expected as (
                           select edge_id, geometry
                           from jsonb_to_recordset(%s::jsonb)
                                as item(edge_id bigint, geometry jsonb)
                       )
                       select edge.id, edge.from_node_id, edge.to_node_id,
                              edge.osm_way_id, edge.road_class, edge.length_m,
                              ST_OrderingEquals(
                                  edge.geom,
                                  ST_SetSRID(ST_GeomFromGeoJSON(expected.geometry::text), 4326)
                              ) as geometry_matches
                       from core.road_edges edge
                       left join expected on expected.edge_id=edge.id
                       where edge.network_release_id=%s and edge.graph_version=%s
                       order by edge.id""",
                    (
                        Json(
                            [
                                {
                                    "edge_id": edge.edge_id,
                                    "geometry": {
                                        "type": "LineString",
                                        "coordinates": edge.geometry,
                                    },
                                }
                                for edge in snapshot.edges
                            ]
                        ),
                        snapshot.network_release_id,
                        snapshot.graph_version,
                    ),
                )
                saved_edges = cur.fetchall()
                if saved_nodes or saved_edges:
                    expected_nodes = [(n.node_id, n.lon, n.lat) for n in snapshot.nodes]
                    expected_edges = [
                        (
                            e.edge_id,
                            e.from_node,
                            e.to_node,
                            e.osm_way_id,
                            e.road_class,
                            e.distance_m,
                            True,
                        )
                        for e in snapshot.edges
                    ]
                    if saved_nodes == expected_nodes and saved_edges == expected_edges:
                        return LoadResult(skipped_count=snapshot.node_count + snapshot.edge_count)
                    raise ValueError(
                        "Graph snapshot differs from the stored version; use a new graph version"
                    )
                cur.execute(
                    """
                    insert into meta.data_sources (id, code, name, description)
                    values (%s, %s, %s, %s)
                    on conflict (code) do update set
                        name=excluded.name,
                        description=excluded.description
                    returning id
                    """,
                    (proposed_source_id, source.id, source_name, manifest.notes),
                )
                source_id = cur.fetchone()[0]
                cur.execute(
                    """
                    insert into meta.dataset_releases (
                        id, source_id, provenance_kind, upstream_version,
                        synthetic_key, retrieved_at,
                        source_url, sha256, file_size, spatial_scope, temporal_scope, schema_version
                    ) values (
                        %s, %s, %s, %s, %s, %s::timestamptz, %s,
                        %s, %s, %s, %s, 'graph-snapshot-v0'
                    )
                    on conflict (id) do update set
                        provenance_kind=excluded.provenance_kind,
                        upstream_version=excluded.upstream_version,
                        synthetic_key=excluded.synthetic_key,
                        retrieved_at=excluded.retrieved_at,
                        source_url=excluded.source_url,
                        sha256=excluded.sha256,
                        file_size=excluded.file_size,
                        spatial_scope=excluded.spatial_scope,
                        temporal_scope=excluded.temporal_scope
                    """,
                    (
                        snapshot.network_release_id,
                        source_id,
                        provenance_kind,
                        source.upstream_version,
                        synthetic_key,
                        None if provenance_kind == "synthetic" else source.upstream_version,
                        source.url,
                        source.sha256,
                        source.file_size,
                        manifest.spatial_scope,
                        manifest.temporal_scope,
                    ),
                )
                cur.execute(
                    """
                    delete from core.zone_connectors
                    where network_release_id=%s and graph_version=%s
                    """,
                    (snapshot.network_release_id, snapshot.graph_version),
                )
                cur.execute(
                    "delete from core.road_edges where network_release_id=%s and graph_version=%s",
                    (snapshot.network_release_id, snapshot.graph_version),
                )
                cur.execute(
                    "delete from core.road_nodes where network_release_id=%s and graph_version=%s",
                    (snapshot.network_release_id, snapshot.graph_version),
                )
                cur.executemany(
                    """
                    insert into core.road_nodes (
                        id, network_release_id, graph_version, source_record_id, geom
                    ) values (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                    """,
                    [
                        (
                            node.node_id,
                            snapshot.network_release_id,
                            snapshot.graph_version,
                            str(node.node_id),
                            node.lon,
                            node.lat,
                        )
                        for node in snapshot.nodes
                    ],
                )
                cur.executemany(
                    """
                    insert into core.road_edges (
                        id, network_release_id, graph_version, source_record_id,
                        osm_way_id, from_node_id, to_node_id, road_class, length_m, geom
                    ) values (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)
                    )
                    """,
                    [
                        (
                            edge.edge_id,
                            snapshot.network_release_id,
                            snapshot.graph_version,
                            f"{edge.osm_way_id or 'local'}:{edge.edge_id}",
                            edge.osm_way_id,
                            edge.from_node,
                            edge.to_node,
                            edge.road_class,
                            edge.distance_m,
                            Json({"type": "LineString", "coordinates": edge.geometry}),
                        )
                        for edge in snapshot.edges
                    ],
                )
        return LoadResult(inserted_count=snapshot.node_count + snapshot.edge_count)


def load_road_graph_snapshot(manifest_path: str | Path) -> RoadGraphSnapshot:
    provider = RoadGraphProvider(manifest_path)
    result = provider.run()
    if not result.validation.ok:
        messages = "; ".join(issue.message for issue in result.validation.issues)
        raise ValueError(f"Invalid road graph: {messages}")
    if provider.snapshot is None:
        raise ValueError("Road graph provider did not produce a snapshot")
    return provider.snapshot


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        return [dict(row) for row in reader]


def _missing_column_issues(
    filename: str,
    required_columns: set[str],
    rows: list[dict[str, str]],
) -> list[ValidationIssue]:
    if not rows:
        return [
            ValidationIssue(
                code="ROAD_GRAPH_EMPTY_SOURCE",
                message=f"{filename} contains no rows",
            )
        ]
    missing_columns = required_columns.difference(rows[0])
    return [
        ValidationIssue(
            code="ROAD_GRAPH_MISSING_COLUMN",
            message=f"{filename} missing required column: {column}",
            field=column,
        )
        for column in sorted(missing_columns)
    ]
