const POSITION = "w17Position";

// Keep the browser's history intact when the user cancels an in-app traversal.
export function createHistoryNavigation(win) {
  const history = win.history;
  const positionOf = state => Number.isSafeInteger(state?.[POSITION]) ? state[POSITION] : null;
  let accepted = positionOf(history.state) ?? 0;
  let sequence = 0;
  let bounceTo = null;
  if (positionOf(history.state) === null) {
    history.replaceState({...history.state, [POSITION]: accepted}, "", win.location.href);
  }

  function write(href, replace) {
    if (href === win.location.href) return;
    const current = positionOf(history.state) ?? accepted;
    const position = replace ? current : current + 1;
    history[replace ? "replaceState" : "pushState"]({...history.state, [POSITION]: position}, "", href);
    if (!replace) {sequence++; bounceTo = null; accepted = position;}
  }

  async function traverse(event, restore) {
    const target = positionOf(event.state);
    if (bounceTo !== null && target === bounceTo) {
      bounceTo = null;
      return;
    }
    bounceTo = null;
    const token = ++sequence;
    const previous = accepted;
    const known = target !== null && target !== previous;
    const changed = await restore(win.location.href, {keepHistoryOnReject: known});
    if (token !== sequence) return;
    if (changed === false && known) {
      bounceTo = previous;
      history.go(previous - target);
    } else if (changed !== false) {
      accepted = target ?? previous;
      if (target === null) history.replaceState({...history.state, [POSITION]: accepted}, "", win.location.href);
    }
  }

  return {write, traverse};
}
