"""Pinned GDACS Events API GeoJSON adapter for the international POC."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from etl.manifest import load_manifest
from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult
from etl.providers.hazards import (
    GDACS_SEVERITY,
    NormalizedHazardRecord,
    _parse_datetime,
    _validate_geojson_geometry,
)

EVENT_TYPES = {"FL": "flood", "TC": "storm", "WF": "wildfire"}
COUNTRIES = {"NL", "DE", "BE"}


class GdacsGeoJsonProvider(BaseProvider):
    def __init__(
        self, manifest_path: str | Path, input_path: str | Path, store: Any = None
    ) -> None:
        super().__init__("gdacs")
        self.manifest = load_manifest(manifest_path)
        self.input_path = Path(input_path)
        self.store = store
        self.input_sha256: str | None = None
        self.input_size: int | None = None
        self.normalized_records: list[NormalizedHazardRecord] = []
        self.rejection_reasons: dict[str, int] = {}
        self.release_id: int | None = None

    def extract(self) -> dict[str, Any]:
        content = self.input_path.read_bytes()
        self.input_sha256 = hashlib.sha256(content).hexdigest()
        self.input_size = len(content)
        return json.loads(content.decode("utf-8"))

    def validate(self, raw_data: Any) -> ValidationResult:
        issues: list[ValidationIssue] = []
        if self.manifest.type != "real" or len(self.manifest.sources) != 1:
            issues.append(
                ValidationIssue(code="GDACS_SOURCE", message="one real source is required")
            )
            return ValidationResult(issues=issues)
        source = self.manifest.sources[0]
        if source.file_size != self.input_size or source.sha256 != self.input_sha256:
            issues.append(
                ValidationIssue(
                    code="GDACS_INPUT_MISMATCH", message="input bytes differ from manifest"
                )
            )
        if source.retrieved_at is None:
            issues.append(
                ValidationIssue(code="GDACS_RETRIEVAL_TIME", message="retrieval time is required")
            )
        if (
            not isinstance(raw_data, dict)
            or raw_data.get("type") != "FeatureCollection"
            or not isinstance(raw_data.get("features"), list)
        ):
            issues.append(
                ValidationIssue(
                    code="GDACS_STRUCTURE", message="expected GeoJSON FeatureCollection"
                )
            )
            return ValidationResult(issues=issues)
        seen: set[str] = set()
        for index, feature in enumerate(raw_data["features"]):
            if not isinstance(feature, dict) or feature.get("type") != "Feature":
                issues.append(
                    ValidationIssue(code="GDACS_FEATURE", message=f"invalid feature {index}")
                )
                continue
            properties = feature.get("properties")
            if not isinstance(properties, dict):
                issues.append(
                    ValidationIssue(code="GDACS_FEATURE", message=f"missing properties {index}")
                )
                continue
            if not self._in_scope(properties):
                continue
            try:
                record = self._record(feature)
            except (KeyError, TypeError, ValueError) as exc:
                issues.append(
                    ValidationIssue(code="GDACS_FEATURE", message=f"feature {index}: {exc}")
                )
                continue
            if record.source_event_id in seen:
                issues.append(
                    ValidationIssue(
                        code="GDACS_DUPLICATE", message=f"duplicate {record.source_event_id}"
                    )
                )
            seen.add(record.source_event_id)
        return ValidationResult(issues=issues)

    @staticmethod
    def _in_scope(properties: dict[str, Any]) -> bool:
        affected = properties.get("affectedcountries", [])
        return isinstance(affected, list) and any(
            isinstance(item, dict) and item.get("iso2") in COUNTRIES for item in affected
        )

    def _record(self, feature: dict[str, Any]) -> NormalizedHazardRecord:
        p = feature["properties"]
        event_type = p["eventtype"]
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unsupported event type {event_type}")
        level = str(p["alertlevel"]).lower()
        if level not in GDACS_SEVERITY:
            raise ValueError(f"unsupported alert level {level}")
        event_id = int(p["eventid"])
        episode_id = int(p["episodeid"])
        if event_id <= 0 or episode_id <= 0:
            raise ValueError("event and episode IDs must be positive")
        geometry = feature["geometry"]
        if not isinstance(geometry, dict) or geometry.get("type") != "Point":
            raise ValueError("search result must contain an event centroid Point")
        _validate_geojson_geometry(geometry)
        key = f"{event_type}:{event_id}:{episode_id}"
        end = _parse_datetime(p["todate"]) if p.get("todate") else None
        return NormalizedHazardRecord(
            id=f"{self.manifest.name}:gdacs:{key}",
            type=EVENT_TYPES[event_type],
            severity=GDACS_SEVERITY[level],
            start_at=_parse_datetime(p["fromdate"]),
            end_at=end,
            source="gdacs",
            source_event_id=key,
            geometry_method="source-geojson",
            confidence=0.3,
            geometry=geometry,
        )

    def normalize(self, raw_data: dict[str, Any]) -> list[NormalizedHazardRecord]:
        self.rejection_reasons = {}
        records = []
        for feature in raw_data["features"]:
            if self._in_scope(feature["properties"]):
                records.append(self._record(feature))
            else:
                self.rejection_reasons["outside_selected_countries"] = (
                    self.rejection_reasons.get("outside_selected_countries", 0) + 1
                )
        self.normalized_records = sorted(records, key=lambda row: row.source_event_id)
        return self.normalized_records

    def load(self, normalized_data: list[NormalizedHazardRecord]) -> LoadResult:
        if self.store is None:
            return LoadResult(skipped_count=len(normalized_data))
        result = self.store.load_hazards(normalized_data, self.manifest)
        self.release_id = self.store.release_id
        return result

    def record_provenance(self) -> dict[str, Any]:
        return {
            "provider": "gdacs",
            "data_pack": self.manifest.name,
            "source": self.manifest.sources[0].model_dump(mode="json"),
            "input_sha256": self.input_sha256,
            "input_size": self.input_size,
            "accepted_count": len(self.normalized_records),
            "rejected_count": sum(self.rejection_reasons.values()),
            "rejection_reasons": self.rejection_reasons,
            "release_id": self.release_id,
            "geometry_semantics": "GDACS search centroid, not hazard footprint",
            "normalized_at": datetime.now(UTC).isoformat(),
        }
