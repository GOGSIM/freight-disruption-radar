"""Scenario persistence on a migrated, disposable PostgreSQL database."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest

from backend.app import db, scenario_store

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="PostGIS is required")


def test_scenario_create_read_result_and_immutability():
    scenario = scenario_store.create_scenario({
        "name": "Block road", "data_pack": "dev-mini", "graph_version": "dev-mini-v1",
        "network_release_id": 1,
        "overrides": [{"edge_id": "101", "blocked": True, "risk_override": None}],
    })
    assert scenario_store.get_scenario(scenario["id"])["overrides"][0]["edge_id"] == "101"
    result_id = scenario_store.save_result(
        scenario["id"], "ok", "dev-mini-v1", "fixture-risk-v1",
        {"origin_node_id": "1"}, {"shortest": {"edge_ids": ["107"]}},
    )
    assert scenario_store.get_result(scenario["id"], result_id)["response"]["shortest"]["edge_ids"] == ["107"]
    with pytest.raises(Exception):
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO analytics.scenario_edge_overrides(scenario_id,edge_id,blocked) "
                "VALUES (%s,%s,true)", (scenario["id"], 102),
            )
    with pytest.raises(Exception):
        with db.connect() as conn:
            conn.execute(
                "UPDATE analytics.scenarios SET name='Changed' WHERE id=%s", (scenario["id"],)
            )


def test_duplicate_override_rolls_back_whole_scenario():
    scenario_id = str(uuid4())
    with pytest.raises(Exception):
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO analytics.scenarios(id,name,data_pack,graph_version,network_release_id) "
                "VALUES (%s,'Duplicate','dev-mini','dev-mini-v1',1)", (scenario_id,),
            )
            conn.execute(
                "INSERT INTO analytics.scenario_edge_overrides(scenario_id,edge_id,blocked) "
                "VALUES (%s,101,true)", (scenario_id,),
            )
            conn.execute(
                "INSERT INTO analytics.scenario_edge_overrides(scenario_id,edge_id,blocked) "
                "VALUES (%s,101,true)", (scenario_id,),
            )
    assert db._fetch_one("SELECT id FROM analytics.scenarios WHERE id=%s", (scenario_id,)) is None


def test_override_requires_block_or_risk():
    scenario_id = str(uuid4())
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO analytics.scenarios(id,name,data_pack,graph_version,network_release_id) "
            "VALUES (%s,'Invalid override','dev-mini','dev-mini-v1',1)", (scenario_id,),
        )
    with pytest.raises(Exception):
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO analytics.scenario_edge_overrides"
                "(scenario_id,edge_id,blocked,risk_override) VALUES (%s,101,false,NULL)",
                (scenario_id,),
            )
    assert db._fetch_one(
        "SELECT edge_id FROM analytics.scenario_edge_overrides WHERE scenario_id=%s",
        (scenario_id,),
    ) is None
