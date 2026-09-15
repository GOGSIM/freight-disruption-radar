"""Print the deterministic Week 0 routing fixture."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    expected = json.loads(
        (ROOT / "data/sample/dev-mini/expected-routes.json").read_text(encoding="utf-8")
    )
    shortest = expected["shortest"]
    safest = expected["safest_fixture_risk"]
    print(f"shortest edges: {shortest['edge_ids']} ({shortest['distance_m']} m)")
    print(f"safest edges: {safest['edge_ids']} ({safest['distance_m']} m)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

