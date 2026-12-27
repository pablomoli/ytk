/**
 * @typedef {{ url: string, title: string, addedAt: number }} Item
 * @typedef {Record<string, Item[]>} Baskets
 * @typedef {{ label: string, baskets: Baskets, selected: string } | { label: string, barrier: true }} HistoryEntry
 * @typedef {{ basket: string, urls: string[], sendAt: number }} PendingSend
 * @typedef {{ selected: string, baskets: Baskets, history: HistoryEntry[], pendingSend: PendingSend | null }} State
 * @typedef {{ type: "add", basket?: string, url: string, title: string }
 *   | { type: "remove", basket: string, url: string }
 *   | { type: "clear", basket: string }
 *   | { type: "create", name: string }
 *   | { type: "rename", from: string, to: string }
 *   | { type: "delete", name: string }
 *   | { type: "select", name: string }
 *   | { type: "startSend", basket: string }
 *   | { type: "cancelSend" }
 *   | { type: "sendDone", basket: string, sentUrls: string[] }
 *   | { type: "sendFailed", basket: string, error: string }
 *   | { type: "undo" }} Action
 */

export const HISTORY_DEPTH = 20;
export const SEND_DELAY_MS = 10_000;
// The hub fetches a sent link at once, and its own Instagram pause covers only
// scheduled pulls. Set to false when the pause in ~/.ytk/config.yaml is lifted.
const INSTAGRAM_PAUSED = true;

/** @returns {State} */
export function emptyState() {
  return { selected: "inbox", baskets: { inbox: [] }, history: [], pendingSend: null };
}

const isHeld = (url) => INSTAGRAM_PAUSED && /^https?:\/\/([^/]+\.)?instagram\.com\//i.test(url);

const has = (obj, key) => Object.hasOwn(obj, key);

// Snapshot is taken before mutation; history is capped at the newest HISTORY_DEPTH.
function pushHistory(state, label) {
  state.history.push({ label, baskets: structuredClone(state.baskets), selected: state.selected });
  while (state.history.length > HISTORY_DEPTH) state.history.shift();
}

/**
 * Pure reducer: returns a new state, never mutates the input.
 * @param {State} state
 * @param {Action} action
 * @param {number} now
 * @returns {{ state: State, notice: string | null }}
 */
export function apply(state, action, now) {
  const s = structuredClone(state);
  const out = (notice = null) => ({ state: s, notice });
  const unchanged = (notice = null) => ({ state: structuredClone(state), notice });

  switch (action.type) {
    case "add": {
      const basket = action.basket ?? s.selected;
      const items = s.baskets[basket];
      if (items?.some((i) => i.url === action.url)) return unchanged(`Already in "${basket}"`);
      pushHistory(s, `added "${action.title}"`);
      if (!items) s.baskets[basket] = [];
      s.baskets[basket].push({ url: action.url, title: action.title, addedAt: now });
      return out();
    }
    case "remove": {
      const items = s.baskets[action.basket];
      const idx = items ? items.findIndex((i) => i.url === action.url) : -1;
      if (idx < 0) return unchanged();
      pushHistory(s, `removed "${items[idx].title}"`);
      items.splice(idx, 1);
      return out();
    }
    case "clear": {
      const items = s.baskets[action.basket];
      if (!items || items.length === 0) return unchanged();
      pushHistory(s, `cleared "${action.basket}"`);
      s.baskets[action.basket] = [];
      return out();
    }
    case "create": {
      const name = action.name.trim();
      if (!name) return unchanged("Basket needs a name");
      if (has(s.baskets, name)) {
        s.selected = name;
        return out();
      }
      pushHistory(s, `created "${name}"`);
      s.baskets[name] = [];
      s.selected = name;
      return out();
    }
    case "rename": {
      const to = action.to.trim();
      if (!to) return unchanged("Basket needs a name");
      if (!has(s.baskets, action.from) || to === action.from) return unchanged();
      if (has(s.baskets, to)) return unchanged(`"${to}" already exists`);
      pushHistory(s, `renamed "${action.from}" to "${to}"`);
      // Rebuild to keep the basket's position in key order.
      s.baskets = Object.fromEntries(
        Object.entries(s.baskets).map(([k, v]) => [k === action.from ? to : k, v]),
      );
      if (s.selected === action.from) s.selected = to;
      if (s.pendingSend?.basket === action.from) s.pendingSend.basket = to;
      return out();
    }
    case "delete": {
      if (!has(s.baskets, action.name)) return unchanged();
      pushHistory(s, `deleted "${action.name}"`);
      delete s.baskets[action.name];
      if (s.pendingSend?.basket === action.name) s.pendingSend = null;
      const names = Object.keys(s.baskets);
      if (names.length === 0) s.baskets.inbox = [];
      if (s.selected === action.name || !has(s.baskets, s.selected)) {
        s.selected = Object.keys(s.baskets)[0];
      }
      return out();
    }
    case "select": {
      if (!has(s.baskets, action.name)) return unchanged();
      s.selected = action.name;
      return out();
    }
    case "startSend": {
      const items = s.baskets[action.basket];
      if (!items || items.length === 0) return unchanged("Nothing to send");
      if (s.pendingSend) return unchanged("Already sending");
      const urls = items.map((i) => i.url).filter((u) => !isHeld(u));
      const held = items.length - urls.length;
      const notice = held
        ? `Instagram is paused; ${held} ${held === 1 ? "link stays" : "links stay"} here`
        : null;
      if (urls.length === 0) return unchanged(notice);
      s.pendingSend = { basket: action.basket, urls, sendAt: now + SEND_DELAY_MS };
      return out(notice);
    }
    case "cancelSend": {
      if (!s.pendingSend) return unchanged();
      s.pendingSend = null;
      return out("Send canceled");
    }
    case "sendDone": {
      const sent = new Set(action.sentUrls);
      if (has(s.baskets, action.basket)) {
        s.baskets[action.basket] = s.baskets[action.basket].filter((i) => !sent.has(i.url));
      }
      s.pendingSend = null;
      // Older snapshots predate the send and would bring sent links back.
      s.history = [{ label: `Sent ${action.sentUrls.length} to ytk`, barrier: true }];
      return out();
    }
    case "sendFailed": {
      s.pendingSend = null;
      return out(`Could not reach ytk: ${action.error}`);
    }
    case "undo": {
      if (s.pendingSend) {
        s.pendingSend = null;
        return out("Send canceled");
      }
      const entry = s.history.pop();
      if (!entry) return unchanged("Nothing to undo");
      if ("barrier" in entry) return out("Sent to ytk; that cannot be undone");
      s.baskets = entry.baskets;
      s.selected = entry.selected;
      return out();
    }
    default:
      return unchanged();
  }
}

/**
 * Text for the Undo button, or null when there is nothing to undo.
 * @param {State} state
 * @returns {string | null}
 */
export function undoLabel(state) {
  if (state.pendingSend) return "Undo: cancel send";
  const top = state.history.at(-1);
  if (!top) return null;
  if ("barrier" in top) return `${top.label}; cannot be undone`;
  return `Undo: ${top.label}`;
}
