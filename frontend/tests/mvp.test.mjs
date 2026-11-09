import test from 'node:test';
import assert from 'node:assert/strict';
import {totals,validateSnapshot,riskCollection,installMvpLayers,mapDataNote} from '../src/features/mvp/mvp.js';
const row={commodity_id:'1',commodity:'Food',total_flows:3,assigned_flows:2,exposed_flows:2,total_tonnage:175,exposed_tonnage:150};
const query={run_id:'1',freight_release_id:'2',assignment_version:'v1',period_start:'2026-01-01',period_end:'2027-01-01'};
function data(){return {context:{run_id:'1',hazard_id:'9',hazard_key:'flood',graph_version:'g1',impact_version:'i1',network_release_id:'3',routing_data_pack:'pack'},exposure:{...query,temporal_overlap:true,commodities:[row]},layers:Object.fromEntries(['roads','hazards','freight','affected','load'].map(k=>[k,{type:'FeatureCollection',features:[],total:0,truncated:false}])),routes:[],routes_truncated:false};}
const edge={type:'Feature',properties:{edge_id:'9007199254740993'},geometry:{type:'LineString',coordinates:[[0,0],[1,1]]}};
test('map note identifies synthetic data without labeling real data synthetic',()=>{
  assert.match(mapDataNote({network_provenance:'synthetic',hazard_provenance:'external',freight_provenance:'external'}),/Учебная схема/);
  assert.match(mapDataNote({network_provenance:'external',hazard_provenance:'external',freight_provenance:'external'}),/источников/);
});
test('summary deduplicates by API commodity totals and exposes missing coverage',()=>{assert.deepEqual(totals(data().exposure),{tonnage:175,exposed:150,flows:3,assigned:2});assert.throws(()=>totals({temporal_overlap:true,commodities:[row,row]}));});
test('snapshot refuses different selection, malformed geometry and hidden truncation',()=>{assert.equal(validateSnapshot(data(),query).context.graph_version,'g1');for(const key of Object.keys(query)){const d=data();d.exposure[key]='other';assert.throws(()=>validateSnapshot(d,query));}const d=data();d.layers.roads={type:'FeatureCollection',features:[edge],total:2,truncated:false};assert.throws(()=>validateSnapshot(d,query));d.layers.roads.truncated=true;validateSnapshot(d,query);d.layers.roads.features=[{...edge,geometry:{type:'Point',coordinates:[181,0]}}];assert.throws(()=>validateSnapshot(d,query));});
test('risk layer preserves bigint IDs and rejects wrong event/version and unknown edges',()=>{const d=data();d.layers.roads.features=[edge];const batch={data_pack:'pack',hazard_id:'flood',graph_version:'g1',impact_version:'i1',model_version:'model',edge_risks:[{edge_id:edge.properties.edge_id,probability:.6}]};assert.equal(riskCollection(batch,d).features[0].properties.edge_id,edge.properties.edge_id);for(const changes of [{hazard_id:'other'},{graph_version:'other'},{impact_version:'other'},{data_pack:'other'},{edge_risks:[{edge_id:'2',probability:.2}]},{edge_risks:[{edge_id:edge.properties.edge_id,probability:NaN}]},{edge_risks:[...batch.edge_risks,...batch.edge_risks]}])assert.throws(()=>riskCollection({...batch,...changes},d));});
test('installs all MVP layers with distinct sources and both route variants',()=>{const sources=new Set(),layers=[];installMvpLayers({addSource(id){assert.ok(!sources.has(id));sources.add(id);},addLayer(layer){assert.ok(sources.has(layer.source));layers.push(layer);}});assert.equal(sources.size,7);for(const id of ['roads','freight','load','hazard-area','affected','risk','shortest','safest'])assert.ok(layers.some(l=>l.id===id));});
test('DB snapshots without verified ML identity reject even matching legacy predictions',()=>{
  for(const release of ['release-old','release-new']){
    const d=data();d.context.routing_data_pack=null;d.context.hazard_source_release_id=release;
    const batch={data_pack:null,hazard_id:'flood',graph_version:'g1',impact_version:'i1',model_version:'model',edge_risks:[]};
    assert.throws(()=>riskCollection(batch,d),/ML-контекст/);
  }
});
test('unverified DB context never sends ML requests after selection changes or direct compare',async()=>{
  const {mountMvp}=await import('../src/features/mvp/mvp.js');
  class Element {
    constructor(){this.value='';this.style={};this.handlers={};}
    replaceChildren(){this.value='';}
    append(child){if(!this.value)this.value=child.value??'';}
    setAttribute(){}
    addEventListener(name,handler){this.handlers[name]=handler;}
  }
  const elements=new Map();const get=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);};
  const doc={getElementById:get,querySelector:get,querySelectorAll:()=>[],createElement:()=>new Element()};
  const requests=[];const d=data();d.context.routing_data_pack=null;d.context.routing_unavailable_reason='Выпуск события не подтверждён';
  d.routes=[{assignment_id:'r',origin:'A',destination:'B',origin_node_id:'1',destination_node_id:'2'}];
  const app=await mountMvp(doc,async(url,options)=>{
    requests.push([url,options]);let value;
    if(url.includes('mvp-config'))value={apiUrl:'/api/v1'};
    else if(url.includes('/impacts?'))value=[{run_id:'1',network_release_id:'3',graph_version:'g1'}];
    else if(url.includes('/exposure/options'))value={freight_periods:[query],assignment_versions:[{network_release_id:'3',graph_version:'g1',assignment_version:'v1'}]};
    else if(url.includes('/mvp?'))value=d;
    else throw Error('Unexpected request');
    return {ok:true,json:async()=>value};
  });
  await app.show();assert.equal(get('compare').disabled,true);assert.match(get('route-status').textContent,/Выпуск/);
  get('route').handlers.change();get('lambda').value='1';get('lambda').handlers.input();
  assert.equal(get('compare').disabled,true);await app.compare();
  assert.equal(requests.filter(([,options])=>options.method==='POST').length,0);
  assert.equal(get('total').textContent,'175 т');
});
