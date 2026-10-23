import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { validateRoads, routeCollection, collectionBounds, installLayers,
  setLayerVisible, createMapController, makeLoaders } from "../src/features/map/road-map.js";

const roads = JSON.parse(await readFile(new URL("../../contracts/examples/roads-preview.json", import.meta.url)));
const response = JSON.parse(await readFile(new URL("../../contracts/examples/route-comparison.json", import.meta.url)));
const copy = (x) => structuredClone(x);
function fakeMap() {
  const sources = {}, layers = {}, fits = [];
  return { sources, layers, fits,
    addSource(id, source) { sources[id] = { ...source, setData(data) { this.data = data; } }; },
    addLayer(layer) { layers[layer.id] = layer; },
    getSource(id) { return sources[id]; },
    setLayoutProperty(id, key, value) { (layers[id].layout ??= {})[key] = value; },
    fitBounds(bounds) { fits.push(bounds); },
  };
}

test("road preview preserves all directed CSV edges and matches route endpoints", async () => {
  validateRoads(roads);
  const csv = await readFile(new URL("../../data/sample/dev-mini/road_edges.csv", import.meta.url), "utf8");
  const rows = csv.trim().split(/\r?\n/).slice(1).map((s) => s.split(","));
  const nodesCsv = await readFile(new URL("../../data/sample/dev-mini/road_nodes.csv", import.meta.url), "utf8");
  const nodes = Object.fromEntries(nodesCsv.trim().split(/\r?\n/).slice(1).map((s) => {
    const [id, lat, lon] = s.split(","); return [id, [+lon, +lat]];
  }));
  assert.equal(roads.features.length, rows.length);
  for (const [id, from, to] of rows) assert.deepEqual(
    roads.features.find((f) => f.properties.edge_id === id).geometry.coordinates, [nodes[from], nodes[to]]);
  const route = routeCollection(response, roads.graph_version);
  assert.deepEqual(route.features.map((feature) => feature.properties.variant), ["shortest", "safest"]);
  assert.deepEqual(route.features[0].geometry, response.shortest.geometry);
  assert.deepEqual(route.features[1].geometry, response.safest.geometry);
  assert.deepEqual(collectionBounds(roads), [[-95.4, 29.75], [-95.34, 29.77]]);
});

test("rejects invalid coordinates, duplicate IDs, and mismatched snapshots", () => {
  const bad = copy(roads); bad.features[0].geometry.coordinates[0] = [181, 0];
  assert.throws(() => validateRoads(bad));
  assert.throws(() => validateRoads({ ...roads, features: [roads.features[0], roads.features[0]] }));
  assert.throws(() => routeCollection(response, "other"));
  assert.throws(() => routeCollection({ graph_version: roads.graph_version }, roads.graph_version));
  for (const edgeId of ["-9223372036854775808", "-1", "0", "9223372036854775807"]) {
    const signedId = copy(roads); signedId.features[0].properties.edge_id = edgeId;
    assert.equal(validateRoads(signedId).features[0].properties.edge_id, edgeId);
    const signedRoutes = routeCollection({
      ...response,
      shortest: { ...response.shortest, edge_ids: [edgeId] },
      safest: { ...response.safest, edge_ids: [edgeId] },
    }, roads.graph_version);
    assert.deepEqual(
      signedRoutes.features.map((feature) => feature.properties.variant),
      ["shortest", "safest"],
    );
  }
  for (const edgeId of ["-0", "+1", "01", "-9223372036854775809", "9223372036854775808"]) {
    const invalidId = copy(roads); invalidId.features[0].properties.edge_id = edgeId;
    assert.throws(() => validateRoads(invalidId));
  }
});

