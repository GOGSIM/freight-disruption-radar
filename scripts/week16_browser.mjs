// Existing workflow entrypoint, updated for the W17 unified UI. Historical W16
// inventories/reports remain unchanged; this script verifies the supplied report.
import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile,rm} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const report=JSON.parse(await readFile(process.argv[2],'utf8'));assert.equal(report.status,'ok');assert.equal(report.database_checked,true);
const frontend=process.env.W16_FRONTEND_URL||'http://localhost:8080',api=process.env.W16_API_URL||'http://localhost:8000';
const output=resolve(process.env.W16_BROWSER_OUTPUT||'data/processed/week16-browser');await mkdir(output,{recursive:true});await rm(`${output}/report.json`,{force:true});
const {chromium}=await import(process.env.W16_PLAYWRIGHT_MODULE?pathToFileURL(resolve(process.env.W16_PLAYWRIGHT_MODULE)).href:'playwright');
const browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});const errors=[],results=[];
try{
 const page=await browser.newPage();page.setDefaultTimeout(60000);page.on('pageerror',e=>errors.push(e.message));
 await page.route('https://tile.openstreetmap.org/**',r=>r.fulfill({status:200,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP48u3TfwAJmgPc6DbQKgAAAABJRU5ErkJggg==','base64')}));
 const options=await(await page.request.get(`${api}/api/v1/exposure/options`)).json();const q=report.mvp.query;
 assert.ok(options.freight_periods.some(p=>String(p.freight_release_id)===q.freight_release_id&&p.period_start===q.period_start&&p.period_end===q.period_end));
 const number=async label=>Number((await page.locator('#u-analytics-slot .analytics-kpi').filter({hasText:label}).locator('strong').innerText()).replace(/[^\d.,-]/g,'').replace(',','.'));
 const geometry=async()=>{await page.locator('#u-map canvas').waitFor();await page.waitForFunction(()=>document.querySelector('#u-map').dataset.layersState==='ready');assert.equal(await page.locator('canvas').count(),1);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);};
 for(const width of[320,768,1280]){
  await page.setViewportSize({width,height:900});const query=new URLSearchParams({pack:'dev-mini',view:'analytics',...q});await page.goto(`${frontend}/?${query}`);
  await page.locator('#u-analytics-slot .analytics-kpis').waitFor();await geometry();assert.equal(await number('Всего грузов'),report.mvp.tonnage);assert.equal(await number('Затронуто грузов'),report.mvp.exposed);assert.equal(await number('Затронутых переходов'),report.mvp.affected_edges);assert.match(await page.locator('#u-provenance').innerText(),/синтетич/);await page.screenshot({path:`${output}/mvp-${width}.png`,fullPage:true});
  await page.goto(`${frontend}/international.html`);await page.locator('#u-analytics-slot .analytics-kpis').waitFor();await geometry();assert.equal(await number('Грузопоток EU'),report.eu.tonnage);assert.match(await page.locator('#u-analytics-slot').innerText(),/Нет данных \(NULL\)/);
  await page.locator('#u-about-open').click();for(const [key,id]of Object.entries(report.eu.release_ids))assert.ok((await page.locator('#u-about-content').innerText()).includes(`"${key}": "${id}"`));await page.locator('#u-about-close').click();await page.screenshot({path:`${output}/eu-${width}.png`,fullPage:true});results.push({width,mvp:'ok',eu:'ok'});
 }
 assert.deepEqual(errors,[]);await writeFile(`${output}/report.json`,JSON.stringify({status:'ok',checked_at:new Date().toISOString(),browser:browser.version(),freeze_sha256:report.freeze_sha256,results},null,2)+'\n','utf8');
}finally{await browser.close();}
