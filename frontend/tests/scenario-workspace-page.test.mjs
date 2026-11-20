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

async function bootPage() {
  const request = await fixture("route-request.json");
  const roads = await fixture("roads-preview.json"), baseline = await fixture("route-comparison.json");
  const diagnostics = await fixture("route-risk-diagnostics.json");
  const elements = new Map(), sent = [];
  function element(id = "") {
    if (!elements.has(id)) elements.set(id, {
      value: "", checked: false, disabled: true, textContent: "", dataset: {}, children: [], handlers: {}, attributes: {},
      options: ["dev-mini", "osm-houston-downtown", "eu-nl-de-be-2024"].map(value => ({value})),
      addEventListener(event, fn) { this.handlers[event] = fn; },
      removeEventListener() {}, replaceChildren() { this.children = []; },
      append(child) { this.children.push(child); },
      setAttribute(name, value) { this.attributes[name] = value; },
      focus() { this.focused = true; },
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
    .replace(/boot\(\);\s*$/, "globalThis.testRender = render; globalThis.testState = () => controller.getState(); globalThis.testBoot = boot();");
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
  return {context, element, sent, request, roads, map};
}

test("first page boot without URL parameters uses configured ML context and enables manual risk", async () => {
  const {element, sent, request, roads, map} = await bootPage();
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

test("W15 page announces save and compute phases and keeps reset usable", async () => {
  const {context, element} = await bootPage();
  const state = context.testState();
  context.testRender({...state, phase: "saving"});
  assert.match(element("#workspace-status").textContent, /Saving an immutable scenario/i);
  assert.equal(element("#workspace-baseline").attributes["aria-busy"], "true");
  assert.equal(element("#workspace-apply").disabled, true);
  assert.equal(element("#workspace-reset").disabled, false);
  context.testRender({...state, phase: "computing"});
  assert.match(element("#workspace-status").textContent, /Calculating baseline and scenario/i);
  context.testRender(state);
  assert.equal(element("#workspace-baseline").attributes["aria-busy"], "false");
});

test("W15 result formatting preserves raw metrics and distinguishes zero and unavailable", async () => {
  const {context, element} = await bootPage();
  const state = context.testState();
  state.baseline.shortest.distance_m = 2500;
  const original = structuredClone(state);
  context.testRender(state);
  assert.equal(element("#workspace-results").children[0].children[1].textContent.replace(/\D/g, ""), "2500");
  assert.match(element("#workspace-results").children[0].children[1].textContent, / m$/);
  assert.deepEqual(state, original, "presentation must not mutate API values");
  state.baseline.shortest = {...state.baseline.shortest, distance_m: 0, weighted_risk: 0,
    max_edge_risk: 0, edge_ids: [], geometry: null};
  state.baseline.safest = {status: "unavailable", reason: "No supported model"};
  context.testRender(state);
  const rows = element("#workspace-results").children;
  assert.match(rows[0].children[0].textContent, /zero route/i);
  assert.equal(rows[0].children[1].textContent, "0 m");
  assert.match(rows[1].children[1].textContent, /No supported model/);
  assert.equal(rows[1].children[1].colSpan, 3);
});

test("W15 comparison retains metre precision across the kilometre boundary", async () => {
  const {context, element} = await bootPage();
  const state = context.testState();
  state.comparison = structuredClone(state.baseline);
  state.baseline.shortest.distance_m = 1000;
  state.comparison.shortest.distance_m = 1004;
  const original = structuredClone(state);
  context.testRender(state);
  const cells = element("#workspace-results").children;
  const baseline = cells[0].children[1].textContent;
  const scenario = cells[2].children[1].textContent;
  assert.notEqual(baseline, scenario, "a four-metre detour must remain visible");
  assert.equal(baseline.replace(/\D/g, ""), "1000");
  assert.equal(scenario.replace(/\D/g, ""), "1004");
  assert.deepEqual(state, original, "display formatting must preserve both raw distances");
  for (const metres of [999.99, 1000.01, 457684.25]) {
    state.baseline.shortest.distance_m = metres;
    context.testRender(state);
    const label = element("#workspace-results").children[0].children[1].textContent;
    assert.equal(label.replace(/\D/g, ""), String(metres).replace(/\D/g, ""));
    assert.match(label, / m$/);
    assert.equal(state.baseline.shortest.distance_m, metres);
  }
});

test("W15 opening edits is distinct from a calculated result and unreachable retains baseline", async () => {
  const {context, element} = await bootPage();
  const state = context.testState();
  state.scenario = {id: "saved", graph_version: state.roads.graph_version, network_release_id: 1};
  context.testRender(state);
  assert.match(element("#workspace-status").textContent, /Saved scenario edits loaded/i);
  context.testRender({...state, unreachable: true, error: "Route is unreachable under scenario overrides"});
  assert.match(element("#workspace-status").textContent, /Baseline remains available/i);
  assert.ok(element("#workspace-results").children.length > 0);
});

test("W15 typing another directed ID immediately replaces the previous edge controls", async () => {
  const {context, element} = await bootPage();
  const state = context.testState();
  state.overrides = [{edge_id: "101", blocked: true, risk_override: null},
    {edge_id: "103", blocked: false, risk_override: 0}];
  context.testRender(state);
  const input = element("#workspace-edge");
  input.value = "101"; input.handlers.input?.();
  assert.equal(element("#workspace-blocked").checked, true);
  input.value = "107"; input.handlers.input?.();
  assert.equal(element("#workspace-blocked").checked, false);
  assert.equal(element("#workspace-risk-override").value, "");
  input.value = "103"; input.handlers.input?.();
  assert.equal(element("#workspace-blocked").checked, false);
  assert.equal(element("#workspace-risk-override").value, "0");
});
