"""Hazard provider for the Week 5 NOAA/FEMA/GDACS ingestion slice."""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from etl.manifest import DataPackManifest, load_manifest
from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult

NOAA_COLUMNS = {
    "event_id",
    "event_type",
    "severity",
    "start_at",
    "end_at",
    "min_lon",
    "min_lat",
    "max_lon",
    "max_lat",
}
FEMA_COLUMNS = {
    "disaster_number",
    "incident_type",
    "declaration_date",
    "incident_end_date",
    "state",
    "designated_area",
    "latitude",
    "longitude",
}
TAXONOMY = {
    "coastal flood": "flood",
    "flood": "flood",
    "flash flood": "flood",
    "hurricane": "storm",
    "severe storm": "storm",
    "storm": "storm",
    "tropical cyclone": "storm",
    "wildfire": "wildfire",
}
GDACS_SEVERITY = {
    "green": 0.25,
    "orange": 0.65,
    "red": 0.9,
}


class NormalizedHazardRecord(BaseModel):
    id: str = Field(min_length=1)
    type: Literal["flood", "storm", "wildfire", "other"]
    severity: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    start_at: datetime
    end_at: datetime | None = None
    source: Literal["noaa", "fema", "gdacs"]
    source_event_id: str = Field(min_length=1)
    geometry_method: str
    confidence: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    geometry: dict[str, Any]

    @field_validator("start_at", "end_at")
    @classmethod
    def require_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @field_validator("geometry")
    @classmethod
    def require_valid_geometry(cls, value: dict[str, Any]) -> dict[str, Any]:
        _validate_geojson_geometry(value)
        return value

    @model_validator(mode="after")
    def require_chronological_interval(self) -> NormalizedHazardRecord:
        if self.end_at is not None and self.end_at < self.start_at:
            raise ValueError("end_at must be later than or equal to start_at")
        return self

    def as_list_item(self) -> dict[str, Any]:
        return self.model_dump(
            mode="json",
            include={
                "id",
                "type",
                "severity",
                "start_at",
                "end_at",
                "geometry",
            },
        )


class HazardProvider(BaseProvider):
    def __init__(
        self,
        manifest_path: str | Path,
        noaa_path: str | Path | None = None,
        fema_path: str | Path | None = None,
        gdacs_path: str | Path | None = None,
    ) -> None:
        super().__init__(name="hazards")
        self.manifest_path = Path(manifest_path)
        self.manifest = load_manifest(self.manifest_path)
        self.noaa_path = (
            Path(noaa_path) if noaa_path else self.manifest_path.with_name("noaa_hazards.csv")
        )
        self.fema_path = (
            Path(fema_path) if fema_path else self.manifest_path.with_name("fema_disasters.csv")
        )
        self.gdacs_path = (
            Path(gdacs_path) if gdacs_path else self.manifest_path.with_name("gdacs_alerts.json")
        )
        self.normalized_records: list[NormalizedHazardRecord] = []

    def extract(self) -> dict[str, Any]:
        return {
            "noaa": _read_csv(self.noaa_path),
            "fema": _read_csv(self.fema_path),
            "gdacs": json.loads(self.gdacs_path.read_text(encoding="utf-8")),
        }

    def validate(self, raw_data: dict[str, Any]) -> ValidationResult:
        issues: list[ValidationIssue] = []
        noaa_rows = raw_data.get("noaa", [])
        fema_rows = raw_data.get("fema", [])
        gdacs_rows = raw_data.get("gdacs", [])

        issues.extend(_missing_column_issues("noaa_hazards.csv", NOAA_COLUMNS, noaa_rows))
        issues.extend(_missing_column_issues("fema_disasters.csv", FEMA_COLUMNS, fema_rows))
        if not isinstance(gdacs_rows, list) or not gdacs_rows:
            issues.append(
                ValidationIssue(
                    code="GDACS_EMPTY_SOURCE",
                    message="gdacs_alerts.json must contain a non-empty list",
                )
            )
        if issues:
            return ValidationResult(issues=issues)

        seen_ids: set[str] = set()
        for source, rows in (("noaa", noaa_rows), ("fema", fema_rows), ("gdacs", gdacs_rows)):
            for index, row in enumerate(rows, start=2):
                try:
                    record = _normalize_row(self.manifest, source, row)
                except Exception as exc:
                    issues.append(
                        ValidationIssue(
                            code=f"{source.upper()}_HAZARD_INVALID",
                            message=f"invalid {source} hazard at row {index}: {exc}",
                        )
                    )
                    continue
                if record.id in seen_ids:
                    issues.append(
                        ValidationIssue(
                            code="HAZARD_DUPLICATE_ID",
                            message=f"duplicate normalized hazard id: {record.id}",
                            field="id",
                        )
                    )
                seen_ids.add(record.id)

        return ValidationResult(issues=issues)

    def normalize(self, raw_data: dict[str, Any]) -> list[NormalizedHazardRecord]:
        records: list[NormalizedHazardRecord] = []
        for source in ("noaa", "fema", "gdacs"):
            records.extend(
                _normalize_row(self.manifest, source, row)
                for row in raw_data[source]
            )
        self.normalized_records = sorted(records, key=lambda item: (item.start_at, item.id))
        return self.normalized_records

    def load(self, normalized_data: list[NormalizedHazardRecord]) -> LoadResult:
        return LoadResult(skipped_count=len(normalized_data))


