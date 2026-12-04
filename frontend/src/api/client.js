export class ApiError extends Error {
  constructor(response, payload) {
    super(payload?.error?.message ?? `Request failed with status ${response.status}`);
    this.name = "ApiError";
    this.status = response.status;
    this.requestId = response.headers.get("X-Request-ID") ?? payload?.error?.request_id ?? null;
    this.resultId = response.headers.get("X-Scenario-Result-ID");
    this.retryAfter = response.headers.get("Retry-After");
    this.details = payload?.error?.details ?? {};
  }
}

export async function requestJson(path, options = {}) {
  const headers = new Headers(options.headers);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  const response = await fetch(path, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let payload;
    try { payload = await response.json(); } catch { payload = null; }
    throw new ApiError(response, payload);
  }

  return response.json();
}

