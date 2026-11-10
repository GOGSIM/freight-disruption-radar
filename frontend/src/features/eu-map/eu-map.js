const status = document.querySelector("#status");
const visible = id => document.querySelector(`#${id}`).checked;
const format = new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 0});
const km = (metres, digits = 1) => new Intl.NumberFormat("ru-RU", {minimumFractionDigits: digits, maximumFractionDigits: digits}).format(metres / 1000) + " км";

try {
  const [maplibre, response] = await Promise.all([
    import("./maplibre-gl.mjs"), fetch("./eu-map-data.json"),
  ]);
  if (!response.ok) throw new Error("Не удалось загрузить проверенные данные карты");
  const {control, fixture, roads, route} = await response.json();
  if (control.data_pack !== "eu-nl-de-be-2024" || !control.graph_version?.endsWith("-v2")
      || !Array.isArray(roads.features) || route.features.length !== fixture.edge_ids.length) {
    throw new Error("Неверная версия EU дорожного снимка");
  }
  const distance = control.expected_distances_m.find(item => item.origin === "rotterdam" && item.destination === "frankfurt-am-main")?.distance_m;
  if (!Number.isFinite(distance)) throw new Error("Нет контрольной длины Rotterdam–Frankfurt");
  document.querySelector("#nodes").textContent = format.format(control.node_count);
  document.querySelector("#edges").textContent = format.format(control.edge_count);
  document.querySelector("#control-distance").textContent = km(distance);
  document.querySelector("#fixture-distance").textContent = km(fixture.distance_m, 3);

  const map = new maplibre.Map({
    container: "map", center: [8, 49.5], zoom: 4,
    style: {version: 8,
      sources: {osm: {type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
        tileSize: 256, attribution: "© OpenStreetMap contributors"}},
      layers: [
        {id: "background", type: "background", paint: {"background-color": "#d7e3df"}},
        {id: "osm-tiles", type: "raster", source: "osm"},
      ],
    },
  });
  map.addControl(new maplibre.NavigationControl(), "top-right");
  const markers = Object.entries(control.endpoints).map(([name, point]) => {
    const marker = new maplibre.Marker({color: "#e5ad58"})
      .setLngLat([point.node_lat_lon[1], point.node_lat_lon[0]])
      .setPopup(new maplibre.Popup().setText(name))
      .addTo(map);
    return marker;
  });
  function fitLocal() {
    const coordinates = route.features.flatMap(feature => feature.geometry.coordinates);
    const lons = coordinates.map(point => point[0]), lats = coordinates.map(point => point[1]);
    map.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
      {padding: 70, maxZoom: 14, duration: 0});
  }
  function fitEurope() {
    map.fitBounds([[-10, 35], [35, 61]], {padding: 28, duration: 0});
  }
  map.on("load", () => {
    map.addSource("fixture-roads", {type: "geojson", data: roads});
    map.addSource("fixture-route", {type: "geojson", data: route});
    map.addLayer({id: "fixture-roads", type: "line", source: "fixture-roads",
      paint: {"line-color": "#5c7482", "line-width": 4}});
    map.addLayer({id: "fixture-route", type: "line", source: "fixture-route",
      paint: {"line-color": "#20b994", "line-width": 6}});
    function toggle() {
      for (const [checkbox, layer] of [["roads", "fixture-roads"], ["route", "fixture-route"], ["basemap", "osm-tiles"]]) {
        map.setLayoutProperty(layer, "visibility", visible(checkbox) ? "visible" : "none");
      }
      for (const marker of markers) marker.getElement().style.display = visible("points") ? "" : "none";
    }
    for (const id of ["roads", "route", "basemap", "points"]) document.querySelector(`#${id}`).addEventListener("change", toggle);
    document.querySelector("#view").addEventListener("change", event => event.target.value === "rotterdam" ? fitLocal() : fitEurope());
    document.querySelector("#reset").addEventListener("click", () => document.querySelector("#view").value === "rotterdam" ? fitLocal() : fitEurope());
    document.querySelector("#fit").addEventListener("click", () => {document.querySelector("#view").value = "rotterdam"; fitLocal();});
    toggle(); fitEurope();
    status.textContent = `Граф ${control.graph_version}. Показана локальная проверочная геометрия; полный коридор содержит ${format.format(control.edge_count)} направленных рёбер.`;
  });
  map.on("error", event => {
    if (event.error && !map.isSourceLoaded("osm")) status.textContent = "Подложка OpenStreetMap недоступна по сети. Геометрия проекта остаётся доступной.";
  });
} catch (error) {
  status.textContent = error.message;
}
