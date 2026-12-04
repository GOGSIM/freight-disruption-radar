import assert from 'node:assert/strict';
import test from 'node:test';
import {prepareRoadLayer, prepareRoadParts} from '../src/features/shared-map/road-layer.js';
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

test('road sources retain every feature and validate duplicate IDs across source boundaries', async () => {
  const roads = makeRoads(10001);
  roads.features[8192].properties.edge_id = '9007199254740993';
  const blobs = await prepareRoadParts(roads, () => true, async () => {});
  const [first, second] = await Promise.all(blobs.map(async blob => JSON.parse(await blob.text())));
  assert.equal(first.features.length, 8192);
  assert.equal(second.features.length, 1809);
  assert.deepEqual({...first, features: [...first.features, ...second.features]}, roads);
  assert.equal(second.graph_version, roads.graph_version);
  roads.features[8192].properties.edge_id = roads.features[0].properties.edge_id;
  await assert.rejects(prepareRoadParts(roads, () => true, async () => {}), /Повторный ID/);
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
