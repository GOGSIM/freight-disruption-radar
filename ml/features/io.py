"""JSON Lines I/O for ignored feature datasets and committed test fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ml.features.schema import FeatureObservation


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    rows: list[dict[str, Any]] = []
    for line_number, raw_line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        loaded = json.loads(line)
        if not isinstance(loaded, dict):
            raise ValueError(f"{source}:{line_number}: expected a JSON object")
        rows.append(loaded)
    return rows


def load_observations(path: str | Path) -> list[FeatureObservation]:
    return [FeatureObservation.model_validate(row) for row in read_jsonl(path)]


def write_observations(path: str | Path, rows: list[FeatureObservation]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = "\n".join(
        json.dumps(row.model_dump(mode="json"), sort_keys=True) for row in rows
    )
    target.write_text(payload + "\n", encoding="utf-8")
