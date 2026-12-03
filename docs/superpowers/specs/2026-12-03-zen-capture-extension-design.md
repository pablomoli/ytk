# Zen capture extension: design (#222)

## Intent

One more way into ytk, beside the hub Add box, Instagram DMs and iMessage. While
watching TikToks, reels or videos in Zen, one click drops the video into the
selected named basket. A basket ends in one of two ways: **Copy all** (a newline list of links
to paste into a Claude session) or **Ingest** (sent to ytk, tagged with the
basket name so the set can be pulled up together later).

First use: a basket called "options" filled while scrolling saved TikToks, to
compile options-trading strategies to code up and test.

## Goals

- Add the current tab's video with one toolbar click.
- Add a video from a grid (TikTok favorites, profile pages) by right-clicking its
  thumbnail.
- Named baskets: a picker at the top of the popup to create (type a name),
  switch and delete baskets. Clicks add to the selected basket.
- Right-click menu: "Add to <selected>" plus a submenu listing the other
  baskets, so a video can go elsewhere without switching.
- Popup shows the selected basket: the list (remove any row), Copy all,
  Ingest, Clear.
- Ingest reports how many items were started, and which failed.
- Undo for every action that changes something (add, remove row, clear,
  create/rename/delete basket, ingest). The popup's Undo button names what it
  will undo ("Undo: removed 'Iron condor setup'"); a keyboard shortcut does
  the same. History holds the last 20 actions and persists with the baskets.
  Copy all changes nothing and has no undo.

## Non-goals

- Not a replacement for any existing capture route.
- No basket storage in the hub and no hub page for baskets (approach B, deferred).
- No in-page overlay or buttons injected into TikTok's own player.
- No watching for or annotating items already ingested.

## Approaches

- **A. Basket in the extension (chosen).** Smallest build; does exactly the use
  case. The basket lives in extension storage until sent.
- B. Basket in the hub. Visible from hub pages and survives a Zen reinstall,
  but needs new hub storage plus a page. Deferred; the click-to-add half of A
  carries over unchanged.
- C. Bookmarklet. No signing needed, but no basket and no right-click, so one
  link per click. Does not fit.

## How it works

- Firefox WebExtension (Zen is Firefox-based), Manifest V3, in `extension/`.
- Storage: `browser.storage.local`:
  `{selected, baskets: {<name>: [{url, title, added_at}]}}`.
- URL normalization before adding, so links match the pending queue's form
  (1861 of 1865 queued TikToks are `https://www.tiktok.com/@user/video/<id>`
  with no query string): strip query and fragment; for YouTube keep only
  `v=`; dedupe within the basket.
- Ingest = `POST /api/queue/add {urls}` then
  `POST /api/ingest {urls, tags: [basket name], thought: ""}` against
  `http://localhost:6969`. Queue-add is a no-op for links already pending, so
  already-queued TikToks still ingest. `/api/ingest` refuses links not in the
  queue, which is why queue-add goes first.
- No hub change expected: an extension holding a host permission for
  `localhost:6969` is not subject to the page CORS rules, and the hub has no
  origin check. If that proves wrong, the fallback is a CORS middleware limited
  to `moz-extension://` origins.
- Clearing: a successful Ingest empties the basket (the tag holds the set in
  ytk from then on); Copy all leaves it; Clear empties it by hand. On a
  partial Ingest, only the items that started leave the basket.
- Undo: each change pushes the prior basket state onto a 20-deep history in
  `browser.storage.local`. Ingest is the exception: the hub has no cancel, so
  Ingest holds a 10-second countdown ("Sending 12 to ytk... Undo") before the
  first request; undo inside it sends nothing, and after it the send is final.

## Constraints

- Zen, like Firefox release, installs unsigned extensions only until restart.
  Builder's first step: check whether Zen honors
  `xpinstall.signatures.required=false`. If not, sign through Mozilla as an
  unlisted (private) extension with `web-ext sign --channel=unlisted`, which
  needs a one-time Mozilla account and API key from the owner.
- Each ingest item takes about 2 minutes in the hub; 25 items is about 50
  minutes, running in the hub's existing background job.

## Calls made (owner can override)

- Manifest V3 over V2.
- Ingest empties the basket; Copy all does not.
- Undo history depth 20; Ingest undo window 10 seconds, client-side, rather
  than a hub endpoint to withdraw queued links (the running item cannot be
  stopped cleanly, so the endpoint would only half-work).
- Deleting a basket asks for confirmation when it is not empty.
- Ingest uses the basket name as the only tag; no thought field in the popup.

## Left to the builder

- Popup styling (plain, serif-led to match the hub; no blue, no mono).
- Exact right-click menu wording.
- How YouTube Shorts and Instagram reel URLs normalize (follow `classify_url`
  in `ytk/reels.py`).
