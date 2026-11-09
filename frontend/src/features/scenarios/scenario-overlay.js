import { validateRoads } from "../map/road-map.js";

export function overlayCollection(roads, overlay) {
  validateRoads(roads);
  if (overlay?.graph_version !== roads.graph_version || !Array.isArray(overlay.overrides)) {
    throw new Error("Overlay graph does not match roads");
  }
  const edges = new Map(roads.features.map((f) => [f.properties.edge_id, f]));
  const seen = new Set();
  const features = overlay.overrides.map((entry) => {
    if (!entry || !edges.has(entry.edge_id) || seen.has(entry.edge_id)) throw new Error("Unknown or duplicate edge");
    seen.add(entry.edge_id);
    if (typeof entry.blocked !== "boolean" || !(entry.risk_override === null
        || (Number.isFinite(entry.risk_override) && entry.risk_override >= 0 && entry.risk_override <= 1))) {
      throw new Error("Risk must be null or a number from 0 to 1; blocked must be boolean");
    }
    if (!entry.blocked && entry.risk_override === null) throw new Error("Remove unchanged overrides");
    const feature = structuredClone(edges.get(entry.edge_id));
    feature.properties = { ...feature.properties, ...entry };
    return feature;
  });
  return { type: "FeatureCollection", features };
}

export async function mountOverlay(root, fetcher = fetch) {
  const field = (id) => root.querySelector(`#${id}`);
  const status = field("overlay-status"), svg = field("overlay-map");
  const select = field("overlay-edge"), risk = field("overlay-risk"), blocked = field("overlay-blocked");
  const apply = field("overlay-apply"), reset = field("overlay-reset");
  try {
    const response = await fetcher("./roads-preview.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`Roads unavailable (${response.status})`);
    const roads = structuredClone(validateRoads(await response.json()));
    if (!roads.features.length) { status.textContent = "No roads in this snapshot."; return; }
    const overrides = new Map();
    const doc = svg.ownerDocument;
    const points = roads.features.flatMap((f) => f.geometry.coordinates);
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
    const minX = Math.min(...xs), minY = Math.min(...ys);
    const dx = Math.max(...xs) - minX || .001, dy = Math.max(...ys) - minY || .001;
    const scale = Math.min(720 / dx, 320 / dy);
    const project = ([x, y]) => `${40 + (720 - dx * scale) / 2 + (x - minX) * scale},${360 - (320 - dy * scale) / 2 - (y - minY) * scale}`;
    function draw() {
      const overlay = { graph_version: roads.graph_version, overrides: [...overrides.values()] };
      const changed = overlayCollection(roads, overlay);
      svg.replaceChildren();
      for (const [features, isOverlay] of [[roads.features, false], [changed.features, true]]) {
        for (const feature of features) {
          const line = doc.createElementNS("http://www.w3.org/2000/svg", "polyline");
          line.setAttribute("points", feature.geometry.coordinates.map(project).join(" "));
          line.setAttribute("fill", "none");
          line.setAttribute("stroke", isOverlay ? (feature.properties.blocked ? "#ff807b" : "#f3c47e") : "#789ba9");
          line.setAttribute("stroke-width", isOverlay ? "6" : "3");
          if (feature.properties.blocked) line.setAttribute("stroke-dasharray", "10 6");
          const title = doc.createElementNS("http://www.w3.org/2000/svg", "title");
          title.textContent = `Directed edge ${feature.properties.edge_id}`;
          line.append(title);
          line.addEventListener("click", () => { select.value = feature.properties.edge_id; selection(); });
          svg.append(line);
        }
      }
      field("overlay-json").textContent = JSON.stringify(overlay, null, 2);
      status.textContent = `${roads.graph_version} · ${overrides.size} changed directed edges. Preview only; no route calculated.`;
    }
    function selection() {
      const entry = overrides.get(select.value);
      blocked.checked = entry?.blocked ?? false;
      risk.value = entry?.risk_override == null ? "" : String(entry.risk_override);
    }
    select.replaceChildren();
    for (const feature of roads.features) {
      const option = doc.createElement("option");
      option.value = feature.properties.edge_id; option.textContent = `Edge ${option.value}`;
      select.append(option);
    }
    select.addEventListener("change", selection);
    apply.addEventListener("click", () => {
      try {
        const entry = { edge_id: select.value, blocked: blocked.checked,
          risk_override: risk.value.trim() === "" ? null : Number(risk.value) };
        if (!entry.blocked && entry.risk_override === null) overrides.delete(entry.edge_id);
        else {
          overlayCollection(roads, { graph_version: roads.graph_version, overrides: [entry] });
          overrides.set(entry.edge_id, entry);
        }
        draw();
      } catch (error) { status.textContent = error.message; }
    });
    reset.addEventListener("click", () => { overrides.clear(); selection(); draw(); });
    for (const element of [select, risk, blocked, apply, reset]) element.disabled = false;
    draw();
  } catch (error) { status.textContent = `${error.message}. Reload the page to retry.`; }
}
if (typeof document !== "undefined" && document.querySelector("#overlay-map")) mountOverlay(document);
