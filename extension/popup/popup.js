import { emptyState, undoLabel } from "../src/baskets.js";

const STATE_KEY = "ytkCapture";
const NOTICE_KEY = "ytkCaptureNotice";
const NOTICE_MAX_AGE_MS = 30_000;

const $ = (id) => document.getElementById(id);
const el = {
  basket: $("basket"), count: $("count"), name: $("name"), nameForm: $("name-form"),
  rename: $("rename"), del: $("delete"), add: $("add"), items: $("items"), empty: $("empty"),
  copy: $("copy"), ingest: $("ingest"), clear: $("clear"), undo: $("undo"), notice: $("notice"),
};

let state = emptyState();
let storedNotice = null;
let localNotice = null;
let tick = null;

const send = (msg) => browser.runtime.sendMessage(msg);

function showLocal(text) {
  localNotice = text ? { text, at: Date.now() } : null;
  renderNotice();
}

async function dispatch(action) {
  const res = await send({ kind: "dispatch", action });
  if (res?.state) state = res.state;
  showLocal(res?.notice ?? null);
  render();
}

function host(url) {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; }
}

function renderNotice() {
  const fresh = [localNotice, storedNotice]
    .filter((n) => n?.text && Date.now() - n.at < NOTICE_MAX_AGE_MS)
    .sort((a, b) => b.at - a.at)[0];
  el.notice.textContent = fresh ? fresh.text : "";
}

function renderIngest() {
  const p = state.pendingSend;
  if (p) {
    const secs = Math.max(0, Math.ceil((p.sendAt - Date.now()) / 1000));
    el.ingest.textContent = `Sending ${p.urls.length} to ytk... Undo (${secs}s)`;
    el.ingest.disabled = false;
  } else {
    el.ingest.textContent = "Ingest";
    el.ingest.disabled = (state.baskets[state.selected] ?? []).length === 0;
  }
}

function render() {
  const names = Object.keys(state.baskets);
  el.basket.replaceChildren(...names.map((n) => {
    const o = document.createElement("option");
    o.value = n;
    o.textContent = n;
    return o;
  }));
  el.basket.value = state.selected;

  const items = state.baskets[state.selected] ?? [];
  el.count.textContent = items.length === 1 ? "1 link" : `${items.length} links`;
  el.empty.hidden = items.length > 0;
  el.items.replaceChildren(...items.map((item) => {
    const li = document.createElement("li");
    const text = document.createElement("div");
    text.className = "row-text";
    const title = document.createElement("span");
    title.className = "row-title";
    title.textContent = item.title || item.url;
    title.title = item.title || item.url;
    const h = document.createElement("span");
    h.className = "row-host";
    h.textContent = host(item.url);
    text.append(title, h);
    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "remove";
    rm.textContent = "remove";
    rm.setAttribute("aria-label", `Remove ${item.title || item.url}`);
    rm.addEventListener("click", () => dispatch({ type: "remove", basket: state.selected, url: item.url }));
    li.append(text, rm);
    return li;
  }));

  el.copy.disabled = items.length === 0;
  el.clear.disabled = items.length === 0;
  const label = undoLabel(state);
  el.undo.hidden = label === null;
  el.undo.textContent = label ?? "";
  renderIngest();
  renderNotice();

  // The countdown needs a clock only while a send is pending.
  if (state.pendingSend && !tick) tick = setInterval(renderIngest, 250);
  if (!state.pendingSend && tick) { clearInterval(tick); tick = null; }
}

async function load() {
  const got = await browser.storage.local.get([STATE_KEY, NOTICE_KEY]);
  state = got[STATE_KEY] ?? emptyState();
  storedNotice = got[NOTICE_KEY] ?? null;
  render();
}

browser.storage.onChanged.addListener((changes, area) => {
  if (area !== "local") return;
  if (STATE_KEY in changes) state = changes[STATE_KEY].newValue ?? emptyState();
  if (NOTICE_KEY in changes) storedNotice = changes[NOTICE_KEY].newValue ?? null;
  render();
});

el.basket.addEventListener("change", () => dispatch({ type: "select", name: el.basket.value }));

el.nameForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  await dispatch({ type: "create", name: el.name.value });
  el.name.value = "";
});

el.rename.addEventListener("click", async () => {
  await dispatch({ type: "rename", from: state.selected, to: el.name.value });
  el.name.value = "";
});

el.del.addEventListener("click", () => {
  const n = (state.baskets[state.selected] ?? []).length;
  if (n > 0 && !confirm(`Delete "${state.selected}" and its ${n} link${n === 1 ? "" : "s"}?`)) return;
  dispatch({ type: "delete", name: state.selected });
});

el.add.addEventListener("click", async () => {
  const res = await send({ kind: "addCurrent" });
  if (res?.state) state = res.state;
  showLocal(res?.notice ?? null);
  render();
});

el.copy.addEventListener("click", async () => {
  const res = await send({ kind: "copy", basket: state.selected });
  const text = res?.text ?? "";
  if (!text) return showLocal("Nothing to copy");
  try {
    await navigator.clipboard.writeText(text);
    const n = text.split("\n").filter(Boolean).length;
    showLocal(`Copied ${n} link${n === 1 ? "" : "s"}`);
  } catch (err) {
    showLocal(`Could not copy: ${err.message}`);
  }
});

el.ingest.addEventListener("click", () => {
  dispatch(state.pendingSend ? { type: "cancelSend" } : { type: "startSend", basket: state.selected });
});

el.clear.addEventListener("click", () => dispatch({ type: "clear", basket: state.selected }));
el.undo.addEventListener("click", () => dispatch({ type: "undo" }));

document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && e.target !== el.name) {
    e.preventDefault();
    dispatch({ type: "undo" });
  }
});

load();
