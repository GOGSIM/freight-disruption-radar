"""Road graph provider for the Week 4 routing slice."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from etl.manifest import DataPackManifest, load_manifest
from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult


NODE_COLUMNS = {"node_id", "lat", "lon"}
EDGE_COLUMNS = {"edge_id", "from_node", "to_node", "distance_m", "fixture_risk"}
INT64_MIN = -(2**63)
INT64_MAX = (2**63) - 1


class RoadNodeRecord(BaseModel):
    node_id: int = Field(ge=INT64_MIN, le=INT64_MAX)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class RoadEdgeRecord(BaseModel):
    edge_id: int = Field(ge=INT64_MIN, le=INT64_MAX)
    from_node: int = Field(ge=INT64_MIN, le=INT64_MAX)
    to_node: int = Field(ge=INT64_MIN, le=INT64_MAX)
    distance_m: float = Field(gt=0.0, allow_inf_nan=False)
    fixture_risk: float = Field(default=0.0, ge=0.0, le=1.0)


@dataclass(frozen=True)
class RoadGraphSnapshot:
    data_pack_id: str
    graph_version: str
    network_release_id: int
    nodes: tuple[RoadNodeRecord, ...]
    edges: tuple[RoadEdgeRecord, ...]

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
                            f"edge {edge.edge_id} references missing "
                            f"from_node {edge.from_node}"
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
            network_release_id=self.manifest.version,
            nodes=nodes,
            edges=edges,
        )
        return self.snapshot

    def load(self, normalized_data: RoadGraphSnapshot) -> LoadResult:
        return LoadResult(skipped_count=normalized_data.node_count + normalized_data.edge_count)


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
