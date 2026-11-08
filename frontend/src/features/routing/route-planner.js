export const routePlannerStops = Object.freeze([
  Object.freeze({
    id: "zone-west",
    label: "Dev West",
    coordinate: Object.freeze({ lat: 29.75, lon: -95.4 }),
  }),
  Object.freeze({
    id: "zone-east",
    label: "Dev East",
    coordinate: Object.freeze({ lat: 29.75, lon: -95.34 }),
  }),
]);

const stopsById = new Map(routePlannerStops.map((stop) => [stop.id, stop]));
const INT64_MIN = -(2n ** 63n);
const INT64_MAX = (2n ** 63n) - 1n;
const RISK_COMPARISON_EPSILON = 1e-6;
// Matches the committed dev-mini feature export, not the real OSM snapshot.
const DEV_MINI_RISK_CONTEXT = Object.freeze({
  hazard_id: "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
  impact_version: "intersects-v1",
});

function getStop(stopId) {
  const stop = stopsById.get(stopId);
  if (!stop) {
    throw new RangeError(`Unknown route endpoint: ${stopId}`);
  }
  return stop;
}

export function validateRiskLambda(riskLambda) {
  if (!Number.isFinite(riskLambda) || riskLambda < 0) {
    throw new RangeError("risk_lambda must be a finite non-negative number");
  }
  return riskLambda;
}

export function validateRouteRequest(request) {
  const nonblank = (value) => typeof value === "string" && value.trim().length > 0;
  const context = request?.risk_context;
  if (!nonblank(request?.data_pack)) throw new TypeError("Route request requires data_pack");
  if (context != null && (typeof context !== "object"
      || Array.isArray(context) || !nonblank(context.hazard_id)
      || !nonblank(context.impact_version)
      || (context.model_version != null && !nonblank(context.model_version))
      || Object.keys(context).some((key) => ![
        "hazard_id", "impact_version", "model_version", "risk_lambda",
      ].includes(key)))) {
    throw new TypeError("Route request requires a valid risk_context with hazard_id and impact_version");
  }
  if (Object.hasOwn(request, "risk_lambda")) {
    throw new TypeError("risk_lambda must be inside risk_context");
  }
  if (context != null) validateRiskLambda(context.risk_lambda === undefined ? 2 : context.risk_lambda);
  for (const endpoint of ["origin", "destination"]) {
    const nodeId = request[`${endpoint}_node_id`];
    const coordinate = request[endpoint];
    const hasNodeId = nodeId != null;
    const hasCoordinate = coordinate != null;
    if (hasNodeId === hasCoordinate) {
      throw new TypeError(`${endpoint} requires exactly one of node ID or coordinates`);
    }
    if (hasNodeId && !isInt64String(nodeId)) {
      throw new TypeError(`${endpoint}_node_id must be a canonical signed int64 string`);
    }
    if (hasCoordinate && (typeof coordinate !== "object" || Array.isArray(coordinate)
        || !Number.isFinite(coordinate.lat) || coordinate.lat < -90 || coordinate.lat > 90
        || !Number.isFinite(coordinate.lon) || coordinate.lon < -180 || coordinate.lon > 180)) {
      throw new TypeError(`${endpoint} coordinates require finite latitude [-90, 90] and longitude [-180, 180]`);
    }
  }
  return request;
}

export function validateRiskRouteRequest(request) {
  validateRouteRequest(request);
  if (request.risk_context == null) {
    throw new TypeError("Route request requires a valid risk_context with hazard_id and impact_version");
  }
  return request;
}

export function buildRouteRequest(originId, destinationId, riskLambda = 2) {
  const origin = getStop(originId);
  const destination = getStop(destinationId);
  return {
    data_pack: "dev-mini",
    origin: { ...origin.coordinate },
    destination: { ...destination.coordinate },
    risk_context: { ...DEV_MINI_RISK_CONTEXT, risk_lambda: validateRiskLambda(riskLambda) },
    scenario_id: null,
  };
}

function validateCoordinate(coordinate) {
  return Array.isArray(coordinate)
    && coordinate.length >= 2
    && Number.isFinite(coordinate[0])
    && Number.isFinite(coordinate[1])
    && coordinate[0] >= -180
    && coordinate[0] <= 180
    && coordinate[1] >= -90
    && coordinate[1] <= 90;
}

