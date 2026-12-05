# The content record: layer one, extended

Plan of record, 2026-12-04. Extends the fetch layer
(`docs/architecture/fetch-layer.md`) so every pending item, of any kind,
passes once through one box and comes out as a record that both the sorter
and the curator use without redoing work. Nothing here is built except the
cover fix (below); the GPU pass waits on the owner's go, because it costs
money.

## Why

The pending queue holds 4,879 items (2,442 Instagram, 1,865 TikTok, 572
other, 2026-12-04) and nothing sorts them. The owner wants buckets by theme
(AI, coding, MMA, ...) so a slice can be opened without the whole wall, and
the sorted saves are the evidence for a more confident profile of him.

## Owner decisions (2026-12-04)

- **Content decides, never the caption.** A rich video captioned "poop"
  must not land in a random bucket. On Instagram the caption is often
  "comment X and I'll send the code": the creator's bait, not the reason
  for the save. Captions are stored and embedded as one ingredient; they
  never decide a bucket and must not steer a note.
- **Themes come from the pending content itself**, not from
  `me/profile.md`, which re-clusters the same kept corpus and can only
  reshuffle known themes.
- **No double work.** An item goes through the box once. If the owner later
  adds it to the corpus, nothing expensive runs again.
- **Compute:** a rented GPU in one go is preferred over the 3070 laptop,
  which is busy with cagescan; well under $20.
- **Storage:** videos kept at full resolution (never below 1080p where the
  source has it); images compressed hard (WebP).
- Not "ingest everything". The record makes items sortable and searchable;
  the curator still writes notes only for what the owner picks.

## What the box writes

One directory per item under `~/.ytk/evidence/fetch/<key>/`, the fetch
layer's existing key (canonical URL). New entries in **bold**.

| file | what | made by | redone? |
|---|---|---|---|
| `video.*` | the whole video as served | download (Mac) | never |
| **`cover.webp`** | the item's cover; also mirrored in `~/.ytk/covers/` for the hub | download | never |
| `bundle.json`, `content.md` | caption, description, transcript, metadata | fetch | never |
| `shown/` | the frames a reader sees | fetch | never |
| **`frames.json`** | per shown frame: a description and the text on screen (code, repo names, commands) | vision model (GPU) | never |
| **`vectors.npz`** | content vector, cover image vector; each stamped with model id, revision and a hash of its input | embedders (GPU) | only when its input or model changes |
| `dense/` | the dense frame tier | fetch | regenerable from `video.*`; may be dropped after the vision pass |

The on-screen text pass is what resolves lead-magnet saves: the repo,
command or tool a "comment X" reel points at is usually visible in its
frames, so the note names the resource instead of repeating the bait.

## The reuse rule

The expensive steps are download, transcript and the vision pass; their
outputs are evidence and are never recomputed. Vectors are a cheap view of
the evidence (one short text through Qwen3-Embedding is milliseconds on a
GPU) and are reused when model, revision and input hash match.

What the corpus embeds is the note (`thesis + summary`,
`ytk/store.py:942`), not the content. So the content vector that sorts an
item is not the vector it gets in the corpus, and that is fine: when an
item is added, the curator reads the record (no download, no Whisper, no
vision call), writes the note, and one note embedding runs. The record
saves every expensive step; it does not pretend to save the cheap one.

## Sorting

1. Content vector per item = embed(transcript + frame descriptions +
   on-screen text + caption), caption last and short.
2. Cluster the pending items only; agglomerative cosine, the method the
   record found reproducible here (memory: agglo-cosine-beats-hdbscan).
3. Name each cluster by having a model read a sample of its records.
4. Afterwards, compare against the kept corpus's themes: a theme that exists
   only among the saves is an interest collected and never acted on.

## Where it runs

- **Download on the Mac.** It is network-bound, and Instagram works only
  through the Zen session at home (`instagram-reels-via-zen-cookies`).
  Moving the session cookies to a datacenter machine risks a checkpoint on
  the account; this is the reason the split exists.
- **GPU work on a rented card**: Whisper, the vision model, embeddings.
  Upload the videos, run once, pull back the small outputs
  (`frames.json`, transcripts, `vectors.npz`).

## Storage (measured and estimated)

- Measured: 153 fetch entries take 1.1 GB. One 1:18 TikTok entry: video
  10.2 MB, dense frames 3.3 MB, sheet 1.0 MB, shown frames 0.35 MB.
  A 19 s TikTok at 1080p HEVC is 3.5 MB as served.
- Free on the Mac after deleting the 720p prelims video from cagescan:
  26 GB.
