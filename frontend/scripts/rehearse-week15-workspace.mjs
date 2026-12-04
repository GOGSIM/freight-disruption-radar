// Real HTTP + Chromium rehearsal. No request interception, mock data or DB cleanup.
import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

if (!process.env.W15_BROWSER_MODULE) throw new Error("Set W15_BROWSER_MODULE to installed Playwright index.mjs");
const { chromium } = await import(pathToFileURL(resolve(process.env.W15_BROWSER_MODULE)).href);
const output = resolve(process.env.W15_BROWSER_OUTPUT ?? "build/week15-browser");
const frontend = process.env.W15_FRONTEND_URL ?? "http://127.0.0.1:8080";
await mkdir(output, {recursive: true});
const browser = await chromium.launch({headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]});
const page = await browser.newPage({viewport: {width: 1280, height: 900}});
page.setDefaultTimeout(60_000);
const errors = [], checks = [];
let scenarioWrites = 0, lastPair = null;
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (request.method() === "POST" && new URL(request.url()).pathname === "/api/v1/scenarios") scenarioWrites++;
});
async function settled() {
  await page.waitForFunction(() => document.querySelector("#workspace-baseline").getAttribute("aria-busy") === "false");
}
async function calculate(action) {
  const waiting = page.waitForResponse(response => new URL(response.url()).pathname === "/api/v1/routes/compare-diagnostics"
    && response.request().method() === "POST");
  await action();
  const response = await waiting;
  assert.equal(response.status(), 200, await response.text());
  const pair = await response.json();
  lastPair = pair;
  await settled();
  assert.equal(pair.context.data_pack, "dev-mini");
  return {pair, resultId: response.headers()["x-scenario-result-id"]};
}
async function edit(id, blocked, risk = "") {
  await page.locator("#workspace-edge").fill(id);
  await page.locator("#workspace-blocked").setChecked(blocked);
  await page.locator("#workspace-risk-override").fill(risk);
  assert.equal(await page.locator("#workspace-blocked").isChecked(), blocked,
    "changing the selected edge must not leave stale edit controls");
  await page.locator("#workspace-edit").click();
  const overrides = JSON.parse(await page.locator("#workspace-overrides").textContent());
  const entry = overrides.find(value => value.edge_id === id);
  assert.equal(entry?.blocked, blocked);
  assert.equal(entry?.risk_override, blocked || risk === "" ? null : Number(risk));
}
async function reset() {
  await page.locator("#workspace-reset").click();
  assert.equal(await page.evaluate(() => document.activeElement.id), "workspace-edge");
  assert.equal(await page.locator("#workspace-result-id").textContent(), "");
}
try {
  const initial = await calculate(() => page.goto(frontend + "/scenario-workspace.html"));
  const config = await (await page.request.get(frontend + "/scenario-workspace-config.json")).json();
  const api = new URL(config.apiUrl, frontend).href.replace(/\/$/, "");
  const ready = await (await page.request.get(new URL("/health/ready", api).href)).json();
  assert.equal(ready.ok, true);
  assert.equal(ready.checks.feature_source.source, "postgres");
  assert.ok(initial.pair.context.batch_fingerprint);
  assert.deepEqual(initial.pair.baseline.comparison.shortest.edge_ids, ["101", "103", "105"]);
  assert.deepEqual(initial.pair.baseline.comparison.safest.edge_ids, ["107", "109", "111"]);
  await page.locator("#workspace-map canvas").waitFor();
  checks.push("real postgres/native/ML baseline and WebGL canvas");

  await edit("103", true);
  const blocked = await calculate(() => page.locator("#workspace-apply").click());
  assert.equal(scenarioWrites, 1);
  assert.ok(blocked.resultId);
  assert.match(await page.locator("#workspace-result-id").textContent(), new RegExp(blocked.resultId));
  assert.ok(!blocked.pair.scenario.comparison.shortest.edge_ids.includes("103"));
  const scenarioId = blocked.pair.context.scenario_id;
  const stored = await (await page.request.get(`${api}/scenarios/${scenarioId}/results/${blocked.resultId}`)).json();
  assert.deepEqual(stored.response, blocked.pair);
  const storedAgain = await (await page.request.get(`${api}/scenarios/${scenarioId}/results/${blocked.resultId}`)).json();
  assert.deepEqual(storedAgain, stored);
  checks.push("directed block, one scenario write, immutable result GET");

  // A Workspace URL intentionally recalculates; it is not a saved-result URL.
  const waitingReload = page.waitForResponse(async response => {
    if (!response.url().endsWith("/routes/compare-diagnostics")) return false;
    return (await response.request().postDataJSON())?.scenario_id === scenarioId;
  });
  await page.reload();
  const reloaded = await waitingReload;
  assert.equal(reloaded.status(), 200);
  await settled();
  assert.equal(scenarioWrites, 1, "reopen must reuse the scenario, not create another copy");
  assert.ok(reloaded.headers()["x-scenario-result-id"]);
  assert.notEqual(reloaded.headers()["x-scenario-result-id"], blocked.resultId);
  checks.push("Workspace URL reopens edits and calculates a fresh result");

  await reset();
  await edit("103", false, "0");
  const manual = await calculate(() => page.locator("#workspace-apply").click());
  // A manual zero on one edge need not change the safest path: the other edges
  // still carry model risk. Physical shortest always includes this soft edit.
  const segment = manual.pair.scenario.segments.shortest.find(s => s.edge_id === "103");
  assert.ok(segment);
  assert.equal(segment.manual_risk, 0);
  assert.equal(segment.effective_risk, 0);
  assert.equal(segment.source, "scenario");
  assert.equal(manual.pair.baseline.segments.shortest.find(s => s.edge_id === "103").manual_risk, null);
  checks.push("manual zero survives UI, HTTP and native trace");

  await reset();
  await edit("101", true);
  await edit("107", true);
  const unreachable = await calculate(() => page.locator("#workspace-apply").click());
  assert.equal(unreachable.pair.scenario.status, "unreachable");
  assert.ok(unreachable.pair.baseline.comparison.shortest.edge_ids.length);
  assert.match(await page.locator("#workspace-status").textContent(), /Baseline remains available/);
  checks.push("no-exit scenario keeps baseline available");

  await reset();
  await page.locator("#workspace-origin").fill("1");
  await page.locator("#workspace-destination").fill("1");
  const zero = await calculate(() => page.locator("#workspace-baseline button[type=submit]").click());
  assert.deepEqual(zero.pair.baseline.comparison.shortest.edge_ids, []);
  assert.equal(zero.pair.baseline.comparison.shortest.geometry, null);
  assert.match(await page.locator("#workspace-results").textContent(), /zero route/);
  checks.push("same-node route has no invented geometry");

  for (const width of [320, 768, 1280]) {
    await page.setViewportSize({width, height: 900});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true,
      `page overflows at width ${width}; tables should scroll inside their regions`);
    await page.screenshot({path: resolve(output, `workspace-${width}.png`), fullPage: true});
  }
  assert.deepEqual(errors, [], "uncaught browser errors");
  await writeFile(resolve(output, "rehearsal.json"), JSON.stringify({status: "ok", frontend,
    checks, widths: [320, 768, 1280], scenarioWrites, scenarioId, savedResultId: blocked.resultId,
    batch: initial.pair.context.batch_fingerprint, graph: initial.pair.context.graph_version}, null, 2) + "\n");
  console.log(`W15 real browser rehearsal: ${checks.length} checks, three viewport widths; ${output}`);
} catch (error) {
  await writeFile(resolve(output, "failure.json"), JSON.stringify({error: error.stack, checks, lastPair}, null, 2));
  await page.screenshot({path: resolve(output, "failure.png"), fullPage: true}).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
