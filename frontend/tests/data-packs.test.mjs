import test from 'node:test';
import assert from 'node:assert/strict';
import {validatePacks, createPackController} from '../src/features/data-packs/data-packs.js';

const packs = [
  {id:'eu/port & river',name:'Port',status:'ready',graph_version:'eu-v1'},
  {id:'asia',name:'Asia',status:'ready',graph_version:'asia-v2'},
  {id:'planned',name:'Planned',status:'planned',graph_version:null},
  {id:'unversioned',name:'Unknown graph',status:'ready',graph_version:null},
];
const roads = version => ({type:'FeatureCollection',graph_version:version,features:[
  {type:'Feature',properties:{edge_id:'9007199254740993'},geometry:{type:'LineString',coordinates:[[4,51],[5,52]]}},
]});
const response = body => ({ok:true,json:async()=>structuredClone(body)});
function setup(handler) {
  const states=[], requests=[];
  const controller=createPackController({apiUrl:'/api/v1',render:s=>states.push(s),fetcher:async(url,options)=>{
    requests.push({url,options});return handler(url,options);
  }});
  return {controller,states,requests};
}

test('catalog accepts arbitrary IDs and preserves planned/null-version states; rejects ambiguity',()=>{
  assert.equal(validatePacks(packs),packs);
  for(const bad of [null,{},[packs[0],packs[0]],[{...packs[0],id:''}],[{...packs[0],status:'unknown'}],[{...packs[0],graph_version:3}]])assert.throws(()=>validatePacks(bad));
});
test('selected pack scopes roads request and verifies its graph; never requests global freight or ML',async()=>{
  const {controller,states,requests}=setup(url=>response(url.endsWith('data-packs')?packs:roads('eu-v1')));
  await controller.reload();await controller.select(packs[0].id);
  assert.equal(new URL(requests[1].url,'http://localhost').searchParams.get('data_pack'),packs[0].id);
  assert.equal(states.at(-1).state,'ready');assert.equal(states.at(-1).roads.features[0].properties.edge_id,'9007199254740993');
  assert.equal(requests.length,2);assert.ok(requests.every(r=>!r.options.method));
});
test('planned, unversioned and unknown selections clear old state and never load a graph',async()=>{
  const {controller,states,requests}=setup(url=>response(url.endsWith('data-packs')?packs:roads('eu-v1')));
  await controller.reload();await controller.select(packs[0].id);
  for(const id of ['planned','unversioned','missing','']) {
    const start=states.length;await controller.select(id);
    assert.equal(states[start].state,'cleared');assert.equal(states.at(-1).roads,undefined);
  }
  assert.equal(requests.length,2);
});
test('late graph success and error cannot overwrite a newer selection, including planned',async()=>{
  for(const fail of [false,true]) {
    let release;
    const {controller,states}=setup(url=>url.endsWith('data-packs')?response(packs):
      url.includes('asia')?response(roads('asia-v2')):new Promise((resolve,reject)=>{release=()=>fail?reject(Error('old')):resolve(response(roads('eu-v1')));}));
    await controller.reload();const pending=controller.select(packs[0].id);
    await controller.select('asia');release();await pending;
    assert.equal(states.at(-1).pack.id,'asia');assert.equal(states.at(-1).state,'ready');
    const old=controller.select(packs[0].id);await controller.select('planned');release();await old;
    assert.equal(states.at(-1).state,'unavailable');
  }
});
test('version mismatch, HTTP failure and invalid geometry fail without keeping prior roads; retry works',async()=>{
  let mode='ready';
  const {controller,states}=setup(url=>{
    if(url.endsWith('data-packs'))return response(packs);
    if(mode==='http')return {ok:false,status:503};
    const body=roads(mode==='version'?'stale':'eu-v1');
    if(mode==='geometry')body.features[0].geometry.coordinates=[[200,51],[5,52]];
    return response(body);
  });
  await controller.reload();await controller.select(packs[0].id);
  for(mode of ['version','http','geometry']){await controller.select(packs[0].id);assert.equal(states.at(-1).state,'error');assert.equal(states.at(-1).roads,undefined);}
  mode='ready';await controller.select(packs[0].id);assert.equal(states.at(-1).state,'ready');
});
test('catalog reload cancels graph, handles empty/error and ignores stale catalogue responses',async()=>{
  let mode='normal',resolveOld;
  const {controller,states}=setup(url=>{
    if(!url.endsWith('data-packs'))return response({...roads('eu-v1'),features:[]});
    if(mode==='slow')return new Promise(resolve=>{resolveOld=()=>resolve(response(packs));});
    if(mode==='empty')return response([]);
    if(mode==='error')throw Error('offline');
    return response(packs);
  });
  await controller.reload();await controller.select(packs[0].id);assert.equal(states.at(-1).state,'empty');
  mode='slow';const old=controller.reload();mode='empty';await controller.reload();resolveOld();await old;
  assert.deepEqual(states.at(-1).packs,[]);
  mode='error';await controller.reload();assert.equal(states.at(-1).state,'catalog-error');
  mode='normal';await controller.reload();assert.equal(states.at(-1).packs.length,4);
});
test('dispose aborts in-flight reads and prevents subsequent UI writes or requests',async()=>{
  let resolve;const {controller,states,requests}=setup(()=>new Promise(done=>{resolve=()=>done(response(packs));}));
  const pending=controller.reload();controller.dispose();const count=states.length;
  resolve();await pending;await controller.reload();await controller.select('asia');
  assert.equal(states.length,count);assert.equal(requests.length,1);assert.equal(requests[0].options.signal.aborted,true);
});
