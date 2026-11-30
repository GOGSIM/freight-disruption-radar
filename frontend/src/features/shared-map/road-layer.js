import { validateRoads } from '../map/road-map.js';

export const LARGE_ROAD_LAYER = 10000;
const BATCH_SIZE = 512;
const yieldToBrowser = () => new Promise(resolve => setTimeout(resolve, 0));
const verifiedFeatures = new WeakMap();
const fixedObjects = new WeakSet();
export const isValidatedRoadLayer = collection => collection?.type === 'FeatureCollection'
  && Array.isArray(collection.features)
  && verifiedFeatures.has(collection.features)
  && verifiedFeatures.get(collection.features) === collection.graph_version;

// Proofs are only valid for data whose IDs and coordinate arrays cannot change.
// Traverse one feature at a time so locking a full EU snapshot still yields.
function fixObjectTree(value) {
  const pending = [value], fixed = new Set();
  while (pending.length) {
    const item = pending.pop();
    if (!item || typeof item !== 'object' || fixedObjects.has(item) || fixed.has(item)) continue;
    Object.freeze(item); fixed.add(item);
    for (const child of Object.values(item)) if (child && typeof child === 'object') pending.push(child);
  }
  for (const item of fixed) fixedObjects.add(item);
}

function fixEnvelope(collection) {
  if (collection?.type !== 'FeatureCollection' || !Array.isArray(collection.features)
      || typeof collection.graph_version !== 'string' || !collection.graph_version.trim()) validateRoads(collection);
  Object.freeze(collection);
  Object.freeze(collection.features);
  for (const [name,value] of Object.entries(collection)) if (name !== 'features') fixObjectTree(value);
}

async function inspectBatches(collection, isCurrent, consume, pause, inspect = true, progress = () => {}, fix = false) {
  const {features, ...metadata} = collection;
  const seen = new Set();
  for (let start = 0; start < features.length; start += BATCH_SIZE) {
    if (!isCurrent()) return false;
    const batch = features.slice(start, start + BATCH_SIZE);
    if (fix) for (const feature of batch) fixObjectTree(feature);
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
  fixEnvelope(collection);
  if (isValidatedRoadLayer(collection)) return collection;
  if (collection.features.length < LARGE_ROAD_LAYER) {
    for (const feature of collection.features) fixObjectTree(feature);
    validateRoads(collection); verifiedFeatures.set(collection.features, collection.graph_version); return collection;
  }
  const complete = await inspectBatches(collection, () => !signal?.aborted, () => {}, yieldToBrowser, true, progress, true);
  if (!complete) throw Error('Загрузка графа отменена.');
  verifiedFeatures.set(collection.features, collection.graph_version);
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
