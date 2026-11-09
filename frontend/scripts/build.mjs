import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  routePlannerStops,
  buildRouteRequest,
  validateRiskRouteRequest,
  validateRouteRequest,
  validateRiskLambda,
} from "../src/features/routing/route-planner.js";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const apiUrl = process.env.VITE_API_URL ?? "https://bbavdps70dh169s5ns9r.containers.yandexcloud.net/api/v1";
const rawRouteRiskLambda = process.env.VITE_ROUTE_RISK_LAMBDA?.trim();
const routeRiskLambda = validateRiskLambda(Number(rawRouteRiskLambda || "2"));
const routeRequest = validateRouteRequest(process.env.VITE_MAP_ROUTE_REQUEST
  ? JSON.parse(process.env.VITE_MAP_ROUTE_REQUEST)
  : buildRouteRequest("zone-west", "zone-east", routeRiskLambda));
const routePlannerMockResponse = JSON.parse(await readFile(
  resolve(root, "../contracts/examples/route-comparison.json"),
  "utf8",
));
const routePlannerOptions = routePlannerStops
  .map((stop) => `<option value="${stop.id}">${stop.label}</option>`)
  .join("");

function jsonForHtml(value) {
  return JSON.stringify(value).replaceAll("<", "\\u003c");
}

await mkdir(resolve(root, "dist"), { recursive: true });
await writeFile(
  resolve(root, "dist/demo.html"),
  `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Freight Disruption Radar</title>
    <style>
      :root {
        color-scheme: dark;
        font-family: Inter, Segoe UI, Arial, sans-serif;
        background: #111820;
        color: #eef4f8;
      }

      * {
        box-sizing: border-box;
      }

      body {
        margin: 0;
        min-height: 100vh;
        background:
          linear-gradient(120deg, rgba(45, 130, 116, 0.18), transparent 34%),
          linear-gradient(160deg, transparent 50%, rgba(180, 73, 54, 0.16)),
          #111820;
      }

      main {
        width: min(1180px, calc(100% - 32px));
        margin: 0 auto;
        padding: 28px 0 36px;
      }

      header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 24px;
        padding-bottom: 22px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.12);
      }

      h1 {
        margin: 0;
        font-size: 30px;
        line-height: 1.15;
        letter-spacing: 0;
      }

      h2 {
        margin: 0 0 14px;
        font-size: 18px;
        letter-spacing: 0;
      }

      p {
        margin: 8px 0 0;
        color: #9fb0bc;
        line-height: 1.5;
      }

      button,
      select {
        min-height: 40px;
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 6px;
        padding: 0 14px;
        background: #2f7d6d;
        color: #f7fbfc;
        font: inherit;
        cursor: pointer;
      }

      button:hover {
        background: #36917e;
      }

      .status {
        display: inline-flex;
        align-items: center;
        min-height: 32px;
        padding: 0 10px;
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 6px;
        color: #c9d7df;
        background: rgba(255, 255, 255, 0.06);
        white-space: nowrap;
      }

      .grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin-top: 20px;
      }

      .panel {
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 8px;
        padding: 16px;
        background: rgba(16, 25, 33, 0.82);
      }

      .panel.wide {
        grid-column: span 2;
      }

      .metric {
        display: block;
        margin-top: 10px;
        font-size: 28px;
        font-weight: 700;
      }

      .muted {
        color: #9fb0bc;
      }

      .list {
        display: grid;
        gap: 8px;
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        min-height: 34px;
        border-top: 1px solid rgba(255, 255, 255, 0.08);
        padding-top: 8px;
      }

      .tag {
        display: inline-flex;
        align-items: center;
        min-height: 26px;
        padding: 0 8px;
        border-radius: 999px;
        background: rgba(91, 141, 220, 0.18);
        color: #bcd2f4;
        font-size: 13px;
      }

      .risk-bar {
        height: 10px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.1);
        overflow: hidden;
        margin-top: 14px;
      }

      .risk-fill {
        height: 100%;
        width: 0%;
        background: linear-gradient(90deg, #4fa388, #d79745, #d75f4e);
        transition: width 220ms ease;
      }

      .route {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px;
      }

      .route-planner {
        display: grid;
        grid-template-columns: 1fr 1fr auto;
        align-items: end;
        gap: 12px;
      }

      .route-field {
        display: grid;
        gap: 7px;
        color: #9fb0bc;
      }

      select {
        width: 100%;
        background: #18242d;
      }

      .route-box {
        border-top: 1px solid rgba(255, 255, 255, 0.08);
        padding-top: 10px;
      }

      .route-geometry {
        margin: 14px 0 0;
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 6px;
        padding: 10px;
        background: #0d151b;
      }

      .route-geometry svg {
        display: block;
        width: 100%;
        height: 180px;
      }

      .route-geometry path {
        fill: none;
        stroke: #64c8ad;
        stroke-width: 5;
        stroke-linecap: round;
        stroke-linejoin: round;
      }

      .route-geometry path.safest-route {
        stroke: #e5ad55;
        stroke-width: 3;
        stroke-dasharray: 9 7;
      }

      .route-geometry figcaption {
        margin-top: 6px;
        color: #9fb0bc;
        font-size: 13px;
      }

      code {
        color: #bcd2f4;
        overflow-wrap: anywhere;
      }

      @media (max-width: 860px) {
        header {
          display: grid;
        }

        .grid {
          grid-template-columns: 1fr;
        }

        .panel.wide {
          grid-column: auto;
        }

        .route {
          grid-template-columns: 1fr;
        }

        .route-planner {
          grid-template-columns: 1fr;
        }
      }
    </style>
  </head>
  <body>
    <main>
      <header>
        <div>
          <h1>Freight Disruption Radar</h1><p><a href="./mvp.html" style="color:#83dcc9">MVP: карта и аналитика из БД →</a></p>
          <p><a href="./exposure.html" style="color:#89d7c6">Freight exposure →</a></p>
          <p><a href="./impacts.html" style="color:#89d7c6">Road impacts →</a></p>
          <p><a href="./analytics.html" style="color:#89d7c6">Open Freight Analytics preview →</a></p>
          <p><a href="./map.html" style="color:#89d7c6">Open road network & route map →</a></p>
          <p>${routeRequest.data_pack === "dev-mini"
            ? "API route comparison uses the synthetic dev-mini graph and risk features."
            : "API route comparison uses the configured data pack."}</p>
        </div>
        <div class="status" id="status">Connecting...</div>
      </header>

      <section class="grid" aria-live="polite">
        <article class="panel">
          <h2>Freight</h2>
          <span class="muted">Total tonnage</span>
          <strong class="metric" id="tonnage">-</strong>
        </article>

        <article class="panel">
          <h2>Value</h2>
          <span class="muted">Total value</span>
          <strong class="metric" id="value">-</strong>
        </article>

        <article class="panel">
          <h2>Flows</h2>
          <span class="muted">Loaded records</span>
          <strong class="metric" id="flows">-</strong>
        </article>

        <article class="panel">
          <h2>Risk</h2>
          <span class="muted" id="risk-meta">Waiting</span>
          <strong class="metric" id="risk">-</strong>
          <div class="risk-bar"><div class="risk-fill" id="risk-fill"></div></div>
        </article>

        <article class="panel wide">
          <h2>Data Packs</h2>
          <ul class="list" id="packs"></ul>
        </article>

        <article class="panel wide">
          <h2>Commodities</h2>
          <ul class="list" id="commodities"></ul>
        </article>

        <article class="panel wide">
          <h2>Hazards</h2>
          <ul class="list" id="hazards"></ul>
        </article>

        <article class="panel wide">
          <h2>Route Planner</h2>
          <p><a href="./scenarios.html" style="color:#89d7c6">Scenario draft workspace (not applied to routes) →</a></p>
          <form class="route-planner" id="route-planner">
            <label class="route-field">
              Origin
              <select id="route-origin" name="origin">${routePlannerOptions}</select>
            </label>
            <label class="route-field">
              Destination
              <select id="route-destination" name="destination">${routePlannerOptions}</select>
            </label>
            <button type="submit">Preview route</button>
          </form>
          <p id="route-preview">Choose endpoints and press Preview route.</p>
          <div class="route" aria-live="polite">
            <p id="route-preview-shortest">Shortest metrics appear here.</p>
            <p id="route-preview-safest">Safer-route trade-off appears here.</p>
          </div>
          <figure class="route-geometry">
            <svg viewBox="0 0 640 220" role="img" aria-labelledby="route-geometry-caption">
              <path id="route-geometry-path" d=""></path>
              <path id="route-safest-geometry-path" class="safest-route" d=""></path>
            </svg>
            <figcaption id="route-geometry-caption">
              Ordered API GeoJSON geometry; no road shape is invented in the browser.
            </figcaption>
          </figure>
        </article>

        <article class="panel wide">
          <h2>Route Comparison</h2>
          <div class="route">
            <div class="route-box">
              <strong>Shortest</strong>
              <p id="shortest">-</p>
            </div>
            <div class="route-box">
              <strong>Safest</strong>
              <p id="safest">-</p>
            </div>
          </div>
        </article>
      </section>

      <p>API: <code id="api-url"></code></p>
      <p><button type="button" id="reload">Refresh data</button></p>
    </main>

    <script type="module">
      import {
        compareRouteVariants,
        previewRoute,
        routeGeometriesToSvgPaths,
        validateRouteComparisonResponse,
      } from "./route-planner.js";

      const API_URL = ${jsonForHtml(apiUrl)};
      const ROUTE_MOCK_RESPONSE = ${jsonForHtml(routePlannerMockResponse)};
      const statusEl = document.querySelector("#status");
      const apiUrlEl = document.querySelector("#api-url");
      apiUrlEl.textContent = API_URL;

      const formatNumber = new Intl.NumberFormat("en-US");
      const formatCurrency = new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 0,
      });

      const originSelect = document.querySelector("#route-origin");
      const destinationSelect = document.querySelector("#route-destination");
      const routeGeometryPath = document.querySelector("#route-geometry-path");
      const safestGeometryPath = document.querySelector("#route-safest-geometry-path");
      const routePreviewShortest = document.querySelector("#route-preview-shortest");
      const routePreviewSafest = document.querySelector("#route-preview-safest");
      destinationSelect.value = "zone-east";

      function renderRouteGeometry(shortestGeometry, safestGeometry = null) {
        const [shortestPath, safestPath] = routeGeometriesToSvgPaths([
          shortestGeometry,
          safestGeometry,
        ]);
        routeGeometryPath.setAttribute("d", shortestPath);
        routeGeometryPath.hidden = !shortestPath;
        safestGeometryPath.setAttribute("d", safestPath);
        safestGeometryPath.hidden = !safestPath;
      }

      document.querySelector("#route-planner").addEventListener("submit", (event) => {
        event.preventDefault();
        const route = previewRoute(
          originSelect.value,
          destinationSelect.value,
          ROUTE_MOCK_RESPONSE,
        );
        const preview = document.querySelector("#route-preview");
        if (route.status !== "ready") {
          preview.textContent = route.message;
          routePreviewShortest.textContent = "Shortest route unavailable.";
          routePreviewSafest.textContent = "Safer route unavailable.";
          renderRouteGeometry(null);
          return;
        }
        const comparison = compareRouteVariants(route.shortest, route.safest);
        preview.textContent =
          formatNumber.format(route.shortest.distanceM)
          + " m across " + route.shortest.edgeCount
          + " ordered edges · graph " + route.graphVersion;
        routePreviewShortest.textContent =
          "Shortest · " + formatNumber.format(route.shortest.distanceM)
          + " m · weighted risk " + Math.round(route.shortest.weightedRisk * 100) + "%";
        routePreviewSafest.textContent = comparison.available
          ? "Safer · +" + formatNumber.format(comparison.distanceDeltaM)
            + " m · risk reduction "
            + Math.round(comparison.weightedRiskReductionPercent) + "%"
          : comparison.reason;
        renderRouteGeometry(route.shortest.geometry, route.safest.geometry);
      });

      async function getJson(path, options) {
        const response = await fetch(API_URL + path, {
          headers: { Accept: "application/json" },
          ...options,
        });
        if (!response.ok) {
          throw new Error(path + " failed with " + response.status);
        }
        return response.json();
      }

      function setRows(selector, rows) {
        const list = document.querySelector(selector);
        list.innerHTML = rows.map((row) => '<li class="row">' + row + '</li>').join("");
      }

      let loadGeneration = 0;
      let activeLoad = null;
      async function load() {
        const current = ++loadGeneration;
        activeLoad?.abort();
        activeLoad = new AbortController();
        const { signal } = activeLoad;
        statusEl.textContent = "Loading...";
        document.querySelector("#shortest").textContent = "Loading route…";
        document.querySelector("#safest").textContent = "Loading route…";
        const [packs, summary, hazards, risk, routeResult] = await Promise.all([
          getJson("/data-packs", { signal }),
          getJson("/freight/summary", { signal }),
          getJson("/hazards", { signal }),
          getJson("/risk/prediction", { signal }),
          getJson("/routes/compare", {
            signal,
            method: "POST",
            headers: { Accept: "application/json", "Content-Type": "application/json" },
            body: JSON.stringify(${jsonForHtml(routeRequest)}),
          }).then(validateRouteComparisonResponse).then(
            (value) => ({ value }),
            (error) => ({ error }),
          ),
        ]);
        if (current !== loadGeneration) return;

        document.querySelector("#tonnage").textContent = formatNumber.format(summary.total_tonnage);
        document.querySelector("#value").textContent = formatCurrency.format(summary.total_value_usd);
        document.querySelector("#flows").textContent = formatNumber.format(summary.flow_count);

        const riskPercent = Math.round(risk.probability * 100);
        document.querySelector("#risk").textContent = riskPercent + "%";
        document.querySelector("#risk-meta").textContent = risk.entity_type + " #" + risk.entity_id;
        document.querySelector("#risk-fill").style.width = riskPercent + "%";

        setRows("#packs", packs.map((pack) =>
          '<span>' + pack.name + '</span><span class="tag">' + pack.status + '</span>'
        ));
        setRows("#commodities", summary.top_commodities.map((item) =>
          '<span>' + item.name + '</span><span>' + formatNumber.format(item.tonnage) + ' t</span>'
        ));
        setRows("#hazards", hazards.map((hazard) =>
          '<span>' + hazard.type + '</span><span class="tag">' + (hazard.severity === null ? 'Unknown' : Math.round(hazard.severity * 100) + '%') + ' severity</span>'
        ));

        if (routeResult.error) {
          document.querySelector("#shortest").textContent = "Route unavailable: " + routeResult.error.message;
          document.querySelector("#safest").textContent = "Route unavailable: " + routeResult.error.message;
          statusEl.textContent = "API online · routing unavailable";
          return;
        }
        const routes = routeResult.value;
        document.querySelector("#shortest").textContent =
          formatNumber.format(routes.shortest.distance_m) + " m, risk " + Math.round(routes.shortest.weighted_risk * 100) + "%";
        document.querySelector("#safest").textContent = routes.safest.status === "unavailable"
          ? routes.safest.reason
          : formatNumber.format(routes.safest.distance_m) + " m, risk " + Math.round(routes.safest.weighted_risk * 100) + "%";

        statusEl.textContent = "API online";
      }

      function reportLoadError(error) {
        if (error.name === "AbortError") return;
        statusEl.textContent = "API error";
        console.error(error);
      }

      document.querySelector("#reload").addEventListener("click", () => {
        load().catch(reportLoadError);
      });

      load().catch(reportLoadError);
    </script>
  </body>
</html>
`,
  "utf8",
);

