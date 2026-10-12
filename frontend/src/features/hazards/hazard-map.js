const empty = () => ({ type: "FeatureCollection", features: [] });
const nonblank = (s) => typeof s === "string" && s.trim().length > 0;
const fraction = (n) => Number.isFinite(n) && n >= 0 && n <= 1;
const timestamp = (s) => typeof s === "string" && /T.*(?:Z|[+-]\d{2}:\d{2})$/.test(s) && Number.isFinite(Date.parse(s));

function position(p) {
  if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite)
      || Math.abs(p[0]) > 180 || Math.abs(p[1]) > 90) throw new Error("Invalid WGS84 coordinate");
}
function line(points, ring = false) {
  if (!Array.isArray(points) || points.length < (ring ? 4 : 2)) throw new Error("Incomplete geometry");
  points.forEach(position);
  if (ring && points[0].some((n, i) => n !== points.at(-1)[i])) throw new Error("Unclosed polygon ring");
}
function polygon(rings) {
  if (!Array.isArray(rings) || !rings.length) throw new Error("Empty polygon");
  rings.forEach((ring) => line(ring, true));
}
export function validateGeometry(g) {
  if (g?.type === "Point") position(g.coordinates);
  else if (g?.type === "LineString") line(g.coordinates);
  else if (g?.type === "Polygon") polygon(g.coordinates);
  else if (g?.type === "MultiPolygon" && Array.isArray(g.coordinates) && g.coordinates.length) g.coordinates.forEach(polygon);
  else throw new Error("Unsupported hazard geometry");
  return g;
}
function validateEvent(event) {
  if (!nonblank(event?.id) || !nonblank(event.type)
      || !(event.severity === null || fraction(event.severity))
      || !timestamp(event.start_at)
      || !(event.end_at === null || (timestamp(event.end_at) && Date.parse(event.end_at) >= Date.parse(event.start_at)))) {
    throw new Error("Invalid hazard event");
  }
}
export function hazardCollection(events) {
  if (!Array.isArray(events)) throw new Error("Expected hazard list");
  const ids = new Set();
  return { type: "FeatureCollection", features: events.map((event) => {
    validateEvent(event);
    if (ids.has(event.id)) throw new Error("Duplicate hazard ID");
    ids.add(event.id);
    return { type: "Feature", id: event.id, properties: { id: event.id, type: event.type },
      geometry: validateGeometry(event.geometry) };
  }) };
}
export function validateDetail(detail, id) {
  validateEvent(detail);
  if (detail.id !== id || !nonblank(detail.source) || !nonblank(detail.geometry_method)
      || !fraction(detail.confidence)) throw new Error("Invalid hazard detail or mismatched ID");
  return detail;
}

// Freight areas are zones, not inferred road assignments or affected freight.
export function freightCollection(zones, flows) {
  if (zones?.type !== "FeatureCollection" || !Array.isArray(zones.features) || !Array.isArray(flows?.flows)) {
    throw new Error("Invalid freight preview");
  }
  const ids = new Set();
  const features = zones.features.map((f) => {
    if (f?.type !== "Feature" || !nonblank(f.properties?.id) || ids.has(f.properties.id)
        || !["Polygon", "MultiPolygon"].includes(f.geometry?.type)) throw new Error("Invalid freight zone");
    ids.add(f.properties.id);
    return { ...f, geometry: validateGeometry(f.geometry), properties: { ...f.properties, outbound_tonnage: 0 } };
  });
  for (const flow of flows.flows) {
    if (!ids.has(flow.origin) || !ids.has(flow.destination) || !Number.isFinite(flow.tonnage) || flow.tonnage < 0) {
      throw new Error("Freight flow has unknown zone or invalid tonnage");
    }
    features.find((f) => f.properties.id === flow.origin).properties.outbound_tonnage += flow.tonnage;
  }
  return { type: "FeatureCollection", features };
}

