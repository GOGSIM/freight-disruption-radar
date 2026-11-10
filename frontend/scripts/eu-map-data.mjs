import {readFile} from "node:fs/promises";

// Build and tests use the same source data without relying on shared dist files.
export async function loadEuMapData() {
  const fixture = JSON.parse(await readFile(new URL("../../data/sample/eu-osm-offline/expected-route.json", import.meta.url), "utf8"));
  const control = JSON.parse(await readFile(new URL("../../data/packs/eu-nl-de-be-2024/routing/control-routes.json", import.meta.url), "utf8"));
  const roadCsv = await readFile(new URL("../../data/sample/eu-osm-offline/road_edges.csv", import.meta.url), "utf8");
  const roadFeatures = roadCsv.trim().split(/\r?\n/).slice(1).map(line => {
    const quote = line.indexOf(',"');
    if (quote < 0 || !line.endsWith('"')) throw new Error("Invalid EU fixture road CSV");
    const [edgeId, fromNode, toNode, distance, , osmWay, roadClass] = line.slice(0, quote).split(",");
    return {type: "Feature", properties: {edge_id: edgeId, from_node: fromNode,
      to_node: toNode, distance_m: Number(distance), osm_way_id: osmWay, road_class: roadClass},
    geometry: {type: "LineString", coordinates: JSON.parse(line.slice(quote + 2, -1))}};
  });
  const byId = new Map(roadFeatures.map(feature => [feature.properties.edge_id, feature]));
  const routeFeatures = fixture.edge_ids.map(id => {
    const feature = byId.get(id);
    if (!feature) throw new Error(`Missing EU route edge ${id}`);
    return feature;
  });
  const distance = routeFeatures.reduce((sum, feature) => sum + feature.properties.distance_m, 0);
  if (Math.abs(distance - fixture.distance_m) > 0.01) throw new Error("EU fixture route distance mismatch");
  return {control, fixture,
    roads: {type: "FeatureCollection", features: roadFeatures},
    route: {type: "FeatureCollection", features: routeFeatures}};
}
