import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createScenarioWorkspace, scenarioOverrides, workspaceLink, readWorkspaceLink } from "../src/features/scenarios/scenario-workspace.js";

const roads = JSON.parse(await readFile(new URL("../../contracts/examples/roads-preview.json", import.meta.url), "utf8"));
const baseline = JSON.parse(await readFile(new URL("../../contracts/examples/route-comparison.json", import.meta.url), "utf8"));
const request = {data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6"};
const id = "11111111-1111-4111-8111-111111111111", resultId = "22222222-2222-4222-8222-222222222222";
const response = (payload, status = 200, result = null) => ({ok: status < 400, status,
  json: async () => structuredClone(payload), headers: {get: () => result}});
const deferred = () => { let finish; const promise = new Promise(resolve => { finish = resolve; }); return {promise, finish}; };

function server({create = null, compute = null} = {}) {
  const calls = [], records = new Map();
  const fetcher = async (url, options) => {
    const path = new URL(url, "http://frontend.test").pathname.replace("/api/v1", "");
    const body = options.body && JSON.parse(options.body);
    calls.push({path, body, signal: options.signal});
    if (path === "/roads") return response(roads);
    if (path === "/scenarios/resolve-edges") return response({...body, network_release_id: 7});
    if (path === "/scenarios" && body) {
      if (create) return create(body, records);
      const record = {...body, id, created_at: "2026-11-09T12:00:00Z"}; records.set(id, record);
      return response(record, 201);
    }
    if (path === `/scenarios/${id}`) return response(records.get(id));
    if (path === "/routes/compare") {
      if (!body.scenario_id) return response(baseline);
      if (compute) return compute(body);
      const comparison = structuredClone(baseline);
      comparison.shortest = structuredClone(comparison.safest);
      return response(comparison, 200, resultId);
    }
    return response({error: {message: "Not found"}}, 404);
  };
  return {fetcher, calls, records};
}
async function workspace(options) {
  const api = server(options);
  const controller = createScenarioWorkspace({apiUrl: "http://localhost/api/v1", fetcher: api.fetcher});
  await controller.load(request);
  assert.equal(controller.getState().phase, "ready");
  return {...api, controller};
}

for (const apiUrl of ["/api/v1", "/api/v1/", "http://localhost/api/v1/"]) {
  test(`relative/dev workspace ${apiUrl} creates and computes through one API prefix`, async () => {
    const api = server(); const urls = [];
    const controller = createScenarioWorkspace({apiUrl, fetcher: (url, options) => {
      urls.push(url); return api.fetcher(url, options);
    }});
    await controller.load(request);
    assert.equal(controller.getState().phase, "ready");
    controller.edit("101", true, ""); await controller.apply("Relative detour");
    assert.equal(controller.getState().resultId, resultId);
    assert(urls.every(url => !url.includes("/api/v1/api/v1") && !url.includes("/api/v1//")));
    controller.reset(); assert.equal(controller.getState().comparison, null);
    await controller.open(id); assert.equal(controller.getState().scenario.id, id);
    controller.dispose();
  });
}

test("workspace transports caller identity headers without numeric conversion", async () => {
  const api = server(), seen = [];
  const headers = new Headers({"If-Routing-Graph-Version": "dev-mini-v1",
    "If-Routing-Network-Release": "9223372036854775807", "If-Endpoint-Policy-Version": "test-policy"});
  const controller = createScenarioWorkspace({apiUrl: "/api/v1", headers, fetcher: (url, options) => {
    seen.push(options.headers); return api.fetcher(url, options);
  }});
  await controller.load(request);
  assert.equal(controller.getState().phase, "ready");
  assert(seen.every(h => h.get("If-Routing-Network-Release") === "9223372036854775807"));
  assert(seen.every(h => h.get("Accept") === "application/json"));
  controller.dispose();
});

test("create/compute/load/reset uses real API shapes and never edits baseline roads", async () => {
  const before = structuredClone(roads);
  const {controller, calls} = await workspace();
  controller.edit("101", true, "");
  await controller.apply("Detour");
  const state = controller.getState();
  assert.equal(state.phase, "ready"); assert.equal(state.scenario.id, id); assert.equal(state.resultId, resultId);
  assert.deepEqual(state.comparison.shortest.edge_ids, ["107", "109", "111"]);
  assert.deepEqual(state.baseline, baseline); assert.deepEqual(roads, before);
  assert.deepEqual(calls.find(c => c.path === "/scenarios").body.overrides,
    [{edge_id: "101", blocked: true, risk_override: null}]);
  await controller.open(id); await controller.apply("Detour");
  assert.equal(calls.filter(c => c.path === "/scenarios").length, 1, "loaded immutable scenario can be recalculated without republishing");
  controller.reset();
  assert.equal(controller.getState().comparison, null);
  assert.deepEqual(controller.getState().baseline, baseline);
  assert.deepEqual(controller.getState().overrides, []);
});

test("manual risk requires verified dev-mini context, preserves explicit zero and pins model", async () => {
  const {controller, calls} = await workspace();
  assert.throws(() => controller.edit("101", false, "0"), /verified/);
  await controller.load({...request, risk_context: {hazard_id: "h", impact_version: "v1", risk_lambda: 0}});
  controller.edit("101", false, "0");
  assert.equal(controller.getState().overrides[0].risk_override, 0);
  await controller.apply("Zero");
  const computed = calls.filter(c => c.path === "/routes/compare").at(-1).body;
  assert.equal(computed.risk_context.risk_lambda, 0);
  assert.equal(computed.risk_context.model_version, baseline.risk_version);
  assert.equal(computed.risk_lambda, undefined);
  controller.edit("101", false, "");
  assert.deepEqual(controller.getState().overrides, []);
  assert.equal(controller.getState().scenario, null);
});

test("unknown/duplicate IDs and bad risks fail without changing the valid draft", async () => {
  const {controller} = await workspace();
  controller.edit("101", true, "");
  for (const value of ["-1", "NaN", "Infinity", "1.00001"]) {
    assert.throws(() => scenarioOverrides(roads, [{edge_id: "101", blocked: false, risk_override: Number(value)}]), /Risk/);
  }
  assert.throws(() => controller.edit("999", true, ""), /Unknown/);
  assert.throws(() => scenarioOverrides(roads, [{edge_id: "101", blocked: true, risk_override: null},
    {edge_id: "101", blocked: true, risk_override: null}]), /duplicate/);
  assert.equal(controller.getState().overrides.length, 1);
  assert.throws(() => scenarioOverrides(roads, [{edge_id: "01", blocked: true, risk_override: null}]), /Unknown/);
});

test("delayed create response after reset is discarded and never computes a route", async () => {
  const delay = deferred();
  const {controller, calls} = await workspace({create: () => delay.promise});
  controller.edit("101", true, "");
  const pending = controller.apply("Old draft");
  await new Promise(setImmediate);
  controller.reset();
  delay.finish(response({...request, graph_version: roads.graph_version, network_release_id: 7, id,
    overrides: [{edge_id: "101", blocked: true, risk_override: null}]}, 201));
  await pending;
  assert.equal(controller.getState().scenario, null);
  assert.equal(controller.getState().comparison, null);
  assert.equal(calls.filter(c => c.path === "/routes/compare" && c.body.scenario_id).length, 0);
});

test("late baseline after context change or disposal never restores old roads", async () => {
  const delay = deferred();
  const controller = createScenarioWorkspace({apiUrl: "http://localhost/api/v1", fetcher: () => delay.promise});
  const pending = controller.load(request);
  controller.invalidateBaseline(); controller.dispose();
  delay.finish(response(roads)); await pending;
  assert.equal(controller.getState().roads, null); assert.equal(controller.getState().baseline, null);
});

test("unreachable result preserves result ID and clears old scenario geometry", async () => {
  const {controller} = await workspace({compute: () => response({error: {message: "Unreachable"}}, 404, resultId)});
  controller.edit("101", true, ""); await controller.apply("No exit");
  const state = controller.getState();
  assert.equal(state.unreachable, true); assert.equal(state.resultId, resultId);
  assert.equal(state.comparison, null); assert.deepEqual(state.baseline, baseline);
});

test("missing Scenario API is unavailable, never a successful baseline scenario", async () => {
  const {controller} = await workspace({create: () => response({error: {message: "Not found"}}, 404)});
  controller.edit("101", true, ""); await controller.apply("Not installed");
  assert.equal(controller.getState().phase, "error");
  assert.match(controller.getState().error, /no scenario route was calculated/);
  assert.equal(controller.getState().comparison, null);
});

test("foreign snapshot, blocked response and model drift cannot become displayed results", async () => {
  const foreign = await workspace({create: body => response({...body, id, graph_version: "other"}, 201)});
  foreign.controller.edit("101", true, ""); await foreign.controller.apply("Wrong graph");
  assert.match(foreign.controller.getState().error, /snapshot/);
  const blocked = await workspace({compute: () => response(baseline)});
  blocked.controller.edit("101", true, ""); await blocked.controller.apply("Bad server result");
  assert.match(blocked.controller.getState().error, /blocked edge/);
  const drift = await workspace({compute: () => response({...baseline, risk_version: "new-model"})});
  drift.controller.edit("101", true, ""); await drift.controller.apply("Changed model");
  assert.match(drift.controller.getState().error, /version changed/);
});

test("two UI workspaces keep independent drafts and resetting one cannot affect another", async () => {
  const a = await workspace(), b = await workspace();
  a.controller.edit("101", true, ""); b.controller.edit("107", true, "");
  a.controller.reset();
  assert.deepEqual(a.controller.getState().overrides, []);
  assert.deepEqual(b.controller.getState().overrides.map(e => e.edge_id), ["107"]);
  assert.deepEqual(b.controller.getState().baseline, baseline);
});

test("reload URL preserves validated endpoints/context and canonical UUID without mutating the request", () => {
  const value = {...request, risk_context: {hazard_id: "h", impact_version: "v", risk_lambda: 0}, scenario_id: "old"};
  const casedId = "abcdef12-aaaa-4bbb-8ccc-dddddddddddd";
  const saved = workspaceLink("http://localhost/scenario-workspace.html", value, casedId.toUpperCase());
  const expected = structuredClone(value); delete expected.scenario_id;
  assert.deepEqual(readWorkspaceLink(saved), {request: expected, scenarioId: casedId});
  assert.equal(value.scenario_id, "old");
  assert.throws(() => readWorkspaceLink("http://localhost/?scenario_id=not-an-id"), /UUID/);
});

test("late scenario compute after another edge edit is discarded", async () => {
  const delay = deferred();
  const {controller} = await workspace({compute: () => delay.promise});
  controller.edit("101", true, "");
  const pending = controller.apply("Old compute"); await new Promise(setImmediate);
  controller.edit("107", true, "");
  const result = structuredClone(baseline); result.shortest = structuredClone(result.safest);
  delay.finish(response(result)); await pending;
  assert.equal(controller.getState().comparison, null);
  assert.deepEqual(controller.getState().overrides.map(e => e.edge_id), ["101", "107"]);
});
