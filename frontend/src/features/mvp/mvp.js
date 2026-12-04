import {validateExposure,renderExposure} from '../exposure/exposure.js';
import {validateGeometry} from '../hazards/hazard-map.js';
import {collectionBounds,routeCollection} from '../map/road-map.js';
import {normalizeApiBase} from '../../api/api-base.js';

const empty=()=>({type:'FeatureCollection',features:[]});
const names=['roads','freight','load','hazards','affected'];
const groups={roads:['roads'],freight:['freight','freight-outline'],load:['load'],hazards:['hazard-area','hazard-line','hazard-point'],affected:['affected'],risk:['risk'],shortest:['shortest'],safest:['safest']};
const fmt=n=>n.toLocaleString('ru-RU',{maximumFractionDigits:2});

export function totals(exposure){
  validateExposure(exposure);
  const result={tonnage:0,exposed:0,flows:0,assigned:0};
  for(const r of exposure.commodities){result.tonnage+=r.total_tonnage;result.exposed+=r.exposed_tonnage;result.flows+=r.total_flows;result.assigned+=r.assigned_flows;}
  if(!Object.values(result).every(Number.isFinite)||!Number.isSafeInteger(result.flows)||!Number.isSafeInteger(result.assigned))throw Error('Слишком большие значения сводки');
  return result;
}

export function mapDataNote(context){
  if (!context) return 'Карта показывает геометрию выбранного набора данных. Фон без географических тайлов.';
  if ([context.network_provenance,context.hazard_provenance,context.freight_provenance].includes('synthetic'))
    return 'Учебная схема: часть данных синтетическая. Линии и зоны показывают геометрию набора, а не полную карту улиц. Для реальных данных 10-й недели откройте карту NL/DE.';
  return 'Геометрия загружена из выбранных источников. Фон без географических тайлов; слой дорог содержит только дороги набора.';
}

export function validateSnapshot(data,query){
  if(!data?.context||!data.layers||!Array.isArray(data.routes)||typeof data.routes_truncated!=='boolean')throw Error('Некорректная аналитика API');
  for(const k of ['run_id','freight_release_id','assignment_version','period_start','period_end'])if(data.exposure?.[k]!==query[k])throw Error('Ответ относится к другому выбору данных');
  const c=data.context;
  for(const k of ['run_id','hazard_id','hazard_key','graph_version','impact_version','network_release_id'])if(typeof c[k]!=='string'||!c[k].trim())throw Error('Нет контекста аналитики');
  if(c.run_id!==query.run_id)throw Error('Несовпадающий расчёт события');
  totals(data.exposure);
  for(const name of names){const l=data.layers[name];
    if(l?.type!=='FeatureCollection'||!Array.isArray(l.features)||!Number.isSafeInteger(l.total)||l.total<l.features.length||l.truncated!==(l.total>l.features.length))throw Error('Некорректный слой карты');
    const ids=new Set();
    for(const f of l.features){
      const id=f?.properties?.edge_id??f?.properties?.geometry_id??f?.properties?.zone_id;
      if(f?.type!=='Feature'||typeof id!=='string'||!id||ids.has(id))throw Error('Некорректный идентификатор объекта');
      ids.add(id);validateGeometry(f.geometry);
      if(['roads','affected','load'].includes(name)&&f.geometry.type!=='LineString')throw Error('Некорректная геометрия дороги');
      if(name==='freight'&&!['Polygon','MultiPolygon'].includes(f.geometry.type))throw Error('Некорректная геометрия зоны');
      if(name==='load'&&(!Number.isFinite(f.properties.tonnage)||f.properties.tonnage<0))throw Error('Некорректный объём');
    }
  }
  return data;
}

export function riskCollection(batch,data){
  const c=data.context;
  if(!c.routing_data_pack)throw Error(c.routing_unavailable_reason??'ML-контекст не подтверждён');
  if(batch?.graph_version!==c.graph_version||batch.hazard_id!==c.hazard_key||batch.impact_version!==c.impact_version||batch.data_pack!==c.routing_data_pack||typeof batch.model_version!=='string'||!batch.model_version.trim()||!Array.isArray(batch.edge_risks))throw Error('ML-оценка относится к другому событию или графу');
  const roads=new Map(data.layers.roads.features.map(f=>[f.properties.edge_id,f]));const seen=new Set();
  return {type:'FeatureCollection',features:batch.edge_risks.map(r=>{
    if(!roads.has(r.edge_id)||seen.has(r.edge_id)||!Number.isFinite(r.probability)||r.probability<0||r.probability>1)throw Error('Некорректная ML-оценка ребра');
    seen.add(r.edge_id);return {...roads.get(r.edge_id),properties:{edge_id:r.edge_id,probability:r.probability}};
  })};
}

