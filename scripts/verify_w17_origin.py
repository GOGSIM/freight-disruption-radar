"""Isolated W17 origin checks; no production policy activation or peer approval.

Run phases individually. A failed/blocked phase is never converted to success.
The separate `live` phase enables Photon and requires explicit candidate choices.
`interactive` leaves an explicitly selected provider mode running for manual use.
No plan/report/JSON examples are written; evidence inputs come from pinned Git blobs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from scripts.w17_origin_checks import (
    HttpClient,
    expect,
    expect_gateway,
    identity_headers,
    require,
    verify_address_pair,
    verify_boundaries,
    verify_historical_results,
    verify_ml_rejections,
    verify_pairs,
    verify_scenarios,
)

ROOT = Path(__file__).resolve().parents[1]
P1_REF = "3d466c8fdcda11a144fdc93408a15791e6369d76"
P1_DIR = "docs/planning/week-17-participant-1-part1"
OWNER_LABEL = "io.freight-radar.w17-origin"
FILES = (
    "README.md",
    "address-inputs.json",
    "endpoint-policies.test.json",
    "resolve-cases.json",
    "measurements.json",
    "coverage.geojson",
    "source-blobs.json",
    "verify.py",
    "test_verify.py",
)
PHASES = ("unit", "config", "wire", "native", "houston", "live", "interactive", "degraded", "stop")
LIVE_CASES = ("hou-1", "hou-ymca-cathedral", "eu-1", "eu-2")


def address_evidence(evidence, selected=None, *, recorded=False):
    """Keep the independent v2 address matrix separate from unchanged P1 measurements."""
    fixture = json.loads(
        (ROOT / "backend/tests/fixtures/geocoding/w17-address-smoke-v2.json").read_text(
            encoding="utf-8"
        )
    )
    require(fixture["positive_cases"] == list(LIVE_CASES), "Address matrix identity changed")
    selected = list(LIVE_CASES) if selected is None else list(selected)
    require(selected and len(selected) == len(set(selected)), "Empty/duplicate address selection")
    allowed = {*LIVE_CASES, "hou-2-d4-unreachable"} if recorded else set(LIVE_CASES)
    require(set(selected) <= allowed, "Unknown address case")
    points = {p["id"]: p for p in fixture["points"]}
    cases = {c["id"]: c for c in fixture["cases"]}
    result = {
        "address-inputs.json": {"points": fixture["points"], "pairs": []},
        "resolve-cases.json": [],
        "endpoint-policies.test.json": evidence["endpoint-policies.test.json"],
    }
    for key in selected:
        case = cases[key]
        request = deepcopy(case["identity"])
        for side in ("origin", "destination"):
            request[side] = {k: points[case[side]]["recorded_candidate"][k] for k in ("lat", "lon")}
        result["address-inputs.json"]["pairs"].append(case)
        result["resolve-cases.json"].append({**case, "resolve_request": request})
    return result


def recorded_address_pairs(client, evidence):
    matrix = address_evidence(evidence, [*LIVE_CASES, "hou-2-d4-unreachable"], recorded=True)
    results = []
    for case in matrix["resolve-cases.json"]:
        request = case["resolve_request"]
        policy = next(
            p
            for p in matrix["endpoint-policies.test.json"]
            if p["data_pack"] == request["data_pack"]
        )
        outcome = verify_address_pair(
            client,
            request,
            policy,
            forward_status=case["forward_status"],
            reverse_status=case["reverse_status"],
        )
        outcome.update(
            pair=case["id"],
            evidence="recorded D4 candidates / current HTTP-native; no public search",
            matrix="w17-address-smoke-v2",
        )
        print(json.dumps(outcome), flush=True)
        results.append(outcome)
    require(len(results) == 5, "Recorded address matrix incomplete")
    return results


def houston_phase(compose, evidence):
    compose.guard(starting=True)
    compose("up", "-d", "--no-build", timeout=240)
    client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
    expect(wait_http(client, "/health/ready", alive=compose.assert_api_running), 200)
    recorded_address_pairs(client, evidence)


def timed_candidate(prompt, deadline):
    """Bound operator input as well as HTTP; no endless live-provider session."""
    answer = queue.Queue()

    def read():
        try:
            answer.put(input(prompt))
        except (EOFError, KeyboardInterrupt):
            answer.put(None)

    threading.Thread(target=read, daemon=True).start()
    try:
        selected = answer.get(timeout=max(0, deadline - time.monotonic()))
    except queue.Empty as exc:
        raise RuntimeError("Live candidate selection exceeded 10-minute timebox") from exc
    require(selected is not None, "Candidate selection cancelled")
    return selected


def clean_environment():
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(
            (
                "DATABASE_",
                "ALEMBIC_",
                "POSTGRES_",
                "PG",
                "RISK_",
                "MODEL_",
                "ROUTING_",
                "SCENARIO_",
                "GEOCODING_",
                "VITE_",
                "COMPOSE_",
            )
        ) or key in {
            "APP_ENV",
            "PYTHONPATH",
            "PYTEST_ADDOPTS",
            "PYTEST_PLUGINS",
            "API_PORT",
            "FRONTEND_PORT",
            "API_ORIGIN",
            "FRONTEND_ORIGIN",
        }:
            env.pop(key, None)
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8")
    return env


def run(command, *, env=None, data=None, timeout=300, show=False, check=True):
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=env or clean_environment(),
            input=data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Timed out: {command[0]} ({timeout}s)") from None
    if show:
        print("\n".join(result.stdout.splitlines()[-24:]), flush=True)
    if check and result.returncode:
        # Arbitrary container/process stderr can contain URLs or credentials. Do
        # not dump it into CI; a caller can inspect its own project deliberately.
        raise RuntimeError(f"Command failed: {command[0]} (exit {result.returncode})")
    return result


def git_bytes(spec):
    result = subprocess.run(["git", "show", spec], cwd=ROOT, capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError("Pinned evidence unavailable; fetch PR #69 before running this phase")
    return result.stdout


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def load_evidence(ref):
    require(
        not (ROOT / ".env").exists(),
        "Use a clean checkout without a personal .env for rehearsal phases",
    )
    if not re.fullmatch(r"[0-9a-f]{40}", ref):
        raise ValueError("Evidence ref must be a full commit SHA")
    raw = {name: git_bytes(f"{ref}:{P1_DIR}/{name}") for name in FILES}
    values = {name: json.loads(value) for name, value in raw.items() if name.endswith(".json")}
    from backend.app.endpoint_policy import load_policies
    from backend.app.geocoding_schemas import ResolveRequest

    policies = load_policies(raw["endpoint-policies.test.json"].decode("utf-8"))
    for case in values["resolve-cases.json"]:
        request = ResolveRequest.model_validate(case["resolve_request"])
        policy = policies[request.data_pack]
        require(
            identity_headers(request.model_dump()) == case["optional_route_headers"],
            "Evidence route headers differ from resolver identity",
        )
        require(policy.version == request.endpoint_policy_version, "Evidence policy mismatch")
    drift, endings, working_drift = [], [], []
    for path, expected in values["source-blobs.json"].items():
        current = git_bytes("HEAD:" + path)
        if git_blob(current) != expected:
            drift.append(path)
        working = (ROOT / path).read_bytes()
        if git_blob(working) != git_blob(current) and working.replace(b"\r\n", b"\n") == current:
            endings.append(path)
        elif git_blob(working) != git_blob(current):
            working_drift.append(path)
    # Graph/source changes invalidate the prepared numeric/connectivity expectations.
    require(
        not any(
            p.startswith(("data/", "etl/providers/road_graph.py")) for p in drift + working_drift
        ),
        "Pinned graph/source inputs changed; review evidence before runtime tests",
    )
    print(
        json.dumps(
            {
                "p1_head": ref,
                "git_source_drift": drift,
                "working_source_drift": working_drift,
                "CRLF_only": endings,
                "policy": "test-only; participant 2 acceptance pending",
            }
        )
    )
    return raw, values


def historical_evidence(raw, values):
    """Reconstruct exact canonical blobs, not a rehashed version of today's code."""
    with tempfile.TemporaryDirectory(prefix="w17-p1-") as folder:
        base = Path(folder)
        for path, sha in values["source-blobs.json"].items():
            # PR69's source index pins blobs directly. A fresh clone need not
            # contain the author's otherwise-unpublished baseline commit.
            content = git_bytes(sha)
            require(git_blob(content) == sha, "Pinned baseline blob identity changed")
            destination = base / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        evidence = base / "evidence"
        evidence.mkdir()
        for name, content in raw.items():
            (evidence / name).write_bytes(content)
        run(
            [sys.executable, str(evidence / "verify.py"), "--repo", str(base), "--check"],
            timeout=180,
        )
        result = run(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                str(evidence),
                "-p",
                "test_verify.py",
                "-v",
            ],
            timeout=60,
        )
        require(
            "Ran 6 tests" in result.stderr and "OK" in result.stderr,
            "Historical verifier regressions did not all execute",
        )
    print("Historical canonical evidence and 6 verifier regressions passed (offline only)")


