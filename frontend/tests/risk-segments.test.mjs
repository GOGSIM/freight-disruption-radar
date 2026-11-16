import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {validateDiagnostics, segmentCollection} from "../src/features/routing/risk-segments.js";
import {createScenarioWorkspace} from "../src/features/scenarios/scenario-workspace.js";

const read = async name => JSON.parse(await readFile(new URL(`../../contracts/examples/${name}`, import.meta.url), "utf8"));
const fixture = await read("route-risk-diagnostics.json"), roads = await read("roads-preview.json");
const request = fixture.context.request;
const overrides = [{edge_id: "103", blocked: false, risk_override: 1}];

test("real API/native fixture validates model/manual segments and geometry", () => {
  assert.equal(validateDiagnostics(fixture, roads, request, overrides), fixture);
  const segment = fixture.scenario.segments.shortest[1];
  assert.equal(segment.source, "scenario"); assert.equal(segment.manual_risk, 1);
  assert.equal(segmentCollection(segment).features[0].properties.edge_id, "103");
  assert.deepEqual(segmentCollection(null).features, []);
});

test("diagnostics accepts the server default lambda while retaining explicit zero and base-only zero", () => {
  const omitted = structuredClone(request);
  delete omitted.risk_context.risk_lambda;
  assert.equal(validateDiagnostics(fixture, roads, omitted, overrides), fixture);
  const explicitZero = structuredClone(request);
  explicitZero.risk_context.risk_lambda = 0;
  assert.throws(() => validateDiagnostics(fixture, roads, explicitZero, overrides));
  const baseOnly = structuredClone(request);
  delete baseOnly.risk_context;
  assert.throws(() => validateDiagnostics(fixture, roads, baseOnly, overrides));
});

for (const [name, mutate] of [
  ["graph", d => { d.context.graph_version = "foreign"; }],
  ["model", d => { d.context.model_version = "foreign"; }],
  ["batch", d => { d.context.batch_fingerprint = ""; }],
  ["request", d => { d.context.request.risk_context.risk_lambda = 3; }],
  ["request lambda null", d => { d.context.request.risk_context.risk_lambda = null; }],
  ["scenario", d => { d.context.scenario_id = null; }],
  ["ordinal", d => { d.scenario.segments.shortest[0].ordinal = 9; }],
  ["source", d => { d.scenario.segments.shortest[1].source = "model"; }],
  ["manual", d => { d.baseline.segments.shortest[0].manual_risk = 0; }],
  ["distance", d => { d.baseline.segments.shortest[0].distance_m = 1; }],
  ["geometry", d => { d.scenario.segments.shortest[0].geometry.coordinates[0][0] += 1; }],
  ["reorder", d => { d.baseline.segments.shortest.reverse(); }],
  ["NaN", d => { d.baseline.segments.shortest[0].effective_risk = NaN; }],
]) test(`rejects ${name} drift before display`, () => {
  const value = structuredClone(fixture); mutate(value);
  assert.throws(() => validateDiagnostics(value, roads, request, overrides));
});

function server({compute = null} = {}) {
  const calls = [];
  const fetcher = async (url, options) => {
    const body = options.body && JSON.parse(options.body), path = new URL(url).pathname;
    calls.push({path, body});
    let value, result = null;
    if (path.endsWith("/roads")) value = roads;
    else if (path.endsWith("/scenarios/resolve-edges")) value = {...body, network_release_id: fixture.context.network_release_id};
    else if (path.endsWith("/scenarios")) value = {...body, id: request.scenario_id};
    else if (path.endsWith("/routes/compare-diagnostics")) {
      if (body.scenario_id && compute) return compute(body);
      value = structuredClone(fixture);
      value.context.request = structuredClone(body);
      if (value.context.request.risk_context) value.context.request.risk_context.risk_lambda ??= 2;
      value.context.scenario_id = body.scenario_id ?? null;
      if (!body.scenario_id) value.scenario = null;
      else result = "11111111-1111-4111-8111-111111111111";
    } else throw new Error(path);
    return {ok: true, status: 200, json: async () => structuredClone(value), headers: {get: () => result}};
  };
  return {calls, fetcher};
}

