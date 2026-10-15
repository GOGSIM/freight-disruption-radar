import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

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
  const html = await readFile(new URL("../dist/index.html", import.meta.url), "utf8");
  const config = JSON.parse(await readFile(new URL("../dist/map-config.json", import.meta.url), "utf8"));
  const body = html.match(/body: JSON\.stringify\((\{[^\r\n]+\})\),/);
  assert.ok(body, "dashboard must embed the configured route request");
  assert.deepEqual(JSON.parse(body[1]), expected);
  assert.deepEqual(config.request, expected);
  assert.equal(new URL(config.roadsUrl, "http://localhost").searchParams.get("data_pack"), expected.data_pack);
  assert.equal(Object.hasOwn(config.request, "risk_lambda"), false);
}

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
  for (const request of [{ ...fixture, risk_lambda: 2 }, { ...fixture, risk_context: null }]) {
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
