import { validateRoads } from '../map/road-map.js';

export const LARGE_ROAD_LAYER = 10000;
const BATCH_SIZE = 512;
const yieldToBrowser = () => new Promise(resolve => setTimeout(resolve, 0));
const verifiedFeatures = new WeakMap();
const hasRoadEnvelope = collection => collection?.type === "FeatureCollection"
  && Array.isArray(collection.features) && typeof collection.graph_version === "string" && collection.graph_version.trim().length > 0;
export const isValidatedRoadLayer = collection => hasRoadEnvelope(collection)
  && verifiedFeatures.has(collection.features)
  && verifiedFeatures.get(collection.features) === collection.graph_version;

function freezeFeature(feature) {
  for (const position of feature.geometry.coordinates) Object.freeze(position);
  Object.freeze(feature.geometry.coordinates);
  Object.freeze(feature.geometry);
  Object.freeze(feature.properties);
  Object.freeze(feature);
}
function verifySnapshot(collection) {
  Object.freeze(collection.features);
  Object.freeze(collection);
  verifiedFeatures.set(collection.features, collection.graph_version);
}

async function inspectBatches(collection, isCurrent, consume, pause, inspect = true, progress = () => {}) {
  const {features, ...metadata} = collection;
  const seen = new Set();
  for (let start = 0; start < features.length; start += BATCH_SIZE) {
    if (!isCurrent()) return false;
    const batch = features.slice(start, start + BATCH_SIZE);
    if (inspect) validateRoads({...metadata, features: batch});
    for (const feature of inspect ? batch : []) {
      const {edge_id, node_id, physical_node_id} = feature.properties;
      if (seen.has(edge_id)) throw Error('Повторный ID дороги');
      if ([node_id, physical_node_id].some(id => id !== undefined && typeof id !== 'string')) throw Error('IDs должны быть строками');
      seen.add(edge_id);
    }
    consume(batch, start);
    progress(Math.min(start + BATCH_SIZE, features.length), features.length);
    if ((start / BATCH_SIZE) % 4 === 3) await pause();
  }
  return isCurrent();
}

export async function validateRoadLayer(collection, signal, progress) {
  if (signal?.aborted) throw Error('Загрузка графа отменена.');
  if (isValidatedRoadLayer(collection)) return collection;
  if (!Array.isArray(collection?.features) || collection.features.length < LARGE_ROAD_LAYER) {
    validateRoads(collection);
    // Small layers need no reuse proof. The map validates and copies them normally.
    return collection;
  }
  const complete = await inspectBatches(collection, () => !signal?.aborted, batch => batch.forEach(freezeFeature), yieldToBrowser, true, progress);
  if (!complete) throw Error('Загрузка графа отменена.');
  verifySnapshot(collection);
  return collection;
}

/** Export validated geometry to a blob MapLibre can parse off the UI thread. */
export async function prepareRoadLayer(collection, isCurrent, pause = yieldToBrowser) {
  const {features: _features, ...metadata} = collection;
  const chunks = [JSON.stringify(metadata).slice(0, -1), ',"features":['];
  const complete = await inspectBatches(collection, isCurrent, (batch, start) => {
    if (start) chunks.push(',');
    chunks.push(JSON.stringify(batch).slice(1, -1));
  }, pause, !isValidatedRoadLayer(collection));
  if (!complete) return null;
  chunks.push(']}');
  return new Blob(chunks, {type: 'application/geo+json'});
}
