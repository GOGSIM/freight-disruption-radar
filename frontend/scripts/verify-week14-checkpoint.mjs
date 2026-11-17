// Consume the actual persisted restore checkpoint through the production UI validator.
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {validateDiagnostics} from "../src/features/routing/risk-segments.js";

assert.ok(process.argv[2], "usage: node scripts/verify-week14-checkpoint.mjs CHECKPOINT");
const checkpoint = JSON.parse(await readFile(process.argv[2], "utf8"));
assert.equal(checkpoint.format, "week14-routing-restore-v1");
assert.equal(checkpoint.records.length, 4, "all four ML-aware scenario checkpoints are required");
for (const {stored, overrides} of checkpoint.records) {
  validateDiagnostics(stored.response, checkpoint.roads, stored.request, overrides);
}
console.log("W14 UI accepted all four restored API/native pairs and their directed map segments");
