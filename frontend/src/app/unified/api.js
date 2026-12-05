import {isUuid, identityHeaders, validateCapabilities, validateSearch, validateResolution} from "./contracts.js";
import {validateRoadLayer} from "../../features/shared-map/road-layer.js";
import {normalizeApiBase} from "../../api/api-base.js";
import {readRoadResponse} from "./road-reader.js";

const roadIndexes = new WeakMap();
const roadTimings = new WeakMap();
export const getRoadIndex = data => roadIndexes.get(data) ?? new Map();
export const getRoadTimings = data => roadTimings.get(data) ?? null;
async function indexRoads(data, signal, progress) {
  const index = new Map();
  let sliceStart=performance.now();
  for (let start=0; start<data.features.length; start+=2048) {
    if (signal?.aborted) throw Error("Загрузка графа отменена.");
    const end = Math.min(start+2048,data.features.length);
    for (let i=start;i<end;i++) index.set(data.features[i].properties.edge_id,data.features[i]);
    progress?.({phase:"index",completed:end,total:data.features.length});
    if (end<data.features.length && performance.now()-sliceStart>=8) {
      await (globalThis.scheduler?.yield?.() ?? new Promise(resolve=>setTimeout(resolve,0)));
      sliceStart=performance.now();
    }
  }
  if (signal?.aborted) throw Error("Загрузка графа отменена.");
  roadIndexes.set(data,index);
}

export class ApiError extends Error {
  constructor(message, status, details = null, resultId = null, retryAfter = null, code = null) {
    super(message); Object.assign(this, {status, details, resultId, retryAfter, code});
  }
}

