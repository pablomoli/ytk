import { normalizeVideoUrl } from "./urls.js";
import { sendToHub } from "./hub.js";
import { dispatch, storageDeps, STATE_KEY } from "./store.js";

const NOTICE_KEY = "ytkCaptureNotice";
const menus = browser.menus ?? browser.contextMenus;
const deps = storageDeps(browser.storage.local);

let badgeTimer = null;
let sendTimer = null;
let sendingAt = null;

function flashBadge(text) {
  clearTimeout(badgeTimer);
  browser.action.setBadgeText({ text });
  badgeTimer = setTimeout(() => browser.action.setBadgeText({ text: "" }), 2000);
}

function badgeFor(notice) {
  if (notice === null) return "+1";
  if (notice.startsWith("Already in")) return "dup";
  return "none";
}

// Every state change goes through here so the popup can show the last notice later.
async function run(action) {
  const result = await dispatch(action, deps);
  if (result.notice) {
    await browser.storage.local.set({ [NOTICE_KEY]: { text: result.notice, at: Date.now() } });
  }
  return result;
}

async function addUrl(rawUrl, title, basket) {
  const url = normalizeVideoUrl(rawUrl ?? "");
  if (!url) {
    const notice = "No video on this page";
    await browser.storage.local.set({ [NOTICE_KEY]: { text: notice, at: Date.now() } });
    return { state: await deps.load(), notice };
  }
  return run({ type: "add", basket, url, title: title || url });
}

async function addCurrent(basket) {
  const [tab] = await browser.tabs.query({ active: true, currentWindow: true });
  return addUrl(tab?.url, tab?.title, basket);
}

async function fireSend(sendAt) {
  sendTimer = null;
  const { pendingSend } = await deps.load();
  // Undo clears pendingSend; a changed sendAt means a newer send owns the timer.
  if (!pendingSend || pendingSend.sendAt !== sendAt || sendingAt === sendAt) return;
  sendingAt = sendAt;
  const { basket, urls } = pendingSend;
  const out = await sendToHub(urls, basket);
  try {
    await run(
      out.ok
        ? { type: "sendDone", basket, sentUrls: out.sentUrls }
        : { type: "sendFailed", basket, error: out.error },
    );
  } finally {
    sendingAt = null;
  }
}

function scheduleSend(state) {
  clearTimeout(sendTimer);
  sendTimer = null;
  const p = state.pendingSend;
  if (!p || sendingAt === p.sendAt) return;
  sendTimer = setTimeout(() => fireSend(p.sendAt), Math.max(0, p.sendAt - Date.now()));
}

let menuChain = Promise.resolve();
function rebuildMenus(state) {
  const build = async () => {
    await menus.removeAll();
    const names = Object.keys(state.baskets);
    menus.create({ id: `add:${state.selected}`, title: `Add to "${state.selected}"`, contexts: ["link"] });
    const others = names.filter((n) => n !== state.selected);
    if (others.length === 0) return;
    menus.create({ id: "others", title: "Add to basket", contexts: ["link"] });
    for (const name of others) {
      menus.create({ id: `add:${name}`, parentId: "others", title: name, contexts: ["link"] });
    }
  };
  menuChain = menuChain.then(build, build);
}

menus.onClicked.addListener(async (info) => {
  const id = String(info.menuItemId);
  if (!id.startsWith("add:")) return;
  const { notice } = await addUrl(info.linkUrl, info.linkText, id.slice(4));
  flashBadge(badgeFor(notice));
});

browser.commands.onCommand.addListener(async (command) => {
  if (command !== "add-current") return;
  const { notice } = await addCurrent();
  flashBadge(badgeFor(notice));
});

browser.storage.onChanged.addListener((changes, area) => {
  if (area !== "local" || !changes[STATE_KEY]) return;
  const state = changes[STATE_KEY].newValue;
  if (!state) return;
  scheduleSend(state);
  rebuildMenus(state);
});

browser.runtime.onMessage.addListener((msg) => {
  if (msg?.kind === "dispatch") return run(msg.action);
  if (msg?.kind === "addCurrent") return addCurrent(msg.basket);
  if (msg?.kind === "copy") {
    return deps.load().then((s) => ({ text: (s.baskets[msg.basket] ?? []).map((i) => i.url).join("\n") }));
  }
});

// Each event-page start: rebuild menus and send an overdue pendingSend or reschedule a future one.
deps.load().then((state) => {
  rebuildMenus(state);
  scheduleSend(state);
});
