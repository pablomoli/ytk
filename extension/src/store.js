import { apply, emptyState } from "./baskets.js";

export const STATE_KEY = "ytkCapture";

let chain = Promise.resolve();

/**
 * Apply one action through load, reduce, save. Calls run strictly in order so
 * two quick clicks cannot read the same snapshot.
 * @param {import("./baskets.js").Action} action
 * @param {{ load(): Promise<any>, save(s: any): Promise<void>, now(): number }} deps
 * @returns {Promise<{ state: any, notice: string | null }>}
 */
export function dispatch(action, deps) {
  const run = async () => {
    const result = apply(await deps.load(), action, deps.now());
    await deps.save(result.state);
    return result;
  };
  const next = chain.then(run, run);
  // A rejected run must not poison the chain for later callers.
  chain = next.catch(() => {});
  return next;
}

/** @param {{ get(k: string): Promise<any>, set(o: object): Promise<void> }} area */
export function storageDeps(area, now = Date.now) {
  return {
    load: async () => (await area.get(STATE_KEY))[STATE_KEY] ?? emptyState(),
    save: (state) => area.set({ [STATE_KEY]: state }),
    now,
  };
}
