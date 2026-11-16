import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createScenarioWorkspace} from "../src/features/scenarios/scenario-workspace.js";

const read = async name => JSON.parse(await readFile(new URL(`../../contracts/examples/${name}`, import.meta.url), "utf8"));
const fixture = await read("route-risk-diagnostics.json"), roads = await read("roads-preview.json");
const id = fixture.context.request.scenario_id;
const resultId = "11111111-1111-4111-8111-111111111111";
const request = structuredClone(fixture.context.request); delete request.scenario_id;

for (const failure of [404, 409, 422, 503, "network", "malformed"]) {
  for (const action of ["load", "apply"]) {
    test(`W14 ${action} ${failure} discards a previously successful paired scenario`, async () => {
      let fail = false;
      const response = (body, status = 200, rid = null) => ({ok: status < 400, status,
        json: async () => structuredClone(body), headers: {get: () => rid}});
      const fetcher = async (url, options) => {
        const body = options.body && JSON.parse(options.body);
        if (url.includes("/roads?")) return response(roads);
        if (url.endsWith("/scenarios/resolve-edges")) return response({...body, network_release_id: fixture.context.network_release_id});
        if (url.endsWith("/scenarios")) return response({...body, id});
        assert.ok(url.endsWith("/routes/compare-diagnostics"));
        if (fail && failure === "network") throw new TypeError("network failed");
        if (fail && typeof failure === "number") return response({detail: `HTTP ${failure}`}, failure);
        const value = structuredClone(fixture);
        value.context.request = body;
        value.context.scenario_id = body.scenario_id ?? null;
        if (!body.scenario_id) value.scenario = null;
        if (fail) value.context.graph_version = "foreign";
        return response(value, 200, body.scenario_id ? resultId : null);
      };
      const controller = createScenarioWorkspace({apiUrl: "http://local/api/v1", fetcher, diagnostics: true});
      await controller.load(request);
      controller.edit("103", false, "1");
      await controller.apply("W14 regression");
      const previous = controller.getState();
      assert.equal(previous.phase, "ready", previous.error);
      assert.ok(previous.comparison && previous.diagnostics && previous.resultId);
      fail = true;
      if (action === "load") await controller.load(request);
      else await controller.apply("W14 regression");
      const next = controller.getState();
      assert.equal(next.phase, "error");
      assert.equal(next.comparison, null);
      assert.equal(next.diagnostics, null);
      assert.equal(next.resultId, null);
      assert.equal(next.unreachable, false, "a transport error must not impersonate a saved unreachable result");
      if (action === "load") assert.equal(next.baseline, null);
      else assert.deepEqual(next.baseline, previous.baseline);
      controller.dispose();
    });
  }
}
