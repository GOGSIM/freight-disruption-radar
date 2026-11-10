"""Houston risk edits require the audited model/export pair; EU remains unavailable."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from backend.app import scenarios


def test_houston_manual_risk_requires_approved_model():
    payload = scenarios.ScenarioCreate.model_validate({
        "name": "Houston risk", "data_pack": "osm-houston-downtown",
        "graph_version": "osm-houston-downtown-20261012",
        "network_release_id": 2026101201,
        "overrides": [{"edge_id": "153007590000", "risk_override": 0}],
    })
    risk_service = SimpleNamespace(approved_data_packs=set())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(risk_service=risk_service)))
    snapshot = SimpleNamespace(graph_version=payload.graph_version,
                               network_release_id=payload.network_release_id,
                               edges=[SimpleNamespace(edge_id=153007590000)])
    with (
        patch.object(scenarios, "_enabled"),
        patch.object(scenarios, "_snapshot", return_value=snapshot),
        patch.object(scenarios.scenario_store, "create_scenario", return_value={"ok": True}),
    ):
        with pytest.raises(HTTPException) as unavailable:
            scenarios.create_scenario(payload, request)
        assert unavailable.value.status_code == 422
        risk_service.approved_data_packs.add("osm-houston-downtown")
        assert scenarios.create_scenario(payload, request) == {"ok": True}
        assert payload.overrides[0].risk_override == 0
