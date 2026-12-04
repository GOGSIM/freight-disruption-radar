export const DEFAULT_API_BASE = "/api/v1";

export function normalizeApiBase(value) {
  const invalid = () => new Error("Invalid API base: use /api/v1 or an absolute HTTP(S) API URL.");
  if (typeof value !== "string" || /[\u0000-\u001f\u007f\\?#]/.test(value)) throw invalid();
  const text = value.trim().replace(/\/+$/, "");
  if (text === DEFAULT_API_BASE) return text;
  if (!/^https?:\/\//i.test(text)) throw invalid();
  let url;
  try { url = new URL(text); } catch { throw invalid(); }
  if (url.username || url.password || !url.hostname || url.search || url.hash
      || !url.pathname.endsWith(DEFAULT_API_BASE) || url.pathname.includes("//")
      || url.pathname.split(DEFAULT_API_BASE).length !== 2) throw invalid();
  return url.origin + url.pathname;
}

export function joinApiUrl(base, path) {
  const api = normalizeApiBase(base);
  if (typeof path !== "string" || !path.startsWith("/") || path.startsWith("//")
      || /[\u0000-\u001f\u007f\\#]/.test(path)
      || /^\/api\/v1(?:[/?]|$)/.test(path) || path.split("?", 1)[0].includes("//")) {
    throw new Error("Invalid API request path: provide one path without the API prefix.");
  }
  return api + path;
}