test("explicit unavailable, legacy unreachable and same-node results", () => {
  const unavailable = {
    status: "unavailable",
    edge_ids: [],
    distance_m: null,
    weighted_risk: null,
    max_edge_risk: null,
    geometry: null,
    reason: "risk overlay unavailable",
  };
  const shortestOnly = { ...response, safest: unavailable };
  assert.deepEqual(
    routeCollection({ ...response, safest: unavailable }, roads.graph_version).features
      .map((feature) => feature.properties.variant),
    ["shortest"],
  );
  for (const shortest of [null, {
    status: "ok",
    distance_m: 0,
    edge_ids: [],
    weighted_risk: 0,
    max_edge_risk: 0,
    geometry: null,
  }]) {
    assert.equal(routeCollection({ ...shortestOnly, shortest }, roads.graph_version).features.length, 0);
  }
  assert.equal(routeCollection({
    ...response,
    shortest: { status: "ok", distance_m: 0, edge_ids: [], weighted_risk: 0,
      max_edge_risk: 0, geometry: null },
    safest: { status: "ok", distance_m: 0, edge_ids: [], weighted_risk: 0,
      max_edge_risk: 0, geometry: null },
  }, roads.graph_version).features.length, 0);
  assert.throws(() => routeCollection({ ...response, safest: { ...unavailable, reason: "" } },
    roads.graph_version), /unavailable/);
  assert.throws(() => routeCollection({
    ...response,
    shortest: null,
    safest: { status: "ok", distance_m: 0, edge_ids: [], weighted_risk: 0,
      max_edge_risk: 0, geometry: null },
  }, roads.graph_version), /without a shortest/);
  assert.throws(() => routeCollection({
    ...shortestOnly,
    shortest: {
      status: "ok",
      distance_m: 0,
      edge_ids: [],
      weighted_risk: 0,
      max_edge_risk: 0,
      geometry: { type: "LineString", coordinates: [[0, 0], [0, 0]] },
    },
  }, roads.graph_version), /zero-length/);
  assert.throws(() => routeCollection({
    ...shortestOnly,
    shortest: {
      status: "ok",
      distance_m: 1,
      edge_ids: [],
      weighted_risk: 0,
      max_edge_risk: 0,
      geometry: { type: "LineString", coordinates: [[0, 0], [1, 1]] },
    },
  }, roads.graph_version), /route response/);
});

test("map and dashboard both reject missing or null safest instead of hiding a broken comparison", async () => {
  const { validateRouteComparisonResponse } = await import("../src/features/routing/route-planner.js");
  for (const safest of [undefined, null]) {
    const invalid = { ...response, safest };
    if (safest === undefined) delete invalid.safest;
    assert.throws(() => routeCollection(invalid, roads.graph_version), /safest/);
    assert.throws(() => validateRouteComparisonResponse(invalid));
    assert.throws(() => routeCollection({ ...invalid, shortest: null }, roads.graph_version), /safest/);
  }
});

test("missing safest clears previous route geometry and reports an error while preserving roads", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let payload = response;
  const controller = createMapController(map, {
    roads: async () => roads, route: async () => payload,
  }, (state) => states.push(state));
  await controller.reload();
  assert.equal(states.at(-1).state, "ready");
  assert.equal(map.sources.route.data.features.length, 2);
  payload = { ...response };
  delete payload.safest;
  await controller.reload();
  assert.equal(states.at(-1).state, "error");
  assert.match(states.at(-1).message, /safest/);
  assert.equal(map.sources.route.data.features.length, 0);
  assert.equal(map.sources.roads.data.features.length, roads.features.length);
});

test("map and dashboard reject missing, blank or non-string risk snapshot metadata", async () => {
  const { validateRouteComparisonResponse } = await import("../src/features/routing/route-planner.js");
  const map = fakeMap(); installLayers(map); const states = [];
  let payload = response;
  const controller = createMapController(map, {
    roads: async () => roads, route: async () => payload,
  }, (state) => states.push(state));
  for (const riskVersion of [undefined, null, "", " \t", 7, false, [], {}]) {
    payload = response;
    await controller.reload();
    assert.equal(states.at(-1).state, "ready");
    assert.equal(map.sources.route.data.features.length, 2);

    payload = { ...response, risk_version: riskVersion };
    if (riskVersion === undefined) delete payload.risk_version;
    assert.throws(() => routeCollection(payload, roads.graph_version), /risk.*version/i);
    assert.throws(() => validateRouteComparisonResponse(payload), /metadata/);
    assert.throws(() => routeCollection({ ...payload, shortest: null, safest: {
      status: "unavailable", edge_ids: [], distance_m: null, weighted_risk: null,
      max_edge_risk: null, geometry: null, reason: "unreachable",
    } }, roads.graph_version), /risk.*version/i);
    await controller.reload();
    assert.equal(states.at(-1).state, "error");
    assert.match(states.at(-1).message, /risk.*version/i);
    assert.equal(states.at(-1).riskVersion, undefined);
    assert.equal(map.sources.route.data.features.length, 0);
    assert.equal(map.sources.roads.data.features.length, roads.features.length);
  }
  payload = response;
  await controller.reload();
  assert.equal(states.at(-1).state, "ready");
  assert.equal(states.at(-1).riskVersion, response.risk_version);
});

