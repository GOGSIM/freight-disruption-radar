function validGeometry(geometry) {
  const point = p => Array.isArray(p) && p.length >= 2 && p.every(Number.isFinite)
    && Math.abs(p[0]) <= 180 && Math.abs(p[1]) <= 90;
  const ring = r => Array.isArray(r) && r.length >= 4 && r.every(point)
    && r[0][0] === r.at(-1)[0] && r[0][1] === r.at(-1)[1];
  const polygon = p => Array.isArray(p) && p.length > 0 && p.every(ring);
  if (geometry?.type === 'Point') return point(geometry.coordinates);
  if (geometry?.type === 'Polygon') return polygon(geometry.coordinates);
  return geometry?.type === 'MultiPolygon' && Array.isArray(geometry.coordinates)
    && geometry.coordinates.length > 0 && geometry.coordinates.every(polygon);
}

export function validateEu(data) {
  if (data?.data_pack !== 'eu-nl-de-be-2024' || data.period_start !== '2024-01-01'
      || data.period_end !== '2025-01-01' || data.monetary_value !== null
      || data.currency_code !== null || data.risk_available !== false
      || !Number.isFinite(data.total_tonnage) || data.total_tonnage < 0
      || !Array.isArray(data.commodities) || !data.commodities.length) throw Error('Некорректный контекст EU');
  if (['freight', 'hazards', 'boundaries'].some(k => !/^[1-9][0-9]*$/.test(data.release_ids?.[k]))) throw Error('Не указан выпуск данных');
  for (const row of data.commodities) {
    if (!['agriculture', 'food'].includes(row.code) || typeof row.name !== 'string'
        || !Number.isFinite(row.tonnage) || row.tonnage < 0) throw Error('Некорректные данные о товарах');
  }
  if (new Set(data.commodities.map(r => r.code)).size !== 2 || data.commodities.length !== 2
      || Math.abs(data.commodities.reduce((s, r) => s + r.tonnage, 0) - data.total_tonnage) > 1e-6) throw Error('Итог тоннажа не совпадает');
  for (const [key, types] of [['zones', ['Polygon', 'MultiPolygon']], ['hazards', ['Point']]]) {
    const layer = data.layers?.[key];
    if (layer?.type !== 'FeatureCollection' || !Array.isArray(layer.features) || layer.truncated
        || layer.total !== layer.features.length || !layer.total) throw Error('Слой EU неполон');
    for (const f of layer.features) {
      if (f?.type !== 'Feature' || !types.includes(f.geometry?.type) || !validGeometry(f.geometry)
          || !f.properties || typeof f.properties !== 'object') throw Error('Некорректная геометрия');
    }
  }
  return data;
}

export function createEuController({fetcher = fetch, url, render}) {
  let generation = 0, request, disposed = false;
  return {async load() {
    if (disposed) return;
    const token = ++generation; request?.abort(); request = new AbortController();
    render({state: 'loading', data: null, message: 'Загрузка закреплённого среза EU…'});
    try {
      const response = await fetcher(url, {signal: request.signal, cache: 'no-store'});
      if (!response.ok) {
        const message = response.status === 409 ? 'Источники EU ещё не загружены полностью или их выпуски не совпадают.' : `Данные EU недоступны (HTTP ${response.status}).`;
        throw Error(message);
      }
      const data = validateEu(await response.json());
      if (!disposed && token === generation) render({state: 'ready', data, message: 'Реальные данные EU загружены.'});
    } catch (error) {
      if (!disposed && token === generation) render({state: 'error', data: null, message: error.message});
    }
  }, dispose() { disposed = true; generation++; request?.abort(); }};
}

