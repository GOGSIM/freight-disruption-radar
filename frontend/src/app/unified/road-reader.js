const pause = () => globalThis.scheduler?.yield?.() ?? new Promise(resolve=>setTimeout(resolve,0));
const unavailable = () => Object.assign(Error("Фоновая загрузка недоступна."),{workerUnavailable:true});

export function readRoadResponse(url,{signal,onProgress,workerFactory,startupTimeoutMs=2000}={}) {
  if (signal?.aborted) return Promise.reject(Error("Загрузка графа отменена."));
  let worker;
  try {worker = workerFactory ? workerFactory() : new Worker(new URL("./road-response-worker.js",import.meta.url),{type:"module",name:"freight-road-reader"});}
  catch {return Promise.reject(unavailable());}
  return new Promise((resolve,reject)=>{
    let settled=false,started=false,processing=false,data=null,envelope=null,assemblyStart=0;
    const timer=setTimeout(()=>fail(unavailable()),startupTimeoutMs);
    const cleanup=()=>{clearTimeout(timer);signal?.removeEventListener("abort",abort);worker.removeEventListener("message",receive);worker.removeEventListener("error",crash);worker.terminate();};
    const fail=error=>{if(settled)return;settled=true;cleanup();reject(error);};
    const finish=(value,header)=>{if(settled)return;const headers=new Headers(header.headers);settled=true;cleanup();resolve({ok:header.ok,status:header.status,headers,roadTimings:header.timings,json:async()=>value});};
    const abort=()=>fail(Error("Загрузка графа отменена."));
    const crash=()=>fail(started?Error("Не удалось загрузить дорожную сеть. Повторите проверку территории."):unavailable());
    const next=()=>worker.postMessage({type:"next",offset:data.features.length});
    async function receive(event) {
      if(settled)return;
      if(processing){fail(Error("Нарушена последовательность загрузки дорожной сети."));return;}
      processing=true;
      try {
        const message=event.data;
        if(message.type==="ready"&&!started){started=true;clearTimeout(timer);worker.postMessage({type:"load",url,headers:{Accept:"application/json"}});}
        else if(message.type==="response"&&started&&!envelope)finish(message.data,message);
        else if(message.type==="metadata"&&started&&!envelope){
          const metadata=message.metadata;
          if(!metadata||typeof metadata!=="object"||Array.isArray(metadata)||Object.hasOwn(metadata,"features")
            ||!Number.isSafeInteger(message.total)||message.total<0)throw Error("Некорректный ответ дорожной сети.");
          data={...metadata,features:[]};envelope=message;assemblyStart=performance.now();
          onProgress?.({phase:"download",completed:0,total:message.total});next();
        }else if(message.type==="chunk"&&envelope){
          const batch=message.features;
          if(message.start!==data.features.length||!Array.isArray(batch)||batch.length!==message.count
            ||!batch.length||batch.length>1024||data.features.length+batch.length>envelope.total)throw Error("Дорожная сеть получена не полностью.");
          for(const feature of batch)data.features.push(feature);
          if(data.features.length%8192===0||data.features.length===envelope.total)onProgress?.({phase:"download",completed:data.features.length,total:envelope.total});
          await pause();if(!settled)next();
        }else if(message.type==="done"&&envelope){
          if(message.total!==envelope.total||data.features.length!==envelope.total)throw Error("Дорожная сеть получена не полностью.");
          envelope.timings={...envelope.timings,assemblyMs:performance.now()-assemblyStart};finish(data,envelope);
        }else if(message.type==="error")throw Object.assign(Error(message.message),{status:message.status});
        else throw Error("Нарушена последовательность загрузки дорожной сети.");
      }catch(error){fail(error);}finally{processing=false;}
    }
    worker.addEventListener("message",receive);worker.addEventListener("error",crash);
    signal?.addEventListener("abort",abort,{once:true});if(signal?.aborted)abort();
  });
}
