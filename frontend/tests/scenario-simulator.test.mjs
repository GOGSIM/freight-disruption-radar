import assert from "node:assert/strict";
import { test } from "node:test";

import { clearRouteDisplay, endpoint, makeRouteRequest, runRouteComparison, runScenarioSave } from "../src/features/scenario-simulator/simulator-core.js";

test("scenario route request keeps signed node IDs and explicit scenario identity", () => {
  assert.deepEqual(makeRouteRequest("dev-mini", "1", "-6", "scenario-id"), {
    data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "-6",
    scenario_id: "scenario-id",
  });
});

test("scenario route request accepts WGS84 coordinates without coercing blanks", () => {
  assert.deepEqual(endpoint("origin", "51.94, 4.435"), {
    origin: {lat: 51.94, lon: 4.435},
  });
  for (const raw of ["", " , ", "91, 0", "1, 181", "1, NaN", "1, 2, 3"]) {
    assert.throws(() => endpoint("origin", raw));
  }
});

test("clearing selection while baseline is pending skips the scenario request", async () => {
  let resolveBaseline;
  let current = true;
  const sent = [];
  const shown = [];
  const comparison = runRouteComparison(
    request => {
      sent.push(request);
      return new Promise(resolve => { resolveBaseline = resolve; });
    },
    {scenario_id: null}, {scenario_id: "saved-id"},
    () => current,
    result => shown.push(result), result => shown.push(result),
  );
  current = false;
  resolveBaseline({body: "baseline"});
  assert.equal(await comparison, false);
  assert.deepEqual(sent, [{scenario_id: null}]);
  assert.deepEqual(shown, []);
});

test("changing selection while scenario is pending ignores its response", async () => {
  let resolveScenario;
  let current = true;
  const sent = [];
  const shown = [];
  const comparison = runRouteComparison(
    request => {
      sent.push(request);
      return request.scenario_id === null
        ? Promise.resolve({body: "baseline"})
        : new Promise(resolve => { resolveScenario = resolve; });
    },
    {scenario_id: null}, {scenario_id: "saved-id"},
    () => current,
    result => shown.push(result.body), result => shown.push(result.body),
  );
  await Promise.resolve();
  current = false;
  resolveScenario({body: "scenario"});
  assert.equal(await comparison, false);
  assert.deepEqual(sent, [{scenario_id: null}, {scenario_id: "saved-id"}]);
  assert.deepEqual(shown, ["baseline"]);
});

test("unreachable scenario B removes the route geometry left by successful scenario A", async () => {
  const sources = {
    baseline: {setData(data) { this.data = data; }},
    scenario: {setData(data) { this.data = data; }},
  };
  const labels = {baseline: {textContent: ""}, scenario: {textContent: ""}};
  const map = {getSource: target => sources[target]};
  const document = {querySelector: selector => labels[selector.slice(1)]};
  const clearRoutes = () => {
    clearRouteDisplay("baseline", map, document);
    clearRouteDisplay("scenario", map, document);
  };
  const line = {type: "LineString", coordinates: [[0, 0], [1, 1]]};
  const show = target => ({body}) => {
    sources[target].setData(body);
    labels[target].textContent = "Маршрут готов";
  };
  const send = request => request.scenario_id === "B"
    ? Promise.reject(new Error("unreachable"))
    : Promise.resolve({body: line});

  await runRouteComparison(send, {scenario_id: null}, {scenario_id: "A"},
    () => true, show("baseline"), show("scenario"), clearRoutes);
  assert.deepEqual(sources.scenario.data, line);

  await assert.rejects(runRouteComparison(send, {scenario_id: null}, {scenario_id: "B"},
    () => true, show("baseline"), show("scenario"), clearRoutes), /unreachable/);
  assert.deepEqual(sources.scenario.data, {type: "FeatureCollection", features: []});
  assert.equal(labels.scenario.textContent, "—");
});

test("clearing selection while edge resolution is pending prevents scenario creation", async () => {
  let resolveEdges;
  let current = true;
  const created = [];
  const shown = [];
  const selection = {data_pack: "dev-mini", graph_version: "v1", edge_ids: ["101"], polygon: null};
  const saving = runScenarioSave(
    () => new Promise(resolve => { resolveEdges = resolve; }),
    request => { created.push(request); return Promise.resolve({id: "saved-id"}); },
    selection, "Snapshot name", () => current,
    (...result) => shown.push(result),
  );
  current = false;
  resolveEdges({edge_ids: ["101"], graph_version: "v1", network_release_id: 1});
  assert.equal(await saving, false);
  assert.deepEqual(created, []);
  assert.deepEqual(shown, []);
});

test("clearing selection while scenario creation is pending ignores its response", async () => {
  let resolveSave;
  let current = true;
  const created = [];
  const shown = [];
  const saving = runScenarioSave(
    () => Promise.resolve({edge_ids: ["101"], graph_version: "v1", network_release_id: 1}),
    request => {
      created.push(request);
      return new Promise(resolve => { resolveSave = resolve; });
    },
    {data_pack: "dev-mini", graph_version: "v1", edge_ids: ["101"], polygon: null},
    "Snapshot name", () => current,
    (...result) => shown.push(result),
  );
  await Promise.resolve();
  current = false;
  resolveSave({id: "saved-id"});
  assert.equal(await saving, false);
  assert.deepEqual(created, [{
    name: "Snapshot name", data_pack: "dev-mini", graph_version: "v1", network_release_id: 1,
    overrides: [{edge_id: "101", blocked: true}],
  }]);
  assert.deepEqual(shown, []);
});
