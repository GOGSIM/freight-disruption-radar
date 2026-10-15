import { createMapController, installLayers, makeLoaders, setLayerVisible } from "./road-map.js";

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
    installLayers(map);
    const controller = createMapController(map, loaders, report);
    controls.forEach((control) => { control.disabled = false; });
    document.querySelector("#roads-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "roads", event.target.checked));
    document.querySelector("#shortest-route-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "shortest", event.target.checked));
    document.querySelector("#safest-route-toggle").addEventListener("change", (event) =>
      setLayerVisible(map, "safest", event.target.checked));
    document.querySelector("#retry").addEventListener("click", controller.reload);
    document.querySelector("#fit").addEventListener("click", controller.fit);
    window.addEventListener("pagehide", () => { controller.dispose(); map.remove(); }, { once: true });
    controller.reload();
  });
} catch (error) {
  report({ state: "error", message: `${error.message}. Reload this page to retry.` });
}
