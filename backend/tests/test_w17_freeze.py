"""Whole candidates reject per-file mixtures, dirty copies and stale metadata."""

import copy
import json

import pytest

from scripts import verify_w17_freeze as freeze


def commit(root):
    freeze.git(root, "add", ".")
    freeze.git(root, "commit", "-qm", "reviewed fixture")
    return freeze.git(root, "rev-parse", "HEAD").decode().strip()


@pytest.mark.parametrize('component', ['backend', 'router'])
@pytest.mark.parametrize('launcher', ['radar.cmd', 'radar.sh', 'compose.quickstart.yml'])
def test_quickstart_inputs_cannot_drift_outside_review(tmp_path, component, launcher):
    freeze.git(tmp_path, 'init', '-q')
    freeze.git(tmp_path, 'config', 'user.name', 'Quickstart freeze test')
    freeze.git(tmp_path, 'config', 'user.email', 'test@example.invalid')
    (tmp_path / launcher).write_text('reviewed startup\n')
    source = commit(tmp_path)
    snapshot = freeze.bundle(component, [freeze.capture(tmp_path, component, 'quickstart', source, [])])
    freeze.verify(tmp_path, component, snapshot, require_integrated=True)
    (tmp_path / launcher).write_text('unreviewed startup\n')
    with pytest.raises(ValueError, match='modified working file'):
        freeze.verify(tmp_path, component, snapshot)


@pytest.fixture
def candidates(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    monkeypatch.setitem(freeze.SCOPES, "backend", (".gitattributes", "backend", "frontend"))
    freeze.git(tmp_path, "init", "-q")
    freeze.git(tmp_path, "config", "user.name", "W17 freeze test")
    freeze.git(tmp_path, "config", "user.email", "test@example.invalid")
    freeze.git(tmp_path, "config", "core.autocrlf", "false")
    (tmp_path / ".gitattributes").write_bytes(b"*.py text eol=lf\n*.js text eol=lf\n")
    (tmp_path / "backend").mkdir()
    (tmp_path / "frontend").mkdir()
    for path in ("backend/app.py", "frontend/app.js"):
        (tmp_path / path).write_bytes(b"version = 1\n")
    (tmp_path / "backend/Тест файл.py").write_bytes(b"# canonical\n")
    first = commit(tmp_path)
    a = freeze.capture(tmp_path, "backend", "participant3", first, [{"pr": 68, "head_sha": first}])
    for path in ("backend/app.py", "frontend/app.js"):
        (tmp_path / path).write_bytes(b"version = 2\n")
    second = commit(tmp_path)
    b = freeze.capture(tmp_path, "backend", "joint", first, [{"pr": 71, "head_sha": second}])
    return tmp_path, freeze.bundle("backend", [a, b])


def test_whole_candidates_match_but_pending_still_blocks_release(candidates):
    root, snapshot = candidates
    selected = freeze.verify(root, "backend", snapshot)
    assert selected["id"] == "joint"
    assert selected["format"] == freeze.SELECTED_FORMAT
    with pytest.raises(ValueError, match="pending integrations"):
        freeze.verify(root, "backend", snapshot, require_integrated=True)
    freeze.git(root, "checkout", "-q", snapshot["candidates"][0]["source_commit"])
    assert freeze.verify(root, "backend", snapshot)["id"] == "participant3"


def test_known_files_from_different_candidates_do_not_form_a_candidate(candidates):
    root, snapshot = candidates
    (root / "backend/app.py").write_bytes(b"version = 1\n")
    commit(root)
    with pytest.raises(ValueError, match="whole reviewed candidate"):
        freeze.verify(root, "backend", snapshot)


def test_crlf_and_unicode_paths_use_canonical_git_bytes(candidates):
    root, snapshot = candidates
    (root / "backend/Тест файл.py").write_bytes(b"# canonical\r\n")
    assert freeze.verify(root, "backend", snapshot)["id"] == "joint"


def test_legacy_crlf_blob_is_checked_without_rewriting_history(candidates):
    root, _ = candidates
    path = root / "frontend/legacy.html"
    content = b"<p>legacy</p>\r\n"
    path.write_bytes(content)
    commit(root)
    (root / ".gitattributes").write_bytes(b"* text=auto\n")
    source = commit(root)
    captured = freeze.capture(root, "backend", "legacy", source, [])
    snapshot = freeze.bundle("backend", [captured])
    assert captured["files"]["frontend/legacy.html"]["bytes"] == len(content)
    path.write_bytes(content.replace(b"\r\n", b"\n"))
    assert freeze.verify(root, "backend", snapshot)["id"] == "legacy"
    path.write_bytes(b"<p>changed</p>\n")
    with pytest.raises(ValueError, match="modified working file"):
        freeze.verify(root, "backend", snapshot)


@pytest.mark.parametrize("change", ["modify", "add", "delete", "staged-delete", "hidden-index"])
def test_dirty_and_staged_changes_fail_check_and_capture(candidates, change):
    root, snapshot = candidates
    path = root / "backend/app.py"
    if change == "add":
        (root / "backend/new.py").write_bytes(b"unreviewed = True\n")
    elif change == "delete":
        path.unlink()
    elif change == "staged-delete":
        freeze.git(root, "rm", "backend/app.py")
    else:
        path.write_bytes(b"unreviewed = True\n")
        if change == "hidden-index":
            freeze.git(root, "add", "backend/app.py")
            path.write_bytes(b"version = 2\n")
    with pytest.raises(ValueError):
        freeze.verify(root, "backend", snapshot)
    with pytest.raises(ValueError):
        freeze.capture(root, "backend", "invalid", "a" * 40, [])


def test_tracked_symlink_mode_is_rejected_without_following_it(candidates):
    root, snapshot = candidates
    oid = freeze.git(root, "rev-parse", "HEAD:backend/app.py").decode().strip()
    freeze.git(root, "update-index", "--cacheinfo", f"120000,{oid},backend/app.py")
    freeze.git(root, "commit", "-qm", "unsafe fixture mode")
    with pytest.raises(ValueError, match="unsafe W17 source type"):
        freeze.verify(root, "backend", snapshot)


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", None),
        ("source_commit", "short"),
        ("source_tree", None),
        ("accepted_main", "short"),
        ("files", {}),
        ("component_sha256", "0" * 64),
        ("pending_integrations", [{"pr": True, "head_sha": "a" * 40}]),
    ],
)
def test_tampering_even_an_unselected_candidate_is_rejected(candidates, field, value):
    root, snapshot = candidates
    altered = copy.deepcopy(snapshot)
    altered["candidates"][0][field] = value
    with pytest.raises(ValueError):
        freeze.verify(root, "backend", altered)


