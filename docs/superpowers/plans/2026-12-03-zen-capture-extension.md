# Zen Capture Extension Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Firefox/Zen WebExtension that collects video links into named baskets and ends each basket as Copy all or Ingest into the ytk hub, with undo on every change.

**Architecture:** Plain ES modules, no bundler. Three pure modules (URL normalization, basket state reducer, hub client) carry all logic and are tested with `node --test`. The background script is the single owner of state: the popup and context menus send it messages, it applies the reducer, writes `browser.storage.local`, and runs the Ingest countdown. The popup only renders storage and sends messages.

**Tech Stack:** WebExtensions Manifest V3 (Firefox event-page background), vanilla JS, `node:test` (Node 26), `web-ext` via `npx` for lint/run/sign.

**Spec:** `docs/superpowers/specs/2026-12-03-zen-capture-extension-design.md`

## Global Constraints

- Everything lives under `extension/`; no change to `ytk/` unless Task 7 proves CORS blocks the extension.
- Hub base URL `http://localhost:6969`; endpoints `POST /api/queue/add {urls}` then `POST /api/ingest {urls, tags: [basketName], thought: ""}`.
- Undo history depth 20. Ingest countdown 10 seconds.
- Ingest empties the basket on success; Copy all leaves it; Clear empties it.
- Deleting a non-empty basket asks for confirmation.
- Styling: serif-led, no blue accent, no monospace. No emojis anywhere.
- Code comments 1-2 lines, constraints only. Commit messages carry the rationale.

## Review Focus

1. A TikTok page that is not a single video (`/foryou`, `/@user`, `/following`): Add must say "No video on this page", never store the page URL. Test in Task 2.
2. Hub not running (connection refused) or returning 400: the basket keeps every link and the popup shows the error. Test in Task 4 and Task 5.
3. Popup closed during the 10-second countdown: the send still happens, because the timer lives in the background; a background restart with an overdue pending send sends on startup. Test in Task 3 (state) and Task 5 (wiring).
4. Basket names: empty or whitespace-only is rejected; creating a name that exists selects it instead of wiping it; names are trimmed. Test in Task 3.
5. Undo after a send: the send cannot be undone, and undo must not silently reach past it and change older state. Test in Task 3.

---

### Task 1: Signing check and scaffold (lead does this, not a subagent)

**Files:**
- Create: `extension/manifest.json`, `extension/README.md`, `extension/tests/.gitkeep`
- Modify: `justfile` (add `test-extension` recipe, include it in `test`)

- [ ] **Step 1:** With the owner's go, check whether Zen honors `xpinstall.signatures.required=false` (read `AppConstants.MOZ_REQUIRE_SIGNING` from Zen's `omni.ja`). Record the answer in `extension/README.md` with the install path that follows from it: permanent unsigned install, or `npx web-ext sign --channel=unlisted` with the owner's Mozilla API key.
- [ ] **Step 2:** Write `manifest.json`: MV3, `browser_specific_settings.gecko.id = "capture@ytk.local"`, `background.scripts = ["src/background.js"]` with `"type": "module"`, `action.default_popup = "popup/popup.html"`, permissions `storage`, `contextMenus`, `tabs`, `clipboardWrite`, host permission `http://localhost:6969/*`, command `add-current` with suggested key `Alt+Shift+Y`.
- [ ] **Step 3:** `justfile`: `test-extension: cd "{{ repo }}/extension" && node --test tests/`; `test: test-python test-web test-extension`.
- [ ] **Step 4:** Run `npx web-ext lint --source-dir extension`. Expected: no errors (warnings about missing files are acceptable until Task 5).
- [ ] **Step 5:** Commit.

---

### Task 2: URL normalization

**Files:**
- Create: `extension/src/urls.js`
- Test: `extension/tests/urls.test.js`

**Interfaces:**
- Produces: `export function normalizeVideoUrl(url: string): string | null` — the canonical link for a single video, or null when the page is not one video.

