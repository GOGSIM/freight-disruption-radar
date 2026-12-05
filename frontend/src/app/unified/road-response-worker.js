// Parse the full HTTP body off the UI thread, then send bounded feature batches.
// The UI still validates/freezes every feature before publishing any snapshot.
export const ROAD_TRANSFER_BATCH = 1024;

export function createRoadWorkerSession({fetcher, post}) {
  let started = false, snapshot = null, offset = 0, disposed = false;
  const active = new AbortController();
  async function handle(message) {
    if (disposed) return;
    try {
      if (message.type === "load" && !started) {
        started = true;
        const start = performance.now();
        const response = await fetcher(message.url, {headers:message.headers,cache:"no-store",signal:active.signal});
        const headersMs = performance.now() - start, bodyStart = performance.now();
        let data;
        try {data = await response.json();} catch {throw Object.assign(Error(`API вернул некорректный ответ (HTTP ${response.status}).`),{status:response.status});}
        const timings = {headersMs,bodyDecodeParseMs:performance.now()-bodyStart,offMainThread:true};
        const envelope = {status:response.status,ok:response.ok,headers:[...response.headers],timings};
        if (disposed) return;
        if (!response.ok || data?.type !== "FeatureCollection" || !Array.isArray(data.features)) {
          post({type:"response",...envelope,data}); return;
        }
        snapshot = data;
        const {features,...metadata} = data;
        post({type:"metadata",...envelope,total:features.length,metadata});
      } else if (message.type === "next" && snapshot && message.offset === offset) {
        if (offset === snapshot.features.length) {snapshot = null; post({type:"done",total:offset}); return;}
        const end = Math.min(offset+ROAD_TRANSFER_BATCH,snapshot.features.length);
        post({type:"chunk",start:offset,count:end-offset,features:snapshot.features.slice(offset,end)});
        offset = end;
      } else throw Error("Нарушена последовательность загрузки дорожной сети.");
    } catch (error) {
      snapshot = null;
      if (!disposed) post({type:"error",message:error.message,status:error.status});
    }
  }
  return {handle,dispose() {disposed=true;active.abort();snapshot=null;}};
}

if (typeof self !== "undefined" && typeof document === "undefined") {
  const session = createRoadWorkerSession({fetcher:fetch,post:(message,transfer)=>self.postMessage(message,transfer)});
  self.onmessage = event => {void session.handle(event.data);};
  self.postMessage({type:"ready"});
}
