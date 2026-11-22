"""Prove Compose health cannot accept Postgres's init-only Unix socket server."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], cwd=ROOT, capture_output=True,
                          text=True, check=check)


def wait_for(predicate, description: str) -> None:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.5)
    raise RuntimeError(f"Timeout: {description}")


def verify(output: Path) -> None:
    output.unlink(missing_ok=True)
    output.with_suffix(".log").unlink(missing_ok=True)
    # Fixed test credentials, no published ports and no user data/volumes.
    env = {**os.environ, "POSTGRES_USER": "freight", "POSTGRES_DB": "freight",
           "POSTGRES_PASSWORD": "startup-gate-only"}
    config = subprocess.run(["docker", "compose", "config", "--format", "json"],
                            cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    service = json.loads(config.stdout)["services"]["db"]
    health = service["healthcheck"]["test"]
    if len(health) != 2 or health[0] != "CMD-SHELL":
        raise ValueError("Expected the production Compose shell healthcheck")
    name = "freight-w16-health-" + uuid4().hex[:12]
    with TemporaryDirectory() as temporary:
        sql = Path(temporary) / "wait.sql"
        sql.write_text("\\echo W16_INIT_WINDOW_BEGIN\nSELECT pg_sleep(20);\n", encoding="utf-8")
        try:
            docker("run", "-d", "--name", name,
                   "-e", "POSTGRES_USER=freight", "-e", "POSTGRES_DB=freight",
                   "-e", "POSTGRES_PASSWORD=startup-gate-only",
                   "--mount", (f"type=bind,source={sql},"
                               "target=/docker-entrypoint-initdb.d/zz-w16.sql,readonly"),
                   "--health-cmd", health[1], "--health-interval", "1s",
                   "--health-timeout", "2s", "--health-retries", "60", service["image"])
            wait_for(lambda: "W16_INIT_WINDOW_BEGIN" in docker("logs", name).stdout,
                     "delayed initialization window")
            unix = docker("exec", name, "pg_isready", "-U", "freight", "-d", "freight",
                          check=False)
            candidate = docker("exec", name, "sh", "-ec", health[1], check=False)
            if unix.returncode != 0 or candidate.returncode == 0:
                raise ValueError("Healthcheck accepted the init-only server or missed test window")
            state = docker("inspect", "--format", "{{.State.Health.Status}}", name).stdout.strip()
            if state == "healthy":
                raise ValueError("Docker reported healthy during initialization")
            wait_for(lambda: docker("inspect", "--format", "{{.State.Health.Status}}", name)
                     .stdout.strip() == "healthy", "final TCP server health")
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                             text=True).strip()
            dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT,
                                            text=True)
            report = {"status": "ok", "candidate_commit": commit,
                      "tracked_or_untracked_changes": bool(dirty),
                      "healthcheck": health, "unix_ready_during_init": True,
                      "health_rejected_during_init": True, "healthy_after_init": True}
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        except Exception:
            logs = docker("logs", name, check=False)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.with_suffix(".log").write_text(logs.stdout + logs.stderr, encoding="utf-8")
            raise
        finally:
            # Only this invocation's randomly named test container and anonymous volumes.
            docker("rm", "-f", "-v", name, check=False)
    print(f"PostgreSQL temporary-server readiness regression passed: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data/processed/week16-postgres-startup.json")
    verify(parser.parse_args().output)


if __name__ == "__main__":
    main()
