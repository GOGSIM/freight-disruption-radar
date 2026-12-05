import {canRequestRouting} from "./contracts.js";
import {demoExample, demoNodes} from "../../features/shared-map/demo-nodes.js";

const matchesDemo = state => state.pack === demoNodes.data_pack
  && state.capabilities?.graph?.graph_version === demoNodes.graph_version;

export function supportedDemoExample(state) {
  if (!matchesDemo(state) || state.capabilityStatus !== "ready" || !canRequestRouting(state.capabilities)) return null;
  const coordinates = state.capabilities.endpoint_policy?.status === "active";
  return {
    note: coordinates ? "Пример использует координаты учебных узлов. Привязка проверяется перед расчётом."
      : "Привязка координат не включена. Пример использует учебные узлы 1 → 6.",
    endpoints: demoExample.map(feature => {
      const [lon, lat] = feature.geometry.coordinates;
      return coordinates ? {mode:"coordinates",text:"",lat:String(lat),lon:String(lon)}
        : {mode:"id",text:feature.properties.node_id,lat:"",lon:""};
    }),
  };
}

export function fillDemoExample(controller) {
  const example = supportedDemoExample(controller.store.get());
  if (!example) throw Error("Учебный пример доступен после загрузки исходного графа Демо.");
  for (const [index, side] of ["origin", "destination"].entries()) controller.updateEndpoint(side, example.endpoints[index]);
}

export function demoIdPoint(state, endpoint) {
  if (!matchesDemo(state) || endpoint.mode !== "id") return null;
  const node = demoNodes.features.find(feature => feature.properties.node_id === endpoint.text.trim());
  if (!node) return null;
  const [lon, lat] = node.geometry.coordinates;
  return {lat,lon};
}