function validateGeometry(geometry, allowEmpty) {
  if (geometry === null && allowEmpty) {
    return;
  }
  if (geometry?.type !== "LineString"
      || !Array.isArray(geometry.coordinates)
      || (!allowEmpty && geometry.coordinates.length < 2)
      || geometry.coordinates.some((coordinate) => !validateCoordinate(coordinate))) {
    throw new TypeError("Invalid route geometry response");
  }
}

function isInt64String(value) {
  if (typeof value !== "string" || !/^(?:0|[1-9][0-9]*|-[1-9][0-9]*)$/.test(value)) {
    return false;
  }
  const parsed = BigInt(value);
  return parsed >= INT64_MIN && parsed <= INT64_MAX;
}

function validateVariant(variant, allowUnavailable = false) {
  const status = variant?.status ?? "ok";
  if (status === "unavailable") {
    if (!allowUnavailable
        || !Array.isArray(variant.edge_ids) || variant.edge_ids.length !== 0
        || variant.distance_m !== null
        || variant.weighted_risk !== null
        || variant.max_edge_risk !== null
        || variant.geometry !== null
        || typeof variant.reason !== "string" || !variant.reason.trim()) {
      throw new TypeError("Invalid unavailable route variant response");
    }
    return;
  }

  if (status !== "ok") {
    throw new TypeError("Invalid route variant status");
  }
  if (!variant || !Array.isArray(variant.edge_ids)
      || variant.edge_ids.some((edgeId) => !isInt64String(edgeId))
      || !Number.isFinite(variant.distance_m) || variant.distance_m < 0
      || !Number.isFinite(variant.weighted_risk)
      || variant.weighted_risk < 0 || variant.weighted_risk > 1
      || !Number.isFinite(variant.max_edge_risk)
      || variant.max_edge_risk < 0 || variant.max_edge_risk > 1) {
    throw new TypeError("Invalid route variant response");
  }
  if (variant.weighted_risk > variant.max_edge_risk + RISK_COMPARISON_EPSILON) {
    throw new TypeError("Invalid route risk metrics");
  }
  if (variant.distance_m === 0) {
    if (variant.edge_ids.length !== 0
        || variant.weighted_risk !== 0
        || variant.max_edge_risk !== 0
        || variant.geometry !== null) {
      throw new TypeError("Invalid zero-length route variant response");
    }
    return;
  }
  if (variant.edge_ids.length === 0) {
    throw new TypeError("Invalid positive-length route variant response");
  }
  validateGeometry(variant.geometry, false);
}

export function validateRouteComparisonResponse(response) {
  if (!response || typeof response.graph_version !== "string" || !response.graph_version
      || typeof response.risk_version !== "string" || !response.risk_version.trim()) {
    throw new TypeError("Invalid route comparison metadata");
  }
  validateVariant(response.shortest);
  validateVariant(response.safest, true);
  if ((response.safest.status ?? "ok") === "ok") {
    const shortestIsZero = response.shortest.distance_m === 0;
    const safestIsZero = response.safest.distance_m === 0;
    if (shortestIsZero !== safestIsZero) {
      throw new TypeError("Route variants disagree about a zero-length route");
    }
  }
  return response;
}

function toPreviewVariant(variant) {
  if (variant.status === "unavailable") {
    return {
      status: "unavailable",
      reason: variant.reason,
      edgeIds: [],
      edgeCount: 0,
      distanceM: null,
      weightedRisk: null,
      maxEdgeRisk: null,
      geometry: null,
    };
  }
  return {
    status: "ok",
    edgeIds: [...variant.edge_ids],
    edgeCount: variant.edge_ids.length,
    distanceM: variant.distance_m,
    weightedRisk: variant.weighted_risk,
    maxEdgeRisk: variant.max_edge_risk,
    geometry: variant.geometry,
  };
}

export function compareRouteVariants(shortest, safest) {
  if (safest.status === "unavailable") {
    return {
      available: false,
      reason: safest.reason,
    };
  }
  const normalizeDelta = (value) => (
    Math.abs(value) <= RISK_COMPARISON_EPSILON ? 0 : value
  );
  const distanceDeltaM = normalizeDelta(safest.distanceM - shortest.distanceM);
  const riskReduction = normalizeDelta(shortest.weightedRisk - safest.weightedRisk);
  const maxRiskReduction = normalizeDelta(shortest.maxEdgeRisk - safest.maxEdgeRisk);
  return {
    available: true,
    distanceDeltaM,
    distanceDeltaPercent: shortest.distanceM === 0
      ? 0
      : (distanceDeltaM / shortest.distanceM) * 100,
    weightedRiskReduction: riskReduction,
    weightedRiskReductionPercent: shortest.weightedRisk === 0
      ? 0
      : (riskReduction / shortest.weightedRisk) * 100,
    maxRiskReduction,
  };
}

