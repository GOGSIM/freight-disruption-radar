"""Offline Eurostat road_go_cta_gtt JSON-stat adapter (cross-trade only)."""

from __future__ import annotations

import itertools
import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any

from etl.providers.base import ValidationIssue, ValidationResult
from etl.providers.freight import (
    FreightFlow,
    FreightJsonStore,
    FreightProvider,
    build_release_key,
)

DATASET_CODE = "road_go_cta_gtt"
DETAILED_NST07_CODE = re.compile(r"GT(?:0[1-9]|1[0-9]|20)")
REQUIRED_DIMENSIONS = frozenset(
    {"freq", "unit", "tra_type", "c_load", "c_unload", "nst07", "geo", "time"}
)


class EurostatProvider(FreightProvider):
    def __init__(
        self,
        manifest_path: str | Path,
        input_path: str | Path,
        store: FreightJsonStore | None = None,
    ) -> None:
        super().__init__("eurostat", manifest_path, input_path, store)

    def extract(self) -> dict[str, Any]:
        content = self.input_path.read_bytes()
        self.capture_input(content)
        return json.loads(content.decode("utf-8"))

    def validate(self, raw_data: dict[str, Any]) -> ValidationResult:
        issues = self.validate_input_provenance().issues
        if not isinstance(raw_data, dict):
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_STRUCTURE", message="JSON-stat payload must be an object"
                )
            )
            return ValidationResult(issues=issues)
        if self.manifest.dataset_code != DATASET_CODE:
            issues.append(
                ValidationIssue(code="EUROSTAT_DATASET", message=f"expected {DATASET_CODE} dataset")
            )
        if self.manifest.type == "real" and any(
            source.retrieved_at is None for source in self.manifest.sources
        ):
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_RETRIEVAL_TIME",
                    message="real extract requires retrieval timestamp",
                )
            )
        if len(self.manifest.sources) != 1:
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_SOURCE_COUNT",
                    message="one extract must bind to one source entry",
                )
            )
        ids = raw_data.get("id")
        sizes = raw_data.get("size")
        selection = {key.lower(): codes for key, codes in self.manifest.selection.items()}
        if (
            raw_data.get("version") != "2.0"
            or raw_data.get("class") != "dataset"
            or not isinstance(ids, list)
            or not isinstance(sizes, list)
            or len(ids) != len(sizes)
            or not all(isinstance(n, int) and n > 0 for n in sizes)
            or {str(key).lower() for key in ids} != REQUIRED_DIMENSIONS
            or set(selection) != REQUIRED_DIMENSIONS
        ):
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_STRUCTURE",
                    message="unexpected JSON-stat dimensions or selection",
                )
            )
            return ValidationResult(issues=issues)
        if selection["freq"] != ["A"] or selection["unit"] != ["THS_T"]:
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_UNIT", message="expected annual data in thousand tonnes"
                )
            )
        if "TOTAL" in selection["tra_type"] and len(selection["tra_type"]) > 1:
            issues.append(
                ValidationIssue(
                    code="EUROSTAT_OVERLAPPING_TRA_TYPE",
                    message="TOTAL cannot be selected with its transport-type components",
                )
            )
        try:
            codes_by_dimension = self._codes(raw_data)
            for key, codes in selection.items():
                if (
                    not codes
                    or len(codes) != len(set(codes))
                    or not set(codes).issubset(codes_by_dimension[key])
                ):
                    raise ValueError(f"selection for {key} is absent or ambiguous")
            values = raw_data["value"]
            if not isinstance(values, (dict, list)):
                raise ValueError("value must be a JSON-stat object or array")
            if not isinstance(raw_data.get("status", {}), (dict, list)):
                raise ValueError("status must be a JSON-stat object or array")
        except (KeyError, TypeError, ValueError) as exc:
            issues.append(ValidationIssue(code="EUROSTAT_STRUCTURE", message=str(exc)))
        return ValidationResult(issues=issues)

    def normalize(self, raw_data: dict[str, Any]) -> list[FreightFlow]:
        ids = [key.lower() for key in raw_data["id"]]
        sizes = raw_data["size"]
        codes_by_dimension = self._codes(raw_data)
        selection = {key.lower(): codes for key, codes in self.manifest.selection.items()}
        positions = [
            [codes_by_dimension[key].index(code) for code in selection[key]] for key in ids
        ]
        values = raw_data["value"]
        statuses = raw_data.get("status", {})
        records: list[FreightFlow] = []
        release_key = build_release_key(self.name, self.manifest, self.input_sha256)
        self.rejected_count = 0
        self.rejection_reasons = {}
        for indexes in itertools.product(*positions):
            flat = 0
            for index, size in zip(indexes, sizes, strict=True):
                flat = flat * size + index
            dimensions = {
                key: codes_by_dimension[key][index] for key, index in zip(ids, indexes, strict=True)
            }
            reason = self._reject_reason(dimensions, values, statuses, flat)
            if reason:
                self.rejected_count += 1
                self.rejection_reasons[reason] = self.rejection_reasons.get(reason, 0) + 1
                continue
            value = self._cell(values, flat)
            year = int(dimensions["time"])
            records.append(
                FreightFlow(
                    data_pack=self.manifest.name,
                    manifest_version=self.manifest.version,
                    source_id=self.input_source().id,
                    release_key=release_key,
                    source_record_id=json.dumps(
                        [DATASET_CODE, *[dimensions[key] for key in ids]], separators=(",", ":")
                    ),
                    origin_zone_code=dimensions["c_load"],
                    destination_zone_code=dimensions["c_unload"],
                    zone_coding_scheme="Eurostat-C_LOAD/C_UNLOAD",
                    commodity_code=dimensions["nst07"],
                    commodity_coding_scheme="NST2007",
                    tonnage=float(value) * 1000,
                    period_start=date(year, 1, 1),
                    period_end=date(year + 1, 1, 1),
                )
            )
        self.normalized_records = records
        return records

    @staticmethod
    def _codes(raw_data: dict[str, Any]) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for dim_id, size in zip(raw_data["id"], raw_data["size"], strict=True):
            index = raw_data["dimension"][dim_id]["category"]["index"]
            if isinstance(index, dict):
                ordered = sorted(index, key=index.__getitem__)
                if sorted(index.values()) != list(range(size)):
                    raise ValueError(f"invalid index for {dim_id}")
            elif isinstance(index, list):
                ordered = index
            else:
                raise ValueError(f"invalid index for {dim_id}")
            if len(ordered) != size:
                raise ValueError(f"size mismatch for {dim_id}")
            result[dim_id.lower()] = ordered
        return result

    @staticmethod
    def _cell(cells: dict[str, Any] | list[Any], index: int) -> Any:
        if isinstance(cells, list):
            return cells[index] if index < len(cells) else None
        return cells.get(str(index))

    def _reject_reason(
        self, dims: dict[str, str], values: Any, statuses: Any, index: int
    ) -> str | None:
        if (
            not re.fullmatch(r"[A-Z]{2}", dims["c_load"])
            or not re.fullmatch(r"[A-Z]{2}", dims["c_unload"])
            or not DETAILED_NST07_CODE.fullmatch(dims["nst07"])
        ):
            return "aggregate_or_unsupported_code"
        if not re.fullmatch(r"[0-9]{4}", dims["time"]) or not 1 <= int(dims["time"]) <= 9998:
            return "invalid_year"
        if self._cell(statuses, index):
            return "flagged_observation"
        value = self._cell(values, index)
        if value is None:
            return "missing_observation"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "invalid_observation"
        if not math.isfinite(value) or value < 0 or not math.isfinite(value * 1000):
            return "invalid_observation"
        return None
