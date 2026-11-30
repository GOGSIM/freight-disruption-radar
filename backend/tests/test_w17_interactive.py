"""Interactive startup must apply an explicit mode without issuing public searches."""

import json
from copy import deepcopy

import pytest

from scripts import verify_w17_origin as rehearsal
from scripts.w17_origin_checks import Reply

POLICIES = [
    {"data_pack": pack, "graph_version": pack + "-test", "network_release_id": "1",
     "version": "test-only"}
    for pack in ("dev-mini", "osm-houston-downtown", "eu-nl-de-be-2024")
]


class Site:
    def __init__(self, provider):
        options = [] if provider is None else ["--geocoding-provider", provider]
        self.args = rehearsal.arguments(["--phase", "interactive", *options])
        self.extra, self.calls = {}, []

    def guard(self, *, starting=False):
        assert starting
        self.calls.append(("guard",))

    def __call__(self, *command, **_kwargs):
        self.calls.append((command, dict(self.extra)))

    def assert_api_running(self):
        pass


def configure_http(monkeypatch, site, *, mutate=lambda body: None):
    paths = []

    class Client:
        def __init__(self, origin):
            self.origin = origin

        def __call__(self, path):
            paths.append(path)
            if path == "/health/ready":
                body = {"ok": True}
            else:
                policy = next(p for p in POLICIES if f"/{p['data_pack']}/" in path)
                demo = policy["data_pack"] == "dev-mini"
                photon = site.extra["GEOCODING_PROVIDER"] == "photon"
                provider = "demo-catalog" if demo else "photon" if photon else None
                code = "provider_not_probed" if photon else "geocoder_not_configured"
                body = {
                    "graph": {k: policy[k] for k in ("graph_version", "network_release_id")},
                    "endpoint_policy": {"version": policy["version"]},
                    "capabilities": {"geocoding": {
                        "provider": provider,
                        "state": "ready" if demo else "unknown" if photon else "unavailable",
                        "reasons": [] if demo else [{"code": code, "message": code}],
                    }},
                }
                mutate(body)
            return Reply(200, {"content-type": "application/json", "x-request-id": "test"},
                         json.dumps(body).encode())

    monkeypatch.setattr(rehearsal, "HttpClient", Client)
    monkeypatch.setattr(rehearsal, "wait_http", lambda client, path, **_: client(path))
    return paths


@pytest.mark.parametrize("provider", [None, "off", "photon"])
def test_interactive_applies_mode_preserves_policy_and_reports_no_provider_probe(
    provider, monkeypatch, capsys
):
    site = Site(provider)
    policies = deepcopy(POLICIES)
    paths = configure_http(monkeypatch, site)
    rehearsal.interactive_phase(site, policies)
    output = json.loads(capsys.readouterr().out)
    assert output["geocoding_provider"] == (provider or "off")
    assert output["public_search_performed"] is False
    assert "--phase stop" in output["shutdown"]
    assert site.calls[0] == ("guard",)
    assert site.calls[1] == (("up", "-d", "--no-build"),
                             {"GEOCODING_PROVIDER": provider or "off"})
    assert paths == ["/health/ready", *[
        f"/api/v1/data-packs/{p['data_pack']}/capabilities" for p in POLICIES
    ]]
    assert policies == POLICIES
    # Persistent interactive Photon stays enabled; bounded live has different cleanup.
    assert site.extra["GEOCODING_PROVIDER"] == (provider or "off")


@pytest.mark.parametrize("field", ["network_release_id", "graph_version"])
def test_interactive_rejects_stale_graph_and_disables_photon(field, monkeypatch, capsys):
    site = Site("photon")
    configure_http(monkeypatch, site, mutate=lambda b: b["graph"].update({field: "stale"}))
    with pytest.raises(AssertionError, match="test policy/graph"):
        rehearsal.interactive_phase(site, POLICIES)
    assert site.calls[-1] == (
        ("up", "-d", "--no-deps", "--force-recreate", "api"), {"GEOCODING_PROVIDER": "off"}
    )
    assert not capsys.readouterr().out


def test_interactive_rejects_missing_provider_configuration(monkeypatch):
    site = Site("photon")
    configure_http(monkeypatch, site, mutate=lambda b: b["capabilities"]["geocoding"].update(
        provider=None
    ))
    with pytest.raises(AssertionError, match="provider mode"):
        rehearsal.interactive_phase(site, POLICIES)
    assert site.extra["GEOCODING_PROVIDER"] == "off"


@pytest.mark.parametrize("stage", ["compose", "readiness", "capabilities"])
def test_interactive_interrupt_disables_photon_and_preserves_interrupt(stage, monkeypatch, capsys):
    site = Site("photon")
    interrupted = KeyboardInterrupt()

    def interrupt(*_args, **_kwargs):
        raise interrupted

    configure_http(
        monkeypatch, site, mutate=interrupt if stage == "capabilities" else lambda _: None
    )
    if stage == "readiness":
        monkeypatch.setattr(rehearsal, "wait_http", interrupt)
    elif stage == "compose":
        original_call = Site.__call__

        def interrupted_start(self, *command, **kwargs):
            original_call(self, *command, **kwargs)
            if command == ("up", "-d", "--no-build"):
                interrupt()

        monkeypatch.setattr(Site, "__call__", interrupted_start)

    with pytest.raises(KeyboardInterrupt) as caught:
        rehearsal.interactive_phase(site, POLICIES)
    assert caught.value is interrupted
    assert site.calls[-1] == (
        ("up", "-d", "--no-deps", "--force-recreate", "api"), {"GEOCODING_PROVIDER": "off"}
    )
    assert not capsys.readouterr().out


@pytest.mark.parametrize("missing", ["capabilities", "geocoding"])
def test_interactive_incomplete_capabilities_disables_photon(missing, monkeypatch, capsys):
    site = Site("photon")

    def omit(body):
        (body if missing == "capabilities" else body["capabilities"]).pop(missing)

    configure_http(monkeypatch, site, mutate=omit)
    with pytest.raises(KeyError, match=missing):
        rehearsal.interactive_phase(site, POLICIES)
    assert site.calls[-1] == (
        ("up", "-d", "--no-deps", "--force-recreate", "api"), {"GEOCODING_PROVIDER": "off"}
    )
    assert not capsys.readouterr().out


def test_interactive_never_mutates_an_unowned_project(monkeypatch):
    site = Site("photon")

    def reject(**_):
        raise AssertionError("not owned")

    monkeypatch.setattr(site, "guard", reject)
    with pytest.raises(AssertionError, match="not owned"):
        rehearsal.interactive_phase(site, POLICIES)
    assert site.calls == [] and site.extra == {}


def test_empty_policy_cannot_start_an_interactive_site():
    site = Site("photon")
    with pytest.raises(AssertionError, match="explicit test policies"):
        rehearsal.interactive_phase(site, [])
    assert site.calls == []


@pytest.mark.parametrize("phase", ["native", "live", "stop", "config"])
def test_persistent_provider_option_cannot_change_bounded_or_cleanup_phases(phase):
    with pytest.raises(SystemExit):
        rehearsal.arguments(["--phase", phase, "--geocoding-provider", "photon"])