class Compose:
    def __init__(self, args, policies, *, wire=False):
        self.args, self.wire = args, wire
        self.owned = False
        self.project = args.project + ("-wire" if wire else "")
        self.env = clean_environment()
        self.env.update(
            API_PORT=str(args.api_port),
            FRONTEND_PORT=str(args.frontend_port),
            POSTGRES_PORT=str(args.postgres_port),
            VITE_API_URL="/api/v1",
            ROUTING_ENDPOINT_POLICIES_JSON=json.dumps(policies),
        )
        self.api_image, self.front_image = args.project + "-api", args.project + "-frontend"
        self.base = {
            "services": {
                "api": {"image": self.api_image, "labels": {OWNER_LABEL: "1"}},
                "bootstrap": {"image": self.api_image, "labels": {OWNER_LABEL: "1"}},
                "db": {"labels": {OWNER_LABEL: "1"}},
                "frontend": {"image": self.front_image, "labels": {OWNER_LABEL: "1"}},
            },
            "volumes": {"postgres_data": {"labels": {OWNER_LABEL: "1"}}},
        }
        if wire:
            self.base["services"]["api"].update(
                command=["python", "-m", "scripts.w17_gateway_fixture"],
                environment={"W17_WIRE_FIXTURE": "1", "ROUTING_EU_GRAPH_MANIFEST": ""},
            )
        self.extra = {}

    def __call__(self, *command, timeout=300, check=True, show=False):
        override = deepcopy(self.base)
        override["services"]["api"].setdefault("environment", {}).update(self.extra)
        return run(
            [
                "docker",
                "compose",
                "--env-file",
                str(ROOT / ".env.example"),
                "-p",
                self.project,
                "-f",
                str(ROOT / "compose.yml"),
                "-f",
                "-",
                *command,
            ],
            env=self.env,
            data=json.dumps(override),
            timeout=timeout,
            check=check,
            show=show,
        )

    def guard(self, *, starting=False):
        """Never reuse another project's containers/volume or an occupied host port."""
        ids = run(
            ["docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={self.project}"]
        ).stdout.split()
        for cid in ids:
            label = run(
                [
                    "docker",
                    "inspect",
                    "--format",
                    '{{index .Config.Labels "' + OWNER_LABEL + '"}}',
                    cid,
                ]
            ).stdout.strip()
            require(label == "1", "Existing project is not owned by this rehearsal")
        volume = run(["docker", "volume", "inspect", self.project + "_postgres_data"], check=False)
        if volume.returncode == 0:
            require(
                json.loads(volume.stdout)[0].get("Labels", {}).get(OWNER_LABEL) == "1",
                "Existing volume is not owned by this rehearsal",
            )
        else:
            require(
                "no such volume" in volume.stderr.lower(),
                "Unable to verify that the rehearsal volume is absent",
            )
        if starting and not ids:
            ports = (
                [self.args.frontend_port, self.args.api_port]
                if self.wire
                else [
                    self.args.frontend_port,
                    self.args.api_port,
                    self.args.postgres_port,
                ]
            )
            for port in ports:
                with socket.socket() as sock:
                    if os.name == "nt":
                        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    sock.bind(("127.0.0.1", port))
        self.owned = True

    def sql(self, expression):
        # Expression is always an internal, constant SQL string, never CLI input.
        code = (
            "import json; from backend.app import db; "
            "c=db.connect(); conn=c.__enter__(); "
            f"print(json.dumps(conn.execute({expression!r}).fetchall(),default=str)); "
            "c.__exit__(None,None,None)"
        )
        return json.loads(self("exec", "-T", "api", "python", "-c", code).stdout)

    def counts(self):
        return self.sql(
            "SELECT (SELECT count(*) FROM analytics.scenarios) AS scenarios, "
            "(SELECT count(*) FROM analytics.scenario_results) AS results, "
            "(SELECT count(*) FROM ml.prediction_batches) AS batches, "
            "(SELECT count(*) FROM ml.risk_predictions) AS predictions"
        )

    def assert_api_running(self):
        ids = self("ps", "--all", "-q", "api").stdout.split()
        require(ids, "Isolated API container was not created")
        for cid in ids:
            running = run(
                ["docker", "inspect", "--format", "{{.State.Running}}", cid]
            ).stdout.strip()
            require(running == "true", "Isolated API process exited; inspect its startup logs")


