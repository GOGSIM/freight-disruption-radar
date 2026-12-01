"""Release integrity must notice working/index drift and normalize Git line endings."""

import copy
import subprocess

import pytest

from scripts import verify_router_freeze as freeze


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    # A fixture repository must not inherit partially cleared process-local Git options.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    monkeypatch.setattr(freeze, "SCOPES", (".gitattributes", "core"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    freeze.git(tmp_path, "config", "user.name", "Freeze test")
    freeze.git(tmp_path, "config", "user.email", "freeze@example.invalid")
    freeze.git(tmp_path, "config", "core.autocrlf", "false")
    (tmp_path / ".gitattributes").write_bytes(b"*.cpp text eol=lf\n")
    (tmp_path / "core").mkdir()
    (tmp_path / "core/router.cpp").write_bytes(b"const int router_version = 1;\n")
    freeze.git(tmp_path, "add", ".")
    freeze.git(tmp_path, "commit", "-qm", "fixture")
    snapshot = freeze.capture(tmp_path, "a" * 40, [{"pr": 59, "head_sha": "b" * 40}])
    return tmp_path, snapshot


def test_canonical_git_content_and_pending_integrations(candidate):
    root, snapshot = candidate
    (root / "core/router.cpp").write_bytes(b"const int router_version = 1;\r\n")
    freeze.verify(root, snapshot)
    with pytest.raises(ValueError, match="pending integrations"):
        freeze.verify(root, snapshot, require_integrated=True)


def test_staged_change_hidden_by_restored_working_file_is_rejected(candidate):
    root, snapshot = candidate
    source = root / "core/router.cpp"
    original = source.read_bytes()
    source.write_bytes(b"const int router_version = 2;\n")
    freeze.git(root, "add", "core/router.cpp")
    source.write_bytes(original)
    with pytest.raises(ValueError, match="staged"):
        freeze.verify(root, snapshot)
    with pytest.raises(ValueError, match="staged"):
        freeze.capture(root, "a" * 40, [])


@pytest.mark.parametrize("change", ["modify", "add", "delete", "staged-delete"])
def test_frozen_drift_cannot_pass_or_be_recaptured(candidate, change):
    root, snapshot = candidate
    source = root / "core/router.cpp"
    if change == "modify":
        source.write_bytes(b"const int router_version = 2;\n")
    elif change == "add":
        (root / "core/new.cpp").write_bytes(b"int unreviewed;\n")
    elif change == "staged-delete":
        freeze.git(root, "rm", "core/router.cpp")
    else:
        source.unlink()
    with pytest.raises(ValueError):
        freeze.verify(root, snapshot)
    with pytest.raises(ValueError):
        freeze.capture(root, "a" * 40, [])


@pytest.mark.parametrize(
    "field,value",
    [
        ("files", {}),
        ("component_sha256", "0" * 64),
        ("scopes", []),
        ("accepted_main", None),
        ("pending_integrations", None),
        ("pending_integrations", [{"pr": True, "head_sha": "a" * 40}]),
    ],
)
def test_incomplete_or_tampered_inventory_is_rejected(candidate, field, value):
    root, snapshot = candidate
    altered = copy.deepcopy(snapshot)
    altered[field] = value
    with pytest.raises(ValueError):
        freeze.verify(root, altered)
