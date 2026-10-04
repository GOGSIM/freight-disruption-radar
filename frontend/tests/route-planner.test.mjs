import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

import {
  buildRouteRequest,
  previewRoute,
  routeGeometryToSvgPath,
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
  assert.equal(route.shortest.status, "ok");
});

test("route planner projects API GeoJSON into the geometry preview", () => {
  assert.equal(
    routeGeometryToSvgPath(fixture.shortest.geometry, {
      width: 400,
      height: 160,
      padding: 20,
    }),
    "M 20 80 L 140 80 L 260 80 L 380 80",
  );
});

test("route planner accepts a shortest-only Week 4 response", () => {
  const shortestOnly = {
    ...fixture,
    safest: {
      status: "unavailable",
      edge_ids: [],
      distance_m: null,
      weighted_risk: null,
      max_edge_risk: null,
      geometry: null,
      reason: "risk-aware routing starts in Week 6/7",
    },
  };

  const route = previewRoute("zone-west", "zone-east", shortestOnly);

  assert.equal(route.status, "ready");
  assert.equal(route.shortest.distanceM, 3000);
  assert.equal(route.safest.status, "unavailable");
  assert.match(route.safest.reason, /risk-aware/);
});

test("route planner accepts a zero route without invented geometry", () => {
  const zeroRoute = {
    ...fixture,
    shortest: {
      status: "ok",
      edge_ids: [],
      distance_m: 0,
      weighted_risk: 0,
      max_edge_risk: 0,
      geometry: null,
    },
  };

  assert.equal(validateRouteComparisonResponse(zeroRoute), zeroRoute);
  assert.equal(routeGeometryToSvgPath(zeroRoute.shortest.geometry), "");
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
    message: "The versioned preview fixture covers Dev West to Dev East only",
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
  assert.throws(
    () => validateRouteComparisonResponse({
      ...fixture,
      safest: { status: "unavailable", edge_ids: [] },
    }),
    /unavailable/,
  );
});