await copyFile(
  resolve(root, "src/features/routing/route-planner.js"),
  resolve(root, "dist/route-planner.js"),
);

console.log("frontend demo build ok");

// Week 8 participant 2: a draft-only workspace, not a scenario backend.
await copyFile(resolve(root, "src/features/scenarios/scenarios.html"), resolve(root, "dist/scenarios.html"));
await copyFile(resolve(root, "src/features/scenario-simulator/simulator.html"), resolve(root, "dist/scenario-simulator.html"));
await copyFile(resolve(root, "src/features/scenario-simulator/simulator.js"), resolve(root, "dist/scenario-simulator.js"));
await copyFile(resolve(root, "src/features/scenario-simulator/simulator-core.js"), resolve(root, "dist/scenario-simulator-core.js"));
await writeFile(resolve(root, "dist/scenarios.js"), (await readFile(
  resolve(root, "src/features/scenarios/scenarios.js"), "utf8",
)).replace("../routing/route-planner.js", "./route-planner.js"));
await writeFile(resolve(root, "dist/scenarios-config.json"), JSON.stringify({ request: routeRequest }, null, 2) + "\n");

// W11 full routing UI; keep the draft/participant-1 preview as a separate view.
await copyFile(resolve(root, "src/features/scenarios/workspace.html"), resolve(root, "dist/scenario-workspace.html"));
for (const script of ["scenario-workspace.js", "scenario-workspace-page.js"]) {
  await writeFile(resolve(root, "dist", script), (await readFile(
    resolve(root, "src/features/scenarios", script), "utf8"
  )).replaceAll("../routing/route-planner.js", "./route-planner.js")
    .replaceAll("../map/road-map.js", "./road-map.js")
    .replaceAll("../map/map-route-config.js", "./map-route-config.js"));
}
await writeFile(resolve(root, "dist/scenario-workspace-config.json"), JSON.stringify({apiUrl, request: routeRequest}));

