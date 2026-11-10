import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {validateExplanation, renderExplanation, contributionLabel} from '../src/features/risk-factors/risk-factors.js';
const fixture = JSON.parse(await readFile(new URL('../../contracts/examples/risk-explanation.json', import.meta.url)));
test('accepts the published API fixture without losing provenance', () => {
  assert.deepEqual(validateExplanation(fixture), fixture);
  for (const key of ['batch_fingerprint', 'edge_id', 'graph_version', 'model_version']) {
    assert.throws(() => validateExplanation(fixture, {[key]: 'different'}), /identity mismatch/);
  }
});
test('rejects noncanonical and out-of-range IDs without numeric precision loss', () => {
  for (const edge_id of ['', 'abc', '01', '+1', '-0', '1.5', '9223372036854775808', '-9223372036854775809', '1'.repeat(5000), 101]) {
    assert.throws(() => validateExplanation({...fixture, edge_id}), /Invalid explanation/);
  }
  for (const edge_id of ['0', '-1', '9223372036854775807', '-9223372036854775808']) {
    assert.equal(validateExplanation({...fixture, edge_id}).edge_id, edge_id);
  }
});
test('renders each scale distinctly and separates calibrated probability', () => {
  const original = globalThis.document;
  const element = () => ({textContent: '', children: [], append(child) {this.children.push(child);}, replaceChildren() {this.children = [];}});
  globalThis.document = {createElement: element};
  try {
    for (const output_scale of ['raw-margin', 'log-odds', 'probability']) {
      const root = element();
      renderExplanation(root, {...fixture, output_scale});
      assert.match(root.children[0].textContent, /Calibrated risk 40.0%/);
      assert.match(root.children[1].textContent, /not changes in calibrated risk/);
      assert.ok(root.children[2].children[0].textContent.includes(contributionLabel(0.3, output_scale)));
    }
  } finally {globalThis.document = original;}
});
test('rejects invalid factors and legacy scale', () => {
  assert.throws(() => validateExplanation({...fixture, output_scale: 'raw'}));
  for (const factor of [{...fixture.top_features[0], contribution: Infinity}, {...fixture.top_features[0], feature_value: NaN}]) {
    assert.throws(() => validateExplanation({...fixture, top_features: [factor]}));
  }
  assert.throws(() => validateExplanation({...fixture, top_features: [fixture.top_features[0], fixture.top_features[0]]}));
});
