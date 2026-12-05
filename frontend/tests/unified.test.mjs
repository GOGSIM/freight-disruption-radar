import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createApi, apiBase} from "../src/app/unified/api.js";
import {createController} from "../src/app/unified/controller.js";
import {createStore, initialState, changeEndpoint, changePack, swapEndpoints} from "../src/app/unified/state.js";
import {routeRequest, validateCapabilities, validateResolution, isId} from "../src/app/unified/contracts.js";
import {readLocation, locationFor} from "../src/app/unified/navigation.js";
import {legacyLocation} from "../src/app/unified/legacy-adapter.js";
import {createMap} from "../src/app/unified/map-host.js";
import {mountAnalytics} from "../src/app/unified/analytics-slot.js";
import {userMessage} from "../src/app/unified/ui-messages.js";
import {supportedDemoExample, fillDemoExample, demoIdPoint} from "../src/app/unified/demo-example.js";

const roadsFixture = JSON.parse(await readFile(new URL("../../contracts/examples/roads-preview.json", import.meta.url)));
const comparison = JSON.parse(await readFile(new URL("../../contracts/examples/route-comparison.json", import.meta.url)));
const diagnosticFixture = JSON.parse(await readFile(new URL("../../contracts/examples/route-risk-diagnostics.json", import.meta.url)));
const scenarioId = "11111111-1111-4111-8111-111111111111", resultId = "22222222-2222-4222-8222-222222222222";
const ready = () => ({state: "ready", reasons: []});
function caps(pack = "dev-mini") {
  return {id: pack, ready: true, graph: {graph_version: pack === "dev-mini" ? roadsFixture.graph_version : "eu-test-v2", network_release_id: "1", policy_version: null},
    coverage: {bbox: [-100, 20, 20, 60], kind: pack === "dev-mini" ? "synthetic" : "major-road-corridor", synthetic: pack === "dev-mini", note: "test"},
    endpoint_policy: {version: "test-only-v1", status: "active", max_snap_distance_m: 1000, destination_mode: pack === "dev-mini" ? "node" : "arrival-state-set"},
    capabilities: {routing: ready(), analytics: ready(), ml: pack === "dev-mini" ? ready() : {state: "unsupported", reasons: [{code: "eu_ml_unsupported", message: "EU ML unsupported"}]},
      geocoding: {...ready(), provider: pack === "dev-mini" ? "demo-catalog" : "photon", mode: "explicit-search"}, scenarios: {read: ready(), write: ready(), blocking: ready(), manual_risk: ready()}}};
}
function resolution(request, capabilities) {
  const one = side => ({valid: true, input: request[side], snapped: {...request[side]}, snap_distance_m: 0, max_snap_distance_m: 1000,
    physical_node_id: side === "origin" ? "1" : "6", node_ids: side === "origin" ? ["-9223372036854775808"] : ["5583644712853929487", "7904885825345580306"],
    mode: side === "origin" ? "neutral-origin" : "arrival-state-set", reason: null});
  return {data_pack: request.data_pack, graph_version: capabilities.graph.graph_version, network_release_id: "1", endpoint_policy_version: "test-only-v1", valid: true, origin: one("origin"), destination: one("destination")};
}
const response = (data, status = 200, headers = {}) => new Response(JSON.stringify(data), {status, headers: {"Content-Type": "application/json", ...headers}});
const pending = () => {let resolve; const promise = new Promise(r => {resolve = r;}); return {promise, resolve};};
const tick = () => new Promise(resolve => setImmediate(resolve));

for (const policy of [null, "active", "draft"]) test(`Demo example works with ${policy} coordinate policy without hidden POST`,async()=>{
  const catalog=caps();catalog.endpoint_policy=policy ? {...catalog.endpoint_policy,status:policy} : null;
  const h=harness({catalog});await h.controller.loadPack();
  fillDemoExample(h.controller);
  const state=h.controller.store.get();assert.equal(h.calls.some(c=>c.body),false);
  const configured=policy==="active";
  assert.equal(state.endpoints.origin.mode,configured?"coordinates":"id");
  assert.deepEqual(demoIdPoint(state,{mode:"id",text:"1"}),{lat:29.75,lon:-95.4});
  await h.controller.calculate();assert.equal(h.controller.store.get().route.status,"ready");
  const post=h.calls.find(c=>c.path==="/routes/compare");assert.ok(post);
  assert.equal(h.calls.some(c=>c.path==="/route-endpoints/resolve"),configured);
  if(configured)assert.deepEqual(post.body.origin,{lat:29.75,lon:-95.4});
  else {assert.equal(post.body.origin_node_id,"1");assert.equal(post.body.destination_node_id,"6");assert.equal(post.headers.has("If-Endpoint-Policy-Version"),false);}
  h.controller.dispose();
});

test("Demo example cannot invent node IDs for a different or unavailable graph",()=>{
  for(const change of [s=>{s.pack="osm-houston-downtown";},s=>{s.capabilities.graph.graph_version="replacement";},s=>{s.capabilityStatus="loading";}]){
    const state={...initialState(),capabilities:caps(),capabilityStatus:"ready"};change(state);
    assert.equal(supportedDemoExample(state),null);
  }
  const state={...initialState(),pack:"osm-houston-downtown",capabilities:caps()};
  assert.equal(demoIdPoint(state,{mode:"id",text:"1"}),null);
});

for (const reason of ["provider_rate_limited","local_rate_limited"]) test(`real ${reason} envelope preserves Retry-After and displays only a localized search error`,async()=>{
  let attempts=0;
  const h=harness({search: query=>++attempts===1 ? response({error:{code:"rate_limited",message:"Address search is temporarily unavailable; use coordinates or retry",details:{reason_code:reason},request_id:"limiter-test"}},429,{"Retry-After":"1"}) : response({data_pack:"dev-mini",query:query.get("q"),provider:"demo-catalog",candidates:[]})});
  await h.controller.loadPack();h.controller.updateEndpoint("origin",{text:"Houston address"});
  await assert.rejects(h.api.search("dev-mini","Houston address"),e=>e.retryAfter==="1" && e.code===reason);
  attempts=0;await h.controller.search("origin");await tick();
  const error=h.controller.store.get().endpoints.origin.error;
  assert.match(error,/Повторите через 1 с\./);assert.doesNotMatch(error,/Address|unavailable|use coordinates|retry|rate_limited/);
  assert.equal(attempts,1,"search must not automatically retry");
  await h.controller.search("origin");assert.equal(attempts,2);assert.equal(h.controller.store.get().endpoints.origin.status,"empty");h.controller.dispose();
});

for (const rejection of ["Selection exceeds 500 edges","Selection has no road edges"]) test(`polygon ${rejection} keeps baseline and applies nothing until a smaller retry succeeds`,async()=>{
  let attempts=0;
  const h=harness({selection:()=>++attempts===1 ? response({error:{code:"validation_error",message:rejection,details:null,request_id:"selection-test"}},422) : response({data_pack:"dev-mini",graph_version:roadsFixture.graph_version,network_release_id:1,edge_ids:["101"]})});
  await h.controller.loadPack();h.coordinates();await h.controller.calculate();const baseline=h.controller.store.get().route.baseline;
  h.controller.startDrawing();const polygon=[[-95.4,29.75],[-95.38,29.75],[-95.38,29.77]];
  await assert.rejects(h.controller.polygon(polygon),new RegExp(rejection));const s=h.controller.store.get();
  assert.equal(s.route.baseline,baseline);assert.deepEqual(s.scenario.overrides,[]);assert.equal(s.map.drawing,true);
  assert.match(userMessage(s.map.polygonError),rejection.includes("500") ? /более 500.*уменьшите/ : /нет переходов/);
  assert.equal(h.calls.some(c=>c.path==="/scenarios" && c.body),false);
  await h.controller.polygon(polygon);assert.deepEqual(h.controller.store.get().scenario.overrides.map(x=>x.edge_id),["101"]);h.controller.dispose();
});

function harness({route, search, resolve: resolveOverride, selection, selectionRelease = 1, selectionIds = ["101", "103"], roadData = roadsFixture, roadResponse, catalog = caps(), historical = null, confirmDiscard, onNavigate} = {}) {
  const calls = [], saved = new Map();
  const record = {id: scenarioId, data_pack: catalog.id, graph_version: catalog.graph.graph_version, network_release_id: 1, name: "Закрытие",
    overrides: [{edge_id: "101", blocked: true, risk_override: null}], created_at: "2026-11-24T12:00:00Z"};
  saved.set(scenarioId, record);
  const fetcher = async (url, options = {}) => {
    const u = new URL(url), path = u.pathname.replace("/api/v1", ""), body = options.body ? JSON.parse(options.body) : null;
    calls.push({path, body, headers: options.headers, signal: options.signal, query: u.searchParams});
    if (path.includes("/capabilities")) {const pack = path.split("/")[2]; return response(pack === catalog.id ? catalog : caps(pack));}
    if (path === "/roads") {if (roadResponse) return roadResponse(u.searchParams, options); const pack = u.searchParams.get("data_pack"); return response({...roadData, graph_version: (pack === catalog.id ? catalog : caps(pack)).graph.graph_version});}
    if (path === "/geocoding/search") {
      if (search) return search(u.searchParams, options);
      return response({data_pack: catalog.id, query: u.searchParams.get("q"), provider: "demo-catalog", candidates: [{id: "demo:1", label: "Учебный терминал A", lat: 29.75, lon: -95.4, synthetic: true, coverage: "inside", source: {provider: "demo-catalog", attribution: "Synthetic", object_id: "1", attribution_url: null}}]});
    }
    if (path === "/route-endpoints/resolve") return resolveOverride ? resolveOverride(body) : response(resolution(body, catalog));
    if (path === "/scenarios/resolve-edges") {
      if (body.polygon && selection) return selection(body, options);
      return response({data_pack: body.data_pack, graph_version: body.graph_version, network_release_id: selectionRelease, edge_ids: body.polygon ? selectionIds : body.edge_ids});
    }
    if (path === "/scenarios" && body) {const value = {...body, id: scenarioId, created_at: record.created_at}; saved.set(scenarioId, value); return response(value, 201);}
    if (path === `/scenarios/${scenarioId}`) return response(saved.get(scenarioId));
    if (path === `/scenarios/${scenarioId}/results/${resultId}`) return response(historical);
    if (path === "/routes/compare") {
      if (route) return route(body, options);
      const value = structuredClone(comparison); value.graph_version = catalog.graph.graph_version;
      if (body.scenario_id) value.shortest = structuredClone(value.safest);
      return response(value, 200, body.scenario_id ? {"X-Scenario-Result-ID": resultId} : {});
    }
    throw Error(`Unexpected request ${path}`);
  };
  const api = createApi({base: "/api/v1", origin: "http://local.test", fetcher});
  const controller = createController({api, confirmDiscard, onNavigate});
  const coordinates = () => {controller.updateEndpoint("origin", {mode: "coordinates", lat: "29.75", lon: "-95.4"}); controller.updateEndpoint("destination", {mode: "coordinates", lat: "29.75", lon: "-95.34"});};
  return {calls, api, controller, coordinates};
}

