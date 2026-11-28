import assert from 'node:assert/strict';
import test from 'node:test';
import {prepareRoadLayer} from '../src/features/shared-map/road-layer.js';
import {demoNodes, demoExample} from '../src/features/shared-map/demo-nodes.js';
import {readFile} from 'node:fs/promises';

const makeRoads = size => ({
  type: 'FeatureCollection', graph_version: 'test-v1', data_pack: 'test',
  features: Array.from({length: size}, (_, id) => ({
    type: 'Feature', properties: {edge_id: String(id + 1)}, geometry: {type: 'LineString', coordinates: [[4, 50], [5, 51]]},
  })),
});
test('large map preparation preserves exact directed IDs and geometry, and cancels at a batch boundary', async () => {
  const roads = makeRoads(2049);
  const blob = await prepareRoadLayer(roads, () => true, async () => {});
  assert.deepEqual(JSON.parse(await blob.text()), roads);
  let active = true;
  const cancelled = await prepareRoadLayer(roads, () => active, async () => { active = false; });
  assert.equal(cancelled, null);
  roads.features[2048].properties.edge_id = '1';
  await assert.rejects(prepareRoadLayer(roads, () => true, async () => {}), /Повторный ID/);
});

test('Demo map points match the pinned graph and the example uses its terminals', async () => {
  const csv = await readFile(new URL('../../data/sample/dev-mini/road_nodes.csv', import.meta.url), 'utf8');
  const expected = csv.trim().split(/\r?\n/).slice(1).map(line => {
    const [id, lat, lon] = line.split(',');
    return [id, [Number(lon), Number(lat)]];
  });
  assert.deepEqual(demoNodes.features.map(f => [f.properties.node_id, f.geometry.coordinates]), expected);
  assert.deepEqual(demoExample.map(f => f.properties.node_id), ['1', '6']);
});
