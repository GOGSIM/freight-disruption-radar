"""Exercise the real admin HTTP boundary without permitting unintended writes."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app.fixtures import load_example
from backend.app.main import create_app
from backend.app.routing import RouterRegistry


@pytest.mark.parametrize("token", [None, b"wrong", b"", b"\xe9", b"\xd0\xb0"])
def test_invalid_admin_headers_are_401_and_never_write(monkeypatch, token):
    monkeypatch.setenv("ADMIN_TOKEN", "test-only")
    with patch("backend.app.db.psycopg_database_url", return_value=None):
        app = create_app(router_registry=RouterRegistry.from_data_packs({}))
    headers = [(b"X-Request-ID", b"admin-negative")]
    if token is not None:
        headers.append((b"X-Admin-Token", token))
    with patch("backend.app.db.replace_demo_state") as write:
        response = TestClient(app, raise_server_exceptions=False).put(
            "/api/v1/demo-state", json=load_example("demo-state.json"), headers=headers
        )
    assert response.status_code == 401, response.text
    assert response.json()["error"]["request_id"] == "admin-negative"
    assert response.headers["X-Request-ID"] == "admin-negative"
    write.assert_not_called()


@pytest.mark.parametrize("configured,provided,expected", [
    (None, b"test-only", 503), ("test-only", b"test-only", 200),
    ("test-only", b"TEST-only", 401), ("test-only", b"test-only ", 401),
])
def test_admin_token_configuration_and_exact_match(monkeypatch, configured, provided, expected):
    if configured is None:
        monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    else:
        monkeypatch.setenv("ADMIN_TOKEN", configured)
    with patch("backend.app.db.psycopg_database_url", return_value=None):
        app = create_app(router_registry=RouterRegistry.from_data_packs({}))
    with (
        patch("backend.app.db.is_configured", return_value=True),
        patch("backend.app.db.replace_demo_state", return_value={
            "data_pack_count": 2, "hazard_count": 1,
        }) as write,
    ):
        response = TestClient(app).put(
            "/api/v1/demo-state", json=load_example("demo-state.json"),
            headers=[(b"X-Admin-Token", provided)],
        )
    assert response.status_code == expected, response.text
    assert write.call_count == int(expected == 200)
