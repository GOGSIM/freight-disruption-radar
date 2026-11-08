import { validateRouteRequest } from "../routing/route-planner.js";

export function requestForPack(packId, config, presets = {}) {
  if (packId === config.request.data_pack) return structuredClone(config.request);
  const preset = presets[packId];
  if (!preset) throw new Error("Enter origin and destination node IDs for this graph.");
  return validateRouteRequest({data_pack: packId, ...preset});
}

export function configForRequest(config, request) {
  validateRouteRequest(request);
  if (config.mode !== "api") throw new Error("Graph selection requires API mode.");
  if (!config.apiUrl) throw new Error("API URL is unavailable.");
  return {...config, request, routeContext: request.risk_context ?? null,
    roadsUrl: `${config.apiUrl.replace(/\/$/, "")}/roads?${new URLSearchParams({data_pack: request.data_pack})}`};
}

export function overlaysAvailable(config) {
  // Existing overlay endpoints have no pack identity/filter. Never mix them with EU roads.
  return config.mode === "preview" || config.request?.data_pack === "dev-mini";
}

export function endpointInput(request, side) {
  return request[`${side}_node_id`] ?? (request[side]
    ? `${request[side].lat}, ${request[side].lon}` : "");
}

export function requestForInputs(packId, origin, destination) {
  const endpoint = (side, raw) => {
    const text = raw.trim();
    if (!text.includes(",")) return {[`${side}_node_id`]: text};
    const parts = text.split(",");
    if (parts.length !== 2 || parts.some(p => !p.trim() || !Number.isFinite(Number(p)))) {
      throw new Error("Enter a node ID or latitude, longitude.");
    }
    return {[side]: {lat: Number(parts[0]), lon: Number(parts[1])}};
  };
  return validateRouteRequest({data_pack: packId,
    ...endpoint("origin", origin), ...endpoint("destination", destination)});
}
