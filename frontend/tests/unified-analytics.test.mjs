import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {demoModel,euModel,databaseModel,selectDatabaseCatalog,createAnalyticsController} from '../src/features/unified-analytics/analytics-model.js';
const fixture=JSON.parse(await readFile(new URL('../../contracts/examples/freight-flows-preview.json',import.meta.url),'utf8'));
const zones=JSON.parse(await readFile(new URL('../../data/sample/dev-mini/freight_zones.geojson',import.meta.url),'utf8'));
const eu=()=>({data_pack:'eu-nl-de-be-2024',period_start:'2024-01-01',period_end:'2025-01-01',monetary_value:null,currency_code:null,risk_available:false,total_tonnage:44,
release_ids:{freight:'1',hazards:'2',boundaries:'3'},commodities:[{code:'agriculture',name:'Agriculture',tonnage:31},{code:'food',name:'Food',tonnage:13}],
layers:{zones:{type:'FeatureCollection',total:1,truncated:false,features:[{type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[[[4,50],[5,50],[5,51],[4,50]]]}}]},hazards:{type:'FeatureCollection',total:1,truncated:false,features:[{type:'Feature',properties:{source_record_id:'event'},geometry:{type:'Point',coordinates:[5,51]}}]}}});
const query={run_id:'1',freight_release_id:'2',assignment_version:'v1',period_start:'2026-01-01',period_end:'2027-01-01'};
const db=()=>({context:{run_id:'1',hazard_id:'9',hazard_key:'flood',graph_version:'dev-mini-v1',impact_version:'i1',network_release_id:'3',routing_data_pack:null,network_provenance:'synthetic',hazard_provenance:'synthetic',freight_provenance:'synthetic'},
exposure:{...query,temporal_overlap:true,commodities:[{commodity_id:'1',commodity:'Food',total_flows:3,assigned_flows:2,exposed_flows:1,total_tonnage:175,exposed_tonnage:100}]},layers:Object.fromEntries(['roads','hazards','freight','load','affected'].map(k=>[k,{type:'FeatureCollection',features:[],total:0,truncated:false}])),routes:[],routes_truncated:false});
const response=data=>({ok:true,json:async()=>data});
test('demo filters synchronize totals, table, chart and map zone tonnage',()=>{
 const m=demoModel(fixture,{commodity:'FOOD'},zones);assert.equal(m.rows.length,1);assert.equal(m.metrics[1].value,90000);assert.equal(m.chart[0].value,90000);
 assert.equal(m.collections.analytics.features.reduce((s,f)=>s+f.properties.outbound_tonnage,0),90000);
 const d=structuredClone(fixture);d.flows[0].value_usd=null;assert.equal(demoModel(d).metrics[2].value,null);
 const empty=demoModel(fixture,{origin:'missing'},zones);assert.equal(empty.rows.length,0);assert.equal(empty.metrics[1].value,0);
});
test('EU preserves fixed period, NULL money, subset provenance and unfiltered centroids',()=>{
 const m=euModel(eu(),{commodity:'food'});assert.equal(m.metrics[0].value,13);assert.equal(m.rows[0][1],13);assert.equal(m.metrics[1].value,null);assert.equal(m.metrics[2].value,1);assert.match(m.notes.join(' '),/бельгийских/);assert.match(m.notes.join(' '),/центроидами/);
 const bad=eu();bad.monetary_value=0;assert.throws(()=>euModel(bad));
});
test('DB non-overlap is unknown exposure, coverage is assigned flows and truncated maps are disclosed',()=>{
 const d=db();d.exposure.temporal_overlap=false;d.layers.load.total=2001;d.layers.load.truncated=true;
 const m=databaseModel(d,query);assert.equal(m.metrics[1].value,null);assert.equal(m.rows[0][5],null);assert.equal(m.metrics[2].value,200/3);assert.match(m.notes.join(' '),/сокращена/);
 const filtered=databaseModel(d,query,{commodity:'1'});assert.equal(filtered.collections.loads.features.length,0);assert.match(filtered.notes.join(' '),/скрыты/);
});
test('DB rejects wrong pack graph, unverified ML context, source mixing and selection drift',()=>{
 for(const mutate of [d=>d.context.graph_version='eu-v2',d=>d.context.routing_data_pack='dev-mini',d=>d.context.freight_provenance='external',d=>d.exposure.freight_release_id='99']){const d=db();mutate(d);assert.throws(()=>databaseModel(d,query));}
});
test('catalog restricts Demo to matching graph and synthetic periods/runs',()=>{
 const c=selectDatabaseCatalog([{run_id:'1',graph_version:'dev-mini-v1',provenance_kind:'synthetic'},{run_id:'2',graph_version:'eu',provenance_kind:'external'}],{freight_periods:[{provenance_kind:'synthetic'},{provenance_kind:'external'}],assignment_versions:[{graph_version:'dev-mini-v1'},{graph_version:'eu'}]},'dev-mini-v1');
 assert.equal(c.runs.length,1);assert.equal(c.periods.length,1);assert.equal(c.versions.length,1);
});
test('HTTP 409 is unavailable EU and never falls back to fixtures; Houston does not fetch',async()=>{
 const calls=[],states=[];const c=createAnalyticsController({render:s=>states.push(s),fetcher:async url=>{calls.push(url);return{ok:false,status:409};}});
 await c.load({pack:'eu-nl-de-be-2024'});assert.equal(states.at(-1).state,'unavailable');assert.match(states.at(-1).message,/bootstrap/);assert.deepEqual(calls,['/api/v1/international']);
 await c.load({pack:'osm-houston-downtown'});assert.equal(calls.length,1);assert.equal(states.at(-1).model,null);c.dispose();
});
test('late EU response cannot overwrite changed territory or disposed view',async()=>{
 const pending=[],states=[];const c=createAnalyticsController({render:s=>states.push(s),fetcher:()=>new Promise(r=>pending.push(r))});
 const first=c.load({pack:'eu-nl-de-be-2024'});await c.load({pack:'osm-houston-downtown'});const n=states.length;pending[0](response(eu()));await first;assert.equal(states.length,n);
 const last=c.load({pack:'eu-nl-de-be-2024'});c.dispose();const count=states.length;pending[1](response(eu()));await last;assert.equal(states.length,count);
});
test('reload clears previous model immediately; database reads never send POST',async()=>{
 const calls=[],states=[];let fail=false;const c=createAnalyticsController({render:s=>states.push(s),fetcher:async(url,opts)=>{calls.push([url,opts]);return fail?{ok:false,status:503}:response(db());}});
 await c.load({pack:'dev-mini',graphVersion:'dev-mini-v1',mode:'database',query});assert.equal(states.at(-1).state,'ready');fail=true;
 await c.load({pack:'dev-mini',graphVersion:'dev-mini-v1',mode:'database',query});assert.equal(states.at(-2).model,null);assert.equal(states.at(-1).state,'error');assert.ok(calls.every(([,o])=>!o.method||o.method==='GET'));
});

