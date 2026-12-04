import { validateRouteRequest } from "../../features/routing/route-planner.js";

export const PACKS = Object.freeze({
  "dev-mini": {label: "Демо", synthetic: true},
  "osm-houston-downtown": {label: "Хьюстон", synthetic: false},
  "eu-nl-de-be-2024": {label: "Европа", synthetic: false},
});
export const VIEWS = Object.freeze(["route", "scenarios", "analytics"]);
export const canRequestRouting = capabilities => Boolean(capabilities?.graph)
  && ["ready", "unknown"].includes(capabilities.capabilities.routing.state);
export const isUuid = value => typeof value === "string" && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value);
export const isId = value => typeof value === "string" && value.length <= 20
  && /^(?:0|[1-9]\d*|-[1-9]\d*)$/.test(value) && BigInt(value) >= -(2n ** 63n) && BigInt(value) < 2n ** 63n;
export const positiveId = value => isId(value) && BigInt(value) > 0n;
const nonblank = value => typeof value === "string" && value.trim().length > 0;

export function coordinate(value) {
  if (!value || typeof value.lat !== "number" || typeof value.lon !== "number"
      || !Number.isFinite(value.lat) || !Number.isFinite(value.lon)
      || Math.abs(value.lat) > 90 || Math.abs(value.lon) > 180) throw Error("Введите широту от −90 до 90 и долготу от −180 до 180.");
  return {lat: value.lat, lon: value.lon};
}

export function validateCapabilities(value, pack) {
  if (value?.id !== pack || !Object.hasOwn(PACKS, pack) || typeof value.ready !== "boolean") throw Error("Capabilities относятся к другой территории.");
  if (value.graph !== null && (!nonblank(value.graph?.graph_version) || !positiveId(value.graph?.network_release_id))) throw Error("API не подтвердил идентичность графа.");
  const checks = ["routing", "analytics", "ml", "geocoding"].map(k => value.capabilities?.[k]);
  checks.push(...["read", "write", "blocking", "manual_risk"].map(k => value.capabilities?.scenarios?.[k]));
  for (const item of checks) {
    if (!["ready", "unknown", "unsupported", "unavailable"].includes(item?.state) || !Array.isArray(item.reasons)
        || item.reasons.some(r => !nonblank(r.code) || !nonblank(r.message))
        || (item.state === "ready") !== (item.reasons.length === 0)) throw Error("Некорректное описание доступности функции.");
  }
  if (value.ready !== (value.capabilities.routing.state === "ready") || (value.ready && value.graph === null)) throw Error("Готовность графа противоречит routing capability.");
  if (value.coverage !== null) {
    const b = value.coverage?.bbox;
    if (!Array.isArray(b) || b.length !== 4 || !b.every(Number.isFinite) || b[0] > b[2] || b[1] > b[3]
        || Math.abs(b[0]) > 180 || Math.abs(b[2]) > 180 || Math.abs(b[1]) > 90 || Math.abs(b[3]) > 90
        || !["synthetic", "extract", "major-road-corridor"].includes(value.coverage.kind)
        || value.coverage.synthetic !== PACKS[pack].synthetic) throw Error("Некорректная граница территории.");
  }
  const policy = value.endpoint_policy;
  if (policy !== null && (!nonblank(policy?.version) || !Number.isFinite(policy.max_snap_distance_m)
      || policy.max_snap_distance_m <= 0 || !["draft", "active"].includes(policy.status)
      || !["node", "arrival-state-set"].includes(policy.destination_mode))) throw Error("Некорректная policy привязки.");
  return value;
}

export function validateSearch(value, pack) {
  if (value?.data_pack !== pack || !nonblank(value.query) || !["photon", "demo-catalog"].includes(value.provider)
      || !Array.isArray(value.candidates) || value.candidates.length > 5) throw Error("Некорректный ответ поиска адресов.");
  const ids = new Set();
  for (const c of value.candidates) {
    coordinate(c);
    if (!nonblank(c.id) || ids.has(c.id) || !nonblank(c.label) || !nonblank(c.source?.attribution)
        || !["photon", "demo-catalog"].includes(c.source?.provider) || typeof c.synthetic !== "boolean"
        || !["inside", "outside", "unknown"].includes(c.coverage)) throw Error("Некорректный кандидат адреса.");
    if (c.synthetic !== PACKS[pack].synthetic) throw Error("Источник адреса не соответствует территории.");
    ids.add(c.id);
  }
  return value;
}

