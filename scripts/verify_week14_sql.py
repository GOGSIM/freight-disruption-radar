"""Check W13 old/new feature SQL on the seeded dev-mini PostGIS database."""

from __future__ import annotations

import json
import os
import sys
from argparse import Namespace
from pathlib import Path

from scripts.profile_week13 import profile_sql


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m scripts.verify_week14_sql OUTPUT.json")
    result = profile_sql(Namespace(
        database_url=os.environ["DATABASE_URL"],
        hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
        graph_version="dev-mini-v1", impact_version="intersects-v1",
        iterations=1, warmup=0,
    ))
    assert result["result_equivalent"] is True
    assert result["impacted_edges"] > 0, "SQL fixture must exercise impacted edges"
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print("W14 feature SQL equivalence and EXPLAIN passed")


if __name__ == "__main__":
    main()
