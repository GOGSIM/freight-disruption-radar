"""Pinned external downloads fail closed without publishing unverified bytes."""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest

from scripts import fetch_week10_sources


@pytest.fixture
def pinned_source(tmp_path, monkeypatch):
    content = b"reviewed upstream release"
    destination = tmp_path / "raw" / "source.json"
    source = SimpleNamespace(
        url="https://example.invalid/release.json",
        sha256=hashlib.sha256(content).hexdigest(),
        file_size=len(content),
    )
    monkeypatch.setattr(
        fetch_week10_sources, "SOURCES", {"test": (tmp_path / "manifest", destination)},
    )
    monkeypatch.setattr(
        fetch_week10_sources, "load_manifest",
        lambda _path: SimpleNamespace(sources=[source]),
    )
    return content, destination


@pytest.mark.parametrize("failure", [
    URLError("timeout"),
    HTTPError("https://example.invalid", 503, "unavailable", {}, None),
])
def test_network_failure_does_not_publish_a_release(pinned_source, monkeypatch, failure):
    _content, destination = pinned_source

    def fail(_url, *, timeout):
        assert timeout == 60
        raise failure

    monkeypatch.setattr(fetch_week10_sources.urllib.request, "urlopen", fail)
    with pytest.raises(type(failure)):
        fetch_week10_sources.fetch("test")
    assert not destination.exists()


@pytest.mark.parametrize("payload", [b"reviewed upstream", b"changed upstream release"])
def test_truncated_or_changed_bytes_are_not_published(pinned_source, monkeypatch, payload):
    _content, destination = pinned_source

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return payload

    monkeypatch.setattr(
        fetch_week10_sources.urllib.request, "urlopen",
        lambda *_args, **_kwargs: Response(),
    )
    with pytest.raises(ValueError, match="upstream bytes differ"):
        fetch_week10_sources.fetch("test")
    assert not destination.exists()


def test_existing_invalid_file_is_never_replaced(pinned_source, monkeypatch):
    content, destination = pinned_source
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"older or corrupt release")
    monkeypatch.setattr(
        fetch_week10_sources.urllib.request, "urlopen",
        lambda *_args, **_kwargs: pytest.fail("must validate existing bytes without fetching"),
    )
    with pytest.raises(ValueError, match="upstream bytes differ"):
        fetch_week10_sources.fetch("test")
    assert destination.read_bytes() == b"older or corrupt release"
    destination.write_bytes(content)
    assert fetch_week10_sources.fetch("test") == destination
