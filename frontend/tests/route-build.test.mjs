import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import { validateRouteComparisonResponse } from "../src/features/routing/route-planner.js";

const root = fileURLToPath(new URL("../", import.meta.url));
const fixture = JSON.parse(await readFile(new URL(
  "../../contracts/examples/route-request.json", import.meta.url), "utf8"));

function build(overrides = {}) {
  const env = { ...process.env };
  for (const name of ["VITE_MAP_ROUTE_REQUEST", "VITE_ROUTE_RISK_LAMBDA", "VITE_MAP_ROADS_URL"]) {
    delete env[name];
  }
  return spawnSync(process.execPath, ["scripts/build.mjs"], {
    cwd: root, env: { ...env, VITE_MAP_MODE: "api", ...overrides }, encoding: "utf8",
  });
}

async function assertSharedRequest(expected) {
  const html = await readFile(new URL("../dist/learning-demo.html", import.meta.url), "utf8");
  const config = JSON.parse(await readFile(new URL("../dist/map-config.json", import.meta.url), "utf8"));
  const body = html.match(/body: JSON\.stringify\((\{[^\r\n]+\})\),/);
  assert.ok(body, "dashboard must embed the configured route request");
  assert.deepEqual(JSON.parse(body[1]), expected);
  assert.deepEqual(config.request, expected);
  assert.deepEqual(config.routeContext, expected.risk_context);
  assert.equal(new URL(config.roadsUrl, "http://localhost").searchParams.get("data_pack"), expected.data_pack);
  assert.equal(Object.hasOwn(config.request, "risk_lambda"), false);
}

