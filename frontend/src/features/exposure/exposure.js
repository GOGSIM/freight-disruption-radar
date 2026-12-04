import { validateImpacts } from '../impacts/impacts.js';
import {normalizeApiBase} from '../../api/api-base.js';

export function validateExposure(data) {
  if (!data || typeof data.temporal_overlap !== 'boolean' || !Array.isArray(data.commodities)) throw Error('Некорректный ответ API');
  const seen = new Set();
  for (const row of data.commodities) {
    if (!row || typeof row.commodity_id !== 'string' || !/^[1-9][0-9]*$/.test(row.commodity_id)
      || seen.has(row.commodity_id) || typeof row.commodity !== 'string' || !row.commodity.trim()
      || !['total_flows','assigned_flows','exposed_flows'].every(k => Number.isSafeInteger(row[k]) && row[k]>=0)
      || !['total_tonnage','exposed_tonnage'].every(k => Number.isFinite(row[k]) && row[k]>=0)
      || row.exposed_flows>row.assigned_flows || row.assigned_flows>row.total_flows
      || row.exposed_tonnage>row.total_tonnage) throw Error('Некорректный ответ API');
    seen.add(row.commodity_id);
  }
  return data;
}

export function renderExposure(document, target, data) {
  target.replaceChildren();
  if (!data.temporal_overlap) {
    const p=document.createElement('p'); p.textContent='Период события не пересекается с периодом перевозок. Выберите другой период.'; target.append(p); return;
  }
  if (!data.commodities.length) {
    const p=document.createElement('p'); p.textContent='Для выбранного периода нет автомобильных грузопотоков.'; target.append(p); return;
  }
  const fmt=n=>n.toLocaleString('ru-RU',{maximumFractionDigits:2});
  for (const r of data.commodities) {
    const article=document.createElement('article'), title=document.createElement('h2'), text=document.createElement('p');
    title.textContent=r.commodity;
    text.textContent=`${fmt(r.exposed_tonnage)} из ${fmt(r.total_tonnage)} т под воздействием · ${r.exposed_flows} грузопотоков`;
    const bar=document.createElement('div'), fill=document.createElement('div');bar.className='bar';fill.className='fill';
    const share=r.total_tonnage ? r.exposed_tonnage/r.total_tonnage*100 : 0;
    fill.style.width=`${share}%`;bar.setAttribute('role','img');bar.setAttribute('aria-label',`${fmt(share)}% объёма под воздействием`);bar.append(fill);
    const coverage=document.createElement('p');coverage.className='muted';coverage.textContent=`Рассчитаны маршруты: ${r.assigned_flows} из ${r.total_flows}. Без маршрута: ${r.total_flows-r.assigned_flows}.`;
    article.append(title,text,bar,coverage);target.append(article);
  }
}

export function mountExposure(document, fetch) {
  const runs=document.querySelector('#runs'), periods=document.querySelector('#periods'), versions=document.querySelector('#versions');
  const button=document.querySelector('#calculate'), reloadButton=document.querySelector('#reload'), status=document.querySelector('#status'), results=document.querySelector('#results');
  let config, rows=[], options={freight_periods:[],assignment_versions:[]}, generation=0;
  function clear(){generation++;results.replaceChildren();document.querySelector('#context').textContent='';status.textContent='';}
  function updateVersions(){
    clear();versions.replaceChildren();const run=rows.find(r=>r.run_id===runs.value);
    for(const v of options.assignment_versions.filter(v=>v.network_release_id===run?.network_release_id && v.graph_version===run?.graph_version)){
      const option=document.createElement('option');option.value=v.assignment_version;option.textContent=v.assignment_version;versions.append(option);
    }
    versions.disabled=!versions.options.length;button.disabled=!runs.value || !periods.value || versions.disabled;
    if(run && versions.disabled)status.textContent='Для графа этого события ещё нет сохранённых маршрутов.';
  }
  async function json(url){const response=await fetch(url,{cache:'no-store'});if(!response.ok)throw Error(`Данные недоступны (HTTP ${response.status})`);return response.json();}
  async function reload(){
    clear();const token=generation;rows=[];for(const s of [runs,periods,versions]){s.replaceChildren();s.disabled=true;}button.disabled=true;reloadButton.disabled=true;status.textContent='Загрузка…';
    try{
      config=await json('./exposure-config.json');
      config.apiUrl=normalizeApiBase(config.apiUrl);
      const [loaded, opts]=await Promise.all([json(`${config.apiUrl}/impacts`),json(`${config.apiUrl}/exposure/options`)]);
      validateImpacts(loaded);
      if(!Array.isArray(opts.freight_periods)||!Array.isArray(opts.assignment_versions))throw Error('Некорректные параметры API');
      if(token!==generation)return;rows=loaded;options=opts;
      for(const r of rows){const o=document.createElement('option');o.value=r.run_id;o.textContent=`${r.event} · ${r.method} · ${r.impact_version} · ${r.provenance_kind==='synthetic'?'учебное событие':'внешнее событие'}`;runs.append(o);}
      options.freight_periods.forEach((p,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=`${p.period_start} — ${p.period_end} · выпуск ${p.freight_release_id} · ${p.provenance_kind==='synthetic'?'учебные данные':'внешние данные'}`;periods.append(o);});
      runs.disabled=!rows.length;periods.disabled=!options.freight_periods.length;updateVersions();
      if(!rows.length || !options.freight_periods.length)status.textContent='Не хватает сохранённых расчётов или грузопотоков. Это не означает отсутствие воздействия.';
    }catch(e){if(token===generation)status.textContent=e.message;}finally{reloadButton.disabled=false;}
  }
  async function calculate(event){
    event?.preventDefault();clear();const token=generation;button.disabled=true;status.textContent='Расчёт…';
    try{
      const p=options.freight_periods[Number(periods.value)];
      const query=new URLSearchParams({run_id:runs.value,freight_release_id:p.freight_release_id,assignment_version:versions.value,period_start:p.period_start,period_end:p.period_end});
      const data=validateExposure(await json(`${config.apiUrl}/exposure?${query}`));
      if(token!==generation)return;renderExposure(document,results,data);status.textContent='Данные загружены.';
      const run=rows.find(r=>r.run_id===runs.value);
      document.querySelector('#context').textContent=`${run.event} · ${run.graph_version} · ${run.impact_version} · ${run.provenance_kind==='synthetic'?'учебное событие':'внешнее событие'}. Грузы: ${p.provenance_kind==='synthetic'?'учебные данные':'внешние данные'}, ${p.period_start} — ${p.period_end}, выпуск ${p.freight_release_id}.`;
    }catch(e){if(token===generation)status.textContent=e.message;}finally{if(token===generation)button.disabled=false;}
  }
  runs.addEventListener('change',updateVersions);periods.addEventListener('change',()=>{clear();button.disabled=versions.disabled;});versions.addEventListener('change',()=>{clear();button.disabled=false;});
  reloadButton.addEventListener('click',reload);document.querySelector('#filters').addEventListener('submit',calculate);
  return {reload,calculate};
}
if(typeof document!=='undefined' && document.querySelector('#filters'))mountExposure(document,globalThis.fetch.bind(globalThis)).reload();
