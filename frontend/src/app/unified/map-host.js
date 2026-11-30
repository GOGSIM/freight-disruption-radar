import {createMap as createSharedMap} from "../../features/shared-map/shared-map.js";

export const LAYER_NAMES = Object.freeze(["coverage", "freight", "zones", "roads", "hazards", "affected", "load", "baseline", "route", "edits", "connections", "selection", "endpoints"]);
const analytical = new Set(["freight", "zones", "hazards", "affected", "load"]);
const keyOf = context => JSON.stringify([context.pack, context.graphVersion, context.generation, context.analyticsIdentity]);

// Participant 1 owns the only Map. This boundary translates shell generations,
// optional graph readiness and logical edit groups into the shared contract.
export async function createMap({container, config = {}, onStatus = () => {}, onPoint = () => false, onEdge = () => {}, library}) {
  const lib = library ?? await import("../../../maplibre-gl.mjs");
  let context = null, renderContext = null, generation = 0, disposed = false, sent = new Map();
  const stamped = new WeakMap(), splitEdits = new WeakMap();
  const shared = createSharedMap({container, config, maplibre: lib, onPoint,
    onStatus({state, message}) {onStatus({status: {"tiles-error":"warning", "data-error":"error", "webgl-error":"error"}[state] ?? state, message});},
    onSelect(selection) {const edge = selection?.features?.find(f => f.properties?.edge_id !== undefined) ?? selection?.feature; if (edge?.properties?.edge_id !== undefined) onEdge(String(edge.properties.edge_id));}});

  function setContext(next) {
    if (disposed || (context && next.generation < context.generation)) return false;
    if (context && keyOf(next) === keyOf(context)) return true;
    const sameSnapshot = context?.pack === next.pack && context?.graphVersion === next.graphVersion;
    const sameAnalytics = sameSnapshot && context?.analyticsIdentity === next.analyticsIdentity;
    sent = new Map([...sent].filter(([name]) => (sameSnapshot && ["roads", "coverage"].includes(name)) || (sameAnalytics && analytical.has(name))));
    context = {...next};
    if (typeof next.graphVersion !== "string" || !next.graphVersion.trim()) {renderContext = null; shared.clearLayers(); sent.clear(); return true;}
    renderContext = {...next, generation: ++generation};
    return shared.setContext(renderContext);
  }
  function stamp(collection) {
    const key = context.pack + ":" + context.graphVersion;
    let entry = stamped.get(collection);
    if (entry?.key !== key) {
      entry = {key, value: {...collection, graph_version: collection.graph_version ?? context.graphVersion, data_pack: collection.data_pack ?? context.pack}};
      stamped.set(collection, entry);
    }
    return entry.value;
  }
  function updateLayers({context: incoming, collections}) {
    if (disposed || !context || !renderContext || keyOf(incoming) !== keyOf(context)) return false;
    for (const [name, value] of Object.entries(collections)) {
      if (!LAYER_NAMES.includes(name)) throw Error("Неизвестный слой " + name);
      if (analytical.has(name) && value.features?.length && !context.analyticsIdentity) return false;
    }
    const pending = {}, accepted = [];
    for (const [name, collection] of Object.entries(collections)) {
      if (sent.get(name) === collection) continue;
      if (name === "edits") {
        let parts = splitEdits.get(collection);
        if (!parts) {parts = {closures: {...collection, features: collection.features.filter(f => f.properties?.blocked === true)}, edits: {...collection, features: collection.features.filter(f => f.properties?.blocked !== true)}}; splitEdits.set(collection, parts);}
        pending.closures = stamp(parts.closures); pending.edits = stamp(parts.edits);
      } else pending[name] = stamp(collection);
      accepted.push([name, collection]);
    }
    if (!Object.keys(pending).length) return true;
    const ok = shared.updateLayers({context: renderContext, collections: pending});
    if (ok) for (const [name, collection] of accepted) sent.set(name, collection);
    return ok;
  }
  function clearLayers(names = LAYER_NAMES) {
    if (disposed) return;
    shared.clearLayers(names.flatMap(name => name === "edits" ? ["closures", "edits"] : [name]));
    for (const name of names) sent.delete(name);
  }
  return {ready: shared.ready, installLayers: shared.installLayers, setContext, updateLayers, clearLayers,
    setLayerVisibility(name, visible) {shared.setLayerVisibility(name, visible); if (name === "roads") shared.setLayerVisibility("demoNodes", visible); if (name === "edits") shared.setLayerVisibility("closures", visible);},
    fitRoute: shared.fitRoute, resize: shared.resize, retryBasemap: shared.retryBasemap,
    fitCoverage(bbox) {if (bbox) shared.fitRoute({type: "Polygon", coordinates: [[[bbox[0],bbox[1]],[bbox[2],bbox[1]],[bbox[2],bbox[3]],[bbox[0],bbox[3]],[bbox[0],bbox[1]]]]}, {padding:35});},
    dispose() {if (!disposed) {disposed = true; shared.dispose(); sent.clear(); context = renderContext = null;}}
  };
}
