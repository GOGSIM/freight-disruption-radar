"""W13: reproducible native Dijkstra/A* timing and isolated process peak memory.

Not an API/ML profiler. Each algorithm gets a fresh sequential subprocess. Peak
memory includes Python, NumPy, snapshot, audit index, native graph and results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
ALGORITHMS = {"dijkstra": "shortest_path_to_any", "astar": "astar_path_to_any"}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def peak_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                )
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        result = Counters()
        result.cb = ctypes.sizeof(result)
        if not psapi.GetProcessMemoryInfo(
            kernel.GetCurrentProcess(), ctypes.byref(result), result.cb
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(result.PeakWorkingSetSize)
    if sys.platform not in ("linux", "darwin"):
        raise RuntimeError(f"Unsupported peak-memory platform: {sys.platform}")
    import resource

    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value * (1 if sys.platform == "darwin" else 1024))


def summaries(samples):
    if not samples or any(not math.isfinite(v) or v < 0 for v in samples):
        raise ValueError("timing samples must be nonempty, finite and nonnegative")
    return {
        "median_ms": statistics.median(samples),
        "p95_ms": sorted(samples)[math.ceil(0.95 * len(samples)) - 1],
    }


def signed_id(value):
    if not isinstance(value, str) or len(value) > 20:
        raise ValueError("case IDs must be canonical signed-int64 strings")
    parsed = int(value)
    if str(parsed) != value or not -(2**63) <= parsed < 2**63:
        raise ValueError("case ID is not canonical signed-int64")
    return parsed


def cases_for(spec, snapshot):
    if not isinstance(spec, dict):
        raise ValueError("case file must be an object")
    for key, actual in (("node_count", snapshot.node_count), ("edge_count", snapshot.edge_count)):
        if key in spec and spec[key] != actual:
            raise ValueError(f"case/snapshot {key} mismatch")
    for key, actual in (
        ("data_pack", snapshot.data_pack_id),
        ("graph_version", snapshot.graph_version),
        ("network_release_id", snapshot.network_release_id),
    ):
        if spec.get(key) != actual:
            raise ValueError(f"case/snapshot {key} mismatch")
    if "endpoints" in spec:  # Existing pinned W10 control-routes format.
        cases = [
            {
                "name": f"{r['origin']}->{r['destination']}",
                "source": spec["endpoints"][r["origin"]]["node_id"],
                "targets": spec["endpoints"][r["destination"]]["target_node_ids"],
                "expected_status": "ok",
                "expected_distance_m": r["distance_m"],
            }
            for r in spec["expected_distances_m"]
        ]
    else:
        cases = spec.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("require 1..100 benchmark cases")
    known = {n.node_id for n in snapshot.nodes}
    names = set()
    for c in cases:
        if not isinstance(c, dict):
            raise ValueError("case must be an object")
        if not isinstance(c.get("name"), str) or not c["name"] or c["name"] in names:
            raise ValueError("case names must be nonempty and unique")
        names.add(c["name"])
        if not isinstance(c.get("targets"), list) or not c["targets"]:
            raise ValueError("targets must be nonempty")
        if any(n not in known for n in [signed_id(c["source"]), *map(signed_id, c["targets"])]):
            raise ValueError("case contains unknown node")
        if c.get("expected_status") not in ("ok", "unreachable"):
            raise ValueError("case must declare expected_status")
        distance = c.get("expected_distance_m")
        if c["expected_status"] == "ok" and (
            type(distance) not in (int, float) or not math.isfinite(distance) or distance < 0
        ):
            raise ValueError("successful case must declare finite expected distance")
    return cases


def verify(route, edges, case):
    if type(route.get("expanded_nodes")) is not int or route["expanded_nodes"] < 1:
        raise ValueError("invalid native expanded-node count")
    if route["status"] != case["expected_status"]:
        raise ValueError("unexpected route status")
    if route["status"] == "unreachable":
        if (
            route["nodes"]
            or route["edges"]
            or any(route[k] is not None for k in ("distance_m", "weighted_risk", "max_edge_risk"))
        ):
            raise ValueError("unreachable path has invented data")
        return
    nodes, ids = route["nodes"], route["edges"]
    if (
        len(nodes) != len(ids) + 1
        or nodes[0] != signed_id(case["source"])
        or nodes[-1] not in {signed_id(t) for t in case["targets"]}
    ):
        raise ValueError("route endpoints/shape mismatch")
    chain = [edges[e] for e in ids]
    if any((e.from_node, e.to_node) != tuple(nodes[i : i + 2]) for i, e in enumerate(chain)):
        raise ValueError("route is not a directed edge chain")
    distance = math.fsum(e.distance_m for e in chain)
    if not math.isclose(distance, case["expected_distance_m"], rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError("route disagrees with expected optimum")
    if not math.isclose(distance, route["distance_m"], rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError("physical edge sum mismatch")
    # GraphSnapshot narrows base risks to float32. Audit the same native inputs.
    import struct

    risks = [struct.unpack("f", struct.pack("f", e.fixture_risk))[0] for e in chain]
    scale = max((e.distance_m for e in chain), default=0)
    weighted = (
        (
            math.fsum(e.distance_m / scale * risk for e, risk in zip(chain, risks, strict=True))
            / math.fsum(e.distance_m / scale for e in chain)
        )
        if scale
        else 0
    )
    if not math.isclose(weighted, route["weighted_risk"], abs_tol=1e-7) or not math.isclose(
        max(risks, default=0), route["max_edge_risk"], abs_tol=1e-7
    ):
        raise ValueError("native risk metrics mismatch")


def signature(route):
    return json.dumps(route, sort_keys=True, allow_nan=False, separators=(",", ":"))


def worker(args):
    import freight_router_py as native

    from backend.app.routing import _build_router_graph
    from etl.manifest import load_manifest
    from etl.providers.road_graph import load_road_graph_snapshot

    if Path(native.__file__).resolve().parent != args.native_dir.resolve():
        raise ValueError("wrong native module imported")
    if not isinstance(getattr(native, "build_metadata", None), dict):
        raise ValueError("fresh W13 native module with build_metadata required")
    build = dict(native.build_metadata)
    if not args.smoke and (
        build["configuration"] not in ("Release", "RelWithDebInfo", "MinSizeRel")
        or not build["ndebug"]
    ):
        raise ValueError("performance reports require a verified optimized native configuration")
    memory = {"after_imports_peak_bytes": peak_bytes()}
    manifest = load_manifest(args.manifest)
    files = {
        "manifest": args.manifest,
        "nodes": args.manifest.with_name("road_nodes.csv"),
        "edges": args.manifest.with_name("road_edges.csv"),
        "cases": args.cases,
    }
    if manifest.turn_state_file:
        files["turn_states"] = args.manifest.parent / manifest.turn_state_file
    inputs = {name: digest(path) for name, path in files.items()}
    started = time.perf_counter()
    snapshot = load_road_graph_snapshot(args.manifest)
    cases = cases_for(json.loads(args.cases.read_text(encoding="utf-8")), snapshot)
    memory["after_snapshot_peak_bytes"] = peak_bytes()
    graph = _build_router_graph(snapshot)
    load_ms = (time.perf_counter() - started) * 1000
    edges = {edge.edge_id: edge for edge in snapshot.edges}
    memory["loaded_with_audit_index_peak_bytes"] = peak_bytes()
    search = getattr(graph, ALGORITHMS[args.worker])
    results = []
    for case in cases:
        source, targets = signed_id(case["source"]), list(map(signed_id, case["targets"]))
        expected = search(source, targets)
        verify(expected, edges, case)
        expected_key = signature(expected)
        for _ in range(args.warmup):
            if signature(search(source, targets)) != expected_key:
                raise ValueError("warmup result changed on immutable input")
        samples = []
        for _ in range(args.iterations):
            start = time.perf_counter_ns()
            route = search(source, targets)
            elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
            verify(route, edges, case)  # All validation is outside the interval.
            if signature(route) != expected_key:
                raise ValueError("result/expanded count changed on immutable input")
            samples.append(elapsed_ms)
        results.append(
            {
                "name": case["name"],
                "status": expected["status"],
                "distance_m": expected["distance_m"],
                "expanded_nodes": expected["expanded_nodes"],
                "path_sha256": hashlib.sha256(expected_key.encode()).hexdigest(),
                "samples_ms": samples,
                **summaries(samples),
            }
        )
    memory["after_searches_peak_bytes"] = peak_bytes()
    memory["additional_high_water_bytes"] = max(
        0, memory["after_searches_peak_bytes"] - memory["loaded_with_audit_index_peak_bytes"]
    )
    if inputs != {name: digest(path) for name, path in files.items()}:
        raise ValueError("benchmark inputs changed during the worker")
    return {
        "algorithm": args.worker,
        "pid": os.getpid(),
        "worker_id": uuid4().hex,
        "build": build,
        "binary_sha256": digest(native.__file__),
        "input_sha256": inputs,
        "load_and_build_ms": load_ms,
        "data_pack": snapshot.data_pack_id,
        "graph_version": snapshot.graph_version,
        "network_release_id": snapshot.network_release_id,
        "nodes": snapshot.node_count,
        "edges": snapshot.edge_count,
        "memory": memory,
        "cases": results,
    }


def source_revision():
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if Path(top).resolve() != ROOT.resolve():
            return None, None  # An extracted tree inside another repo has no revision.
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=no"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout
        )
        return revision, dirty
    except (OSError, subprocess.SubprocessError):
        return None, None


def run(args):
    results = []
    order = list(ALGORITHMS)
    if args.order == "astar-first":
        order.reverse()
    for algorithm in order:
        command = [
            sys.executable,
            "-m",
            "scripts.benchmark_router",
            "--worker",
            algorithm,
            "--native-dir",
            str(args.native_dir.resolve()),
            "--manifest",
            str(args.manifest.resolve()),
            "--cases",
            str(args.cases.resolve()),
            "--iterations",
            str(args.iterations),
            "--warmup",
            str(args.warmup),
        ] + (["--smoke"] if args.smoke else [])
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(args.native_dir.resolve()), str(ROOT), env.get("PYTHONPATH", "")]
        )
        completed = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=args.timeout,
            check=True,
        )
        results.append(json.loads(completed.stdout))
    by_algorithm = {r["algorithm"]: r for r in results}
    before, after = by_algorithm["dijkstra"], by_algorithm["astar"]
    for key in (
        "binary_sha256",
        "input_sha256",
        "build",
        "data_pack",
        "graph_version",
        "network_release_id",
        "nodes",
        "edges",
    ):
        if before[key] != after[key]:
            raise ValueError(f"benchmark workers disagree on {key}")
    if before["worker_id"] == after["worker_id"]:
        raise ValueError("algorithms were not isolated")
    comparisons = []
    for a, b in zip(before["cases"], after["cases"], strict=True):
        if (
            a["name"] != b["name"]
            or a["status"] != b["status"]
            or (
                a["status"] == "ok"
                and not math.isclose(a["distance_m"], b["distance_m"], rel_tol=1e-9, abs_tol=1e-6)
            )
        ):
            raise ValueError("Dijkstra/A* optimum mismatch")
        comparisons.append(
            {
                "name": a["name"],
                "median_after_over_before": b["median_ms"] / a["median_ms"]
                if a["median_ms"]
                else None,
                "expanded_after_over_before": b["expanded_nodes"] / a["expanded_nodes"]
                if a["expanded_nodes"]
                else None,
            }
        )
    revision, dirty = source_revision()
    return {
        "format": "freight-router-performance-v1",
        "code_revision": revision,
        "tracked_changes_at_measurement": dirty,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "purpose": "smoke" if args.smoke else "performance",
        "before": "dijkstra",
        "after": "astar",
        "execution_order": order,
        "iterations": args.iterations,
        "warmup": args.warmup,
        "timing_scope": "pybind call + native search + result conversion; validation/IO excluded",
        "memory_scope": (
            "isolated per-algorithm process peak; Python/NumPy/snapshot/audit/native/results "
            "included; high-water delta is not live allocation"
        ),
        "memory_metric": "PeakWorkingSetSize" if sys.platform == "win32" else "ru_maxrss_bytes",
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "manifest_sha256": digest(args.manifest),
        "cases_sha256": digest(args.cases),
        "driver_sha256": digest(__file__),
        "workers": results,
        "comparisons": comparisons,
        "peak_memory_after_over_before": (
            after["memory"]["after_searches_peak_bytes"]
            / before["memory"]["after_searches_peak_bytes"]
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--native-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--iterations", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument(
        "--order", choices=("dijkstra-first", "astar-first"), default="dijkstra-first"
    )
    parser.add_argument("--worker", choices=ALGORITHMS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.worker and args.output is None:
        parser.error("--output required for parent benchmark")
    if (
        not 1 <= args.iterations <= 1000
        or not 0 <= args.warmup <= 100
        or not 1 <= args.timeout <= 3600
    ):
        parser.error("excessive or invalid iterations/warmup/timeout")
    try:
        report = worker(args) if args.worker else run(args)
        text = json.dumps(report, indent=2, allow_nan=False) + "\n"
        if args.worker:
            print(text)
        elif args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
            print(f"Wrote {args.output}")
        else:
            parser.error("--output required for parent benchmark")
    except (
        ValueError,
        OSError,
        ImportError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"benchmark failed: {exc}", file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            print(exc.stderr, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