export function installMvpLayers(map){
  for(const id of [...names,'risk','route'])map.addSource(id,{type:'geojson',data:empty()});
  const add=(id,source,type,paint,filter)=>map.addLayer({id,source,type,paint,...(filter?{filter}:{})});
  add('freight','freight','fill',{'fill-color':'#64a8f1','fill-opacity':.18});
  add('freight-outline','freight','line',{'line-color':'#64a8f1','line-width':1});
  add('hazard-area','hazards','fill',{'fill-color':'#f4ac61','fill-opacity':.25},['==','$type','Polygon']);
  add('hazard-line','hazards','line',{'line-color':'#f4ac61','line-width':2},['!=','$type','Point']);
  add('hazard-point','hazards','circle',{'circle-color':'#f4ac61','circle-radius':6},['==','$type','Point']);
  add('roads','roads','line',{'line-color':'#7896ac','line-width':2});
  add('load','load','line',{'line-color':'#be91e5','line-opacity':.6,'line-width':['interpolate',['linear'],['get','tonnage'],0,2,1000,7,100000,12]});
  add('affected','affected','line',{'line-color':'#ff7a6b','line-width':4});
  add('risk','risk','line',{'line-color':['interpolate',['linear'],['get','probability'],0,'#fbd0d8',1,'#b20c3b'],'line-width':6});
  add('shortest','route','line',{'line-color':'#53e1b9','line-width':5},['==',['get','variant'],'shortest']);
  add('safest','route','line',{'line-color':'#f4b860','line-width':4,'line-dasharray':[2,1.5]},['==',['get','variant'],'safest']);
}

