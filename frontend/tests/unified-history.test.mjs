import test from "node:test";
import assert from "node:assert/strict";
import {createHistoryNavigation} from "../src/app/unified/history.js";
import {createController} from "../src/app/unified/controller.js";
import {locationFor} from "../src/app/unified/navigation.js";

const href = name => `http://local.test/?pack=${name}`;
const deferred = () => {let resolve; const promise = new Promise(r => {resolve=r;}); return {promise,resolve};};

function browser({native = false, initial = href("dev-mini"), state = {foreign:{scroll:12}}} = {}) {
  const entries = [{href:initial,state:structuredClone(state)}], queue=[], goes=[];
  let at=0;
  const window = {location:{get href(){return entries[at].href;}}};
  window.history = {
    get state(){return entries[at].state;},
    replaceState(state,_title,url){entries[at]={href:new URL(url,window.location.href).href,state:structuredClone(state)};},
    pushState(state,_title,url){entries.splice(at+1);entries.push({href:new URL(url,window.location.href).href,state:structuredClone(state)});at++;},
    go(delta){goes.push(delta);queue.push(delta);},
  };
  if(native) window.navigation={get currentEntry(){return{index:at};}};
  const move = delta => {const next=at+delta;assert.ok(next>=0&&next<entries.length);at=next;};
  return {window,entries,goes,get at(){return at;},move,
    async traverse(adapter,delta){move(delta);return adapter.pop();},
    async drain(adapter){while(queue.length){move(queue.shift());await adapter.pop();}},
  };
}

test("real controller: Demo → Houston → edit → Back → Cancel preserves the full history stack and draft",async()=>{
  const b=browser(), calls=[];let adapter,confirmed=0;
  const api={
    capabilities:async pack=>{calls.push(pack);return{id:pack,graph:{graph_version:pack+"-v1",network_release_id:"1"},capabilities:{routing:{state:"ready"},ml:{state:"unsupported"}}};},
    roads:async()=>({type:"FeatureCollection",features:[]}),
  };
  const controller=createController({api,confirmDiscard:()=>{confirmed++;return false;},
    onNavigate:(state,replace)=>adapter.navigate(locationFor(state,b.window.location.href),replace)});
  adapter=createHistoryNavigation({window:b.window,restore:url=>controller.restore(url)});
  await controller.loadPack();await controller.setPack("osm-houston-downtown");
  controller.updateEndpoint("origin",{text:"Unsaved address"});
  const before=controller.store.get(), stack=structuredClone(b.entries), count=calls.length;
  assert.equal(await b.traverse(adapter,-1),false);
  assert.deepEqual(b.goes,[1]);await b.drain(adapter);
  assert.equal(b.at,1);assert.deepEqual(b.entries,stack);
  assert.equal(controller.store.get(),before);assert.equal(calls.length,count);assert.equal(confirmed,1);
  assert.equal(b.window.location.href,stack[1].href);assert.equal(b.entries[0].href,href("dev-mini"));
  controller.dispose();adapter.dispose();
});

test("cancelled multi-entry Back and Forward return to the original entry without replacing neighbors",async()=>{
  const b=browser();let allowed=true,restores=0;
  const adapter=createHistoryNavigation({window:b.window,restore:async()=>{restores++;return allowed;}});
  for(const name of ["one","two","three"])adapter.navigate(href(name));
  const stack=structuredClone(b.entries);allowed=false;
  await b.traverse(adapter,-3);await b.drain(adapter);
  assert.equal(b.at,3);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[3]);assert.equal(restores,1);
  allowed=true;await b.traverse(adapter,-2);assert.equal(b.at,1);
  allowed=false;await b.traverse(adapter,2);await b.drain(adapter);
  assert.equal(b.at,1);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[3,-2]);assert.equal(restores,3);
});

test("an accepted traversal followed by a new push uses normal browser forward truncation",async()=>{
  const b=browser(),adapter=createHistoryNavigation({window:b.window,restore:async()=>true});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  await b.traverse(adapter,-1);adapter.navigate(href("new"));
  assert.deepEqual(b.entries.map(e=>e.href),[href("dev-mini"),href("one"),href("new")]);
  assert.equal(b.at,2);assert.deepEqual(b.goes,[]);
});

test("a late confirmation cannot accept an older traversal or cause a second rollback prompt",async()=>{
  const b=browser(), first=deferred(),second=deferred();let count=0;
  const adapter=createHistoryNavigation({window:b.window,restore:()=>++count===1?first.promise:second.promise});
  for(const name of ["one","two","three"])adapter.navigate(href(name));
  const stack=structuredClone(b.entries),older=b.traverse(adapter,-1),newer=b.traverse(adapter,-1);
  first.resolve(true);await older;assert.deepEqual(b.goes,[]);
  second.resolve(false);await newer;await b.drain(adapter);
  assert.equal(b.at,3);assert.equal(count,2);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[2]);
});

