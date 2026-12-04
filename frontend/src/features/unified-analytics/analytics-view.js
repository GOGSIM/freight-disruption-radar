import {createAnalyticsController} from './analytics-model.js';
const nf=new Intl.NumberFormat('ru-RU',{maximumFractionDigits:2});
const display=v=>v===null||v===undefined?'Нет данных':typeof v==='number'?nf.format(v):String(v);
export function mountAnalyticsView({container,apiUrl='/api/v1',fetcher=fetch,demoSource='database',onMapData=()=>{},onResult=()=>{},onSelection=()=>{}}) {
  const doc=container.ownerDocument;
  const root=doc.createElement('section');root.className='fdr-analytics';
  root.innerHTML=`<div class="analytics-badge">Аналитика</div><h2>Грузопотоки и события</h2>
  <label class="source-control">Источник Демо<select data-source aria-label="Источник Демо"><option value="database">Согласованный снимок БД</option><option value="fixture">Учебный пример</option></select></label>
  <div data-catalog hidden></div><div data-filters></div><button type="button" data-reload>Обновить данные</button>
  <p data-status role="status" aria-live="polite"></p><div data-metrics class="analytics-metrics"></div><div data-chart class="analytics-chart"></div>
  <button type="button" data-table disabled>Открыть подробные таблицы</button><div data-notes class="analytics-notes"></div>
  <details class="analytics-provenance"><summary>Источники и ограничения</summary><p data-provenance></p></details>
  <dialog aria-label="Подробные данные"><div class="analytics-dialog-heading"><h2>Подробные данные</h2><button type="button" data-close aria-label="Закрыть таблицу">×</button></div>
  <label>Таблица<select data-table-kind aria-label="Таблица"><option value="rows">Грузопотоки / товары</option><option value="events">События / сохранённые направления</option></select></label>
  <p data-table-note></p><div class="analytics-table-wrap"><table><thead></thead><tbody></tbody></table></div>
  <div class="analytics-pagination"><button type="button" data-prev>Назад</button><span data-page role="status"></span><button type="button" data-next>Далее</button></div></dialog>`;
  container.append(root);const el=s=>root.querySelector(s),listeners=[];
  const listen=(node,event,fn)=>{node.addEventListener(event,fn);listeners.push(()=>node.removeEventListener(event,fn));};
  let context=null,selection=null,current=null,filterValues={},page=0,disposed=false;
  el('[data-source]').value=demoSource;
  function fillSelect(select,entries,selected=''){
    select.replaceChildren();for(const [value,label] of entries){const o=doc.createElement('option');o.value=value;o.textContent=label;select.append(o);}select.value=selected;
  }
  function clearResult(){current=null;page=0;el('dialog').close();el('[data-metrics]').replaceChildren();el('[data-chart]').replaceChildren();el('[data-notes]').replaceChildren();el('[data-provenance]').textContent='';el('[data-filters]').replaceChildren();el('[data-table]').disabled=true;el('tbody').replaceChildren();el('thead').replaceChildren();onMapData(null);}
  function table(){
    if(!current)return;
    const kind=el('[data-table-kind]').value;const chosen=kind==='events'?current.events:current;
    el('thead').replaceChildren();el('tbody').replaceChildren();
    if(!chosen)return;
    const total=chosen.rows.length,pages=Math.max(1,Math.ceil(total/100));page=Math.min(page,pages-1);
    const tr=doc.createElement('tr');chosen.columns.forEach(c=>{const th=doc.createElement('th');th.scope='col';th.textContent=c;tr.append(th);});el('thead').append(tr);
    chosen.rows.slice(page*100,(page+1)*100).forEach(row=>{const tr=doc.createElement('tr');row.forEach(value=>{const td=doc.createElement('td');td.textContent=display(value);tr.append(td);});el('tbody').append(tr);});
    el('[data-table-note]').textContent=`${current.title} · ${total} строк. ${kind==='events'?'Строки приведены для всего снимка.':'Таблица использует фильтры сводки.'}`;
    el('[data-page]').textContent=`${page+1} / ${pages}`;el('[data-prev]').disabled=page===0;el('[data-next]').disabled=page===pages-1;
  }
  function renderModel(m,state){
    current=m;el('[data-metrics]').replaceChildren();el('[data-chart]').replaceChildren();el('[data-notes]').replaceChildren();el('[data-filters]').replaceChildren();
    el('.analytics-badge').textContent=m.synthetic?'Демо: синтетические данные':'Европа: реальные источники';
    el('[data-status]').textContent=state==='empty'?'Нет строк для выбранных фильтров.':'Данные загружены.';
    for(const item of m.metrics){const card=doc.createElement('div'),label=doc.createElement('span'),value=doc.createElement('strong');card.className='analytics-metric';label.textContent=item.label;value.textContent=display(item.value)+(item.value!==null&&item.unit?` ${item.unit}`:'');card.append(label,value);el('[data-metrics]').append(card);}
    const total=m.chart.reduce((s,r)=>s+r.value,0);
    for(const item of m.chart){const row=doc.createElement('div'),text=doc.createElement('span'),bar=doc.createElement('div');text.textContent=`${item.label} · ${nf.format(item.value)} т`;bar.className='analytics-bar';bar.style.setProperty('--share',`${total?100*item.value/total:0}%`);bar.setAttribute('aria-hidden','true');row.append(text,bar);el('[data-chart]').append(row);}
    for(const note of m.notes){const p=doc.createElement('p');p.textContent=note;el('[data-notes]').append(p);}
    el('[data-provenance]').textContent=m.source;
    for(const [key,entries] of Object.entries(m.filters)){
      const label=doc.createElement('label'),select=doc.createElement('select');label.append(doc.createTextNode({commodity:'Товар',origin:'Откуда',destination:'Куда'}[key]),select);select.dataset.filter=key;select.setAttribute('aria-label',{commodity:'Товар',origin:'Откуда',destination:'Куда'}[key]);
      fillSelect(select,[['','Все'],...entries],filterValues[key]??'');
      select.addEventListener('change',()=>{filterValues[key]=select.value;controller.filter(filterValues);el(`[data-filter="${key}"]`)?.focus({preventScroll:true});});el('[data-filters]').append(label);
    }
    el('[data-table]').disabled=false;el('[data-table-kind] option[value="events"]').disabled=!m.events;
    if(!m.events)el('[data-table-kind]').value='rows';
    page=0;if(el('dialog').open)table();
    onMapData({identity:m.identity,collections:m.collections});
  }
  function renderCatalog(c){
    const box=el('[data-catalog]');box.replaceChildren();box.hidden=false;
    const selects={};
    for(const [name,title] of [['run','Расчёт события'],['period','Период грузов'],['version','Назначения маршрутов']]){const l=doc.createElement('label'),s=doc.createElement('select');l.append(doc.createTextNode(title),s);s.setAttribute('aria-label',title);selects[name]=s;box.append(l);}
    const numbered = (label, index, list) => list.length > 1 ? `${label} · вариант ${index + 1}` : label;
    const runLabel = run => run.event === 'dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD'
      ? 'Подтопление в Хьюстоне' : 'Учебное событие';
    fillSelect(selects.run,c.runs.map((r,i)=>[String(i),numbered(runLabel(r),i,c.runs)]),c.runs.length?'0':'');
    fillSelect(selects.period,c.periods.map((p,i)=>[String(i),numbered(`${p.period_start} — ${p.period_end}`,i,c.periods)]),c.periods.length?'0':'');
    const show=doc.createElement('button');show.type='button';show.textContent='Показать снимок';box.append(show);
    function versions() {
      const run = c.runs[Number(selects.run.value)];
      const list = c.versions.filter(version => version.network_release_id === run?.network_release_id);
      fillSelect(selects.version, list.map(({assignment_version}, index) => {
        const label = assignment_version === 'dev-mini-shortest-v1'
          ? 'Учебные кратчайшие маршруты' : 'Учебные маршруты';
        return [assignment_version, numbered(label, index, list)];
      }), list[0]?.assignment_version ?? '');
      show.disabled = !c.runs.length || !c.periods.length || !list.length;
    }
    function invalidate(){controller.invalidate();context={...context,query:null};selection={...context,mode:'database',query:null};filterValues={};onSelection(null);}
    selects.run.addEventListener('change',()=>{invalidate();versions();});selects.period.addEventListener('change',invalidate);selects.version.addEventListener('change',invalidate);
    show.addEventListener('click',()=>{const r=c.runs[Number(selects.run.value)],p=c.periods[Number(selects.period.value)];if(!r||!p||!selects.version.value)return;selection={...context,mode:'database',query:{run_id:r.run_id,freight_release_id:p.freight_release_id,assignment_version:selects.version.value,period_start:p.period_start,period_end:p.period_end}};filterValues={};onSelection(selection.query);controller.load(selection);});
    const saved = context.query;
    if (saved) {
      const runIndex = c.runs.findIndex(r=>r.run_id===saved.run_id);
      const periodIndex = c.periods.findIndex(p=>p.freight_release_id===saved.freight_release_id&&p.period_start===saved.period_start&&p.period_end===saved.period_end);
      if (runIndex>=0&&periodIndex>=0) {
        selects.run.value=String(runIndex);selects.period.value=String(periodIndex);versions();
        if ([...selects.version.options].some(o=>o.value===saved.assignment_version)) {
          selects.version.value=saved.assignment_version;
          selection={...context,mode:'database',query:saved};
          void controller.load(selection);
          return;
        }
      }
    }
    versions();el('[data-status]').textContent=show.disabled?'Нет совместимых учебных расчётов, периодов или назначений. Подготовьте bootstrap Демо и сохранённые OD-маршруты.':`Выберите согласованный снимок.${c.limited?' Показаны последние 200 расчётов.':''}`;
  }
  const controller=createAnalyticsController({fetcher,apiUrl,render(result){
    if(disposed)return;root.dataset.state=result.state;el('[data-reload]').disabled=result.state==='loading';
    if(result.model){renderModel(result.model,result.state);onResult(result);return;}
    clearResult();onResult(result);el('[data-status]').textContent=result.message??({loading:'Загрузка аналитики…',idle:'Выбор изменён. Покажите новый снимок.'}[result.state]??'');
    if (result.state==='unavailable'&&context?.pack==='eu-nl-de-be-2024') {
      const guide=doc.createElement('a');
      guide.href='https://github.com/GOGSIM/freight-disruption-radar/blob/main/README.md';
      guide.textContent='Инструкция подготовки EU';
      el('[data-notes]').append(guide);
    }
    if(result.catalog)renderCatalog(result.catalog);
  }});
  function load(){if(!context||disposed)return;filterValues={};el('[data-catalog]').hidden=true;selection={...context,query:null,mode:el('[data-source]').value};return controller.load(selection);}
  listen(el('[data-source]'),'change',()=>{context={...context,query:null};onSelection(null);load();});listen(el('[data-reload]'),'click',()=>selection?controller.load({...selection,filters:{...filterValues}}):load());
  listen(el('[data-table]'),'click',()=>{table();el('dialog').showModal();});listen(el('[data-close]'),'click',()=>el('dialog').close());
  listen(el('[data-table-kind]'),'change',()=>{page=0;table();});listen(el('[data-prev]'),'click',()=>{page--;table();});listen(el('[data-next]'),'click',()=>{page++;table();});
  return {
    setContext(next){const same=!next.reset&&context?.pack===next.pack&&context?.graphVersion===next.graphVersion;context={...next};if(next.query)el('[data-source]').value='database';el('.source-control').hidden=next.pack!=='dev-mini';el('.analytics-badge').textContent=next.pack==='dev-mini'?'Демо':next.pack==='eu-nl-de-be-2024'?'Европа':'Хьюстон';return same&&selection?controller.load({...selection,filters:{...filterValues}}):load();},
    suspend(){controller.invalidate();},
    hide(){el('dialog').close();},
    dispose(){if(disposed)return;disposed=true;controller.dispose();el('dialog').close();listeners.forEach(off=>off());onMapData(null);root.remove();},
  };
}
