// Page-local drafts contain inputs and edits only. Never retain roads, result
// envelopes or route geometries in browser history/session storage.
const MAX_DRAFTS = 3, MAX_BYTES = 64 * 1024;
const sides = ["origin", "destination"];

export function draftIdentity(state) {
  const graph = state.capabilities?.graph;
  return typeof graph?.graph_version === "string" && typeof graph.network_release_id === "string"
    ? JSON.stringify([state.pack, graph.graph_version, graph.network_release_id]) : null;
}

function endpoint(value) {
  const selected = value.selected;
  return {mode: value.mode, text: value.text, lat: value.lat, lon: value.lon,
    selected: selected ? {id: selected.id, label: selected.label, lat: selected.lat, lon: selected.lon,
      synthetic: selected.synthetic, coverage: selected.coverage,
      source: selected.source ? Object.fromEntries(["provider", "attribution", "object_id", "attribution_url"].map(k => [k, selected.source[k]])) : null} : null};
}

export function hasDirtyDraft(state) {
  if (state.map.drawing || state.map.polygonStatus === "loading") return true;
  const {scenario, route} = state;
  if (scenario.draft || scenario.name !== (scenario.record?.name ?? "Перекрытие дороги")) return true;
  if (JSON.stringify(scenario.overrides) !== JSON.stringify(scenario.record?.overrides ?? [])) return true;
  return !route.baseline && !route.historical && sides.some(side => {
    const p = state.endpoints[side]; return p.text || p.lat || p.lon || p.selected;
  });
}

export function createDrafts() {
  const entries = new Map(), knownIdentities = new Map();
  function identityForSave(state) {
    const identity = draftIdentity(state);
    if (identity) {
      knownIdentities.delete(state.pack); knownIdentities.set(state.pack, identity);
      while (knownIdentities.size > MAX_DRAFTS) knownIdentities.delete(knownIdentities.keys().next().value);
    }
    // Saving during a capabilities outage can retain current edits under the
    // last observed identity. Reading still requires fresh capabilities below.
    return identity ?? knownIdentities.get(state.pack);
  }
  return {
    save(state) {
      const identity = identityForSave(state);
      if (!identity) return;
      entries.delete(identity);
      if (!state.scenario.overrides.length && state.scenario.name === "Перекрытие дороги"
          && !sides.some(side => {const p = state.endpoints[side]; return p.text || p.lat || p.lon || p.selected;})) return;
      const value = {endpoints: Object.fromEntries(sides.map(side => [side, endpoint(state.endpoints[side])])),
        useRisk: state.scenario.draftUseRisk ?? state.useRisk, lambda: state.lambda, riskContext: state.route.request?.risk_context ?? state.riskContext,
        name: state.scenario.name, overrides: state.scenario.overrides};
      const encoded = JSON.stringify(value);
      // Bound both the count and actual UTF-8 size; unusual huge inputs stay in
      // the current view, but cannot fill storage while switching territories.
      if (new TextEncoder().encode(encoded).length > MAX_BYTES) return;
      entries.set(identity, encoded);
      while (entries.size > MAX_DRAFTS) entries.delete(entries.keys().next().value);
    },
    read(state) {
      const identity = draftIdentity(state), encoded = entries.get(identity);
      if (!encoded) return null;
      entries.delete(identity); entries.set(identity, encoded);
      return JSON.parse(encoded);
    },
    clear() {entries.clear(); knownIdentities.clear();},
  };
}
