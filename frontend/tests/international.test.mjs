import test from 'node:test';
import assert from 'node:assert/strict';
import {createEuController, validateEu} from '../src/features/international/international.js';

const fixture = () => ({data_pack:'eu-nl-de-be-2024',period_start:'2024-01-01',period_end:'2025-01-01',
  monetary_value:null,currency_code:null,risk_available:false,total_tonnage:44000,
  release_ids:{freight:'1',hazards:'2',boundaries:'3'},
  commodities:[{code:'agriculture',name:'Agriculture',tonnage:31000},{code:'food',name:'Food',tonnage:13000}],
  layers:Object.fromEntries([['zones','MultiPolygon'],['hazards','Point']].map(([k,type])=>[k,{type:'FeatureCollection',total:1,truncated:false,features:[{type:'Feature',properties:{},geometry:{type,coordinates:type==='Point'?[5,51]:[[[[4,50],[5,50],[5,51],[4,50]]]]}}]}]))});
const response = data => ({ok:true,json:async()=>data});

test('EU preserves NULL money and verifies pack, period, releases and totals',()=>{
  assert.equal(validateEu(fixture()).monetary_value,null);
  for (const mutate of [d=>d.monetary_value=0,d=>d.currency_code='USD',d=>d.data_pack='dev-mini',d=>d.period_start='2023-01-01',d=>d.total_tonnage=1,d=>d.layers.zones.truncated=true,d=>d.release_ids.freight=null]) {
    const d=fixture();mutate(d);assert.throws(()=>validateEu(d));
  }
});
test('EU rejects empty and invalid geometry before rendering a map',()=>{
  for (const coordinates of [[],[NaN,51],[5,91]]) {
    const d=fixture();d.layers.hazards.features[0].geometry.coordinates=coordinates;
    assert.throws(()=>validateEu(d));
  }
  const d=fixture();d.layers.zones.features[0].geometry.coordinates=[];
  assert.throws(()=>validateEu(d));
});
test('retry clears previously loaded data and HTTP 409 never uses US fixtures',async()=>{
  let fail=false;const states=[];
  const c=createEuController({url:'/api/v1/international',render:s=>states.push(s),fetcher:async()=>fail?{ok:false,status:409}:response(fixture())});
  await c.load();assert.equal(states.at(-1).state,'ready');fail=true;
  await c.load();assert.equal(states.at(-2).data,null);assert.equal(states.at(-1).state,'error');assert.equal(states.at(-1).data,null);
});
test('stale replies and disposed requests cannot restore EU layers',async()=>{
  const pending=[],states=[];const c=createEuController({url:'/international',render:s=>states.push(s),fetcher:()=>new Promise(resolve=>pending.push(resolve))});
  const a=c.load(),b=c.load();pending[1](response(fixture()));await b;const n=states.length;
  pending[0](response(fixture()));await a;assert.equal(states.length,n);
  const d=c.load();c.dispose();const count=states.length;pending[2](response(fixture()));await d;assert.equal(states.length,count);
});
