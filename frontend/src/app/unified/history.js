const KEY = "fdrUnifiedHistory";
const objectState = value => value && typeof value === "object" && !Array.isArray(value) ? value : {};
const validIndex = value => Number.isSafeInteger(value) && value >= 0;
const markerOf = value => {
  const marker = objectState(value)[KEY];
  return typeof marker?.session === "string" && marker.session && validIndex(marker.index) ? marker : null;
};

// Store only a small position marker. Drafts, requests and geometry stay out of
// history.state; the browser remains the owner of its actual entry stack.
export function createHistoryNavigation({window: win, restore}) {
  const history = win.history;
  const knownSessions = new Set();
  const newSession = () => {const session = `${Date.now()}-${Math.random().toString(36).slice(2)}`; knownSessions.add(session); return session;};
  let generation = 0, visit = 0, pending = null, rollback = null, disposed = false;
  const nativeIndex = () => validIndex(win.navigation?.currentEntry?.index) ? win.navigation.currentEntry.index : null;
  const stateWith = (value, session, index) => ({...objectState(value), [KEY]: {session, index}});
  const initialMarker = markerOf(history.state);
  if (initialMarker) knownSessions.add(initialMarker.session);
  else history.replaceState(stateWith(history.state, newSession(), 0), "", win.location.href);
  const position = () => {
    const marker = markerOf(history.state), known = marker && knownSessions.has(marker.session);
    return {href: win.location.href, native: nativeIndex(), visit,
      session: known ? marker.session : null, index: known ? marker.index : null};
  };
  let committed = position();
  const same = (a, b) => a.href === b.href && (a.native !== null && b.native !== null
    ? a.native === b.native : a.session !== null && b.session !== null
      ? a.session === b.session && a.index === b.index
      : a.session === null && b.session === null && a.visit === b.visit);

  function write(href, replace) {
    const current = position();
    if (href === win.location.href) {committed = current; return;}
    // Unknown entries stay unknown during normalization. A new explicit push
    // starts its own ordered segment instead of borrowing another segment's index.
    const state = current.session === null
      ? replace ? history.state : stateWith(history.state, newSession(), 0)
      : stateWith(history.state, current.session, current.index + (replace ? 0 : 1));
    history[replace ? "replaceState" : "pushState"](state, "", href);
    visit++;
    committed = position();
  }
  function navigate(href, replace = false) {
    if (disposed) return;
    // restore() can canonicalize its URL, and an explicit input can supersede an
    // async restore. Apply that latest write only at the final browser position.
    const defer = target => {target.write = {href, replace: target.write?.replace === false ? false : replace};};
    if (pending) {defer(pending); return;}
    if (rollback) {defer(rollback); return;}
    write(href, replace);
  }
  function returnToCurrent(writeAfter = null) {
    const current = position();
    if (same(current, committed)) {if (writeAfter) write(writeAfter.href, writeAfter.replace); return;}
    const delta = committed.native !== null && current.native !== null
      ? committed.native - current.native
      : committed.session !== null && committed.session === current.session
        ? committed.index - current.index : null;
    if (delta === null || delta === 0) {
      // Unknown third-party entries cannot be reversed safely with the legacy
      // History API. Never guess a direction or overwrite a neighboring entry.
      throw Error("Не удалось отменить переход по истории. Используйте кнопки браузера, чтобы вернуться к прежней странице; черновик сохранён на экране.");
    }
    rollback = {target: committed, write: writeAfter};
    history.go(delta);
  }
  async function pop() {
    if (disposed) return;
    visit++;
    const target = position();
    if (rollback) {
      if (same(target, rollback.target)) {
        const deferred = rollback.write; rollback = null;
        if (deferred) write(deferred.href, deferred.replace);
      }
      return;
    }
    const token = ++generation;
    pending = {token, write: null};
    try {
      const accepted = await restore(target.href);
      if (disposed || token !== generation || !same(target, position())) return;
      const deferred = pending.write; pending = null;
      if (accepted === false) {returnToCurrent(deferred); return false;}
      committed = target;
      if (deferred) write(deferred.href, deferred.replace);
      return true;
    } catch (error) {
      if (token !== generation || disposed) return;
      if (!pending) throw error;
      pending = null;
      returnToCurrent();
      throw error;
    }
  }
  return {navigate, pop, dispose() {disposed = true; generation++; pending = rollback = null;}};
}
