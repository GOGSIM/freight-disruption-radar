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
  assert.deepEqual(route.features[0].geometry, response.shortest.geometry);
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
    assert.equal(routeCollection({
      ...response,
      shortest: { ...response.shortest, edge_ids: [edgeId] },
    }, roads.graph_version).features.length, 1);
  }
  for (const edgeId of ["-0", "+1", "01", "-9223372036854775809", "9223372036854775808"]) {
    const invalidId = copy(roads); invalidId.features[0].properties.edge_id = edgeId;
    assert.throws(() => validateRoads(invalidId));
  }
});

test("shortest-only, unreachable and same-node results", () => {
  const shortestOnly = { graph_version: roads.graph_version, shortest: response.shortest };
  assert.equal(routeCollection(shortestOnly, roads.graph_version).features.length, 1);
  for (const shortest of [null, { status: "ok", distance_m: 0, edge_ids: [], geometry: null }]) {
    assert.equal(routeCollection({ ...shortestOnly, shortest }, roads.graph_version).features.length, 0);
  }
  assert.throws(() => routeCollection({
    ...shortestOnly,
    shortest: {
      status: "ok",
      distance_m: 0,
      edge_ids: [],
      geometry: { type: "LineString", coordinates: [[0, 0], [0, 0]] },
    },
  }, roads.graph_version), /zero-length/);
  assert.throws(() => routeCollection({
    ...shortestOnly,
    shortest: {
      status: "ok",
      distance_m: 1,
      edge_ids: [],
      geometry: { type: "LineString", coordinates: [[0, 0], [1, 1]] },
    },
  }, roads.graph_version), /route response/);
});

test("route draws above roads and visibility toggles include halo", () => {
  const map = fakeMap(); installLayers(map);
  assert.deepEqual(Object.keys(map.layers), ["roads", "route-halo", "route"]);
  setLayerVisible(map, "route", false);
  assert.equal(map.layers.route.layout.visibility, "none");
  assert.equal(map.layers["route-halo"].layout.visibility, "none");
  setLayerVisible(map, "route", true);
  assert.equal(map.layers.route.layout.visibility, "visible");
});

test("loading, empty, error and retry clear stale route while retaining valid roads", async () => {
  const map = fakeMap(); installLayers(map); const states = [];
  let fail = false, empty = false;
  const controller = createMapController(map, {
    roads: async () => empty ? { ...roads, features: [] } : roads,
    route: async () => { if (fail) throw new Error("offline"); return response; },
  }, (s) => states.push(s));
  await controller.reload(); assert.equal(states.at(-1).state, "ready");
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
    roads: () => ++call === 1 ? new Promise((resolve) => { resolveOld = resolve; }) : Promise.resolve(roads),
    route: async () => response,
  }, (s) => states.push(s));
  const old = controller.reload(); await controller.reload();
  resolveOld({ ...roads, features: [] }); await old;
  assert.equal(states.at(-1).state, "ready");
  assert.equal(map.sources.roads.data.features.length, 12);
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
    request: { data_pack: "osm-houston-downtown", origin_node_id: "1", destination_node_id: "2" } };
  const loaders = makeLoaders(config, fetcher);
  await loaders.roads(); await loaders.route();
  assert.equal(calls[1][1].method, "POST");
  assert.deepEqual(JSON.parse(calls[1][1].body), config.request);
  assert.throws(() => makeLoaders({ mode: "api" }));
  const offline = makeLoaders(config, async () => ({ ok: false, status: 503 }));
  await assert.rejects(offline.route(), /503/);
});
