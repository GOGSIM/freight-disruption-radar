import {validateSnapshot, totals} from "../../features/mvp/mvp.js";
import {validateEu} from "../../features/international/international.js";

const nf = new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 2});
const node = (doc, tag, text, className) => {const n = doc.createElement(tag); if (text !== undefined) n.textContent = text; if (className) n.className = className; return n;};

// Thin integration of existing read-only analytics. Participant 1 can replace
// this mount through the shell dependency, with no page lifecycle or new Map.
export function mountAnalytics({root, store, api, showDetails, onNavigate = () => {}}) {
  const doc = root.ownerDocument;
  let pack, started = false, epoch = 0, active, draft = {}, disposed = false, renderedAnalytics;
  const current = token => !disposed && token === epoch;
  function begin() {active?.abort(); active = new AbortController(); const token = ++epoch; store.update(s => ({...s, analytics: {...s.analytics, status: "loading", data: null, error: null, identity: null}})); return token;}
  function error(token, e) {if (current(token)) store.update(s => ({...s, analytics: {...s.analytics, status: "error", data: null, error: e.message, identity: null}}));}
  async function load() {
    const selectedPack = store.get().pack, token = begin();
    try {
      if (selectedPack === "osm-houston-downtown") throw Error("Аналитика Houston для этого extract не подготовлена. Учебные показатели Демо здесь не используются.");
      if (selectedPack === "eu-nl-de-be-2024") {
        const data = validateEu((await api.json("/international", {signal: active.signal})).data);
        if (current(token)) store.update(s => ({...s, analytics: {...s.analytics, status: "ready", data, identity: JSON.stringify([selectedPack, data.release_ids, data.period_start, data.period_end])}}));
      } else {
        const [runsResult, optionsResult] = await Promise.all([api.json("/impacts?limit=200", {signal: active.signal}), api.json("/exposure/options", {signal: active.signal})]);
        if (!current(token)) return;
        if (!Array.isArray(runsResult.data) || !Array.isArray(optionsResult.data.freight_periods) || !Array.isArray(optionsResult.data.assignment_versions)) throw Error("Некорректные списки аналитики API.");
        const runs = runsResult.data.filter(r => r.graph_version === "dev-mini-v1");
        const options = {...optionsResult.data, freight_periods: optionsResult.data.freight_periods.filter(p => p.provenance_kind === "synthetic")};
        const saved = store.get().analytics.selection;
        if (saved && (!runs.some(r => r.run_id === saved.run_id)
            || !options.freight_periods.some(p => p.freight_release_id === saved.freight_release_id && p.period_start === saved.period_start && p.period_end === saved.period_end)
            || !options.assignment_versions.some(v => v.assignment_version === saved.assignment_version && v.graph_version === runs.find(r => r.run_id === saved.run_id)?.graph_version && v.network_release_id === runs.find(r => r.run_id === saved.run_id)?.network_release_id))) throw Error("Сохранённая аналитическая выборка недоступна. Обновите списки и выберите её заново.");
        draft = {run_id: saved?.run_id ?? runs[0]?.run_id ?? "", period: String(Math.max(0, options.freight_periods.findIndex(p => p.freight_release_id === saved?.freight_release_id && p.period_start === saved?.period_start && p.period_end === saved?.period_end))), assignment_version: saved?.assignment_version ?? ""};
        store.update(s => ({...s, analytics: {...s.analytics, status: "options", runs, options}}));
        if (saved) await snapshot();
      }
    } catch (e) {error(token, e);}
  }
  function assignments(state) {
    const run = state.analytics.runs.find(r => r.run_id === draft.run_id);
    return state.analytics.options?.assignment_versions.filter(v => v.graph_version === run?.graph_version && v.network_release_id === run?.network_release_id) ?? [];
  }
  async function snapshot() {
    const state = store.get(), period = state.analytics.options?.freight_periods[Number(draft.period)], versions = assignments(state);
    if (!period || !draft.run_id || !versions.some(v => v.assignment_version === draft.assignment_version)) {store.update(s => ({...s, analytics: {...s.analytics, error: "Выберите событие, период и версию назначения маршрутов."}})); return;}
    const query = {run_id: draft.run_id, freight_release_id: period.freight_release_id, assignment_version: draft.assignment_version, period_start: period.period_start, period_end: period.period_end};
    const token = begin();
    try {
      const data = validateSnapshot((await api.json(`/mvp?${new URLSearchParams(query)}`, {signal: active.signal})).data, query);
      if (data.context.graph_version !== "dev-mini-v1") throw Error("Аналитика относится к другой территории.");
      if (current(token)) {store.update(s => ({...s, analytics: {...s.analytics, status: "ready", selection: query, data, identity: JSON.stringify(query)}})); onNavigate();}
    } catch (e) {error(token, e);}
  }
  function select(label, entries, value, onChange) {
    const wrapper = node(doc, "label", label), el = doc.createElement("select");
    el.setAttribute("aria-label", label); el.dataset.analyticsControl = label;
    for (const [id, title] of entries) {const option = node(doc, "option", title); option.value = id; el.append(option);}
    el.value = value; el.disabled = !entries.length; el.addEventListener("change", () => onChange(el.value)); wrapper.append(el); return wrapper;
  }
  function clearSelection() {active?.abort(); epoch++; store.update(s => ({...s, analytics: {...s.analytics, status: "options", selection: null, identity: null, data: null, error: null}})); onNavigate();}
  function metric(parent, label, value) {const item = node(doc, "div", label, "analytics-kpi"); item.append(node(doc, "strong", value)); parent.append(item);}
  function showTable(state) {
    const data = state.analytics.data, table = node(doc, "table", undefined, "analytics-table");
    const rows = state.pack === "dev-mini"
      ? [["Товар", "Всего, т", "Затронуто, т", "Потоков"], ...data.exposure.commodities.map(c => [c.commodity, nf.format(c.total_tonnage), data.exposure.temporal_overlap ? nf.format(c.exposed_tonnage) : "Периоды не совпадают", String(c.total_flows)])]
      : [["Событие", "Начало", "Конец", "Геометрия"], ...data.layers.hazards.features.map(f => [f.properties.source_record_id, f.properties.start_at, f.properties.end_at ?? "Неизвестно", "Центроид, не контур затопления"])];
    rows.forEach((values, i) => {const tr = doc.createElement("tr"); values.forEach(v => tr.append(node(doc, i ? "td" : "th", v))); table.append(tr);});
    const wrap = node(doc, "div", undefined, "table-scroll"); wrap.append(table); showDetails("Подробные таблицы", wrap);
  }
  function render(state) {
    const focusKey = root.contains?.(doc.activeElement) ? doc.activeElement?.dataset?.analyticsControl : null;
    root.replaceChildren(); const a = state.analytics;
    const status = node(doc, "p", a.error ?? (a.status === "loading" ? "Чтение аналитики…" : a.status === "ready" ? "Данные загружены из БД." : "Выберите согласованную аналитическую выборку."), "status"); status.setAttribute("role", "status"); if (a.error) status.dataset.state = "error"; root.append(status);
    if (state.pack === "eu-nl-de-be-2024" && a.status === "error") {
      const help = node(doc, "p", "Обычный запуск проекта не загружает EU-аналитику. Подготовьте полный EU-набор с проверенным архивом источников по README, затем нажмите «Обновить данные». ", "hint");
      const guide = node(doc, "a", "Инструкция подготовки данных"); guide.href = "https://github.com/GOGSIM/freight-disruption-radar/blob/main/README.md"; guide.target = "_blank"; guide.rel = "noopener"; help.append(guide); root.append(help);
    }
    if (state.pack === "dev-mini" && a.options) {
      const versions = assignments(state);
      if (!versions.some(v => v.assignment_version === draft.assignment_version)) draft.assignment_version = versions[0]?.assignment_version ?? "";
      root.append(select("Событие", a.runs.map(r => [r.run_id, `${r.event} · ${r.impact_version}`]), draft.run_id, value => {draft.run_id = value; clearSelection();}),
        select("Период", a.options.freight_periods.map((p, i) => [String(i), `${p.period_start} — ${p.period_end}`]), draft.period, value => {draft.period = value; clearSelection();}),
        select("Назначенные маршруты", versions.map(v => [v.assignment_version, v.assignment_version]), draft.assignment_version, value => {draft.assignment_version = value; clearSelection();}));
      const button = node(doc, "button", "Показать аналитику", "primary full"); button.type = "button"; button.dataset.analyticsControl = "load"; button.disabled = a.status === "loading" || !versions.length || !a.options.freight_periods.length; button.addEventListener("click", snapshot); root.append(button);
    }
    if (a.status === "ready" && a.data) {
      const data = a.data, metrics = node(doc, "div", undefined, "analytics-kpis"); root.append(metrics);
      if (state.pack === "dev-mini") {
        const t = totals(data.exposure);
        metric(metrics, "Всего грузов", `${nf.format(t.tonnage)} т`); metric(metrics, "Затронуто грузов", data.exposure.temporal_overlap ? `${nf.format(t.exposed)} т` : "Периоды не совпадают");
        metric(metrics, "Уникальных грузопотоков", nf.format(t.flows)); metric(metrics, "Покрытие маршрутами", t.flows ? `${nf.format(100 * t.assigned / t.flows)}%` : "Нет потоков");
        metric(metrics, "Затронутых переходов", String(data.layers.affected.total));
        root.append(node(doc, "p", "Учебные данные. Нагрузка по рёбрам не равна числу уникальных перевозок. ML-контекст маршрута не относится автоматически к этой DB-выборке.", "hint"));
      } else {
        metric(metrics, "Грузопоток EU", `${nf.format(data.total_tonnage)} т`); metric(metrics, "GDACS события", String(data.layers.hazards.total)); metric(metrics, "Стоимость", "Нет данных (NULL)");
        root.append(node(doc, "p", `${data.period_start} — ${data.period_end}. Закреплённые Eurostat / GISCO / GDACS. Точки GDACS — центроиды, не зоны затопления. EU ML недоступен. Объёмы не распределены по рёбрам.`, "hint"));
        const credit = node(doc, "p", "Границы © EuroGeographics / GISCO 2024, масштаб 1:20 млн. ", "hint"); const link = node(doc, "a", "Источник и условия использования"); link.href = "https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units/countries"; credit.append(link); root.append(credit);
      }
      const rows = state.pack === "dev-mini" ? data.exposure.commodities.map(c => ({name: c.commodity, tonnage: c.total_tonnage})) : data.commodities;
      const total = rows.reduce((n, c) => n + c.tonnage, 0);
      for (const row of rows) {root.append(node(doc, "p", `${row.name}: ${nf.format(row.tonnage)} т`, "hint")); const bar = node(doc, "div", undefined, "commodity-bar"); bar.style.width = `${total ? row.tonnage / total * 100 : 0}%`; root.append(bar);}
      const details = node(doc, "button", "Открыть подробные таблицы", "quiet full details-link"); details.type = "button"; details.dataset.analyticsControl = "details"; details.addEventListener("click", () => showTable(store.get())); root.append(details);
    }
    const retry = node(doc, "button", "Обновить данные", "quiet full"); retry.type = "button"; retry.dataset.analyticsControl = "retry"; retry.disabled = a.status === "loading"; retry.addEventListener("click", load); root.append(retry);
    if (focusKey) [...root.querySelectorAll("[data-analytics-control]")].find(n => n.dataset.analyticsControl === focusKey && !n.disabled)?.focus({preventScroll:true});
  }
  const unsubscribe = store.subscribe(state => {
    if (state.pack !== pack) {pack = state.pack; active?.abort(); epoch++; started = false; draft = {};}
    if (started && state.analytics.status === "idle") {active?.abort(); epoch++; started = false; draft = {};}
    if (state.view === "analytics" && !started) {started = true; void load(); return;}
    if (state.view === "analytics" && renderedAnalytics !== state.analytics) {renderedAnalytics = state.analytics; render(state);}
  });
  return {dispose() {disposed = true; epoch++; active?.abort(); unsubscribe();}};
}