export async function mountEu(doc, fetcher = fetch) {
  const el = id => doc.getElementById(id), nf = new Intl.NumberFormat('ru-RU');
  let map, current;
  const empty = () => ({type: 'FeatureCollection', features: []});
  function updateMap() {
    for (const key of ['zones', 'hazards']) map?.getSource(key)?.setData(current?.layers[key] ?? empty());
    if (current) map?.fitBounds([[3, 47], [16, 55]], {padding: 35, duration: 0});
  }
  function render({state, data, message}) {
    current = data; el('eu-status').textContent = message; el('eu-status').dataset.state = state;
    el('eu-tonnage').textContent = data ? `${nf.format(data.total_tonnage)} т` : '—';
    el('eu-value').textContent = data ? 'Нет данных (NULL)' : '—';
    el('eu-releases').textContent = data ? `Грузы: ${data.release_ids.freight}; события: ${data.release_ids.hazards}; границы: ${data.release_ids.boundaries}` : '—';
    el('eu-events').textContent = data ? String(data.layers.hazards.total) : '—';
    el('eu-chart').replaceChildren(); el('eu-table').replaceChildren();
    for (const row of data?.commodities ?? []) {
      const label = doc.createElement('div'); label.className = 'bar-label';
      label.textContent = `${row.name} — ${nf.format(row.tonnage)} т`;
      const bar = doc.createElement('div'); bar.className = 'bar'; bar.setAttribute('aria-hidden', 'true');
      bar.style.width = `${data.total_tonnage ? row.tonnage / data.total_tonnage * 100 : 0}%`;
      el('eu-chart').append(label, bar);
    }
    for (const f of data?.layers.hazards.features ?? []) {
      const tr = doc.createElement('tr');
      for (const value of [f.properties.source_record_id, f.properties.start_at, f.properties.end_at ?? '—', 'Центроид']) {
        const td = doc.createElement('td'); td.textContent = value; tr.append(td);
      }
      el('eu-table').append(tr);
    }
    updateMap();
  }
  const response = await fetcher('./international-config.json');
  if (!response.ok) throw Error('Не удалось прочитать настройки EU');
  const config = await response.json();
  if (typeof config.apiUrl !== 'string' || !config.apiUrl.trim()) throw Error('Не задан адрес API');
  const controller = createEuController({fetcher, url: `${config.apiUrl.replace(/\/$/, '')}/international`, render});
  el('eu-reload').addEventListener('click', controller.load);
  const ready = controller.load();
  try {
    const lib = await import('./maplibre-gl.mjs');
    map = new lib.Map({container: 'eu-map', center: [8, 51], zoom: 4, style: {version: 8, sources: {}, layers: [{id: 'background', type: 'background', paint: {'background-color': '#14232d'}}]}});
    map.addControl(new lib.NavigationControl());
    map.on('load', () => {
      for (const key of ['zones', 'hazards']) map.addSource(key, {type: 'geojson', data: empty()});
      map.addLayer({id: 'zones', source: 'zones', type: 'fill', paint: {'fill-color': '#64c9b4', 'fill-opacity': 0.3}});
      map.addLayer({id: 'zone-outline', source: 'zones', type: 'line', paint: {'line-color': '#64c9b4', 'line-width': 2}});
      map.addLayer({id: 'hazards', source: 'hazards', type: 'circle', paint: {'circle-color': '#ffc779', 'circle-radius': 7}});
      updateMap(); el('eu-map-status').textContent = 'Границы NL/DE и центроиды GDACS.';
      for (const key of ['zones', 'hazards']) {
        const toggle = el(`show-${key}`);
        const set = () => { map.setLayoutProperty(key, 'visibility', toggle.checked ? 'visible' : 'none'); if (key === 'zones') map.setLayoutProperty('zone-outline', 'visibility', toggle.checked ? 'visible' : 'none'); };
        toggle.addEventListener('change', set); set();
      }
    });
    map.on('error', () => { el('eu-map-status').textContent = 'Карта недоступна. Таблица и диаграмма доступны.'; });
  } catch { el('eu-map-status').textContent = 'Карта недоступна. Таблица и диаграмма доступны.'; }
  await ready;
  return {dispose() { controller.dispose(); map?.remove(); }};
}

if (typeof document !== 'undefined' && document.getElementById('eu-status')) {
  let controller, leaving = false;
  window.addEventListener('pagehide', event => { if (!event.persisted) { leaving = true; controller?.dispose(); } });
  mountEu(document).then(value => { controller = value; if (leaving) value.dispose(); }).catch(error => {
    document.getElementById('eu-status').textContent = error.message;
    document.getElementById('eu-reload').onclick = () => window.location.reload();
  });
}
