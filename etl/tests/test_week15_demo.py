"""W15 source integrity and EU load-order regressions."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest

from scripts import load_week15_eu, week15_sources


def test_archive_is_repeatable_and_rejects_modified_member(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    members = {"a.json": b"{\"a\":1}", "b.geojson": b"{\"b\":2}"}
    for name, content in members.items():
        (raw / name).write_bytes(content)
    monkeypatch.setattr(week15_sources, "RAW_DIR", raw)
    monkeypatch.setattr(week15_sources, "FILES", {name: tmp_path / name for name in members})
    monkeypatch.setattr(
        week15_sources, "source_identity",
        lambda path: (len(members[path.name]), week15_sources.sha256(members[path.name])),
    )
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"
    digest, size = week15_sources.package(first)
    assert week15_sources.package(second) == (digest, size)
    assert first.read_bytes() == second.read_bytes()
    assert week15_sources.verified_archive(first, digest) == members
    (raw / "a.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="pinned source manifest"):
        week15_sources.package(second)
    with pytest.raises(ValueError, match="archive SHA-256"):
        week15_sources.verified_archive(first, "0" * 64)


def test_acquire_checks_archive_before_writing_sources(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    raw = tmp_path / "raw"
    raw.mkdir()
    name = "a.json"
    content = b"approved"
    monkeypatch.setattr(week15_sources, "RAW_DIR", raw)
    monkeypatch.setattr(week15_sources, "FILES", {name: tmp_path / name})
    monkeypatch.setattr(week15_sources, "source_identity",
                        lambda path: (len(content), week15_sources.sha256(content)))
    archive = tmp_path / "sources.zip"
    (raw / name).write_bytes(content)
    digest, size = week15_sources.package(archive)
    (raw / name).unlink()
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"sha256": digest, "file_size": size, "url": "https://invalid"}))
    monkeypatch.setattr(week15_sources, "SPEC_PATH", spec)
    assert week15_sources.acquire(archive_path=archive)["archive_sha256"] == digest
    assert (raw / name).read_bytes() == content
    (raw / name).unlink()
    spec.write_text(json.dumps({"sha256": "0" * 64, "url": "https://invalid"}))
    with pytest.raises(ValueError, match="archive SHA-256"):
        week15_sources.acquire(archive_path=archive)
    assert not (raw / name).exists()


def test_eu_loader_checks_all_inputs_before_db_writes(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(load_week15_eu, "FILES", {"one.json": Path("manifest")})
    monkeypatch.setattr(load_week15_eu, "checked_bytes",
                        lambda name, content: (_ for _ in ()).throw(ValueError("bad source")))
    (tmp_path / "one.json").write_bytes(b"bad")
    monkeypatch.setattr(load_week15_eu, "etl_main",
                        lambda args: pytest.fail("ETL ran before validation"))
    with pytest.raises(ValueError, match="bad source"):
        load_week15_eu.load(tmp_path)


def test_private_release_download_selects_pinned_asset(monkeypatch):
    archive = b"pinned archive"
    digest = week15_sources.sha256(archive)
    spec = {
        "release_api_url": "https://api.github.com/repos/owner/repo/releases/tags/w15",
        "asset_name": "w15-eu-sources.zip", "file_size": len(archive), "sha256": digest,
    }
    requests = []

    class FakeOpener:
        def open(self, request, timeout):
            requests.append((request.full_url, request.get_header("Authorization")))
            if request.full_url == spec["release_api_url"]:
                payload = {"assets": [{"name": spec["asset_name"], "size": len(archive),
                                       "digest": "sha256:" + digest,
                                       "url": "https://api.github.com/repos/owner/repo/releases/assets/1"}]}
                return BytesIO(json.dumps(payload).encode())
            return BytesIO(archive)

    monkeypatch.setenv("GITHUB_TOKEN", "private-token")
    monkeypatch.setattr(week15_sources.urllib.request, "build_opener",
                        lambda handler: FakeOpener())
    assert week15_sources.download(spec) == archive
    assert len(requests) == 2
    assert all(auth == "Bearer private-token" for _, auth in requests)


def test_eu_loader_prepares_then_loads_zones_flows_and_events(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test")
    for name in load_week15_eu.FILES:
        (tmp_path / name).write_bytes(b"approved")
    monkeypatch.setattr(load_week15_eu, "checked_bytes", lambda name, content: content)
    calls = []
    monkeypatch.setattr(load_week15_eu, "etl_main", lambda args: calls.append(args) or 0)
    monkeypatch.setattr(load_week15_eu, "load_boundaries",
                        lambda url, path: calls.append(("boundaries", url, path)) or 27)
    assert load_week15_eu.load(tmp_path) == 0
    assert "--prepare-only" in calls[0]
    assert calls[1][0] == "boundaries"
    assert calls[2][-2:] == ["--zone-release-id", "27"]
    assert calls[3][:2] == ["ingest", "gdacs-geojson"]
