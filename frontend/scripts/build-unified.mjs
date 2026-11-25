import {cp, mkdir, readFile, writeFile} from "node:fs/promises";
import {resolve} from "node:path";

const legacyPages = ["mvp.html", "map.html", "data-packs.html", "eu-map.html", "international.html", "analytics.html", "exposure.html", "impacts.html", "scenarios.html", "scenario-simulator.html", "scenario-workspace.html", "risk-factors.html", "demo.html"];
export const legacyHtml = `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Freight Disruption Radar</title></head><body><main><h1>Freight Disruption Radar</h1><p id="legacy-status" role="status">Открываем выбранный раздел единого приложения…</p><a href="./">Выбрать территорию и раздел вручную</a></main><script type="module" src="./modules/app/unified/legacy-adapter.js"></script></body></html>`;

export async function buildUnifiedSite({root, apiUrl}) {
  // The new entry defaults to this origin, independently of old offline examples.
  const raw = apiUrl.trim().replace(/\/+$/, "");
  if (raw !== "/api/v1" && !/^https?:\/\//i.test(raw)) throw Error("Invalid unified API URL; use /api/v1 or an explicit HTTP(S) API URL.");
  const {apiBase} = await import("../src/app/unified/api.js");
  apiBase(raw, "http://localhost");
  const dist = resolve(root, "dist"); await mkdir(dist, {recursive: true});
  await cp(resolve(dist, "demo.html"), resolve(dist, "learning-demo.html"));
  await cp(resolve(root, "src"), resolve(dist, "modules"), {recursive: true});
  await writeFile(resolve(dist, "index.html"), await readFile(resolve(root, "src/app/unified/shell.html"), "utf8"));
  const mapConfig = JSON.parse(await readFile(resolve(dist, "shared-map-config.json"), "utf8"));
  await writeFile(resolve(dist, "app-config.json"), JSON.stringify({apiUrl: raw, map: mapConfig.basemap}));
  for (const page of legacyPages) await writeFile(resolve(dist, page), legacyHtml);
}
