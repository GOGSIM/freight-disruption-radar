import {mountAnalyticsView} from "../../features/unified-analytics/analytics-view.js";

// The shell owns the map and URL. The analytics view owns requests, filters and its table.
export function mountAnalytics({root, store, api, fetcher, onNavigate = () => {}, mountView = mountAnalyticsView}) {
  let pack;
  let started = false;
  const view = mountView({
    container: root,
    apiUrl: api.url,
    fetcher,
    onSelection(selection) {
      if (!started || store.get().pack !== pack) return;
      store.update(s => ({...s, analytics: {...s.analytics, selection}}));
      onNavigate();
    },
    onResult({state, model, message}) {
      if (!started || store.get().pack !== pack) return;
      const collections = model?.collections;
      const layers = collections ? {
        freight: model.kind === "eu" ? undefined : collections.analytics,
        zones: model.kind === "eu" ? collections.analytics : undefined,
        hazards: collections.hazards,
        affected: collections.affected,
        load: collections.loads,
      } : null;
      store.update(s => ({...s, analytics: {
        ...s.analytics,
        status: model ? "ready" : state === "idle" ? "options" : state,
        data: model ? {layers, metrics: model.metrics, context: model.mapContext, release_ids: model.identity.releaseIds} : null,
        identity: model?.identity ?? null,
        error: message ?? null,
      }}));
    },
  });
  const unsubscribe = store.subscribe(state => {
    if (state.pack !== pack || (started && state.analytics.status === "idle")) {
      // Invalidate the old view before assigning its replacement territory.
      const wasStarted = started;
      started = false;
      if (wasStarted) view.suspend();
      pack = state.pack;
    }
    if (state.view !== "analytics") {
      view.hide();
      return;
    }
    if (started) return;
    started = true;
    void view.setContext({
      pack,
      graphVersion: state.capabilities?.graph?.graph_version ?? "dev-mini-v1",
      query: state.analytics.selection,
      reset: true,
    });
  });
  return {dispose() {unsubscribe(); view.dispose();}};
}
