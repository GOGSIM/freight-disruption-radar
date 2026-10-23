import { createMapController, installLayers, makeLoaders, setLayerVisible } from "./road-map.js";
import { installHazardLayers, hazardLayers, makeHazardLoaders, createHazardController,
  setOverlayVisible, mountHazardView } from "./hazard-map.js";

const status = document.querySelector("#map-status");
const controls = [...document.querySelectorAll("button, input")];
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
  const routeContext = config.mode === "api" ? config.request?.risk_context : config.routeContext;
  document.querySelector("#route-hazard-id").textContent = routeContext?.hazard_id ?? "Unavailable";
  document.querySelector("#route-impact-version").textContent = routeContext?.impact_version ?? "Unavailable";
  document.querySelector("#data-mode").textContent = config.mode === "preview"
    ? "Synthetic dev-mini preview · not a real OSM route"
    : config.request?.data_pack === "dev-mini"
      ? "API · synthetic dev-mini graph and risk features"
      : `API · data pack ${config.request?.data_pack}`;
  const loaders = makeLoaders(config);
  const map = new maplibregl.Map({
    container: "map", center: [-95.37, 29.76], zoom: 12,
    // Local background style: no token, tile service or network needed for preview.
    style: { version: 8, sources: {}, layers: [
      { id: "background", type: "background", paint: { "background-color": "#132733" } },
    ] },
  });
  map.addControl(new maplibregl.NavigationControl(), "top-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }));
  map.on("error", () => report({ state: "error", message: "Map rendering failed. Reload this page to retry." }));
  map.on("load", () => {
    installHazardLayers(map);
    installLayers(map);
    const hazards = createHazardController(map, makeHazardLoaders(config), mountHazardView(document));
    const controller = createMapController(map, loaders, report, hazards.features);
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
    map.on("click", (event) => {
      const feature = map.queryRenderedFeatures(event.point, { layers: hazardLayers })[0];
      if (feature) hazards.select(feature.properties.id);
    });
    function reload() { controller.reload(); hazards.reload().then(controller.fit); }
    document.querySelector("#retry").addEventListener("click", reload);
    document.querySelector("#fit").addEventListener("click", controller.fit);
    window.addEventListener("pagehide", () => { controller.dispose(); hazards.dispose(); map.remove(); }, { once: true });
    reload();
  });
} catch (error) {
  report({ state: "error", message: `${error.message}. Reload this page to retry.` });
}
