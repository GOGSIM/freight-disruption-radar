export function filterFlows(flows, filters) {
  return flows.filter((flow) => ["commodity", "origin", "destination"].every(
    (key) => !filters[key] || flow[key] === filters[key],
  ));
}

export function summarizeFlows(flows) {
  return {
    count: flows.length,
    tonnage: flows.reduce((total, flow) => total + flow.tonnage, 0),
    // A partial total would misrepresent missing values as zero.
    valueUsd: flows.some((flow) => flow.value_usd === null)
      ? null : flows.reduce((total, flow) => total + flow.value_usd, 0),
  };
}

export function validateFixture(data) {
  if (data?.fixture_version !== "w3-preview-1" || data.data_pack !== "dev-mini"
      || typeof data.period_label !== "string" || typeof data.price_basis_label !== "string"
      || !Array.isArray(data.flows)) throw new Error("Unsupported freight data");
  const ids = new Set();
  for (const flow of data.flows) {
    if (!flow || ["id", "origin", "destination", "commodity", "commodity_name"].some(
      (key) => typeof flow[key] !== "string" || !flow[key].trim(),
    ) || !Number.isFinite(flow.tonnage) || flow.tonnage < 0
      || (flow.value_usd !== null && (!Number.isFinite(flow.value_usd) || flow.value_usd < 0))
      || ids.has(flow.id)) throw new Error("Invalid freight record");
    ids.add(flow.id);
  }
  return data;
}

export function mountAnalytics(root, fetchData = () => fetch("./freight-flows-preview.json")) {
  const form = root.querySelector("form");
  const status = root.querySelector("#freight-status");
  const table = root.querySelector("tbody");
  const nf = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
  const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  let fixture;
  let requestId = 0;
  function clear() {
    table.replaceChildren();
    for (const id of ["count", "tonnage", "value"]) root.querySelector(`#${id}`).textContent = "—";
  }
  function render() {
    const filters = Object.fromEntries(new FormData(form));
    const flows = fixture.data_pack === filters.pack ? filterFlows(fixture.flows, filters) : [];
    const totals = summarizeFlows(flows);
    root.querySelector("#count").textContent = nf.format(totals.count);
    root.querySelector("#tonnage").textContent = nf.format(totals.tonnage) + " t";
    root.querySelector("#value").textContent = totals.valueUsd === null ? "Unknown" : money.format(totals.valueUsd);
    table.replaceChildren();
    for (const flow of flows) {
      const row = document.createElement("tr");
      for (const value of [flow.origin, flow.destination, flow.commodity_name, nf.format(flow.tonnage), flow.value_usd === null ? "Unknown" : money.format(flow.value_usd)]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      table.append(row);
    }
    status.textContent = flows.length ? "Preview ready · synthetic dev-mini data" : "No flows match these filters.";
  }
  async function load() {
    const current = ++requestId;
    fixture = undefined;
    clear();
    status.textContent = "Loading freight data…";
    root.querySelector("fieldset").disabled = true;
    try {
      const response = await fetchData();
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = validateFixture(await response.json());
      if (current !== requestId) return;
      fixture = data;
      for (const key of ["commodity", "origin", "destination"]) {
        const select = form.elements.namedItem(key);
        const selected = select.value;
        select.replaceChildren(new Option("All", ""));
        const entries = new Map(fixture.flows.map((flow) => [flow[key], key === "commodity" ? flow.commodity_name : flow[key]]));
        for (const [value, label] of [...entries].sort()) select.add(new Option(label, value));
        select.value = entries.has(selected) ? selected : "";
      }
      root.querySelector("#period").textContent = fixture.period_label + " · " + fixture.price_basis_label;
      root.querySelector("fieldset").disabled = false;
      render();
    } catch {
      if (current !== requestId) return;
      clear();
      root.querySelector("#period").textContent = "";
      status.textContent = "Could not load freight data. Check the connection and retry.";
    }
  }
  form.addEventListener("change", () => { if (fixture) render(); });
  form.addEventListener("submit", (event) => event.preventDefault());
  root.querySelector("#retry").addEventListener("click", load);
  root.querySelector("#reset").addEventListener("click", () => { form.reset(); if (fixture) render(); });
  return load();
}
