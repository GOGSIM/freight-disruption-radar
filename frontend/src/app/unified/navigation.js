import {PACKS, VIEWS, isUuid, routeRequest} from "./contracts.js";
import {validateRouteRequest} from "../../features/routing/route-planner.js";
import {blankEndpoint} from "./state.js";

const legacyViews = {"mvp.html": "analytics", "analytics.html": "analytics", "international.html": "analytics",
  "exposure.html": "analytics", "impacts.html": "analytics", "scenario-workspace.html": "scenarios", "scenarios.html": "scenarios", "scenario-simulator.html": "scenarios"};

export function readLocation(href) {
  const url = new URL(href), q = url.searchParams, page = url.pathname.split("/").pop();
  const pack = q.get("pack") ?? q.get("data_pack") ?? (["eu-map.html", "international.html"].includes(page) ? "eu-nl-de-be-2024" : "dev-mini");
  const view = q.get("view") ?? legacyViews[page] ?? "route";
  if (!Object.hasOwn(PACKS, pack) || !VIEWS.includes(view)) throw Error("Неизвестная территория или режим в ссылке. Выберите их вручную.");
  const result = {pack, view, request: null, scenarioId: q.get("scenario_id"), resultId: q.get("result_id"), analytics: null, about: q.get("about")};
  if (result.about !== null && !["data", "risk"].includes(result.about)) throw Error("Неизвестный раздел сведений в ссылке.");
  for (const key of ["scenarioId", "resultId"]) if (result[key] !== null && !isUuid(result[key])) throw Error("Некорректный UUID в сохранённой ссылке.");
  for (const key of ["scenarioId", "resultId"]) if (result[key]) result[key] = result[key].toLowerCase();
  if (result.resultId && !result.scenarioId) throw Error("Для результата нужен ID сценария.");
  if (q.has("request")) {
    const raw = q.get("request");
    if (raw.length > 12000) throw Error("Слишком длинный запрос в ссылке.");
    result.request = validateRouteRequest(JSON.parse(raw));
    if (q.has("pack") || q.has("data_pack")) {
      if (result.request.data_pack !== pack) throw Error("Территория в запросе и ссылке различается.");
    } else result.pack = result.request.data_pack;
    if (!Object.hasOwn(PACKS, result.pack)) throw Error("Неизвестная территория сохранённого запроса.");
    if (result.request.scenario_id && result.request.scenario_id !== result.scenarioId) throw Error("Сценарий в запросе и ссылке различается.");
    result.request = structuredClone(result.request); delete result.request.scenario_id;
  } else if (q.has("origin") || q.has("destination") || q.has("origin_node_id") || q.has("destination_node_id")) {
    const request = {data_pack: pack};
    for (const side of ["origin", "destination"]) {
      if (q.has(`${side}_node_id`)) request[`${side}_node_id`] = q.get(`${side}_node_id`);
      else {
        const text = q.get(side);
        if (text === null) throw Error("В ссылке не хватает второй точки.");
        if (text.trim().startsWith("{")) request[side] = JSON.parse(text);
        else if (text.includes(",")) {
          const fields = text.split(",");
          if (fields.length !== 2 || fields.some(x => !x.trim())) throw Error("Некорректные координаты в ссылке.");
          request[side] = {lat: Number(fields[0]), lon: Number(fields[1])};
        } else request[`${side}_node_id`] = text;
      }
    }
    result.request = validateRouteRequest(request);
  }
  const keys = ["run_id", "freight_release_id", "assignment_version", "period_start", "period_end"];
  if (keys.some(k => q.has(k))) {
    if (keys.some(k => !q.get(k))) throw Error("Неполная аналитическая выборка в ссылке.");
    result.analytics = Object.fromEntries(keys.map(k => [k, q.get(k)]));
  }
  return result;
}

export function endpointsFromRequest(request) {
  return Object.fromEntries(["origin", "destination"].map(side => [side, request[side]
    ? {...blankEndpoint(), mode: "coordinates", lat: String(request[side].lat), lon: String(request[side].lon)}
    : {...blankEndpoint(), mode: "id", text: request[`${side}_node_id`]}]));
}

export function locationFor(state, href) {
  const url = new URL(href); url.pathname = url.pathname.replace(/[^/]*$/, ""); url.search = ""; url.hash = "";
  url.searchParams.set("pack", state.pack); url.searchParams.set("view", state.view);
  let request = state.route.request ?? state.restoration?.request;
  if (!request) {try {request = routeRequest(state);} catch { /* Incomplete drafts are not executable URL requests. */ }}
  if (request) {const saved = structuredClone(request); delete saved.scenario_id; url.searchParams.set("request", JSON.stringify(saved));}
  const scenarioId = state.scenario.record?.id ?? state.scenario.savedId;
  if (scenarioId) url.searchParams.set("scenario_id", scenarioId);
  if (state.route.resultId && scenarioId) url.searchParams.set("result_id", state.route.resultId);
  for (const [key, value] of Object.entries(state.analytics.selection ?? {})) url.searchParams.set(key, value);
  return url.href;
}