function formatSvgNumber(value) {
  return Number(value.toFixed(3)).toString();
}

export function routeGeometriesToSvgPaths(
  geometries,
  { width = 640, height = 220, padding = 18 } = {},
) {
  if (!Array.isArray(geometries)) {
    throw new TypeError("Route geometries must be an array");
  }

  const coordinatesByGeometry = geometries.map((geometry) => {
    if (geometry === null) {
      return [];
    }
    validateGeometry(geometry, true);
    return geometry.coordinates;
  });
  const coordinates = coordinatesByGeometry.flat();
  if (coordinates.length === 0) {
    return geometries.map(() => "");
  }
  if (!Number.isFinite(width) || !Number.isFinite(height) || !Number.isFinite(padding)
      || width <= padding * 2 || height <= padding * 2 || padding < 0) {
    throw new RangeError("Invalid route geometry viewport");
  }

  let minLongitude = Number.POSITIVE_INFINITY;
  let maxLongitude = Number.NEGATIVE_INFINITY;
  let minLatitude = Number.POSITIVE_INFINITY;
  let maxLatitude = Number.NEGATIVE_INFINITY;
  for (const [longitude, latitude] of coordinates) {
    minLongitude = Math.min(minLongitude, longitude);
    maxLongitude = Math.max(maxLongitude, longitude);
    minLatitude = Math.min(minLatitude, latitude);
    maxLatitude = Math.max(maxLatitude, latitude);
  }
  const longitudeSpan = maxLongitude - minLongitude;
  const latitudeSpan = maxLatitude - minLatitude;
  const contentWidth = width - padding * 2;
  const contentHeight = height - padding * 2;
  const scale = Math.min(
    longitudeSpan === 0 ? Number.POSITIVE_INFINITY : contentWidth / longitudeSpan,
    latitudeSpan === 0 ? Number.POSITIVE_INFINITY : contentHeight / latitudeSpan,
  );
  const finiteScale = Number.isFinite(scale) ? scale : 1;
  const projectedWidth = longitudeSpan * finiteScale;
  const projectedHeight = latitudeSpan * finiteScale;
  const offsetX = padding + (contentWidth - projectedWidth) / 2;
  const offsetY = padding + (contentHeight - projectedHeight) / 2;

  return coordinatesByGeometry.map((geometryCoordinates) => (
    geometryCoordinates.map(([longitude, latitude], index) => {
      const x = offsetX + (longitude - minLongitude) * finiteScale;
      const y = offsetY + (maxLatitude - latitude) * finiteScale;
      return `${index === 0 ? "M" : "L"} ${formatSvgNumber(x)} ${formatSvgNumber(y)}`;
    }).join(" ")
  ));
}

export function routeGeometryToSvgPath(geometry, viewport = {}) {
  return routeGeometriesToSvgPaths([geometry], viewport)[0];
}

export function previewRoute(originId, destinationId, mockResponse) {
  let request;
  try {
    request = buildRouteRequest(originId, destinationId);
  } catch (error) {
    return { status: "invalid", message: error.message };
  }

  if (originId === destinationId) {
    const zeroVariant = {
      status: "ok",
      edgeIds: [],
      edgeCount: 0,
      distanceM: 0,
      weightedRisk: 0,
      maxEdgeRisk: 0,
      geometry: null,
    };
    return {
      status: "ready",
      originId,
      destinationId,
      request,
      graphVersion: mockResponse?.graph_version ?? "dev-mini-v1",
      shortest: zeroVariant,
      safest: zeroVariant,
    };
  }

  if (originId !== "zone-west" || destinationId !== "zone-east") {
    return {
      status: "unavailable",
      message: "The versioned preview fixture covers Dev West to Dev East only",
    };
  }

  try {
    validateRouteComparisonResponse(mockResponse);
  } catch (error) {
    return { status: "unavailable", message: error.message };
  }

  return {
    status: "ready",
    originId,
    destinationId,
    request,
    graphVersion: mockResponse.graph_version,
    riskVersion: mockResponse.risk_version,
    shortest: toPreviewVariant(mockResponse.shortest),
    safest: toPreviewVariant(mockResponse.safest),
  };
}