for (const [source, target] of [
  ["src/features/freight/analytics.html", "analytics.html"],
  ["src/features/freight/analytics.js", "analytics.js"],
  ["../contracts/examples/freight-flows-preview.json", "freight-flows-preview.json"],
  ["src/features/map/map.html", "map.html"],
  ["src/features/exposure/exposure.html", "exposure.html"],
  ["src/features/impacts/impacts.html", "impacts.html"],
  ["src/features/impacts/impacts.js", "impacts.js"],
  ["src/features/map/map-page.js", "map-page.js"],
  ["src/features/map/road-map.js", "road-map.js"],
  ["src/features/hazards/hazard-map.js", "hazard-map.js"],
  ["../contracts/examples/hazards-preview.json", "hazards-preview.json"],
  ["../contracts/examples/hazard-detail-preview.json", "hazard-detail-preview.json"],
  ["../data/sample/dev-mini/freight_zones.geojson", "freight-zones.geojson"],
  ["../contracts/examples/roads-preview.json", "roads-preview.json"],
  ["../contracts/examples/route-comparison.json", "route-comparison.json"],
  ["node_modules/maplibre-gl/dist/maplibre-gl.mjs", "maplibre-gl.mjs"],
  ["node_modules/maplibre-gl/dist/maplibre-gl-shared.mjs", "maplibre-gl-shared.mjs"],
  ["node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", "maplibre-gl-worker.mjs"],
  ["node_modules/maplibre-gl/dist/maplibre-gl.css", "maplibre-gl.css"],
  ["node_modules/maplibre-gl/LICENSE.txt", "maplibre-LICENSE.txt"],
]) {
  await copyFile(resolve(root, source), resolve(root, "dist", target));
}

