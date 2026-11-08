import test from "node:test";
import assert from "node:assert/strict";
import {validateRouteRequest, validateRiskRouteRequest} from "../src/features/routing/route-planner.js";
import {configForRequest, overlaysAvailable, requestForPack} from "../src/features/map/map-route-config.js";

const request = {data_pack: "eu-nl-de-be-2024", origin_node_id: "-1", destination_node_id: "9223372036854775807"};

test("EU shortest-only accepts signed IDs without enabling risk-aware/scenario requests", () => {
  assert.equal(validateRouteRequest(request), request);
  assert.throws(() => validateRiskRouteRequest(request), /risk_context/);
  assert.throws(() => validateRouteRequest({...request, risk_lambda: 2}), /risk_context/);
  assert.throws(() => validateRouteRequest({...request, risk_context: {}}), /risk_context/);
  assert.throws(() => validateRouteRequest({...request, origin_node_id: "9223372036854775808"}), /int64/);
});

test("pack switch changes request and roads together without inheriting US risk/overlays", () => {
  const config = {mode: "api", apiUrl: "http://localhost:8000/api/v1", request: {
    data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6",
    risk_context: {hazard_id: "us", impact_version: "v1", risk_lambda: 2}}};
  const next = requestForPack(request.data_pack, config, {[request.data_pack]: {
    origin_node_id: request.origin_node_id, destination_node_id: request.destination_node_id}});
  assert.deepEqual(next, request);
  const selected = configForRequest(config, next);
  assert.match(selected.roadsUrl, /data_pack=eu-nl-de-be-2024/);
  assert.equal(selected.routeContext, null);
  assert.equal(overlaysAvailable(selected), false);
  assert.equal(overlaysAvailable(config), true);
  assert.throws(() => requestForPack("unknown", config), /Enter origin/);
  assert.deepEqual(config.request.risk_context, {hazard_id: "us", impact_version: "v1", risk_lambda: 2});
});