test("API base is explicit, same-origin by default and never leaks a file preview to cloud", () => {
  assert.equal(apiBase("/api/v1/", "http://local.test"), "http://local.test/api/v1");
  assert.equal(apiBase("https://api.test/api/v1", "http://local.test"), "https://api.test/api/v1");
  for (const value of ["//other.test/api/v1", "javascript:alert(1)", "https://u:p@api.test/api/v1", "/api/v1?key=x", "https://api.test/api/v1/../x"]) assert.throws(() => apiBase(value, "http://local.test"));
  assert.throws(() => apiBase("/api/v1", "null"));
});

test("capabilities preserve independent unknown/unavailable states and string graph identity", () => {
  const value = caps(); value.capabilities.analytics = {state: "unknown", reasons: [{code: "not_observed", message: "Not observed"}]};
  assert.equal(validateCapabilities(value, "dev-mini"), value);
  assert.throws(() => validateCapabilities({...value, graph: {...value.graph, network_release_id: 1}}, "dev-mini"));
  assert.throws(() => validateCapabilities(value, "eu-nl-de-be-2024"));
  value.capabilities.analytics.reasons = []; assert.throws(() => validateCapabilities(value, "dev-mini"));
});

test("unknown routing loads geometry and permits an explicit native request without claiming readiness", async () => {
  const catalog = caps(); catalog.ready = false;
  catalog.capabilities.routing = {state:"unknown", reasons:[{code:"geometry_not_verified",message:"Geometry not verified"}]};
  const h = harness({catalog}); await h.controller.loadPack();
  assert.ok(h.controller.store.get().roads, "unknown geometry is verified by a real GET");
  h.coordinates(); await h.controller.calculate();
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 1);
  assert.equal(h.controller.store.get().route.status, "ready");
  assert.equal(h.controller.store.get().capabilities.ready, false);
  assert.deepEqual(h.controller.store.get().capabilities.capabilities.routing, catalog.capabilities.routing);
  h.controller.dispose();
});

test("an explicit unknown-routing request still propagates backend rejection", async () => {
  const catalog = caps(); catalog.ready = false;
  catalog.capabilities.routing = {state:"unknown",reasons:[{code:"geometry_not_verified",message:"Geometry not verified"}]};
  const h = harness({catalog,route:() => response({error:{message:"Geometry snapshot is incompatible"}},503)});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length,1);
  assert.equal(h.controller.store.get().route.baseline,null);
  assert.match(h.controller.store.get().route.error,/Geometry snapshot is incompatible/);
  h.controller.dispose();
});

for (const state of ["unavailable", "unsupported"]) test(`${state} routing never attempts geometry, resolve or route`, async () => {
  const catalog=caps(); catalog.ready=false; catalog.capabilities.routing={state,reasons:[{code:"not_available",message:"Native not available"}]};
  const h=harness({catalog}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  assert.equal(h.calls.some(c=>["/roads","/route-endpoints/resolve","/routes/compare"].includes(c.path)),false);
  assert.equal(h.controller.store.get().route.baseline,null); h.controller.dispose();
});

test("editing text, changing territory and swapping invalidate old routes and draft baseline", () => {
  const state = initialState(); state.route.baseline = comparison; state.scenario.overrides = [{edge_id: "101"}]; state.endpoints.origin.selected = {lat: 1, lon: 2};
  const edited = changeEndpoint(state, "origin", {text: "another address"});
  assert.equal(edited.endpoints.origin.selected, null); assert.equal(edited.route.baseline, null); assert.deepEqual(edited.scenario.overrides, []);
  assert.equal(state.route.baseline, comparison, "transition does not mutate old state");
  const swapped = swapEndpoints(state); assert.equal(swapped.route.baseline, null); assert.deepEqual(swapped.endpoints.destination.selected, {lat: 1, lon: 2});
  const next = changePack(state, "eu-nl-de-be-2024"); assert.equal(next.useRisk, false); assert.equal(next.roads, null); assert.equal(next.analytics.data, null); assert.equal(next.endpoints.origin.selected, null);
});

test("a candidate is not selected automatically; editing it invalidates selection", async () => {
  const h = harness(); await h.controller.loadPack(); h.controller.updateEndpoint("origin", {text: "терминал"}); await h.controller.search("origin");
  let p = h.controller.store.get().endpoints.origin; assert.equal(p.selected, null); assert.equal(p.candidates.length, 1);
  h.controller.choose("origin", p.candidates[0].id); assert.equal(h.controller.store.get().endpoints.origin.selected.id, "demo:1");
  h.controller.updateEndpoint("origin", {text: "изменённый текст"}); assert.equal(h.controller.store.get().endpoints.origin.selected, null);
  h.controller.dispose();
});

for (const [status, code, expected] of [[429,"rate_limited",/Повторите через 1 с/],[503,"geocoder_unavailable",/временно недоступен/],[504,"geocoder_timeout",/не ответил вовремя/]]) {
  test(`geocoder ${status} preserves an explicit retry and coordinate routing remains usable`, async () => {
    let fail = true;
    const h = harness({search: params => fail ? response({error:{code,message:"upstream fixture",details:{}}},status,status===429?{"Retry-After":"1"}:{})
      : response({data_pack:"dev-mini",query:params.get("q"),provider:"demo-catalog",candidates:[{id:"demo:1",label:"Учебный терминал A",lat:29.75,lon:-95.4,synthetic:true,coverage:"inside",source:{provider:"demo-catalog",attribution:"Synthetic",object_id:"1",attribution_url:null}}]})});
    await h.controller.loadPack(); h.controller.updateEndpoint("origin",{text:"терминал а"}); await h.controller.search("origin"); await tick();
    assert.equal(h.controller.store.get().endpoints.origin.status,"error"); assert.match(h.controller.store.get().endpoints.origin.error,expected);
    assert.deepEqual(h.controller.store.get().endpoints.origin.candidates,[]); assert.equal(h.calls.filter(c=>c.path==="/geocoding/search").length,1,"no automatic retry");
    fail=false; await h.controller.search("origin"); assert.equal(h.controller.store.get().endpoints.origin.selected,null);
    assert.equal(h.controller.store.get().endpoints.origin.candidates.length,1); h.controller.choose("origin","demo:1");
    h.coordinates(); await h.controller.calculate(); assert.equal(h.controller.store.get().route.status,"ready"); h.controller.dispose();
  });
}

test("late address responses cannot overwrite a newer query, cleared point or another territory", async () => {
  const deferred = pending(), h = harness({search: () => deferred.promise}); await h.controller.loadPack();
  h.controller.updateEndpoint("origin", {text: "первый"}); const old = h.controller.search("origin"); await tick();
  h.controller.updateEndpoint("origin", {text: "второй"});
  deferred.resolve(response({data_pack: "dev-mini", query: "первый", provider: "demo-catalog", candidates: []})); await old;
  assert.equal(h.controller.store.get().endpoints.origin.text, "второй"); assert.equal(h.controller.store.get().endpoints.origin.status, "idle");
  h.controller.dispose();
});

test("EU resolve preserves arrival-state IDs and route POST sends original coordinates plus identity headers", async () => {
  const h = harness({catalog: caps("eu-nl-de-be-2024")}); await h.controller.setPack("eu-nl-de-be-2024"); h.coordinates(); await h.controller.calculate();
  const requests = h.calls.filter(c => c.path === "/routes/compare"); assert.equal(requests.length, 1);
  assert.deepEqual(requests[0].body.origin, {lat: 29.75, lon: -95.4}); assert.deepEqual(requests[0].body.destination, {lat: 29.75, lon: -95.34});
  assert.equal(requests[0].body.destination_node_id, undefined); assert.equal(new Headers(requests[0].headers).get("If-Routing-Network-Release"), "1");
  assert.equal(new Headers(requests[0].headers).get("If-Endpoint-Policy-Version"), "test-only-v1");
  assert.equal(new Headers(requests[0].headers).get("Content-Type"), "application/json", "identity wrapper must preserve Headers instances");
  assert.deepEqual(h.controller.store.get().route.resolution.destination.node_ids, ["5583644712853929487", "7904885825345580306"]);
  assert.equal(h.calls.filter(c => c.path === "/roads").length, 1, "workspace reuses pack/version cache"); h.controller.dispose();
});

test("resolve rejects identity drift or changed inputs before route/inference", async () => {
  const h = harness({resolve: body => response({...resolution(body, caps()), network_release_id: "2"})}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 0); assert.match(h.controller.store.get().route.error, /Идентичность/); h.controller.dispose();
});

test("missing policy blocks coordinates without falling back to snapped or fixture IDs; ID-only remains supported", async () => {
  const catalog = caps(); catalog.endpoint_policy = null; const h = harness({catalog}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 0); assert.match(h.controller.store.get().route.error, /не настроена/);
  h.controller.updateEndpoint("origin", {mode: "id", text: "-9223372036854775808"}); h.controller.updateEndpoint("destination", {mode: "id", text: "9223372036854775807"});
  await h.controller.calculate(); const sent = h.calls.find(c => c.path === "/routes/compare");
  assert.equal(sent.body.origin_node_id, "-9223372036854775808"); assert.equal(new Headers(sent.headers).get("If-Endpoint-Policy-Version"), null); h.controller.dispose();
});

test("swap clears results and requires a fresh directed calculation; unreachable never keeps the previous line", async () => {
  let count = 0; const h = harness({route: () => ++count === 1 ? response(comparison) : response({error: {message: "Route is unreachable"}}, 404)});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); assert.ok(h.controller.store.get().route.baseline);
  h.controller.swap(); assert.equal(count, 1); assert.equal(h.controller.store.get().route.baseline, null); assert.equal(h.controller.store.get().route.resultId, null);
  await h.controller.calculate(); assert.equal(count, 2); assert.equal(h.controller.store.get().route.baseline, null); assert.equal(h.controller.store.get().route.status, "error"); h.controller.dispose();
});