// A small, checksummed OSM fixture supplies local road geometry. The full graph
// figures come from its published control-route manifest, not invented map data.
const euFixture = JSON.parse(await readFile(resolve(root, "../data/sample/eu-osm-offline/expected-route.json"), "utf8"));
const euControl = JSON.parse(await readFile(resolve(root, "../data/packs/eu-nl-de-be-2024/routing/control-routes.json"), "utf8"));
const euRoadCsv = await readFile(resolve(root, "../data/sample/eu-osm-offline/road_edges.csv"), "utf8");
const euRoadFeatures = euRoadCsv.trim().split(/\r?\n/).slice(1).map(line => {
  const quote = line.indexOf(',"');
  if (quote < 0 || !line.endsWith('"')) throw new Error("Invalid EU fixture road CSV");
  const [edgeId, fromNode, toNode, distance, , osmWay, roadClass] = line.slice(0, quote).split(",");
  return {type: "Feature", properties: {edge_id: edgeId, from_node: fromNode,
    to_node: toNode, distance_m: Number(distance), osm_way_id: osmWay, road_class: roadClass},
  geometry: {type: "LineString", coordinates: JSON.parse(line.slice(quote + 2, -1))}};
});
const euById = new Map(euRoadFeatures.map(feature => [feature.properties.edge_id, feature]));
const euRouteFeatures = euFixture.edge_ids.map(id => {
  const feature = euById.get(id);
  if (!feature) throw new Error(`Missing EU route edge ${id}`);
  return feature;
});
const euDistance = euRouteFeatures.reduce((sum, feature) => sum + feature.properties.distance_m, 0);
if (Math.abs(euDistance - euFixture.distance_m) > 0.01) throw new Error("EU fixture route distance mismatch");
await writeFile(resolve(root, "dist/eu-map-data.json"), JSON.stringify({
  control: euControl, fixture: euFixture,
  roads: {type: "FeatureCollection", features: euRoadFeatures},
  route: {type: "FeatureCollection", features: euRouteFeatures},
}));
await copyFile(resolve(root, "src/features/eu-map/eu-map.html"), resolve(root, "dist/eu-map.html"));
await copyFile(resolve(root, "src/features/eu-map/eu-map.js"), resolve(root, "dist/eu-map.js"));

