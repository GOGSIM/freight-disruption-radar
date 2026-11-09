export function endpoint(side, value) {
  const raw = String(value).trim();
  if (/^-?(0|[1-9]\d*)$/.test(raw)) return {[`${side}_node_id`]: raw};
  const parts = raw.split(",").map(s => s.trim());
  if (parts.length !== 2 || parts.some(part => !part || !Number.isFinite(Number(part)))) {
    throw new Error("Введите ID узла или lat, lon.");
  }
  const [lat, lon] = parts.map(Number);
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    throw new Error("Координаты должны быть в WGS84.");
  }
  return {[side]: {lat, lon}};
}

export function makeRouteRequest(dataPack, origin, destination, scenarioId = null) {
  if (!dataPack) throw new Error("Выберите набор данных.");
  return {
    data_pack: dataPack,
    ...endpoint("origin", origin),
    ...endpoint("destination", destination),
    scenario_id: scenarioId,
  };
}

export async function runRouteComparison(send, baselineRequest, scenarioRequest, isCurrent, showBaseline, showScenario) {
  const baseline = await send(baselineRequest);
  if (!isCurrent()) return false;
  showBaseline(baseline);
  const scenario = await send(scenarioRequest);
  if (!isCurrent()) return false;
  showScenario(scenario);
  return true;
}
