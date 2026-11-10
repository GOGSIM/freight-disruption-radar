import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {loadEuMapData} from "../scripts/eu-map-data.mjs";

test("EU OSM view uses the published control figures and exact ordered fixture route", async () => {
  const data = await loadEuMapData();
  assert.equal(data.control.node_count, 148844);
  assert.equal(data.control.edge_count, 162787);
  assert.equal(data.control.graph_version, "eu-osm-corridor-20261108-56f41ba47f7c-v2");
  assert.deepEqual(data.route.features.map(feature => feature.properties.edge_id), data.fixture.edge_ids);
  assert.equal(data.route.features.length, 12);
  assert.ok(Math.abs(data.route.features.reduce((sum, feature) => sum + feature.properties.distance_m, 0)
    - data.fixture.distance_m) < 0.01);
  const html = await readFile(new URL("../src/features/eu-map/eu-map.html", import.meta.url), "utf8");
  const script = await readFile(new URL("../src/features/eu-map/eu-map.js", import.meta.url), "utf8");
  assert.match(html, /OpenStreetMap contributors/);
  assert.match(script, /https:\/\/tile\.openstreetmap\.org\/\{z\}\/\{x\}\/\{y\}\.png/);
});
