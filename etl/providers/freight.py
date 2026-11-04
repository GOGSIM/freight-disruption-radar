"""Source-neutral freight records, provider pipeline and local staging."""

from __future__ import annotations

import hashlib
import json
import math
import re
from abc import ABC
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from etl.manifest import DataPackManifest, ManifestSource, load_manifest
from etl.providers.base import (
    BaseProvider,
    LoadResult,
    ProviderRunResult,
    ValidationIssue,
    ValidationResult,
)


class FreightFlow(BaseModel):
    """A source row before release-scoped zone/commodity DB mappings are applied."""

    model_config = ConfigDict(extra="forbid")

    data_pack: str
    manifest_version: int = Field(ge=1)
    source_id: str
    release_key: str
    source_record_id: str
    origin_zone_code: str
    destination_zone_code: str
    zone_coding_scheme: str
    commodity_code: str
    commodity_coding_scheme: str
    tonnage: float = Field(ge=0)
    period_start: date | None = None
    period_end: date | None = None
    monetary_value: float | None = Field(default=None, ge=0)
    currency_code: str | None = None
    price_basis: str | None = None

    @model_validator(mode="after")
    def validate_measurements(self) -> FreightFlow:
        for key in (
            "data_pack",
            "source_id",
            "release_key",
            "source_record_id",
            "origin_zone_code",
            "destination_zone_code",
            "zone_coding_scheme",
            "commodity_code",
            "commodity_coding_scheme",
        ):
            if not getattr(self, key).strip():
                raise ValueError(f"{key} must not be blank")
        if not math.isfinite(self.tonnage) or (
            self.monetary_value is not None and not math.isfinite(self.monetary_value)
        ):
            raise ValueError("freight measurements must be finite")
        if (self.period_start is None) != (self.period_end is None):
            raise ValueError("freight period must be complete or unknown")
        if self.period_start is not None and self.period_end <= self.period_start:
            raise ValueError("freight period end must follow start")
        if self.monetary_value is None:
            if self.currency_code is not None or self.price_basis is not None:
                raise ValueError("unknown monetary value has no currency or price basis")
        elif not self.currency_code or not self.price_basis:
            raise ValueError("known monetary value requires currency and price basis")
        elif not re.fullmatch(r"[A-Z]{3}", self.currency_code) or not self.price_basis.strip():
            raise ValueError("invalid currency or price basis")
        return self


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
        return vars(self).copy()


class FreightStore(Protocol):
    def load_freight_flows(
        self, records: list[FreightFlow], ingestion_run: IngestionRun
    ) -> LoadResult: ...


class FreightProvider(BaseProvider, ABC):
    """The shared extract/validate/normalize/load/provenance freight boundary."""

    def __init__(
        self,
        name: str,
        manifest_path: str | Path,
        input_path: str | Path,
        store: FreightStore | None = None,
    ) -> None:
        super().__init__(name=name)
        self.manifest_path = Path(manifest_path)
        self.manifest = load_manifest(self.manifest_path)
        self.input_path = Path(input_path)
        self.store = store
        self.normalized_records: list[FreightFlow] = []
        self.ingestion_run: IngestionRun | None = None
        self.rejected_count = 0
        self.rejection_reasons: dict[str, int] = {}
        self.input_sha256: str | None = None
        self.input_size: int | None = None

    def capture_input(self, content: bytes) -> None:
        self.input_sha256 = hashlib.sha256(content).hexdigest()
        self.input_size = len(content)

    def run(self) -> ProviderRunResult:
        result = super().run()
        if self.ingestion_run is not None:
            result.extracted_count = self.ingestion_run.extracted_count
        return result

    def input_source(self) -> ManifestSource | None:
        if self.manifest.freight_source_id is not None:
            return next(
                (
                    source
                    for source in self.manifest.sources
                    if source.id == self.manifest.freight_source_id
                ),
                None,
            )
        return self.manifest.sources[0] if len(self.manifest.sources) == 1 else None

    def validate_input_provenance(self) -> ValidationResult:
        issues: list[ValidationIssue] = []
        source = self.input_source()
        if source is None:
            return ValidationResult(
                issues=[
                    ValidationIssue(
                        code="FREIGHT_SOURCE_UNRESOLVED",
                        message="manifest must identify the freight input source",
                    )
                ]
            )
        size = self.input_size if self.input_size is not None else self.input_path.stat().st_size
        sha = self.input_sha256 or sha256_file(self.input_path)
        if source.file_size is not None and source.file_size != size:
            issues.append(
                ValidationIssue(
                    code="FREIGHT_INPUT_SIZE_MISMATCH",
                    message=f"expected {source.file_size} bytes, got {size}",
                )
            )
        if source.sha256 is not None and source.sha256.lower() != sha:
            issues.append(
                ValidationIssue(
                    code="FREIGHT_INPUT_HASH_MISMATCH",
                    message="input SHA-256 differs from manifest",
                )
            )
        return ValidationResult(issues=issues)

    def load(self, normalized_data: list[FreightFlow]) -> LoadResult:
        self.ingestion_run = build_ingestion_run(
            provider=self.name,
            manifest=self.manifest,
            input_path=self.input_path,
            input_sha256=self.input_sha256,
            extracted_count=len(normalized_data) + self.rejected_count,
            normalized_count=len(normalized_data),
            status="loaded",
        )
        if any(record.release_key != self.ingestion_run.release_key for record in normalized_data):
            raise ValueError("normalized freight release differs from the captured input")
        if self.store is None:
            return LoadResult(skipped_count=len(normalized_data))
        return self.store.load_freight_flows(normalized_data, self.ingestion_run)

    def record_provenance(self) -> dict[str, Any]:
        if self.ingestion_run is None:
            return {}
        return {
            **self.ingestion_run.as_dict(),
            "dataset_code": self.manifest.dataset_code,
            "selection": self.manifest.selection,
            "input_size": self.input_size,
            "sources": [source.model_dump(mode="json") for source in self.manifest.sources],
            "freight_source_id": self.input_source().id,
            "spatial_scope": self.manifest.spatial_scope,
            "temporal_scope": self.manifest.temporal_scope,
            "rejected_count": self.rejected_count,
            "rejection_reasons": self.rejection_reasons,
            "unit": "metric_tonnes",
        }


