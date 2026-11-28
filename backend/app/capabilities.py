"""Independent capability observations; no inference, public search or test writes."""

from __future__ import annotations

import asyncio
import time

from backend.app import db


def state(value="ready", reason=None):
    return {
        "state": value,
        "reasons": [] if reason is None else [{"code": reason, "message": reason}],
    }


def database_observation():
    """Bounded read-only metadata check, independent of the heavy health/analytics APIs."""
    if not db.is_configured():
        return {"database": False, "scenario_read": False}
    try:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(
            db.database_url(),
            connect_timeout=1,
            row_factory=dict_row,
            options="-c statement_timeout=250 -c default_transaction_read_only=on",
        ) as conn:
            revision = conn.execute("SELECT version_num FROM public.alembic_version").fetchone()
            tables = conn.execute(
                "SELECT bool_and(to_regclass(t) IS NOT NULL) AS ok FROM unnest(%s::text[]) AS t",
                (
                    [
                        "analytics.scenarios",
                        "analytics.scenario_edge_overrides",
                        "analytics.scenario_results",
                    ],
                ),
            ).fetchone()
            if (
                not revision
                or revision["version_num"] != db.EXPECTED_ALEMBIC_VERSION
                or not tables["ok"]
            ):
                return {"database": False, "scenario_read": False}
            readable = conn.execute(
                "SELECT bool_and(has_table_privilege(current_user,t,'SELECT')) AS ok "
                "FROM unnest(%s::text[]) AS t",
                (
                    [
                        "analytics.scenarios",
                        "analytics.scenario_edge_overrides",
                        "analytics.scenario_results",
                    ],
                ),
            ).fetchone()
            return {"database": True, "scenario_read": bool(readable["ok"])}
    except Exception:
        return {"database": False, "scenario_read": False}


