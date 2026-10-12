import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { hazardCollection, validateDetail, freightCollection, installHazardLayers,
  setOverlayVisible, makeHazardLoaders, createHazardController, mountHazardView } from "../src/features/hazards/hazard-map.js";
import { collectionBounds } from "../src/features/map/road-map.js";

const fixture = async (name) => JSON.parse(await readFile(new URL(`../../${name}`, import.meta.url)));
const events = await fixture("contracts/examples/hazards.json");
const detail = await fixture("contracts/examples/hazard-detail.json");
const demoState = await fixture("contracts/examples/demo-state.json");
const detailEvent = events.find((event) => event.id === detail.id);
const zones = await fixture("data/sample/dev-mini/freight_zones.geojson");
const flows = await fixture("contracts/examples/freight-flows-preview.json");
const copy = structuredClone;
function setup(overrides = {}) {
  const sources = {}, layers = {}, states = [], details = [], lists = [];
  const map = { sources, layers,
    addSource(id, source) { sources[id] = { ...source, setData(data) { this.data = data; } }; },
    addLayer(layer) { layers[layer.id] = layer; }, getSource(id) { return sources[id]; },
    setLayoutProperty(id, key, value) { (layers[id].layout ??= {})[key] = value; },
  };
  installHazardLayers(map);
  const controller = createHazardController(map, {
    hazards: async () => events, detail: async () => detail,
    freight: async () => freightCollection(zones, flows), ...overrides,
  }, { status: (state, message) => states.push({ state, message }),
    events: (value) => lists.push(value), detail: (value) => details.push(value), freight() {} });
  return { map, states, details, lists, controller };
}

test("hazards agree with dev-mini and preserve IDs, geometry and unknown values", async () => {
  const expected = await fixture("data/sample/dev-mini/hazards.geojson");
  assert.ok(detailEvent);
  assert.deepEqual(detailEvent.geometry, expected.features[0].geometry);
  assert.equal(validateDetail(detail, detailEvent.id), detail);
  const nullable = { ...events[0], end_at: null, severity: null, id: "9223372036854775807" };
  assert.equal(hazardCollection([nullable]).features[0].id, nullable.id);
  for (const geometry of [{ type: "Point", coordinates: [0, 0] },
    { type: "LineString", coordinates: [[0, 0], [1, 1]] },
    { type: "MultiPolygon", coordinates: [events[0].geometry.coordinates] }]) {
    assert.deepEqual(hazardCollection([{ ...nullable, geometry }]).features[0].geometry, geometry);
  }
});

test("reject malformed geometry, duplicate events, bad dates and mismatched detail", () => {
  assert.throws(() => hazardCollection([...events, ...events]), /Duplicate/);
  for (const patch of [{ severity: NaN }, { severity: -1 }, { start_at: "2026-01-01" },
    { end_at: "2026-01-01T00:00Z" }, { geometry: { type: "Point", coordinates: [181, 0] } },
    { geometry: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1]]] } }]) {
    assert.throws(() => hazardCollection([{ ...events[0], ...patch }]));
  }
  assert.throws(() => validateDetail(detail, "other"));
  assert.throws(() => validateDetail({ ...detail, confidence: null }, detail.id));
  assert.throws(() => validateDetail({ ...detail, source: " " }, detail.id));
});

test("freight layer uses original zones and totals without inventing routes", () => {
  const data = freightCollection(zones, flows);
  assert.deepEqual(data.features.map((f) => f.geometry), zones.features.map((f) => f.geometry));
  assert.equal(data.features[0].properties.outbound_tonnage, 150000);
  assert.equal(data.features[1].properties.outbound_tonnage, 0);
  assert.deepEqual(collectionBounds(data), [[-95.405, 29.745], [-95.335, 29.755]]);
  assert.deepEqual(collectionBounds({ features: [{ geometry: { type: "Point", coordinates: [10, 20] } }] }), [[10, 20], [10, 20]]);
  assert.equal(zones.features[0].properties.outbound_tonnage, undefined);
  const bad = copy(flows); bad.flows[0].origin = "absent";
  assert.throws(() => freightCollection(zones, bad));
});

test("point has a marker only, area and line layers filter by geometry, toggles cover all parts", () => {
  const { map } = setup();
  assert.deepEqual(map.layers["hazard-area"].filter, ["==", "$type", "Polygon"]);
  assert.equal(map.layers["hazard-point"].type, "circle");
  setOverlayVisible(map, "hazards", false);
  for (const id of ["hazard-area", "hazard-outline", "hazard-line", "hazard-point"]) {
    assert.equal(map.layers[id].layout.visibility, "none");
  }
  setOverlayVisible(map, "freight", false);
  assert.equal(map.layers["freight-outline"].layout.visibility, "none");
});

