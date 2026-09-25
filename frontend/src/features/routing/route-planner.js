export const routePlannerStops = Object.freeze([
  Object.freeze({ id: "houston", label: "Houston" }),
  Object.freeze({ id: "new-orleans", label: "New Orleans" }),
  Object.freeze({ id: "baton-rouge", label: "Baton Rouge" }),
]);

const mockRoutes = new Map([
  ["houston:new-orleans", Object.freeze({ distanceM: 558000, edgeCount: 42 })],
  ["new-orleans:houston", Object.freeze({ distanceM: 562000, edgeCount: 44 })],
  ["houston:baton-rouge", Object.freeze({ distanceM: 430000, edgeCount: 31 })],
  ["baton-rouge:houston", Object.freeze({ distanceM: 433000, edgeCount: 33 })],
  ["new-orleans:baton-rouge", Object.freeze({ distanceM: 130000, edgeCount: 12 })],
  ["baton-rouge:new-orleans", Object.freeze({ distanceM: 132000, edgeCount: 13 })],
]);

export function previewRoute(originId, destinationId) {
  const knownStops = new Set(routePlannerStops.map((stop) => stop.id));
  if (!knownStops.has(originId) || !knownStops.has(destinationId)) {
    return { status: "invalid", message: "Unknown route endpoint" };
  }
  if (originId === destinationId) {
    return { status: "invalid", message: "Choose different endpoints" };
  }

  const route = mockRoutes.get(`${originId}:${destinationId}`);
  if (!route) {
    return { status: "unavailable", message: "Mock route is unavailable" };
  }

  return {
    status: "ready",
    originId,
    destinationId,
    distanceM: route.distanceM,
    edgeCount: route.edgeCount,
  };
}
