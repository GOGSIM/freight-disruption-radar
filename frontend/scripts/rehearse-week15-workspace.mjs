// Real HTTP + Chromium acceptance of the unified UI. Only external tiles use a
// local image fixture. DB, native routes, ML and scenario records are never mocked.
import assert from "node:assert/strict";
import {mkdir, writeFile} from "node:fs/promises";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";

if (!process.env.W15_BROWSER_MODULE) throw Error("Set W15_BROWSER_MODULE to Playwright index.mjs");
const {chromium} = await import(pathToFileURL(resolve(process.env.W15_BROWSER_MODULE)).href);
const output = resolve(process.env.W15_BROWSER_OUTPUT ?? "build/week17-browser");
const frontend = process.env.W15_FRONTEND_URL ?? "http://127.0.0.1:8080";
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,args:["--use-angle=swiftshader","--enable-unsafe-swiftshader"]});
const page=await browser.newPage({viewport:{width:1280,height:900}}); page.setDefaultTimeout(60_000);
const errors=[],checks=[]; let scenarioWrites=0,calculations=0,lastPair=null;
page.on("pageerror",e=>errors.push(e.message));
page.on("request",r=>{const path=new URL(r.url()).pathname;if(r.method()==="POST"&&path==="/api/v1/scenarios")scenarioWrites++;if(r.method()==="POST"&&path==="/api/v1/routes/compare-diagnostics")calculations++;});
await page.route("https://tile.openstreetmap.org/**",route=>route.fulfill({status:200,contentType:"image/png",body:Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP48u3TfwAJmgPc6DbQKgAAAABJRU5ErkJggg==","base64")}));
const settled=()=>page.waitForFunction(()=>!["loading"].includes(document.querySelector("#u-route-status").dataset.state)&&document.querySelector("#u-map").dataset.layersState==="ready");
async function calculate(action){const waiting=page.waitForResponse(r=>new URL(r.url()).pathname==="/api/v1/routes/compare-diagnostics"&&r.request().method()==="POST");await action();const response=await waiting;assert.equal(response.status(),200,await response.text());lastPair=await response.json();await settled();return{pair:lastPair,resultId:response.headers()["x-scenario-result-id"]};}
async function edit(id,blocked,risk=""){await page.locator("#u-edge").fill(id);await page.locator("#u-blocked").setChecked(blocked);await page.locator("#u-override").fill(risk);assert.equal(await page.locator("#u-blocked").isChecked(),blocked);await page.locator("#u-edit-edge").click();assert.ok((await page.locator("#u-overrides").innerText()).includes(id));}
async function reset(){await page.locator("#u-reset").click();assert.equal(await page.evaluate(()=>document.activeElement.id),"u-reset");assert.equal(await page.locator("#u-edit-count").innerText(),"0");}
const request={data_pack:"dev-mini",origin_node_id:"1",destination_node_id:"6",risk_context:{hazard_id:"dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",impact_version:"intersects-v1",risk_lambda:2}};
try{
  await page.goto(`${frontend}/?pack=dev-mini&view=route&request=${encodeURIComponent(JSON.stringify(request))}`);
  await page.locator("#u-calculate:enabled").waitFor();assert.equal(calculations,0,"URL restoration is read-only");
  const initial=await calculate(()=>page.locator("#u-calculate").click());
  assert.deepEqual(initial.pair.baseline.comparison.shortest.edge_ids,["101","103","105"]);
  assert.deepEqual(initial.pair.baseline.comparison.safest.edge_ids,["107","109","111"]);
  assert.ok(initial.pair.context.batch_fingerprint);assert.equal(await page.locator("canvas").count(),1);
  const config=await(await page.request.get(`${frontend}/app-config.json`)).json();const api=new URL(config.apiUrl,frontend).href.replace(/\/$/,"");
  const ready=await(await page.request.get(new URL("/health/ready",api).href)).json();assert.equal(ready.ok,true);assert.equal(ready.checks.feature_source.source,"postgres");
  await page.locator('[data-view="scenarios"]').click();checks.push("real postgres/native/ML baseline and one shared map");
  await edit("103",true);const blocked=await calculate(()=>page.locator("#u-save").click());
  assert.equal(scenarioWrites,1);assert.ok(blocked.resultId);assert.ok(!blocked.pair.scenario.comparison.shortest.edge_ids.includes("103"));
  const scenarioId=blocked.pair.context.scenario_id;
  const stored=await(await page.request.get(`${api}/scenarios/${scenarioId}/results/${blocked.resultId}`)).json();assert.deepEqual(stored.response,blocked.pair);
  assert.deepEqual(await(await page.request.get(`${api}/scenarios/${scenarioId}/results/${blocked.resultId}`)).json(),stored);
  checks.push("directed block and immutable result GET");
  const beforeReload=calculations;await page.reload();await page.waitForFunction(()=>document.querySelector("#u-route-status").dataset.state==="historical");
  assert.equal(calculations,beforeReload);assert.equal(scenarioWrites,1);assert.ok((await page.locator("#u-share").inputValue()).includes(blocked.resultId));
  checks.push("reload reads the same saved result without inference or publication");
  await page.locator("#u-use-saved:enabled").waitFor();await calculate(()=>page.locator("#u-use-saved").click());
  await page.waitForFunction(()=>document.querySelector("#u-scenario-status").textContent.includes("Сценарий сохранён"));
  await reset();await edit("103",false,"0");const manual=await calculate(()=>page.locator("#u-save").click());
  const segment=manual.pair.scenario.segments.shortest.find(s=>s.edge_id==="103");assert.ok(segment);assert.equal(segment.manual_risk,0);assert.equal(segment.effective_risk,0);assert.equal(segment.source,"scenario");
  assert.equal(manual.pair.baseline.segments.shortest.find(s=>s.edge_id==="103").manual_risk,null);
  await page.locator("#u-scenario-diagnostics").click();await page.locator("#u-about[open]").waitFor();assert.ok((await page.locator("#u-about-content").innerText()).includes("103"));await page.locator("#u-about-close").click();
  checks.push("manual zero survives UI, HTTP and native trace, with segment diagnostics");
  await reset();await edit("101",true);await edit("107",true);
  const unreachable=await calculate(()=>page.locator("#u-save").click());
  assert.equal(unreachable.pair.scenario.status,"unreachable");
  assert.ok(unreachable.pair.baseline.comparison.shortest.edge_ids.length);
  assert.equal(await page.locator("#u-baseline-group").isVisible(),true);
  assert.equal(await page.locator("#u-comparison-group").isVisible(),false);
  assert.equal(await page.locator("#u-baseline-results .route-card.reference-card").count(),2);
  assert.equal(await page.locator("#u-baseline-results button").count(),0);
  assert.equal(await page.locator("#u-comparison-results .route-card:visible").count(),0);
  assert.match(await page.locator("#u-scenario-status").innerText(),/Маршрут между выбранными точками недостижим/);
  assert.equal(await page.locator("#u-scenario-status").getAttribute("data-state"),"error");
  checks.push("unreachable scenario preserves the noninteractive baseline, reports failure and hides changed-route choices");
  await reset();await page.locator('[data-view="route"]').click();await page.locator("#u-destination-id").fill("1");const zero=await calculate(()=>page.locator("#u-calculate").click());assert.deepEqual(zero.pair.baseline.comparison.shortest.edge_ids,[]);assert.equal(zero.pair.baseline.comparison.shortest.geometry,null);assert.ok((await page.locator("#u-route-results").innerText()).includes("Нулевой маршрут"));checks.push("same-node route invents no geometry");
  for(const width of[320,768,1280]){await page.setViewportSize({width,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);assert.equal(await page.locator("canvas").count(),1);await page.screenshot({path:resolve(output,`workspace-${width}.png`),fullPage:true});}
  assert.deepEqual(errors,[]);await writeFile(resolve(output,"rehearsal.json"),JSON.stringify({status:"ok",frontend,checks,widths:[320,768,1280],scenarioWrites,scenarioId,savedResultId:blocked.resultId,batch:initial.pair.context.batch_fingerprint,graph:initial.pair.context.graph_version},null,2)+"\n");
  console.log(`Unified browser rehearsal: ${checks.length} checks; ${output}`);
}catch(error){await writeFile(resolve(output,"failure.json"),JSON.stringify({error:error.stack,checks,lastPair},null,2));await page.screenshot({path:resolve(output,"failure.png"),fullPage:true}).catch(()=>{});throw error;}finally{await browser.close();}
