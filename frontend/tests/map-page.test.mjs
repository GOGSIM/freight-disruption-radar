import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import * as roads from "../src/features/map/road-map.js";
import * as hazards from "../src/features/hazards/hazard-map.js";
import * as routeConfig from "../src/features/map/map-route-config.js";
import * as apiBase from "../src/api/api-base.js";

for (const mode of ["preview", "api", "eu", "invalid-url"]) test(`map entrypoint preserves overlays and fixed route context in ${mode}`, async () => {
  const html = await readFile(new URL("../src/features/map/map.html", import.meta.url), "utf8");
  class Element {
    children = []; dataset = {}; handlers = {}; textContent = ""; value = "";
    addEventListener(name, handler) { this.handlers[name] = handler; }
    setAttribute() {}
    replaceChildren() { this.children = []; this.value = ""; }
    append(...children) { this.children.push(...children); }
  }
  const elements = Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map((m) => [m[1], new Element()]));
  const document = {
    querySelector: (selector) => elements[selector.slice(1)],
    querySelectorAll: () => Object.values(elements),
    createElement: () => new Element(),
  };
  let map;
  class MapStub {
    sources = {}; layers = {}; handlers = {}; bounds = [];
    constructor() { map = this; }
    addControl() {}
    on(name, handler) { this.handlers[name] = handler; }
    addSource(id, source) { this.sources[id] = { ...source, setData(data) { this.data = data; } }; }
    getSource(id) { return this.sources[id]; }
    addLayer(layer) { this.layers[layer.id] = layer; }
    setLayoutProperty(id, key, value) { (this.layers[id].layout ??= {})[key] = value; }
    fitBounds(bounds) { this.bounds.push(bounds); }
    queryRenderedFeatures() { return []; }
    remove() { this.removed = true; }
  }
  const context = { hazard_id: mode === "preview" ? "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD" : "api-hazard",
    impact_version: mode === "preview" ? "intersects-v1" : "api-impact-v2" };
  const fixtures = { "./map-config.json": { mode: ["eu", "invalid-url"].includes(mode) ? "api" : mode, apiUrl: "/api/v1", routeContext: context,
    request: { data_pack: mode === "eu" ? "eu-nl-de-be-2024" : "dev-mini",
      origin_node_id: "1", destination_node_id: "6", risk_context: mode === "eu" ? null : context }, roadsUrl: "./roads-preview.json",
    routeUrl: "./route-comparison.json", hazardsUrl: "./hazards-preview.json",
    hazardDetailUrl: "./hazard-detail-preview.json?id={id}" } };
  for (const name of ["roads-preview.json", "route-comparison.json", "hazards-preview.json",
    "hazard-detail-preview.json", "freight-flows-preview.json"]) {
    fixtures[`./${name}`] = JSON.parse(await readFile(new URL(
      `../../contracts/examples/${name}`, import.meta.url), "utf8"));
  }
  fixtures["./freight-zones.geojson"] = JSON.parse(await readFile(new URL(
    "../../data/sample/dev-mini/freight_zones.geojson", import.meta.url), "utf8"));
  fixtures["./hazards-preview.json"].push({ ...fixtures["./hazards-preview.json"][0], id: "other-event" });
  fixtures["/api/v1/data-packs"] = [
    {id: "dev-mini", name: "Dev", status: "ready", graph_version: "dev-mini-v1"},
    {id: "eu-nl-de-be-2024", name: "EU", status: "ready", graph_version: "eu-v1"},
  ];
  fixtures["./route-presets.json"] = {};
  if (mode === "eu") {
    fixtures["./route-comparison.json"].risk_version = "eu-risk-unavailable-v1";
    fixtures["./route-comparison.json"].safest = {status: "unavailable", reason: "EU model unavailable",
      edge_ids: [], distance_m: null, weighted_risk: null, max_edge_risk: null, geometry: null};
  }
  const source = (await readFile(new URL("../src/features/map/map-page.js", import.meta.url), "utf8"))
    .replace(/^import[\s\S]*?from "\.\/road-map\.js";\r?\n/, "")
    .replace(/^import[\s\S]*?from "\.\/hazard-map\.js";\r?\n/, "")
    .replace(/^import[\s\S]*?from "\.\/map-route-config\.js";\r?\n/, "")
    .replace(/^import[^\n]*from "\.\.\/\.\.\/api\/api-base\.js";\r?\n/, "")
    .replace('await import("./maplibre-gl.mjs")', "mapLibrary");
  const fetchFixture = async (url) => {
    assert.ok(Object.hasOwn(fixtures, url), `unexpected request: ${url}`);
    return { ok: true, json: async () => structuredClone(fixtures[url]) };
  };
  const window = new EventTarget();
  await vm.runInNewContext(`(async () => { ${source} })()`, {
    ...roads, ...hazards, ...routeConfig, ...apiBase, document, window, AbortController, URLSearchParams,
    structuredClone, location: {search: mode === "invalid-url"
      ? "?data_pack=eu-nl-de-be-2024&origin=invalid&destination=50.12,8.60" : ""},
    mapLibrary: { Map: MapStub, NavigationControl: class {}, ScaleControl: class {} },
    fetch: fetchFixture,
    makeLoaders: (config) => roads.makeLoaders(config, fetchFixture),
    makeHazardLoaders: (config) => hazards.makeHazardLoaders(config, fetchFixture),
  });
  map.handlers.load();
  await new Promise(setImmediate);
  if (mode === "invalid-url") {
    await new Promise(setImmediate);
    assert.equal(elements["map-pack"].value, "eu-nl-de-be-2024");
    assert.equal(elements["map-origin"].value, "invalid");
    assert.equal(elements["map-destination"].value, "50.12,8.60");
    assert.equal(elements["map-status"].dataset.state, "error");
    assert.match(elements["map-status"].textContent, /origin_node_id must be a canonical signed int64 string/);
    assert.equal(elements["data-mode"].textContent, "API · eu-nl-de-be-2024");
    assert.equal(elements["graph-version"].textContent, "—");
    assert.equal(elements["risk-version"].textContent, "—");
    assert.equal(elements["hazards-toggle"].disabled, true);
    assert.equal(elements["freight-toggle"].disabled, true);
    assert.match(elements["map-route-note"].textContent, /Correct the endpoints/);
    for (const source of ["roads", "route", "hazards", "freight"]) {
      assert.equal(map.sources[source].data.features.length, 0, source);
    }
    return;
  }
  assert.equal(elements["map-status"].dataset.state, "ready", elements["map-status"].textContent);
  for (const sourceId of ["roads", "route", ...(mode === "eu" ? [] : ["hazards"]), ...(mode === "preview" ? ["freight"] : [])]) {
    assert.ok(map.sources[sourceId].data.features.length > 0, sourceId);
  }
  assert.equal(map.sources.route.data.features.length, mode === "eu" ? 1 : 2);
  const hide = persisted => {
    const event = new Event("pagehide"); Object.defineProperty(event, "persisted", {value: persisted});
    window.dispatchEvent(event);
  };
  hide(true); hide(true);
  assert.notEqual(map.removed, true);
  elements.retry.handlers.click();
  await new Promise(setImmediate);
  assert.equal(elements["map-status"].dataset.state, "ready");
  if (mode === "eu") {
    elements["map-pick-origin"].handlers.click();
    map.handlers.click({lngLat: {lat: 51.945, lng: 4.45}});
    assert.equal(elements["map-origin"].value, "51.945000, 4.450000");
    elements["map-pick-destination"].handlers.click();
    map.handlers.click({lngLat: {lat: 50.12, lng: 8.6}});
    assert.equal(elements["map-destination"].value, "50.120000, 8.600000");
    assert.match(elements["map-pick-status"].textContent, /Build the shortest route/);
    assert.equal(map.sources.hazards.data.features.length, 0);
    assert.equal(map.sources.freight.data.features.length, 0);
    assert.equal(elements["hazards-toggle"].disabled, true);
    assert.match(elements["map-status"].textContent, /EU risk unavailable/);
    hide(false); assert.equal(map.removed, true);
    return;
  }
  assert.equal(elements["route-hazard-id"].textContent, context.hazard_id);
  assert.equal(elements["route-impact-version"].textContent, context.impact_version);
  const routeData = map.sources.route.data;
  elements["hazard-select"].handlers.change({ target: { value: fixtures["./hazards-preview.json"][1].id } });
  await new Promise(setImmediate);
  assert.equal(map.sources.route.data, routeData);
  assert.equal(elements["route-hazard-id"].textContent, context.hazard_id);
  assert.equal(elements["route-impact-version"].textContent, context.impact_version);
  assert.match(html, /Selecting a hazard changes event details only/);
  assert.deepEqual(map.bounds.at(-1), roads.collectionBounds({ features: Object.values(map.sources)
    .flatMap((source) => source.data.features) }));
  elements["safest-route-toggle"].handlers.change({ target: { checked: false } });
  assert.equal(map.layers["safest-route"].layout.visibility, "none");
  assert.notEqual(map.layers["shortest-route"].layout.visibility, "none");
  elements["hazards-toggle"].handlers.change({ target: { checked: false } });
  assert.equal(map.layers["hazard-point"].layout.visibility, "none");
  elements["freight-toggle"].handlers.change({ target: { checked: false } });
  assert.equal(map.layers.freight.layout.visibility, "none");
  assert.notEqual(map.layers["shortest-route"].layout.visibility, "none");
  hide(false); assert.equal(map.removed, true);
});
