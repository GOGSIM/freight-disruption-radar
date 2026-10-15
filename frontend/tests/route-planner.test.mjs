import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

import {
  buildRouteRequest,
  compareRouteVariants,
  previewRoute,
  routeGeometriesToSvgPaths,
  routeGeometryToSvgPath,
  routePlannerStops,
  validateRouteComparisonResponse,
  validateRiskLambda,
  validateRiskRouteRequest,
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

test("route planner builds a nested risk context matching the dev-mini feature source", async () => {
  assert.deepEqual(buildRouteRequest("zone-west", "zone-east"), requestFixture);
  const source = JSON.parse(await readFile(new URL(
    "../../data/sample/dev-mini/ml/risk-features-v1.json", import.meta.url), "utf8"));
  const hazard = source.hazards.find((row) => row.data_pack === requestFixture.data_pack
    && row.hazard_id === requestFixture.risk_context.hazard_id);
  assert.ok(hazard.calculations.some((row) => row.status === "ready"
    && row.graph_version === "dev-mini-v1"
    && row.impact_version === requestFixture.risk_context.impact_version));
  assert.equal(Object.hasOwn(requestFixture, "risk_lambda"), false);
  assert.equal(validateRiskRouteRequest(requestFixture), requestFixture);
});

test("route planner parameterizes and validates risk_lambda", () => {
  assert.equal(buildRouteRequest("zone-west", "zone-east", 0).risk_context.risk_lambda, 0);
  assert.equal(buildRouteRequest("zone-west", "zone-east", 3.5).risk_context.risk_lambda, 3.5);
  assert.equal(validateRiskLambda(2), 2);
  for (const value of [-1, Number.NaN, Number.POSITIVE_INFINITY, "2", null]) {
    assert.throws(
      () => buildRouteRequest("zone-west", "zone-east", value),
      /risk_lambda/,
    );
  }
});

test("risk route requests reject legacy placement and incomplete context", () => {
  const request = buildRouteRequest("zone-west", "zone-east");
  assert.throws(() => validateRiskRouteRequest({ ...request, risk_lambda: 2 }), /inside risk_context/);
  for (const risk_context of [null, {}, { hazard_id: "x" },
    { hazard_id: " ", impact_version: "v1" },
    { hazard_id: "x", impact_version: "v1", risk_lambda: null },
    { hazard_id: "x", impact_version: "v1", risk_lambda: -1 },
    { hazard_id: "x", impact_version: "v1", unknown: true }]) {
    assert.throws(() => validateRiskRouteRequest({ ...request, risk_context }));
  }
  const custom = { data_pack: "osm-houston-downtown", origin_node_id: "1", destination_node_id: "2",
    risk_context: { hazard_id: "real-hazard", impact_version: "real-impact-v2",
      model_version: "model-v3", risk_lambda: 0 } };
  assert.equal(validateRiskRouteRequest(custom), custom);
});

test("custom route endpoints require exactly one coordinate or node mode on each side", () => {
  const request = buildRouteRequest("zone-west", "zone-east");
  for (const endpoint of ["origin", "destination"]) {
    const other = { ...request };
    delete other[endpoint];
    assert.throws(() => validateRiskRouteRequest(other), new RegExp(endpoint));
    assert.throws(() => validateRiskRouteRequest({ ...other, [endpoint]: null }), new RegExp(endpoint));
    assert.throws(() => validateRiskRouteRequest({ ...request, [`${endpoint}_node_id`]: "1" }),
      new RegExp(endpoint));
    for (const nodeId of ["-9223372036854775808", "-1", "0", "9223372036854775807"]) {
      const mixed = { ...other, [endpoint]: null, [`${endpoint}_node_id`]: nodeId };
      assert.equal(validateRiskRouteRequest(mixed), mixed);
    }
    assert.equal(validateRiskRouteRequest({ ...request, [`${endpoint}_node_id`]: null }).data_pack, "dev-mini");
  }
});

test("custom route node IDs reject noncanonical and out-of-range values", () => {
  const request = buildRouteRequest("zone-west", "zone-east");
  for (const endpoint of ["origin", "destination"]) {
    const nodeRequest = { ...request };
    delete nodeRequest[endpoint];
    for (const nodeId of ["", "01", "-01", "-0", "+1", " 1", "1.0", "1e2", "abc", 1,
      "-9223372036854775809", "9223372036854775808"]) {
      assert.throws(() => validateRiskRouteRequest({ ...nodeRequest, [`${endpoint}_node_id`]: nodeId }),
        new RegExp(`${endpoint}_node_id`), `${endpoint}: ${nodeId}`);
    }
  }
});

test("custom route coordinates validate shape, numeric type and WGS84 limits", () => {
  const request = buildRouteRequest("zone-west", "zone-east");
  for (const endpoint of ["origin", "destination"]) {
    for (const coordinate of [[], [0, 0], "0,0", {}, { lat: 0 }, { lon: 0 },
      { lat: "0", lon: 0 }, { lat: 0, lon: true }, { lat: NaN, lon: 0 },
      { lat: 0, lon: Infinity }, { lat: -90.001, lon: 0 }, { lat: 90.001, lon: 0 },
      { lat: 0, lon: -180.001 }, { lat: 0, lon: 180.001 }]) {
      assert.throws(() => validateRiskRouteRequest({ ...request, [endpoint]: coordinate }),
        new RegExp(endpoint));
    }
    for (const coordinate of [{ lat: -90, lon: -180 }, { lat: 90, lon: 180 }, { lat: 0, lon: 0 }]) {
      const valid = { ...request, [endpoint]: coordinate };
      assert.equal(validateRiskRouteRequest(valid), valid);
    }
  }
});

test("route planner consumes the versioned mock response", () => {
  const route = previewRoute("zone-west", "zone-east", fixture);

  assert.equal(route.status, "ready");
  assert.equal(route.graphVersion, "dev-mini-v1");
  assert.deepEqual(route.shortest.edgeIds, ["101", "103", "105"]);
  assert.equal(route.shortest.distanceM, 3000);
  assert.equal(route.shortest.edgeCount, 3);
  assert.equal(route.shortest.status, "ok");
});

test("route comparison quantifies the safer mock trade-off", () => {
  const route = previewRoute("zone-west", "zone-east", fixture);
  const comparison = compareRouteVariants(route.shortest, route.safest);

  assert.equal(comparison.available, true);
  assert.equal(comparison.distanceDeltaM, 600);
  assert.equal(comparison.distanceDeltaPercent, 20);
  assert.ok(comparison.weightedRiskReduction > 0);
  assert.ok(comparison.maxRiskReduction > 0);
});

test("route comparison clamps sub-micro deltas to zero", () => {
  const route = previewRoute("zone-west", "zone-east", fixture);
  const comparison = compareRouteVariants(route.shortest, {
    ...route.safest,
    distanceM: route.shortest.distanceM + 5e-7,
    weightedRisk: route.shortest.weightedRisk - 5e-7,
    maxEdgeRisk: route.shortest.maxEdgeRisk + 5e-7,
  });

  assert.equal(comparison.distanceDeltaM, 0);
  assert.equal(comparison.distanceDeltaPercent, 0);
  assert.equal(comparison.weightedRiskReduction, 0);
  assert.equal(comparison.weightedRiskReductionPercent, 0);
  assert.equal(comparison.maxRiskReduction, 0);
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

test("route comparison projects both alternatives in one coordinate frame", () => {
  const [fullRoute, halfRoute] = routeGeometriesToSvgPaths([
    { type: "LineString", coordinates: [[0, 0], [10, 0]] },
    { type: "LineString", coordinates: [[0, 0], [5, 0]] },
  ], {
    width: 120,
    height: 60,
    padding: 10,
  });

  assert.equal(fullRoute, "M 10 30 L 110 30");
  assert.equal(halfRoute, "M 10 30 L 60 30");
});

test("route planner preserves int64 edge IDs as strings", () => {
  const edgeIds = ["-9223372036854775808", "-1", "0", "9223372036854775807"];
  const response = {
    ...fixture,
    shortest: {
      ...fixture.shortest,
      edge_ids: edgeIds,
    },
  };

  assert.equal(validateRouteComparisonResponse(response), response);
  assert.deepEqual(
    previewRoute("zone-west", "zone-east", response).shortest.edgeIds,
    edgeIds,
  );
  assert.throws(
    () => validateRouteComparisonResponse({
      ...response,
      shortest: { ...response.shortest, edge_ids: [9223372036854775807] },
    }),
    /route variant/,
  );
  assert.throws(
    () => validateRouteComparisonResponse({
      ...response,
      shortest: { ...response.shortest, edge_ids: ["9223372036854775808"] },
    }),
    /route variant/,
  );
  assert.throws(
    () => validateRouteComparisonResponse({
      ...response,
      shortest: { ...response.shortest, edge_ids: ["-9223372036854775809"] },
    }),
    /route variant/,
  );
});

test("route planner tolerates backend risk rounding at six decimals", () => {
  const response = {
    ...fixture,
    shortest: {
      ...fixture.shortest,
      weighted_risk: 0.123457,
      max_edge_risk: 0.1234567,
    },
  };

  assert.equal(validateRouteComparisonResponse(response), response);
  assert.throws(
    () => validateRouteComparisonResponse({
      ...response,
      shortest: { ...response.shortest, weighted_risk: 0.123459 },
    }),
    /risk metrics/,
  );
});

test("route geometry projection handles a 150k-point LineString", () => {
  const coordinates = Array.from({ length: 150_000 }, (_, index) => [
    -95.4 + index / 10_000_000,
    29.75 + (index % 2) / 10_000,
  ]);

  const path = routeGeometryToSvgPath({ type: "LineString", coordinates });

  assert.match(path, /^M /);
  assert.equal(path.split(" L ").length, coordinates.length);
});

test("data refresh does not replace the explicit route preview", async () => {
  const buildScript = await readFile(
    new URL("../scripts/build.mjs", import.meta.url),
    "utf8",
  );
  const loadStart = buildScript.indexOf("async function load()");
  const loadEnd = buildScript.indexOf(
    'document.querySelector("#reload").addEventListener',
    loadStart,
  );
  const loadFunction = buildScript.slice(loadStart, loadEnd);

  assert.ok(loadStart >= 0 && loadEnd > loadStart);
  assert.doesNotMatch(loadFunction, /renderRouteGeometry/);
  assert.match(loadFunction, /const current = \+\+loadGeneration/);
  assert.match(loadFunction, /activeLoad\?\.abort\(\)/);
  assert.match(loadFunction, /if \(current !== loadGeneration\) return/);
  assert.match(loadFunction, /getJson\("\/routes\/compare", \{\s+signal,/);
});

test("an unavailable preview clears metrics from the previous route", async () => {
  const buildScript = await readFile(
    new URL("../scripts/build.mjs", import.meta.url),
    "utf8",
  );
  const unavailableStart = buildScript.indexOf('if (route.status !== "ready")');
  const unavailableEnd = buildScript.indexOf("return;", unavailableStart);
  const unavailableBranch = buildScript.slice(unavailableStart, unavailableEnd);

  assert.ok(unavailableStart >= 0 && unavailableEnd > unavailableStart);
  assert.match(unavailableBranch, /routePreviewShortest\.textContent/);
  assert.match(unavailableBranch, /routePreviewSafest\.textContent/);
  assert.match(unavailableBranch, /renderRouteGeometry\(null\)/);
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
  assert.deepEqual(compareRouteVariants(route.shortest, route.safest), {
    available: false,
    reason: "risk-aware routing starts in Week 6/7",
  });
});

test("route planner accepts a zero route without invented geometry", () => {
  const zeroVariant = {
    status: "ok",
    edge_ids: [],
    distance_m: 0,
    weighted_risk: 0,
    max_edge_risk: 0,
    geometry: null,
  };
  const zeroRoute = {
    ...fixture,
    shortest: zeroVariant,
    safest: zeroVariant,
  };

  assert.equal(validateRouteComparisonResponse(zeroRoute), zeroRoute);
  assert.equal(routeGeometryToSvgPath(zeroRoute.shortest.geometry), "");
  assert.throws(
    () => validateRouteComparisonResponse({
      ...zeroRoute,
      shortest: {
        ...zeroRoute.shortest,
        geometry: { type: "LineString", coordinates: [[0, 0], [0, 0]] },
      },
    }),
    /zero-length/,
  );
  assert.throws(
    () => validateRouteComparisonResponse({ ...zeroRoute, safest: fixture.safest }),
    /disagree/,
  );
  assert.throws(
    () => validateRouteComparisonResponse({ ...fixture, safest: zeroVariant }),
    /disagree/,
  );
});

test("route planner treats matching endpoints as a valid zero route", () => {
  const route = previewRoute("zone-west", "zone-west", fixture);

  assert.equal(route.status, "ready");
  assert.deepEqual(route.shortest.edgeIds, []);
  assert.equal(route.shortest.distanceM, 0);
  assert.equal(route.shortest.geometry, null);
  assert.equal(route.safest.geometry, null);
  assert.equal(routeGeometryToSvgPath(route.shortest.geometry), "");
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
  assert.throws(
    () => validateRouteComparisonResponse({
      ...fixture,
      shortest: { ...fixture.shortest, edge_ids: [] },
    }),
    /positive-length/,
  );
  assert.throws(
    () => validateRouteComparisonResponse({
      ...fixture,
      shortest: { ...fixture.shortest, weighted_risk: 0.9 },
    }),
    /risk metrics/,
  );
});
