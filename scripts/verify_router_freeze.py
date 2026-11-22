"""Read-only integrity check for a routing component candidate, not release approval."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPES = (
    ".gitattributes",
    "cpp-router/CMakeLists.txt",
    "cpp-router/include",
    "cpp-router/src",
    "cpp-router/bindings",
    "cpp-router/tests",
    "backend/app/routing.py",
    "backend/app/route_diagnostics.py",
    "backend/app/schemas.py",
    "backend/app/scenarios.py",
    "backend/app/scenario_store.py",
    "etl/manifest.py",
    "etl/providers/base.py",
    "etl/providers/road_graph.py",
    "etl/eu_routing.py",
    "etl/data_packs.py",
    "frontend/src/features/scenarios/scenario-workspace.js",
    "frontend/src/features/routing/route-planner.js",
    "frontend/src/features/routing/risk-segments.js",
    "frontend/src/features/map/road-map.js",
    "frontend/src/features/map/map-route-config.js",
    "contracts/graph-snapshot-v0.md",
    "contracts/graph-loader-v0.md",
    "contracts/route-result-v2.md",
    "contracts/risk-overlay-v1.md",
    "contracts/scenario-routing-v1.md",
    "contracts/scenario-overlay-v1.md",
    "contracts/scenario-v1.md",
    "contracts/route-risk-diagnostics-v1.md",
    "contracts/openapi-v1.json",
    "data/sample/dev-mini/manifest.yaml",
    "data/sample/dev-mini/road_nodes.csv",
    "data/sample/dev-mini/road_edges.csv",
    "data/sample/dev-mini/expected-routes.json",
    "data/sample/osm-houston-downtown/manifest.yaml",
    "data/sample/osm-houston-downtown/road_nodes.csv",
    "data/sample/osm-houston-downtown/road_edges.csv",
    "data/sample/osm-houston-downtown/expected-route.json",
    "data/packs/eu-nl-de-be-2024/routing/graph.tar.gz",
    "data/packs/eu-nl-de-be-2024/routing/release.json",
    "data/packs/eu-nl-de-be-2024/routing/source.json",
    "data/packs/eu-nl-de-be-2024/routing/control-routes.json",
    "docs/benchmarks/cases/dev-mini.json",
    "scripts/benchmark_router.py",
    "scripts/materialize_eu_graph.py",
    "scripts/verify_week14_routing.py",
    "scripts/verify_router_freeze.py",
    "scripts/verify_week16_routing.py",
    "frontend/scripts/verify-week16-checkpoint.mjs",
    "pyproject.toml",
    "uv.lock",
    "frontend/package-lock.json",
    "Dockerfile.api",
    "compose.yml",
)


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def paths(root: Path) -> list[str]:
    # Include HEAD as well as the index: a staged deletion must not shrink capture.
    tracked = git(root, "ls-tree", "-r", "--name-only", "-z", "HEAD", "--", *SCOPES)
    tracked += git(root, "ls-files", "-z", "--", *SCOPES)
    added = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *SCOPES)
    result = sorted({p.decode("utf-8") for p in (tracked + added).split(b"\0") if p})
    if not result:
        raise ValueError("routing freeze scope is empty")
    return result


def entries(root: Path) -> dict:
    if git(root, "diff", "--cached", "--name-only", "HEAD", "--", *SCOPES):
        raise ValueError("staged changes in frozen scope; commit reviewed runtime before capture")
    result = {}
    for name in paths(root):
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
            raise ValueError(f"unsafe frozen path: {name}")
        if not path.is_file():
            raise ValueError(f"missing frozen file: {name}")
        try:
            expected = git(root, "rev-parse", f"HEAD:{name}").decode().strip()
        except subprocess.CalledProcessError as exc:
            raise ValueError(f"uncommitted frozen file: {name}") from exc
        working = git(root, "hash-object", f"--path={name}", "--", name).decode().strip()
        if working != expected:
            raise ValueError(f"modified frozen file: {name}")
        content = git(root, "cat-file", "blob", expected)
        result[name] = {
            "git_blob": expected,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    return result


def fingerprint(files: dict) -> str:
    return hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def capture(root: Path, accepted_main: str, pending: list[dict]) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", accepted_main):
        raise ValueError("accepted main must be a full Git SHA")
    files = entries(root)
    return {
        "format": "router-component-freeze-v1",
        "status": "component-candidate",
        "source_commit": git(root, "rev-parse", "HEAD").decode().strip(),
        "source_tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
        "accepted_main": accepted_main,
        "pending_integrations": pending,
        "scopes": list(SCOPES),
        "files": files,
        "component_sha256": fingerprint(files),
    }


def verify(root: Path, snapshot: dict, *, require_integrated: bool = False) -> None:
    if (
        snapshot.get("format") != "router-component-freeze-v1"
        or snapshot.get("status") != "component-candidate"
    ):
        raise ValueError("unknown freeze format/status")
    if snapshot.get("scopes") != list(SCOPES):
        raise ValueError("freeze policy scope changed")
    for field in ("source_commit", "source_tree", "accepted_main"):
        if not isinstance(snapshot.get(field), str) or not re.fullmatch(
            r"[0-9a-f]{40}", snapshot[field]
        ):
            raise ValueError(f"invalid freeze {field}")
    pending = snapshot.get("pending_integrations")
    if (
        not isinstance(pending, list)
        or any(
            not isinstance(p, dict)
            or type(p.get("pr")) is not int
            or p["pr"] <= 0
            or not isinstance(p.get("head_sha"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", p["head_sha"])
            for p in pending
        )
        or len({p["pr"] for p in pending}) != len(pending)
    ):
        raise ValueError("invalid pending integration inventory")
    actual = entries(root)
    if actual != snapshot.get("files") or fingerprint(actual) != snapshot.get("component_sha256"):
        raise ValueError("routing component differs from candidate inventory")
    if require_integrated and snapshot.get("pending_integrations"):
        raise ValueError("candidate still has pending integrations; no final routing sign-off")


def pending_pr(value: str) -> dict:
    number, sep, sha = value.partition(":")
    if (
        not sep
        or not number.isdecimal()
        or int(number) <= 0
        or not re.fullmatch(r"[0-9a-f]{40}", sha)
    ):
        raise argparse.ArgumentTypeError("use PR_NUMBER:FULL_HEAD_SHA")
    return {"pr": int(number), "head_sha": sha}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--capture", type=Path)
    action.add_argument("--check", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--accepted-main")
    parser.add_argument("--pending-pr", type=pending_pr, action="append", default=[])
    parser.add_argument("--require-integrated", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    top = Path(git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
    if top != root:
        raise ValueError("freeze root must be the actual repository root")
    if args.capture:
        if not args.accepted_main:
            parser.error("--accepted-main required for capture")
        snapshot = capture(root, args.accepted_main, args.pending_pr)
        args.capture.parent.mkdir(parents=True, exist_ok=True)
        args.capture.write_text(
            json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
    else:
        snapshot = json.loads(args.check.read_text(encoding="utf-8"))
        verify(root, snapshot, require_integrated=args.require_integrated)
    print(
        f"Routing component: {len(snapshot['files'])} files; {snapshot['component_sha256']}; "
        f"pending={len(snapshot['pending_integrations'])}; integrity OK (not release approval)"
    )


if __name__ == "__main__":
    main()
