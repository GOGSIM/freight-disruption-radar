import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {filterFlows, summarizeFlows, validateFixture} from '../src/features/freight/analytics.js';
const fixture = JSON.parse(await readFile(new URL('../../contracts/examples/freight-flows-preview.json', import.meta.url)));
const summary = JSON.parse(await readFile(new URL('../../contracts/examples/freight-summary.json', import.meta.url)));

test('full preview agrees with the existing summary contract', () => {
  validateFixture(fixture);
  assert.deepEqual(summarizeFlows(fixture.flows), {count:summary.flow_count, tonnage:summary.total_tonnage, valueUsd:summary.total_value_usd});
});
test('combined filters affect totals and reset restores all records', () => {
  const selected = filterFlows(fixture.flows, {commodity:'FOOD', origin:'zone-west', destination:'zone-east'});
  assert.deepEqual(summarizeFlows(selected), {count:1, tonnage:90000, valueUsd:140000000});
  assert.equal(filterFlows(fixture.flows, {}).length, 2);
  assert.deepEqual(summarizeFlows(filterFlows(fixture.flows, {origin:'zone-east'})), {count:0, tonnage:0, valueUsd:0});
});
test('unknown values do not become zero or a misleading partial total', () => {
  assert.equal(summarizeFlows([{tonnage:10,value_usd:null}, {tonnage:20,value_usd:5}]).valueUsd, null);
});
test('malformed payloads and duplicate records are rejected', () => {
  for (const value of [null, {}, {...fixture, flows:[...fixture.flows, fixture.flows[0]]}, {...fixture, flows:[{...fixture.flows[0],tonnage:-1}]}, {...fixture, flows:[{...fixture.flows[0],value_usd:'100'}]}]) {
    assert.throws(() => validateFixture(value));
  }
});
