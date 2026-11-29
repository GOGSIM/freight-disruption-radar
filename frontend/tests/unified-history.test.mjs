import assert from "node:assert/strict";
import test from "node:test";
import {createHistoryNavigation} from "../src/app/unified/history-navigation.js";

test("cancelled Back and Forward preserve both history entries and do not restore twice", async () => {
  const entries = [{state: null, href: "https://local.test/?view=route"}];
  let index = 0;
  const calls = [];
  const win = {
    location: {get href() {return entries[index].href;}},
    history: {
      get state() {return entries[index].state;},
      replaceState(state, _title, href) {entries[index] = {state, href};},
      pushState(state, _title, href) {entries.splice(++index, entries.length, {state, href});},
      go(delta) {calls.push(delta); index += delta;},
    },
  };
  const nav = createHistoryNavigation(win);
  const scenarios = "https://local.test/?view=scenarios";
  const analytics = "https://local.test/?view=analytics";
  nav.write(scenarios, false);
  nav.write(analytics, true);
  const original = structuredClone(entries);
  const event = () => ({state:win.history.state});
  let prompts = 0;
  const refuse = async (_href, {keepHistoryOnReject}) => {prompts++; assert.equal(keepHistoryOnReject, true); return false;};
  index = 0;
  await nav.traverse(event(), refuse);
  assert.equal(index, 1);
  await nav.traverse(event(), refuse);
  assert.equal(prompts, 1);
  assert.deepEqual(entries, original);
  index = 0;
  await nav.traverse(event(), async () => true);
  index = 1;
  await nav.traverse(event(), refuse);
  assert.equal(index, 0);
  await nav.traverse(event(), refuse);
  assert.equal(prompts, 2);
  assert.deepEqual(calls, [1, -1]);
  assert.deepEqual(entries, original);
});
