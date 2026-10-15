export const emptyCollection = () => ({ type: "FeatureCollection", features: [] });

const INT64_MIN = -(2n ** 63n);
const INT64_MAX = (2n ** 63n) - 1n;

function isInt64String(value) {
  if (typeof value !== "string" || !/^(?:0|[1-9][0-9]*|-[1-9][0-9]*)$/.test(value)) {
    return false;
  }
  const parsed = BigInt(value);
  return parsed >= INT64_MIN && parsed <= INT64_MAX;
}

function line(geometry) {
  if (geometry?.type !== "LineString" || !Array.isArray(geometry.coordinates)
      || geometry.coordinates.length < 2 || geometry.coordinates.some((p) =>
        !Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite)
        || Math.abs(p[0]) > 180 || Math.abs(p[1]) > 90)) {
    throw new Error("Invalid line geometry: expected WGS84 longitude/latitude");
  }
  return geometry;
}

export function validateRoads(data) {
  if (data?.type !== "FeatureCollection" || !Array.isArray(data.features)
      || typeof data.graph_version !== "string" || !data.graph_version.trim()) {
    throw new Error("Invalid road collection or missing graph version");
  }
  const ids = new Set();
  for (const feature of data.features) {
    // String IDs preserve database bigint values beyond JavaScript's safe integer range.
    if (feature?.type !== "Feature" || !isInt64String(feature.properties?.edge_id)
        || ids.has(feature.properties.edge_id)) throw new Error("Invalid or duplicate road ID");
    ids.add(feature.properties.edge_id);
    line(feature.geometry);
  }
  return data;
}

export function routeCollection(response, graphVersion) {
  if (!response || response.graph_version !== graphVersion) {
    throw new Error("Roads and route belong to different graph versions");
  }
  // Shortest-only W4 responses do not need a safest route.
  if (response.shortest === null) return emptyCollection();
  if (!response.shortest || response.shortest.status !== "ok"
      || !Array.isArray(response.shortest.edge_ids)
      || response.shortest.edge_ids.some((id) => !isInt64String(id))
      || !Number.isFinite(response.shortest.distance_m)
      || response.shortest.distance_m < 0) throw new Error("Invalid route response");
  const geometry = response.shortest.geometry;
  // A zero-edge same-node route is a valid empty path, not an invented line.
  if (response.shortest.distance_m === 0) {
    if (response.shortest.edge_ids.length === 0 && geometry === null) return emptyCollection();
    throw new Error("Invalid zero-length route response");
  }
  if (response.shortest.edge_ids.length === 0) throw new Error("Invalid route response");
  return { type: "FeatureCollection", features: [
    { type: "Feature", properties: {}, geometry: line(geometry) },
  ] };
}

export function collectionBounds(collection) {
  let west = Infinity, south = Infinity, east = -Infinity, north = -Infinity;
  function visit(coordinates) {
    if (typeof coordinates[0] === "number") {
      const [lon, lat] = coordinates;
      west = Math.min(west, lon); east = Math.max(east, lon);
      south = Math.min(south, lat); north = Math.max(north, lat);
    } else coordinates.forEach(visit);
  }
  for (const feature of collection.features) {
    visit(feature.geometry.coordinates);
  }
  return west === Infinity ? null : [[west, south], [east, north]];
}

export function installLayers(map) {
  for (const id of ["roads", "route"]) map.addSource(id, { type: "geojson", data: emptyCollection() });
  map.addLayer({ id: "roads", source: "roads", type: "line",
    paint: { "line-color": "#7896ac", "line-width": 3, "line-opacity": 0.8 } });
  map.addLayer({ id: "route-halo", source: "route", type: "line",
    paint: { "line-color": "#101e29", "line-width": 10 } });
  map.addLayer({ id: "route", source: "route", type: "line",
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": "#53e1b9", "line-width": 5 } });
}

export function setLayerVisible(map, name, visible) {
  for (const id of name === "route" ? ["route", "route-halo"] : ["roads"]) {
    map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
  }
}

// Injected loaders keep preview fixtures and API transport outside map rendering.
export function createMapController(map, loaders, report, overlayFeatures = () => []) {
  let generation = 0;
  let disposed = false;
  let active;
  let roads = emptyCollection();
  let route = emptyCollection();
  function clear() {
    roads = emptyCollection(); route = emptyCollection();
    map.getSource("roads").setData(roads);
    map.getSource("route").setData(route);
  }
  function fit() {
    if (disposed) return;
    const bounds = collectionBounds({ features: [...roads.features, ...route.features, ...overlayFeatures()] });
    if (bounds) map.fitBounds(bounds, { padding: 55, maxZoom: 14, duration: 0 });
  }
  async function reload() {
    if (disposed) return;
    const current = ++generation;
    active?.abort();
    active = new AbortController();
    const signal = active.signal;
    clear(); report({ state: "loading", message: "Loading roads…" });
    try {
      const nextRoads = validateRoads(await loaders.roads(signal));
      if (current !== generation) return;
      roads = nextRoads;
      map.getSource("roads").setData(roads);
      fit();
      if (!roads.features.length) {
        report({ state: "empty", message: "No roads in this graph.", graphVersion: roads.graph_version });
        return;
      }
      report({ state: "loading", message: "Roads loaded. Loading route…", graphVersion: roads.graph_version });
      const response = await loaders.route(signal);
      if (current !== generation) return;
      route = routeCollection(response, roads.graph_version);
      map.getSource("route").setData(route);
      fit();
      report({ state: route.features.length ? "ready" : "empty",
        message: route.features.length
          ? `${roads.features.length} directed edges · ${response.shortest.distance_m.toLocaleString()} m route`
          : "Roads loaded. No route line for these endpoints.", graphVersion: roads.graph_version });
    } catch (error) {
      if (current !== generation) return;
      // Keep valid roads on route failure, but never retain a previous route.
      route = emptyCollection(); map.getSource("route").setData(route);
      report({ state: "error", message: `${error.message}. Retry loading.`, graphVersion: roads.graph_version });
    }
  }
  return { reload, fit, dispose() { disposed = true; generation++; active?.abort(); } };
}

export function makeLoaders(config, fetcher = fetch) {
  async function json(url, options) {
    const response = await fetcher(url, options);
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    return response.json();
  }
  if (config.mode === "preview") return {
    roads: (signal) => json("./roads-preview.json", { signal }),
    route: (signal) => json("./route-comparison.json", { signal }),
  };
  if (config.mode !== "api" || !config.roadsUrl || !config.routeUrl || !config.request) {
    throw new Error("Map API configuration is incomplete");
  }
  return {
    roads: (signal) => json(config.roadsUrl, { signal, headers: { Accept: "application/json" } }),
    route: (signal) => json(config.routeUrl, { signal, method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(config.request) }),
  };
}
