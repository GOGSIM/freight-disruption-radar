import {readLocation} from "./navigation.js";

export function legacyLocation(href) {
  const state = readLocation(href), url = new URL(href);
  const page = url.pathname.split("/").pop();
  url.pathname = url.pathname.replace(/[^/]+$/, ""); url.search = ""; url.hash = "";
  url.searchParams.set("pack", state.pack); url.searchParams.set("view", state.view);
  if (state.request) url.searchParams.set("request", JSON.stringify(state.request));
  if (state.scenarioId) url.searchParams.set("scenario_id", state.scenarioId);
  if (state.resultId) url.searchParams.set("result_id", state.resultId);
  for (const [key, value] of Object.entries(state.analytics ?? {})) url.searchParams.set(key, value);
  const about = state.about ?? (page === "risk-factors.html" ? "risk" : page === "demo.html" ? "data" : null);
  if (about) url.searchParams.set("about", about);
  return url.href;
}

if (typeof document !== "undefined" && document.getElementById("legacy-status")) {
  try {window.location.replace(legacyLocation(window.location.href));}
  catch (error) {document.getElementById("legacy-status").textContent = error.message;}
}
