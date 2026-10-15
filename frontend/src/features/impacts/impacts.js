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
 if(!Array.isArray(data)||data.some(r=>typeof r.run_id!=="string"||!Number.isFinite(r.length_m)||r.length_m<0||!Number.isInteger(r.affected_edges)||r.affected_edges<0))throw Error("Некорректный ответ API");
 rows=data;for(const r of rows){const option=document.createElement("option");option.value=r.run_id;option.textContent=`${r.event} · ${r.method} · ${r.buffer_m} м · ${r.graph_version} · ${r.impact_version}`;select.append(option);}
 status.textContent=rows.length ? "Сохранённые расчёты загружены." : "Сохранённых расчётов пока нет. Это не означает отсутствие воздействия.";select.disabled=!rows.length;render();
 }catch(e){status.textContent=e.message;}finally{button.disabled=false;}
}
select.addEventListener("change",render);button.addEventListener("click",reload);reload();