test("legacy scenario entries open the unified shell and package the immutable workspace core", async () => {
  const result = build({ VITE_ROUTE_RISK_LAMBDA: "0" });
  assert.equal(result.status, 0, result.stderr);
  const config = JSON.parse(await readFile(new URL("../dist/scenarios-config.json", import.meta.url), "utf8"));
  assert.deepEqual(config.request, { ...fixture,
    risk_context: { ...fixture.risk_context, risk_lambda: 0 } });
  const html = await readFile(new URL("../dist/scenarios.html", import.meta.url), "utf8");
  const script = await readFile(new URL("../dist/scenarios.js", import.meta.url), "utf8");
  assert.match(html, /legacy-adapter\.js/);
  assert.match(script, /from "\.\/route-planner\.js"/);
  assert.doesNotMatch(script, /from "\.\.\/routing\//);
  assert.match(script, /Scenario simulation is unavailable/);
  const workspace = await readFile(new URL("../dist/scenario-workspace.html", import.meta.url), "utf8");
  const workspaceScript = await readFile(new URL("../dist/scenario-workspace-page.js", import.meta.url), "utf8");
  const workspaceCore = await readFile(new URL("../dist/scenario-workspace.js", import.meta.url), "utf8");
  assert.match(workspace, /legacy-adapter\.js/);
  assert.match(await readFile(new URL("../dist/index.html", import.meta.url), "utf8"), /u-scenarios-view/);
  assert.doesNotMatch(workspaceScript + workspaceCore, /from "\.\.\/(map|routing)\//);
  assert.match(workspaceScript, /\.\/maplibre-gl\.mjs/);
  assert.match(await readFile(new URL("../src/features/scenarios/workspace.html", import.meta.url), "utf8"), /workspace-segments/);
  const riskSegments = await readFile(new URL("../dist/risk-segments.js", import.meta.url), "utf8");
  assert.match(workspaceCore, /from "\.\/risk-segments.js"/);
  assert.match(riskSegments, /from "\.\/road-map.js"/);
  assert.doesNotMatch(riskSegments, /from "\.\.\//);
  const workspaceConfig = JSON.parse(await readFile(new URL("../dist/scenario-workspace-config.json", import.meta.url), "utf8"));
  assert.deepEqual(workspaceConfig.request, config.request);
  const exposure = await readFile(new URL("../dist/exposure.html", import.meta.url), "utf8");
  assert.match(exposure, /legacy-adapter\.js/);
});

test("production build packages EU shortest-only map config and reusable route presets", async () => {
  const request = {data_pack: "eu-nl-de-be-2024", origin_node_id: "-1", destination_node_id: "7"};
  const result = build({VITE_MAP_ROUTE_REQUEST: JSON.stringify(request)});
  assert.equal(result.status, 0, result.stderr);
  const config = JSON.parse(await readFile(new URL("../dist/map-config.json", import.meta.url), "utf8"));
  assert.deepEqual(config.request, request);
  const script = await readFile(new URL("../dist/map-route-config.js", import.meta.url), "utf8");
  assert.match(script, /from "\.\/route-planner.js"/);
  const presets = JSON.parse(await readFile(new URL("../dist/route-presets.json", import.meta.url), "utf8"));
  assert.deepEqual(presets[request.data_pack].origin, {lat: 51.94, lon: 4.435});
  assert.equal(presets[request.data_pack].origin_node_id, undefined);
  const scenarios = JSON.parse(await readFile(new URL("../dist/scenarios-config.json", import.meta.url), "utf8"));
  assert.equal(scenarios.request.data_pack, request.data_pack);
  assert.equal(scenarios.request.risk_context, undefined);
});

test("production build shares nested default and custom risk contexts with dashboard and map", async () => {
  let result = build();
  assert.equal(result.status, 0, result.stderr);
  await assertSharedRequest(fixture);
  result = build({ VITE_ROUTE_RISK_LAMBDA: "0" });
  assert.equal(result.status, 0, result.stderr);
  await assertSharedRequest({ ...fixture, risk_context: { ...fixture.risk_context, risk_lambda: 0 } });
  const custom = { data_pack: "osm-houston-downtown", origin_node_id: "8719227769",
    destination_node_id: "10038109778", risk_context: {
      hazard_id: "configured-hazard", impact_version: "configured-impact-v2",
      model_version: "configured-model-v3", risk_lambda: 0,
    } };
  result = build({ VITE_MAP_ROUTE_REQUEST: JSON.stringify(custom) });
  assert.equal(result.status, 0, result.stderr);
  await assertSharedRequest(custom);
  for (const request of [{ ...fixture, risk_lambda: 2 }, { ...fixture, risk_context: {} }]) {
    result = build({ VITE_MAP_ROUTE_REQUEST: JSON.stringify(request) });
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /risk_context/);
  }
});

test("production build rejects malformed endpoints before generating route views", () => {
  for (const endpoint of ["origin", "destination"]) {
    const withoutEndpoint = { ...fixture };
    delete withoutEndpoint[endpoint];
    const cases = [
      withoutEndpoint,
      { ...withoutEndpoint, [`${endpoint}_node_id`]: "01" },
      { ...fixture, [endpoint]: { lat: 91, lon: 0 } },
      { ...fixture, [`${endpoint}_node_id`]: "1" },
    ];
    for (const request of cases) {
      const result = build({ VITE_MAP_ROUTE_REQUEST: JSON.stringify(request) });
      assert.notEqual(result.status, 0, `${endpoint}: malformed request must fail the build`);
      assert.match(result.stderr, new RegExp(endpoint));
    }
  }
});

test("blank lambda keeps default while explicit zero and numeric lambda are preserved", async () => {
  for (const [raw, expected] of [["", 2], [" \t\n", 2], ["0", 0], [" 0 ", 0], [" 3.5 ", 3.5]]) {
    const result = build({ VITE_ROUTE_RISK_LAMBDA: raw });
    assert.equal(result.status, 0, result.stderr);
    await assertSharedRequest({ ...fixture, risk_context: { ...fixture.risk_context, risk_lambda: expected } });
  }
  for (const raw of ["invalid", "-1", "Infinity", "NaN"]) {
    assert.notEqual(build({ VITE_ROUTE_RISK_LAMBDA: raw }).status, 0);
  }
});

test("preview route context identifies the fixture rather than a custom API request", async () => {
  const custom = { ...fixture, risk_context: { hazard_id: "other-hazard", impact_version: "other-v2" } };
  const result = build({ VITE_MAP_MODE: "preview", VITE_MAP_ROUTE_REQUEST: JSON.stringify(custom) });
  assert.equal(result.status, 0, result.stderr);
  const config = JSON.parse(await readFile(new URL("../dist/map-config.json", import.meta.url), "utf8"));
  assert.deepEqual(config.routeContext, fixture.risk_context);
});

test("dashboard keeps freight and events on routing failure, clears stale metrics and recovers", async () => {
  const result = build();
  assert.equal(result.status, 0, result.stderr);
  const html = await readFile(new URL("../dist/learning-demo.html", import.meta.url), "utf8");
  const elements = new Map();
  const document = { querySelector(selector) {
    if (!elements.has(selector)) elements.set(selector, {
      textContent: "", innerHTML: "", style: {}, addEventListener() {}, setAttribute() {},
    });
    return elements.get(selector);
  } };
  const routes = JSON.parse(await readFile(new URL("../../contracts/examples/route-comparison.json", import.meta.url)));
  let mode = "ok", pending;
  const fetch = async (url) => {
    const path = new URL(url, "http://frontend.test").pathname;
    if (path.endsWith("/routes/compare")) {
      if (mode === "deferred") return new Promise((resolve) => { pending = resolve; });
      if (mode === "network") throw new Error("routing offline");
      if (mode === "503") return { ok: false, status: 503 };
      return { ok: true, json: async () => mode === "invalid" ? {} : structuredClone(routes) };
    }
    const value = path.endsWith("/data-packs") ? [{ name: "Pack", status: "ready" }]
      : path.endsWith("/freight/summary") ? { total_tonnage: 1234, total_value_usd: 100,
        flow_count: 5, top_commodities: [{ name: "Food", tonnage: 1234 }] }
      : path.endsWith("/hazards") ? [{ type: "flood", severity: null }]
      : { probability: 0.5, entity_type: "edge", entity_id: "103" };
    return { ok: true, json: async () => value };
  };
  const script = html.match(/<script type="module">([\s\S]*?)<\/script>/)[1]
    .replace(/import\s*\{[\s\S]*?\}\s*from "\.\/route-planner.js";/, "")
    .replace("\n      load().catch(reportLoadError);", "");
  const load = vm.runInNewContext(script + "\nload;", {
    document, fetch, AbortController, validateRouteComparisonResponse, console,
  });
  for (const failure of ["503", "network", "invalid"]) {
    mode = "ok"; await load();
    assert.match(elements.get("#shortest").textContent, /3,000 m/);
    mode = failure; await load();
    assert.equal(elements.get("#tonnage").textContent, "1,234");
    assert.match(elements.get("#hazards").innerHTML, /flood/);
    assert.match(elements.get("#commodities").innerHTML, /Food/);
    assert.match(elements.get("#packs").innerHTML, /Pack/);
    assert.equal(elements.get("#status").textContent, "API online · routing unavailable");
    assert.match(elements.get("#shortest").textContent, /Route unavailable/);
    assert.match(elements.get("#safest").textContent, /Route unavailable/);
  }
  mode = "deferred"; const stale = load();
  await new Promise(setImmediate);
  mode = "ok"; await load();
  pending({ ok: false, status: 503 }); await stale;
  assert.equal(elements.get("#status").textContent, "API online");
  assert.match(elements.get("#shortest").textContent, /3,000 m/);
});


test("data pack selector is reachable and ships with API configuration", async () => {
  const result = build({});
  assert.equal(result.status, 0, result.stderr);
  const index = await readFile(new URL("../dist/index.html", import.meta.url), "utf8");
  const html = await readFile(new URL("../dist/data-packs.html", import.meta.url), "utf8");
  const script = await readFile(new URL("../dist/data-packs.js", import.meta.url), "utf8");
  const config = JSON.parse(await readFile(new URL("../dist/data-packs-config.json", import.meta.url), "utf8"));
  assert.match(index, /data-pack="osm-houston-downtown"/);
  assert.match(html, /legacy-adapter\.js/);
  assert.match(script, /from '\.\/road-map.js'/);
  assert.equal(typeof config.apiUrl, "string");
  assert.match(index, /data-view="analytics"/);
  const euConfig = JSON.parse(await readFile(new URL("../dist/international-config.json", import.meta.url), "utf8"));
  const euHtml = await readFile(new URL("../dist/international.html", import.meta.url), "utf8");
  assert.equal(euConfig.apiUrl, config.apiUrl);
  assert.match(euHtml, /legacy-adapter\.js/);
  const built = await import(new URL("../dist/international.js", import.meta.url));
  assert.equal(typeof built.createEuController, "function", "flattened module imports must resolve");
  const shared = await import(new URL("../dist/api-base.js", import.meta.url));
  assert.equal(shared.normalizeApiBase(config.apiUrl), config.apiUrl);
});
