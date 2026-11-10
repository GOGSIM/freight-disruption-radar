import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import { createScenarioWorkspace, workspaceLink, readWorkspaceLink } from "../src/features/scenarios/scenario-workspace.js";
import { requestForInputs, endpointInput } from "../src/features/map/map-route-config.js";
import { routeCollection, collectionBounds, emptyCollection } from "../src/features/map/road-map.js";
import { validateRouteRequest } from "../src/features/routing/route-planner.js";

const fixture = async file => JSON.parse(await readFile(new URL(`../../contracts/examples/${file}`, import.meta.url), "utf8"));

test("first page boot without URL parameters uses configured ML context and enables manual risk", async () => {
  const request = await fixture("route-request.json");
  const roads = await fixture("roads-preview.json"), baseline = await fixture("route-comparison.json");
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
    const payload = url === "./scenario-workspace-config.json"
      ? {apiUrl: "http://localhost/api/v1", request}
      : url.includes("/roads?") ? roads : baseline;
    return {ok: true, status: 200, json: async () => structuredClone(payload), headers: {get: () => null}};
  };
  class MapStub { addControl() {} on() {} isStyleLoaded() { return false; } remove() {} }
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
    testMaplibre: {Map: MapStub, NavigationControl: class {}},
  });
  vm.runInContext(source, context);
  await context.testBoot;
  const posted = sent.find(call => call.url.endsWith("/routes/compare"));
  assert.ok(posted, element("#workspace-status").textContent);
  assert.deepEqual(posted.body.risk_context, request.risk_context);
  assert.equal(element("#workspace-use-risk").checked, true);
  assert.equal(element("#workspace-risk").disabled, false);
  assert.equal(element("#workspace-risk-override").disabled, false);
  assert.equal(element("#workspace-inputs").disabled, false);
});