test("normalization during an accepted restore replaces only its current entry and keeps unrelated history state",async()=>{
  const b=browser();let adapter;
  adapter=createHistoryNavigation({window:b.window,restore:async url=>{adapter.navigate(url+"&view=route",true);return true;}});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  const first=structuredClone(b.entries[0]);await b.traverse(adapter,-1);
  assert.equal(b.at,1);assert.equal(b.entries[1].href,href("one")+"&view=route");assert.deepEqual(b.entries[0],first);
  assert.deepEqual(b.entries[1].state.foreign,{scroll:12});assert.equal(b.entries.length,3);
});

test("a new explicit write while rollback is in flight waits for its original entry",async()=>{
  const b=browser(),adapter=createHistoryNavigation({window:b.window,restore:async()=>false});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  const neighbors=structuredClone(b.entries.slice(0,2));await b.traverse(adapter,-1);
  adapter.navigate(href("edited"),true);assert.deepEqual(b.entries.slice(0,2),neighbors);
  await b.drain(adapter);assert.equal(b.at,2);assert.equal(b.entries[2].href,href("edited"));assert.deepEqual(b.entries.slice(0,2),neighbors);
});

test("an explicit push during an accepted async traversal stays a push after URL normalization",async()=>{
  const b=browser(),decision=deferred(),adapter=createHistoryNavigation({window:b.window,restore:()=>decision.promise});
  adapter.navigate(href("houston"));adapter.navigate(href("eu"));
  const work=b.traverse(adapter,-1);
  adapter.navigate(href("dev-mini"),false);
  adapter.navigate(href("dev-mini")+"&view=route",true);
  decision.resolve(true);await work;
  assert.deepEqual(b.entries.map(e=>e.href),[href("dev-mini"),href("houston"),href("dev-mini")+"&view=route"]);
  assert.equal(b.at,2);assert.deepEqual(b.goes,[]);
});

test("an explicit push during a cancelled traversal or its rollback remains a push after normalization",async()=>{
  for(const when of ["pending","rollback"]){
    const b=browser(),decision=deferred(),adapter=createHistoryNavigation({window:b.window,restore:()=>decision.promise});
    adapter.navigate(href("houston"));adapter.navigate(href("eu"));
    const work=b.traverse(adapter,-1);
    if(when==="pending"){adapter.navigate(href("dev-mini"),false);adapter.navigate(href("dev-mini")+"&view=route",true);}
    decision.resolve(false);await work;
    if(when==="rollback"){adapter.navigate(href("dev-mini"),false);adapter.navigate(href("dev-mini")+"&view=route",true);}
    await b.drain(adapter);
    assert.deepEqual(b.entries.map(e=>e.href),[href("dev-mini"),href("houston"),href("eu"),href("dev-mini")+"&view=route"],when);
    assert.equal(b.at,3);assert.deepEqual(b.goes,[1]);
  }
});

test("reload continues the same marker positions and preserves other state fields",async()=>{
  const b=browser();let adapter=createHistoryNavigation({window:b.window,restore:async()=>true});
  adapter.navigate(href("one"));const marker=structuredClone(b.window.history.state);adapter.dispose();
  adapter=createHistoryNavigation({window:b.window,restore:async()=>false});
  assert.deepEqual(b.window.history.state,marker);adapter.navigate(href("two"));
  const stack=structuredClone(b.entries);await b.traverse(adapter,-1);await b.drain(adapter);
  assert.equal(b.at,2);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[1]);
});

test("native Navigation index handles a same-document entry without our state marker",async()=>{
  const b=browser({native:true});let allowed=true;
  const adapter=createHistoryNavigation({window:b.window,restore:async()=>allowed});
  b.window.history.pushState({thirdParty:"anchor"},"",href("foreign"));
  await adapter.pop();adapter.navigate(href("new"));
  // Erase only our marker from a previous third-party entry; native index still
  // distinguishes its position even when the URL is duplicated elsewhere.
  b.entries[1].state={thirdParty:"anchor"};allowed=false;
  const stack=structuredClone(b.entries);await b.traverse(adapter,-1);await b.drain(adapter);
  assert.equal(b.at,2);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[1]);
});

