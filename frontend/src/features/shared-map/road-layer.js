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

/** Export validated geometry to a blob MapLibre can parse off the UI thread. */
export async function prepareRoadLayer(collection, isCurrent, pause = yieldToBrowser) {
  const {features: _features, ...metadata} = collection;
  const chunks = [JSON.stringify(metadata).slice(0, -1), ',"features":['];
  const complete = await inspectBatches(collection, isCurrent, (batch, start) => {
    if (start) chunks.push(',');
    chunks.push(JSON.stringify(batch).slice(1, -1));
  }, pause);
  if (!complete) return null;
  chunks.push(']}');
  return new Blob(chunks, {type: 'application/geo+json'});
}
