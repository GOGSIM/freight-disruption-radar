import { GROUPS } from './shared-map.js';

// Mount inside shell's map region. Returns a teardown; never owns the Map.
export function mountMapControls({container, adapter, getRouteGeometry = () => null}) {
  const doc = container.ownerDocument, root = doc.createElement('div');
  root.className = 'fdr-map-controls';
  const layers = doc.createElement('details'); layers.className = 'fdr-layers'; layers.open = true;
  const heading = doc.createElement('summary'); heading.textContent = 'Слои'; layers.append(heading);
  const legend = doc.createElement('details'); legend.className = 'fdr-legend'; legend.open = true;
  const legendHeading = doc.createElement('summary'); legendHeading.textContent = 'Условные обозначения'; legend.append(legendHeading);
  const listeners = [];
  const listen = (el, event, fn) => { el.addEventListener(event, fn); listeners.push(() => el.removeEventListener(event, fn)); };
  for (const [name, item] of Object.entries(GROUPS)) {
    const label = doc.createElement('label'), input = doc.createElement('input');
    input.type = 'checkbox'; input.checked = true; label.append(input, doc.createTextNode(item.label)); layers.append(label);
    const row = doc.createElement('div'), swatch = doc.createElement('span');
    swatch.className = 'fdr-swatch'; swatch.style.borderColor = item.color;
    if (item.dash) swatch.style.borderTopStyle = 'dashed';
    row.append(swatch, doc.createTextNode(item.label)); legend.append(row);
    listen(input, 'change', () => { adapter.setLayerVisibility(name, input.checked); row.hidden = !input.checked; });
  }
  const fit = doc.createElement('button'); fit.type = 'button'; fit.className = 'fdr-fit'; fit.textContent = 'Показать весь маршрут';
  listen(fit, 'click', () => adapter.fitRoute(getRouteGeometry()));
  const status = doc.createElement('div'); status.className = 'fdr-map-status'; status.setAttribute('role', 'status');
  const text = doc.createElement('span'), retry = doc.createElement('button'); retry.type = 'button'; retry.textContent = 'Повторить подложку'; retry.hidden = true;
  listen(retry, 'click', () => adapter.retryBasemap()); status.append(text, retry);
  root.append(layers, legend, fit, status); container.append(root);
  return {
    report({state, message}) { text.textContent = message; status.dataset.state = state; retry.hidden = state !== 'tiles-error'; },
    dispose() { listeners.forEach(off => off()); root.remove(); },
  };
}
