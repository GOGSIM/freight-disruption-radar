"""FAF freight-flow provider for the Week 3 Python ETL slice."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from etl.manifest import DataPackManifest, load_manifest
from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult


REQUIRED_COLUMNS = {
    "flow_id",
    "origin_zone",
    "destination_zone",
    "commodity_code",
    "weight_tons",
    "value_usd",
}


class FafRawFlow(BaseModel):
    flow_id: str
    origin_zone: str
    destination_zone: str
    commodity_code: str
    weight_tons: float = Field(ge=0.0)
    value_usd: float | None = Field(default=None, ge=0.0)

    @field_validator("flow_id", "origin_zone", "destination_zone", "commodity_code")
    @classmethod
    def require_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("must not be blank")
        return normalized


class FreightFlowRecord(BaseModel):
    data_pack: str
    manifest_version: int
    source_record_id: str
    origin_zone_id: str
    destination_zone_id: str
    commodity_code: str
    weight_tons: float = Field(ge=0.0)
    value_usd: float | None = Field(default=None, ge=0.0)


@dataclass(frozen=True)
class IngestionRun:
    id: str
    provider: str
    data_pack: str
    manifest_version: int
    release_key: str
    input_sha256: str
    extracted_count: int
    normalized_count: int
    status: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "provider": self.provider,
            "data_pack": self.data_pack,
            "manifest_version": self.manifest_version,
            "release_key": self.release_key,
            "input_sha256": self.input_sha256,
            "extracted_count": self.extracted_count,
            "normalized_count": self.normalized_count,
            "status": self.status,
        }


class FafJsonStore:
    """Small idempotent staging store until the Week 3 DB tables are available."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load_freight_flows(
        self,
        records: list[FreightFlowRecord],
        ingestion_run: IngestionRun,
    ) -> LoadResult:
        state = self._read_state()
        existing = {
            self._record_key(item): item
            for item in state["freight_flows"]
        }

        inserted = 0
        updated = 0
        skipped = 0
        for record in records:
            payload = record.model_dump(mode="json")
            key = self._record_key(payload)
            current = existing.get(key)
            if current is None:
                existing[key] = payload
                inserted += 1
            elif current == payload:
                skipped += 1
            else:
                existing[key] = payload
                updated += 1

        state["freight_flows"] = sorted(
            existing.values(),
            key=lambda item: (
                item["data_pack"],
                item["manifest_version"],
                item["source_record_id"],
            ),
        )
        if not any(run["id"] == ingestion_run.id for run in state["ingestion_runs"]):
            state["ingestion_runs"].append(ingestion_run.as_dict())
        self._write_state(state)
        return LoadResult(inserted_count=inserted, updated_count=updated, skipped_count=skipped)

    def _read_state(self) -> dict[str, list[dict[str, Any]]]:
        if not self.path.exists():
            return {"freight_flows": [], "ingestion_runs": []}
        loaded = json.loads(self.path.read_text(encoding="utf-8"))
        return {
            "freight_flows": list(loaded.get("freight_flows", [])),
            "ingestion_runs": list(loaded.get("ingestion_runs", [])),
        }

    def _write_state(self, state: dict[str, list[dict[str, Any]]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        temp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temp_path.replace(self.path)

    @staticmethod
    def _record_key(item: dict[str, Any]) -> tuple[str, int, str]:
        return (item["data_pack"], int(item["manifest_version"]), item["source_record_id"])


class FafProvider(BaseProvider):
    def __init__(
        self,
        manifest_path: str | Path,
        flows_path: str | Path | None = None,
        store: FafJsonStore | None = None,
    ) -> None:
        super().__init__(name="faf")
        self.manifest_path = Path(manifest_path)
        self.manifest = load_manifest(self.manifest_path)
        self.flows_path = (
            Path(flows_path)
            if flows_path
            else self.manifest_path.with_name("freight_flows.csv")
        )
        self.store = store
        self.normalized_records: list[FreightFlowRecord] = []
        self.ingestion_run: IngestionRun | None = None

    def extract(self) -> list[dict[str, str]]:
        with self.flows_path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            return [dict(row) for row in reader]

    def validate(self, raw_data: list[dict[str, str]]) -> ValidationResult:
        issues: list[ValidationIssue] = []
        seen_flow_ids: set[str] = set()

        if not raw_data:
            return ValidationResult(
                issues=[
                    ValidationIssue(
                        code="FAF_EMPTY_SOURCE",
                        message="freight_flows.csv contains no rows",
                    )
                ]
            )

        missing_columns = REQUIRED_COLUMNS.difference(raw_data[0])
        for column in sorted(missing_columns):
            issues.append(
                ValidationIssue(
                    code="FAF_MISSING_COLUMN",
                    message=f"missing required column: {column}",
                    field=column,
                )
            )

        for index, row in enumerate(raw_data, start=2):
            flow_id = row.get("flow_id", "").strip()
            if flow_id in seen_flow_ids:
                issues.append(
                    ValidationIssue(
                        code="FAF_DUPLICATE_FLOW_ID",
                        message=f"duplicate flow_id at CSV line {index}: {flow_id}",
                        field="flow_id",
                    )
                )
            seen_flow_ids.add(flow_id)
            try:
                FafRawFlow.model_validate(row)
            except Exception as exc:
                issues.append(
                    ValidationIssue(
                        code="FAF_INVALID_ROW",
                        message=f"invalid row at CSV line {index}: {exc}",
                    )
                )

        return ValidationResult(issues=issues)

    def normalize(self, raw_data: list[dict[str, str]]) -> list[FreightFlowRecord]:
        self.normalized_records = [
            _normalize_flow(self.manifest, FafRawFlow.model_validate(row))
            for row in raw_data
        ]
        return self.normalized_records

    def load(self, normalized_data: list[FreightFlowRecord]) -> LoadResult:
        self.ingestion_run = build_ingestion_run(
            provider=self.name,
            manifest=self.manifest,
            input_path=self.flows_path,
            extracted_count=len(normalized_data),
            normalized_count=len(normalized_data),
            status="loaded",
        )
        if self.store is None:
            return LoadResult(skipped_count=len(normalized_data))
        return self.store.load_freight_flows(normalized_data, self.ingestion_run)

    def record_provenance(self) -> dict[str, Any]:
        if self.ingestion_run is None:
            return {}
        return self.ingestion_run.as_dict()


def build_freight_summary(records: list[FreightFlowRecord]) -> dict[str, Any]:
    if not records:
        raise ValueError("Cannot summarize an empty freight-flow set")

    data_packs = {record.data_pack for record in records}
    if len(data_packs) != 1:
        raise ValueError("Cannot summarize multiple data packs together")

    commodity_tonnage: dict[str, float] = {}
    for record in records:
        commodity_tonnage[record.commodity_code] = (
            commodity_tonnage.get(record.commodity_code, 0.0) + record.weight_tons
        )

    return {
        "data_pack": records[0].data_pack,
        "total_tonnage": sum(record.weight_tons for record in records),
        "total_value_usd": sum(record.value_usd or 0.0 for record in records),
        "flow_count": len(records),
        "top_commodities": [
            {
                "code": code.upper(),
                "name": _commodity_name(code),
                "tonnage": tonnage,
            }
            for code, tonnage in sorted(
                commodity_tonnage.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
    }


def build_eda_summary(records: list[FreightFlowRecord]) -> dict[str, Any]:
    summary = build_freight_summary(records)
    od_pairs = {
        (record.origin_zone_id, record.destination_zone_id)
        for record in records
    }
    return {
        "data_pack": summary["data_pack"],
        "flow_count": summary["flow_count"],
        "od_pair_count": len(od_pairs),
        "commodity_count": len(summary["top_commodities"]),
        "total_tonnage": summary["total_tonnage"],
        "total_value_usd": summary["total_value_usd"],
        "max_flow_tonnage": max(record.weight_tons for record in records),
        "top_commodities": summary["top_commodities"],
    }


def build_ingestion_run(
    provider: str,
    manifest: DataPackManifest,
    input_path: Path,
    extracted_count: int,
    normalized_count: int,
    status: str,
) -> IngestionRun:
    input_sha256 = _sha256_file(input_path)
    release_key = synthetic_release_key(manifest)
    run_identity = {
        "provider": provider,
        "release_key": release_key,
        "input_sha256": input_sha256,
    }
    run_id = hashlib.sha256(json.dumps(run_identity, sort_keys=True).encode("utf-8")).hexdigest()
    return IngestionRun(
        id=run_id,
        provider=provider,
        data_pack=manifest.name,
        manifest_version=manifest.version,
        release_key=release_key,
        input_sha256=input_sha256,
        extracted_count=extracted_count,
        normalized_count=normalized_count,
        status=status,
    )


def synthetic_release_key(manifest: DataPackManifest) -> str:
    source_versions = [
        [source.id, source.upstream_version]
        for source in manifest.sources
    ]
    return json.dumps(
        [manifest.name, str(manifest.version), manifest.type, source_versions],
        separators=(",", ":"),
    )


def _normalize_flow(manifest: DataPackManifest, row: FafRawFlow) -> FreightFlowRecord:
    return FreightFlowRecord(
        data_pack=manifest.name,
        manifest_version=manifest.version,
        source_record_id=row.flow_id,
        origin_zone_id=row.origin_zone,
        destination_zone_id=row.destination_zone,
        commodity_code=row.commodity_code.lower(),
        weight_tons=row.weight_tons,
        value_usd=row.value_usd,
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _commodity_name(code: str) -> str:
    known = {
        "chem": "Chemicals",
        "food": "Food",
    }
    return known.get(code, code.replace("_", " ").title())