const mapMode = process.env.VITE_MAP_MODE ?? "api";
if (!["preview", "api"].includes(mapMode)) throw new Error("VITE_MAP_MODE must be preview or api");
const mapConfig = { apiUrl, mode: mapMode, routeContext: mapMode === "preview"
  ? buildRouteRequest("zone-west", "zone-east").risk_context
  : routeRequest.risk_context };
if (mapMode === "api") {
  Object.assign(mapConfig, {
    hazardsUrl: process.env.VITE_MAP_HAZARDS_URL ?? `${apiUrl}/hazards`,
    hazardDetailUrl: process.env.VITE_MAP_HAZARD_DETAIL_URL ?? `${apiUrl}/hazards/{id}`,
    roadsUrl: process.env.VITE_MAP_ROADS_URL
      ?? `${apiUrl}/roads?data_pack=${encodeURIComponent(routeRequest.data_pack)}`,
    routeUrl: process.env.VITE_MAP_ROUTE_URL ?? `${apiUrl}/routes/compare`,
    request: routeRequest,
  });
}
await writeFile(resolve(root, "dist/map-config.json"), JSON.stringify(mapConfig, null, 2) + "\n");
await writeFile(resolve(root, "dist/road-map.js"), (await readFile(
  resolve(root, "src/features/map/road-map.js"), "utf8",
)).replace("../routing/route-planner.js", "./route-planner.js"));
await writeFile(resolve(root, "dist/map-route-config.js"), (await readFile(
  resolve(root, "src/features/map/map-route-config.js"), "utf8",
)).replace("../routing/route-planner.js", "./route-planner.js"));
await copyFile(resolve(root, "../contracts/examples/route-presets.json"), resolve(root, "dist/route-presets.json"));