test("a late route is discarded after territory selection even if transport ignores AbortSignal", async () => {
  const deferred = pending(), h = harness({route: () => deferred.promise}); await h.controller.loadPack(); h.coordinates(); const work = h.controller.calculate();
  for (let i = 0; i < 20 && !h.calls.some(c => c.path === "/routes/compare"); i++) await tick();
  assert.ok(h.calls.some(c => c.path === "/routes/compare"), "baseline request started before switching territory");
  await h.controller.setPack("eu-nl-de-be-2024"); deferred.resolve(response(comparison)); await work;
  assert.equal(h.controller.store.get().pack, "eu-nl-de-be-2024"); assert.equal(h.controller.store.get().route.baseline, null); h.controller.dispose();
});

test("route/scenario tabs share baseline and immutable core; manual zero remains explicit", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); const baseline = h.controller.store.get().route.baseline;
  h.controller.setView("scenarios"); h.controller.edit("101", false, "0");
  assert.equal(h.controller.store.get().scenario.overrides[0].risk_override, 0);
  await h.controller.applyScenario("Нулевой риск");
  const created = h.calls.find(c => c.path === "/scenarios" && c.body); assert.equal(created.body.overrides[0].risk_override, 0);
  assert.equal(new Headers(created.headers).get("Content-Type"), "application/json");
  assert.equal(h.controller.store.get().route.baseline, baseline); assert.equal(h.controller.store.get().route.resultId, resultId);
  h.controller.setView("route"); assert.equal(h.controller.store.get().route.baseline, baseline);
  h.controller.resetScenario(); assert.equal(h.controller.store.get().route.baseline, baseline); assert.equal(h.controller.store.get().route.comparison, null); h.controller.dispose();
});

test("scenario selection release drift fails before saving an immutable record", async () => {
  const h = harness({selectionRelease: 2}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.edit("101", true, null); await h.controller.applyScenario("Block");
  assert.equal(h.calls.filter(c => c.path === "/scenarios" && c.body).length, 0); assert.match(h.controller.store.get().scenario.error, /identity changed/); h.controller.dispose();
});

test("polygon selection uses server exact directed IDs and applies a bounded batch", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  await h.controller.polygon([[-95.4,29.75],[-95.38,29.75],[-95.38,29.77]]);
  assert.deepEqual(h.controller.store.get().scenario.overrides.map(e => e.edge_id), ["101", "103"]);
  const sent = h.calls.find(c => c.path === "/scenarios/resolve-edges" && c.body.polygon); assert.deepEqual(sent.body.polygon.coordinates[0][0], [-95.4,29.75]); h.controller.dispose();
});

const vertices = [[-95.4,29.75],[-95.38,29.75],[-95.38,29.77]];
const selectedEdges = ids => response({data_pack:"dev-mini",graph_version:roadsFixture.graph_version,network_release_id:1,edge_ids:ids});

test("reset invalidates a pending polygon even if transport ignores abort; only subsequent explicit edits are saved", async () => {
  const deferred=pending(), h=harness({selection:()=>deferred.promise});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  const baseline=h.controller.store.get().route.baseline;
  h.controller.edit("107",true,null);
  h.controller.store.update(s=>({...s,map:{...s.map,drawing:true,polygon:vertices}}));
  const work=h.controller.polygon(vertices); await tick();
  h.controller.resetScenario();
  assert.deepEqual(h.controller.store.get().scenario.overrides,[]);
  deferred.resolve(selectedEdges(["101","103"])); await work;
  assert.deepEqual(h.controller.store.get().scenario.overrides,[]);
  assert.equal(h.controller.store.get().route.baseline,baseline);
  assert.equal(h.controller.store.get().map.drawing,false);
  assert.deepEqual(h.controller.store.get().map.polygon,[]);
  assert.equal(h.calls.find(c=>c.path==="/scenarios/resolve-edges"&&c.body.polygon).signal.aborted,true);
  h.controller.edit("103",false,"0"); await h.controller.applyScenario("Only my new edit");
  assert.deepEqual(h.calls.find(c=>c.path==="/scenarios"&&c.body).body.overrides,[{edge_id:"103",blocked:false,risk_override:0}]);
  h.controller.dispose();
});

test("cancelled polygon failures are ignored and cannot replace current UI state", async () => {
  const deferred=pending(), h=harness({selection:()=>deferred.promise});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.startDrawing(); const work=h.controller.polygon(vertices); await tick();
  h.controller.cancelDrawing(); deferred.resolve(response({error:{message:"Delayed selection failure"}},503));
  await work; assert.deepEqual(h.controller.store.get().scenario.overrides,[]);
  assert.equal(h.controller.store.get().notice,null); assert.equal(h.controller.store.get().map.drawing,false);
  h.controller.dispose();
});

test("a newer polygon supersedes a late selection and cancellation preserves existing manual edits", async () => {
  const first=pending(); let count=0;
  const h=harness({selection:()=>++count===1?first.promise:Promise.resolve(selectedEdges(["103"]))});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.edit("107",false,"0"); h.controller.startDrawing();
  const old=h.controller.polygon(vertices); await tick();
  h.controller.startDrawing(); await h.controller.polygon(vertices);
  first.resolve(selectedEdges(["101"])); await old;
  assert.deepEqual(h.controller.store.get().scenario.overrides.map(e=>e.edge_id),["103","107"]);
  h.controller.cancelDrawing(); assert.equal(h.controller.store.get().scenario.overrides.find(e=>e.edge_id==="107").risk_override,0);
  h.controller.dispose();
});

for (const action of ["endpoint", "pack", "view", "dispose"]) test(`polygon result is ignored after ${action} changes its context`, async () => {
  const deferred=pending(),h=harness({selection:()=>deferred.promise});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.startDrawing(); const work=h.controller.polygon(vertices); await tick();
  if(action==="endpoint") h.controller.updateEndpoint("origin",{lat:"29.76"});
  else if(action==="pack") await h.controller.setPack("eu-nl-de-be-2024");
  else if(action==="view") h.controller.setView("analytics");
  else h.controller.dispose();
  deferred.resolve(selectedEdges(["101","103"])); await work;
  assert.deepEqual(h.controller.store.get().scenario.overrides,[]);
  if(action!=="dispose") h.controller.dispose();
});

