import test from "node:test";
import assert from "node:assert/strict";
import {createDrafts} from "../src/app/unified/drafts.js";
import {initialState} from "../src/app/unified/state.js";

function draft(version = "graph-v1", release = "1", pack = "dev-mini") {
  const state = initialState(pack);
  state.capabilities = {graph: {graph_version: version, network_release_id: release}};
  state.endpoints.origin = {...state.endpoints.origin, text: "Selected address"};
  state.scenario.name = "My closure";
  state.scenario.overrides = [{edge_id: "-1", blocked: false, risk_override: 0}];
  return state;
}

test("draft storage isolates pack, graph and network identity and snapshots editable metadata", () => {
  const drafts = createDrafts(), original = draft(); drafts.save(original);
  original.endpoints.origin.text = "Changed"; original.scenario.overrides[0].risk_override = 0.8;
  const restored = drafts.read(draft());
  assert.equal(restored.endpoints.origin.text, "Selected address"); assert.equal(restored.overrides[0].risk_override, 0);
  assert.equal(drafts.read(draft("graph-v2")), null); assert.equal(drafts.read(draft("graph-v1", "2")), null);
  assert.equal(drafts.read(draft("graph-v1", "1", "eu-nl-de-be-2024")), null);
});

test("drafts omit complete road/route/diagnostic envelopes and search lists", () => {
  const drafts = createDrafts(), state = draft(), huge = "x".repeat(200_000);
  state.roads = {features: [{properties: {huge}}]};
  state.route.baseline = {geometry: huge}; state.route.diagnostics = {huge};
  state.endpoints.origin.candidates = [{huge}];
  state.endpoints.origin.selected = {id: "p:1", label: "Address", lat: 29.7, lon: -95.4, synthetic: true, coverage: "inside", source: {provider: "demo-catalog", attribution: "Synthetic", object_id: "1", attribution_url: null}, huge};
  drafts.save(state); const saved = drafts.read(state);
  assert.ok(saved); assert.equal(saved.endpoints.origin.selected.label, "Address");
  assert.equal(saved.roads, undefined); assert.equal(saved.route, undefined); assert.equal(saved.diagnostics, undefined);
  assert.equal(saved.endpoints.origin.candidates, undefined); assert.equal(saved.endpoints.origin.selected.huge, undefined);
  assert.ok(JSON.stringify(saved).length < 2048);
});

test("draft memory is bounded by recent identities and actual UTF-8 input size", () => {
  const drafts = createDrafts();
  for (const version of ["one", "two", "three", "four"]) drafts.save(draft(version));
  assert.equal(drafts.read(draft("one")), null); assert.ok(drafts.read(draft("two")));
  const oversized = draft("oversized"); oversized.endpoints.origin.text = "я".repeat(40_000);
  drafts.save(oversized); assert.equal(drafts.read(oversized), null);
  drafts.clear(); assert.equal(drafts.read(draft("two")), null);
});

test("empty territory inputs do not become a misleading recovered scenario", () => {
  const drafts = createDrafts(), state = draft(); drafts.save(state);
  const empty = initialState(); empty.capabilities = state.capabilities; drafts.save(empty);
  assert.equal(drafts.read(state), null);
});

test('saving current input during a capabilities outage never permits reading with an unknown or different identity',()=>{
  const drafts=createDrafts(),state=draft();drafts.save(state);
  state.capabilities=null;state.scenario.name='Edited during outage';state.scenario.overrides=[];drafts.save(state);
  assert.equal(drafts.read(state),null);assert.equal(drafts.read(draft('another-graph')),null);
  const restored=drafts.read(draft());assert.equal(restored.name,'Edited during outage');assert.deepEqual(restored.overrides,[]);
  drafts.clear();drafts.save(state);assert.equal(drafts.read(draft()),null);
});
