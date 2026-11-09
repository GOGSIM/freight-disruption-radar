import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { overlayCollection } from "../src/features/scenarios/scenario-overlay.js";
const roads = JSON.parse(await readFile(new URL("../../contracts/examples/roads-preview.json", import.meta.url)));
const edge_id = roads.features[0].properties.edge_id;
const overlay = (entries) => ({ graph_version: roads.graph_version, overrides: entries });
test("scenario isolation, explicit zero, blocked precedence and baseline restoration", () => {
  const before = structuredClone(roads);
  const a = overlayCollection(roads, overlay([{ edge_id, blocked: true, risk_override: 0 }]));
  const b = overlayCollection(roads, overlay([{ edge_id, blocked: false, risk_override: .8 }]));
  a.features[0].geometry.coordinates[0][0] = 0;
  assert.deepEqual(roads, before);
  assert.equal(b.features[0].properties.risk_override, .8);
  assert.equal(a.features[0].properties.blocked, true);
  assert.equal(a.features[0].properties.risk_override, 0);
  assert.deepEqual(overlayCollection(roads, overlay([])).features, []);
});
test("rejects mismatched snapshots, unknown/duplicate IDs and invalid overrides", () => {
  const entry = { edge_id, blocked: true, risk_override: null };
  assert.throws(() => overlayCollection(roads, { graph_version: "other", overrides: [entry] }));
  for (const entries of [[entry, entry], [{ ...entry, edge_id: "9223372036854775807" }],
    [{ ...entry, edge_id: Number(edge_id) }], [{ ...entry, blocked: false }],
    ...[-1, 2, NaN, Infinity, "0", undefined].map((risk_override) => [{ ...entry, risk_override }]),
    [{ ...entry, blocked: "true" }]]) {
    assert.throws(() => overlayCollection(roads, overlay(entries)));
  }
});

import { mountOverlay } from "../src/features/scenarios/scenario-overlay.js";
function dom() {
  const doc = { createElement: () => element(), createElementNS: () => element() };
  function element() { return { ownerDocument: doc, value: "", checked: false, disabled: true,
    textContent: "", children: [], handlers: {}, attributes: {},
    setAttribute(k,v) { this.attributes[k]=v; },
    append(child) { this.children.push(child); if (!this.value && child.value) this.value=child.value; },
    replaceChildren() { this.children=[]; }, addEventListener(k,v) { this.handlers[k]=v; } }; }
  const fields = new Map();
  return { querySelector(id) { if (!fields.has(id)) fields.set(id, element()); return fields.get(id); } };
}
test("map controls apply, select and clear overrides without changing base roads", async () => {
  const root = dom(), f = (id) => root.querySelector('#overlay-'+id);
  const before = structuredClone(roads);
  await mountOverlay(root, async () => ({ ok: true, json: async () => roads }));
  assert.equal(f('apply').disabled, false);
  f('blocked').checked = true; f('risk').value = '0'; f('apply').handlers.click();
  assert.equal(JSON.parse(f('json').textContent).overrides[0].risk_override, 0);
  assert.equal(f('map').children.at(-1).attributes['stroke-dasharray'], '10 6');
  f('risk').value = '2'; f('apply').handlers.click();
  assert.match(f('status').textContent, /Risk must/);
  f('reset').handlers.click();
  assert.deepEqual(JSON.parse(f('json').textContent).overrides, []);
  assert.deepEqual(roads, before);
});
test("failed loading leaves map controls disabled", async () => {
  const root = dom();
  await mountOverlay(root, async () => ({ ok: false, status: 503 }));
  assert.equal(root.querySelector('#overlay-apply').disabled, true);
  assert.match(root.querySelector('#overlay-status').textContent, /503/);
});
