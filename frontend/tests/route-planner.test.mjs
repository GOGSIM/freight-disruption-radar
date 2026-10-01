import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

import {
  buildRouteRequest,
  previewRoute,
  routePlannerStops,
  validateRouteComparisonResponse,
} from "../src/features/routing/route-planner.js";

const fixture = JSON.parse(await readFile(
  new URL("../../contracts/examples/route-comparison.json", import.meta.url),
  "utf8",
));
const requestFixture = JSON.parse(await readFile(
  new URL("../../contracts/examples/route-request.json", import.meta.url),
  "utf8",
));

test("route planner exposes dev-mini zone endpoints", () => {
  assert.deepEqual(
    routePlannerStops.map((stop) => stop.id),
    ["zone-west", "zone-east"],
  );
});

test("route planner builds the Week 3 coordinate request", () => {
  assert.deepEqual(buildRouteRequest("zone-west", "zone-east"), requestFixture);
});

test("route planner consumes the versioned mock response", () => {
  const route = previewRoute("zone-west", "zone-east", fixture);

  assert.equal(route.status, "ready");
  assert.equal(route.graphVersion, "dev-mini-v1");
  assert.deepEqual(route.shortest.edgeIds, [101, 103, 105]);
  assert.equal(route.shortest.distanceM, 3000);
  assert.equal(route.shortest.edgeCount, 3);
});

test("route planner treats matching endpoints as a valid zero route", () => {
  const route = previewRoute("zone-west", "zone-west", fixture);

  assert.equal(route.status, "ready");
  assert.deepEqual(route.shortest.edgeIds, []);
  assert.equal(route.shortest.distanceM, 0);
});

test("route planner does not reuse the forward fixture for a reverse request", () => {
  assert.deepEqual(previewRoute("zone-east", "zone-west", fixture), {
    status: "unavailable",
    message: "The Week 3 mock fixture covers Dev West to Dev East only",
  });
});

test("route planner rejects unknown endpoints", () => {
  assert.deepEqual(previewRoute("missing", "zone-east", fixture), {
    status: "invalid",
    message: "Unknown route endpoint: missing",
  });
});

test("route planner rejects malformed mock responses", () => {
  assert.throws(
    () => validateRouteComparisonResponse({ ...fixture, graph_version: "" }),
    /metadata/,
  );
  assert.equal(
    previewRoute("zone-west", "zone-east", { ...fixture, shortest: null }).status,
    "unavailable",
  );
});
