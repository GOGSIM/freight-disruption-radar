"""A release freeze must detect index drift and additions, including on Windows."""

import copy
import subprocess

import pytest

from scripts import verify_backend_freeze as freeze


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    # Ignore host-injected command-line Git config; exercise only this temp repo.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    monkeypatch.setattr(freeze, "SCOPES", (".gitattributes", "backend"))
    initialized = subprocess.run(["git", "init", "-q", str(tmp_path)], capture_output=True)
    assert initialized.returncode == 0, initialized.stderr.decode(errors="replace")
    for key, value in (("user.name", "Freeze test"), ("user.email", "test@example.invalid"),
                       ("core.autocrlf", "false")):
        freeze.git(tmp_path, "config", key, value)
    (tmp_path / ".gitattributes").write_bytes(b"*.py text eol=lf\n")
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend/app.py").write_bytes(b"VERSION = 1\n")
    freeze.git(tmp_path, "add", ".")
    freeze.git(tmp_path, "commit", "-qm", "fixture")
    return tmp_path, freeze.capture(tmp_path, "a" * 40, [{"pr": 63, "head_sha": "b" * 40}])


def test_crlf_is_canonical_but_pending_is_not_release_approval(candidate):
    root, snapshot = candidate
    (root / "backend/app.py").write_bytes(b"VERSION = 1\r\n")
    freeze.verify(root, snapshot)
    with pytest.raises(ValueError, match="pending integrations"):
        freeze.verify(root, snapshot, require_integrated=True)


@pytest.mark.parametrize("change", ["modify", "add", "delete", "staged-delete", "hidden-index"])
def test_drift_cannot_be_verified_or_recaptured(candidate, change):
    root, snapshot = candidate
    source = root / "backend/app.py"
    if change == "modify":
        source.write_bytes(b"VERSION = 2\n")
    elif change == "add":
        (root / "backend/new.py").write_bytes(b"UNREVIEWED = True\n")
    elif change == "delete":
        source.unlink()
    elif change == "staged-delete":
        freeze.git(root, "rm", "backend/app.py")
    else:
        source.write_bytes(b"VERSION = 2\n")
        freeze.git(root, "add", "backend/app.py")
        source.write_bytes(b"VERSION = 1\n")
    with pytest.raises(ValueError):
        freeze.verify(root, snapshot)
    with pytest.raises(ValueError):
        freeze.capture(root, "a" * 40, [])


@pytest.mark.parametrize("field,value", [
    ("files", {}), ("component_sha256", "0" * 64), ("scopes", []),
    ("accepted_main", None), ("pending_integrations", None),
    ("pending_integrations", [{"pr": True, "head_sha": "a" * 40}]),
])
def test_tampered_inventory_is_rejected(candidate, field, value):
    root, snapshot = candidate
    altered = copy.deepcopy(snapshot)
    altered[field] = value
    with pytest.raises(ValueError):
        freeze.verify(root, altered)
