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
