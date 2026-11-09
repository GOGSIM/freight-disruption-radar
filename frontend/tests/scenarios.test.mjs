import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";
import { mountScenarios, validateScenarioConfig, validateScenarioDraft } from "../src/features/scenarios/scenarios.js";
import { buildRouteRequest, validateRiskLambda, validateRiskRouteRequest } from "../src/features/routing/route-planner.js";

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

async function bootPage(fetcher) {
  // Execute the real module's bootstrap once, as on a BFCache restoration:
  // Back/Forward redispatches lifecycle events but does not reevaluate modules.
  const document = root(), window = new EventTarget();
  const source = (await readFile(new URL("../src/features/scenarios/scenarios.js", import.meta.url), "utf8"))
    .replace(/^import[^\r\n]+\r?\n/, "")
    .replace(/^export /gm, "");
  vm.runInNewContext(source, {
    document, window, fetch: fetcher, AbortController, structuredClone,
    validateRiskLambda, validateRiskRouteRequest,
  });
  function transition(type, persisted) {
    const event = new Event(type);
    Object.defineProperty(event, "persisted", { value: persisted });
    window.dispatchEvent(event);
  }
  return { document, transition, field: (id) => document.querySelector(`#${id}`) };
}

test("page bootstrap survives repeated cached Back/Forward restores and disposes on final exit", async () => {
  const requests = [];
  const { field, transition } = await bootPage(async (url, options) => {
    requests.push({ url, options }); return response(fixture());
  });
  await new Promise(setImmediate);
  assert.equal(field("scenario-status").dataset.state, "ready");
  field("scenario-name").value = "Preserved draft";
  field("scenario-lambda").value = "0";
  field("scenario-form").handlers.submit({ preventDefault() {} });
  for (let visit = 0; visit < 2; visit++) {
    transition("pagehide", true);
    transition("pageshow", true);
    assert.equal(field("scenario-save").disabled, false);
    assert.equal(field("scenario-name").value, "Preserved draft");
    assert.equal(field("scenario-lambda").value, "0");
    assert.equal(field("scenario-status").dataset.state, "draft");
    assert.equal(requests[0].options.signal.aborted, false);
    assert.equal(requests.length, 1, "restoration does not remount or reload the module");
    field("scenario-form").handlers.submit({ preventDefault() {} });
    assert.match(field("scenario-summary").textContent, /Preserved draft/);
  }
  await field("scenario-reload").handlers.click();
  assert.equal(requests.length, 2, "reload still works after restoration");
  assert.equal(field("scenario-status").dataset.state, "ready");
  transition("pagehide", false);
  assert.equal(requests[1].options.signal.aborted, true);
  assert.equal(field("scenario-save").disabled, true);
  await field("scenario-reload").handlers.click();
  assert.equal(requests.length, 2, "final exit permanently disposes the controller");
});

for (const persisted of [true, false]) test(`pagehide persisted=${persisted} handles an in-flight config request`, async () => {
  let finish, signal;
  const { field, transition } = await bootPage((url, options) => {
    signal = options.signal;
    return new Promise((resolve) => { finish = resolve; });
  });
  assert.equal(field("scenario-status").dataset.state, "loading");
  transition("pagehide", persisted);
  if (persisted) transition("pageshow", true);
  assert.equal(signal.aborted, !persisted);
  finish(response(fixture()));
  await new Promise(setImmediate);
  assert.equal(field("scenario-save").disabled, !persisted);
  assert.equal(field("scenario-data-pack").textContent, persisted ? "dev-mini" : "—");
  assert.equal(field("scenario-status").dataset.state, persisted ? "ready" : "loading");
});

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
  assert.match(html, /Returning with Back\/Forward may preserve it in browser memory/);
  assert.doesNotMatch(html, /localStorage|sessionStorage/);
  assert.match(html, /Synthetic dev-mini preview/);
  assert.match(html, /does not save a scenario or calculate a route/);
});
