import { validateRoads } from '../map/road-map.js';

export const LARGE_ROAD_LAYER = 10000;
const BATCH_SIZE = 512;
const yieldToBrowser = () => new Promise(resolve => setTimeout(resolve, 0));

async function inspectBatches(collection, isCurrent, consume, pause) {
  const {features, ...metadata} = collection;
  const seen = new Set();
  for (let start = 0; start < features.length; start += BATCH_SIZE) {
    if (!isCurrent()) return false;
    const batch = features.slice(start, start + BATCH_SIZE);
    validateRoads({...metadata, features: batch});
    for (const feature of batch) {
      const {edge_id, node_id, physical_node_id} = feature.properties;
      if (seen.has(edge_id)) throw Error('Повторный ID дороги');
      if ([node_id, physical_node_id].some(id => id !== undefined && typeof id !== 'string')) throw Error('IDs должны быть строками');
      seen.add(edge_id);
    }
    consume(batch, start);
    if ((start / BATCH_SIZE) % 4 === 3) await pause();
  }
  return isCurrent();
}

export async function validateRoadLayer(collection, signal) {
  if (!Array.isArray(collection?.features) || collection.features.length < LARGE_ROAD_LAYER) return validateRoads(collection);
  const complete = await inspectBatches(collection, () => !signal?.aborted, () => {}, yieldToBrowser);
  if (!complete) throw Error('Загрузка графа отменена.');
  return collection;
}

const FEATURES_PER_SOURCE = 16 * BATCH_SIZE;

/** MapLibre returns all GeoJSON loaded by URL to the UI thread after indexing.
 * Keep these transfers bounded while preserving every validated feature.
 */
async function serializeRoadParts(collection, isCurrent, pause, featuresPerPart) {
  const {features: _features, ...metadata} = collection;
  const header = JSON.stringify(metadata).slice(0, -1) + ',"features":[';
  const blobs = [];
  let chunks = [header];
  const finish = () => {
    chunks.push(']}');
    blobs.push(new Blob(chunks, {type: 'application/geo+json'}));
  };
  const complete = await inspectBatches(collection, isCurrent, (batch, start) => {
    if (start && start % featuresPerPart === 0) {
      finish();
      chunks = [header];
    }
    if (chunks.length > 1) chunks.push(',');
    chunks.push(JSON.stringify(batch).slice(1, -1));
  }, pause);
  if (!complete) return null;
  finish();
  return blobs;
}

export function prepareRoadParts(collection, isCurrent, pause = yieldToBrowser) {
  return serializeRoadParts(collection, isCurrent, pause, FEATURES_PER_SOURCE);
}

export async function prepareRoadLayer(collection, isCurrent, pause = yieldToBrowser) {
  const blobs = await serializeRoadParts(collection, isCurrent, pause, Infinity);
  return blobs?.[0] ?? null;
}
