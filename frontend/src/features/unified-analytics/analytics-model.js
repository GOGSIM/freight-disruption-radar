import {validateFixture, filterFlows, summarizeFlows} from '../freight/analytics.js';
import {validateEu} from '../international/international.js';
import {validateSnapshot, totals} from '../mvp/mvp.js';
import {freightCollection} from '../hazards/hazard-map.js';
const empty = () => ({type:'FeatureCollection',features:[]});
export const ANALYTIC_LAYERS = ['analytics','hazards','roads','loads','affected'];
export const clearCollections = () => Object.fromEntries(ANALYTIC_LAYERS.map(k=>[k,empty()]));
const sum = (rows,key) => rows.reduce((s,r)=>s+r[key],0);
const metric = (label,value,unit='') => ({label,value,unit});
export function demoModel(input,filters={},zones=null) {
  const d=validateFixture(input), rows=filterFlows(d.flows,filters), t=summarizeFlows(rows);
  if (!Number.isFinite(t.tonnage) || (t.valueUsd!==null&&!Number.isFinite(t.valueUsd))) throw Error('Итоги превышают допустимый диапазон');
  const collections=clearCollections();
  if(zones) collections.analytics=freightCollection(zones,{flows:rows});
  return {kind:'demo',title:'Учебные грузопотоки',synthetic:true,
    identity:{mode:'fixture',fixtureVersion:d.fixture_version,pack:d.data_pack,filters:{...filters}},
    metrics:[metric('Грузопотоки',t.count),metric('Объём',t.tonnage,'т'),metric('Стоимость',t.valueUsd,'USD')],
    notes:['Синтетические данные Демо. Период и ценовая база в источнике не заданы.','Стоимость в USD, без пересчёта валют. При неизвестной стоимости хотя бы одной строки итог не вычисляется.'],
    source:`Закреплённый freight-flows-preview.json · ${d.fixture_version}`,
    columns:['Откуда','Куда','Товар','Объём, т','Стоимость, USD'],
    rows:rows.map(r=>[r.origin,r.destination,r.commodity_name,r.tonnage,r.value_usd]),
    chart: [...new Set(rows.map(r=>r.commodity))].map(code=>({label:rows.find(r=>r.commodity===code).commodity_name,value:sum(rows.filter(r=>r.commodity===code),'tonnage')})),
    filters:{commodity:[...new Map(d.flows.map(r=>[r.commodity,r.commodity_name])).entries()],origin:[...new Set(d.flows.map(r=>r.origin))].map(x=>[x,x]),destination:[...new Set(d.flows.map(r=>r.destination))].map(x=>[x,x])},
    collections};
}
export function euModel(input,filters={}) {
  const d=validateEu(input), rows=d.commodities.filter(r=>!filters.commodity||r.code===filters.commodity);
  const collections=clearCollections();collections.analytics=d.layers.zones;collections.hazards=d.layers.hazards;
  return {kind:'eu',title:'Европа · Eurostat 2024',synthetic:false,
    identity:{mode:'eu',pack:d.data_pack,releaseIds:{...d.release_ids},periodStart:d.period_start,periodEnd:d.period_end,filters:{...filters}},
    metrics:[metric('Объём',sum(rows,'tonnage'),'т'),metric('Стоимость',null),metric('События GDACS',d.layers.hazards.total)],
    notes:['2024 год: 01.01.2024 — 01.01.2025 (правая граница исключена).','NL → DE, перевозки бельгийских операторов; это не весь поток между странами.','Стоимость и валюта неизвестны. Оценка риска EU недоступна.','GDACS показан центроидами, не контурами наводнений. События не фильтруются по товару; воздействие на грузы не рассчитано.'],
    source:`Eurostat · Границы © EuroGeographics / GISCO 2024 · GDACS. Выпуски: грузы ${d.release_ids.freight}, события ${d.release_ids.hazards}, границы ${d.release_ids.boundaries}.`,
    columns:['Товар','Объём, т','Стоимость'],rows:rows.map(r=>[r.name,r.tonnage,null]),
    chart:rows.map(r=>({label:r.name,value:r.tonnage})),filters:{commodity:d.commodities.map(r=>[r.code,r.name])},
    events:{columns:['Запись источника','Начало','Окончание','Геометрия'],rows:d.layers.hazards.features.map(f=>[f.properties.source_record_id??'Не указан',f.properties.start_at??'Не указано',f.properties.end_at??null,'Центроид'])},collections};
}
export function databaseModel(input,query,filters={},expectedGraph='dev-mini-v1') {
  const d=validateSnapshot(input,query),c=d.context;
  if(c.graph_version!==expectedGraph || c.routing_data_pack!==null) throw Error('Снимок не соответствует выбранному графу или guard маршрутизации БД');
  if([c.network_provenance,c.hazard_provenance,c.freight_provenance].some(p=>p!=='synthetic')) throw Error('Для Демо требуются согласованные учебные источники');
  const rows=d.exposure.commodities.filter(r=>!filters.commodity||r.commodity_id===filters.commodity);
  const t=totals({...d.exposure,commodities:rows});
  const collections=clearCollections();
  collections.roads={...d.layers.roads,graph_version:c.graph_version};collections.hazards=d.layers.hazards;
  if(!filters.commodity){collections.analytics=d.layers.freight;collections.loads=d.layers.load;collections.affected=d.layers.affected;}
  const notes=['Данные одного согласованного снимка БД. Маршрутный и ML-контекст не подтверждены; запросы маршрутов и ML не отправляются.',
    `Период: ${query.period_start} — ${query.period_end}, правая граница исключена.`,
    `Без сохранённого маршрута: ${t.flows-t.assigned} из ${t.flows}. Нагрузка рёбер не суммируется в общий тоннаж.`];
  if(!d.exposure.temporal_overlap)notes.push('Периоды события и перевозок не пересекаются. Воздействие не представляется нулём.');
  if(filters.commodity)notes.push('Фильтр товара применяется к сводке и таблице. Грузовые и затронутые слои скрыты: API не предоставляет их разбиение по товарам. Событие и дороги остаются общими.');
  const truncated=Object.entries(d.layers).filter(([,v])=>v.truncated).map(([k,v])=>`${k}: ${v.features.length}/${v.total}`);
  if(truncated.length)notes.push(`Геометрия сокращена: ${truncated.join(', ')}. Сводка рассчитана по полным данным.`);
  if(d.routes_truncated)notes.push('Список сохранённых OD-маршрутов сокращён API до первых 200; это не число всех потоков.');
  return {kind:'database',title:'Демо · снимок БД',synthetic:true,mapContext:{graph_version:c.graph_version,network_release_id:c.network_release_id},
    identity:{mode:'database',...query,networkReleaseId:c.network_release_id,impactVersion:c.impact_version,hazardId:c.hazard_id,computedAt:c.computed_at??null,filters:{...filters}},
    metrics:[metric('Объём',t.tonnage,'т'),metric('Под воздействием',d.exposure.temporal_overlap?t.exposed:null,'т'),metric('Покрытие маршрутами',t.flows?100*t.assigned/t.flows:null,'%')],notes,
    source:`Сеть ${c.network_release_id}; грузы ${query.freight_release_id}; расчёт ${c.run_id}; событие ${c.hazard_key}; версия расчёта ${c.impact_version}; назначения ${query.assignment_version}; источник события ${c.hazard_source??'не указан'}.`,
    columns:['Товар','Потоки','С маршрутом','Под воздействием, потоков','Объём, т','Под воздействием, т'],
    rows:rows.map(r=>[r.commodity,r.total_flows,r.assigned_flows,d.exposure.temporal_overlap?r.exposed_flows:null,r.total_tonnage,d.exposure.temporal_overlap?r.exposed_tonnage:null]),
    chart:rows.map(r=>({label:r.commodity,value:r.total_tonnage})),filters:{commodity:d.exposure.commodities.map(r=>[r.commodity_id,r.commodity])},
    events:{columns:['Назначение','Откуда','Куда','Исходный узел','Конечный узел'],rows:d.routes.map(r=>[r.assignment_id,r.origin,r.destination,r.origin_node_id,r.destination_node_id])},collections};
}
export function selectDatabaseCatalog(runs,options,graphVersion) {
  if(!Array.isArray(runs)||!Array.isArray(options?.freight_periods)||!Array.isArray(options?.assignment_versions))throw Error('Некорректный каталог аналитики');
  const selected=runs.filter(r=>r.graph_version===graphVersion&&r.provenance_kind==='synthetic');
  const periods=options.freight_periods.filter(p=>p.provenance_kind==='synthetic');
  return {runs:selected,periods,versions:options.assignment_versions.filter(v=>v.graph_version===graphVersion),limited:runs.length===200};
}
export function createAnalyticsController({fetcher=fetch,apiUrl='/api/v1',fixtureUrl='./freight-flows-preview.json',zonesUrl='./freight-zones.geojson',render}) {
  let generation=0,active,disposed=false,cached=null,selection=null,filters={};
  const api=apiUrl.replace(/\/$/,'');
  async function json(url,signal) {
    let response;
    try {
      response = await fetcher(url, {signal,cache:'no-store'});
      if (response.ok) return await response.json();
    } catch (error) {
      if (signal.aborted || (response?.ok && error instanceof SyntaxError)) throw error;
      throw new Error('Не удалось загрузить данные. Проверьте подключение и нажмите «Обновить данные».', {cause:error});
    }
    const error = new Error(response.status === 409 && url === `${api}/international`
      ? 'EU не подготовлена: требуется полный bootstrap закреплённых Eurostat/GISCO/GDACS.'
      : `Данные недоступны (HTTP ${response.status}). Проверьте API и подготовку БД.`);
    error.status = response.status;
    throw error;
  }
  function model(){return selection.pack==='eu-nl-de-be-2024'?euModel(cached,filters):selection.mode==='fixture'?demoModel(cached.data,filters,cached.zones):databaseModel(cached,selection.query,filters,selection.graphVersion);}
  const emit=(state,extra={})=>{if(!disposed)render({state,model:null,...extra});};
  return {
    async load(next){
      if(disposed)return;const token=++generation;active?.abort();active=new AbortController();const signal=active.signal;cached=null;selection=structuredClone(next);filters={...(next.filters??{})};emit('loading');
      if(next.pack==='osm-houston-downtown'){emit('unavailable',{message:'Для Houston готова дорожная топология, но согласованная аналитика грузов не предоставлена. Демо-метрики не подставляются.'});return;}
      if(!['dev-mini','eu-nl-de-be-2024'].includes(next.pack)){emit('error',{message:'Неизвестная территория'});return;}
      try{
        let data;
        if(next.pack==='eu-nl-de-be-2024') data=await json(`${api}/international`,signal);
        else if(next.mode==='fixture'){const [d,z]=await Promise.all([json(fixtureUrl,signal),json(zonesUrl,signal)]);data={data:d,zones:z};}
        else if(!next.query){
          const [runs,options]=await Promise.all([json(`${api}/impacts?limit=200`,signal),json(`${api}/exposure/options`,signal)]);
          if(disposed||token!==generation)return;
          emit('selection',{catalog:selectDatabaseCatalog(runs,options,next.graphVersion)});return;
        }else data=await json(`${api}/mvp?${new URLSearchParams(next.query)}`,signal);
        if(disposed||token!==generation)return;cached=data;const m=model();emit(m.rows.length?'ready':'empty',{model:m});
      }catch(error){if(!disposed&&token===generation){cached=null;emit(error.status===409&&next.pack==='eu-nl-de-be-2024'?'unavailable':'error',{message:error.message});}}
    },
    filter(next){if(!cached||disposed)return;filters={...next};try{const m=model();emit(m.rows.length?'ready':'empty',{model:m});}catch(e){cached=null;emit('error',{message:e.message});}},
    invalidate(){generation++;active?.abort();cached=null;emit('idle');},
    dispose(){disposed=true;generation++;active?.abort();cached=null;},
  };
}