export async function mountMvp(doc,fetcher=fetch){
  const el=id=>doc.getElementById(id);let config, runs=[], options, data, map, generation=0, routeGeneration=0;
  let active,routeActive;
  const status=message=>{el('status').textContent=message;};
  async function json(url,body,signal){const r=await fetcher(url,{signal,cache:'no-store',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});if(!r.ok)throw Error(`Данные недоступны (HTTP ${r.status})`);return r.json();}
  function routeClear(){routeGeneration++;routeActive?.abort();el('route-metrics').replaceChildren();el('route-status').textContent='';el('risk-status').textContent='';for(const id of ['route','risk'])map?.getSource(id)?.setData(empty());}
  function clear(){generation++;active?.abort();routeClear();data=null;for(const id of ['total','exposed','coverage','affected-count'])el(id).textContent='—';el('flow-count').textContent='Нет выбранных данных';el('missing').textContent='';el('context').textContent='';el('map-data-note').textContent=mapDataNote();el('chart').replaceChildren();el('route').replaceChildren();el('route').disabled=true;el('compare').disabled=true;for(const id of names)map?.getSource(id)?.setData(empty());status('Выберите данные и нажмите «Показать».');}
  function fill(id,rows,label,value){const s=el(id);s.replaceChildren();for(const row of rows){const o=doc.createElement('option');o.value=value(row);o.textContent=label(row);s.append(o);}s.disabled=!rows.length;}
  function updateVersions(){clear();const run=runs.find(r=>r.run_id===el('runs').value);const versions=options?.assignment_versions?.filter(v=>v.network_release_id===run?.network_release_id&&v.graph_version===run?.graph_version)??[];fill('versions',versions,v=>v.assignment_version,v=>v.assignment_version);el('show').disabled=!versions.length||!el('periods').value;if(!versions.length)status('Для выбранного графа ещё нет сохранённых OD-маршрутов.');}
  async function reload(){clear();const token=generation;el('reload').disabled=true;el('show').disabled=true;for(const id of ['runs','periods','versions']){el(id).replaceChildren();el(id).disabled=true;}status('Загрузка списков…');
    try{config??=await json('./mvp-config.json');config.apiUrl=normalizeApiBase(config.apiUrl);const loaded=await Promise.all([json(`${config.apiUrl}/impacts?limit=200`),json(`${config.apiUrl}/exposure/options`)]);if(token!==generation)return;[runs,options]=loaded;if(!Array.isArray(runs)||!Array.isArray(options.freight_periods)||!Array.isArray(options.assignment_versions))throw Error('Некорректные списки API');fill('runs',runs,r=>`${r.event} · ${r.impact_version} · ${r.graph_version}`,r=>r.run_id);fill('periods',options.freight_periods,(p)=>`${p.period_start} — ${p.period_end} · выпуск ${p.freight_release_id} · ${p.provenance_kind==='synthetic'?'учебные':'внешние'}`,p=>String(options.freight_periods.indexOf(p)));updateVersions();if(!runs.length||!options.freight_periods.length)status('Нет сохранённых расчётов или грузопотоков. Пустой список не означает отсутствие воздействия.');else if(runs.length===200)status('Показаны последние 200 расчётов событий. Выберите данные.');}
    catch(e){if(token===generation)status(e.message);}finally{el('reload').disabled=false;}}
  function fit(){if(!map||!data)return;const bounds=collectionBounds({features:names.flatMap(k=>data.layers[k].features)});if(bounds)map.fitBounds(bounds,{padding:40,maxZoom:14,duration:0});}
  async function show(event){event?.preventDefault();const p=options?.freight_periods[Number(el('periods').value)];if(!p||!el('runs').value||!el('versions').value)return;
    const query={run_id:el('runs').value,freight_release_id:p.freight_release_id,assignment_version:el('versions').value,period_start:p.period_start,period_end:p.period_end};clear();const token=generation;active=new AbortController();el('show').disabled=true;status('Чтение согласованного снимка БД…');
    try{const next=validateSnapshot(await json(`${config.apiUrl}/mvp?${new URLSearchParams(query)}`,null,active.signal),query);if(token!==generation)return;data=next;const c=data.context,t=totals(data.exposure);el('total').textContent=`${fmt(t.tonnage)} т`;el('flow-count').textContent=`${t.flows} грузопотоков`;el('exposed').textContent=data.exposure.temporal_overlap?`${fmt(t.exposed)} т`:'Периоды не совпадают';el('coverage').textContent=t.flows?`${fmt(100*t.assigned/t.flows)}%`:'Нет потоков';el('missing').textContent=`Без маршрута: ${t.flows-t.assigned} из ${t.flows}`;el('affected-count').textContent=fmt(data.layers.affected.total);
      const provenance=v=>v==='synthetic'?'учебные':'внешние';el('context').textContent=`${c.hazard_key} (${c.hazard_type}, ${c.hazard_source}) · событие: ${provenance(c.hazard_provenance)} · грузы: ${provenance(c.freight_provenance)} · сеть: ${provenance(c.network_provenance)}. ${query.period_start} — ${query.period_end}. Граф ${c.graph_version}, выпуск ${c.network_release_id}; воздействие ${c.impact_version}; маршруты ${query.assignment_version}. Расчёт: ${c.computed_at}.`;el('map-data-note').textContent=mapDataNote(c);
      renderExposure(doc,el('chart'),data.exposure);for(const name of names)map?.getSource(name)?.setData(data.layers[name]);fit();const clipped=names.filter(k=>data.layers[k].truncated);status(clipped.length?`Аналитика полная. На карте сокращены слои: ${clipped.map(k=>`${k} (${data.layers[k].features.length}/${data.layers[k].total})`).join(', ')}.`:'Данные загружены из БД.');
      fill('route',data.routes,r=>`${r.origin} → ${r.destination}`,r=>r.assignment_id);el('compare').disabled=!c.routing_data_pack||!data.routes.length;el('route-status').textContent=!c.routing_data_pack?(c.routing_unavailable_reason??'ML-контекст не подтверждён: маршруты и ML-слой недоступны.'):!data.routes.length?'Нет успешных назначений для выбранных грузов.':data.routes_truncated?'Доступны первые 200 направлений. Выберите направление и нажмите «Сравнить».':'Выберите направление и нажмите «Сравнить».';
    }catch(e){if(token===generation)status(e.message);}finally{if(token===generation)el('show').disabled=false;}}
  async function compare(){if(!data)return;routeClear();const token=routeGeneration,selected=data;const route=data.routes.find(r=>r.assignment_id===el('route').value);const raw=el('lambda').value.trim(),lambda=Number(raw);if(!raw||!Number.isFinite(lambda)||lambda<0){el('route-status').textContent='Введите конечное неотрицательное значение λ.';return;}if(!route||!data.context.routing_data_pack)return;el('compare').disabled=true;el('route-status').textContent='Расчёт маршрутов…';el('risk-status').textContent='Расчёт ML-слоя…';routeActive=new AbortController();const signal=routeActive.signal;const c=data.context,context={data_pack:c.routing_data_pack,hazard_id:c.hazard_key,impact_version:c.impact_version};
    const results=await Promise.allSettled([json(`${config.apiUrl}/routes/compare`,{data_pack:c.routing_data_pack,origin_node_id:route.origin_node_id,destination_node_id:route.destination_node_id,risk_context:{hazard_id:c.hazard_key,impact_version:c.impact_version,risk_lambda:lambda}},signal),json(`${config.apiUrl}/risk/predict`,context,signal)]);
    if(token!==routeGeneration||selected!==data)return;
    const [routing,risk]=results;let collection,batch;
    try{if(risk.status==='rejected')throw risk.reason;batch=risk.value;collection=riskCollection(batch,data);map?.getSource('risk')?.setData(collection);el('risk-status').textContent=`Модель ${batch.model_version} · оценки ${collection.features.length} рёбер · ${batch.predicted_at}`;}catch(e){batch=null;el('risk-status').textContent=`ML-слой: ${e.message}`;}
    try{if(routing.status==='rejected')throw routing.reason;const r=routing.value;if(batch&&r.risk_version!==batch.model_version)throw Error('Версии модели маршрута и ML-слоя различаются');const geo=routeCollection(r,c.graph_version);map?.getSource('route')?.setData(geo);for(const [key,label] of [['shortest','Кратчайший'],['safest','С учётом риска']]){const v=r[key],card=doc.createElement('div');card.className='route-card';card.textContent=v.status==='ok'?`${label}: ${fmt(v.distance_m/1000)} км · взвешенный риск ${fmt(v.weighted_risk*100)}%`: `${label}: недоступен (${v.reason??v.status})`;el('route-metrics').append(card);}el('route-status').textContent=`${c.hazard_key} · ${c.impact_version} · ${r.risk_version} · λ=${lambda}`;}
    catch(e){el('route-status').textContent=`Маршруты: ${e.message}. Грузы и событие остаются доступны.`;}finally{el('compare').disabled=false;}}
  doc.querySelector('#mvp-filters').addEventListener('submit',show);el('reload').addEventListener('click',reload);el('runs').addEventListener('change',updateVersions);for(const id of ['periods','versions'])el(id).addEventListener('change',()=>{clear();el('show').disabled=!el('versions').value;});el('route').addEventListener('change',()=>{routeClear();el('compare').disabled=!data?.context.routing_data_pack;});el('lambda').addEventListener('input',()=>{routeClear();el('compare').disabled=!data?.context.routing_data_pack||!el('route').value;});el('compare').addEventListener('click',compare);el('fit').addEventListener('click',fit);
  const ready=reload();
  try{const lib=await import('./maplibre-gl.mjs');map=new lib.Map({container:'map',center:[0,0],zoom:1,style:{version:8,sources:{},layers:[{id:'background',type:'background',paint:{'background-color':'#0c1820'}}]}});map.addControl(new lib.NavigationControl());map.on('load',()=>{installMvpLayers(map);if(data){for(const name of names)map.getSource(name).setData(data.layers[name]);fit();}el('map-status').textContent='Карта готова.';for(const input of doc.querySelectorAll('[data-layer]')){const apply=()=>{for(const id of groups[input.dataset.layer])map.setLayoutProperty(id,'visibility',input.checked?'visible':'none');};input.addEventListener('change',apply);apply();}});map.on('error',()=>{el('map-status').textContent='Ошибка отображения карты. Таблицы и сводка доступны.';});}catch{map=null;el('map-status').textContent='Карта недоступна в этом браузере. Таблицы и сводка доступны.';}
  await ready;return {show,reload,compare};
}
if(typeof document!=='undefined'&&document.getElementById('mvp-filters'))mountMvp(document);
