"""Load versioned bootstrap fixtures for DB-free Week 1 API mocks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_DIR = ROOT / "contracts" / "examples"


def load_example(name: str) -> Any:
    path = EXAMPLE_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))

