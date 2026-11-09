import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import { createScenarioWorkspace, workspaceLink, readWorkspaceLink } from "../src/features/scenarios/scenario-workspace.js";
import { requestForInputs, endpointInput } from "../src/features/map/map-route-config.js";
import { routeCollection, collectionBounds, emptyCollection } from "../src/features/map/road-map.js";
import { validateRouteRequest } from "../src/features/routing/route-planner.js";
import { segmentCollection } from "../src/features/routing/risk-segments.js";

const fixture = async file => JSON.parse(await readFile(new URL(`../../contracts/examples/${file}`, import.meta.url), "utf8"));

test("first page boot without URL parameters uses configured ML context and enables manual risk", async () => {
  const request = await fixture("route-request.json");
  const roads = await fixture("roads-preview.json"), baseline = await fixture("route-comparison.json");
  const diagnostics = await fixture("route-risk-diagnostics.json");
  const elements = new Map(), sent = [];
  function element(id = "") {
    if (!elements.has(id)) elements.set(id, {
      value: "", checked: false, disabled: true, textContent: "", dataset: {}, children: [], handlers: {},
      options: ["dev-mini", "osm-houston-downtown", "eu-nl-de-be-2024"].map(value => ({value})),
      addEventListener(event, fn) { this.handlers[event] = fn; },
      removeEventListener() {}, replaceChildren() { this.children = []; },
      append(child) { this.children.push(child); },
    });
    return elements.get(id);
  }
  const document = {querySelector: element, createElement: () => element(`created-${elements.size}`)};
  const fetcher = async (url, options = {}) => {
    const body = options.body && JSON.parse(options.body);
    sent.push({url, body});
    let payload = url === "./scenario-workspace-config.json"
      ? {apiUrl: "http://localhost/api/v1", request}
      : url.includes("/roads?") ? roads : baseline;
    if (url.endsWith("/routes/compare-diagnostics")) {
      payload = structuredClone(diagnostics); payload.scenario = null;
      Object.assign(payload.context, {scenario_id: null, request: body,
        hazard_id: body.risk_context.hazard_id, impact_version: body.risk_context.impact_version});
    }
    return {ok: true, status: 200, json: async () => structuredClone(payload), headers: {get: () => null}};
  };
  let map;
  class MapStub {
    constructor() { map = this; this.events = {}; this.sources = new Map(); this.loaded = true; }
    addControl() {} addLayer() {} fitBounds() {} remove() {}
    on(event, ...args) { this.events[event] = args.at(-1); }
    isStyleLoaded() { return this.loaded; }
    addSource(id, initial) {
      this.sources.set(id, {data: initial.data, setData: data => {
        this.loaded = false; this.sources.get(id).data = data;
      }});
    }
    getSource(id) { return this.sources.get(id); }
  }
  const window = {location: {href: "http://localhost/scenario-workspace.html"},
    history: {replaceState() {}}, addEventListener() {}, removeEventListener() {}};
  const source = (await readFile(new URL("../src/features/scenarios/scenario-workspace-page.js", import.meta.url), "utf8"))
    .replace(/^import .*;\r?\n/gm, "")
    .replace('const maplibre = await import("./maplibre-gl.mjs");', "const maplibre = testMaplibre;")
    .replace(/boot\(\);\s*$/, "globalThis.testBoot = boot();");
  const context = vm.createContext({document, window, fetch: fetcher, URL, URLSearchParams,
    AbortController, structuredClone,
    createScenarioWorkspace: options => createScenarioWorkspace({...options, fetcher}),
    workspaceLink, readWorkspaceLink,
    requestForInputs, endpointInput, routeCollection, collectionBounds, emptyCollection, validateRouteRequest,
    segmentCollection,
    testMaplibre: {Map: MapStub, NavigationControl: class {}},
  });
  vm.runInContext(source, context);
  await context.testBoot;
  const posted = sent.find(call => call.url.endsWith("/routes/compare-diagnostics"));
  assert.ok(posted, element("#workspace-status").textContent);
  assert.deepEqual(posted.body.risk_context, request.risk_context);
  assert.equal(element("#workspace-use-risk").checked, true);
  assert.equal(element("#workspace-risk").disabled, false);
  assert.equal(element("#workspace-risk-override").disabled, false);
  assert.equal(element("#workspace-inputs").disabled, false);
  map.events.load();
  assert.equal(map.isStyleLoaded(), false, "setData starts source loading asynchronously");
  assert.equal(map.getSource("workspace-roads").data.features.length, roads.features.length);
  assert.ok(map.getSource("workspace-baseline").data.features.length > 0,
    "selected-source update must not prevent baseline geometry from rendering");
});
