import test from "node:test";
import assert from "node:assert/strict";
import {
  HISTORY_DEPTH,
  SEND_DELAY_MS,
  apply,
  emptyState,
  undoLabel,
} from "../src/baskets.js";

const T = 1_000_000;
const run = (state, action, now = T) => apply(state, action, now);
const add = (state, url, title = url, basket) =>
  run(state, { type: "add", basket, url, title }).state;
const urls = (state, basket = state.selected) => state.baskets[basket].map((i) => i.url);

test("constants and emptyState", () => {
  assert.equal(HISTORY_DEPTH, 20);
  assert.equal(SEND_DELAY_MS, 10_000);
  assert.deepEqual(emptyState(), {
    selected: "inbox",
    baskets: { inbox: [] },
    history: [],
    pendingSend: null,
  });
});

test("add stores item with addedAt and pushes history", () => {
  const { state, notice } = run(emptyState(), { type: "add", url: "u1", title: "One" });
  assert.equal(notice, null);
  assert.deepEqual(state.baskets.inbox, [{ url: "u1", title: "One", addedAt: T }]);
  assert.equal(state.history.length, 1);
});

test("add targets the named basket", () => {
  let s = run(emptyState(), { type: "create", name: "Options" }).state;
  s = add(s, "u1", "One", "inbox");
  assert.deepEqual(urls(s, "inbox"), ["u1"]);
  assert.deepEqual(urls(s, "Options"), []);
});

test("duplicate add notices and adds no history", () => {
  const s = add(emptyState(), "u1");
  const r = run(s, { type: "add", url: "u1", title: "again" });
  assert.equal(r.notice, 'Already in "inbox"');
  assert.equal(r.state.history.length, 1);
  assert.equal(r.state.baskets.inbox.length, 1);
});

test("add then undo returns to empty", () => {
  const s = add(emptyState(), "u1");
  const r = run(s, { type: "undo" });
  assert.deepEqual(r.state.baskets, { inbox: [] });
  assert.equal(r.state.history.length, 0);
});

test("remove then undo restores item at original index", () => {
  let s = emptyState();
  for (const u of ["a", "b", "c"]) s = add(s, u);
  s = run(s, { type: "remove", basket: "inbox", url: "b" }).state;
  assert.deepEqual(urls(s), ["a", "c"]);
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(urls(s), ["a", "b", "c"]);
});

test("clear then undo restores all items", () => {
  let s = emptyState();
  for (const u of ["a", "b"]) s = add(s, u);
  s = run(s, { type: "clear", basket: "inbox" }).state;
  assert.deepEqual(urls(s), []);
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(urls(s), ["a", "b"]);
});

test("create trims, rejects empty, selects existing without history", () => {
  const empty = run(emptyState(), { type: "create", name: "   " });
  assert.equal(empty.notice, "Basket needs a name");
  assert.deepEqual(empty.state, emptyState());

  let s = run(emptyState(), { type: "create", name: "  Options  " }).state;
  assert.deepEqual(Object.keys(s.baskets), ["inbox", "Options"]);
  assert.equal(s.selected, "Options");
  assert.equal(s.history.length, 1);

  s = add(s, "u1");
  const again = run(s, { type: "create", name: " inbox " });
  assert.equal(again.state.selected, "inbox");
  assert.equal(again.state.history.length, s.history.length);
  const sameName = run(again.state, { type: "create", name: "Options" });
  assert.deepEqual(urls(sameName.state, "Options"), ["u1"]);
});

test("create then undo removes the basket and restores selection", () => {
  let s = run(emptyState(), { type: "create", name: "X" }).state;
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(Object.keys(s.baskets), ["inbox"]);
  assert.equal(s.selected, "inbox");
});

test("rename moves items, follows selection, undoable", () => {
  let s = add(emptyState(), "u1");
  s = run(s, { type: "rename", from: "inbox", to: " Later " }).state;
  assert.deepEqual(Object.keys(s.baskets), ["Later"]);
  assert.equal(s.selected, "Later");
  assert.deepEqual(urls(s), ["u1"]);
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(Object.keys(s.baskets), ["inbox"]);
  assert.equal(s.selected, "inbox");
});