await writeFile(resolve(root, "dist/impacts-config.json"), JSON.stringify({url: process.env.VITE_IMPACTS_URL ?? `${apiUrl}/impacts`}));

await writeFile(resolve(root, "dist/exposure-config.json"), JSON.stringify({apiUrl}));

await writeFile(resolve(root, "dist/exposure.js"), (await readFile(resolve(root, "src/features/exposure/exposure.js"), "utf8")).replace("../impacts/impacts.js", "./impacts.js"));

const frontendBuildTime = new Date().toISOString();
const stampBuild = html => html.replaceAll("__FRONTEND_BUILD_TIME__", frontendBuildTime);
const mvpHtml = stampBuild(await readFile(resolve(root, "src/features/mvp/mvp.html"), "utf8"));
await writeFile(resolve(root, "dist/mvp.html"), mvpHtml);
await writeFile(resolve(root, "dist/mvp.js"), (await readFile(resolve(root, "src/features/mvp/mvp.js"), "utf8"))
  .replace("../exposure/exposure.js", "./exposure.js").replace("../hazards/hazard-map.js", "./hazard-map.js").replace("../map/road-map.js", "./road-map.js"));
await writeFile(resolve(root, "dist/mvp-config.json"), JSON.stringify({apiUrl}));

await writeFile(resolve(root, "dist/index.html"), mvpHtml);

await copyFile(resolve(root, "src/features/data-packs/data-packs.html"), resolve(root, "dist/data-packs.html"));
await writeFile(resolve(root, "dist/data-packs.js"), (await readFile(resolve(root, "src/features/data-packs/data-packs.js"), "utf8")).replace("../map/road-map.js", "./road-map.js"));
await writeFile(resolve(root, "dist/data-packs-config.json"), JSON.stringify({apiUrl}));

for (const extension of ["html", "js"]) {
  const source = resolve(root, `src/features/international/international.${extension}`);
  const target = resolve(root, `dist/international.${extension}`);
  if (extension === "html") await writeFile(target, stampBuild(await readFile(source, "utf8")));
  else await copyFile(source, target);
}
await writeFile(resolve(root, "dist/international-config.json"), JSON.stringify({apiUrl}));

await writeFile(resolve(root, "dist/scenario-overlay.js"), (await readFile(
  resolve(root, "src/features/scenarios/scenario-overlay.js"), "utf8"
)).replace("../map/road-map.js", "./road-map.js"));