test("shortest and safest use independent solid and dashed layers", () => {
  const map = fakeMap(); installLayers(map);
  assert.deepEqual(Object.keys(map.layers), [
    "roads",
    "shortest-route-halo",
    "shortest-route",
    "safest-route-halo",
    "safest-route",
  ]);
  assert.deepEqual(map.layers["shortest-route"].filter, ["==", ["get", "variant"], "shortest"]);
  assert.equal(map.layers["shortest-route"].paint["line-dasharray"], undefined);
  assert.deepEqual(map.layers["safest-route"].filter, ["==", ["get", "variant"], "safest"]);
  assert.deepEqual(map.layers["safest-route"].paint["line-dasharray"], [2, 1.5]);
  setLayerVisible(map, "shortest", false);
  assert.equal(map.layers["shortest-route"].layout.visibility, "none");
  assert.equal(map.layers["shortest-route-halo"].layout.visibility, "none");
  assert.equal(map.layers["safest-route"].layout?.visibility, undefined);
  setLayerVisible(map, "safest", false);
  assert.equal(map.layers["safest-route"].layout.visibility, "none");
  setLayerVisible(map, "route", true);
  assert.equal(map.layers["shortest-route"].layout.visibility, "visible");
  assert.equal(map.layers["safest-route"].layout.visibility, "visible");
  assert.throws(() => setLayerVisible(map, "unknown", true), /Unknown map layer/);
});

test("loading, empty, error and retry clear stale route while retaining valid roads", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let fail = false, empty = false;
  const controller = createMapController(map, {
    roads: async () => empty ? { ...roads, features: [] } : roads,
    route: async () => { if (fail) throw new Error("offline"); return response; },
  }, (s) => states.push(s));
  await controller.reload(); assert.equal(states.at(-1).state, "ready");
  assert.match(states.at(-1).message, /shortest 3,000 m · weighted risk 34\.3%/);
  assert.match(states.at(-1).message, /safest 3,600 m · weighted risk 17\.7%/);
  assert.equal(states.at(-1).riskVersion, response.risk_version);
  fail = true; await controller.reload(); assert.equal(states.at(-1).state, "error");
  assert.equal(map.sources.route.data.features.length, 0);
  assert.equal(map.sources.roads.data.features.length, 12);
  fail = false; await controller.reload(); assert.equal(states.at(-1).state, "ready");
  empty = true; await controller.reload(); assert.equal(states.at(-1).state, "empty");
  assert.equal(map.sources.route.data.features.length, 0);
  assert.equal(map.sources.roads.data.features.length, 0);
  assert.equal(states[0].state, "loading");
});

test("late response from earlier reload cannot replace current map", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let resolveOld, call = 0;
  const controller = createMapController(map, {
    roads: () => {
      if (++call !== 1) return Promise.resolve(roads);
      return new Promise((resolve) => { resolveOld = resolve; });
    },
    route: async () => response,
  }, (s) => states.push(s));
  const old = controller.reload(); await controller.reload();
  resolveOld({ ...roads, features: [] }); await old;
  assert.equal(states.at(-1).state, "ready");
  assert.equal(map.sources.roads.data.features.length, 12);
});

test("late route response from an earlier reload cannot replace both current variants", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let resolveOldRoute, routeCalls = 0;
  const stale = copy(response);
  stale.shortest.geometry.coordinates[0] = [-100, 30];
  const controller = createMapController(map, {
    roads: async () => roads,
    route: () => {
      routeCalls += 1;
      if (routeCalls === 1) {
        return new Promise((resolve) => { resolveOldRoute = resolve; });
      }
      return Promise.resolve(response);
    },
  }, (state) => states.push(state));

  const old = controller.reload();
  while (routeCalls === 0) await Promise.resolve();
  await controller.reload();
  resolveOldRoute(stale);
  await old;

  assert.equal(states.at(-1).state, "ready");
  assert.deepEqual(map.sources.route.data.features[0].geometry, response.shortest.geometry);
  assert.deepEqual(
    map.sources.route.data.features.map((feature) => feature.properties.variant),
    ["shortest", "safest"],
  );
});

