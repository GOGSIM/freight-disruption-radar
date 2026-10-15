import test from 'node:test';
import assert from 'node:assert/strict';
import {validateImpacts, mountImpacts} from '../src/features/impacts/impacts.js';
const record={run_id:'9007199254740993',hazard_id:'1',network_release_id:'2',event:'flood',graph_version:'v1',impact_version:'v1',method:'intersects',buffer_m:0,length_m:0,affected_edges:0,computed_at:'2026-10-15T00:00:00Z',provenance_kind:'synthetic'};
test('complete summary accepts zero results and bigint string IDs',()=>{
 assert.deepEqual(validateImpacts([record]),[record]);
 assert.deepEqual(validateImpacts([]),[]);
 assert.doesNotThrow(()=>validateImpacts([{...record,method:'dwithin',buffer_m:1200,provenance_kind:'external'}]));
});
test('each required field is validated; invalid responses never masquerade as external data',()=>{
 for(const key of Object.keys(record)){const r={...record};delete r[key];assert.throws(()=>validateImpacts([r]),key);}
 for(const [key,values] of Object.entries({run_id:['','01','9223372036854775808',12],hazard_id:[null,'x'],network_release_id:[''],event:[' ',null],graph_version:['',4],impact_version:[' ',{}],method:['other',null],provenance_kind:['other',null],computed_at:['2026-02-30T00:00:00Z','2026-10-15T24:00:00Z','bad','2026-10-15','2026-10-15T00:00:00'],buffer_m:[NaN,Infinity,-1,'0'],length_m:[NaN,Infinity,-1,'0'],affected_edges:[-1,0.5,Infinity,Number.MAX_SAFE_INTEGER+1]})){
  for(const value of values)assert.throws(()=>validateImpacts([{...record,[key]:value}]),`${key}: ${value}`);
 }
 assert.throws(()=>validateImpacts([record,record]));
 assert.throws(()=>validateImpacts([{...record,buffer_m:1}]));
 assert.throws(()=>validateImpacts([null]));
});
function page(){
 class Element{constructor(){this.children=[];this.value='';this.textContent='';this.hidden=false;this.disabled=false;}replaceChildren(){this.children=[];this.value='';}append(child){this.children.push(child);if(!this.value)this.value=child.value;}addEventListener(){}}
 const els=Object.fromEntries(['runs','status','result','reload'].map(id=>[id,new Element()]));
 return {els,document:{querySelector:s=>els[s.slice(1)],createElement:()=>new Element()}};
}
test('panel clears stale data on invalid response and supports retry',async()=>{
 const p=page();let payload=[record];
 const fetch=async url=>({ok:true,json:async()=>url.includes('config')?{url:'/api/impacts'}:payload});
 const app=mountImpacts(p.document,fetch);await app.reload();
 assert.equal(p.els.result.hidden,false);
 assert.ok(p.els.result.children.some(x=>x.textContent.includes('учебные данные')));
 payload=[{...record,provenance_kind:'typo'}];await app.reload();
 assert.equal(p.els.result.hidden,true);assert.equal(p.els.runs.children.length,0);
 assert.equal(p.els.runs.disabled,true);assert.equal(p.els.reload.disabled,false);
 assert.match(p.els.status.textContent,/Некорректный/);
 payload=[{...record,provenance_kind:'external'}];await app.reload();
 assert.equal(p.els.result.hidden,false);
 assert.ok(p.els.result.children.some(x=>x.textContent.includes('внешние данные')));
});
test('panel distinguishes no saved calculations from a completed zero and handles HTTP failure',async()=>{
 const p=page();let ok=true;
 const app=mountImpacts(p.document,async url=>url.includes('config')?{ok:true,json:async()=>({url:'/api/impacts'})}:{ok,status:503,json:async()=>[]});
 await app.reload();assert.match(p.els.status.textContent,/пока нет/);assert.equal(p.els.result.hidden,true);
 ok=false;await app.reload();assert.match(p.els.status.textContent,/503/);assert.equal(p.els.reload.disabled,false);
});
