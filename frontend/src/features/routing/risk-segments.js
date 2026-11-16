import { validateRouteRequest } from "./route-planner.js";
import { validateRoads, routeCollection } from "../map/road-map.js";

const id = value => typeof value === "string" && value.length <= 20
  && /^(?:0|[1-9]\d*|-[1-9]\d*)$/.test(value)
  && BigInt(value) >= -(2n ** 63n) && BigInt(value) < 2n ** 63n;
const uuid = value => typeof value === "string" && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value);
const finite = value => typeof value === "number" && Number.isFinite(value);
const risk = value => finite(value) && value >= 0 && value <= 1;
const near = (a, b) => Math.abs(a - b) <= 1e-6 + 1e-9 * Math.max(Math.abs(a), Math.abs(b));
const point = p => Array.isArray(p) && p.length === 2 && p.every(finite)
  && Math.abs(p[0]) <= 180 && Math.abs(p[1]) <= 90;
const samePoint = (a, b) => Math.abs(a[0] - b[0]) <= 1e-7 && Math.abs(a[1] - b[1]) <= 1e-7;
function fail(message) { throw new Error(`Invalid route diagnostics: ${message}`); }
const requestLambda = value => value.risk_context
  ? (value.risk_context.risk_lambda === undefined ? 2 : value.risk_context.risk_lambda) : 0;
function requestKey(value) {
  const coordinate = p => p ? [p.lat, p.lon] : null;
  return JSON.stringify([value.data_pack, value.origin_node_id ?? null, coordinate(value.origin),
    value.destination_node_id ?? null, coordinate(value.destination), value.scenario_id ?? null,
    value.risk_context ? [value.risk_context.hazard_id, value.risk_context.impact_version,
      value.risk_context.model_version ?? null, requestLambda(value)] : null]);
}

export function validateDiagnostics(value, roads, request, overrides = []) {
  validateRoads(roads); validateRouteRequest(request);
  const c = value?.context;
  if (value?.version !== "route-risk-diagnostics-v1" || !c || !uuid(c.calculation_id)
    || c.data_pack !== request.data_pack || c.graph_version !== roads.graph_version
    || !Number.isSafeInteger(c.network_release_id) || c.network_release_id <= 0
    || c.scenario_id !== (request.scenario_id ?? null)
    || requestKey(c.request) !== requestKey(request)) fail("calculation identity");
  if (!finite(c.risk_lambda) || c.risk_lambda !== requestLambda(request)
    || typeof c.model_version !== "string" || !c.model_version
    || c.explanation_status !== "unavailable") fail("risk context");
  if (request.risk_context) {
    if (c.hazard_id !== request.risk_context.hazard_id || c.impact_version !== request.risk_context.impact_version
      || (request.risk_context.model_version && c.model_version !== request.risk_context.model_version)
      || !/^[0-9a-f]{64}$/.test(c.batch_fingerprint) || !Number.isFinite(Date.parse(c.predicted_at))
      || typeof c.feature_schema_version !== "string" || c.lineage_status !== "incomplete") fail("prediction identity");
  } else if (c.batch_fingerprint !== null || c.lineage_status !== "base-only") fail("base-only identity");
  const known = new Set(roads.features.map(f => f.properties.edge_id));
  const edits = new Map(overrides.map(e => [e.edge_id, e]));
  const predictions = new Map();
  for (const [scope, branch] of [["baseline", value.baseline], ["scenario", value.scenario]]) {
    if (scope === "scenario" && !request.scenario_id) {
      if (branch !== null) fail("unexpected scenario");
      continue;
    }
    if (!branch || !["ok", "unreachable"].includes(branch.status)
      || !branch.segments || !Array.isArray(branch.segments.shortest) || !Array.isArray(branch.segments.safest)) fail("branch status");
    if (branch.status === "unreachable") {
      if (branch.comparison !== null || branch.segments.shortest.length || branch.segments.safest.length) fail("unreachable trace");
      continue;
    }
    const comparison = branch.comparison;
    routeCollection(comparison, roads.graph_version);
    if (comparison.risk_version !== c.model_version) fail("model drift");
    for (const variant of ["shortest", "safest"]) {
      const route = comparison[variant], segments = branch.segments[variant];
      if (route.status !== "ok") {
        if (segments.length || variant === "shortest" || request.risk_context) fail("unavailable trace");
        continue;
      }
      if (segments.length !== route.edge_ids.length) fail("path length");
      let distance = 0, maxRisk = 0, maxLength = 0;
      const coordinates = [];
      segments.forEach((s, i) => {
        if (!s || s.ordinal !== i || s.edge_id !== route.edge_ids[i] || !known.has(s.edge_id)
          || !id(s.edge_id) || !id(s.from_node_id) || !id(s.to_node_id)
          || !finite(s.distance_m) || s.distance_m < 0 || !risk(s.base_risk) || !risk(s.effective_risk)
          || !(s.model_risk === null || risk(s.model_risk)) || !(s.manual_risk === null || risk(s.manual_risk))
          || !finite(s.objective_cost) || s.objective_cost < s.distance_m) fail("segment values/order");
        if (i && segments[i - 1].to_node_id !== s.from_node_id) fail("disconnected nodes");
        const edit = scope === "scenario" ? edits.get(s.edge_id) : null;
        const manual = edit?.risk_override ?? null;
        if (edit?.blocked || s.manual_risk !== (manual === null ? null : Math.fround(manual))) fail("scenario provenance");
        const source = s.manual_risk !== null ? "scenario" : s.model_risk !== null ? "model" : "base";
        const effective = s.manual_risk ?? s.model_risk ?? s.base_risk;
        if (s.source !== source || s.effective_risk !== effective) fail("risk source");
        if (!request.risk_context && s.model_risk !== null) fail("unexpected prediction");
        if (predictions.has(s.edge_id) && predictions.get(s.edge_id) !== s.model_risk) fail("batch values drift");
        predictions.set(s.edge_id, s.model_risk);
        const geom = s.geometry;
        if (geom?.type !== "LineString" || !Array.isArray(geom.coordinates)
          || geom.coordinates.length < 2 || !geom.coordinates.every(point)) fail("segment geometry");
        if (coordinates.length && !samePoint(coordinates.at(-1), geom.coordinates[0])) fail("disconnected geometry");
        for (const p of geom.coordinates.slice(coordinates.length ? 1 : 0)) coordinates.push(p);
        distance += s.distance_m; maxRisk = Math.max(maxRisk, s.effective_risk); maxLength = Math.max(maxLength, s.distance_m);
      });
      if (!near(distance, route.distance_m) || !near(maxRisk, route.max_edge_risk)) fail("aggregate metrics");
      if (segments.length) {
        const weight = segments.reduce((n, s) => n + s.distance_m / maxLength, 0);
        const weighted = segments.reduce((n, s) => n + s.effective_risk * (s.distance_m / maxLength), 0) / weight;
        if (!near(weighted, route.weighted_risk) || route.weighted_risk > route.max_edge_risk + 1e-6) fail("weighted metrics");
        if (coordinates.length !== route.geometry?.coordinates.length
          || coordinates.some((p, i) => !samePoint(p, route.geometry.coordinates[i]))) fail("route geometry");
      } else if (route.geometry !== null || route.distance_m !== 0 || route.weighted_risk !== 0 || route.max_edge_risk !== 0) fail("zero route");
    }
  }
  return value;
}

export function segmentCollection(segment) {
  return {type: "FeatureCollection", features: segment ? [{type: "Feature", geometry: segment.geometry,
    properties: {edge_id: segment.edge_id, ordinal: segment.ordinal}}] : []};
}