Rules (mirror `canonical_url` in `ytk/reels.py`, which the hub's queue dedupe matches against):
- TikTok: `https://www.tiktok.com/@<user>/video/<id>` only; query and fragment dropped; trailing slash dropped; `m.tiktok.com` and `tiktok.com` hosts become `www.tiktok.com`. Short links `tiktok.com/t/<code>` and `vm.tiktok.com/<code>` are kept as-is minus query (the hub resolves them).
- Instagram: `/reel/<code>`, `/p/<code>`, `/reels/<code>` kept, query/fragment/trailing slash dropped, `/reels/` rewritten to `/reel/`.
- YouTube: `https://www.youtube.com/watch?v=<id>` from `watch?v=`, `youtu.be/<id>`, `/shorts/<id>`; every other parameter dropped.
- Anything else on those three hosts returns null. Other hosts: the URL minus fragment (articles ingest too).

- [ ] **Step 1: Write the failing tests** — `node:test` + `node:assert/strict`, one test per row:

| input | expected |
|---|---|
| `https://www.tiktok.com/@deltatrendtrading/video/7391234567890?is_from_webapp=1&sender_device=pc` | `https://www.tiktok.com/@deltatrendtrading/video/7391234567890` |
| `https://m.tiktok.com/@a/video/1/` | `https://www.tiktok.com/@a/video/1` |
| `https://www.tiktok.com/foryou` | `null` |
| `https://www.tiktok.com/@deltatrendtrading` | `null` |
| `https://www.tiktok.com/t/ZTfTENRCm/?x=1` | `https://www.tiktok.com/t/ZTfTENRCm` |
| `https://www.instagram.com/reels/C9abc/?igsh=xyz` | `https://www.instagram.com/reel/C9abc` |
| `https://www.instagram.com/` | `null` |
| `https://youtu.be/dQw4w9WgXcQ?t=42` | `https://www.youtube.com/watch?v=dQw4w9WgXcQ` |
| `https://www.youtube.com/shorts/abc123DEF45` | `https://www.youtube.com/watch?v=abc123DEF45` |
| `https://www.youtube.com/watch?v=abc&list=PL1&t=9` | `https://www.youtube.com/watch?v=abc` |
| `https://www.youtube.com/feed/subscriptions` | `null` |
| `https://example.com/post#section` | `https://example.com/post` |
| `not a url` | `null` |

- [ ] **Step 2:** Run `cd extension && node --test tests/urls.test.js`. Expected: FAIL, module not found.
- [ ] **Step 3:** Implement `normalizeVideoUrl` with `new URL()` in a try/catch.
- [ ] **Step 4:** Run the same command. Expected: all pass.
- [ ] **Step 5:** Commit.

---

### Task 3: Basket state reducer with undo

**Files:**
- Create: `extension/src/baskets.js`
- Test: `extension/tests/baskets.test.js`

**Interfaces:**
- Produces:
  - `export const HISTORY_DEPTH = 20`, `export const SEND_DELAY_MS = 10_000`
  - `export function emptyState(): State` → `{ selected: "inbox", baskets: { inbox: [] }, history: [], pendingSend: null }`
  - `Item = { url: string, title: string, addedAt: number }`
  - `HistoryEntry = { label: string, baskets: Baskets, selected: string } | { label: string, barrier: true }`
  - `PendingSend = { basket: string, urls: string[], sendAt: number }`
  - `export function apply(state: State, action: Action, now: number): { state: State, notice: string | null }` — pure; never mutates its input.
  - Actions (`type` field): `add {basket?, url, title}`, `remove {basket, url}`, `clear {basket}`, `create {name}`, `rename {from, to}`, `delete {name}`, `select {name}`, `startSend {basket}`, `cancelSend`, `sendDone {basket, sentUrls}`, `sendFailed {basket, error}`, `undo`.
  - `export function undoLabel(state: State): string | null` — text for the Undo button, e.g. `Undo: removed "Iron condor setup"`.

Behavior:
- Every action that changes `baskets` or `selected` pushes the prior `{baskets, selected}` with a label; history keeps the newest 20. `select` is not undoable (navigation, not a change).
- `add` with `url` null-equivalent is the caller's job (background normalizes first); a duplicate within the basket returns notice `Already in "<basket>"` and no history entry.
- `create`: trims; empty → notice `Basket needs a name`, no change; existing name → selects it, no history entry.
- `rename`: target exists → notice `"<to>" already exists`, no change.
- `delete` of the last remaining basket recreates an empty `inbox`. Confirmation is the popup's job.
- `startSend`: empty basket → notice `Nothing to send`; otherwise sets `pendingSend` with `sendAt = now + SEND_DELAY_MS`, no history entry. `undo` while `pendingSend` is set clears it (it is the Ingest undo) and touches nothing else. `cancelSend` does the same.
- `sendDone`: removes `sentUrls` from the basket, clears `pendingSend`, pushes `{label: 'Sent N to ytk', barrier: true}`. `undo` on a barrier pops it and returns notice `Sent to ytk; that cannot be undone` without changing baskets.
- `sendFailed`: clears `pendingSend`, keeps every item, notice `Could not reach ytk: <error>`.

- [ ] **Step 1: Write the failing tests**, one per behavior bullet above plus: add→undo returns to empty; remove→undo restores the item at its original index; clear→undo restores all items; delete→undo restores basket and its items; 25 adds then 25 undos leaves 5 items (depth 20); `apply` leaves the input state deep-equal to a copy taken before the call.
- [ ] **Step 2:** Run `cd extension && node --test tests/baskets.test.js`. Expected: FAIL.
- [ ] **Step 3:** Implement with `structuredClone` for snapshots.
- [ ] **Step 4:** Run. Expected: all pass.
- [ ] **Step 5:** Commit.

---

### Task 4: Hub client

**Files:**
- Create: `extension/src/hub.js`
- Test: `extension/tests/hub.test.js`

**Interfaces:**
- Produces: `export const HUB = "http://localhost:6969"`; `export async function sendToHub(urls: string[], tag: string, fetchImpl = fetch): Promise<{ ok: true, sentUrls: string[], started: number } | { ok: false, error: string }>`

Behavior: POST `/api/queue/add` with `{urls}`; on success POST `/api/ingest` with `{urls, tags: [tag], thought: ""}`. Both JSON, `Content-Type: application/json`. Any network error, non-2xx status, or thrown fetch returns `{ok: false, error}` where `error` is the hub's `detail` when present, else `HTTP <status>`, else the exception message. On success `sentUrls` is the full `urls` list: links the hub skipped as already in flight are still in ytk.

- [ ] **Step 1: Write the failing tests** with a fake `fetchImpl` recording calls: success makes exactly two calls in order with the bodies above and returns `{ok: true, sentUrls: urls, started: 3}` for `{"started": 3}`; queue-add returning 500 makes no ingest call and returns `{ok:false, error:"HTTP 500"}`; ingest returning 400 `{"detail":"Not in the pending queue: [...]"}` returns that detail; fetch rejecting with `TypeError("NetworkError when attempting to fetch resource.")` returns that message.
- [ ] **Step 2:** Run `cd extension && node --test tests/hub.test.js`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: all pass.
- [ ] **Step 5:** Commit.

---

### Task 5: Background script (state owner, menus, countdown)

**Files:**
- Create: `extension/src/background.js`, `extension/src/store.js`
- Test: `extension/tests/store.test.js`

**Interfaces:**
- Consumes: `normalizeVideoUrl` (Task 2), `apply`, `emptyState`, `SEND_DELAY_MS` (Task 3), `sendToHub` (Task 4).
- Produces: `store.js`: `export async function dispatch(action, deps): Promise<{state, notice}>` where `deps = { load(): Promise<State>, save(State): Promise<void>, now(): number }`; serializes calls with a promise chain so two quick clicks cannot interleave. `background.js` message protocol for the popup: `browser.runtime.sendMessage({kind: "dispatch", action})` → `{state, notice}`; `{kind: "addCurrent", basket?}` → `{state, notice}`; `{kind: "copy", basket}` → `{text}` (newline-joined URLs).

Background wiring:
- `addCurrent`: active tab URL through `normalizeVideoUrl`; null → notice `No video on this page`; else dispatch `add` with the tab title.
- Command `add-current` → `addCurrent`, notice shown as the toolbar badge text for 2 seconds (`+1`, `dup`, `none`).
- Context menus, rebuilt on every state change: on `link` context, `Add to "<selected>"`, and a submenu `Add to basket` listing the others. Link URL through `normalizeVideoUrl`; null → badge `none`.
- After a `startSend`, `setTimeout` for the remaining time, then `sendToHub(urls, basket)` → dispatch `sendDone` or `sendFailed`. On background startup, a `pendingSend` already past `sendAt` sends immediately; one still in the future reschedules. The timer callback re-reads state and does nothing if `pendingSend` was cleared (undo).

- [ ] **Step 1: Write the failing tests** for `dispatch` with in-memory deps: two concurrent `add` dispatches both land (serialization); state is saved after every changing action.
- [ ] **Step 2:** Run `cd extension && node --test tests/store.test.js`. Expected: FAIL.
- [ ] **Step 3:** Implement `store.js`, then `background.js`.
- [ ] **Step 4:** Run `node --test tests/` (all suites) and `npx web-ext lint --source-dir extension`. Expected: pass, no lint errors.
- [ ] **Step 5:** Commit.

---

### Task 6: Popup

**Files:**
- Create: `extension/popup/popup.html`, `extension/popup/popup.css`, `extension/popup/popup.js`

**Interfaces:**
- Consumes: the Task 5 message protocol and `undoLabel` (Task 3). Renders from `browser.storage.local` and re-renders on `storage.onChanged`; never mutates state itself.

Layout, top to bottom: basket picker (select + "New basket" text field + Rename + Delete); "Add this video" button; the item list (title, host, a remove control per row); Copy all, Ingest, Clear; the Undo button showing `undoLabel` (hidden when null); one notice line. During `pendingSend` the Ingest button becomes `Sending N to ytk... Undo (Xs)` counting down from `sendAt`. Delete on a non-empty basket uses `confirm()`. `Ctrl+Z` / `Cmd+Z` in the popup dispatches `undo`. Copy all uses `navigator.clipboard.writeText` and shows `Copied N links`.

- [ ] **Step 1:** Build the three files to the layout above; serif stack (`"Besley", Georgia, serif`), warm neutral palette, no blue, no monospace.
- [ ] **Step 2:** Run `npx web-ext lint --source-dir extension`. Expected: no errors.
- [ ] **Step 3:** Commit.

---

### Task 7: Live check in Zen (lead, with the owner)

- [ ] **Step 1:** Load via the path recorded in Task 1. Check the hub is listening (`curl -s localhost:6969/api/ingest/status`) — never start a second one.
- [ ] **Step 2:** On a TikTok video page: Add, Add again (`Already in`), switch to a new basket "options", right-click a thumbnail on a profile grid, remove a row, undo, Clear, undo, Copy all and paste.
- [ ] **Step 3:** Ingest one link, undo inside the countdown (hub queue unchanged), Ingest again and let it send; confirm `/api/ingest/status` shows it and the basket emptied. If the request is blocked by CORS, add a `CORSMiddleware` limited to `moz-extension://` origins in `ytk/ui/server.py`, reinstall, kickstart, retry.
- [ ] **Step 4:** Commit any fixes; update issue #222 with what shipped.
