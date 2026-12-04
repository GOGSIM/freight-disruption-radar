import { GROUPS } from './shared-map.js';

// Shell owns the map; controls observe the same state as all other consumers.
export function mountMapControls({container, adapter, getRouteGeometry = () => null}) {
  const doc = container.ownerDocument, root = doc.createElement('div');
  root.className = 'fdr-map-controls';
  const layers = doc.createElement('details'); layers.className = 'fdr-layers'; layers.open = true;
  const heading = doc.createElement('summary'); heading.textContent = 'Слои'; layers.append(heading);
  const legend = doc.createElement('details'); legend.className = 'fdr-legend'; legend.open = true;
  const legendHeading = doc.createElement('summary'); legendHeading.textContent = 'Условные обозначения'; legend.append(legendHeading);
  const listeners = [], entries = {};
  const listen = (el, event, fn) => { el.addEventListener(event, fn); listeners.push(() => el.removeEventListener(event, fn)); };
  const names = {coverage: 'Граница территории', analytics: 'Аналитические области', roads: 'Дорожная сеть', loads: 'Нагрузка рёбер', affected: 'Затронутые участки', hazards: 'Угрозы', closures: 'Перекрытия', baseline: 'Альтернативный маршрут', route: 'Основной маршрут', endpoints: 'Точки А и Б', selection: 'Выбранный объект'};
  for (const [name, item] of Object.entries(GROUPS)) {
    const label = doc.createElement('label'), input = doc.createElement('input');
    input.type = 'checkbox'; input.checked = true; label.append(input, doc.createTextNode(names[name] ?? item.label)); layers.append(label);
    const row = doc.createElement('div'), swatch = doc.createElement('span');
    row.className = 'fdr-legend-row';
    swatch.className = `fdr-swatch fdr-swatch-${name}`; swatch.style.setProperty('--swatch-color', item.color);
    if (item.dash) swatch.classList.add('fdr-dashed');
    row.append(swatch, doc.createTextNode(names[name] ?? item.label)); legend.append(row);
    entries[name] = {label, input, row, swatch};
    listen(input, 'change', () => adapter.setLayerVisibility(name, input.checked));
  }
  const fit = doc.createElement('button'); fit.type = 'button'; fit.className = 'fdr-fit'; fit.textContent = '⛶  Показать весь маршрут';
  listen(fit, 'click', () => adapter.fitRoute(getRouteGeometry()));
  const status = doc.createElement('div'); status.className = 'fdr-map-status'; status.setAttribute('role', 'status'); status.hidden = true;
  const text = doc.createElement('span'), retry = doc.createElement('button'); retry.type = 'button'; retry.textContent = 'Повторить'; retry.hidden = true;
  listen(retry, 'click', () => adapter.retryBasemap()); status.append(text, retry);
  const unsubscribe = adapter.subscribe(state => {
    if(state.roads) entries.roads.swatch.style.setProperty('--swatch-color', state.demoNodes?.count ? GROUPS.demoNodes.color : GROUPS.roads.color);
    let visibleCount = 0;
    for (const [name, {count, visible}] of Object.entries(state)) {
      const e = entries[name]; e.input.checked = visible; e.label.hidden = count === 0;
      e.row.hidden = count === 0 || !visible; if (!e.row.hidden) visibleCount++;
    }
    legend.hidden = visibleCount === 0;
    fit.hidden = !state.route.count && !state.baseline.count;
  });
  root.append(layers, legend, fit, status); container.append(root);
  return {
    report({state, message}) {
      text.textContent = state === 'tiles-error' ? 'Не удалось загрузить фон карты. Слои данных доступны.' : message;
      status.dataset.state = state; status.hidden = state === 'ready'; retry.hidden = state !== 'tiles-error';
    },
    dispose() { unsubscribe(); listeners.forEach(off => off()); root.remove(); },
  };
}