def build_ingestion_run(
    provider: str,
    manifest: DataPackManifest,
    input_path: Path,
    extracted_count: int,
    normalized_count: int,
    status: str,
    input_sha256: str | None = None,
) -> IngestionRun:
    input_sha256 = input_sha256 or sha256_file(input_path)
    release_key = build_release_key(provider, manifest, input_sha256)
    run_identity = {"provider": provider, "release_key": release_key, "input_sha256": input_sha256}
    run_id = hashlib.sha256(json.dumps(run_identity, sort_keys=True).encode("utf-8")).hexdigest()
    return IngestionRun(
        run_id,
        provider,
        manifest.name,
        manifest.version,
        release_key,
        input_sha256,
        extracted_count,
        normalized_count,
        status,
    )


def build_release_key(provider: str, manifest: DataPackManifest, input_sha256: str) -> str:
    manifest_key = synthetic_release_key(manifest)
    if provider != "eurostat":
        return manifest_key
    return hashlib.sha256(
        json.dumps(
            [manifest_key, manifest.dataset_code, manifest.selection, input_sha256],
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()


def synthetic_release_key(manifest: DataPackManifest) -> str:
    sources = [[source.id, source.upstream_version] for source in manifest.sources]
    return json.dumps(
        [manifest.name, str(manifest.version), manifest.type, sources], separators=(",", ":")
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class FreightJsonStore:
    """Atomically replace one local staging document after all rows validate."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load_freight_flows(
        self, records: list[FreightFlow], ingestion_run: IngestionRun
    ) -> LoadResult:
        if self.path.exists():
            state = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            state = {"freight_flows": [], "ingestion_runs": []}
        existing = {self.record_key(row): row for row in state["freight_flows"]}
        inserted = updated = skipped = 0
        for record in records:
            row = self.serialize_record(record, ingestion_run)
            key = self.record_key(row)
            if key not in existing:
                inserted += 1
            elif existing[key] == row:
                skipped += 1
            else:
                updated += 1
            existing[key] = row
        state["freight_flows"] = [existing[key] for key in sorted(existing)]
        if not any(run["id"] == ingestion_run.id for run in state["ingestion_runs"]):
            state["ingestion_runs"].append(ingestion_run.as_dict())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.path)
        return LoadResult(inserted_count=inserted, updated_count=updated, skipped_count=skipped)

    @staticmethod
    def serialize_record(record: FreightFlow, ingestion_run: IngestionRun) -> dict[str, Any]:
        return record.model_dump(mode="json")

    @staticmethod
    def record_key(row: dict[str, Any]) -> tuple[str, str, str]:
        return (row["data_pack"], row["release_key"], row["source_record_id"])