class CapabilityService:
    def __init__(self, catalog, *, probe=database_observation, clock=time.monotonic):
        self.catalog, self.probe, self.clock = catalog, probe, clock
        self._task = None
        self._dependencies = None
        self._expires = 0
        self._native = {}

    async def dependencies(self):
        if self._dependencies is not None and self.clock() < self._expires:
            return self._dependencies
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(asyncio.to_thread(self.probe))
        try:
            result = await asyncio.wait_for(asyncio.shield(self._task), 1)
        except Exception:
            result = {"database": False, "scenario_read": False}
        self._dependencies, self._expires = result, self.clock() + 10
        return result

    def native(self, entry):
        graph, snapshot = entry.graph, entry.snapshot
        if graph is None or not snapshot.nodes:
            return state("unavailable", "native_unavailable")
        key = (id(graph), snapshot.graph_version, snapshot.network_release_id)
        if key not in self._native:
            try:
                if (graph.data_pack_id, graph.graph_version, graph.network_release_id) != (
                    snapshot.data_pack_id,
                    snapshot.graph_version,
                    snapshot.network_release_id,
                ):
                    return state("unavailable", "snapshot_mismatch")
                method = (
                    graph.shortest_path_to_any
                    if snapshot.coordinate_endpoints
                    else graph.shortest_path
                )
                node = snapshot.nodes[0].node_id
                result = (
                    method(node, (node,)) if snapshot.coordinate_endpoints else method(node, node)
                )
                self._native[key] = result.get("status") == "ok"
            except Exception:
                self._native[key] = False
        return state() if self._native[key] else state("unavailable", "native_unavailable")

    async def describe(self, pack, request):
        meta = self.catalog.metadata(pack)
        dependencies = await self.dependencies()
        database = dependencies.get("database", False)
        try:
            entry = self.catalog.registry.entry_for(pack)
        except ValueError:
            entry = None
        routing = self.native(entry) if entry else state("unavailable", "graph_not_loaded")
        native_ready = routing["state"] == "ready"
        # A forced PostGIS geometry source can make the complete route response unavailable.
        # It cannot turn a failed/missing native self-check into unknown readiness.
        if entry and native_ready:
            from backend.app.routing import _uses_postgis

            try:
                if _uses_postgis(entry.snapshot) and not database:
                    routing = state("unavailable", "database_unavailable")
                elif _uses_postgis(entry.snapshot):
                    routing = state("unknown", "geometry_not_verified")
            except ValueError:
                routing = state("unavailable", "database_unavailable")
        analytics = (
            state("unknown", "analytics_context_not_verified")
            if database
            else state("unavailable", "database_unavailable")
        )
        # No whole-GeoJSON EU snapshot or inference is performed just to set a flag.
        risk = request.app.state.risk_service
        if pack == "eu-nl-de-be-2024":
            ml = state("unsupported", "eu_ml_not_validated")
            if database:
                analytics = state("unknown", "eu_releases_not_verified")
        elif pack == "osm-houston-downtown" and pack not in getattr(
            risk, "approved_data_packs", set()
        ):
            ml = state("unsupported", "houston_model_not_approved")
        elif not hasattr(risk, "bundle"):
            ml = state("unavailable", "model_unavailable")
        else:
            ml = state("unknown", "risk_context_required")
        from backend.app.scenarios import _enabled

        try:
            _enabled(request)
            enabled = None
        except Exception as exc:
            enabled = (
                "origin_not_allowed"
                if getattr(exc, "status_code", None) == 403
                else "scenario_disabled"
            )
        if enabled:
            read = write = blocking = state("unavailable", enabled)
        elif not database:
            read = write = blocking = state("unavailable", "database_unavailable")
        else:
            read = (
                state()
                if dependencies.get("scenario_read")
                else state("unavailable", "scenario_read_unavailable")
            )
            # Metadata/INSERT privilege cannot prove trigger and transaction behavior.
            write = state("unknown", "write_not_verified")
            blocking = (
                state("unknown", "write_not_verified")
                if entry
                and native_ready
                and routing["state"] in {"ready", "unknown"}
                and callable(getattr(entry.graph, "scenario_path", None))
                else state("unavailable", "scenario_native_unavailable")
            )
            if blocking["state"] == "unknown" and routing["state"] == "unknown":
                blocking["reasons"].extend(routing["reasons"])
        if pack == "eu-nl-de-be-2024":
            manual = state("unsupported", "eu_ml_not_validated")
        elif pack == "osm-houston-downtown" and pack not in getattr(
            risk, "approved_data_packs", set()
        ):
            manual = state("unsupported", "houston_model_not_approved")
        elif enabled:
            manual = state("unavailable", enabled)
        elif not database:
            manual = state("unavailable", "database_unavailable")
        elif ml["state"] == "unavailable":
            manual = ml
        else:
            manual = state("unknown", "risk_context_required")
        if pack == "dev-mini":
            geocoder = (
                state()
                if meta.graph_version == "dev-mini-v1"
                else state("unavailable", "snapshot_mismatch")
            )
            provider = "demo-catalog"
        elif request.app.state.geocoding_error:
            geocoder, provider = state("unavailable", "geocoder_configuration_invalid"), None
        elif request.app.state.geocoding_service is None:
            geocoder, provider = state("unavailable", "geocoder_not_configured"), None
        else:
            observed, reason = request.app.state.geocoding_service.observation()
            geocoder = state(observed, reason)
            provider = (
                "photon"
                if request.app.state.geocoding_service.settings.provider == "photon"
                else None
            )
        policy = getattr(self.catalog.registry, "endpoint_policies", {}).get(pack)
        if policy and (
            policy.graph_version != meta.graph_version
            or policy.network_release_id != meta.network_release_id
        ):
            policy = None
        endpoint_policy = (
            None
            if policy is None
            else {
                "version": policy.version,
                "status": "active",
                "max_snap_distance_m": policy.max_snap_distance_m,
                "distance_metric": "haversine-to-endpoint",
                "destination_mode": "arrival-state-set"
                if entry and entry.snapshot.coordinate_endpoints
                else "node",
            }
        )
        return {
            "id": pack,
            "ready": routing["state"] == "ready",
            "graph": None
            if entry is None
            else {
                "graph_version": entry.snapshot.graph_version,
                "network_release_id": str(entry.snapshot.network_release_id),
                "policy_version": meta.policy_version,
            },
            "coverage": {
                "bbox": policy.bbox if policy else meta.bbox,
                "kind": meta.kind,
                "synthetic": meta.synthetic,
                "note": "BBox does not guarantee a road or directed path. "
                + ("Endpoint policy configured." if policy else "Endpoint policy is not active."),
            },
            "endpoint_policy": endpoint_policy,
            "capabilities": {
                "routing": routing,
                "analytics": analytics,
                "ml": ml,
                "scenarios": {
                    "read": read,
                    "write": write,
                    "blocking": blocking,
                    "manual_risk": manual,
                },
                "geocoding": {**geocoder, "provider": provider, "mode": "explicit-search"},
            },
        }

    async def aclose(self):
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
