import test from 'node:test';
import assert from 'node:assert/strict';
import {readRoadResponse} from '../src/app/unified/road-reader.js';
import {createRoadWorkerSession} from '../src/app/unified/road-response-worker.js';
import {createApi,getRoadIndex,getRoadTimings} from '../src/app/unified/api.js';
import {isValidatedRoadLayer} from '../src/features/shared-map/road-layer.js';

const roads=()=>({type:'FeatureCollection',graph_version:'eu-test-v2',features:Array.from({length:10001},(_,i)=>({
  type:'Feature',properties:{edge_id:i===0?'-9223372036854775808':i===1?'9223372036854775807':String(i-5000)},
  geometry:{type:'LineString',coordinates:[[4.4,51.9],[6.7,51.4]]},
}))});
const caps={graph:{graph_version:'eu-test-v2',network_release_id:'2026110803'}};
class WorkerFixture {
  listeners={message:new Set(),error:new Set()};terminated=false;
  constructor(fetcher,alter=value=>value){
    this.session=createRoadWorkerSession({fetcher,post:message=>{const copy=structuredClone(message);setTimeout(()=>this.emit('message',{data:alter(copy)}),0);}});
    setTimeout(()=>this.emit('message',{data:{type:'ready'}}),0);
  }
  emit(type,event){if(!this.terminated)for(const listener of this.listeners[type])listener(event);}
  addEventListener(type,listener){this.listeners[type].add(listener);}
  removeEventListener(type,listener){this.listeners[type].delete(listener);}
  postMessage(message){setTimeout(()=>{if(!this.terminated)void this.session.handle(message);},0);}
  terminate(){this.terminated=true;this.session.dispose();}
}
const response=(data,status=200,headers={})=>new Response(JSON.stringify(data),{status,headers});

test('off-thread transfer preserves every signed int64 ID and coordinate; main validates/freezes/indexes before caching',async()=>{
  const expected=roads();let requests=0,worker;
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:()=>{throw Error('unexpected fallback');},
    roadWorkerFactory:()=>worker=new WorkerFixture(async(url,options)=>{requests++;assert.match(url,/\/roads\?data_pack=eu-nl-de-be-2024$/);assert.equal(options.cache,'no-store');return response(expected);})});
  const actual=await api.roads('eu-nl-de-be-2024',caps);
  assert.deepEqual(actual,expected);assert.equal(getRoadIndex(actual).size,10001);
  assert.ok(getRoadIndex(actual).has('-9223372036854775808'));assert.ok(getRoadIndex(actual).has('9223372036854775807'));
  assert.equal(isValidatedRoadLayer(actual),true);assert.throws(()=>actual.features[0].geometry.coordinates[0][0]=181,TypeError);
  assert.equal(getRoadTimings(actual).offMainThread,true);assert.ok(getRoadTimings(actual).assemblyMs>=0);
  assert.equal(await api.roads('eu-nl-de-be-2024',caps),actual);assert.equal(requests,1);assert.equal(worker.terminated,true);
});

test('aborting a partial background download terminates it and never caches partial roads',async()=>{
  const active=new AbortController();let requests=0,worker;
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:()=>{throw Error('unexpected fallback');},
    roadWorkerFactory:()=>worker=new WorkerFixture(async()=>{requests++;return response(roads());})});
  await assert.rejects(api.roads('eu-nl-de-be-2024',caps,active.signal,progress=>{
    if(progress.phase==='download'&&progress.completed>=8192)active.abort();
  }),/отменена/);
  assert.equal(worker.terminated,true);
  const actual=await api.roads('eu-nl-de-be-2024',caps);assert.equal(actual.features.length,10001);assert.equal(requests,2);
});

for(const corrupt of ['duplicate','geometry','graph'])test(`background transport cannot bypass ${corrupt} validation`,async()=>{
  const input=roads();
  if(corrupt==='duplicate')input.features[9000].properties.edge_id=input.features[0].properties.edge_id;
  if(corrupt==='geometry')input.features[9000].geometry.coordinates[0][0]=181;
  if(corrupt==='graph')input.graph_version='other';
  const api=createApi({base:'/api/v1',origin:'http://local.test',roadWorkerFactory:()=>new WorkerFixture(async()=>response(input))});
  await assert.rejects(api.roads('eu-nl-de-be-2024',caps));
});

test('blocked worker startup falls back before HTTP; a started HTTP failure preserves status without a hidden retry',async()=>{
  let requests=0;
  const fallback=createApi({base:'/api/v1',origin:'http://local.test',roadWorkerFactory:()=>{throw Error('CSP');},fetcher:async()=>{requests++;return response(roads());}});
  assert.equal((await fallback.roads('eu-nl-de-be-2024',caps)).features.length,10001);assert.equal(requests,1);
  const failed=createApi({base:'/api/v1',origin:'http://local.test',fetcher:()=>{throw Error('unexpected HTTP retry');},
    roadWorkerFactory:()=>new WorkerFixture(async()=>response({error:{code:'graph_identity_mismatch',message:'changed'}},409,{'Retry-After':'3'}))});
  await assert.rejects(failed.roads('eu-nl-de-be-2024',caps),error=>error.status===409&&error.retryAfter==='3'&&/Версия графа/.test(error.message));
});

test('truncated or reordered background transfer never publishes a snapshot',async()=>{
  for(const kind of ['truncated','offset']){
    const workerFactory=()=>new WorkerFixture(async()=>response(roads()),message=>{
      if(message.type==='chunk')return kind==='truncated'?{type:'done',total:10001}:{...message,start:message.start+1};
      return message;
    });
    await assert.rejects(readRoadResponse('http://local.test/api/v1/roads',{workerFactory}),/не полностью/);
  }
});

test('cancelled worker initialization never issues a request',async()=>{
  const active=new AbortController();active.abort();let constructed=false;
  await assert.rejects(readRoadResponse('http://local.test/api/v1/roads',{signal:active.signal,workerFactory:()=>{constructed=true;}}),/отменена/);
  assert.equal(constructed,false);
});

test('invalid worker JSON keeps the real HTTP status and never retries the request',async()=>{
  let requests=0;
  const api=createApi({base:'/api/v1',origin:'http://local.test',fetcher:()=>{throw Error('unexpected retry');},
    roadWorkerFactory:()=>new WorkerFixture(async()=>{requests++;return new Response('{broken',{status:502});})});
  await assert.rejects(api.roads('eu-nl-de-be-2024',caps),error=>error.status===502&&/некорректный ответ/.test(error.message));
  assert.equal(requests,1);
});

test('a stale background response cannot replace the graph after explicit invalidation',async()=>{
  let release,requests=0;
  const pending=new Promise(resolve=>{release=resolve;});
  const api=createApi({base:'/api/v1',origin:'http://local.test',roadWorkerFactory:()=>new WorkerFixture(async()=>{
    requests++;return requests===1?pending:response(roads());
  })});
  const old=api.roads('eu-nl-de-be-2024',caps);const rejected=assert.rejects(old,/отменена/);
  while(!requests)await new Promise(resolve=>setTimeout(resolve,1));
  api.invalidateRoads('eu-nl-de-be-2024');
  const fresh=await api.roads('eu-nl-de-be-2024',caps);release(response(roads()));await rejected;
  assert.equal(await api.roads('eu-nl-de-be-2024',caps),fresh);assert.equal(requests,2);
});
