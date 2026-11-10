"""PostgreSQL persistence for immutable local-demo scenarios."""

from __future__ import annotations

from uuid import uuid4

from backend.app import db


def create_scenario(payload: dict) -> dict:
    scenario_id = str(uuid4())
    try:
        with db.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO analytics.scenarios
                    (id,name,data_pack,graph_version,network_release_id)
                    VALUES (%s,%s,%s,%s,%s)""",
                    (
                        scenario_id, payload["name"], payload["data_pack"],
                        payload["graph_version"], payload["network_release_id"],
                    ),
                )
                for override in payload["overrides"]:
                    cur.execute(
                        """INSERT INTO analytics.scenario_edge_overrides
                        (scenario_id,edge_id,blocked,risk_override) VALUES (%s,%s,%s,%s)""",
                        (
                            scenario_id, int(override["edge_id"]), override["blocked"],
                            override["risk_override"],
                        ),
                    )
                cur.execute("UPDATE analytics.scenarios SET published=true WHERE id=%s", (scenario_id,))
    except Exception as exc:
        raise db.DatabaseUnavailable("Scenario database write failed") from exc
    return get_scenario(scenario_id)


def get_scenario(scenario_id: str) -> dict | None:
    try:
        with db.connect() as conn:
            row = conn.execute(
                """SELECT id::text,name,data_pack,graph_version,network_release_id,created_at
                FROM analytics.scenarios WHERE id=%s AND published""",
                (scenario_id,),
            ).fetchone()
            if row is None:
                return None
            overrides = conn.execute(
                """SELECT edge_id::text,blocked,risk_override
                FROM analytics.scenario_edge_overrides WHERE scenario_id=%s ORDER BY edge_id""",
                (scenario_id,),
            ).fetchall()
            return {**row, "overrides": list(overrides)}
    except Exception as exc:
        raise db.DatabaseUnavailable("Scenario database read failed") from exc


def save_result(scenario_id: str, status: str, graph_version: str, risk_version: str,
                request: dict, response: dict) -> str:
    from psycopg.types.json import Jsonb

    result_id = str(uuid4())
    try:
        with db.connect() as conn:
            conn.execute(
                """INSERT INTO analytics.scenario_results
                (id,scenario_id,status,graph_version,risk_version,request,response)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (
                    result_id, scenario_id, status, graph_version, risk_version,
                    Jsonb(request), Jsonb(response),
                ),
            )
    except Exception as exc:
        raise db.DatabaseUnavailable("Scenario result write failed") from exc
    return result_id


def get_result(scenario_id: str, result_id: str) -> dict | None:
    try:
        with db.connect() as conn:
            return conn.execute(
                """SELECT id::text,scenario_id::text,status,graph_version,risk_version,
                request,response,created_at FROM analytics.scenario_results
                WHERE scenario_id=%s AND id=%s""",
                (scenario_id, result_id),
            ).fetchone()
    except Exception as exc:
        raise db.DatabaseUnavailable("Scenario result read failed") from exc
