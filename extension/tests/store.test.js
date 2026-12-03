import test from "node:test";
import assert from "node:assert/strict";
import { emptyState } from "../src/baskets.js";
import { dispatch, storageDeps, STATE_KEY } from "../src/store.js";

function memoryDeps(initial = emptyState(), delay = 0) {
  const box = { state: initial, saves: 0 };
  return {
    box,
    deps: {
      load: async () => {
        const snap = structuredClone(box.state);
        // Yield between load and save so an unserialized caller would lose its write.
        await new Promise((r) => setTimeout(r, delay));
        return snap;
      },
      save: async (s) => {
        box.state = structuredClone(s);
        box.saves += 1;
      },
      now: () => 1000,
    },
  };
}

const add = (n) => ({ type: "add", url: `https://www.youtube.com/watch?v=${n}`, title: n });

test("two concurrent adds both land", async () => {
  const { box, deps } = memoryDeps(emptyState(), 5);
  await Promise.all([dispatch(add("a"), deps), dispatch(add("b"), deps)]);
  assert.deepEqual(box.state.baskets.inbox.map((i) => i.title), ["a", "b"]);
});

test("state is saved after a changing action and returned", async () => {
  const { box, deps } = memoryDeps();
  const { state, notice } = await dispatch(add("a"), deps);
  assert.equal(box.saves, 1);
  assert.equal(notice, null);
  assert.equal(state.baskets.inbox.length, 1);
  assert.equal(box.state.baskets.inbox[0].addedAt, 1000);
});

test("a duplicate add returns its notice and the unchanged state", async () => {
  const { box, deps } = memoryDeps();
  await dispatch(add("a"), deps);
  const { notice } = await dispatch(add("a"), deps);
  assert.equal(notice, 'Already in "inbox"');
  assert.equal(box.state.baskets.inbox.length, 1);
});

test("a failing load does not break later dispatches", async () => {
  const { box, deps } = memoryDeps();
  let fail = true;
  const flaky = { ...deps, load: async () => { if (fail) throw new Error("boom"); return deps.load(); } };
  await assert.rejects(dispatch(add("a"), flaky), /boom/);
  fail = false;
  await dispatch(add("b"), flaky);
  assert.equal(box.state.baskets.inbox.length, 1);
});

test("storageDeps reads a missing key as emptyState and round-trips saves", async () => {
  const data = {};
  const area = {
    get: async (k) => (k in data ? { [k]: data[k] } : {}),
    set: async (o) => Object.assign(data, o),
  };
  const deps = storageDeps(area, () => 7);
  assert.deepEqual(await deps.load(), emptyState());
  await deps.save({ ...emptyState(), selected: "x" });
  assert.equal(data[STATE_KEY].selected, "x");
  assert.equal((await deps.load()).selected, "x");
  assert.equal(deps.now(), 7);
});
