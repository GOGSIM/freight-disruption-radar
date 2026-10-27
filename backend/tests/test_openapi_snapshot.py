from __future__ import annotations

import json
from pathlib import Path

from backend.app.main import create_app


def test_openapi_v1_matches_generated_snapshot():
    root = Path(__file__).resolve().parents[2]
    expected = json.loads((root / "contracts/openapi-v1.json").read_text(encoding="utf-8"))
    assert create_app().openapi() == expected
    assert expected["info"]["version"] == "1.0.0"
    assert "ApiErrorEnvelope" in expected["components"]["schemas"]