test("rename onto an existing name is refused", () => {
  const s = run(emptyState(), { type: "create", name: "B" }).state;
  const r = run(s, { type: "rename", from: "inbox", to: "B" });
  assert.equal(r.notice, '"B" already exists');
  assert.deepEqual(r.state, s);
});

test("rename to empty is refused", () => {
  const r = run(emptyState(), { type: "rename", from: "inbox", to: " " });
  assert.equal(r.notice, "Basket needs a name");
  assert.deepEqual(r.state, emptyState());
});

test("delete then undo restores basket and items", () => {
  let s = run(emptyState(), { type: "create", name: "B" }).state;
  s = add(s, "u1");
  s = run(s, { type: "delete", name: "B" }).state;
  assert.deepEqual(Object.keys(s.baskets), ["inbox"]);
  assert.equal(s.selected, "inbox");
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(urls(s, "B"), ["u1"]);
  assert.equal(s.selected, "B");
});

test("delete of the last basket recreates empty inbox", () => {
  let s = add(emptyState(), "u1");
  s = run(s, { type: "delete", name: "inbox" }).state;
  assert.deepEqual(s.baskets, { inbox: [] });
  assert.equal(s.selected, "inbox");
});

test("select changes selection without history", () => {
  let s = run(emptyState(), { type: "create", name: "B" }).state;
  const before = s.history.length;
  s = run(s, { type: "select", name: "inbox" }).state;
  assert.equal(s.selected, "inbox");
  assert.equal(s.history.length, before);
});

test("startSend on empty basket says nothing to send", () => {
  const r = run(emptyState(), { type: "startSend", basket: "inbox" });
  assert.equal(r.notice, "Nothing to send");
  assert.equal(r.state.pendingSend, null);
});

test("startSend sets pendingSend with delay and no history", () => {
  let s = add(emptyState(), "a");
  s = add(s, "b");
  const h = s.history.length;
  const r = run(s, { type: "startSend", basket: "inbox" }, 5000);
  assert.deepEqual(r.state.pendingSend, {
    basket: "inbox",
    urls: ["a", "b"],
    sendAt: 5000 + SEND_DELAY_MS,
  });
  assert.equal(r.state.history.length, h);
});

test("undo while pending clears only the pending send", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  const r = run(s, { type: "undo" });
  assert.equal(r.state.pendingSend, null);
  assert.deepEqual(r.state.baskets, s.baskets);
  assert.equal(r.state.history.length, s.history.length);
});

test("cancelSend clears pending and touches nothing else", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  const r = run(s, { type: "cancelSend" });
  assert.equal(r.state.pendingSend, null);
  assert.deepEqual(r.state.baskets, s.baskets);
  assert.equal(r.state.history.length, s.history.length);
});

test("sendDone removes sent urls, clears pending, pushes barrier", () => {
  let s = add(emptyState(), "a");
  s = add(s, "b");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  s = add(s, "c");
  const r = run(s, { type: "sendDone", basket: "inbox", sentUrls: ["a", "b"] });
  assert.deepEqual(urls(r.state), ["c"]);
  assert.equal(r.state.pendingSend, null);
  const top = r.state.history.at(-1);
  assert.deepEqual(top, { label: "Sent 2 to ytk", barrier: true });
});

test("undo on a barrier pops it, keeps baskets, and warns", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  s = run(s, { type: "sendDone", basket: "inbox", sentUrls: ["a"] }).state;
  const r = run(s, { type: "undo" });
  assert.equal(r.notice, "Sent to ytk; that cannot be undone");
  assert.deepEqual(r.state.baskets, s.baskets);
  assert.equal(r.state.history.length, s.history.length - 1);
});

test("undo never reaches past a send in a single press", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  s = run(s, { type: "sendDone", basket: "inbox", sentUrls: ["a"] }).state;
  s = run(s, { type: "undo" }).state;
  assert.deepEqual(urls(s), []);
  assert.equal(undoLabel(s), null);
});

test("sendFailed keeps items, clears pending, reports error", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  const r = run(s, { type: "sendFailed", basket: "inbox", error: "connection refused" });
  assert.equal(r.notice, "Could not reach ytk: connection refused");
  assert.equal(r.state.pendingSend, null);
  assert.deepEqual(urls(r.state), ["a"]);
});

