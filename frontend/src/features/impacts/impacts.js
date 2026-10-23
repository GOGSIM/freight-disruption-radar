// Validate before rendering any response-derived labels or measurements.
export function validateImpacts(data) {
 const text=v=>typeof v==="string" && v.trim().length>0;
 const id=v=>typeof v==="string" && /^[1-9][0-9]*$/.test(v) && BigInt(v)<=9223372036854775807n;
 const metric=v=>typeof v==="number" && Number.isFinite(v) && v>=0;
 const timestamp=v=>{
  if(typeof v!=="string")return false;
  const m=v.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|([+-])(\d{2}):(\d{2}))$/);
  if(!m)return false;
  const [,y,month,day,hour,minute,second,,oh="0",om="0"]=m;
  const leap=Number(y)%4===0 && (Number(y)%100!==0 || Number(y)%400===0);
  const days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];
  return Number(y)>0 && Number(month)>=1 && Number(month)<=12 && Number(day)>=1
   && Number(day)<=days[Number(month)-1] && Number(hour)<24 && Number(minute)<60
   && Number(second)<60 && Number(oh)<24 && Number(om)<60 && Number.isFinite(Date.parse(v));
 };
 if(!Array.isArray(data))throw Error("Некорректный ответ API");
 const seen=new Set();
 for(const r of data){
  if(!r || typeof r!=="object" || !id(r.run_id) || !id(r.hazard_id) || !id(r.network_release_id)
    || !text(r.event) || !text(r.graph_version) || !text(r.impact_version)
    || !["intersects","dwithin"].includes(r.method)
    || !["synthetic","external"].includes(r.provenance_kind)
    || !timestamp(r.computed_at) || !metric(r.buffer_m) || !metric(r.length_m)
    || !Number.isSafeInteger(r.affected_edges) || r.affected_edges<0
    || (r.method==="intersects" && r.buffer_m!==0) || seen.has(r.run_id))throw Error("Некорректный ответ API");
  seen.add(r.run_id);
 }
 return data;
}

export function mountImpacts(document, fetch) {
const select=document.querySelector("#runs"), status=document.querySelector("#status"), result=document.querySelector("#result"), button=document.querySelector("#reload");
let rows=[];
function render(){
 const r=rows.find(r=>r.run_id===select.value);result.replaceChildren();result.hidden=!r;if(!r)return;
 for(const text of [`Событие: ${r.event}`,`Метод: ${r.method} · радиус ${r.buffer_m} м`,`${r.affected_edges} участков · ${r.length_m.toLocaleString("ru-RU")} м`, `Источник события: ${r.provenance_kind === "synthetic" ? "учебные данные" : "внешние данные"}`,`Граф: ${r.graph_version} · выпуск ${r.network_release_id}`,`Версия расчёта: ${r.impact_version} · ${new Date(r.computed_at).toLocaleString("ru-RU")}`]){const p=document.createElement("p");p.textContent=text;result.append(p);}
}
async function reload(){
 button.disabled=true;select.disabled=true;select.replaceChildren();rows=[];render();status.textContent="Загрузка…";
 try{const configResponse=await fetch("./impacts-config.json");if(!configResponse.ok)throw Error("Нет конфигурации API");const config=await configResponse.json();
 const response=await fetch(config.url,{cache:"no-store"});if(!response.ok)throw Error(`Результаты недоступны (HTTP ${response.status})`);const data=await response.json();
 validateImpacts(data);
 rows=data;for(const r of rows){const option=document.createElement("option");option.value=r.run_id;option.textContent=`${r.event} · ${r.method} · ${r.buffer_m} м · ${r.graph_version} · ${r.impact_version}`;select.append(option);}
 status.textContent=rows.length ? "Сохранённые расчёты загружены." : "Сохранённых расчётов пока нет. Это не означает отсутствие воздействия.";select.disabled=!rows.length;render();
 }catch(e){status.textContent=e.message;}finally{button.disabled=false;}
}
select.addEventListener("change",render);button.addEventListener("click",reload);
return {reload, render};
}
if(typeof document!=="undefined" && document.querySelector("#result"))mountImpacts(document,globalThis.fetch.bind(globalThis)).reload();
