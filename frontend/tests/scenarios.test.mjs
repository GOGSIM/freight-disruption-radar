import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { mountScenarios, validateScenarioConfig, validateScenarioDraft } from "../src/features/scenarios/scenarios.js";
import { buildRouteRequest } from "../src/features/routing/route-planner.js";

function fixture() { return { request: buildRouteRequest("zone-west", "zone-east") }; }
function root() {
  const elements = new Map();
  return { elements, querySelector(selector) {
    if (!elements.has(selector)) elements.set(selector, {
      value: "", textContent: "", disabled: true, dataset: {}, attributes: {}, handlers: {},
      addEventListener(name, handler) { this.handlers[name] = handler; },
      setAttribute(name, value) { this.attributes[name] = value; },
    });
    return elements.get(selector);
  } };
}
const response = (value) => ({ ok: true, json: async () => structuredClone(value) });

test("scenario drafts validate name and explicit lambda without accepting blank zero coercion", () => {
  assert.deepEqual(validateScenarioDraft("  Safer option  ", "0"), { name: "Safer option", risk_lambda: 0 });
  assert.deepEqual(validateScenarioDraft("Draft", " 2.5 "), { name: "Draft", risk_lambda: 2.5 });
  for (const name of ["", "  ", "a".repeat(81), null]) assert.throws(() => validateScenarioDraft(name, "2"));
  for (const lambda of ["", " \t", "-1", "Infinity", "NaN", "invalid", null, 2]) {
    assert.throws(() => validateScenarioDraft("Draft", lambda));
  }
});

test("scenario config is copied and rejects unsupported scenario requests or malformed context", () => {
  const config = fixture();
  const validated = validateScenarioConfig(config);
  validated.request.risk_context.risk_lambda = 0;
  assert.equal(config.request.risk_context.risk_lambda, 2);
  for (const value of [null, [], {}, { request: {} }, { request: { ...config.request, scenario_id: "active" } },
    { request: { ...config.request, destination: undefined } }]) assert.throws(() => validateScenarioConfig(value));
});

test("mount saves only in memory, preserves baseline provenance, resets and never posts a route", async () => {
  const document = root(), config = fixture(), requests = [];
  const controller = mountScenarios(document, async (url, options) => {
    requests.push({ url, options }); return response(config);
  });
  await controller.reload();
  const element = (id) => document.querySelector(`#${id}`);
  assert.equal(element("scenario-status").dataset.state, "ready");
  assert.equal(element("scenario-data-pack").textContent, config.request.data_pack);
  assert.equal(element("scenario-hazard-id").textContent, config.request.risk_context.hazard_id);
  assert.equal(element("scenario-impact-version").textContent, config.request.risk_context.impact_version);
  element("scenario-name").value = "<script>not HTML</script>";
  element("scenario-lambda").value = "0";
  let prevented = false;
  element("scenario-form").handlers.submit({ preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(controller.getDraft().risk_lambda, 0);
  assert.match(element("scenario-summary").textContent, /<script>not HTML<\/script>/);
  assert.match(element("scenario-summary").textContent, /Not applied/);
  const draft = controller.getDraft(); draft.name = "changed outside";
  assert.notEqual(controller.getDraft().name, draft.name);
  assert.equal(config.request.risk_context.risk_lambda, 2);
  assert.equal(element("scenario-baseline-lambda").textContent, "2");
  element("scenario-lambda").value = ""; controller.saveDraft();
  assert.equal(element("scenario-status").dataset.state, "error");
  assert.equal(controller.getDraft(), null);
  element("scenario-reset").handlers.click();
  assert.equal(element("scenario-lambda").value, "2");
  assert.equal(element("scenario-name").value, "");
  assert.equal(element("scenario-status").dataset.state, "ready");
  assert.deepEqual(requests.map(({ url, options }) => [url, options.method]), [["./scenarios-config.json", "GET"]]);
});

test("configuration failures clear provenance and disable drafts, and retry recovers", async () => {
  const document = root(); let mode = "ok";
  const controller = mountScenarios(document, async () => mode === "http"
    ? { ok: false, status: 503 } : response(mode === "invalid" ? {} : fixture()));
  await controller.reload();
  document.querySelector("#scenario-name").value = "Draft";
  document.querySelector("#scenario-lambda").value = "2";
  controller.saveDraft();
  for (mode of ["http", "invalid"]) {
    await controller.reload();
    assert.equal(controller.getDraft(), null);
    assert.equal(document.querySelector("#scenario-data-pack").textContent, "—");
    assert.equal(document.querySelector("#scenario-save").disabled, true);
    assert.equal(document.querySelector("#scenario-status").dataset.state, "error");
    assert.equal(document.querySelector("#scenario-form").attributes["aria-busy"], "false");
  }
  mode = "ok"; await controller.reload();
  assert.equal(document.querySelector("#scenario-save").disabled, false);
});

test("stale and disposed configuration responses cannot restore obsolete provenance", async () => {
  const document = root(); let resolveOld, calls = 0;
  const controller = mountScenarios(document, () => ++calls === 1
    ? new Promise((resolve) => { resolveOld = resolve; }) : Promise.resolve(response(fixture())));
  const old = controller.reload(); await controller.reload();
  const stale = fixture(); stale.request.data_pack = "stale";
  resolveOld(response(stale)); await old;
  assert.equal(document.querySelector("#scenario-data-pack").textContent, "dev-mini");
  let resolveDisposed;
  const disposed = mountScenarios(document, () => new Promise((resolve) => { resolveDisposed = resolve; }));
  const pending = disposed.reload(); disposed.dispose(); resolveDisposed(response(stale)); await pending;
  assert.equal(document.querySelector("#scenario-data-pack").textContent, "—");
  assert.equal(document.querySelector("#scenario-save").disabled, true);
});

test("scenario page explicitly discloses unavailable simulation and contains no invented route", async () => {
  const html = await readFile(new URL("../src/features/scenarios/scenarios.html", import.meta.url), "utf8");
  assert.match(html, /Scenario simulation is unavailable/);
  assert.match(html, /no baseline route has been requested/i);
  assert.match(html, /do not produce route or risk results/);
  assert.doesNotMatch(html, /<svg|<canvas|localStorage|sessionStorage/);
});
