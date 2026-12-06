"""Verify one whole reviewed W17 candidate; historical W16 inventories stay unchanged."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMON = (
    ".gitattributes",
    ".dockerignore",
    ".env.example",
    ".python-version",
    "alembic.ini",
    "pyproject.toml",
    "uv.lock",
    "compose.yml",
    "compose.quickstart.yml",
    "radar.cmd",
    "radar.sh",
    "Dockerfile.api",
    "Dockerfile.frontend",
    "backend",
    "contracts",
    "database",
    "data/packs",
    "data/sample",
    "etl",
    "ml",
    "migrations",
    "scripts",
    "ops/nginx",
    ".github/workflows",
    "frontend/package.json",
    "frontend/package-lock.json",
)
SCOPES = {
    "backend": (*COMMON, "frontend/src/api/api-base.js"),
    "router": (*COMMON, "cpp-router", "frontend", "docs/benchmarks/cases/dev-mini.json"),
}
FORMAT = "w17-component-freeze-set-v1"
SELECTED_FORMAT = "w17-component-candidate-v1"
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=root, input=data, capture_output=True, check=True
    ).stdout


def fingerprint(files: dict) -> str:
    return hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def scoped(path: str, scopes: tuple[str, ...]) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in scopes)


def entries(root: Path, component: str) -> dict:
    scopes = SCOPES[component]
    if git(root, "diff", "--cached", "--name-only", "HEAD", "--", *scopes):
        raise ValueError("staged changes in W17 scope; commit reviewed source first")
    tree = {}
    for row in git(root, "ls-tree", "-r", "-z", "HEAD", "--", *scopes).split(b"\0"):
        if not row:
            continue
        meta, raw_path = row.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        if kind != "blob" or mode == "120000":
            raise ValueError("unsafe W17 source type")
        tree[raw_path.decode("utf-8")] = oid
    if not tree:
        raise ValueError("empty W17 scope")
    if git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *scopes):
        raise ValueError("uncommitted added file in W17 scope")
    names = sorted(tree)
    for name in names:
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
            raise ValueError(f"unsafe W17 path: {name}")
        if not path.is_file():
            raise ValueError(f"missing W17 file: {name}")
    # Git applies each path's attributes. Never trust the index or skip-worktree
    # bits for the working copy; a restored working file can hide a staged edit.
    inputs = "".join(json.dumps(name, ensure_ascii=False) + "\n" for name in names).encode()
    working = git(root, "hash-object", "--stdin-paths", data=inputs).decode().splitlines()
    mismatches = {name: oid for name, oid in zip(names, working, strict=True) if tree[name] != oid}
    legacy_objects = {tree[name] for name in mismatches}
    # Read canonical objects in one process, preserving binary bytes and LF/CRLF.
    objects = sorted(set(tree.values()))
    raw = git(root, "cat-file", "--batch", data=("\n".join(objects) + "\n").encode())
    blobs, contents, offset = {}, {}, 0
    for expected in objects:
        end = raw.index(b"\n", offset)
        oid, kind, size = raw[offset:end].decode().split()
        size = int(size)
        content = raw[end + 1 : end + 1 + size]
        if oid != expected or kind != "blob" or len(content) != size:
            raise ValueError("invalid Git blob response")
        blobs[oid] = {"git_blob": oid, "sha256": hashlib.sha256(content).hexdigest(), "bytes": size}
        if oid in legacy_objects:
            contents[oid] = content
        offset = end + size + 2
    # Older commits can contain CRLF blobs predating the text attributes. Compare
    # both sides through the same Git clean filter, retaining original blob IDs
    # in the manifest instead of rewriting historical source.
    for name, actual in mismatches.items():
        expected = git(root, "hash-object", "--path", name, "--stdin", data=contents[tree[name]])
        if expected.decode().strip() != actual:
            raise ValueError("modified working file in W17 scope")
    return {name: blobs[tree[name]] for name in names}


def capture(
    root: Path, component: str, candidate_id: str, accepted_main: str, pending: list
) -> dict:
    files = entries(root, component)
    candidate = {
        "id": candidate_id,
        "source_commit": git(root, "rev-parse", "HEAD").decode().strip(),
        "source_tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
        "accepted_main": accepted_main,
        "pending_integrations": pending,
        "files": files,
        "component_sha256": fingerprint(files),
    }
    validate_candidate(candidate, SCOPES[component])
    return candidate


def validate_candidate(candidate: dict, scopes: tuple[str, ...]) -> None:
    if (
        not isinstance(candidate, dict)
        or not isinstance(candidate.get("id"), str)
        or not re.fullmatch(r"[a-z0-9-]+", candidate["id"])
    ):
        raise ValueError("invalid W17 candidate id")
    for field in ("source_commit", "source_tree", "accepted_main"):
        if not isinstance(candidate.get(field), str) or not SHA.fullmatch(candidate[field]):
            raise ValueError(f"invalid W17 {field}")
    pending = candidate.get("pending_integrations")
    if (
        not isinstance(pending, list)
        or any(
            not isinstance(p, dict)
            or type(p.get("pr")) is not int
            or p["pr"] <= 0
            or not isinstance(p.get("head_sha"), str)
            or not SHA.fullmatch(p["head_sha"])
            for p in pending
        )
        or len({p["pr"] for p in pending}) != len(pending)
    ):
        raise ValueError("invalid W17 pending integrations")
    files = candidate.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("empty W17 candidate files")
    for path, entry in files.items():
        if (
            not isinstance(path, str)
            or path.startswith("/")
            or "\\" in path
            or any(part in ("", ".", "..") for part in path.split("/"))
            or not scoped(path, scopes)
        ):
            raise ValueError("invalid W17 candidate path")
        if (
            not isinstance(entry, dict)
            or set(entry) != {"git_blob", "sha256", "bytes"}
            or not isinstance(entry["git_blob"], str)
            or not SHA.fullmatch(entry["git_blob"])
            or not isinstance(entry["sha256"], str)
            or not SHA256.fullmatch(entry["sha256"])
            or type(entry["bytes"]) is not int
            or entry["bytes"] < 0
        ):
            raise ValueError("invalid W17 candidate file identity")
    if candidate.get("component_sha256") != fingerprint(files):
        raise ValueError("invalid W17 candidate fingerprint")


def bundle(component: str, candidates: list[dict]) -> dict:
    result = {
        "format": FORMAT,
        "status": "component-candidates",
        "component": component,
        "scopes": list(SCOPES[component]),
        "candidates": candidates,
    }
    validate_bundle(result, component)
    return result


def validate_bundle(snapshot: dict, component: str) -> None:
    if (
        not isinstance(snapshot, dict)
        or snapshot.get("format") != FORMAT
        or snapshot.get("status") != "component-candidates"
        or snapshot.get("component") != component
    ):
        raise ValueError("unknown W17 inventory format/component")
    if snapshot.get("scopes") != list(SCOPES[component]):
        raise ValueError("W17 scope policy changed")
    candidates = snapshot.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("empty W17 candidate set")
    for candidate in candidates:
        validate_candidate(candidate, SCOPES[component])
    if len({c["id"] for c in candidates}) != len(candidates):
        raise ValueError("duplicate W17 candidate id")


def verify(root: Path, component: str, snapshot: dict, *, require_integrated: bool = False) -> dict:
    validate_bundle(snapshot, component)
    actual = entries(root, component)
    matches = [c for c in snapshot["candidates"] if c["files"] == actual]
    if len(matches) != 1:
        raise ValueError("W17 component differs from every whole reviewed candidate")
    selected = matches[0]
    if require_integrated and selected["pending_integrations"]:
        raise ValueError("W17 candidate still has pending integrations; no release sign-off")
    return {
        "format": SELECTED_FORMAT,
        "status": "component-candidate",
        "component": component,
        "scopes": snapshot["scopes"],
        **selected,
    }


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", choices=tuple(SCOPES), required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--capture", type=Path)
    action.add_argument("--check", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--candidate-id")
    parser.add_argument("--accepted-main")
    parser.add_argument("--pending-pr", action="append", default=[])
    parser.add_argument("--export-selected", type=Path)
    parser.add_argument("--require-integrated", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    top = Path(git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
    if top != root:
        parser.error("W17 root must be the actual repository root")
    if args.capture:
        if not args.candidate_id or not args.accepted_main or args.export_selected:
            parser.error("capture requires --candidate-id/--accepted-main; export is check-only")
        from scripts.verify_backend_freeze import pending_pr

        candidate = capture(
            root,
            args.component,
            args.candidate_id,
            args.accepted_main,
            [pending_pr(value) for value in args.pending_pr],
        )
        snapshot = bundle(args.component, [candidate])
        write(args.capture, snapshot)
        selected = candidate
    else:
        snapshot = json.loads(args.check.read_text(encoding="utf-8"))
        selected = verify(
            root, args.component, snapshot, require_integrated=args.require_integrated
        )
        if args.export_selected:
            write(args.export_selected, selected)
    print(
        f"W17 {args.component}: {selected['id']}, {len(selected['files'])} files; "
        f"pending={len(selected['pending_integrations'])}; integrity OK (not release approval)"
    )


if __name__ == "__main__":
    main()
