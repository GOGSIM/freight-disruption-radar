"""Real SQL seed, old-install repair and API contract on a disposable PostGIS DB."""

from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from backend.app import db
from backend.app.main import create_app
from backend.app.routing import RouterRegistry

pytestmark = pytest.mark.skipif(
    not db.is_configured(), reason="Requires a migrated disposable PostgreSQL database"
)
SEED = (Path(__file__).parents[2] / "database/supabase_demo.sql").read_text(encoding="utf-8")


@pytest.fixture
def seeded_connection(monkeypatch):
    # All real DDL/DML, including the seed's idempotent updates, is rolled back.
    with db.connect() as connection, connection.transaction(force_rollback=True):
        connection.execute("DELETE FROM app.route_comparison WHERE data_pack='dev-mini'")
        connection.execute(SEED)

        @contextmanager
        def shared_connection():
            yield connection

        monkeypatch.setattr(db, "connect", shared_connection)
        yield connection


def route(connection):
    return connection.execute(
        "SELECT response FROM app.route_comparison WHERE data_pack='dev-mini'"
    ).fetchone()["response"]


def assert_http_seed():
    app = create_app(router_registry=RouterRegistry.from_data_packs({}))
    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/demo-state")
    assert response.status_code == 200, response.text
    comparison = response.json()["route_comparison"]
    assert comparison["shortest"]["edge_ids"] == ["101", "103", "105"]
    assert comparison["safest"]["edge_ids"] == ["107", "109", "111"]


def test_fresh_seed_and_repeat_have_string_ids_and_work_over_http(seeded_connection):
    assert_http_seed()
    original = route(seeded_connection)
    seeded_connection.execute(SEED)
    assert route(seeded_connection) == original
    assert_http_seed()


def test_exact_legacy_seed_is_repaired_without_changing_other_route_fields(seeded_connection):
    canonical = route(seeded_connection)
    for variant in ("shortest", "safest"):
        canonical[variant]["edge_ids"] = [str(x) for x in canonical[variant]["edge_ids"]]
    legacy = deepcopy(canonical)
    for variant in ("shortest", "safest"):
        legacy[variant]["edge_ids"] = [int(x) for x in legacy[variant]["edge_ids"]]
    seeded_connection.execute(
        "UPDATE app.route_comparison SET response=%s WHERE data_pack='dev-mini'", (Jsonb(legacy),)
    )
    seeded_connection.execute(SEED)
    assert route(seeded_connection) == canonical
    assert_http_seed()


def test_repeat_seed_preserves_a_custom_saved_route(seeded_connection):
    custom = route(seeded_connection)
    custom["risk_version"] = "custom-admin-saved-risk"
    custom["shortest"]["edge_ids"] = ["9007199254740993"]
    seeded_connection.execute(
        "UPDATE app.route_comparison SET response=%s WHERE data_pack='dev-mini'", (Jsonb(custom),)
    )
    for _ in range(2):
        seeded_connection.execute(SEED)
        assert route(seeded_connection) == custom
