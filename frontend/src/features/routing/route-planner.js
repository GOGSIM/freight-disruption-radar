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

function getStop(stopId) {
  const stop = stopsById.get(stopId);
  if (!stop) {
    throw new RangeError(`Unknown route endpoint: ${stopId}`);
  }
  return stop;
}

export function buildRouteRequest(originId, destinationId) {
  const origin = getStop(originId);
  const destination = getStop(destinationId);
  return {
    data_pack: "dev-mini",
    origin: { ...origin.coordinate },
    destination: { ...destination.coordinate },
    risk_lambda: 2,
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

function validateVariant(variant) {
  if (!variant || !Array.isArray(variant.edge_ids)
      || variant.edge_ids.some((edgeId) => !Number.isSafeInteger(edgeId))
      || !Number.isFinite(variant.distance_m) || variant.distance_m < 0
      || !Number.isFinite(variant.weighted_risk)
      || variant.weighted_risk < 0 || variant.weighted_risk > 1
      || !Number.isFinite(variant.max_edge_risk)
      || variant.max_edge_risk < 0 || variant.max_edge_risk > 1
      || variant.geometry?.type !== "LineString"
      || !Array.isArray(variant.geometry.coordinates)
      || variant.geometry.coordinates.some((coordinate) => !validateCoordinate(coordinate))) {
    throw new TypeError("Invalid route variant response");
  }
}

export function validateRouteComparisonResponse(response) {
  if (!response || typeof response.graph_version !== "string" || !response.graph_version
      || typeof response.risk_version !== "string" || !response.risk_version) {
    throw new TypeError("Invalid route comparison metadata");
  }
  validateVariant(response.shortest);
  validateVariant(response.safest);
  return response;
}

function toPreviewVariant(variant) {
  return {
    edgeIds: [...variant.edge_ids],
    edgeCount: variant.edge_ids.length,
    distanceM: variant.distance_m,
    weightedRisk: variant.weighted_risk,
    maxEdgeRisk: variant.max_edge_risk,
    geometry: variant.geometry,
  };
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
      edgeIds: [],
      edgeCount: 0,
      distanceM: 0,
      weightedRisk: 0,
      maxEdgeRisk: 0,
      geometry: {
        type: "LineString",
        coordinates: [
          [request.origin.lon, request.origin.lat],
          [request.origin.lon, request.origin.lat],
        ],
      },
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
      message: "The Week 3 mock fixture covers Dev West to Dev East only",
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
