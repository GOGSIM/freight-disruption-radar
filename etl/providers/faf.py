"""FAF freight-flow provider for the Week 3 Python ETL slice."""

from __future__ import annotations

import csv
import io
import math
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from etl.manifest import DataPackManifest
from etl.providers.base import ValidationIssue, ValidationResult
from etl.providers.freight import (
    FreightFlow,
    FreightJsonStore,
    FreightProvider,
    IngestionRun,
)
from etl.providers.freight import (
    synthetic_release_key as synthetic_release_key,
)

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

    @field_validator("weight_tons", "value_usd")
    @classmethod
    def require_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("measurement must be finite")
        return value


class FafJsonStore(FreightJsonStore):
    """Retain the Week 3 staging wire format while using the common store."""

    @staticmethod
    def serialize_record(record: FreightFlow, ingestion_run: IngestionRun) -> dict[str, Any]:
        return {
            "data_pack": record.data_pack,
            "manifest_version": record.manifest_version,
            "source_record_id": record.source_record_id,
            "origin_zone_id": record.origin_zone_code,
            "destination_zone_id": record.destination_zone_code,
            "commodity_code": record.commodity_code,
            "weight_tons": record.tonnage,
            "value_usd": record.monetary_value,
        }

    @staticmethod
    def record_key(row: dict[str, Any]) -> tuple[str, int, str]:
        return (row["data_pack"], int(row["manifest_version"]), row["source_record_id"])


class FafProvider(FreightProvider):
    def __init__(
        self,
        manifest_path: str | Path,
        flows_path: str | Path | None = None,
        store: FafJsonStore | None = None,
    ) -> None:
        flows_path = (
            Path(flows_path) if flows_path else Path(manifest_path).with_name("freight_flows.csv")
        )
        super().__init__("faf", manifest_path, flows_path, store)
        self.flows_path = flows_path

    def extract(self) -> list[dict[str, str]]:
        content = self.flows_path.read_bytes()
        self.capture_input(content)
        reader = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""))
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

        issues.extend(self.validate_input_provenance().issues)
        return ValidationResult(issues=issues)

    def normalize(self, raw_data: list[dict[str, str]]) -> list[FreightFlow]:
        self.normalized_records = [
            _normalize_flow(self.manifest, self.input_source().id, FafRawFlow.model_validate(row))
            for row in raw_data
        ]
        return self.normalized_records


def build_freight_summary(records: list[FreightFlow]) -> dict[str, Any]:
    if not records:
        raise ValueError("Cannot summarize an empty freight-flow set")

    data_packs = {record.data_pack for record in records}
    if len(data_packs) != 1:
        raise ValueError("Cannot summarize multiple data packs together")
    if any(record.commodity_coding_scheme != "faf-commodity" for record in records):
        raise ValueError("FAF summary requires FAF commodity coding")
    monetary_contexts = {
        (record.currency_code, record.price_basis)
        for record in records
        if record.monetary_value is not None
    }
    if len(monetary_contexts) > 1 or any(currency != "USD" for currency, _ in monetary_contexts):
        raise ValueError("Cannot combine different currency or price bases as USD")

    commodity_tonnage: dict[str, float] = {}
    for record in records:
        commodity_tonnage[record.commodity_code] = (
            commodity_tonnage.get(record.commodity_code, 0.0) + record.tonnage
        )

    return {
        "data_pack": records[0].data_pack,
        "total_tonnage": sum(record.tonnage for record in records),
        "total_value_usd": sum(record.monetary_value or 0.0 for record in records),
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


def build_eda_summary(records: list[FreightFlow]) -> dict[str, Any]:
    summary = build_freight_summary(records)
    od_pairs = {(record.origin_zone_code, record.destination_zone_code) for record in records}
    return {
        "data_pack": summary["data_pack"],
        "flow_count": summary["flow_count"],
        "od_pair_count": len(od_pairs),
        "commodity_count": len(summary["top_commodities"]),
        "total_tonnage": summary["total_tonnage"],
        "total_value_usd": summary["total_value_usd"],
        "max_flow_tonnage": max(record.tonnage for record in records),
        "top_commodities": summary["top_commodities"],
    }


def _normalize_flow(manifest: DataPackManifest, source_id: str, row: FafRawFlow) -> FreightFlow:
    return FreightFlow(
        data_pack=manifest.name,
        manifest_version=manifest.version,
        source_id=source_id,
        release_key=synthetic_release_key(manifest),
        source_record_id=row.flow_id,
        origin_zone_code=row.origin_zone,
        destination_zone_code=row.destination_zone,
        zone_coding_scheme="faf-zone",
        commodity_code=row.commodity_code.lower(),
        commodity_coding_scheme="faf-commodity",
        tonnage=row.weight_tons,
        monetary_value=row.value_usd,
        currency_code="USD" if row.value_usd is not None else None,
        price_basis="source-reported" if row.value_usd is not None else None,
    )


def _commodity_name(code: str) -> str:
    known = {
        "chem": "Chemicals",
        "food": "Food",
    }
    return known.get(code, code.replace("_", " ").title())