test("polygon rejects 501 edits atomically and accepts exactly 500 including an existing edit", async () => {
  const selectionIds = Array.from({length:501},(_,i)=>String(i+1));
  const roadData = {...roadsFixture, features:selectionIds.map(edge_id=>({...roadsFixture.features[0],properties:{...roadsFixture.features[0].properties,edge_id}}))};
  const h = harness({selectionIds,roadData}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("100",true,null);
  await assert.rejects(h.controller.polygon([[0,0],[1,0],[1,1]]),/Максимум 500/);
  assert.deepEqual(h.controller.store.get().scenario.overrides.map(e=>e.edge_id),["100"]);
  assert.equal(h.calls.some(c=>c.path==="/scenarios"&&c.body),false);
  selectionIds.pop(); await h.controller.polygon([[0,0],[1,0],[1,1]]);
  const edits=h.controller.store.get().scenario.overrides; assert.equal(edits.length,500); assert.equal(new Set(edits.map(e=>e.edge_id)).size,500);
  h.controller.dispose();
});

test("legacy URLs preserve signed IDs, coordinates, pack and scenario identity without redirect loops", () => {
  const old = `http://local.test/scenario-workspace.html?scenario_id=${scenarioId}&request=${encodeURIComponent(JSON.stringify({data_pack: "dev-mini", origin_node_id: "-1", destination_node_id: "0"}))}`;
  const url = legacyLocation(old), restored = readLocation(url); assert.equal(new URL(url).pathname, "/"); assert.equal(restored.view, "scenarios"); assert.equal(restored.request.origin_node_id, "-1");
  assert.equal(restored.scenarioId, scenarioId); assert.equal(legacyLocation(url), url);
  assert.equal(readLocation(legacyLocation("http://local.test/international.html")).pack, "eu-nl-de-be-2024");
  assert.throws(() => legacyLocation("http://local.test/map.html?data_pack=unknown"));
  assert.throws(() => legacyLocation("http://local.test/map.html?origin=1"));
  assert.throws(() => readLocation("http://local.test/?pack=dev-mini&request=%7Bbroken"));
});

test("valid coordinate draft is serialised and restored without calculating", async () => {
  const h = harness(); h.coordinates(); const href = locationFor(h.controller.store.get(), "http://local.test/");
  await h.controller.restore(href); assert.equal(h.controller.store.get().endpoints.origin.lat, "29.75");
  assert.equal(h.calls.some(c => c.path === "/routes/compare"), false); h.controller.dispose();
});

test("restored routing context keeps hazard, impact, pinned model and explicit zero lambda", async () => {
  const h = harness();
  const request = {data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6", risk_context: {hazard_id: "pinned-hazard", impact_version: "pinned-impact", model_version: "pinned-model", risk_lambda: 0}};
  await h.controller.restore(`http://local.test/?request=${encodeURIComponent(JSON.stringify(request))}`);
  assert.deepEqual(routeRequest(h.controller.store.get()).risk_context, request.risk_context);
  assert.equal(h.calls.some(c => c.path === "/routes/compare"), false); h.controller.dispose();
});

test("Back/Forward restoration advances the shell generation and preserves the live map status", async () => {
  const h = harness(); await h.controller.loadPack();
  h.controller.store.update(s => ({...s, generation: 40, map: {...s.map, status: "ready", message: "Карта готова", pick: "origin", drawing: true, polygon: [[0,0]]}}));
  await h.controller.restore('http://local.test/?pack=dev-mini&view=scenarios&request=' + encodeURIComponent(JSON.stringify({data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6"})));
  const s = h.controller.store.get();
  assert.equal(s.generation, 41); assert.equal(s.map.status, "ready"); assert.equal(s.map.message, "Карта готова");
  assert.equal(s.map.pick, null); assert.equal(s.map.drawing, false); assert.deepEqual(s.map.polygon, []);
  assert.equal(s.route.baseline, null); assert.equal(h.calls.some(c => c.body), false); h.controller.dispose();
});

test("restoring analytics on the same territory reloads options instead of leaving an empty panel", async () => {
  const store = createStore(initialState("dev-mini", "analytics")), calls = [];
  const doc = {createElement() {return {append() {}, addEventListener() {}, setAttribute() {}, style: {}, dataset: {}};}};
  const root = {ownerDocument: doc, replaceChildren() {}, append() {}};
  const api = {async json(path) {calls.push(path); return {data: path.startsWith("/impacts")
    ? [{run_id:"1", graph_version:"dev-mini-v1", network_release_id:"1", event:"demo", impact_version:"intersects-v1"}]
    : {freight_periods:[{freight_release_id:"3", period_start:"2026-01-01", period_end:"2027-01-01", provenance_kind:"synthetic"}], assignment_versions:[{graph_version:"dev-mini-v1", network_release_id:"1", assignment_version:"dev-mini-shortest-v1"}]}};}};
  const view = mountAnalytics({root, store, api, showDetails() {}}); await tick();
  assert.equal(store.get().analytics.status, "options"); assert.equal(calls.length, 2);
  store.update(initialState("dev-mini", "scenarios")); store.update(s => ({...s, view:"analytics"})); await tick();
  assert.equal(store.get().analytics.status, "options"); assert.equal(calls.length, 4); assert.equal(store.get().analytics.runs.length, 1);
  view.dispose(); store.dispose();
});

test("concurrent consumers share one graph fetch and preserve the immutable collection reference", async () => {
  const deferred = pending(); let count = 0;
  const api = createApi({base: "/api/v1", origin: "http://local.test", fetcher: async () => {count++; return deferred.promise;}});
  const first = api.roads("dev-mini", caps()), second = api.roads("dev-mini", caps());
  deferred.resolve(response(roadsFixture)); const [a, b] = await Promise.all([first, second]);
  assert.equal(count, 1); assert.equal(a, b); assert.equal(await api.roads("dev-mini", caps()), a); assert.equal(count, 1);
});

test("opening another saved scenario clears a previous result before the GET completes", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.edit("101",true,null); await h.controller.applyScenario("closure"); assert.equal(h.controller.store.get().route.resultId,resultId);
  const read=h.controller.readSaved(scenarioId); assert.equal(h.controller.store.get().route.resultId,null); assert.equal(h.controller.store.get().route.comparison,null);
  await read; assert.equal(h.controller.store.get().route.baseline,null); assert.equal(h.controller.store.get().scenario.record.id,scenarioId); h.controller.dispose();
});

test("historical result restoration uses GET only and works without current native/model", async () => {
  const catalog = caps(); catalog.ready = false; catalog.capabilities.routing = {state: "unavailable", reasons: [{code: "native_missing", message: "Native missing"}]};
  const historical = {id: resultId, scenario_id: scenarioId, status: "ok", graph_version: roadsFixture.graph_version, risk_version: comparison.risk_version,
    request: {data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6", scenario_id: scenarioId}, response: comparison, created_at: "2026-11-24T12:00:00Z"};
  const h = harness({catalog, historical}); await h.controller.restore(`http://local.test/?pack=dev-mini&view=scenarios&scenario_id=${scenarioId}&result_id=${resultId}`);
  assert.equal(h.calls.some(c => c.body !== null), false, "GET restoration must not infer, resolve or publish");
  assert.equal(h.controller.store.get().route.status, "historical"); assert.deepEqual(h.controller.store.get().route.comparison, comparison); h.controller.dispose();
});

test("historical unreachable result keeps identity, no geometry and no recalculation", async () => {
  const historical = {id: resultId, scenario_id: scenarioId, status: "unreachable", graph_version: roadsFixture.graph_version, risk_version: comparison.risk_version,
    request: {data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "6", scenario_id: scenarioId}, response: {reason: "unreachable"}, created_at: "2026-11-24T12:00:00Z"};
  const h = harness({historical}); await h.controller.restore(`http://local.test/?scenario_id=${scenarioId}&result_id=${resultId}`);
  assert.equal(h.controller.store.get().route.comparison, null); assert.equal(h.controller.store.get().route.resultId, resultId); assert.equal(h.controller.store.get().route.unreachable, true); assert.equal(h.calls.some(c => c.body), false); h.controller.dispose();
});

test("historical diagnostic envelopes preserve both frozen comparisons without inference", async () => {
  const diagnostic = structuredClone(diagnosticFixture);
  diagnostic.context.scenario_id = scenarioId; diagnostic.context.request.scenario_id = scenarioId;
  const historical = {id:resultId,scenario_id:scenarioId,status:"ok",graph_version:diagnostic.context.graph_version,risk_version:diagnostic.context.model_version,
    request:diagnostic.context.request,response:diagnostic,created_at:"2026-11-24T12:00:00Z"};
  const catalog=caps();catalog.ready=false;catalog.capabilities.routing={state:"unavailable",reasons:[{code:"native_missing",message:"Native missing"}]};
  const h=harness({catalog,historical});await h.controller.restore(`http://local.test/?scenario_id=${scenarioId}&result_id=${resultId}`);
  assert.equal(h.controller.store.get().route.status,"historical");assert.deepEqual(h.controller.store.get().route.baseline,diagnostic.baseline.comparison);assert.deepEqual(h.controller.store.get().route.comparison,diagnostic.scenario.comparison);assert.equal(h.calls.some(c=>c.body),false);h.controller.dispose();
});

test("strict zero route response is accepted only with empty edges, zero metrics and null geometry", async () => {
  const zero = {status: "ok", edge_ids: [], distance_m: 0, weighted_risk: 0, max_edge_risk: 0, geometry: null};
  const h = harness({route: () => response({...comparison, shortest: zero, safest: zero})}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  assert.equal(h.controller.store.get().route.baseline.shortest.geometry, null); h.controller.dispose();
  for (const bad of [{...zero, edge_ids: ["101"]}, {...zero, weighted_risk: .1}, {...zero, geometry: {type: "LineString", coordinates: [[1,1],[1,1]]}}]) {
    const x = harness({route: () => response({...comparison, shortest: bad, safest: zero})}); await x.controller.loadPack(); x.coordinates(); await x.controller.calculate(); assert.equal(x.controller.store.get().route.baseline, null); assert.equal(x.controller.store.get().route.status, "error"); x.controller.dispose();
  }
});

test("invalid numeric values and noncanonical IDs are rejected before transport", () => {
  for (const value of ["-0", "+1", "01", "9223372036854775808"]) assert.equal(isId(value), false);
  const state = initialState(); state.endpoints.origin = {...state.endpoints.origin, mode: "coordinates", lat: "", lon: "0"}; assert.throws(() => routeRequest(state));
  state.endpoints.origin.lat = "NaN"; assert.throws(() => routeRequest(state));
  state.endpoints.origin.lat = "91"; assert.throws(() => routeRequest(state));
  const request = {data_pack: "dev-mini", origin: {lat: 1, lon: 2}, destination: {lat: 3, lon: 4}}, r = resolution(request, caps());
  r.destination.input.lon = 5; assert.throws(() => validateResolution(r, {...request, destination: {lat: 3, lon: 4}}, caps()));
});

test("map adapter owns one instance, rejects stale contexts and keeps overlays through tile/style failure", async () => {
  class FakeMap {
    constructor() {this.handlers = new Map(); this.sources = new Map(); this.layers = new Map(); this.removed = 0; this.fits = []; FakeMap.instances.push(this);}
    on(name, fn) {this.handlers.set(name, fn);} off() {} addControl() {} getCanvas() {return {addEventListener() {}, removeEventListener() {}};}
    getSource(id) {return this.sources.get(id);} addSource(id, options) {this.sources.set(id, {data: options.data, setData(value) {this.data = value;}});}
    getLayer(id) {return this.layers.get(id);} addLayer(layer) {this.layers.set(layer.id, layer);} setLayoutProperty(id, key, value) {this.layers.get(id).layout[key] = value;}
    getContainer() {return {};}
    fitBounds(...args) {this.fits.push(args);} resize() {} remove() {this.removed++;} queryRenderedFeatures() {return [];} setStyle() {}
  }
  FakeMap.instances = []; const statuses = [];
  const adapter = await createMap({container: {}, library: {Map: FakeMap, NavigationControl: class {}, AttributionControl: class {}}, onStatus: s => statuses.push(s)});
  const map = FakeMap.instances[0]; map.handlers.get("style.load")(); await adapter.ready;
  const context = {pack: "dev-mini", graphVersion: "dev-mini-v1", generation: 1, analyticsIdentity: "run-1"}; adapter.setContext(context);
  assert.equal(adapter.updateLayers({context, collections: {roads: roadsFixture}}), true);
  adapter.setLayerVisibility("roads", false); assert.equal(map.getLayer("fdr-roads-line").layout.visibility, "none");
  assert.equal(map.getLayer("fdr-demoNodes-point").layout.visibility, "none");
  assert.equal(adapter.updateLayers({context: {...context, generation: 0}, collections: {roads: {features: []}}}), false);
  map.handlers.get("error")({sourceId: "fdr-basemap", error: Error("tile error")}); assert.equal(statuses.at(-1).status, "warning"); assert.deepEqual(map.getSource("fdr-roads").data.features, roadsFixture.features);
  map.handlers.get("style.load")(); assert.equal(map.getLayer("fdr-roads-line").layout.visibility, "none");
  assert.equal(map.getLayer("fdr-demoNodes-point").layout.visibility, "none");
  adapter.setLayerVisibility("roads", true);
  assert.equal(map.getLayer("fdr-roads-line").layout.visibility, "visible");
  assert.equal(map.getLayer("fdr-demoNodes-point").layout.visibility, "visible");
  adapter.fitRoute(null); assert.equal(map.fits.length, 0, "zero route invents no fit/geometry");
  const renderedRoads = map.getSource("fdr-roads").data;
  const next = {...context, generation: 2}; adapter.setContext(next); adapter.updateLayers({context: next, collections: {roads: roadsFixture}});
  assert.equal(map.getSource("fdr-roads").data, renderedRoads, "editing an endpoint must not clone and resend the EU-sized graph");
  const analysis = {...next, analyticsIdentity: "run-2"}; assert.equal(adapter.setContext(analysis), true, "view metadata has an independent map render generation");
  assert.equal(adapter.updateLayers({context: next, collections: {roads: roadsFixture}}), false);
  adapter.setLayerVisibility("basemap", false);
  adapter.setContext({...analysis, pack: "eu-nl-de-be-2024", generation: 3}); assert.equal(map.getSource("fdr-roads").data.features.length, 0);
  adapter.dispose(); adapter.dispose(); assert.equal(map.removed, 1); assert.equal(FakeMap.instances.length, 1);
});

for (const mode of ["address", "coordinates", "id"]) test(`clearing ${mode} input preserves its mode, the other endpoint and discards a pending search`, async () => {
  const deferred = pending(), h = harness({search: () => deferred.promise});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.updateEndpoint("origin", {mode, text: "Old address", lat: "29.75", lon: "-95.4"});
  const destination = h.controller.store.get().endpoints.destination;
  const work = h.controller.search("origin"); await tick();
  h.controller.clearEndpoint("origin");
  const s = h.controller.store.get();
  assert.equal(s.endpoints.origin.mode, mode); assert.equal(s.endpoints.destination, destination);
  assert.equal(s.endpoints.origin.text, ""); assert.equal(s.endpoints.origin.lat, ""); assert.equal(s.endpoints.origin.lon, "");
  assert.equal(s.endpoints.origin.selected, null); assert.equal(s.endpoints.origin.status, "idle"); assert.equal(s.route.baseline, null);
  const searchCall = h.calls.find(c => c.path === "/geocoding/search"); assert.equal(searchCall.signal.aborted, true);
  deferred.resolve(response({data_pack: "dev-mini", query: "Old address", provider: "demo-catalog", candidates: []})); await work;
  assert.equal(h.controller.store.get().endpoints.origin.status, "idle"); h.controller.dispose();
});

test("cancelled territory navigation preserves edits, pending polygon and all current state", async () => {
  const decision = pending(), selection = pending(), confirmations = [];
  const h = harness({confirmDiscard: value => {confirmations.push(value); return decision.promise;}, selection: () => selection.promise});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", false, "0");
  h.controller.startDrawing();
  const work = h.controller.polygon([[-95.4,29.75],[-95.38,29.75],[-95.38,29.77]]); await tick();
  const before = h.controller.store.get(), request = h.calls.find(c => c.body?.polygon);
  assert.equal(before.map.polygonStatus, "loading");
  const transition = h.controller.setPack("eu-nl-de-be-2024"); await tick();
  assert.equal(h.controller.store.get(), before); assert.equal(request.signal.aborted, false);
  decision.resolve(false); assert.equal(await transition, false);
  assert.equal(h.controller.store.get(), before); assert.equal(request.signal.aborted, false);
  assert.equal(confirmations[0].reason, "pack"); assert.equal(confirmations[0].target.pack, "eu-nl-de-be-2024");
  selection.resolve(response({data_pack: "dev-mini", graph_version: caps().graph.graph_version, network_release_id: 1, edge_ids: ["103"]}));
  await work; assert.equal(h.controller.store.get().scenario.overrides.length, 2); h.controller.dispose();
});

test("cancelled history restoration leaves URL rollback to the browser adapter without fetching or clearing", async () => {
  const navigations = [], h = harness({confirmDiscard: () => false, onNavigate: (state, replace) => navigations.push({state, replace})});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  const before = h.controller.store.get(), url = locationFor(before, "http://local.test/"), count = h.calls.length;
  navigations.length = 0;
  assert.equal(await h.controller.restore("http://local.test/?pack=eu-nl-de-be-2024&view=scenarios"), false);
  assert.equal(h.controller.store.get(), before); assert.equal(h.calls.length, count);
  assert.equal(navigations.length, 0, "controller must not replace the traversed history entry");
  assert.equal(locationFor(h.controller.store.get(), "http://local.test/"), url); h.controller.dispose();
});

test("view-only Back/Forward preserves the active baseline and unsaved scenario", async () => {
  const h = harness({confirmDiscard: () => {throw Error("view-only navigation must not discard a scenario");}});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  const before = h.controller.store.get(), url = new URL(locationFor(before, "http://local.test/")); url.searchParams.set("view", "analytics");
  const count = h.calls.length;
  assert.equal(await h.controller.restore(url.href), true);
  const after = h.controller.store.get(); assert.equal(after.view, "analytics");
  assert.equal(after.route.baseline, before.route.baseline); assert.equal(after.scenario, before.scenario); assert.equal(h.calls.length, count);
  h.controller.dispose();
});

test("opening saved data can be cancelled before losing an unsaved scenario", async () => {
  const h = harness({confirmDiscard: () => false}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.edit("101", true, null); const before = h.controller.store.get(), count = h.calls.length;
  assert.equal(await h.controller.readSaved(scenarioId), false); assert.equal(h.controller.store.get(), before); assert.equal(h.calls.length, count);
  h.controller.dispose();
});

test("territory drafts restore inputs, name and manual zero only for their identity and require an explicit baseline", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.edit("101", false, "0"); h.controller.edit("103", true, null);
  h.controller.store.update(s => ({...s, scenario: {...s.scenario, name: "Мой черновик"}}));
  const before = h.controller.store.get(), postCount = () => h.calls.filter(c => c.body !== null).length, posts = postCount();
  await h.controller.setPack("eu-nl-de-be-2024");
  assert.deepEqual(h.controller.store.get().scenario.overrides, []); assert.equal(h.controller.store.get().endpoints.origin.lat, "");
  await h.controller.setPack("dev-mini");
  const restored = h.controller.store.get();
  assert.equal(postCount(), posts, "switching packs and restoring a draft is GET-only");
  assert.equal(restored.endpoints.origin.lat, before.endpoints.origin.lat); assert.equal(restored.scenario.name, "Мой черновик");
  assert.deepEqual(restored.scenario.overrides, before.scenario.overrides); assert.equal(restored.scenario.draft, true);
  assert.equal(restored.route.baseline, null); assert.equal(restored.route.diagnostics, null); assert.equal(restored.route.status, "idle");
  assert.throws(() => h.controller.edit("102", true, null), /Сначала/);
  await h.controller.calculate();
  assert.equal(h.controller.store.get().scenario.draft, false); assert.equal(h.controller.store.get().scenario.name, "Мой черновик");
  assert.deepEqual(h.controller.store.get().scenario.overrides, before.scenario.overrides);
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 2);
  assert.equal(h.calls.some(c => c.path === "/scenarios" && c.body), false); h.controller.dispose();
});

test("Back/Forward draft restoration accepts the same pinned model without inference", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  const before = h.controller.store.get(), href = locationFor(before, "http://local.test/");
  assert.ok(before.route.request.risk_context.model_version);
  await h.controller.setPack("eu-nl-de-be-2024"); const posts = h.calls.filter(c => c.body).length;
  await h.controller.restore(href);
  assert.equal(h.controller.store.get().scenario.draft, true); assert.deepEqual(h.controller.store.get().scenario.overrides, before.scenario.overrides);
  assert.equal(h.calls.filter(c => c.body).length, posts); assert.equal(h.controller.store.get().route.baseline, null); h.controller.dispose();
});

for (const key of ["graph_version", "network_release_id"]) test(`draft edits do not cross changed ${key}`, async () => {
  const catalog = caps(), h = harness({catalog}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  await h.controller.setPack("eu-nl-de-be-2024"); catalog.graph[key] = key === "graph_version" ? "replacement-v2" : "2";
  await h.controller.setPack("dev-mini");
  assert.deepEqual(h.controller.store.get().scenario.overrides, []); assert.equal(h.controller.store.get().scenario.draft, false);
  assert.equal(h.controller.store.get().endpoints.origin.lat, ""); h.controller.dispose();
});

test("a late confirmation cannot replace a more recent accepted destination", async () => {
  const first = pending(), second = pending(); let count = 0;
  const h = harness({confirmDiscard: () => (++count === 1 ? first : second).promise}); await h.controller.loadPack(); h.coordinates();
  const older = h.controller.setPack("eu-nl-de-be-2024"), newer = h.controller.setPack("osm-houston-downtown");
  second.resolve(true); assert.equal(await newer, true); first.resolve(true); assert.equal(await older, false);
  assert.equal(h.controller.store.get().pack, "osm-houston-downtown"); h.controller.dispose();
});

test("polygon progress reports current errors, keeps vertices and resets on cancellation", async () => {
  const deferred = pending(), h = harness({selection: () => deferred.promise}); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate();
  h.controller.startDrawing(); const vertices = [[-95.4,29.75],[-95.38,29.75],[-95.38,29.77]];
  h.controller.store.update(s => ({...s, map: {...s.map, polygon: vertices}}));
  await assert.rejects(h.controller.polygon(vertices.slice(0, 2)), /трёх/);
  assert.equal(h.controller.store.get().map.polygonStatus, "error"); assert.match(h.controller.store.get().map.polygonError, /трёх/);
  assert.equal(h.calls.some(c => c.body?.polygon), false);
  const work = h.controller.polygon(vertices); await tick(); assert.equal(h.controller.store.get().map.polygonStatus, "loading");
  assert.equal(h.controller.store.get().map.polygonError, null);
  deferred.resolve(response({data_pack: "dev-mini", graph_version: caps().graph.graph_version, network_release_id: 1, edge_ids: []}));
  await assert.rejects(work, /не пересекает/); const failed = h.controller.store.get();
  assert.equal(failed.map.polygonStatus, "error"); assert.equal(failed.map.drawing, true); assert.equal(failed.map.polygon, vertices);
  assert.deepEqual(failed.scenario.overrides, []);
  h.controller.cancelDrawing(); assert.equal(h.controller.store.get().map.polygonStatus, "idle"); assert.equal(h.controller.store.get().map.polygonError, null);
  h.controller.dispose();
});

test("unknown routing permits explicitly loading a saved scenario into a fresh baseline", async () => {
  const catalog = caps(); catalog.ready = false; catalog.capabilities.routing = {state: "unknown", reasons: [{code:"geometry_not_verified", message:"Not verified"}]};
  const h = harness({catalog}); await h.controller.loadPack(); h.coordinates(); await h.controller.readSaved(scenarioId);
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 0);
  await h.controller.useSavedEdits();
  assert.equal(h.controller.store.get().route.status, "ready"); assert.equal(h.controller.store.get().scenario.record.id, scenarioId);
  assert.equal(h.calls.filter(c => c.path === "/routes/compare").length, 1);
  assert.equal(h.calls.some(c => c.path === "/scenarios" && c.body), false); h.controller.dispose();
});

test("a name-only recovered draft survives the explicit baseline calculation", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates();
  h.controller.store.update(s => ({...s, scenario: {...s.scenario, name: "Без перекрытий"}}));
  await h.controller.setPack("eu-nl-de-be-2024"); await h.controller.setPack("dev-mini");
  assert.equal(h.controller.store.get().scenario.draft, true); await h.controller.calculate();
  assert.equal(h.controller.store.get().scenario.name, "Без перекрытий"); assert.equal(h.controller.store.get().scenario.draft, false);
  assert.deepEqual(h.controller.store.get().scenario.overrides, []); h.controller.dispose();
});

test("draft recovery cannot overwrite input entered while that territory's roads are loading", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  await h.controller.setPack("eu-nl-de-be-2024");
  const original = h.api.roads, gate = pending(); h.api.roads = async (...args) => {await gate.promise; return original(...args);};
  const work = h.controller.setPack("dev-mini"); await tick();
  h.controller.updateEndpoint("origin", {mode: "id", text: "-1"});
  gate.resolve(); await work;
  assert.equal(h.controller.store.get().endpoints.origin.text, "-1"); assert.equal(h.controller.store.get().endpoints.origin.mode, "id");
  assert.deepEqual(h.controller.store.get().scenario.overrides, []); h.controller.dispose();
});

test("failed explicit baseline keeps recovered edits and permits a later explicit retry", async () => {
  let fail = false;
  const h = harness({route: () => fail ? response({detail: "Native unavailable"}, 503) : response(comparison)});
  await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", false, "0");
  await h.controller.setPack("eu-nl-de-be-2024"); await h.controller.setPack("dev-mini");
  fail = true; await h.controller.calculate();
  assert.equal(h.controller.store.get().scenario.draft, true); assert.equal(h.controller.store.get().scenario.overrides[0].risk_override, 0);
  assert.equal(h.controller.store.get().route.status, "error");
  fail = false; await h.controller.calculate();
  assert.equal(h.controller.store.get().scenario.draft, false); assert.equal(h.controller.store.get().scenario.overrides[0].risk_override, 0);
  assert.equal(h.calls.some(c => c.path === "/scenarios" && c.body), false); h.controller.dispose();
});

test("old graph progress cannot overwrite the current territory or the map's tile warning", async () => {
  const h = harness(), requests = [];
  h.api.capabilities = async pack => caps(pack);
  h.api.roads = (_pack, _caps, _signal, progress) => {const gate = pending(); requests.push({gate, progress}); return gate.promise;};
  h.controller.store.update(s => ({...s, map: {...s.map, status: "warning", message: "Подложка недоступна"}}));
  const old = h.controller.loadPack(); await tick();
  requests[0].progress({phase: "index", completed: 2, total: 4});
  assert.equal(h.controller.store.get().roadsProgress.completed, 2);
  const next = h.controller.setPack("eu-nl-de-be-2024");
  for (let i = 0; i < 20 && requests.length < 2; i++) await tick();
  assert.equal(requests.length, 2);
  requests[0].progress({phase: "ready", completed: 4, total: 4}); assert.equal(h.controller.store.get().roadsProgress, null);
  requests[1].progress({phase: "index", completed: 3, total: 6});
  requests[1].gate.resolve(roadsFixture); await next; requests[0].gate.resolve(roadsFixture); await old;
  assert.equal(h.controller.store.get().roadsProgress.completed, 3);
  assert.equal(h.controller.store.get().map.status, "warning"); assert.equal(h.controller.store.get().map.message, "Подложка недоступна"); h.controller.dispose();
});

test("restoring another analytics selection invalidates its old data while retaining the scenario", async () => {
  const h = harness(); await h.controller.loadPack(); h.coordinates(); await h.controller.calculate(); h.controller.edit("101", true, null);
  const before = h.controller.store.get();
  h.controller.store.update(s => ({...s, analytics: {...s.analytics, status: "ready", data: {old: true}}}));
  const href = new URL(locationFor(before, "http://local.test/")); href.searchParams.set("view", "analytics");
  for (const [key, value] of Object.entries({run_id: "1", freight_release_id: "2", assignment_version: "v1", period_start: "2026-01-01", period_end: "2027-01-01"})) href.searchParams.set(key, value);
  await h.controller.restore(href.href);
  const state = h.controller.store.get(); assert.equal(state.analytics.status, "idle"); assert.equal(state.analytics.data, null);
  assert.equal(state.analytics.selection.run_id, "1"); assert.equal(state.scenario, before.scenario); assert.equal(state.route.baseline, before.route.baseline); h.controller.dispose();
});

for (const view of ['analytics','scenarios']) for (const history of [false,true]) test(`leaving route for ${view} through ${history ? 'history' : 'tabs'} cancels point picking without changing the route`,async()=>{
  const h=harness();await h.controller.loadPack();h.coordinates();await h.controller.calculate();
  const before=h.controller.store.get(),count=h.calls.length;
  h.controller.store.update(s=>({...s,map:{...s.map,pick:'origin'}}));
  if(history){const url=new URL(locationFor(h.controller.store.get(),'http://local.test/'));url.searchParams.set('view',view);await h.controller.restore(url.href);}
  else h.controller.setView(view);
  assert.equal(h.controller.store.get().map.pick,null);
  h.controller.pick('origin',{lat:29.77,lon:-95.31});
  const after=h.controller.store.get();assert.equal(after.route.baseline,before.route.baseline);
  assert.equal(after.endpoints,before.endpoints);assert.equal(h.calls.length,count);
  h.controller.setView('route');h.controller.pick('origin',{lat:29.76,lon:-95.38});
  assert.equal(h.controller.store.get().endpoints.origin.lat,'29.76');assert.equal(h.controller.store.get().route.baseline,null);
  h.controller.dispose();
});

test('manual territory retry refetches roads, clears unavailable cached geometry, and can recover',async()=>{
  let fail=false,revision=1;
  const h=harness({roadResponse:()=>fail ? response({detail:'Road snapshot unavailable'},503) : response({...roadsFixture,revision})});
  await h.controller.loadPack();const cached=h.controller.store.get().roads;assert.equal(cached.revision,1);
  await h.controller.loadPack();assert.equal(h.calls.filter(c=>c.path==='/roads').length,1);
  fail=true;await h.controller.reload();
  let s=h.controller.store.get();assert.equal(h.calls.filter(c=>c.path==='/roads').length,2);
  assert.equal(s.roads,null);assert.ok(s.capabilityError);assert.equal(s.route.baseline,null);
  fail=false;revision=2;await h.controller.reload();s=h.controller.store.get();
  assert.equal(h.calls.filter(c=>c.path==='/roads').length,3);assert.equal(s.roads.revision,2);
  assert.notEqual(s.roads,cached);assert.equal(s.capabilityError,null);
  assert.equal(h.calls.some(c=>c.body),false);h.controller.dispose();
});

test('declining manual retry preserves the current roads cache and issues no request',async()=>{
  const h=harness({confirmDiscard:()=>false});await h.controller.loadPack();h.coordinates();
  const before=h.controller.store.get(),count=h.calls.length;
  assert.equal(await h.controller.reload(),false);assert.equal(h.controller.store.get(),before);
  assert.equal(h.calls.length,count);assert.equal(await h.api.roads('dev-mini',caps()),before.roads);
  assert.equal(h.calls.length,count);h.controller.dispose();
});

for (const failing of ['roads','capabilities']) test(`repeated ${failing} failures preserve the complete local scenario draft until explicit recalculation`,async()=>{
  let fail=false;
  const h=harness({roadResponse:()=>fail && failing==='roads' ? response({detail:'Road unavailable'},503) : response(roadsFixture)});
  const originalCaps=h.api.capabilities;h.api.capabilities=(...args)=>fail && failing==='capabilities' ? Promise.reject(Error('Capabilities unavailable')) : originalCaps(...args);
  await h.controller.loadPack();h.coordinates();await h.controller.calculate();
  h.controller.edit('101',true,null);h.controller.edit('103',false,'0');
  h.controller.store.update(s=>({...s,scenario:{...s.scenario,name:'Сохранить мой сценарий'}}));
  const before=h.controller.store.get(),edits=structuredClone(before.scenario.overrides),risk=before.route.request.risk_context,posts=h.calls.filter(c=>c.body).length;
  fail=true;await h.controller.reload();await h.controller.reload();
  fail=false;await h.controller.reload();let state=h.controller.store.get();
  assert.equal(state.scenario.name,'Сохранить мой сценарий');assert.deepEqual(state.scenario.overrides,edits);
  assert.equal(state.scenario.draft,true);assert.equal(state.route.baseline,null);
  assert.equal(state.scenario.record,null);assert.equal(state.scenario.savedId,null);
  assert.deepEqual(state.riskContext,risk);assert.equal(h.calls.filter(c=>c.body).length,posts);
  await h.controller.calculate();state=h.controller.store.get();
  assert.equal(state.scenario.name,'Сохранить мой сценарий');assert.deepEqual(state.scenario.overrides,edits);
  assert.equal(state.scenario.draft,false);assert.equal(h.calls.some(c=>c.path==='/scenarios' && c.body),false);
  h.controller.dispose();
});

test('renaming a pending draft after a capabilities failure keeps the new name and existing closure',async()=>{
  const h=harness();await h.controller.loadPack();h.coordinates();await h.controller.calculate();h.controller.edit('101',true,null);
  const original=h.api.capabilities;h.api.capabilities=async()=>{throw Error('Capabilities unavailable');};
  await h.controller.reload();h.controller.store.update(s=>({...s,scenario:{...s.scenario,name:'Новое название во время ошибки'}}));
  h.api.capabilities=original;await h.controller.reload();await h.controller.calculate();
  assert.equal(h.controller.store.get().scenario.name,'Новое название во время ошибки');
  assert.deepEqual(h.controller.store.get().scenario.overrides.map(e=>e.edge_id),['101']);h.controller.dispose();
});

for(const changed of ['endpoint','risk']) test(`a genuine ${changed} edit during reload prevents late recovery of old overrides`,async()=>{
  let wait=false;const gate=pending();
  const h=harness({roadResponse:()=>wait ? gate.promise : response(roadsFixture)});
  await h.controller.loadPack();h.coordinates();await h.controller.calculate();h.controller.edit('101',true,null);
  wait=true;const loading=h.controller.reload();await tick();
  if(changed==='endpoint')h.controller.updateEndpoint('origin',{lat:'29.751'});else h.controller.setRisk(true,'7');
  gate.resolve(response(roadsFixture));await loading;
  const state=h.controller.store.get();assert.deepEqual(state.scenario.overrides,[]);
  assert.equal(changed==='endpoint' ? state.endpoints.origin.lat : state.lambda,changed==='endpoint' ? '29.751' : '7');
  h.controller.dispose();
});

for(const changed of ['graph_version','network_release_id']) test(`manual reload never transfers scenario edits across changed ${changed}`,async()=>{
  const catalog=caps();const h=harness({catalog});await h.controller.loadPack();h.coordinates();await h.controller.calculate();h.controller.edit('101',true,null);
  h.controller.store.update(s=>({...s,scenario:{...s.scenario,name:'Старый снимок'}}));
  catalog.graph[changed]=changed==='graph_version' ? 'replacement-graph' : '2';
  await h.controller.reload();const state=h.controller.store.get();
  assert.deepEqual(state.scenario.overrides,[]);assert.equal(state.scenario.name,'Перекрытие дороги');assert.equal(state.scenario.draft,false);
  assert.equal(h.calls.some(c=>c.path==='/scenarios' && c.body),false);h.controller.dispose();
});

for(const edit of ['name','endpoint']) test(`edits after a capabilities failure survive leaving the pack (${edit})`,async()=>{
  const h=harness();await h.controller.loadPack();h.coordinates();await h.controller.calculate();h.controller.edit('101',true,null);
  h.controller.store.update(s=>({...s,scenario:{...s.scenario,name:'До ошибки'}}));
  const original=h.api.capabilities;h.api.capabilities=async()=>{throw Error('Capabilities unavailable');};
  await h.controller.reload();
  if(edit==='name')h.controller.store.update(s=>({...s,scenario:{...s.scenario,name:'После ошибки'}}));
  else h.controller.updateEndpoint('origin',{lat:'29.751'});
  h.api.capabilities=original;await h.controller.setPack('eu-nl-de-be-2024');await h.controller.setPack('dev-mini');
  const state=h.controller.store.get();
  if(edit==='name') {assert.equal(state.scenario.name,'После ошибки');assert.deepEqual(state.scenario.overrides.map(e=>e.edge_id),['101']);}
  else {assert.equal(state.endpoints.origin.lat,'29.751');assert.deepEqual(state.scenario.overrides,[]);}
  assert.equal(state.route.baseline,null);h.controller.dispose();
});

test('temporary ML unavailability masks execution without erasing the manual-risk draft choice',async()=>{
  const catalog=caps();const h=harness({catalog});await h.controller.loadPack();h.coordinates();await h.controller.calculate();h.controller.edit('101',false,'0');
  const posts=h.calls.filter(c=>c.body).length;
  catalog.capabilities.ml={state:'unavailable',reasons:[{code:'model_unavailable',message:'Model unavailable'}]};
  await h.controller.reload();assert.equal(h.controller.store.get().useRisk,false);
  assert.equal(h.controller.store.get().scenario.overrides[0].risk_override,0);
  catalog.capabilities.ml=ready();await h.controller.reload();
  assert.equal(h.controller.store.get().useRisk,true);assert.equal(h.calls.filter(c=>c.body).length,posts);
  await h.controller.calculate();const state=h.controller.store.get();
  assert.equal(state.scenario.draft,false);assert.equal(state.scenario.overrides[0].risk_override,0);
  assert.ok(state.route.request.risk_context.model_version);h.controller.dispose();
});

async function enterFailedDraftTerritory(failing = "capabilities", catalog = caps(), returnUrl = null) {
  let outage = false;
  const h = harness({catalog, roadResponse: query => {
    const pack = query.get("data_pack");
    return outage && failing === "roads" && pack === "dev-mini"
      ? response({detail: "Road snapshot unavailable"}, 503)
      : response({...roadsFixture, graph_version: (pack === catalog.id ? catalog : caps(pack)).graph.graph_version});
  }});
  const originalCapabilities = h.api.capabilities;
  h.api.capabilities = (pack, ...args) => outage && failing === "capabilities" && pack === "dev-mini"
    ? Promise.reject(Error("Capabilities unavailable")) : originalCapabilities(pack, ...args);
  await h.controller.loadPack(); h.coordinates(); h.controller.setRisk(true, "7"); await h.controller.calculate();
  h.controller.edit("101", true, null); h.controller.edit("103", false, "0");
  h.controller.store.update(s => ({...s, scenario: {...s.scenario, name: "До отказа"}}));
  const expected = structuredClone(h.controller.store.get());
  expected.scenario.name = "Переименован во время отказа";
  const posts = h.calls.filter(c => c.body).length;
  outage = true; await h.controller.reload();
  h.controller.store.update(s => ({...s, scenario: {...s.scenario, name: expected.scenario.name}}));
  await h.controller.setPack("osm-houston-downtown");
  if (returnUrl) await h.controller.restore(returnUrl(expected));
  else await h.controller.setPack("dev-mini");
  assert.ok(h.controller.store.get().capabilityError, "return must fail while Demo is still unavailable");
  assert.equal(h.calls.filter(c => c.body).length, posts, "failed reentry must remain GET-only");
  return {...h, expected, posts, restoreApi() {outage = false;}};
}

for (const failing of ["capabilities", "roads"]) test(`a pending draft survives ${failing} outage, failed reentry and successful retry`, async () => {
  const h = await enterFailedDraftTerritory(failing);
  await h.controller.reload(); // Repeated failed retries must not consume the checkpoint.
  h.restoreApi(); await h.controller.reload();
  let state = h.controller.store.get();
  assert.equal(state.scenario.name, h.expected.scenario.name);
  assert.deepEqual(state.scenario.overrides, h.expected.scenario.overrides);
  for (const side of ["origin", "destination"]) {
    assert.equal(state.endpoints[side].mode, h.expected.endpoints[side].mode);
    assert.equal(state.endpoints[side].lat, h.expected.endpoints[side].lat);
    assert.equal(state.endpoints[side].lon, h.expected.endpoints[side].lon);
  }
  assert.equal(state.lambda, "7"); assert.equal(state.useRisk, true);
  assert.deepEqual(state.riskContext, h.expected.route.request.risk_context);
  assert.equal(state.scenario.draft, true); assert.equal(state.route.baseline, null);
  assert.equal(h.calls.filter(c => c.body).length, h.posts, "recovery cannot calculate or save implicitly");
  await h.controller.calculate(); state = h.controller.store.get();
  assert.equal(state.scenario.name, h.expected.scenario.name);
  assert.deepEqual(state.scenario.overrides, h.expected.scenario.overrides);
  assert.equal(state.scenario.draft, false); assert.ok(state.route.baseline);
  assert.equal(h.calls.some(c => c.path === "/scenarios" && c.body), false);
  await h.controller.setPack("osm-houston-downtown"); await h.controller.setPack("dev-mini");
  assert.equal(h.controller.store.get().scenario.name, h.expected.scenario.name);
  assert.deepEqual(h.controller.store.get().scenario.overrides, h.expected.scenario.overrides);
  h.controller.dispose();
});

for (const edit of ["name", "endpoint", "clear"]) test(`a genuine ${edit} edit after failed reentry is not replaced by a pending checkpoint`, async () => {
  const h = await enterFailedDraftTerritory();
  if (edit === "name") h.controller.store.update(s => ({...s, scenario: {...s.scenario, name: "Новое имя после возврата"}}));
  else if (edit === "endpoint") h.controller.updateEndpoint("origin", {mode: "coordinates", lat: "29.751", lon: "-95.39"});
  else h.controller.clearEndpoint("origin");
  h.restoreApi(); await h.controller.reload();
  const state = h.controller.store.get();
  if (edit === "name") assert.equal(state.scenario.name, "Новое имя после возврата");
  else {
    assert.equal(state.endpoints.origin.lat, edit === "endpoint" ? "29.751" : "");
    assert.equal(state.endpoints.origin.lon, edit === "endpoint" ? "-95.39" : "");
    assert.deepEqual(state.scenario.overrides, []);
  }
  assert.equal(h.calls.filter(c => c.body).length, h.posts);
  await h.controller.setPack("osm-houston-downtown"); await h.controller.setPack("dev-mini");
  if (edit === "name") assert.equal(h.controller.store.get().scenario.name, "Новое имя после возврата");
  else assert.deepEqual(h.controller.store.get().scenario.overrides, []);
  h.controller.dispose();
});

for (const changed of ["graph_version", "network_release_id"]) test(`pending recovery after failed reentry rejects a changed ${changed}`, async () => {
  const catalog = caps(), h = await enterFailedDraftTerritory("capabilities", catalog);
  catalog.graph[changed] = changed === "graph_version" ? "replacement-after-outage" : "2";
  h.restoreApi(); await h.controller.reload(); const state = h.controller.store.get();
  assert.equal(state.scenario.name, "Перекрытие дороги"); assert.deepEqual(state.scenario.overrides, []);
  assert.equal(state.scenario.draft, false); assert.equal(state.endpoints.origin.lat, "");
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

test("an edit while successful pending reentry recovery waits for roads cannot be overwritten", async () => {
  const h = await enterFailedDraftTerritory(), gate = pending(), originalRoads = h.api.roads;
  let waiting = false;
  h.api.roads = async (...args) => {waiting = true; await gate.promise; return originalRoads(...args);};
  h.restoreApi(); const retry = h.controller.reload();
  for (let i = 0; i < 20 && !waiting; i++) await tick();
  assert.equal(waiting, true);
  h.controller.updateEndpoint("origin", {mode: "coordinates", lat: "29.752", lon: "-95.39"});
  gate.resolve(); await retry;
  const state = h.controller.store.get();
  assert.equal(state.endpoints.origin.lat, "29.752"); assert.equal(state.endpoints.origin.lon, "-95.39");
  assert.deepEqual(state.scenario.overrides, []); assert.equal(state.route.baseline, null);
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

for (const failing of ["capabilities", "roads"]) test(`history reentry retains its matching request while ${failing} recovery is pending`, async () => {
  const h = await enterFailedDraftTerritory(failing, caps(), expected => locationFor(expected, "http://local.test/"));
  h.restoreApi(); await h.controller.reload();
  const state = h.controller.store.get();
  assert.equal(state.scenario.name, h.expected.scenario.name);
  assert.deepEqual(state.scenario.overrides, h.expected.scenario.overrides);
  assert.deepEqual(routeRequest(state), h.expected.route.request);
  assert.equal(h.calls.filter(c => c.body).length, h.posts);
  await h.controller.calculate();
  assert.deepEqual(h.controller.store.get().scenario.overrides, h.expected.scenario.overrides);
  h.controller.dispose();
});

test("an explicit different request in a failed history entry has priority over the cached local draft", async () => {
  let explicit;
  const h = await enterFailedDraftTerritory("capabilities", caps(), expected => {
    const url = new URL(locationFor(expected, "http://local.test/"));
    explicit = {...structuredClone(expected.route.request), origin: {lat: 29.751, lon: -95.39}};
    url.searchParams.set("request", JSON.stringify(explicit)); return url.href;
  });
  h.restoreApi(); await h.controller.reload();
  const state = h.controller.store.get();
  assert.deepEqual(routeRequest(state), explicit);
  assert.equal(state.scenario.name, "Перекрытие дороги"); assert.deepEqual(state.scenario.overrides, []);
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

test("a saved scenario in a failed history entry has priority over a pending local draft", async () => {
  const h = await enterFailedDraftTerritory("capabilities", caps(), () => `http://local.test/?pack=dev-mini&view=scenarios&scenario_id=${scenarioId}`);
  assert.equal(h.controller.store.get().scenario.name, "Закрытие");
  h.restoreApi(); await h.controller.reload();
  const state = h.controller.store.get();
  assert.equal(state.scenario.name, "Закрытие");
  assert.deepEqual(state.scenario.overrides, [{edge_id: "101", blocked: true, risk_override: null}]);
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

test("explicitly resetting an empty pending reentry discards the old checkpoint", async () => {
  const h = await enterFailedDraftTerritory();
  h.controller.resetScenario(); h.restoreApi(); await h.controller.reload();
  assert.equal(h.controller.store.get().scenario.name, "Перекрытие дороги");
  assert.deepEqual(h.controller.store.get().scenario.overrides, []);
  await h.controller.setPack("osm-houston-downtown"); await h.controller.setPack("dev-mini");
  assert.equal(h.controller.store.get().scenario.name, "Перекрытие дороги");
  assert.deepEqual(h.controller.store.get().scenario.overrides, []);
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

test("view and map-status changes do not discard a draft awaiting reentry recovery", async () => {
  const h = await enterFailedDraftTerritory();
  h.controller.setView("analytics");
  h.controller.store.update(s => ({...s, map: {...s.map, status: "warning", message: "Подложка недоступна"}}));
  h.controller.setView("route"); h.restoreApi(); await h.controller.reload();
  const state = h.controller.store.get();
  assert.equal(state.scenario.name, h.expected.scenario.name);
  assert.deepEqual(state.scenario.overrides, h.expected.scenario.overrides);
  assert.equal(state.map.status, "warning"); assert.equal(state.map.message, "Подложка недоступна");
  assert.equal(h.calls.filter(c => c.body).length, h.posts); h.controller.dispose();
});

test("preflight failure in an empty pending reentry does not consume its recoverable draft", async () => {
  const h = await enterFailedDraftTerritory("roads");
  await h.controller.calculate();
  assert.equal(h.controller.store.get().route.status, "error");
  assert.equal(h.calls.filter(c => c.body).length, h.posts, "empty preflight must not issue a request");
  h.restoreApi(); await h.controller.reload();
  const recovered = h.controller.store.get();
  assert.equal(recovered.scenario.name, h.expected.scenario.name);
  assert.deepEqual(recovered.scenario.overrides, h.expected.scenario.overrides);
  assert.equal(recovered.endpoints.origin.lat, h.expected.endpoints.origin.lat);
  assert.equal(recovered.endpoints.destination.lon, h.expected.endpoints.destination.lon);
  assert.deepEqual(recovered.riskContext, h.expected.route.request.risk_context);
  assert.equal(h.calls.filter(c => c.body).length, h.posts);
  await h.controller.calculate();
  assert.ok(h.controller.store.get().route.baseline);
  assert.deepEqual(h.controller.store.get().scenario.overrides, h.expected.scenario.overrides);
  h.controller.dispose();
});

test('dismissing empty address suggestions after failed reentry does not author an empty draft',async()=>{
  const h=await enterFailedDraftTerritory('roads');
  h.controller.dismissSearch('origin');h.controller.dismissSearch('destination');
  h.restoreApi();await h.controller.reload();
  const state=h.controller.store.get();assert.equal(state.scenario.name,h.expected.scenario.name);
  assert.deepEqual(state.scenario.overrides,h.expected.scenario.overrides);
  assert.equal(state.endpoints.origin.lat,h.expected.endpoints.origin.lat);
  assert.equal(state.endpoints.destination.lon,h.expected.endpoints.destination.lon);
  assert.equal(h.calls.filter(c=>c.body).length,h.posts);h.controller.dispose();
});
