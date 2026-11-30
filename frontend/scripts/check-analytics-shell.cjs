// Integration check on the built W17 shell with deterministic API answers.
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const assert = require('node:assert/strict');
const dist = path.resolve(__dirname, '../dist');
const out = path.resolve(process.env.ANALYTICS_SCREENSHOT_DIR || '/tmp/fdr-shell');
fs.mkdirSync(out, {recursive: true});
const eu={data_pack:'eu-nl-de-be-2024',period_start:'2024-01-01',period_end:'2025-01-01',monetary_value:null,currency_code:null,risk_available:false,total_tonnage:44,release_ids:{freight:'1',hazards:'2',boundaries:'3'},commodities:[{code:'agriculture',name:'Agriculture',tonnage:31},{code:'food',name:'Food',tonnage:13}],layers:{zones:{type:'FeatureCollection',total:1,truncated:false,features:[{type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[[[4,50],[5,50],[5,51],[4,50]]]}}]},hazards:{type:'FeatureCollection',total:1,truncated:false,features:[{type:'Feature',properties:{source_record_id:'test-event'},geometry:{type:'Point',coordinates:[5,51]}}]}}};
const query={run_id:'1',freight_release_id:'2',assignment_version:'dev-mini-shortest-v1',period_start:'2026-01-01',period_end:'2027-01-01'};
const snapshot={context:{run_id:'1',hazard_id:'9',hazard_key:'flood',graph_version:'dev-mini-v1',impact_version:'i1',network_release_id:'3',routing_data_pack:null,network_provenance:'synthetic',hazard_provenance:'synthetic',freight_provenance:'synthetic'},exposure:{...query,temporal_overlap:true,commodities:[{commodity_id:'1',commodity:'Food',total_flows:3,assigned_flows:2,exposed_flows:1,total_tonnage:175,exposed_tonnage:100}]},layers:Object.fromEntries(['roads','hazards','freight','affected','load'].map(k=>[k,{type:'FeatureCollection',features:[],total:0,truncated:false}])),routes:[],routes_truncated:false};
const demo='dev-mini', houston='osm-houston-downtown', europe='eu-nl-de-be-2024';
const realRoads = process.env.EU_ROADS_GZIP ? fs.readFileSync(process.env.EU_ROADS_GZIP) : null;
const demoRoads = JSON.parse(fs.readFileSync(path.join(dist,'roads-preview.json')));
const coverage = JSON.parse(fs.readFileSync(path.join(dist,'shared-map-coverage.json')));
const bounds = Object.fromEntries(coverage.features.filter(f=>f.properties.kind==='declared_search_bbox').map(f=>{
  const points=f.geometry.coordinates[0], xs=points.map(p=>p[0]), ys=points.map(p=>p[1]);
  return [f.properties.data_pack,{version:f.properties.graph_version,bbox:[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]}];
}));
const ready = {state:'ready',reasons:[]};
const demoSearch=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../../contracts/drafts/examples/w17-geocoding-demo-search.json')));
function capabilities(pack) {
  const {version,bbox}=bounds[pack];
  return {id:pack,ready:true,graph:{graph_version:version,network_release_id:'3',policy_version:null},
    coverage:{bbox,kind:{[demo]:'synthetic',[houston]:'extract',[europe]:'major-road-corridor'}[pack],synthetic:pack===demo,note:'Fixture'},
    endpoint_policy:{version:'test-v1',status:'active',max_snap_distance_m:pack===europe?1000:500,destination_mode:pack===europe?'arrival-state-set':'node'},
    capabilities:{routing:ready,analytics:ready,ml:ready,geocoding:{...ready,provider:'demo-catalog',mode:'explicit-search'},
      scenarios:{read:ready,write:ready,blocking:ready,manual_risk:ready}}};
}
let euReady=false, databaseNetwork='3';
snapshot.layers.freight = {type:'FeatureCollection',total:1,truncated:false,features:[{
  type:'Feature',properties:{zone_id:'11'},geometry:{type:'Polygon',coordinates:[[[-95.38,29.74],[-95.36,29.74],[-95.36,29.75],[-95.38,29.74]]]},
}]};
const roadsCalls = [];
const mime={'.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.html':'text/html','.json':'application/json','.geojson':'application/geo+json'};
function json(res, value, status=200) {res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(value));}
const server=http.createServer((req,res)=>{
  const url=new URL(req.url,'http://localhost');
  const name=url.pathname;
  if (name.endsWith('/capabilities')) return json(res,capabilities(name.split('/').at(-2)));
  if (name==='/api/v1/roads') {
    const pack=url.searchParams.get('data_pack');
    roadsCalls.push(pack);
    if (pack===europe&&realRoads) {
      res.writeHead(200,{'Content-Type':'application/json','Content-Encoding':'gzip','Content-Length':realRoads.length,'Server-Timing':'fixture;dur=0'});
      return res.end(realRoads);
    }
    return json(res,pack===demo?demoRoads:{type:'FeatureCollection',graph_version:bounds[pack].version,features:[]});
  }
  if (name==='/api/v1/geocoding/search') return json(res,demoSearch);
  if (name==='/api/v1/international') return json(res,euReady?eu:{detail:'not prepared'},euReady?200:409);
  if (name==='/api/v1/impacts') return json(res,[{run_id:'1',event:'dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD',graph_version:'dev-mini-v1',network_release_id:'3',impact_version:'i1',provenance_kind:'synthetic'}]);
  if (name==='/api/v1/exposure/options') return json(res,{freight_periods:[{...query,provenance_kind:'synthetic'}],assignment_versions:[{assignment_version:'dev-mini-shortest-v1',network_release_id:'3',graph_version:'dev-mini-v1'}]});
  if (name==='/api/v1/mvp') {
    assert.deepEqual(Object.fromEntries(url.searchParams),query);
    return json(res,{...snapshot,context:{...snapshot.context,network_release_id:databaseNetwork}});
  }
  const file=path.resolve(dist,'.'+(name==='/'?'/index.html':name));
  if (!file.startsWith(dist+path.sep)) return res.writeHead(403).end();
  try {res.setHeader('Content-Type',mime[path.extname(file)]||'application/octet-stream');res.end(fs.readFileSync(file));}
  catch {res.writeHead(404).end();}
});
(async()=>{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE?{executablePath:process.env.CHROMIUM_EXECUTABLE}:{}),args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
    const page=await browser.newPage({viewport:{width:1280,height:900}});
    const errors=[],posts=[],foreign=[];
    const origin='http://127.0.0.1:'+server.address().port;
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if (r.method()==='POST') posts.push(r.url());if (!r.url().startsWith(origin)&&!r.url().startsWith('https://tile.openstreetmap.org/')&&!r.url().startsWith('blob:')&&!r.url().startsWith('data:')) foreign.push(r.url());});
    await page.addInitScript(()=>{
      window.longTasks=[];
      const json=Response.prototype.json;
      Response.prototype.json=async function() {
        if(!this.url.includes('/roads?data_pack=eu-')) return json.call(this);
        const start=performance.now(), value=await json.call(this);
        window.euBodyParseMs=performance.now()-start;
        return value;
      };
      new PerformanceObserver(list=>window.longTasks.push(...list.getEntries().map(e=>({start:e.startTime,duration:e.duration})))).observe({type:'longtask',buffered:true});
    });
    page.setDefaultTimeout(12000);
    let allowTiles=false;
    const tile=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAACklEQVR4nGMAAQAABQABDQottAAAAABJRU5ErkJggg==','base64');
    await page.route('https://tile.openstreetmap.org/**',r=>allowTiles?r.fulfill({contentType:'image/png',body:tile}):r.abort());
    await page.goto(origin+'/?measure=1');
    const panel=page.locator('#u-analytics-slot');
    const selectPack=pack=>page.locator('[data-pack="'+pack+'"]').click();
    const selectView=mode=>page.locator('[data-view="'+mode+'"]').click();
    await page.locator('canvas.maplibregl-canvas').waitFor();
    await page.waitForFunction(()=>document.querySelector('#u-map').dataset.roadsState==='ready');
    await page.locator('#u-retry-map').waitFor();
    assert.equal(await page.locator('canvas.maplibregl-canvas').count(),1);
    assert.ok(await page.getByRole('link',{name:'OpenStreetMap contributors'}).count());
    allowTiles=true;
    await page.locator('#u-retry-map').click();
    await page.locator('[data-legend="demoNodes"]').waitFor();
    await page.locator('#u-demo-example').click();
    assert.equal(await page.locator('#u-origin-lat').inputValue(),'29.75');
    assert.equal(await page.locator('#u-origin-lon').inputValue(),'-95.4');
    assert.equal(await page.locator('#u-destination-lon').inputValue(),'-95.34');
    await page.locator('#u-origin-mode').selectOption('address');
    await page.locator('#u-destination-mode').selectOption('address');
    const originInput=page.locator('#u-origin-text');
    await originInput.fill(demoSearch.query);
    await originInput.press('Enter');
    await page.getByRole('option',{name:/Учебный терминал A/}).click();
    await page.locator('#u-origin-status').getByText(/Выбран:.*синтетический/).waitFor();
    await page.locator('#u-origin-clear').click();
    await selectView('analytics');
    const event=panel.getByLabel('Расчёт события',{exact:true});
    const assignments=panel.getByLabel('Назначения маршрутов',{exact:true});
    await event.getByRole('option',{name:'Подтопление в Хьюстоне',exact:true}).waitFor({state:'attached'});
    assert.equal(await assignments.locator('option:checked').textContent(),'Учебные кратчайшие маршруты');
    assert.equal(await assignments.inputValue(),'dev-mini-shortest-v1');
    await panel.getByRole('button',{name:'Показать снимок'}).click();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    assert.match(await panel.locator('[data-metrics]').innerText(),/175 т/);
    assert.match(await page.locator('#u-map-metrics').innerText(),/100 т/);
    assert.equal(new URL(page.url()).searchParams.get('run_id'),'1');
    assert.equal(new URL(page.url()).searchParams.get('assignment_version'),'dev-mini-shortest-v1');
    await page.reload();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    assert.equal(await assignments.inputValue(),'dev-mini-shortest-v1');
    assert.equal(await page.locator('[data-layer=freight]').isEnabled(),true);
    databaseNetwork='77';
    await panel.getByRole('button',{name:'Обновить данные'}).click();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    assert.equal(await page.locator('[data-layer=freight]').isEnabled(),false);
    assert.equal(await page.locator('[data-legend=freight]').isVisible(),false);
    databaseNetwork='3';
    const source=panel.getByLabel('Источник Демо',{exact:true});
    await source.selectOption('fixture');
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    await panel.getByLabel('Товар',{exact:true}).selectOption('FOOD');
    assert.match(await page.locator('#u-map-metrics').innerText(),/90\s000 т/);
    await panel.getByRole('button',{name:'Открыть подробные таблицы'}).click();
    assert.equal(await panel.locator('tbody tr').count(),1);
    assert.match(await panel.locator('tbody').innerText(),/90\s000/);
    await page.keyboard.press('Escape');
    assert.equal(await panel.locator('dialog').isVisible(),false);
    await selectView('scenarios');
    assert.equal(await page.locator('[data-legend=freight]').isVisible(),false);
    await selectView('analytics');
    assert.equal(await panel.getByLabel('Товар',{exact:true}).inputValue(),'FOOD');
    const switchLayer=page.locator('[data-layer=freight]');
    if (!(await switchLayer.isVisible())) await page.locator('.layer-control summary').click();
    await switchLayer.uncheck();
    assert.equal(await page.locator('[data-legend=freight]').isVisible(),false);
    await switchLayer.check();
    assert.equal(await page.locator('[data-legend=freight]').isVisible(),true);
    await selectPack(houston);
    await panel.getByText(/согласованная аналитика грузов не предоставлена/).waitFor();
    assert.equal(await page.locator('#u-map-metrics .map-metric').count(),0);
    await selectPack(europe);
    await panel.getByText(/требуется полный bootstrap/).waitFor();
    assert.equal(await page.locator('#u-map-metrics .map-metric').count(),0);
    euReady=true;
    await panel.getByRole('button',{name:'Обновить данные'}).click();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    await panel.getByLabel('Товар',{exact:true}).selectOption('food');
    assert.match(await page.locator('#u-map-metrics').innerText(),/13 т/);
    assert.match(await page.locator('#u-map-metrics').innerText(),/Нет данных/);
    await panel.getByRole('button',{name:'Открыть подробные таблицы'}).click();
    await panel.getByLabel('Таблица',{exact:true}).selectOption('events');
    assert.match(await panel.locator('tbody').innerText(),/Центроид/);
    await page.keyboard.press('Escape');
    let performance=null;
    if(realRoads) {
      await page.waitForFunction(()=>document.querySelector('#u-map').dataset.roadsState==='ready',{},{timeout:45000});
      performance=await page.evaluate(()=>{
        const req=performance.getEntriesByType('resource').find(e=>e.name.includes('/roads?data_pack=eu-'));
        const map=document.querySelector('#u-map').dataset;
        const long=window.longTasks.filter(t=>t.start>=req.responseEnd-1).map(t=>t.duration);
        return {transferBytes:req.encodedBodySize,decodedBytes:req.decodedBodySize,fetchMs:req.responseEnd-req.fetchStart,
          readyMs:Number(map.roadsReadyMs),submitMs:Number(map.roadsSubmitMs),bodyAndParseMs:Math.round(window.euBodyParseMs),maxLongTaskMs:Math.max(0,...long)};
      });
    }
    const warmSwitchMs=[];
    const measureWarm=async mode=>{
      await selectView(mode);
      await page.waitForFunction(mode=>document.querySelector('#u-app').dataset.measuredView===mode,mode);
      warmSwitchMs.push(Number(await page.locator('#u-app').getAttribute('data-view-switch-ms')));
    };
    for(const mode of ['route','scenarios','analytics']) await measureWarm(mode);
    for(const pack of [europe,houston,demo]) {
      await selectPack(pack);
      for(const mode of ['route','scenarios','analytics']){
        await selectView(mode);
        await page.locator('#u-'+mode+'-view').waitFor();
        if (mode==='analytics') await panel.getByText(pack===europe?'Данные загружены.':pack===demo?'Данные загружены.':/аналитика грузов не предоставлена/).waitFor();
        assert.equal(await page.locator('canvas.maplibregl-canvas').count(),1);
        await page.screenshot({path:path.join(out,pack+'-'+mode+'.jpg'),quality:80});
      }
    }
    await page.goto(origin+'/international.html');
    await page.waitForURL(url=>url.searchParams.get('pack')===europe&&url.searchParams.get('view')==='analytics');
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    for(const width of [768,390,320]){
      await page.setViewportSize({width,height:900});
      await page.waitForTimeout(180);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.screenshot({path:path.join(out,'eu-analytics-'+width+'.jpg'),quality:80});
    }
    assert.equal(roadsCalls.filter(p=>p===europe).length,2,'warm view/pack navigation reuses EU roads until a full page load');
    let cold=null;
    if(realRoads) {
      await page.setViewportSize({width:1280,height:900});
      const cdp=process.env.EU_CPU_PROFILE ? await page.context().newCDPSession(page) : null;
      if (cdp) {
        await cdp.send('Performance.enable');
        await cdp.send('Profiler.enable');
        await cdp.send('Profiler.start');
      }
      await page.goto(origin+'/?measure=1&pack='+europe+'&view=route');
      await page.waitForFunction(()=>document.querySelector('#u-map').dataset.roadsState==='preparing');
      const input=page.locator('#u-origin-text'), started=Date.now();
      await input.fill('Rotterdam');
      const inputMs=Date.now()-started;
      await page.waitForFunction(()=>document.querySelector('#u-map').dataset.roadsState==='ready',{},{timeout:60000});
      cold=await page.evaluate(()=>{
        const map=document.querySelector('#u-map').dataset;
        return {features:Number(map.roadsFeatures), maxLongTaskMs:Math.max(0,...window.longTasks.map(t=>t.duration)),
          readyMs:Number(map.roadsReadyMs),submitMs:Number(map.roadsSubmitMs)};
      });
      cold.inputMs=inputMs;
      if (cdp) {
        const {profile}=await cdp.send('Profiler.stop');
        const {metrics}=await cdp.send('Performance.getMetrics');
        const navigationStart=metrics.find(metric=>metric.name==='NavigationStart')?.value;
        const timings=await page.evaluate(()=>({
          longTasks:window.longTasks,
          roads:performance.getEntriesByType('resource').find(e=>e.name.includes('/roads?'))?.toJSON(),
        }));
        fs.writeFileSync(path.join(out,'eu-cold.cpuprofile'),JSON.stringify(profile));
        fs.writeFileSync(path.join(out,'eu-cold-timings.json'),JSON.stringify({navigationStart,...timings,cold}));
        await cdp.detach();
      }
      assert.equal(cold.features,162787);
    }
    assert.deepEqual(errors,[]);assert.deepEqual(posts,[]);assert.deepEqual(foreign,[]);
    console.log(JSON.stringify({result:'pass',roadsCalls,performance,cold,warmSwitchMs}));
  }finally {await browser?.close();await new Promise(resolve=>server.close(resolve));}
})().catch(e=>{console.error(e);process.exitCode=1;});