def build_hazard_list(records: list[NormalizedHazardRecord]) -> list[dict[str, Any]]:
    return [record.as_list_item() for record in records]


def _normalize_row(
    manifest: DataPackManifest,
    source: str,
    row: dict[str, Any],
) -> NormalizedHazardRecord:
    if source == "noaa":
        return _normalize_noaa(manifest, row)
    if source == "fema":
        return _normalize_fema(manifest, row)
    if source == "gdacs":
        return _normalize_gdacs(manifest, row)
    raise ValueError(f"unsupported hazard source: {source}")


def _normalize_noaa(
    manifest: DataPackManifest,
    row: dict[str, Any],
) -> NormalizedHazardRecord:
    event_id = _required_identifier(row["event_id"], "event_id")
    event_type = _normalize_taxonomy(str(row["event_type"]))
    min_lon = float(row["min_lon"])
    min_lat = float(row["min_lat"])
    max_lon = float(row["max_lon"])
    max_lat = float(row["max_lat"])
    return NormalizedHazardRecord(
        id=f"{manifest.name}:noaa:{event_id}",
        type=event_type,
        severity=float(row["severity"]),
        start_at=_parse_datetime(row["start_at"]),
        end_at=_parse_optional_datetime(row.get("end_at")),
        source="noaa",
        source_event_id=event_id,
        geometry_method="bbox",
        confidence=0.72,
        geometry=_bbox_polygon(min_lon, min_lat, max_lon, max_lat),
    )


def _normalize_fema(
    manifest: DataPackManifest,
    row: dict[str, Any],
) -> NormalizedHazardRecord:
    event_id = _required_identifier(row["disaster_number"], "disaster_number")
    lon = float(row["longitude"])
    lat = float(row["latitude"])
    _validate_position(lon, lat)
    return NormalizedHazardRecord(
        id=f"{manifest.name}:fema:{event_id}",
        type=_normalize_taxonomy(str(row["incident_type"])),
        severity=0.7,
        start_at=_parse_datetime(row["declaration_date"]),
        end_at=_parse_optional_datetime(row.get("incident_end_date")),
        source="fema",
        source_event_id=event_id,
        geometry_method="designated-area-centroid",
        confidence=0.55,
        geometry={
            "type": "Point",
            "coordinates": [lon, lat],
            "properties": {
                "state": row["state"],
                "designated_area": row["designated_area"],
            },
        },
    )


