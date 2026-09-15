"""Week 0 smoke test for deterministic fixtures."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from ml.inference.baseline import clamp_probability

    expected = json.loads(
        (ROOT / "data/sample/dev-mini/expected-routes.json").read_text(encoding="utf-8")
    )

    assert expected["origin_node"] == 1
    assert expected["destination_node"] == 6
    assert expected["shortest"]["edge_ids"] == [101, 103, 105]
    assert expected["safest_fixture_risk"]["edge_ids"] == [107, 109, 111]
    assert clamp_probability(1.5) == 1.0
    assert clamp_probability(-0.5) == 0.0

    print("bootstrap smoke ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
