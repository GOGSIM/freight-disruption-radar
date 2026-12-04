import test from 'node:test';
import assert from 'node:assert/strict';
import {createApi,getRoadIndex,getRoadTimings} from '../src/app/unified/api.js';
import {isValidatedRoadLayer,prepareRoadLayer,validateRoadLayer} from '../src/features/shared-map/road-layer.js';

const makeRoads=()=>({type:'FeatureCollection',graph_version:'large-v1',features:Array.from({length:10001},(_,i)=>({type:'Feature',properties:{edge_id:String(i-5000)},geometry:{type:'LineString',coordinates:[[4,50],[5,51]]}}))});
const caps={graph:{graph_version:'large-v1',network_release_id:'1'}};

test('explicit invalidation refetches only that pack and never republishes an older in-flight snapshot',async()=>{
  let releaseOld,requests=0;
  const delayed=new Promise(resolve=>{releaseOld=resolve;});
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:async()=>{
    requests++; if(requests===1)return delayed;
    const data=makeRoads();data.features.length=1;return new Response(JSON.stringify(data));
  }});
  const old=api.roads('test',caps);const rejected=assert.rejects(old,/отменена/);
  const other=await api.roads('other',caps);
  api.invalidateRoads('test');
  const fresh=await api.roads('test',caps);
  const stale=makeRoads();stale.features.length=2;releaseOld(new Response(JSON.stringify(stale)));
  await rejected;
  assert.equal(await api.roads('test',caps),fresh);assert.equal(fresh.features.length,1);
  assert.equal(await api.roads('other',caps),other);assert.equal(requests,3);
});

test('a missing graph version never grants a validation proof to unvalidated geometry',async()=>{
  const data={type:'FeatureCollection',features:[{type:'Feature',properties:{edge_id:'broken'},geometry:null}]};
  assert.equal(isValidatedRoadLayer(data),false);
  await assert.rejects(validateRoadLayer(data),/road collection|graph version/);
});
test('large API snapshot validates and indexes in cancellable batches, then reuses immutable reference',async()=>{
  const data=makeRoads();let requests=0;
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:async()=>{requests++;return new Response(JSON.stringify(data));}});
  const phases=[];const roads=await api.roads('test',caps,undefined,p=>phases.push(p.phase));
  assert.equal(getRoadIndex(roads).size,10001);assert.ok(getRoadIndex(roads).has('-1'));assert.ok(getRoadIndex(roads).has('0'));
  assert.equal(isValidatedRoadLayer(roads),true);assert.ok(phases.includes('validation'));assert.ok(phases.includes('index'));
  assert.equal(await api.roads('test',caps),roads);assert.equal(requests,1);
  const timings=getRoadTimings(roads);assert.ok(Object.isFrozen(timings));
  for(const field of ['headersMs','bodyDecodeParseMs','validationFreezeMs','indexMs'])assert.ok(Number.isFinite(timings[field]) && timings[field]>=0);
  const stamped={...roads,data_pack:'test'};assert.equal(isValidatedRoadLayer(stamped),true);
  const blob=await prepareRoadLayer(stamped,()=>true,async()=>{});assert.deepEqual(JSON.parse(await blob.text()),stamped);
});
test('an aborted large load publishes neither a partial index nor a cached result',async()=>{
  const data=makeRoads();let requests=0;
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:async()=>{requests++;return new Response(JSON.stringify(data));}});
  const active=new AbortController();
  await assert.rejects(api.roads('test',caps,active.signal,p=>{if(p.phase==='index')active.abort();}),/отменена/);
  const result=await api.roads('test',caps);assert.equal(getRoadIndex(result).size,10001);assert.equal(requests,2);
});
test('cross-batch duplicate IDs, invalid geometry and graph drift never enter the API cache',async()=>{
  for(const corrupt of [d=>{d.features[9000].properties.edge_id=d.features[0].properties.edge_id;},d=>{d.features[9000].geometry.coordinates[0][0]=181;},d=>{d.graph_version='wrong-v1';}]){
    const data=makeRoads();corrupt(data);const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:async()=>new Response(JSON.stringify(data))});
    await assert.rejects(api.roads('test',caps));
  }
});

for (const size of [1,10001]) test(`validation proof pins coordinates, IDs and the collection binding (${size} roads)`,async()=>{
  const data=makeRoads(); data.features.length=size;
  await validateRoadLayer(data);
  const feature=data.features[0];
  for(const mutate of [()=>{feature.geometry.coordinates[0][0]=181;},()=>{feature.properties.edge_id='broken';},
    ()=>{feature.geometry={type:'LineString',coordinates:[[181,50],[5,51]]};},()=>{data.features[0]=null;},
    ()=>{data.features=[];},()=>{data.graph_version='other';},()=>{data.type='Feature';}]) assert.throws(mutate,TypeError);
  assert.equal(isValidatedRoadLayer(data),true);
  assert.equal(await validateRoadLayer(data),data);
  const blob=await prepareRoadLayer({...data,data_pack:'test'},()=>true,async()=>{});
  assert.deepEqual(JSON.parse(await blob.text()),{...data,data_pack:'test'});
  const invalidWrapper={...data,type:'Feature'};
  assert.equal(isValidatedRoadLayer(invalidWrapper),false);
  await assert.rejects(validateRoadLayer(invalidWrapper));
});
test('a yield cannot mutate an already validated batch, replace features or grant a partial proof',async()=>{
  const data=makeRoads(),active=new AbortController();let checkpoint=false;
  await assert.rejects(validateRoadLayer(data,active.signal,(completed)=>{
    if(completed!==2048)return; checkpoint=true;
    assert.throws(()=>{data.features=[];},TypeError);
    assert.throws(()=>{data.features[0].properties.edge_id='broken';},TypeError);
    assert.throws(()=>{data.features[0].geometry.coordinates[0][0]=181;},TypeError);
    assert.equal(isValidatedRoadLayer(data),false); active.abort();
  }),/отменена/);
  assert.equal(checkpoint,true); assert.equal(isValidatedRoadLayer(data),false);
  await validateRoadLayer(data); assert.equal(isValidatedRoadLayer(data),true);
});