def wait_http(client, path="/health/live", status=200, seconds=180, alive=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if alive is not None:
            alive()
        try:
            response = client(path, timeout=5)
            if response.status == status:
                return response
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError(f"HTTP wait timed out ({path}, expected {status})")


def interactive_phase(compose, policies):
    """Leave an owned test site running; startup never probes the public provider."""
    require(bool(policies), "Interactive site requires explicit test policies")
    compose.guard(starting=True)
    provider = compose.args.geocoding_provider or "off"
    compose.extra["GEOCODING_PROVIDER"] = provider
    startup_complete = False
    try:
        compose("up", "-d", "--no-build", timeout=240)
        client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
        expect(wait_http(client, "/health/ready", alive=compose.assert_api_running), 200)
        observations = []
        for policy in policies:
            pack = policy["data_pack"]
            body = expect(client(f"/api/v1/data-packs/{pack}/capabilities"), 200)
            graph = body.get("graph") or {}
            require(
                graph.get("graph_version") == policy["graph_version"]
                and graph.get("network_release_id") == policy["network_release_id"]
                and (body.get("endpoint_policy") or {}).get("version") == policy["version"],
                "Interactive site does not match the explicit test policy/graph",
            )
            geocoding = body["capabilities"]["geocoding"]
            if pack != "dev-mini":
                expected = "photon" if provider == "photon" else None
                require(geocoding["provider"] == expected, "Interactive provider mode not applied")
                if provider == "off":
                    require(
                        geocoding["state"] == "unavailable"
                        and any(
                            r["code"] == "geocoder_not_configured" for r in geocoding["reasons"]
                        ),
                        "Disabled provider mode was not observed",
                    )
            observations.append({"data_pack": pack, "geocoding": geocoding})
        print(json.dumps({
            "mode": "interactive",
            "origin": client.origin,
            "geocoding_provider": provider,
            "public_search_performed": False,
            "policy_scope": "explicit isolated test only; not production activation",
            "capabilities": observations,
            "shutdown": f"--phase stop --project {compose.args.project} "
            f"--frontend-port {compose.args.frontend_port} --api-port {compose.args.api_port} "
            f"--postgres-port {compose.args.postgres_port}",
        }), flush=True)
        startup_complete = True
    finally:
        # Interrupts and malformed responses also leave startup unsuccessful.
        if not startup_complete and provider == "photon":
            compose.extra["GEOCODING_PROVIDER"] = "off"
            compose("up", "-d", "--no-deps", "--force-recreate", "api", timeout=120, check=False)


def config_phase(compose):
    compose.guard()
    compose("build", "api", "frontend", timeout=2400, show=True)
    compose("run", "--rm", "--no-deps", "frontend", "nginx", "-t")
    tag = compose.args.project + "-node24"
    run(
        ["docker", "build", "--target", "build", "-f", "Dockerfile.frontend", "-t", tag, "."],
        timeout=600,
    )
    frontend_checks(tag)


def frontend_checks(tag):
    failures = []
    for command in ("test", "lint", "typecheck"):
        result = run(
            ["docker", "run", "--rm", tag, "npm", "run", command],
            timeout=180,
            show=True,
            check=False,
        )
        if result.returncode:
            failures.append("frontend default-relative " + command)
    # Distinguish an existing absolute-only test fixture from runtime regressions.
    absolute_tests = run(
        [
            "docker",
            "run",
            "--rm",
            "-e",
            "VITE_API_URL=http://127.0.0.1:18003/api/v1",
            tag,
            "npm",
            "test",
        ],
        timeout=180,
        show=True,
        check=False,
    )
    if absolute_tests.returncode:
        failures.append("frontend absolute-dev unit suite")
    check_configs = r"""
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const expected = process.env.W17_EXPECTED_API_BASE;
for (const name of ['map','scenario-workspace','exposure','mvp','data-packs','international']) {
  const c = JSON.parse(await readFile(`dist/${name}-config.json`, 'utf8'));
  assert.equal(c.apiUrl, expected, name);
  for (const k of ['roadsUrl','routeUrl','hazardsUrl','hazardDetailUrl'])
    if (c[k]) {
      assert(c[k].startsWith(expected + '/'), `${name}.${k}`);
      const path = new URL(c[k], 'http://fixture.example').pathname;
      assert(!path.includes('//') && !path.includes('/api/v1/api/v1'), `${name}.${k}`);
    }
}
const c = JSON.parse(await readFile('dist/impacts-config.json','utf8'));
assert.equal(c.url, expected + '/impacts');
const moduleUrl = pathToFileURL(process.cwd()+'/dist/scenario-workspace.js');
const {createScenarioWorkspace} = await import(moduleUrl);
createScenarioWorkspace({apiUrl:expected,
  fetcher:()=>{throw Error('unexpected network')}}).dispose();
"""
    for label, base, expected in (
        ("unset build default", None, "/api/v1"),
        ("relative", "/api/v1", "/api/v1"),
        ("relative trailing slash", "/api/v1/", "/api/v1"),
        ("absolute", "http://127.0.0.1:18003/api/v1", "http://127.0.0.1:18003/api/v1"),
        (
            "absolute trailing slash",
            "http://127.0.0.1:18003/api/v1/",
            "http://127.0.0.1:18003/api/v1",
        ),
    ):
        script = "import {execFileSync} from 'node:child_process'; " + (
            ("delete process.env.VITE_API_URL;\n" if base is None else "")
            + "execFileSync('npm',['run','build'],{stdio:'pipe'});\n"
            + check_configs
        )
        result = run(
            [
                "docker",
                "run",
                "--rm",
                "-e",
                "VITE_API_URL=" + (base or ""),
                "-e",
                "W17_EXPECTED_API_BASE=" + expected,
                tag,
                "node",
                "--input-type=module",
                "-e",
                script,
            ],
            check=False,
        )
        if result.returncode:
            failures.append("frontend consumer/config contract: " + label)
    for label, base in (
        ("unsupported scheme", "javascript:invalid"),
        ("explicit empty", ""),
        ("protocol-relative", "//fixture.example/api/v1"),
        ("credentials/query/fragment", "http://fixture:fixture@localhost:18003/api/v1?x=1#x"),
    ):
        bad = run(
            ["docker", "run", "--rm", "-e", "VITE_API_URL=" + base, tag, "npm", "run", "build"],
            check=False,
        )
        if bad.returncode == 0:
            failures.append("frontend build accepts invalid API base: " + label)
    require(not failures, "; ".join(failures))


def wire_phase(compose):
    compose.guard(starting=True)
    client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
    compose("stop", "api")
    compose("up", "-d", "--no-deps", "frontend")
    wait_http(client, "/", seconds=30)
    expect_gateway(client("/api/v1"))
    compose("up", "-d", "--no-deps", "api")
    wait_http(client, alive=compose.assert_api_running)
    from urllib.parse import quote

    canary = "W17PrivateCanary Schifferstraße 30 & + # /"
    query = urlencode({"q": canary, "data_pack": "eu-nl-de-be-2024", "lang": "de"})
    path = "/api/v1/geocoding/search?" + query
    headers = {
        "X-Request-ID": "wire-id",
        "If-Routing-Graph-Version": "wire-graph",
        "If-Routing-Network-Release": "2026110803",
        "If-Endpoint-Policy-Version": "wire-policy",
        "X-Forwarded-For": "untrusted",
        "X-Forwarded-Proto": "https",
        "Forwarded": "for=untrusted",
    }
    for status in (200, 403, 404, 409, 422, 429, 502, 503, 504):
        response = client(
            path, {"text": canary}, headers={**headers, "X-W17-Fixture-Status": str(status)}
        )
        body = expect(response, status, request_id="wire-id")
        details = body if status < 400 else body["error"]["details"]
        require(details["target"] == path and details["method"] == "POST", "URI/method changed")
        require(json.loads(details["body"]) == {"text": canary}, "UTF-8 JSON body changed")
        for name, value in headers.items():
            if name.lower().startswith("if-"):
                require(details["headers"][name.lower()] == value, "Identity precondition was lost")
        require(
            details["headers"]["host"] == f"127.0.0.1:{compose.args.frontend_port}",
            "Host port lost",
        )
        require(details["headers"]["origin"] == client.origin, "Browser Origin changed")
        require(
            details["headers"]["x-forwarded-proto"] == "http"
            and details["headers"]["x-forwarded-for"] != "untrusted"
            and "forwarded" not in details["headers"],
            "Untrusted forwarded headers survived",
        )
        require(response.headers["cache-control"] == "no-store", "API response became cacheable")
        require(
            response.headers["retry-after"] == "3" and response.headers["x-scenario-result-id"],
            "Retry/result headers were lost",
        )
    redirected = client(path.replace("/search?", "/search/?"))
    require(
        redirected.status == 307 and redirected.headers["location"] == path, "Redirect URI changed"
    )
    response = client(path, headers={"Origin": "https://foreign.example"})
    require(
        response.body["headers"]["origin"] == "https://foreign.example", "Foreign Origin rewritten"
    )
    response = client(path, headers={"X-Request-ID": "invalid id"})
    expect(response, 200)
    require(response.headers["x-request-id"] != "invalid id", "Invalid request ID survived")
    for health in ("/health/live", "/health/ready", "/api/v1", "/api/v1/"):
        response = client(health)
        require(expect(response, 200)["target"] == health, "API/health prefix changed")
    timed = client(path, headers={"X-W17-Fixture-Delay": "42"})
    require(
        expect(timed, 504)["error"]["code"] == "gateway_timeout", "Gateway timeout misclassified"
    )
    # Actual FastAPI/geocoder deadline and Retry-After mapping through nginx,
    # with a test-only MockTransport (no public Photon calls).
    compose.base["services"]["api"]["command"] = [
        "uvicorn",
        "scripts.w17_geocoder_fixture:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--no-proxy-headers",
    ]
    compose("up", "-d", "--no-deps", "--force-recreate", "api")
    wait_http(client, alive=compose.assert_api_running)
    started = time.monotonic()
    timed = client("/api/v1/geocoding/search?data_pack=osm-houston-downtown&q=W17-timeout-canary")
    require(
        expect(timed, 503)["error"]["details"]["reason_code"] == "geocoder_timeout"
        and 4 <= time.monotonic() - started < 15,
        "Geocoder deadline was replaced by gateway timeout",
    )
    time.sleep(1.05)
    limited = client(
        "/api/v1/geocoding/search?data_pack=osm-houston-downtown&q=W17-rate-limit-canary"
    )
    expect(limited, 429)
    require(limited.headers["retry-after"] == "3", "Geocoder Retry-After lost through nginx")
    compose("stop", "api")
    unavailable = client(path)
    expect_gateway(unavailable)
    require(client("/").status == 200, "Frontend liveness depends on API")
    require(client("/not-a-page").status == 404, "Static 404 became a SPA success")
    logs = compose("logs", "--no-color", "frontend").stdout
    require(
        all(
            token not in logs
            for token in (
                "W17PrivateCanary",
                quote(canary),
                query,
                "W17-timeout-canary",
                "W17-rate-limit-canary",
            )
        ),
        "Address leaked into nginx access/error logs",
    )
    require(
        '"path":"/api/v1/geocoding/search"' in logs and '"request_id":"wire-id"' in logs,
        "Safe access diagnostics missing",
    )
    compose("stop", "frontend")
    print("WIRE passed: real nginx + explicit fixture upstream; not native/DB/live evidence")


def native_phase(compose, evidence):
    compose.guard(starting=True)
    compose("up", "-d", "--no-build", timeout=240)
    client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
    expect(wait_http(client, "/health/ready", alive=compose.assert_api_running), 200)
    for pack in ("dev-mini", "osm-houston-downtown", "eu-nl-de-be-2024"):
        body = expect(client(f"/api/v1/data-packs/{pack}/capabilities"), 200)
        require(
            body["ready"] and body["endpoint_policy"]["version"] == "w17-p1-test-bbox-v1",
            "Explicit test policy or native graph missing",
        )
    routes = verify_pairs(client, evidence["resolve-cases.json"], evidence["measurements.json"])
    verify_boundaries(client, evidence["resolve-cases.json"], routes, counts=compose.counts)
    demo = next(p for p in evidence["endpoint-policies.test.json"] if p["data_pack"] == "dev-mini")
    saved = verify_scenarios(client, demo, counts=compose.counts)
    verify_ml_rejections(client, demo, counts=compose.counts)
    expect(client("/api/v1/data-packs/missing/capabilities"), 404)
    expect(client("/api/v1/geocoding/search?data_pack=osm-houston-downtown&q=public-address"), 503)
    env = {"API_ORIGIN": "http://frontend", "FRONTEND_ORIGIN": "http://frontend"}
    compose(
        "exec",
        "-T",
        *[item for k, v in env.items() for item in ("-e", k + "=" + v)],
        "api",
        "python",
        "-m",
        "scripts.verify_compose_mvp",
        timeout=180,
    )
    # The running API keeps the full EU graph. Isolated Demo/DB TestClient apps
    # must not reload it per test; the EU regression supplies its own manifest.
    for files in (
        ["backend/tests/test_scenarios_e2e.py", "backend/tests/test_week12_scenario_ml_e2e.py"],
        ["backend/tests/test_week8_db_native_e2e.py"],
        [
            "backend/tests/test_w17_origin_native.py",
            "backend/tests/test_w17_native_flow.py",
            "backend/tests/test_week10_eu_routing.py",
            "backend/tests/test_w17_bootstrap_db.py",
        ],
    ):
        bounded_pytest = (
            "import subprocess,sys; "
            "raise SystemExit(subprocess.run([sys.executable,'-m','pytest',*sys.argv[1:]],"
            "timeout=180).returncode)"
        )
        result = compose(
            "exec",
            "-T",
            "-e",
            "WEEK8_DISPOSABLE_TEST_DB=1",
            "-e", "ROUTING_EU_GRAPH_MANIFEST=",
            "-e", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
            "api",
            "python",
            "-c",
            bounded_pytest,
            *files,
            "-q",
            "-rs",
            timeout=210,
            show=True,
        )
        require("skipped" not in result.stdout, "Required DB/native tests were skipped")
    database_regressions(compose)
    compose("exec", "-T", "api", "python", "-m", "scripts.verify_week16_db", timeout=90, show=True)
    print(
        json.dumps({"evidence": "real HTTP/frontend-origin/native/PostGIS", "saved_paths": saved})
    )


def database_regressions(compose):
    """Keep W14/MVP fixtures out of the bootstrapped application's pinned-ID data."""
    compose.guard()
    code = r"""
import os, subprocess, sys
from urllib.parse import urlsplit
import psycopg
from psycopg import sql
from backend.app.settings import sqlalchemy_database_url

name, marker = 'w17_origin_constraints', 'io.freight-radar.w17-origin=1'
source = os.environ['DATABASE_URL']
with psycopg.connect(source, autocommit=True, connect_timeout=5,
                     options='-c statement_timeout=10000') as admin:
    existing = admin.execute(
        "SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname=%s",
        (name,)).fetchone()
    if existing is None:
        admin.execute(sql.SQL('CREATE DATABASE {} TEMPLATE template0').format(sql.Identifier(name)))
        admin.execute(sql.SQL('COMMENT ON DATABASE {} IS {}').format(
            sql.Identifier(name), sql.Literal(marker)))
    elif existing[0] != marker:
        raise RuntimeError('Constraint database is not owned by this rehearsal')
target = urlsplit(source)._replace(path='/' + name).geturl()
env = {**os.environ, 'DATABASE_URL': target,
       'ALEMBIC_DATABASE_URL': sqlalchemy_database_url(target),
       'WEEK14_DATABASE_URL': target, 'WEEK14_DISPOSABLE_DB': '1'}
subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'],
               env=env, timeout=60, check=True)
raise SystemExit(subprocess.run([sys.executable, '-m', 'pytest',
    'database/tests/week14/test_integrity.py', 'backend/tests/test_mvp_db.py', '-q', '-rs'],
    env=env, timeout=180).returncode)
"""
    result = compose("exec", "-T", "api", "python", "-c", code, timeout=270, show=True)
    require("skipped" not in result.stdout, "Required isolated DB regressions were skipped")


def run_live_pairs(client, evidence, *, choose=input, pause=time.sleep, deadline=None):
    """Fresh worker + unique queries; complete each pair before searching another.

    The caller recreates a dedicated API worker with an empty cache. A point is
    searched once, then explicitly selected and reused only within this session.
    No retry, alternative candidate after a route failure, or provider fallback.
    """
    chosen, observations, results, queries = {}, {}, [], set()
    catalog = evidence["address-inputs.json"]
    points = {point["id"]: point for point in catalog["points"]}
    cases = [c for c in evidence["resolve-cases.json"] if c["id"] != "hou-zero"]
    require(cases, "Empty positive address matrix")
    require(len({c["id"] for c in cases}) == len(cases), "Duplicate live cases")
    max_searches = min(8, 2 * len(cases))
    deadline = time.monotonic() + 600 if deadline is None else deadline
    transport = client

    def client(*args, **kwargs):
        remaining = deadline - time.monotonic()
        require(remaining > 0, "Live phase exceeded 10-minute timebox")
        return transport(*args, **kwargs, timeout=min(50, remaining))

    for case in cases:
        pair = next(p for p in catalog["pairs"] if p["id"] == case["id"])
        for side in ("origin", "destination"):
            point = points[pair[side]]
            if point["id"] in chosen:
                continue
            require(time.monotonic() < deadline, "Live phase exceeded 10-minute timebox")
            key = (point["pack"], " ".join(point["address"].split()).casefold())
            require(
                key not in queries and len(queries) < max_searches,
                "Duplicate query/search budget exceeded",
            )
            queries.add(key)
            query = urlencode({"data_pack": point["pack"], "q": point["address"], "limit": 5})
            candidates = expect(client("/api/v1/geocoding/search?" + query), 200)["candidates"]
            require(candidates, "Photon returned no candidates; no fixture fallback")
            observed_at = datetime.now(UTC).isoformat()
            print(
                json.dumps(
                    {
                        "point": point["id"],
                        "query": point["address"],
                        "observed_at": observed_at,
                        "candidates": candidates,
                        "provenance": "fresh dedicated worker / unique query",
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            selected = choose("Enter the explicitly selected candidate ID: ").strip()
            require(time.monotonic() < deadline, "Live candidate selection exceeded timebox")
            require(
                any(c["id"] == selected for c in candidates),
                "Candidate was not explicitly selected",
            )
            candidate = next(c for c in candidates if c["id"] == selected)
            require(
                candidate["source"]["provider"] == "photon"
                and not candidate["synthetic"]
                and candidate["coverage"] == "inside",
                "Expected real in-coverage Photon candidate",
            )
            chosen[point["id"]] = candidate
            observations[point["id"]] = observed_at
            print(
                json.dumps(
                    {"selected_point": point["id"], "selected_candidate": candidate},
                    ensure_ascii=False,
                ),
                flush=True,
            )
            pause(1.05)
        request = deepcopy(case["resolve_request"])
        for side in ("origin", "destination"):
            request[side] = {k: chosen[pair[side]][k] for k in ("lat", "lon")}
        policy = next(
            p
            for p in evidence["endpoint-policies.test.json"]
            if p["data_pack"] == request["data_pack"]
        )
        outcome = verify_address_pair(
            client, request, policy, forward_status=200, reverse_status=None
        )
        outcome.update(
            pair=case["id"],
            matrix="w17-address-smoke-v2",
            evidence="live Photon/native; original selected coordinates",
            selected_ids={side: chosen[pair[side]]["id"] for side in ("origin", "destination")},
            provider_evidence={
                side: {
                    "candidate": chosen[pair[side]],
                    "source": chosen[pair[side]]["source"],
                    "observed_at": observations[pair[side]],
                }
                for side in ("origin", "destination")
            },
            resolved_at=datetime.now(UTC).isoformat(),
        )
        results.append(outcome)
        print(json.dumps(outcome, ensure_ascii=False), flush=True)
    require(len(results) == len(cases), "Incomplete live positive matrix")
    return results


def live_phase(compose, evidence):
    require(sys.stdin.isatty(), "Live phase needs an operator to choose each Photon candidate")
    matrix = address_evidence(evidence, compose.args.live_case)
    compose.guard()
    compose.extra["GEOCODING_PROVIDER"] = "photon"
    client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
    try:
        compose("up", "-d", "--no-deps", "--force-recreate", "api", timeout=120)
        wait_http(client, alive=compose.assert_api_running)
        deadline = time.monotonic() + 600
        results = run_live_pairs(
            client,
            matrix,
            choose=lambda prompt: timed_candidate(prompt, deadline),
            deadline=deadline,
        )
        require(
            bool(results)
            and all(
                row["resolve_status"] == 200 and row.get("forward_status") == 200 for row in results
            ),
            "Some Photon candidates were rejected/unreachable; inspect per-pair outcomes",
        )
    finally:
        compose.extra.clear()
        compose.extra["GEOCODING_PROVIDER"] = "off"
        compose("up", "-d", "--no-deps", "--force-recreate", "api", timeout=120)
        expect(wait_http(client, "/health/ready", alive=compose.assert_api_running), 200)


def degraded_phase(compose):
    compose.guard()
    client = HttpClient(f"http://127.0.0.1:{compose.args.frontend_port}")
    demo = next(
        p
        for p in json.loads(compose.env["ROUTING_ENDPOINT_POLICIES_JSON"])
        if p["data_pack"] == "dev-mini"
    )
    paths = verify_scenarios(client, demo, counts=compose.counts)
    captured = {path: expect(client(path), 200) for path in paths}
    original_counts = compose.counts()
    variants = (
        {"DATABASE_URL": ""},
        {"RISK_ARTIFACT_DIR": "/tmp/w17-missing-artifact"},
        {"PYTHONPATH": "/tmp/w17-without-native"},
        {"SCENARIO_WRITE_ENABLED": "0"},
    )
    try:
        for variant in variants:
            compose.extra = variant
            compose("up", "-d", "--no-deps", "--force-recreate", "api", timeout=120)
            expect(wait_http(client, alive=compose.assert_api_running), 200)
            if "SCENARIO_WRITE_ENABLED" in variant:
                expect(
                    client(
                        "/api/v1/scenarios/resolve-edges",
                        {
                            "data_pack": "dev-mini",
                            "graph_version": "dev-mini-v1",
                            "edge_ids": ["103"],
                        },
                    ),
                    503,
                )
            else:
                expect(client("/health/ready"), 503)
            body = expect(client("/api/v1/data-packs/dev-mini/capabilities"), 200)
            if "DATABASE_URL" in variant:
                require(
                    body["capabilities"]["analytics"]["state"] != "ready", "DB readiness fabricated"
                )
            if "RISK_ARTIFACT_DIR" in variant:
                require(
                    body["capabilities"]["ml"]["state"] == "unavailable", "Missing model hidden"
                )
            if "PYTHONPATH" in variant:
                require(not body["ready"], "Missing native hidden")
            if "RISK_ARTIFACT_DIR" in variant or "PYTHONPATH" in variant:
                verify_historical_results(client, captured, counts=compose.counts)
            else:
                for path in captured:
                    expect(client(path), 503)
            require(client("/").status == 200, "Frontend not independent of backend readiness")
        compose("stop", "api")
        expect_gateway(client("/health/ready"))
        require(client("/").status == 200, "Frontend died with upstream")
    finally:
        compose.extra.clear()
        compose("up", "-d", "--no-deps", "--force-recreate", "api", timeout=120)
        expect(wait_http(client, "/health/ready", alive=compose.assert_api_running), 200)
    verify_historical_results(client, captured, counts=compose.counts)
    require(compose.counts() == original_counts, "Dependency failures caused DB publications")
    eu = expect(client("/api/v1/data-packs/eu-nl-de-be-2024/capabilities"), 200)
    require(
        eu["capabilities"]["analytics"]["state"] != "ready"
        and eu["capabilities"]["ml"]["state"] == "unsupported",
        "EU partial readiness hidden",
    )
    require(client("/api/v1/international").status in {409, 503}, "Missing EU analytics fabricated")
    print("Degraded checks passed; no full EU analytics/live-provider acceptance implied")


def unit_phase(raw, evidence):
    historical_evidence(raw, evidence)
    code = """import faulthandler,sys
faulthandler.enable()
faulthandler.dump_traceback_later(30,repeat=True)
from backend.app import settings
settings._DOTENV.clear()
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))
"""
    files = [
        "backend/tests/" + name + ".py"
        for name in (
            "test_w17_origin",
            "test_w17_interactive",
            "test_road_responses",
            "test_route_endpoints",
            "test_geocoding_api",
            "test_data_pack_capabilities",
            "test_openapi_snapshot",
            "test_contract_schemas",
            "test_mvp",
            "test_api_errors",
            "test_app",
            "test_scenarios_validation",
            "test_week10_eu_risk_guard",
            "test_week12_houston_guard",
            "test_scenario_routing_guard",
        )
    ]
    result = run(
        [sys.executable, "-c", code, *files, "-q", "-rs", "-p", "no:cacheprovider"],
        timeout=180,
        show=True,
    )
    require("skipped" not in result.stdout, "Required unit/API checks skipped")


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=PHASES, required=True)
    parser.add_argument("--project", default="fdr-w17-p3-d3")
    parser.add_argument("--frontend-port", type=int, default=18083)
    parser.add_argument("--api-port", type=int, default=18003)
    parser.add_argument("--postgres-port", type=int, default=15433)
    parser.add_argument("--p1-ref", default=P1_REF)
    parser.add_argument(
        "--geocoding-provider",
        choices=("off", "photon"),
        help="Interactive site only: explicit persistent provider mode (default: off).",
    )
    parser.add_argument(
        "--live-case",
        action="append",
        choices=LIVE_CASES,
        help="Repeatable positive v2 case selector; default: all four. Only for --phase live.",
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"fdr-w17-p3-d3(?:-[a-z0-9-]+)?", args.project):
        parser.error("Use a dedicated fdr-w17-p3-d3[-suffix] project")
    if args.live_case and (args.phase != "live" or len(args.live_case) != len(set(args.live_case))):
        parser.error("Use distinct --live-case values only with --phase live")
    if args.geocoding_provider is not None and args.phase != "interactive":
        parser.error("--geocoding-provider is only supported by --phase interactive")
    ports = (args.frontend_port, args.api_port, args.postgres_port)
    if len(set(ports)) != 3 or not all(1024 <= p <= 65535 for p in ports):
        parser.error("Choose three distinct unprivileged host ports")
    return args


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = arguments(argv)
    try:
        if args.phase == "stop":
            # Cleanup must not import backend settings/read a newly added dotenv.
            raw, evidence = {}, {"endpoint-policies.test.json": []}
        else:
            raw, evidence = load_evidence(args.p1_ref)
        if args.phase == "unit":
            unit_phase(raw, evidence)
        else:
            run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=15)
            compose = Compose(
                args, evidence["endpoint-policies.test.json"], wire=args.phase == "wire"
            )
            if args.phase == "config":
                config_phase(compose)
            elif args.phase == "wire":
                try:
                    wire_phase(compose)
                finally:
                    if compose.owned:
                        compose("stop", "api", "frontend", check=False)
            elif args.phase == "native":
                native_phase(compose, evidence)
            elif args.phase == "houston":
                houston_phase(compose, evidence)
            elif args.phase == "live":
                live_phase(compose, evidence)
            elif args.phase == "interactive":
                interactive_phase(compose, evidence["endpoint-policies.test.json"])
            elif args.phase == "degraded":
                degraded_phase(compose)
            else:
                compose.guard()
                compose("stop")
                wire = Compose(args, evidence["endpoint-policies.test.json"], wire=True)
                wire.guard()
                wire("stop")
        print(f"{args.phase}: PASS (participant 2 / joint UI acceptance not implied)")
        return 0
    except (AssertionError, RuntimeError, ValueError, OSError) as exc:
        print(f"{args.phase}: FAIL/BLOCKED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
