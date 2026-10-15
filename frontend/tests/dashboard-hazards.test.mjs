import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

// Execute the actual dashboard rendering block embedded in the build template.
const source = readFileSync(new URL('../scripts/build.mjs', import.meta.url), 'utf8');
const start = source.indexOf('setRows("#hazards",');
const end = source.indexOf('\n        ));', start);
assert.ok(start >= 0 && end > start, 'dashboard hazard rendering block exists');
const render = source.slice(start, end + '\n        ));'.length);

test('dashboard preserves unknown severity separately from zero and numeric percentages', () => {
 let rows;
 vm.runInNewContext(render, {
  hazards: [{type:'flood',severity:null},{type:'fire',severity:0},{type:'storm',severity:0.815},{type:'heat',severity:1}],
  setRows(selector, result) { assert.equal(selector, '#hazards'); rows=result; },
 });
 assert.match(rows[0], /Unknown severity/);
 assert.doesNotMatch(rows[0], /0%/);
 assert.match(rows[1], /0% severity/);
 assert.match(rows[2], /82% severity/);
 assert.match(rows[3], /100% severity/);
});
