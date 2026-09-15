import test from "node:test";
import assert from "node:assert/strict";

import { getBootstrapStatus } from "../src/app/bootstrap.js";

test("frontend bootstrap status is ready", () => {
  assert.deepEqual(getBootstrapStatus(), {
    appName: "Freight Disruption Radar",
    status: "ready",
  });
});