export function apiBase(value, origin) {
  if (typeof value !== "string" || /[\u0000-\u001f\u007f\\?#]/.test(value)) throw Error("Неверный адрес API.");
  const raw = normalizeApiBase(value);
  if (raw !== "/api/v1" && !/^https?:\/\//i.test(raw)) throw Error("Нужен /api/v1 или явный HTTP(S) URL API.");
  let url;
  try {url = new URL(raw, origin);} catch {throw Error("Для запуска нужен HTTP-сервер; file preview не обращается в облако.");}
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password || !url.pathname.endsWith("/api/v1")
      || url.pathname.includes("//") || url.pathname.split("/api/v1").length !== 2) throw Error("Неверный адрес API.");
  return url.href.replace(/\/$/, "");
}

export function createApi({base, origin, fetcher = fetch, geocodingLanguage = "en", roadWorkerFactory}) {
  if (!["en", "ru", "de", "nl", "fr"].includes(geocodingLanguage)) throw Error("Неподдерживаемый язык поиска адресов.");
  const url = apiBase(base, origin), roads = new Map(), loadingRoads = new Map();
  async function response(path, {body, signal, headers = {}} = {}) {
    if (!path.startsWith("/") || path.startsWith("//")) throw Error("Неверный путь API.");
    const requestHeaders = new Headers(headers); requestHeaders.set("Accept", "application/json");
    if (body !== undefined) requestHeaders.set("Content-Type", "application/json");
    return fetcher(url + path, {method: body === undefined ? "GET" : "POST", cache: "no-store", signal,
      headers: requestHeaders,
      ...(body === undefined ? {} : {body: JSON.stringify(body)})});
  }
  async function json(path, options, timings, reader) {
    const requestStart = performance.now();
    const r = await (reader ? reader() : response(path, options));
    if (timings) timings.headersMs = r.roadTimings?.headersMs ?? performance.now() - requestStart;
    let data;
    const bodyStart = performance.now();
    try {data = await r.json();} catch {throw new ApiError(`API вернул некорректный ответ (HTTP ${r.status}).`, r.status);}
    if (timings) Object.assign(timings,{bodyDecodeParseMs:performance.now()-bodyStart},r.roadTimings??{});
    const resultId = r.headers?.get("X-Scenario-Result-ID") ?? null;
    if (resultId !== null && !isUuid(resultId)) throw Error("Некорректная идентичность результата API.");
    if (!r.ok) {
      const code = data.error?.details?.reason_code ?? data.error?.code;
      const messages = {endpoint_policy_unavailable: "Привязка координат не настроена для этой территории.",
        geocoder_not_configured: "Поиск адресов выключен. Используйте координаты или выбор на карте.",
        rate_limited: "Поиск временно ограничен. Повторите позже.", geocoder_timeout: "Поиск адресов не ответил вовремя. Можно ввести координаты.",
        provider_rate_limited: "Сервис адресов временно ограничил запросы.", local_rate_limited: "Поиск временно ограничен из-за частых запросов.",
        geocoder_unavailable: "Поиск адресов временно недоступен. Повторите запрос или используйте координаты.",
        geocoder_bad_response: "Сервис адресов вернул некорректный ответ. Используйте координаты или повторите позже.",
        endpoint_rejected: "Одна из точек вне доступной дорожной сети. Проверьте A и Б.",
        graph_identity_mismatch: "Версия графа изменилась. Повторно загрузите территорию.",
        endpoint_policy_identity_mismatch: "Policy привязки изменилась. Повторно загрузите территорию."};
      const detail = data.error?.message ?? (typeof data.detail === "string" ? data.detail : null);
      throw new ApiError(messages[code] ?? messages[data.error?.code] ?? detail ?? `Запрос не выполнен (HTTP ${r.status}).`, r.status, data.error?.details, resultId, r.headers?.get("Retry-After"), code);
    }
    return {data, headers: r.headers};
  }
  return {url, json,
    async capabilities(pack, signal) {return validateCapabilities((await json(`/data-packs/${encodeURIComponent(pack)}/capabilities`, {signal})).data, pack);},
    async search(pack, text, signal) {
      return validateSearch((await json(`/geocoding/search?${new URLSearchParams({data_pack: pack, q: text, lang: geocodingLanguage, limit: "5"})}`, {signal})).data, pack);
    },
    async resolve(request, caps, signal) {
      const body = {data_pack: request.data_pack, graph_version: caps.graph.graph_version,
        network_release_id: caps.graph.network_release_id, endpoint_policy_version: caps.endpoint_policy.version,
        origin: request.origin, destination: request.destination};
      return validateResolution((await json("/route-endpoints/resolve", {body, signal})).data, request, caps);
    },
    invalidateRoads(pack) {
      for (const cache of [roads, loadingRoads]) for (const key of cache.keys()) if (key.startsWith(pack + ":")) cache.delete(key);
    },
    async roads(pack, caps, signal, onProgress) {
      const key = `${pack}:${caps.graph.graph_version}:${caps.graph.network_release_id}`;
      if (roads.has(key)) return roads.get(key);
      const pending = loadingRoads.get(key);
      if (pending && !pending.signal?.aborted) return pending.promise;
      const entry = {signal};
      entry.promise = (async () => {
        try {
          const timings = {};
          const path=`/roads?${new URLSearchParams({data_pack:pack})}`;
          // Injected transports retain their own request/error semantics. Unsupported
          // workers fall back before issuing any HTTP request; failures after start do not.
          const background=pack==="eu-nl-de-be-2024" && (roadWorkerFactory || (fetcher===globalThis.fetch && typeof Worker!=="undefined"));
          const reader=background ? ()=>readRoadResponse(url+path,{signal,onProgress,workerFactory:roadWorkerFactory}).catch(error=>{
            if(error.workerUnavailable&&!signal?.aborted)return response(path,{signal});throw error;
          }) : null;
          const data = (await json(path, {signal}, timings, reader)).data;
          if (loadingRoads.get(key) !== entry || signal?.aborted) throw Error("Загрузка графа отменена.");
          const validationStart = performance.now();
          await validateRoadLayer(data,signal,(completed,total)=>onProgress?.({phase:"validation",completed,total}));
          timings.validationFreezeMs = performance.now() - validationStart;
          if (data.graph_version !== caps.graph.graph_version) throw Error("Дороги относятся к другой версии графа.");
          const indexStart = performance.now();
          await indexRoads(data,signal,onProgress);
          timings.indexMs = performance.now() - indexStart;
          if (loadingRoads.get(key) !== entry || signal?.aborted) throw Error("Загрузка графа отменена.");
          for (const k of roads.keys()) if (k.startsWith(pack + ":")) roads.delete(k);
          roadTimings.set(data,Object.freeze(timings));
          roads.set(key, data); onProgress?.({phase:"ready",completed:data.features.length,total:data.features.length}); return data;
        } finally {if (loadingRoads.get(key) === entry) loadingRoads.delete(key);}
      })();
      loadingRoads.set(key, entry); return entry.promise;
    },
    // Keep the existing immutable Scenario core. The wrapper adds identity checks
    // without changing its request/response contract or narrowing EU arrival states.
    workspaceFetcher(pack, caps, currentRoads) {
      return async (target, options = {}) => {
        const parsed = new URL(target);
        if (parsed.href.startsWith(url + "/roads?") && currentRoads) return {ok: true, status: 200, json: async () => currentRoads, headers: new Headers()};
        const body = options.body ? JSON.parse(options.body) : null;
        const h = /\/routes\/compare(?:-diagnostics)?$/.test(parsed.pathname)
          ? identityHeaders(caps, Boolean(body?.origin || body?.destination)) : {};
        if (!parsed.href.startsWith(url + "/")) throw Error("Scenario client попытался обратиться к другому API.");
        const headers = new Headers(options.headers);
        for (const [key, value] of Object.entries(h)) headers.set(key, value);
        const response = await fetcher(target, {...options, headers});
        if (response.ok && parsed.pathname.endsWith("/routes/compare-diagnostics")) {
          const data = await response.json();
          if (data.context?.data_pack !== pack || data.context.graph_version !== caps.graph.graph_version
              || !Number.isSafeInteger(data.context.network_release_id) || String(data.context.network_release_id) !== caps.graph.network_release_id) throw Error("Diagnostic calculation identity changed; reload the graph.");
          return {ok: true, status: response.status, headers: response.headers, json: async () => data};
        }
        if (response.ok && parsed.pathname.endsWith("/scenarios/resolve-edges")) {
          const data = await response.json();
          if (data.data_pack !== pack || data.graph_version !== caps.graph.graph_version
              || !Number.isSafeInteger(data.network_release_id) || String(data.network_release_id) !== caps.graph.network_release_id) throw Error("Scenario selection identity changed; reload the graph.");
          return {ok: true, status: response.status, headers: response.headers, json: async () => data};
        }
        return response;
      };
    },
  };
}
