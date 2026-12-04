"""Bounded live rehearsal disables Photon even if its first startup is interrupted."""

from types import SimpleNamespace

import pytest

from scripts import verify_w17_origin as rehearsal


@pytest.mark.parametrize("error_type", [RuntimeError, KeyboardInterrupt])
@pytest.mark.parametrize("stage", ["startup", "readiness", "pairs"])
def test_live_failure_disables_photon_and_preserves_original_error(monkeypatch, error_type, stage):
    failure = error_type("live rehearsal interrupted")
    calls = []

    class Site:
        args = SimpleNamespace(live_case=None, frontend_port=18083)
        extra = {}

        def guard(self):
            calls.append("guard")

        def assert_api_running(self):
            pass

        def __call__(self, *command, **kwargs):
            calls.append((command, dict(self.extra)))
            if self.extra.get("GEOCODING_PROVIDER") == "photon" and stage == "startup":
                raise failure

    def wait(*args, **kwargs):
        if site.extra.get("GEOCODING_PROVIDER") == "photon" and stage == "readiness":
            raise failure
        return object()

    def pairs(*args, **kwargs):
        raise failure

    site = Site()
    monkeypatch.setattr(rehearsal.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(rehearsal, "address_evidence", lambda *_: {})
    monkeypatch.setattr(rehearsal, "wait_http", wait)
    monkeypatch.setattr(rehearsal, "expect", lambda *_: None)
    monkeypatch.setattr(rehearsal, "run_live_pairs", pairs)
    with pytest.raises(error_type) as caught:
        rehearsal.live_phase(site, {})
    assert caught.value is failure
    assert calls == [
        "guard",
        (("up", "-d", "--no-deps", "--force-recreate", "api"), {"GEOCODING_PROVIDER": "photon"}),
        (("up", "-d", "--no-deps", "--force-recreate", "api"), {"GEOCODING_PROVIDER": "off"}),
    ]
