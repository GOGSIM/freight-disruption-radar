import assert from "node:assert/strict";
import { test } from "node:test";

import { endpoint, makeRouteRequest } from "../src/features/scenario-simulator/simulator-core.js";

test("scenario route request keeps signed node IDs and explicit scenario identity", () => {
  assert.deepEqual(makeRouteRequest("dev-mini", "1", "-6", "scenario-id"), {
    data_pack: "dev-mini", origin_node_id: "1", destination_node_id: "-6",
    scenario_id: "scenario-id",
  });
});

test("scenario route request accepts WGS84 coordinates without coercing blanks", () => {
  assert.deepEqual(endpoint("origin", "51.94, 4.435"), {
    origin: {lat: 51.94, lon: 4.435},
  });
  for (const raw of ["", " , ", "91, 0", "1, 181", "1, NaN", "1, 2, 3"]) {
    assert.throws(() => endpoint("origin", raw));
  }
});