def _normalize_gdacs(
    manifest: DataPackManifest,
    row: dict[str, Any],
) -> NormalizedHazardRecord:
    event_id = _required_identifier(row["id"], "id")
    alert_level = str(row["alert_level"]).strip().lower()
    geometry = row["geometry"]
    if not isinstance(geometry, dict):
        raise ValueError("geometry must be a GeoJSON object")
    return NormalizedHazardRecord(
        id=f"{manifest.name}:gdacs:{event_id}",
        type=_normalize_taxonomy(str(row["event_type"])),
        severity=GDACS_SEVERITY.get(alert_level, 0.4),
        start_at=_parse_datetime(row["from_date"]),
        end_at=_parse_optional_datetime(row.get("to_date")),
        source="gdacs",
        source_event_id=event_id,
        geometry_method="source-geojson",
        confidence=0.8,
        geometry=dict(geometry),
    )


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
        return [ValidationIssue(code="HAZARD_EMPTY_SOURCE", message=f"{filename} contains no rows")]
    missing_columns = required_columns.difference(rows[0])
    return [
        ValidationIssue(
            code="HAZARD_MISSING_COLUMN",
            message=f"{filename} missing required column: {column}",
            field=column,
        )
        for column in sorted(missing_columns)
    ]


def _normalize_taxonomy(value: str) -> Literal["flood", "storm", "wildfire", "other"]:
    return TAXONOMY.get(value.strip().lower(), "other")


def _required_identifier(value: Any, field: str) -> str:
    identifier = str(value).strip()
    if not identifier:
        raise ValueError(f"{field} must not be empty")
    return identifier


def _parse_optional_datetime(value: Any) -> datetime | None:
    if value is None or str(value).strip() == "":
        return None
    return _parse_datetime(value)


def _parse_datetime(value: Any) -> datetime:
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _bbox_polygon(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> dict[str, Any]:
    _validate_position(min_lon, min_lat)
    _validate_position(max_lon, max_lat)
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError("bbox min coordinates must be <= max coordinates")
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ]
        ],
    }


def _validate_geojson_geometry(geometry: dict[str, Any]) -> None:
    positions = list(_iter_geojson_positions(geometry))
    if not positions:
        raise ValueError("geometry must contain at least one position")
    for lon, lat in positions:
        _validate_position(lon, lat)


def _iter_geojson_positions(geometry: dict[str, Any]) -> Iterator[tuple[float, float]]:
    geometry_type = geometry.get("type")
    if geometry_type == "Point":
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise ValueError("Point geometry must contain a longitude/latitude position")
        yield float(coordinates[0]), float(coordinates[1])
        return
    if geometry_type in {"LineString", "MultiPoint"}:
        yield from _iter_coordinate_pairs(geometry.get("coordinates"))
        return
    if geometry_type == "Polygon":
        for ring in _coordinate_groups(geometry.get("coordinates")):
            yield from _iter_coordinate_pairs(ring)
        return
    if geometry_type in {"MultiLineString", "MultiPolygon"}:
        for group in _coordinate_groups(geometry.get("coordinates")):
            if geometry_type == "MultiLineString":
                yield from _iter_coordinate_pairs(group)
            else:
                for ring in _coordinate_groups(group):
                    yield from _iter_coordinate_pairs(ring)
        return
    if geometry_type == "GeometryCollection":
        geometries = geometry.get("geometries")
        if not isinstance(geometries, list):
            raise ValueError("GeometryCollection geometries must be a list")
        for child in geometries:
            if not isinstance(child, dict):
                raise ValueError("GeometryCollection children must be GeoJSON objects")
            yield from _iter_geojson_positions(child)
        return
    raise ValueError(f"unsupported geometry type: {geometry_type}")


def _coordinate_groups(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("geometry coordinates must be a list")
    return value


def _iter_coordinate_pairs(value: Any) -> Iterator[tuple[float, float]]:
    for position in _coordinate_groups(value):
        if not isinstance(position, list) or len(position) < 2:
            raise ValueError("geometry contains an invalid position")
        yield float(position[0]), float(position[1])


def _validate_position(lon: float, lat: float) -> None:
    if not (math.isfinite(lon) and math.isfinite(lat)):
        raise ValueError("geometry coordinates must be finite")
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("geometry coordinates must use WGS84 longitude/latitude")