export const hazardLayers = ["hazard-area", "hazard-outline", "hazard-line", "hazard-point"];
export function installHazardLayers(map) {
  for (const id of ["freight", "hazards"]) map.addSource(id, { type: "geojson", data: empty() });
  map.addLayer({ id: "freight", source: "freight", type: "fill",
    paint: { "fill-color": "#64a8f1", "fill-opacity": 0.25 } });
  map.addLayer({ id: "freight-outline", source: "freight", type: "line",
    paint: { "line-color": "#64a8f1", "line-width": 2 } });
  map.addLayer({ id: "hazard-area", source: "hazards", type: "fill", filter: ["==", "$type", "Polygon"],
    paint: { "fill-color": "#f4ac61", "fill-opacity": 0.3 } });
  map.addLayer({ id: "hazard-outline", source: "hazards", type: "line", filter: ["==", "$type", "Polygon"],
    paint: { "line-color": "#f4ac61", "line-width": 2 } });
  map.addLayer({ id: "hazard-line", source: "hazards", type: "line", filter: ["==", "$type", "LineString"],
    paint: { "line-color": "#f4ac61", "line-width": 4 } });
  // Screen-pixel marker, never an invented geographic impact radius.
  map.addLayer({ id: "hazard-point", source: "hazards", type: "circle", filter: ["==", "$type", "Point"],
    paint: { "circle-color": "#f4ac61", "circle-radius": 6, "circle-stroke-width": 2, "circle-stroke-color": "#fff" } });
}
export function setOverlayVisible(map, name, visible) {
  for (const id of name === "hazards" ? hazardLayers : ["freight", "freight-outline"]) {
    map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
  }
}
export function makeHazardLoaders(config, fetcher = fetch) {
  async function json(url, signal) {
    if (!url) throw new Error("Hazard API URL is not configured");
    const response = await fetcher(url, { signal, headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    return response.json();
  }
  if (config.mode === "preview") return {
    hazards: (signal) => json("./hazards.json", signal),
    detail: async (id, signal) => {
      const demo = await json("./demo-state.json", signal);
      if (!Array.isArray(demo?.hazards)) throw new Error("Invalid hazard detail fixture");
      const detail = demo.hazards.find((event) => event?.id === id);
      if (!detail) throw new Error(`Hazard detail fixture not found for ${id}`);
      return validateDetail(detail, id);
    },
    freight: async (signal) => {
      const [zones, flows] = await Promise.all([json("./freight-zones.geojson", signal), json("./freight-flows-preview.json", signal)]);
      return freightCollection(zones, flows);
    },
  };
  if (config.mode !== "api") throw new Error("Unknown map mode");
  return {
    hazards: (signal) => json(config.hazardsUrl, signal),
    detail: (id, signal) => {
      if (!config.hazardDetailUrl?.includes("{id}")) throw new Error("Hazard detail URL is not configured");
      return json(config.hazardDetailUrl.replace("{id}", encodeURIComponent(id)), signal);
    },
    // The current backend has no spatial freight endpoint; API mode must not use synthetic zones.
    freight: null,
  };
}

export function createHazardController(map, loaders, view) {
  let generation = 0, selection = 0, active, detailRequest, events = [], disposed = false;
  let hazardData = empty(), freightData = empty();
  async function select(id) {
    if (disposed) return;
    const current = ++selection;
    detailRequest?.abort();
    view.detail(null);
    if (!id) return;
    const event = events.find((e) => e.id === id);
    if (!event) return;
    detailRequest = new AbortController();
    view.detail({ state: "loading", id });
    try {
      const detail = validateDetail(await loaders.detail(id, detailRequest.signal), id);
      if (current !== selection || disposed) return;
      view.detail({ state: "ready", data: detail, geometryType: event.geometry.type });
    } catch (error) {
      if (current !== selection || disposed) return;
      view.detail({ state: "error", id, message: `${error.message}. Select the event again to retry.` });
    }
  }
  async function reload() {
    if (disposed) return;
    const current = ++generation;
    active?.abort(); detailRequest?.abort(); selection++;
    active = new AbortController();
    const { signal } = active;
    events = []; view.events([]); view.detail(null);
    hazardData = empty(); freightData = empty();
    map.getSource("hazards").setData(empty()); map.getSource("freight").setData(empty());
    view.status("loading", "Loading hazards…");
    view.freight(loaders.freight ? "Loading freight zones…" : "Freight map API is not available in this build.");
    await Promise.all([
      (async () => {
        try {
          const next = await loaders.hazards(signal);
          const collection = hazardCollection(next);
          if (current !== generation || disposed) return;
          events = next; hazardData = collection; map.getSource("hazards").setData(collection); view.events(events);
          view.status(events.length ? "ready" : "empty", events.length
            ? `${events.length} hazard event(s). Select on the map or in the list.` : "No hazard events for this selection.");
        } catch (error) {
          if (current === generation && !disposed) view.status("error", `${error.message}. Reload data to retry.`);
        }
      })(),
      (async () => {
        if (!loaders.freight) return;
        try {
          const collection = await loaders.freight(signal);
          if (current !== generation || disposed) return;
          freightData = collection; map.getSource("freight").setData(collection);
          view.freight(`${collection.features.length} freight zones · ${collection.features.reduce((sum, f) => sum + f.properties.outbound_tonnage, 0).toLocaleString()} t outbound. Zones do not show assigned road routes.`);
        } catch (error) {
          if (current === generation && !disposed) view.freight(`Freight zones unavailable: ${error.message}`);
        }
      })(),
    ]);
  }
  return { reload, select, features: () => [...hazardData.features, ...freightData.features],
    dispose() { disposed = true; generation++; selection++; active?.abort(); detailRequest?.abort(); } };
}

export function mountHazardView(root) {
  const select = root.querySelector("#hazard-select"), card = root.querySelector("#hazard-detail");
  const doc = root.ownerDocument ?? root;
  return {
    status(state, message) {
      const target = root.querySelector("#hazard-status"); target.dataset.state = state; target.textContent = message;
    },
    freight(message) { root.querySelector("#freight-status").textContent = message; },
    events(events) {
      select.replaceChildren();
      for (const [value, label] of [["", "Select an event…"], ...events.map((e) => [e.id, `${e.type} · ${e.id}`])]) {
        const option = doc.createElement("option"); option.value = value; option.textContent = label; select.append(option);
      }
      select.disabled = events.length === 0;
    },
    detail(result) {
      root.querySelector("#hazard-detail-retry").disabled = !result || result.state === "loading";
      card.replaceChildren(); card.setAttribute("aria-busy", String(result?.state === "loading"));
      if (!result) { select.value = ""; card.textContent = "Choose a hazard to see its source and geometry quality."; return; }
      select.value = result.id ?? result.data.id;
      if (result.state !== "ready") { card.textContent = result.message ?? "Loading event details…"; return; }
      const d = result.data;
      const fields = [ ["Event", `${d.type} · ${d.id}`], ["Source", d.source], ["Geometry method", d.geometry_method],
        ["Confidence", `${(d.confidence * 100).toFixed(1)}% (geometry quality)`],
        ["Severity", d.severity === null ? "Unknown" : `${(d.severity * 100).toFixed(1)}% (not route risk)`],
        ["Start (UTC)", new Date(d.start_at).toISOString()],
        ["End (UTC)", d.end_at === null ? "Unknown" : new Date(d.end_at).toISOString()],
        ["Geometry", result.geometryType === "Point" ? "Point marker; impact area is unknown" : result.geometryType] ];
      const list = doc.createElement("dl");
      for (const [label, value] of fields) {
        const term = doc.createElement("dt"), description = doc.createElement("dd");
        term.textContent = label; description.textContent = value; list.append(term, description);
      }
      card.append(list);
    },
  };
}