- Estimate (a guess until the pilot measures it): about 30-40 GB for all
  ~4,300 TikToks and Reels as served. **That does not fit.** Options, not
  yet chosen: re-encode to AV1 on the rented card (roughly half, no visible
  change at 1080p; the card has a hardware AV1 encoder), keep JPEG frame
  tiers as WebP, drop `dense/` after the vision pass, free more of
  cagescan (`data/calib` 20 GB, `data/dense` 7 GB, `data/sent` 2.2 GB are
  the owner's call).

## Built: covers (branch feat/content-record)

Pending covers were dead: the queue stores the platform's signed image
link, which expires in days, and a cover downloaded only on first view. On
2026-12-04 every Instagram and TikTok link had expired; TikTok had covers
for 184 of 1,865. Now:

- TikTok hydrates through yt-dlp metadata (TikTok's oEmbed no longer
  carries a thumbnail).
- Every refresh keeps covers newest-first while links are live.
- Covers are WebP q80; old JPEGs still serve.
- `scripts/backfill_covers.py` covers the existing TikToks and converts the
  old JPEGs. Instagram's remaining 639 need the Zen session, paced; not run.

## Pilot (waits on the owner's go: it costs money)

50 items, 25 TikTok and 25 Instagram, downloaded on the Mac, processed on
a rented card. It measures seconds per item per step, dollars, and bytes
per item before and after AV1, and shows one picture: the clusters with
their covers and names. The full run is decided on those numbers.

## Open

- Which vision model, and how many frames per item.
- AV1 or keep as served.
- Card and provider; prices to check at the time of renting.
- Whether to sort YouTube's pending items the same way; their transcripts
  come from captions and the storyboard is already a frame tier.

## Pilot results (2026-12-04)

49 items (25 TikTok, 24 Instagram), one RTX 4090 on RunPod Secure Cloud at
$0.89/hr; the pod lived about 42 minutes and cost **$0.62**, three crash
restarts included. Run log and outputs: `~/.ytk/content/`.

| step | where | per item | note |
|---|---|---|---|
| download | Mac | TikTok 1-5 s; Instagram 12-22 s paced | the download is the item's read: read.json saved |
| Whisper large-v3 | GPU | 1.2 s | 34 of 49 have speech; en, es, ru |
| frame grabs (3-6) | pod CPU | 3.1 s | one ffmpeg seek per frame; parallelizable |
| Qwen3-VL-8B, one batch | GPU | 3.1 s | model load 314 s once (download) |
| Qwen3-Embedding-0.6B | GPU | 0.1 s | |
| AV1 (libsvtav1, preset 6, crf 34) | pod CPU | 55 s | **files grew 40%** (10 items, 135 MB to 189 MB) |

Findings:

- **AV1 is dropped.** The platforms already serve tight HEVC/H.264; a
  constant-quality re-encode at native size makes files larger, not
  smaller. NVENC was also unusable on that host ("unsupported device" for
  every codec), and the master ffmpeg build needs NVENC API 13.1 where the
  595.x driver offers 13.0 (the 8.1 build matches). Videos stay as served.
- **Storage, measured:** TikTok mean 6.0 MB (median 4.1), Instagram mean
  14.5 MB (median 6.9); 46 of 49 at 1080p or more. About 12 GB for the
  TikToks and 48 GB for the Reels as served: about 60 GB against 42 GB free.
- **TikTok photo posts:** 4 of 29 sampled TikToks were photo posts; their
  /video/ link downloads only the soundtrack. About 14%, roughly 300 of
  2,369, need the slides path.
- **Vision JSON:** 30 of 49 answers did not parse: 28 dropped the closing
  brace (repaired by appending it), 1 looped to the token cap, 1 made an
  invalid array. The full run needs vLLM's guided JSON decoding and a
  repetition penalty.
- **Clusters need centering.** Raw content vectors share one direction (mean
  pairwise cosine 0.26): average-linkage put 35 of 49 in one cluster.
  Subtracting the mean vector first gives 9/8/8/6/5/5/4/4 at k=8, with
  readable themes (3D scanning and splats; fight and training analysis;
  making and creative tools; music; mood and lifestyle). 49 items cannot
  say whether the themes hold; the full run can.
- **Cost of the full run, extrapolated:** about 4.3 GPU seconds per item,
  roughly 7 hours for 5,700 videos: about $6 on Secure Cloud, about $2.50
  on Community when a 4090 is free. Uploading 60 GB from home is the
  longer pole, not the GPU.
