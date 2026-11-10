"""Canonical identity of a captured prediction batch, shared with routing diagnostics."""

from __future__ import annotations

import hashlib
import json

from ml.inference.service import RiskPredictionBatch


def batch_fingerprint(batch: RiskPredictionBatch) -> str:
    captured = batch.model_dump(mode="json")
    captured["edge_risks"] = sorted(captured["edge_risks"], key=lambda item: int(item["edge_id"]))
    encoded = json.dumps(captured, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
