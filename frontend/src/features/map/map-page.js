import { createMapController, installLayers, makeLoaders, setLayerVisible } from "./road-map.js";
import { installHazardLayers, hazardLayers, makeHazardLoaders, createHazardController,
  setOverlayVisible, mountHazardView } from "./hazard-map.js";
import { requestForPack, configForRequest, overlaysAvailable,
  endpointInput, requestForInputs } from "./map-route-config.js";
import { normalizeApiBase } from "../../api/api-base.js";

const status = document.querySelector("#map-status");
const controls = [...document.querySelectorAll("button, input")];
let pageDisposed = false, teardown = () => {};
const onPageHide = event => {
  if (event.persisted) return;
  pageDisposed = true;
  teardown();
  window.removeEventListener("pagehide", onPageHide);
};
window.addEventListener("pagehide", onPageHide);
function report({ state, message, graphVersion, riskVersion }) {
  status.dataset.state = state;
  status.textContent = message;
  document.querySelector("#map").setAttribute("aria-busy", String(state === "loading"));
  document.querySelector("#graph-version").textContent = graphVersion ?? "—";
  document.querySelector("#risk-version").textContent = riskVersion ?? "—";
}
try {
  const maplibregl = await import("./maplibre-gl.mjs");
  const response = await fetch("./map-config.json");
  if (!response.ok) throw new Error("Map configuration unavailable");
  const config = await response.json();
  config.apiUrl = normalizeApiBase(config.apiUrl);
  if (pageDisposed) throw new Error("Page disposed");
  const routeContext = config.mode === "api" ? config.request?.risk_context : config.routeContext;
  document.querySelector("#route-hazard-id").textContent = routeContext?.hazard_id ?? "Unavailable";
  document.querySelector("#route-impact-version").textContent = routeContext?.impact_version ?? "Unavailable";
  document.querySelector("#data-mode").textContent = config.mode === "preview"
    ? "Synthetic dev-mini preview · not a real OSM route"
    : config.request?.data_pack === "dev-mini"
      ? "API · synthetic dev-mini graph and risk features"
      : `API · data pack ${config.request?.data_pack}`;
  const map = new maplibregl.Map({
    container: "map", center: [-95.37, 29.76], zoom: 12,
    // Local background style: no token, tile service or network needed for preview.
    style: { version: 8, sources: {}, layers: [
      { id: "background", type: "background", paint: { "background-color": "#132733" } },
    ] },
  });
  map.addControl(new maplibregl.NavigationControl(), "top-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }));
  teardown = () => map.remove();
  map.on("error", () => report({ state: "error", message: "Map rendering failed. Reload this page to retry." }));
  map.on("load", () => {
    if (pageDisposed) return;
    installHazardLayers(map);
    installLayers(map);
    let hazards, controller, disposed = false, pickSide = null;
    const empty = () => ({type: "FeatureCollection", features: []});
    function choosePoint(side) {
      pickSide = pickSide === side ? null : side;
      for (const name of ["origin", "destination"]) {
        document.querySelector(`#map-pick-${name}`).setAttribute("aria-pressed", String(pickSide === name));
      }
      document.querySelector("#map-pick-status").textContent = pickSide
        ? `Click the map to set ${pickSide}.` : "Enter coordinates or pick each point on the map.";
    }
    function configure(next) {
      controller?.dispose(); hazards?.dispose();
      for (const name of ["hazards", "freight"]) map.getSource(name)?.setData(empty());
      const showOverlays = overlaysAvailable(next);
      hazards = showOverlays
        ? createHazardController(map, makeHazardLoaders(next), mountHazardView(document))
        : {features: () => [], reload: async () => {}, select() {}, dispose() {}};
      if (!showOverlays) {
        document.querySelector("#hazard-select").replaceChildren();
        document.querySelector("#hazard-detail").textContent = "Hazards unavailable for this graph.";
        document.querySelector("#hazard-status").textContent = "Pack-scoped hazard overlay unavailable.";
        document.querySelector("#freight-status").textContent = "Pack-scoped freight overlay unavailable.";
      }
      for (const id of ["hazards-toggle", "freight-toggle", "hazard-select", "hazard-detail-retry"]) {
        document.querySelector(`#${id}`).disabled = !showOverlays;
      }
      controller = createMapController(map, makeLoaders(next), report, hazards.features);
      const context = next.mode === "preview" ? next.routeContext : next.request?.risk_context;
      document.querySelector("#route-hazard-id").textContent = context?.hazard_id ?? "Unavailable";
      document.querySelector("#route-impact-version").textContent = context?.impact_version ?? "Unavailable";
      document.querySelector("#data-mode").textContent = next.mode === "preview"
        ? "Synthetic dev-mini preview" : `API · ${next.request.data_pack}`;
      document.querySelector("#map-route-note").textContent = next.request?.data_pack === "eu-nl-de-be-2024"
        ? "Representative major-road route. EU risk model unavailable. Not an observed freight journey or HGV navigation."
        : "Distances and geometry come from the selected graph.";
      reload();
    }
    controls.forEach((control) => { control.disabled = false; });
    document.querySelector("#roads-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "roads", event.target.checked));
    document.querySelector("#shortest-route-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "shortest", event.target.checked));
    document.querySelector("#safest-route-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "safest", event.target.checked));
    for (const name of ["hazards", "freight"]) document.querySelector(`#${name}-toggle`).addEventListener("change", (event) => {
      setOverlayVisible(map, name, event.target.checked);
      if (name === "hazards" && !event.target.checked) hazards.select("");
    });
    document.querySelector("#hazard-select").addEventListener("change", (event) => hazards.select(event.target.value));
    document.querySelector("#hazard-detail-retry").addEventListener("click", () => hazards.select(document.querySelector("#hazard-select").value));
    for (const side of ["origin", "destination"]) {
      document.querySelector(`#map-pick-${side}`).addEventListener("click", () => choosePoint(side));
    }
    map.on("click", (event) => {
      if (pickSide) {
        const side = pickSide;
        document.querySelector(`#map-${side}`).value = `${event.lngLat.lat.toFixed(6)}, ${event.lngLat.lng.toFixed(6)}`;
        choosePoint(side);
        document.querySelector("#map-pick-status").textContent = `${side} selected. Build the shortest route to apply both points.`;
        return;
      }
      const feature = map.queryRenderedFeatures(event.point, { layers: hazardLayers })[0];
      if (feature) hazards.select(feature.properties.id);
    });
    function reload() {
      if (disposed || !controller) return;
      const active = controller;
      active.reload(); hazards.reload().then(() => { if (!disposed && active === controller) active.fit(); });
    }
    document.querySelector("#retry").addEventListener("click", reload);
    document.querySelector("#fit").addEventListener("click", () => controller?.fit());
    const catalogRequest = new AbortController();
    teardown = () => {
      disposed = true; catalogRequest.abort(); controller?.dispose(); hazards.dispose(); map.remove();
    };
    configure(config);
    const packSelect = document.querySelector("#map-pack");
    let presets = {};
    function fill(request) {
      document.querySelector("#map-origin").value = endpointInput(request, "origin");
      document.querySelector("#map-destination").value = endpointInput(request, "destination");
    }
    function remember(request, includeEndpoints) {
      if (config.mode !== "api" || !window.history?.replaceState) return;
      const url = new URL(window.location.href);
      url.searchParams.set("data_pack", request.data_pack);
      for (const side of ["origin", "destination"]) {
        if (includeEndpoints) url.searchParams.set(side, endpointInput(request, side));
        else url.searchParams.delete(side);
      }
      window.history.replaceState(null, "", url.href);
    }
    function clearSelection(error) {
      controller?.dispose(); hazards?.dispose();
      controller = null;
      pickSide = null;
      for (const side of ["origin", "destination"]) {
        document.querySelector(`#map-pick-${side}`).setAttribute("aria-pressed", "false");
      }
      for (const name of ["roads", "route", "hazards", "freight"]) {
        map.getSource(name)?.setData(empty());
      }
      for (const id of ["hazards-toggle", "freight-toggle", "hazard-select", "hazard-detail-retry"]) {
        document.querySelector(`#${id}`).disabled = true;
      }
      document.querySelector("#hazard-select").replaceChildren();
      document.querySelector("#hazard-detail").textContent = "Hazards unavailable until the route is valid.";
      document.querySelector("#hazard-status").textContent = "Hazards unavailable until the route is valid.";
      document.querySelector("#freight-status").textContent = "Freight overlay unavailable until the route is valid.";
      document.querySelector("#data-mode").textContent = `API · ${packSelect.value}`;
      document.querySelector("#route-hazard-id").textContent = "Unavailable";
      document.querySelector("#route-impact-version").textContent = "Unavailable";
      document.querySelector("#map-route-note").textContent = "Correct the endpoints and build the route again.";
      report({state: "error", message: error.message});
    }
    async function loadCatalog() {
      if (config.mode !== "api") return;
      try {
        const [catalogResponse, presetResponse] = await Promise.all([
          fetch(`${config.apiUrl}/data-packs`, {signal: catalogRequest.signal}),
          fetch("./route-presets.json", {signal: catalogRequest.signal}),
        ]);
        if (!catalogResponse.ok || !presetResponse.ok) throw new Error("Route catalog unavailable");
        const [packs, loadedPresets] = await Promise.all([catalogResponse.json(), presetResponse.json()]);
        if (disposed) return;
        if (!Array.isArray(packs)) throw new Error("Invalid route catalog");
        presets = loadedPresets;
        for (const pack of packs) {
          const option = document.createElement("option"); option.value = pack.id;
          option.textContent = `${pack.name} · ${pack.status}`;
          option.disabled = pack.status !== "ready" || !pack.graph_version;
          packSelect.append(option);
        }
        packSelect.value = config.request.data_pack;
        fill(config.request);
        packSelect.disabled = false;
        const query = new URLSearchParams(location.search);
        const requested = query.get("data_pack");
        if (requested && packs.some(p => p.id === requested && p.status === "ready" && p.graph_version)) {
          packSelect.value = requested;
          const origin = query.get("origin"), destination = query.get("destination");
          if (origin !== null || destination !== null) {
            document.querySelector("#map-origin").value = origin ?? "";
            document.querySelector("#map-destination").value = destination ?? "";
            try {
              if (origin === null || destination === null) {
                throw new Error("Enter both origin and destination.");
              }
              const request = requestForInputs(requested, origin, destination);
              fill(request);
              configure(configForRequest(config, request));
            } catch (error) { clearSelection(error); }
          } else choosePack();
        }
      } catch (error) {
        if (!disposed) document.querySelector("#map-route-note").textContent = error.message;
      }
    }
    function choosePack() {
      if (disposed) return;
      try {
        const request = requestForPack(packSelect.value, config, presets);
        fill(request);
        configure(configForRequest(config, request));
      } catch (error) {
        fill({});
        clearSelection(error);
      }
    }
    packSelect.addEventListener("change", () => {
      choosePack();
      if (controller) remember({data_pack: packSelect.value}, false);
    });
    document.querySelector("#map-route-form").addEventListener("submit", event => {
      event.preventDefault();
      try {
        const request = requestForInputs(packSelect.value,
          document.querySelector("#map-origin").value,
          document.querySelector("#map-destination").value);
        configure(configForRequest(config, request));
        remember(request, true);
      } catch (error) {
        controller?.dispose(); controller = null;
        map.getSource("route").setData(empty());
        report({state: "error", message: error.message});
      }
    });
    loadCatalog();
  });
} catch (error) {
  if (!pageDisposed) report({ state: "error", message: `${error.message}. Reload this page to retry.` });
}
