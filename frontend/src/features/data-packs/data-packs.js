import {validateRoads, collectionBounds} from '../map/road-map.js';

export function validatePacks(rows) {
  if (!Array.isArray(rows)) throw Error('Некорректный каталог наборов данных');
  const ids = new Set();
  for (const row of rows) {
    if (!row || typeof row.id !== 'string' || !row.id.trim() || ids.has(row.id)
        || typeof row.name !== 'string' || !row.name.trim()
        || !['ready', 'planned'].includes(row.status)
        || (row.graph_version != null && (typeof row.graph_version !== 'string' || !row.graph_version.trim()))) {
      throw Error('Некорректная запись каталога наборов данных');
    }
    ids.add(row.id);
  }
  return rows;
}

export function createPackController({fetcher = fetch, apiUrl, render}) {
  let packs = [], catalogGeneration = 0, graphGeneration = 0, catalogRequest, graphRequest, disposed = false;
  const emit = state => { if (!disposed) render(state); };
  async function read(url, signal) {
    const response = await fetcher(url, {signal, cache: 'no-store'});
    if (!response.ok) throw Error(`Данные недоступны (HTTP ${response.status})`);
    return response.json();
  }
  async function select(id) {
    if (disposed) return;
    const generation = ++graphGeneration;
    graphRequest?.abort();
    const pack = packs.find(row => row.id === id);
    emit({state: 'cleared', pack: pack ?? null});
    if (!pack) return;
    if (pack.status !== 'ready' || !pack.graph_version) {
      emit({state: 'unavailable', pack, message: 'Граф этого набора пока недоступен.'});
      return;
    }
    graphRequest = new AbortController();
    emit({state: 'loading', pack, message: 'Загрузка выбранного графа…'});
    try {
      const roads = validateRoads(await read(`${apiUrl}/roads?${new URLSearchParams({data_pack: pack.id})}`, graphRequest.signal));
      if (disposed || generation !== graphGeneration) return;
      if (roads.graph_version !== pack.graph_version) throw Error('Версия графа изменилась. Обновите каталог.');
      emit({state: roads.features.length ? 'ready' : 'empty', pack, roads,
        message: roads.features.length ? 'Граф выбранного набора загружен.' : 'В выбранном графе нет дорог.'});
    } catch (error) {
      if (generation === graphGeneration) emit({state: 'error', pack, message: error.message});
    }
  }
  async function reload() {
    if (disposed) return;
    const generation = ++catalogGeneration;
    catalogRequest?.abort(); graphRequest?.abort(); graphGeneration++; packs = [];
    emit({state: 'catalog-loading', packs, message: 'Загрузка каталога…'});
    catalogRequest = new AbortController();
    try {
      const rows = validatePacks(await read(`${apiUrl}/data-packs`, catalogRequest.signal));
      if (disposed || generation !== catalogGeneration) return;
      packs = rows;
      emit({state: 'catalog-ready', packs, message: rows.length ? 'Выберите набор данных.' : 'Каталог наборов пуст.'});
    } catch (error) {
      if (generation === catalogGeneration) emit({state: 'catalog-error', packs: [], message: error.message});
    }
  }
  return {reload, select, dispose() {
    disposed = true; catalogGeneration++; graphGeneration++; catalogRequest?.abort(); graphRequest?.abort();
  }};
}

export async function mountPacks(doc, fetcher = fetch) {
  const el = id => doc.getElementById(id);
  let map, collection = null;
  const empty = () => ({type: 'FeatureCollection', features: []});
  function fit() {
    if (!map || !collection?.features.length) return;
    const bounds = collectionBounds(collection);
    if (bounds) map.fitBounds(bounds, {padding: 35, maxZoom: 14, duration: 0});
  }
  function render(result) {
    el('pack-status').textContent = result.message ?? 'Выберите набор данных.';
    el('pack-status').dataset.state = result.state;
    if (result.packs) {
      el('pack-select').replaceChildren();
      const placeholder = doc.createElement('option'); placeholder.value = ''; placeholder.textContent = 'Выберите набор';
      el('pack-select').append(placeholder);
      for (const pack of result.packs) {
        const option = doc.createElement('option'); option.value = pack.id;
        option.textContent = `${pack.name} · ${pack.status === 'ready' ? 'доступен' : 'планируется'}`;
        el('pack-select').append(option);
      }
      el('pack-select').disabled = !result.packs.length;
    }
    el('pack-id').textContent = result.pack?.id ?? '—';
    el('pack-version').textContent = result.pack?.graph_version ?? '—';
    el('pack-edges').textContent = result.roads ? String(result.roads.features.length) : '—';
    el('pack-retry').disabled = !result.pack || result.pack.status !== 'ready' || !result.pack.graph_version;
    collection = result.roads ?? null;
    map?.getSource('pack-roads')?.setData(collection ?? empty());
    fit();
  }
  const response = await fetcher('./data-packs-config.json', {cache: 'no-store'});
  if (!response.ok) throw Error('Не удалось прочитать настройки каталога');
  const config = await response.json();
  if (typeof config.apiUrl !== 'string' || !config.apiUrl.trim()) throw Error('Не задан адрес API');
  const controller = createPackController({fetcher, apiUrl: config.apiUrl.replace(/\/$/, ''), render});
  el('pack-select').addEventListener('change', () => controller.select(el('pack-select').value));
  el('pack-retry').addEventListener('click', () => controller.select(el('pack-select').value));
  el('pack-reload').addEventListener('click', controller.reload);
  const ready = controller.reload();
  try {
    const lib = await import('./maplibre-gl.mjs');
    map = new lib.Map({container: 'pack-map', center: [0, 0], zoom: 1,
      style: {version: 8, sources: {}, layers: [{id: 'background', type: 'background', paint: {'background-color': '#10202c'}}]}});
    map.addControl(new lib.NavigationControl());
    map.on('load', () => {
      map.addSource('pack-roads', {type: 'geojson', data: collection ?? empty()});
      map.addLayer({id: 'pack-roads', type: 'line', source: 'pack-roads', paint: {'line-color': '#80d7c5', 'line-width': 3}});
      fit(); el('pack-map-status').textContent = 'Карта готова.';
    });
    map.on('error', () => { el('pack-map-status').textContent = 'Ошибка карты. Каталог и сведения о графе доступны.'; });
  } catch { el('pack-map-status').textContent = 'Карта недоступна. Каталог и сведения о графе доступны.'; }
  await ready;
  const requestedPack = new URLSearchParams(globalThis.location?.search ?? '').get('pack');
  if (requestedPack && [...el('pack-select').options].some(option => option.value === requestedPack)) {
    el('pack-select').value = requestedPack;
    await controller.select(requestedPack);
  }
  return {reload: controller.reload, dispose() { controller.dispose(); map?.remove(); }};
}

if (typeof document !== 'undefined' && document.getElementById('pack-select')) {
  let controller, leaving = false;
  window.addEventListener('pagehide', event => {
    if (!event.persisted) { leaving = true; controller?.dispose(); }
  });
  mountPacks(document).then(value => { controller = value; if (leaving) controller.dispose(); }).catch(error => {
    document.getElementById('pack-status').textContent = error.message;
    document.getElementById('pack-reload').onclick = () => window.location.reload();
  });
}
