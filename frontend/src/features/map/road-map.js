export const emptyCollection = () => ({ type: "FeatureCollection", features: [] });

const INT64_MIN = -(2n ** 63n);
const INT64_MAX = (2n ** 63n) - 1n;
const RISK_METRIC_EPSILON = 1e-6;
const distanceFormat = new Intl.NumberFormat("en-US");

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
  if (typeof response.risk_version !== "string" || !response.risk_version.trim()) {
    throw new Error("Invalid route risk version metadata");
  }

  function featureFor(variant, name, { allowUnavailable = false } = {}) {
    if (variant === undefined || variant === null) {
      throw new Error(`Invalid ${name} route response`);
    }
    if (variant.status === "unavailable") {
      if (!allowUnavailable
          || !Array.isArray(variant.edge_ids) || variant.edge_ids.length !== 0
          || variant.distance_m !== null
          || variant.weighted_risk !== null
          || variant.max_edge_risk !== null
          || variant.geometry !== null
          || typeof variant.reason !== "string" || !variant.reason.trim()) {
        throw new Error(`Invalid unavailable ${name} route response`);
      }
      return null;
    }
    if (variant.status !== "ok"
        || !Array.isArray(variant.edge_ids)
        || variant.edge_ids.some((id) => !isInt64String(id))
        || !Number.isFinite(variant.distance_m) || variant.distance_m < 0
        || !Number.isFinite(variant.weighted_risk)
        || variant.weighted_risk < 0 || variant.weighted_risk > 1
        || !Number.isFinite(variant.max_edge_risk)
        || variant.max_edge_risk < 0 || variant.max_edge_risk > 1
        || variant.weighted_risk > variant.max_edge_risk + RISK_METRIC_EPSILON) {
      throw new Error(`Invalid ${name} route response`);
    }
    if (variant.distance_m === 0) {
      if (variant.edge_ids.length === 0
          && variant.weighted_risk === 0
          && variant.max_edge_risk === 0
          && variant.geometry === null) return null;
      throw new Error(`Invalid zero-length ${name} route response`);
    }
    if (variant.edge_ids.length === 0) throw new Error(`Invalid ${name} route response`);
    return {
      type: "Feature",
      properties: { variant: name },
      geometry: line(variant.geometry),
    };
  }

  // A null shortest result is the legacy unreachable representation.
  if (response.shortest === null) {
    if (response.safest?.status === "ok") {
      throw new Error("Safest route cannot exist without a shortest route");
    }
    const safest = featureFor(response.safest, "safest", {
      allowUnavailable: true,
    });
    if (safest) throw new Error("Safest route cannot exist without a shortest route");
    return emptyCollection();
  }

  const shortest = featureFor(response.shortest, "shortest");
  const safest = featureFor(response.safest, "safest", {
    allowUnavailable: true,
  });
  if (!shortest && safest) {
    throw new Error("Positive safest route cannot accompany a zero-length shortest route");
  }
  if (shortest && response.safest?.status === "ok" && !safest) {
    throw new Error("Zero-length safest route cannot accompany a positive shortest route");
  }
  return {
    type: "FeatureCollection",
    features: [shortest, safest].filter(Boolean),
  };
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
  map.addLayer({ id: "shortest-route-halo", source: "route", type: "line",
    filter: ["==", ["get", "variant"], "shortest"],
    paint: { "line-color": "#101e29", "line-width": 10 } });
  map.addLayer({ id: "shortest-route", source: "route", type: "line",
    filter: ["==", ["get", "variant"], "shortest"],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": "#53e1b9", "line-width": 5 } });
  map.addLayer({ id: "safest-route-halo", source: "route", type: "line",
    filter: ["==", ["get", "variant"], "safest"],
    paint: { "line-color": "#101e29", "line-width": 8, "line-dasharray": [2, 1.5] } });
  map.addLayer({ id: "safest-route", source: "route", type: "line",
    filter: ["==", ["get", "variant"], "safest"],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": "#f4b860", "line-width": 4, "line-dasharray": [2, 1.5] } });
}

export function setLayerVisible(map, name, visible) {
  const layerGroups = {
    roads: ["roads"],
    shortest: ["shortest-route", "shortest-route-halo"],
    safest: ["safest-route", "safest-route-halo"],
    route: ["shortest-route", "shortest-route-halo", "safest-route", "safest-route-halo"],
  };
  if (!Object.hasOwn(layerGroups, name)) throw new Error(`Unknown map layer group: ${name}`);
  for (const id of layerGroups[name]) {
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
      const describeVariant = (name, variant) => {
        if (!variant) return null;
        if (variant.status === "unavailable") return `${name} unavailable: ${variant.reason}`;
        return `${name} ${distanceFormat.format(variant.distance_m)} m · weighted risk ${(
          variant.weighted_risk * 100
        ).toFixed(1)}%`;
      };
      const descriptions = [
        describeVariant("shortest", response.shortest),
        describeVariant("safest", response.safest),
      ].filter(Boolean);
      const validZeroRoute = response.shortest?.status === "ok"
        && response.shortest.distance_m === 0;
      report({
        state: route.features.length || validZeroRoute ? "ready" : "empty",
        message: descriptions.length
          ? `${roads.features.length} directed edges · ${descriptions.join(" · ")}`
          : "Roads loaded. No route lines for these endpoints.",
        graphVersion: roads.graph_version,
        riskVersion: response.risk_version,
      });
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
  const context = config.request.risk_context;
  const nonblank = (value) => typeof value === "string" && value.trim().length > 0;
  if (!context || !nonblank(context.hazard_id) || !nonblank(context.impact_version)) {
    throw new Error("Map route request requires risk_context with hazard_id and impact_version");
  }
  if (Object.hasOwn(config.request, "risk_lambda")) {
    throw new Error("Map route risk_lambda must be inside risk_context");
  }
  const riskLambda = context.risk_lambda === undefined ? 2 : context.risk_lambda;
  if (!Number.isFinite(riskLambda) || riskLambda < 0) {
    throw new Error("Map route request requires a finite non-negative risk_lambda");
  }
  return {
    roads: (signal) => json(config.roadsUrl, { signal, headers: { Accept: "application/json" } }),
    route: (signal) => json(config.routeUrl, { signal, method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(config.request) }),
  };
}
