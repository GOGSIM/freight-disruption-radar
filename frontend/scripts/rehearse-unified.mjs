import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {resolve} from "node:path";
import {createApi} from "../src/app/unified/api.js";
import {createController} from "../src/app/unified/controller.js";
import {locationFor} from "../src/app/unified/navigation.js";

const args = process.argv.slice(2), option = name => args[args.indexOf(name) + 1];
if (!args.includes("--origin") || !args.includes("--cases")) throw Error("Use --origin http://localhost:<isolated-port> --cases <participant-1-resolve-cases.json>. This check writes disposable scenarios.");
const origin = new URL(option("--origin"));
if (!["localhost", "127.0.0.1", "[::1]"].includes(origin.hostname) || origin.pathname !== "/" || origin.username || origin.password || origin.search || origin.hash) throw Error("An explicit loopback test origin is required.");
const cases = JSON.parse(await readFile(resolve(option("--cases")), "utf8"));
if (!Array.isArray(cases) || cases.length !== 5) throw Error("Expected participant 1's four source-coordinate pairs and one zero case.");
const calls = [], evidence = {origin: origin.origin, cases: [], probes: [], scenario: null};
const api = createApi({base: "/api/v1", origin: origin.origin, fetcher: async (url, options = {}) => {
  const headers = new Headers(options.headers); headers.set("Origin", origin.origin);
  const response = await fetch(url, {...options, headers});
  calls.push({path: new URL(url).pathname, method: options.method ?? "GET", status: response.status}); return response;
}});
function points(controller, request) {
  for (const side of ["origin", "destination"]) controller.updateEndpoint(side, {mode: "coordinates", lat: String(request[side].lat), lon: String(request[side].lon)});
}
for (const item of cases) {
  const controller = createController({api, diagnostics: true});
  try {
    const request = item.resolve_request, expected = item.offline_expectation;
    const start = performance.now(); await controller.setPack(request.data_pack); points(controller, request); await controller.calculate();
    const state = controller.store.get();
    assert.equal(Boolean(state.route.baseline), expected.directed_reachable, `${item.id}: ${state.route.error}`);
    assert.equal(state.route.resolution?.valid, true, `${item.id}: resolution`);
    if (expected.same_physical_endpoint) {assert.equal(state.route.baseline.shortest.distance_m, 0); assert.equal(state.route.baseline.shortest.geometry, null); assert.deepEqual(state.route.baseline.shortest.edge_ids, []);}
    const forward = {distance_m: state.route.baseline?.shortest.distance_m ?? null, edges: state.route.baseline?.shortest.edge_ids.length ?? 0,
      snap_m: [state.route.resolution.origin.snap_distance_m, state.route.resolution.destination.snap_distance_m]};
    controller.swap(); assert.equal(controller.store.get().route.baseline, null); await controller.calculate();
    const reverse = controller.store.get();
    assert.equal(Boolean(reverse.route.baseline), expected.reverse_reachable, `${item.id} reverse: ${reverse.route.error}`);
    evidence.cases.push({id: item.id, forward, reverse_distance_m: reverse.route.baseline?.shortest.distance_m ?? null, elapsed_ms: Math.round(performance.now() - start)});
  } finally {controller.dispose();}
}
for (const [pack, lat, lon] of [["osm-houston-downtown",29.758,-95.365], ["eu-nl-de-be-2024",51.5,5.5], ["eu-nl-de-be-2024",52.000001,6]]) {
  const controller = createController({api, diagnostics: true});
  try {
    await controller.setPack(pack); const seed = cases.find(c => c.resolve_request.data_pack === pack).resolve_request; points(controller, {...seed, origin: {lat, lon}});
    const before = calls.filter(c => /\/routes\/compare(?:-diagnostics)?$/.test(c.path)).length; await controller.calculate();
    assert.equal(controller.store.get().route.status, "error"); assert.equal(calls.filter(c => /\/routes\/compare(?:-diagnostics)?$/.test(c.path)).length, before);
    evidence.probes.push({pack, lat, lon, rejected_before_route: true});
  } finally {controller.dispose();}
}
const controller = createController({api, diagnostics: true});
try {
  await controller.loadPack(); points(controller, {origin:{lat:29.75,lon:-95.4},destination:{lat:29.75,lon:-95.34}}); await controller.calculate();
  assert.equal(controller.store.get().route.baseline.shortest.distance_m, 3000);
  controller.setView("scenarios"); controller.edit("101", true, null); await controller.applyScenario("W17 UI integration closure");
  let state = controller.store.get(); assert.equal(state.route.comparison.shortest.distance_m, 3600); assert.ok(state.route.resultId);
  const successful = {scenario_id:state.scenario.record.id,result_id:state.route.resultId,href:locationFor(state,origin.href)};
  const reader = createController({api}); const before = calls.filter(c => c.method === "POST").length;
  try {await reader.restore(successful.href); assert.equal(reader.store.get().route.status,"historical"); assert.equal(reader.store.get().route.resultId,successful.result_id); assert.equal(calls.filter(c=>c.method==="POST").length,before);} finally {reader.dispose();}
  controller.edit("107",true,null); await controller.applyScenario("W17 UI integration unreachable");
  state=controller.store.get(); assert.equal(state.route.unreachable,true); assert.equal(state.route.comparison,null); assert.ok(state.route.resultId);
  evidence.scenario={successful,unreachable:{scenario_id:state.scenario.record.id,result_id:state.route.resultId},historical_get_only:true};
} finally {controller.dispose();}
evidence.status="ok"; evidence.http_requests=calls.length; evidence.checked_at=new Date().toISOString();
console.log(JSON.stringify(evidence,null,2));
