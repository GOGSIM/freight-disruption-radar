import test from "node:test";
import assert from "node:assert/strict";

import { previewRoute, routePlannerStops } from "../src/features/routing/route-planner.js";

test("route planner exposes mock endpoints", () => {
  assert.deepEqual(
    routePlannerStops.map((stop) => stop.id),
    ["houston", "new-orleans", "baton-rouge"],
  );
});

test("route planner previews a mock route", () => {
  assert.deepEqual(previewRoute("houston", "new-orleans"), {
    status: "ready",
    originId: "houston",
    destinationId: "new-orleans",
    distanceM: 558000,
    edgeCount: 42,
  });
});

test("route planner rejects matching endpoints", () => {
  assert.deepEqual(previewRoute("houston", "houston"), {
    status: "invalid",
    message: "Choose different endpoints",
  });
});