test("reload clears selection; errors and empty result do not leave stale hazards", async () => {
  let result = events, offline = false;
  const { map, states, details, controller } = setup({ hazards: async () => {
    if (offline) throw new Error("offline"); return result;
  } });
  await controller.reload(); await controller.select(detail.id);
  assert.equal(details.at(-1).state, "ready");
  offline = true; await controller.reload();
  assert.equal(states.at(-1).state, "error");
  assert.equal(map.sources.hazards.data.features.length, 0);
  assert.equal(details.at(-1), null);
  assert.equal(map.sources.freight.data.features.length, 2);
  offline = false; result = []; await controller.reload();
  assert.equal(states.at(-1).state, "empty");
  result = events; await controller.reload(); assert.equal(states.at(-1).state, "ready");
});

test("late list and detail responses cannot replace newer selection or reload", async () => {
  let finishList, finishDetail, calls = 0;
  const { map, details, controller } = setup({
    hazards: () => ++calls === 1 ? new Promise((resolve) => { finishList = resolve; }) : Promise.resolve(events),
    detail: () => new Promise((resolve) => { finishDetail = resolve; }),
  });
  const old = controller.reload(); await controller.reload(); finishList([]); await old;
  assert.equal(map.sources.hazards.data.features.length, events.length);
  const pending = controller.select(detail.id); await controller.select(""); finishDetail(detail); await pending;
  assert.equal(details.at(-1), null);
  const next = controller.select(detail.id); await controller.reload(); finishDetail(detail); await next;
  assert.equal(details.at(-1), null);
  const last = controller.select(detail.id); controller.dispose(); finishDetail(detail); await last;
  assert.notEqual(details.at(-1)?.state, "ready");
});

test("detail failure can be retried without losing hazard geometry", async () => {
  let fail = true;
  const { map, details, controller } = setup({ detail: async () => { if (fail) throw new Error("503"); return detail; } });
  await controller.reload(); await controller.select(detail.id);
  assert.equal(details.at(-1).state, "error");
  assert.equal(map.sources.hazards.data.features.length, events.length);
  fail = false; await controller.select(detail.id); assert.equal(details.at(-1).state, "ready");
});

test("API adapter preserves query scope, encodes IDs and has no preview fallback", async () => {
  const calls = [];
  const loaders = makeHazardLoaders({ mode: "api", hazardsUrl: "/hazards?type=flood",
    hazardDetailUrl: "/hazards/{id}" }, async (url) => { calls.push(url); return { ok: true, json: async () => [] }; });
  await loaders.hazards(); await loaders.detail("a/b?");
  assert.deepEqual(calls, ["/hazards?type=flood", "/hazards/a%2Fb%3F"]);
  assert.equal(loaders.freight, null);
  await assert.rejects(makeHazardLoaders({ mode: "api" }).hazards(), /not configured/);
  const offline = makeHazardLoaders({ mode: "api", hazardsUrl: "/hazards" }, async () => ({ ok: false, status: 503 }));
  await assert.rejects(offline.hazards(), /503/);
});

test("preview adapter loads the detail matching every selected hazard", async () => {
  const calls = [];
  const loaders = makeHazardLoaders({ mode: "preview" }, async (url) => {
    calls.push(url);
    return { ok: true, json: async () => copy(demoState) };
  });
  for (const event of events) {
    const selected = await loaders.detail(event.id);
    assert.deepEqual(selected, demoState.hazards.find((candidate) => candidate.id === event.id));
  }
  assert.deepEqual(calls, events.map(() => "./demo-state.json"));
  await assert.rejects(loaders.detail("dev-mini:missing:event"), /not found/);
});

test("card renders external source as text, with explicit confidence and unknown end", () => {
  class Element {
    children = []; dataset = {}; textContent = "";
    replaceChildren() { this.children = []; }
    append(...nodes) { this.children.push(...nodes); }
    setAttribute() {}
    set innerHTML(_) { throw new Error("Unsafe HTML assignment"); }
  }
  const nodes = Object.fromEntries(["hazard-select", "hazard-detail", "hazard-detail-retry", "hazard-status", "freight-status"].map((id) => [id, new Element()]));
  const root = { querySelector: (selector) => nodes[selector.slice(1)], createElement: () => new Element() };
  const view = mountHazardView(root);
  view.detail(null);
  assert.equal(nodes["hazard-detail-retry"].disabled, true);
  view.events(events);
  const source = '<img src=x onerror="alert(1)">';
  view.detail({ state: "ready", data: { ...detail, source, end_at: null }, geometryType: "Point" });
  const values = nodes["hazard-detail"].children[0].children.map((e) => e.textContent);
  assert.ok(values.includes(source));
  assert.ok(values.includes("Unknown"));
  assert.ok(values.includes(`${(detail.confidence * 100).toFixed(1)}% (geometry quality)`));
  assert.ok(values.includes("Point marker; impact area is unknown"));
  assert.equal(nodes["hazard-detail-retry"].disabled, false);
});