test("an unindexed legacy entry is never guessed or overwritten when safe rollback is unavailable",async()=>{
  const b=browser(),adapter=createHistoryNavigation({window:b.window,restore:async()=>false});
  adapter.navigate(href("one"));b.entries[0].state={thirdParty:"untagged"};
  const stack=structuredClone(b.entries);
  await assert.rejects(b.traverse(adapter,-1),/Не удалось отменить/);
  assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
});

for(const direction of ["back","forward"]) test(`accepted unmarked ${direction} never forges an index for a later cancelled traversal`,async()=>{
  const b=browser();let allowed=true;
  const adapter=createHistoryNavigation({window:b.window,restore:async()=>allowed});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  b.entries[1].state={thirdParty:"unmarked",draft:"keep"};
  if(direction==="forward")await b.traverse(adapter,-2);
  const stack=structuredClone(b.entries);
  await b.traverse(adapter,direction==="back"?-1:1);
  assert.equal(b.at,1);assert.deepEqual(b.entries,stack,"accepting an unknown entry must not invent its order");
  allowed=false;
  await assert.rejects(b.traverse(adapter,direction==="back"?1:-1),/Не удалось отменить/);
  assert.equal(b.at,direction==="back"?2:0);
  assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
  // A safe refusal leaves no rollback pending; the user can return manually.
  allowed=true;await b.traverse(adapter,direction==="back"?-1:1);
  assert.equal(b.at,1);assert.deepEqual(b.entries,stack);
});

test("duplicate unmarked URLs do not imply the same physical history position",async()=>{
  const b=browser();let allowed=true;
  const adapter=createHistoryNavigation({window:b.window,restore:async()=>allowed});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  for(const entry of b.entries.slice(0,2)){entry.href=href("same");entry.state={thirdParty:"same"};}
  const stack=structuredClone(b.entries);
  await b.traverse(adapter,-1);assert.equal(b.at,1);
  allowed=false;await assert.rejects(b.traverse(adapter,-1),/Не удалось отменить/);
  assert.equal(b.at,0);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
});

test("an explicit push from unknown history starts an isolated ordered segment",async()=>{
  const b=browser();let allowed=true;
  const adapter=createHistoryNavigation({window:b.window,restore:async()=>allowed});
  adapter.navigate(href("one"));adapter.navigate(href("old-forward"));
  const oldMarker=structuredClone(b.entries[0].state.fdrUnifiedHistory);
  b.entries[1].state={thirdParty:"unmarked"};await b.traverse(adapter,-1);
  adapter.navigate(href("new"));adapter.navigate(href("newer"));
  assert.deepEqual(b.entries.map(e=>e.href),[href("dev-mini"),href("one"),href("new"),href("newer")]);
  const first=b.entries[2].state.fdrUnifiedHistory,second=b.entries[3].state.fdrUnifiedHistory;
  assert.notEqual(first.session,oldMarker.session);assert.equal(first.session,second.session);
  assert.equal(first.index,0);assert.equal(second.index,1);
  const stack=structuredClone(b.entries);allowed=false;
  await assert.rejects(b.traverse(adapter,-3),/Не удалось отменить/);
  assert.equal(b.at,0);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
  allowed=true;await b.traverse(adapter,3);allowed=false;
  await b.traverse(adapter,-1);await b.drain(adapter);
  assert.equal(b.at,3);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[1]);
});

test("reloading at an unknown entry cannot order it against a different older segment",async()=>{
  const b=browser();let adapter=createHistoryNavigation({window:b.window,restore:async()=>true});
  adapter.navigate(href("one"));adapter.navigate(href("two"));
  const older=structuredClone(b.entries[0]);
  b.entries[1].state={thirdParty:"reload"};await b.traverse(adapter,-1);adapter.dispose();
  adapter=createHistoryNavigation({window:b.window,restore:async()=>false});
  assert.equal(b.entries[1].state.thirdParty,"reload");
  assert.notEqual(b.entries[1].state.fdrUnifiedHistory.session,older.state.fdrUnifiedHistory.session);
  const stack=structuredClone(b.entries);
  await assert.rejects(b.traverse(adapter,-1),/Не удалось отменить/);
  assert.equal(b.at,0);assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
});

test("dispose ignores a late cancelled restore",async()=>{
  const b=browser(),decision=deferred(),adapter=createHistoryNavigation({window:b.window,restore:()=>decision.promise});
  adapter.navigate(href("one"));const stack=structuredClone(b.entries),work=b.traverse(adapter,-1);
  adapter.dispose();decision.resolve(false);await work;
  assert.deepEqual(b.entries,stack);assert.deepEqual(b.goes,[]);
});
