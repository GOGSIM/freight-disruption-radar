import {mountAnalyticsView} from '../unified-analytics/analytics-view.js';
import * as maplibre from './maplibre-gl.mjs';
import { createMap } from './shared-map.js';
import { mountMapControls } from './map-controls.js';
import { routeCollection } from './road-map.js';
import { hazardCollection } from './hazard-map.js';
const $ = s => document.querySelector(s);
let analyticsView, activeView='map';
let adapter, controls, active, generation = 0, route = null, disposed = false, pack = 'dev-mini';
const startup = new AbortController();
window.addEventListener('pagehide', e => { if (!e.persisted) { disposed = true; startup.abort(); active?.abort(); analyticsView?.dispose(); controls?.dispose(); adapter?.dispose(); } });
async function json(url, signal) { const r = await fetch(url, {signal}); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }
$('#about-open').addEventListener('click', () => $('#about').showModal());
try {
  const [config, coverage] = await Promise.all([json('./shared-map-config.json', startup.signal), json('./shared-map-coverage.json', startup.signal)]);
  if (!disposed) {
    adapter = createMap({container: 'shared-map', config: config.basemap, maplibre, onStatus: s => controls?.report(s)});
    controls = mountMapControls({container: $('#map-region'), adapter, getRouteGeometry: () => route});
    await adapter.ready;
    function boundaryForPack(){return coverage.features.find(f=>f.properties.data_pack===pack&&f.properties.kind==='declared_search_bbox');}
    analyticsView=mountAnalyticsView({container:$('#analytics-container'),apiUrl:config.apiUrl,demoSource:'fixture',onMapData:payload=>{
      if(disposed||activeView!=='analytics')return;
      const boundary=boundaryForPack(),context={pack,graphVersion:boundary.properties.graph_version,generation:++generation,analyticsIdentity:payload?.identity??null};
      adapter.setContext(context);route=null;
      const collections={coverage:{type:'FeatureCollection',features:[boundary]},...(payload?.collections??{})};
      if(collections.loads){collections.load=collections.loads;delete collections.loads;}
      if(collections.roads)collections.roads={...collections.roads,graph_version:context.graphVersion};
      adapter.updateLayers({context,collections});
    }});
    function openAnalytics(){const b=boundaryForPack();active?.abort();analyticsView.setContext({pack,graphVersion:b.properties.graph_version});adapter.fitRoute(b.geometry,{padding:70});}
    document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{
      if(activeView===button.dataset.view)return;
      activeView=button.dataset.view;
      document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
      $('#map-sidebar').hidden=activeView!=='map';$('#analytics-container').hidden=activeView!=='analytics';
      if(activeView==='analytics')openAnalytics();else{analyticsView.suspend();load();}
      adapter.resize();
    }));
    async function load() {
      active?.abort(); active = new AbortController(); const signal = active.signal;
      const boundary = coverage.features.find(f => f.properties.data_pack === pack && f.properties.kind === 'declared_search_bbox');
      const context = {pack, graphVersion: boundary.properties.graph_version, generation: ++generation};
      adapter.setContext(context); route = null;
      $('#route-cards').replaceChildren(); $('#hazard-list').replaceChildren();
      adapter.updateLayers({context, collections: {coverage: {type: 'FeatureCollection', features: [boundary]}}});
      adapter.fitRoute(boundary.geometry, {padding: 70});
      $('#provenance').textContent = pack === 'dev-mini' ? 'Демо: синтетические данные' : pack === 'osm-houston-downtown' ? 'Хьюстон: дорожная сеть OSM' : 'Европа: коридор основных дорог NL–DE · ML-риск недоступен';
      $('#demo-route').hidden = pack !== 'dev-mini'; $('#real-note').hidden = pack === 'dev-mini';
      $('#data-status').textContent = 'Загрузка дорог…';
      try {
        const roads = await json(pack === 'dev-mini' ? './roads-preview.json' : `${config.apiUrl}/roads?data_pack=${encodeURIComponent(pack)}`, signal);
        if (disposed || signal.aborted) return;
        adapter.updateLayers({context, collections: {roads}});
        $('#data-status').textContent = `Загружено рёбер: ${roads.features.length.toLocaleString('ru-RU')}`;
        if (context.pack === 'dev-mini') {
          const [response, events] = await Promise.all([json('./route-comparison.json', signal), json('./hazards-preview.json', signal)]);
          if (disposed || signal.aborted) return;
          const result = routeCollection(response, context.graphVersion);
          const collection = variant => ({...result, graph_version: context.graphVersion, features: result.features.filter(f => f.properties.variant === variant)});
          function select(variant) {
            if (signal.aborted || disposed) return;
            const current = collection(variant);
            route = current.features[0]?.geometry ?? null;
            adapter.updateLayers({context, collections: {route: current, baseline: collection(variant === 'safest' ? 'shortest' : 'safest')}});
            for (const button of $('#route-cards').children) button.setAttribute('aria-pressed', String(button.dataset.variant === variant));
          }
          for (const [variant, name] of [['shortest', 'Кратчайший'], ['safest', 'С учётом риска']]) {
            const v = response[variant]; if (v?.status !== 'ok') continue;
            const button = document.createElement('button'); button.className = 'route-card'; button.dataset.variant = variant; button.type = 'button';
            const radio = document.createElement('span'); radio.className = 'radio'; radio.setAttribute('aria-hidden', 'true');
            const body = document.createElement('span'), title = document.createElement('strong'), metric = document.createElement('small'), badge = document.createElement('span');
            title.textContent = name; metric.textContent = `${(v.distance_m / 1000).toLocaleString('ru-RU', {maximumFractionDigits: 2})} км · учебный пример`;
            badge.className = 'demo-tag'; badge.textContent = 'Демо'; body.append(title, metric); button.append(radio, body, badge);
            button.addEventListener('click', () => select(variant)); $('#route-cards').append(button);
          }
          const coordinates = response.shortest?.geometry?.coordinates;
          const endpoints = {type: 'FeatureCollection', features: coordinates ? [coordinates[0], coordinates.at(-1)].map((p, i) => ({type: 'Feature', properties: {label: i ? 'Б' : 'А'}, geometry: {type: 'Point', coordinates: p}})) : []};
          const hazards = hazardCollection(events);
          hazards.features.forEach(f => { f.properties.source = 'Учебный набор Демо'; f.properties.name = f.properties.type === 'flood' ? 'Подтопление' : f.properties.type; });
          adapter.updateLayers({context, collections: {hazards, endpoints}});
          for (const event of events) {
            const row = document.createElement('div'); row.className = 'hazard-row';
            const icon = document.createElement('span'); icon.className = 'hazard-icon'; icon.textContent = '≈'; icon.setAttribute('aria-hidden', 'true');
            row.append(icon, document.createTextNode(event.type === 'flood' ? 'Подтопление · учебный пример' : `${event.type} · учебный пример`)); $('#hazard-list').append(row);
          }
          select(response.safest?.status === 'ok' ? 'safest' : 'shortest');
        }
      } catch (error) { if (!disposed && !signal.aborted) $('#data-status').textContent = `Данные недоступны (${error.message}). Повторите загрузку.`; }
    }
    document.querySelectorAll('[data-pack]').forEach(button => button.addEventListener('click', () => {
      pack = button.dataset.pack;
      document.querySelectorAll('[data-pack]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      if(activeView==='analytics')openAnalytics();else load();
    }));
    $('#reload').addEventListener('click', load);
    await load();
  }
} catch (error) { if (!disposed) $('#data-status').textContent = `Карта недоступна: ${error.message}`; analyticsView?.dispose(); controls?.dispose(); adapter?.dispose(); }