test("history keeps the newest 20: 25 adds then 25 undos leaves 5", () => {
  let s = emptyState();
  for (let i = 0; i < 25; i++) s = add(s, `u${i}`);
  assert.equal(s.history.length, HISTORY_DEPTH);
  for (let i = 0; i < 25; i++) s = run(s, { type: "undo" }).state;
  assert.equal(s.baskets.inbox.length, 5);
});

test("undo with empty history notices", () => {
  const r = run(emptyState(), { type: "undo" });
  assert.equal(r.notice, "Nothing to undo");
  assert.deepEqual(r.state, emptyState());
});

test("apply is pure: input deep-equals its pre-call copy", () => {
  let s = add(emptyState(), "a");
  s = run(s, { type: "create", name: "B" }).state;
  const actions = [
    { type: "add", url: "z", title: "z" },
    { type: "remove", basket: "inbox", url: "a" },
    { type: "clear", basket: "inbox" },
    { type: "create", name: "C" },
    { type: "rename", from: "B", to: "D" },
    { type: "delete", name: "B" },
    { type: "select", name: "inbox" },
    { type: "startSend", basket: "inbox" },
    { type: "cancelSend" },
    { type: "sendDone", basket: "inbox", sentUrls: ["a"] },
    { type: "sendFailed", basket: "inbox", error: "x" },
    { type: "undo" },
  ];
  for (const a of actions) {
    const copy = structuredClone(s);
    apply(s, a, T);
    assert.deepEqual(s, copy, a.type);
  }
});

test("undoLabel", () => {
  assert.equal(undoLabel(emptyState()), null);
  let s = run(emptyState(), { type: "add", url: "u", title: "Iron condor setup" }).state;
  assert.equal(undoLabel(s), 'Undo: added "Iron condor setup"');
  s = run(s, { type: "remove", basket: "inbox", url: "u" }).state;
  assert.equal(undoLabel(s), 'Undo: removed "Iron condor setup"');
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  s = add(s, "v", "V");
  s = run(s, { type: "startSend", basket: "inbox" }).state;
  assert.equal(undoLabel(s), "Undo: cancel send");
});

test("undo after a send never brings sent links back", () => {
  let s = emptyState();
  s = apply(s, { type: "add", url: "https://a/1", title: "A" }, 1).state;
  s = apply(s, { type: "add", url: "https://a/2", title: "B" }, 2).state;
  s = apply(s, { type: "startSend", basket: "inbox" }, 3).state;
  s = apply(s, { type: "sendDone", basket: "inbox", sentUrls: ["https://a/1", "https://a/2"] }, 4).state;
  const first = apply(s, { type: "undo" }, 5);
  assert.equal(first.notice, "Sent to ytk; that cannot be undone");
  const second = apply(first.state, { type: "undo" }, 6);
  assert.deepEqual(second.state.baskets.inbox, []);
  assert.equal(second.notice, "Nothing to undo");
});

test("startSend holds Instagram links in the basket and sends the rest", () => {
  const yt = "https://www.youtube.com/watch?v=a";
  const ig = "https://www.instagram.com/reel/abc";
  let s = emptyState();
  for (const url of [yt, ig]) s = apply(s, { type: "add", url, title: url }, 0).state;
  const started = apply(s, { type: "startSend", basket: "inbox" }, 0);
  assert.deepEqual(started.state.pendingSend.urls, [yt]);
  assert.equal(started.notice, "Instagram is paused; 1 link stays here");
  const done = apply(started.state, { type: "sendDone", basket: "inbox", sentUrls: [yt] }, 1);
  assert.deepEqual(done.state.baskets.inbox.map((i) => i.url), [ig]);
});

test("startSend on an Instagram-only basket sends nothing", () => {
  const url = "https://www.instagram.com/p/abc";
  const s = apply(emptyState(), { type: "add", url, title: "x" }, 0).state;
  const r = apply(s, { type: "startSend", basket: "inbox" }, 0);
  assert.equal(r.state.pendingSend, null);
  assert.equal(r.notice, "Instagram is paused; 1 link stays here");
});
