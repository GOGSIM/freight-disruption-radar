import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {validateDiagnostics} from "../src/features/routing/risk-segments.js";

assert.ok(process.argv[2], "provide W16 rehearsal JSON");
const report = JSON.parse(await readFile(process.argv[2], "utf8"));
assert.equal(report.format, "week16-router-rehearsal-v1");
assert.equal(report.status, "ok");
assert.match(report.candidate_commit, /^[0-9a-f]{40}$/);
assert.match(report.component_sha256, /^[0-9a-f]{64}$/);
const {checkpoint} = report;
assert.equal(checkpoint.records.length, 6);
assert.equal(new Set(checkpoint.records.map(r => r.scenario_id)).size, 6);
for (const {stored, overrides, scenario_id} of checkpoint.records) {
  const pair = validateDiagnostics(stored.response, checkpoint.roads, stored.request, overrides);
  assert.equal(pair.context.scenario_id, scenario_id);
}
assert.deepEqual(checkpoint.records.slice(4).map(r => r.case), ["block-103", "manual-zero-103"]);
assert.equal(report.road_controls.length, 7);
for (const {response} of report.road_controls) {
  assert.equal(response.shortest.status, "ok");
  assert.equal(response.safest.status, "unavailable");
}
console.log("W16 UI validator accepted all six actual API/native diagnostic pairs");
