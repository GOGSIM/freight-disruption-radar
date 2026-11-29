import test from 'node:test';
import assert from 'node:assert/strict';
import {createApi,getRoadIndex} from '../src/app/unified/api.js';
import {isValidatedRoadLayer,prepareRoadLayer,validateRoadLayer} from '../src/features/shared-map/road-layer.js';

const makeRoads=()=>({type:'FeatureCollection',graph_version:'large-v1',features:Array.from({length:10001},(_,i)=>({type:'Feature',properties:{edge_id:String(i-5000)},geometry:{type:'LineString',coordinates:[[4,50],[5,51]]}}))});
const caps={graph:{graph_version:'large-v1',network_release_id:'1'}};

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

test('validation reuse accepts only a valid envelope with fixed coordinates and IDs', async () => {
  const roads = await validateRoadLayer(makeRoads());
  assert.throws(() => roads.features[0].geometry.coordinates[0][0] = 181, TypeError);
  assert.throws(() => roads.features[0].properties.edge_id = roads.features[1].properties.edge_id, TypeError);
  assert.throws(() => roads.features.push(roads.features[0]), TypeError);
  const wrong = {...roads, type:'GeometryCollection'};
  assert.equal(isValidatedRoadLayer(wrong), false);
  await assert.rejects(prepareRoadLayer(wrong, () => true), /road collection/);
});