test("fit uses a common bounds frame for roads and both route variants", async () => {
  const map = fakeMap(); installLayers(map);
  const extended = copy(response);
  extended.safest.geometry.coordinates[1] = [-95.45, 29.8];
  const controller = createMapController(map, {
    roads: async () => roads,
    route: async () => extended,
  }, () => {});

  await controller.reload();

  assert.deepEqual(map.fits.at(-1), [[-95.45, 29.75], [-95.34, 29.8]]);
  assert.deepEqual(map.sources.route.data.features.map((feature) => feature.properties.variant), [
    "shortest",
    "safest",
  ]);
});

test("graph version follows displayed roads during route loading, errors and empty results", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let rejectRoute;
  let mode = "route-error";
  const controller = createMapController(map, {
    roads: async () => {
      if (mode === "road-error") throw new Error("Road request failed");
      return mode === "empty" ? { ...roads, features: [] } : roads;
    },
    route: () => new Promise((resolve, reject) => { rejectRoute = reject; }),
  }, (state) => states.push(state));
  const pending = controller.reload();
  await Promise.resolve();
  assert.equal(states.at(-1).message, "Roads loaded. Loading route…");
  assert.equal(states.at(-1).graphVersion, roads.graph_version);
  rejectRoute(new Error("Route request failed"));
  await pending;
  assert.equal(states.at(-1).state, "error");
  assert.equal(states.at(-1).graphVersion, roads.graph_version);
  assert.equal(map.sources.roads.data.features.length, roads.features.length);
  mode = "empty";
  await controller.reload();
  assert.equal(states.at(-1).state, "empty");
  assert.equal(states.at(-1).graphVersion, roads.graph_version);
  mode = "road-error";
  const failed = controller.reload();
  assert.equal(states.at(-1).graphVersion, undefined);
  await failed;
  assert.equal(states.at(-1).state, "error");
  assert.equal(states.at(-1).graphVersion, undefined);
  assert.equal(map.sources.roads.data.features.length, 0);
});

test("API adapter sends explicit POST request and never falls back to mock", async () => {
  const calls = [];
  const fetcher = async (...args) => { calls.push(args); return { ok: true, json: async () => response }; };
  const config = { mode: "api", roadsUrl: "/roads", routeUrl: "/routes/compare",
    request: { data_pack: "osm-houston-downtown", origin_node_id: "1", destination_node_id: "2",
      risk_context: { hazard_id: "real-hazard", impact_version: "intersects-v1", risk_lambda: 2 } } };
  const loaders = makeLoaders(config, fetcher);
  await loaders.roads(); await loaders.route();
  assert.equal(calls[1][1].method, "POST");
  assert.deepEqual(JSON.parse(calls[1][1].body), config.request);
  assert.throws(() => makeLoaders({ mode: "api" }));
  for (const risk_lambda of [-1, "2", null, Infinity]) {
    assert.throws(() => makeLoaders({ ...config, request: { ...config.request,
      risk_context: { ...config.request.risk_context, risk_lambda } } }), /risk_lambda/);
  }
  assert.throws(() => makeLoaders({ ...config, request: { ...config.request, risk_context: null } }),
    /risk_context/);
  assert.throws(() => makeLoaders({ ...config, request: { ...config.request, risk_lambda: 2 } }),
    /inside risk_context/);
  const nestedRequest = { data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6",
    risk_context: { hazard_id: "hazard-1", impact_version: "v1", risk_lambda: 0 } };
  const nested = makeLoaders({ ...config, request: nestedRequest }, fetcher);
  await nested.route();
  assert.deepEqual(JSON.parse(calls.at(-1)[1].body), nestedRequest);
  const offline = makeLoaders(config, async () => ({ ok: false, status: 503 }));
  await assert.rejects(offline.route(), /503/);
});
