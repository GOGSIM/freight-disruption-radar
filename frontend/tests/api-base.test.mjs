import test from "node:test";
import assert from "node:assert/strict";
import {DEFAULT_API_BASE, normalizeApiBase, joinApiUrl} from "../src/api/api-base.js";
import {requestJson, ApiError} from "../src/api/client.js";

test("one API base supports relative and explicit dev origins with one prefix", () => {
  assert.equal(DEFAULT_API_BASE, "/api/v1");
  for (const [input, expected] of [
    ["/api/v1", "/api/v1"], [" /api/v1/// ", "/api/v1"],
    ["http://localhost:8000/api/v1/", "http://localhost:8000/api/v1"],
    ["https://example.test/prefix/api/v1//", "https://example.test/prefix/api/v1"],
  ]) {
    assert.equal(normalizeApiBase(input), expected);
    assert.equal(joinApiUrl(input, "/roads?data_pack=dev-mini"), expected + "/roads?data_pack=dev-mini");
  }
  const query = new URLSearchParams({q: "Schifferstraße 30 & + #", data_pack: "eu-nl-de-be-2024"});
  const url = joinApiUrl(DEFAULT_API_BASE, `/geocoding/search?${query}`);
  assert.equal(new URL(url, "http://frontend.test").searchParams.get("q"), "Schifferstraße 30 & + #");
});

test("invalid config fails explicitly without default or cloud fallback", () => {
  for (const input of [undefined, null, "", " ", "./api", "//example.test/api/v1", "/api/v2",
    "ftp://example.test/api/v1", "javascript:invalid", "http:example.test/api/v1",
    "http://example.test", "http://user:secret@example.test/api/v1",
    "http://example.test/api/v1?", "http://example.test/api/v1#fragment",
    "http://example.test/api/v1/api/v1", "http://example.test//api/v1", "/api/v1\n"]) {
    assert.throws(() => normalizeApiBase(input), /Invalid API base/);
  }
  for (const path of ["roads", "//foreign.test/roads", "/api/v1/roads", "/roads#fragment", "/roads//x"]) {
    assert.throws(() => joinApiUrl(DEFAULT_API_BASE, path), /Invalid API request/);
  }
});

test("shared JSON client preserves custom identity headers, status and response metadata", async () => {
  const original = globalThis.fetch;
  let seen;
  globalThis.fetch = async (url, options) => {
    seen = {url, options};
    return new Response(JSON.stringify({error: {message: "Limited", request_id: "request-1",
      details: {reason_code: "rate_limited"}}}), {status: 429, headers: {
      "Content-Type": "application/json", "X-Request-ID": "request-1", "Retry-After": "3",
      "X-Scenario-Result-ID": "11111111-1111-4111-8111-111111111111",
    }});
  };
  try {
    await assert.rejects(requestJson("/api/v1/routes/compare", {method: "POST", body: "{}",
      headers: new Headers({"If-Routing-Network-Release": "9223372036854775807"})}), error => {
      assert(error instanceof ApiError);
      assert.equal(error.status, 429); assert.equal(error.requestId, "request-1");
      assert.equal(error.retryAfter, "3"); assert.equal(error.details.reason_code, "rate_limited");
      assert.equal(error.resultId, "11111111-1111-4111-8111-111111111111");
      return true;
    });
    assert.equal(seen.url, "/api/v1/routes/compare");
    assert.equal(seen.options.headers.get("Accept"), "application/json");
    assert.equal(seen.options.headers.get("If-Routing-Network-Release"), "9223372036854775807");
    assert.equal(seen.options.body, "{}");
  } finally { globalThis.fetch = original; }
});