const networkFailures = {
  'before headers': () => { throw new TypeError('Failed to fetch'); },
  'while reading an HTTP 200 body': () => new Response(new ReadableStream({
    start(stream) { stream.enqueue(new TextEncoder().encode('{"context":')); },
    pull(stream) { stream.error(new TypeError('terminated')); },
  }), {status:200,headers:{'Content-Type':'application/json'}}),
};

for (const [phase, fail] of Object.entries(networkFailures)) {
  test(`network failure ${phase} shows a retry message and a later reload recovers`, async () => {
    const states = [];
    let unavailable = false;
    const controller = createAnalyticsController({
      render: state => states.push(state),
      fetcher: async () => unavailable ? fail() : response(db()),
    });
    const selection = {pack:'dev-mini',graphVersion:'dev-mini-v1',mode:'database',query};
    await controller.load(selection);
    assert.equal(states.at(-1).state, 'ready');
    unavailable = true;
    await controller.load(selection);
    assert.deepEqual(states.at(-1), {
      state: 'error',
      model: null,
      message: 'Не удалось загрузить данные. Проверьте подключение и нажмите «Обновить данные».',
    });
    unavailable = false;
    await controller.load(selection);
    assert.equal(states.at(-1).state, 'ready');
    controller.dispose();
  });
}