export function identityHeaders(capabilities, coordinates = true) {
  if (!capabilities?.graph) throw Error("Сначала дождитесь готовности графа.");
  const h = {"If-Routing-Graph-Version": capabilities.graph.graph_version,
    "If-Routing-Network-Release": capabilities.graph.network_release_id};
  if (coordinates) {
    if (!capabilities.endpoint_policy) throw Error("Привязка координат не настроена. Доступен диагностический ввод ID узлов.");
    h["If-Endpoint-Policy-Version"] = capabilities.endpoint_policy.version;
  }
  return h;
}

export function endpointValue(endpoint, side) {
  if (endpoint.mode === "id") {
    if (!isId(endpoint.text.trim())) throw Error(`Точка ${side}: нужен канонический строковый signed int64 ID.`);
    return {[`${side === "A" ? "origin" : "destination"}_node_id`]: endpoint.text.trim()};
  }
  if (endpoint.mode === "address") {
    if (!endpoint.selected) throw Error(`Точка ${side}: найдите адрес и явно выберите вариант.`);
    return coordinate(endpoint.selected);
  }
  if (endpoint.mode !== "coordinates" || endpoint.lat.trim() === "" || endpoint.lon.trim() === "") throw Error(`Точка ${side}: заполните координаты.`);
  return coordinate({lat: Number(endpoint.lat), lon: Number(endpoint.lon)});
}

export function routeRequest(state) {
  const a = endpointValue(state.endpoints.origin, "A"), b = endpointValue(state.endpoints.destination, "Б");
  if (Boolean(a.origin_node_id !== undefined) !== Boolean(b.destination_node_id !== undefined)) throw Error("Диагностические ID задаются для обеих точек; адреса можно сочетать с координатами.");
  const request = {data_pack: state.pack,
    ...(a.origin_node_id !== undefined ? a : {origin: a}),
    ...(b.destination_node_id !== undefined ? b : {destination: b})};
  if (state.useRisk) {
    if (state.pack !== "dev-mini") throw Error("ML доступен только для проверенного учебного контекста Демо.");
    if (String(state.lambda).trim() === "" || !Number.isFinite(Number(state.lambda)) || Number(state.lambda) < 0) throw Error("Введите конечное неотрицательное λ.");
    request.risk_context = {...state.riskContext, risk_lambda: Number(state.lambda)};
  }
  return validateRouteRequest(request);
}

export function validateResolution(value, request, capabilities, allowRejected = false) {
  if (value?.data_pack !== request.data_pack || value.graph_version !== capabilities.graph.graph_version
      || value.network_release_id !== capabilities.graph.network_release_id
      || value.endpoint_policy_version !== capabilities.endpoint_policy.version || typeof value.valid !== "boolean") throw Error("Идентичность проверки координат изменилась. Повторите загрузку территории.");
  for (const side of ["origin", "destination"]) {
    const e = value[side], input = coordinate(e?.input);
    if (input.lat !== request[side].lat || input.lon !== request[side].lon || typeof e.valid !== "boolean"
        || !Array.isArray(e.node_ids) || e.node_ids.some(id => !isId(id))
        || !["node", "neutral-origin", "arrival-state-set"].includes(e.mode)) throw Error("API вернул другую точку привязки.");
    if (e.valid && (!e.node_ids.length || !isId(e.physical_node_id) || !Number.isFinite(e.snap_distance_m)
        || e.snap_distance_m < 0 || e.snap_distance_m > capabilities.endpoint_policy.max_snap_distance_m
        || e.max_snap_distance_m !== capabilities.endpoint_policy.max_snap_distance_m || e.reason !== null)) throw Error("Некорректная привязка к сети.");
    if (e.valid) coordinate(e.snapped);
  }
  if (value.valid !== (value.origin.valid && value.destination.valid)) throw Error("Статус проверки координат противоречив.");
  if (!allowRejected && !value.valid) throw Error("Одна из точек не подходит для выбранной дорожной сети.");
  return value;
}