def test_scope_and_component_cannot_be_substituted(candidates):
    root, snapshot = candidates
    for field, value in (("scopes", []), ("component", "router"), ("format", "historical")):
        with pytest.raises(ValueError):
            freeze.verify(root, "backend", {**snapshot, field: value})


def test_export_contains_only_the_checked_candidate(candidates, tmp_path):
    root, snapshot = candidates
    selected = freeze.verify(root, "backend", snapshot)
    target = tmp_path / "export.json"
    freeze.write(target, selected)
    assert json.loads(target.read_text(encoding="utf-8")) == selected
    assert "candidates" not in selected


@pytest.mark.parametrize("component", ["backend", "router"])
@pytest.mark.parametrize("committed", [False, True])
def test_dockerignore_change_cannot_hide_a_required_build_input(
    tmp_path, monkeypatch, component, committed
):
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")
    freeze.git(tmp_path, "init", "-q")
    freeze.git(tmp_path, "config", "user.name", "W17 build-input test")
    freeze.git(tmp_path, "config", "user.email", "test@example.invalid")
    freeze.git(tmp_path, "config", "core.autocrlf", "false")
    (tmp_path / ".dockerignore").write_bytes(b".git\nbuild\n")
    required = tmp_path / "backend/app/endpoint_policy.py"
    required.parent.mkdir(parents=True)
    required.write_bytes(b"# required Docker COPY input\n")
    source = commit(tmp_path)
    snapshot = freeze.bundle(component, [freeze.capture(tmp_path, component, "build", source, [])])
    freeze.verify(tmp_path, component, snapshot)
    (tmp_path / ".dockerignore").write_bytes(b".git\nbuild\nbackend/app/endpoint_policy.py\n")
    if committed:
        commit(tmp_path)
    with pytest.raises(ValueError):
        freeze.verify(tmp_path, component, snapshot)


def test_scope_covers_transitive_runtime_and_consumers():
    for component in ("backend", "router"):
        for path in (
            ".dockerignore",
            "backend/app/endpoint_policy.py",
            "backend/app/routing_preconditions.py",
            "scripts/verify_w17_origin.py",
            "scripts/week14_db_checkpoint.py",
            "ops/nginx/api-proxy.inc",
            ".github/workflows/week14-routing.yml",
            "data/packs/eu-nl-de-be-2024/routing/graph.tar.gz",
        ):
            assert freeze.scoped(path, freeze.SCOPES[component]), (component, path)
    for path in (
        "frontend/src/app/unified/api.js",
        "frontend/src/features/shared-map/road-layer.js",
        "frontend/src/features/unified-analytics/analytics-view.js",
        "cpp-router/src/router.cpp",
    ):
        assert freeze.scoped(path, freeze.SCOPES["router"])
    assert not freeze.scoped("docs/release/backend-freeze-w17.json", freeze.SCOPES["backend"])