test("production diagnostics mode replaces the pair together and clears trace on edit/reset", async () => {
  const api = server(), controller = createScenarioWorkspace({apiUrl: "http://local/api/v1", fetcher: api.fetcher, diagnostics: true});
  const baselineRequest = {...request}; delete baselineRequest.scenario_id;
  await controller.load(baselineRequest);
  assert.equal(controller.getState().phase, "ready", controller.getState().error);
  assert.equal(controller.getState().diagnostics.scenario, null);
  controller.edit("103", false, "1");
  assert.equal(controller.getState().diagnostics, null);
  await controller.apply("Risk");
  const state = controller.getState();
  assert.equal(state.phase, "ready", state.error);
  assert.deepEqual(state.baseline, state.diagnostics.baseline.comparison);
  assert.deepEqual(state.comparison, state.diagnostics.scenario.comparison);
  assert.equal(api.calls.filter(c => c.path.endsWith("/routes/compare-diagnostics")).length, 2);
  assert.ok(!api.calls.some(c => c.path.endsWith("/routes/compare")));
  controller.reset(); assert.equal(controller.getState().diagnostics, null);
  assert.equal(controller.getState().comparison, null);
});

test("workspace load and paired scenario accept omitted lambda normalized by the server", async () => {
  const api = server();
  const controller = createScenarioWorkspace({apiUrl: "http://local/api/v1", fetcher: api.fetcher, diagnostics: true});
  const omitted = structuredClone(request);
  delete omitted.scenario_id;
  delete omitted.risk_context.risk_lambda;
  await controller.load(omitted);
  assert.equal(controller.getState().phase, "ready", controller.getState().error);
  assert.equal(controller.getState().diagnostics.context.risk_lambda, 2);
  controller.edit("103", false, "1");
  await controller.apply("Default lambda");
  const state = controller.getState();
  assert.equal(state.phase, "ready", state.error);
  assert.equal(state.diagnostics.context.request.risk_context.risk_lambda, 2);
  assert.deepEqual(state.comparison, state.diagnostics.scenario.comparison);
});

test("late paired response after reset cannot restore old trace or scenario geometry", async () => {
  let finish;
  const pending = new Promise(resolve => { finish = resolve; });
  const api = server({compute: () => pending});
  const controller = createScenarioWorkspace({apiUrl: "http://local/api/v1", fetcher: api.fetcher, diagnostics: true});
  const baselineRequest = {...request}; delete baselineRequest.scenario_id;
  await controller.load(baselineRequest); controller.edit("103", false, "1");
  const run = controller.apply("Late");
  await new Promise(resolve => setImmediate(resolve));
  controller.reset();
  finish({ok: true, status: 200, json: async () => fixture, headers: {get: () => null}});
  await run;
  assert.equal(controller.getState().diagnostics, null);
  assert.equal(controller.getState().comparison, null);
});

test("unreachable paired scenario preserves selectable baseline diagnostics and saved identity", async () => {
  let computed;
  const resultId = "11111111-1111-4111-8111-111111111111";
  const api = server({compute: body => {
    computed = structuredClone(fixture);
    computed.context.request = body;
    computed.scenario = {status: "unreachable", comparison: null, segments: {shortest: [], safest: []}};
    return {ok: true, status: 200, json: async () => computed, headers: {get: () => resultId}};
  }});
  const controller = createScenarioWorkspace({apiUrl: "http://local/api/v1", fetcher: api.fetcher, diagnostics: true});
  const baselineRequest = {...request}; delete baselineRequest.scenario_id;
  await controller.load(baselineRequest);
  controller.edit("103", true, "");
  await controller.apply("No exit");
  const state = controller.getState();
  assert.equal(state.phase, "ready", state.error);
  assert.equal(state.unreachable, true);
  assert.equal(state.resultId, resultId);
  assert.equal(state.comparison, null);
  assert.deepEqual(state.diagnostics, computed);
  assert.deepEqual(state.baseline, computed.baseline.comparison);
  assert.ok(state.diagnostics.baseline.segments.shortest.length > 0);
  assert.ok(state.diagnostics.baseline.segments.safest.length > 0);
  assert.equal(state.diagnostics.scenario.comparison, null);
  controller.reset();
  assert.equal(controller.getState().diagnostics, null);
  assert.equal(controller.getState().unreachable, false);
});
