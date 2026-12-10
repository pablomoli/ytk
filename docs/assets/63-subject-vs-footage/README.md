# 63 — Subject against footage: the look taken from the video itself

Drawn 2026-11-22, the same day as section 62 and in answer to the
objection recorded there: a cover is an advertisement, not the look. Here
the look comes from YouTube's sprite grids, the footage itself at one tile
every 1 to 10 seconds. Nothing was registered beforehand.

```bash
uv run python scripts/sprite_sweep.py        # 17 min, network; sprites only, no captions, no video
uv run python scripts/sprite_looks.py        # 5 min, no model
python sprite_embed_cuda.py sprites emb      # on the CUDA machine: 47 min at 34 tiles/s on an RTX 3070
uv run --with matplotlib python scripts/three_spaces.py
uv run --with matplotlib python scripts/look_neighbors_sheet.py <title words>...   # eye check, figure 02
```

![01](01-four-spaces.png)

**What was measured.** 426 of the 428 YouTube saves offered sprites (one
video is gone, one is age-gated): 95,852 tiles, median 152 per video. Each
save gets four vectors:

- **subject**: Qwen3 over the note's thesis and summary, as in 62
- **cover**: SigLIP-2 over the thumbnail, as in 62
- **shown**: SigLIP-2 (same checkpoint and revision) over every tile,
  averaged per video
- **measured**: pixel statistics of the same tiles, no model: brightness,
  contrast, saturation, colorfulness, edge density, dark and bright share
  (mean and spread across the video), a hue histogram, a brightness
  histogram, and how much consecutive tiles differ

For each pair of spaces, the share of a save's 15 nearest neighbors the two
agree on, against the pairing shuffled 200 times, and again with
same-creator neighbors removed. Every map in the figure wears one color,
the save's left-to-right position in the subject map, so a ramp that
survives in another panel is structure the two spaces share.

| pair | shared neighbors | same-creator dropped | shuffled |
|---|---|---|---|
| subject · cover | 0.181 | 0.163 | 0.035 |
| subject · shown | 0.195 | 0.172 | 0.036 |
| subject · measured | 0.085 | 0.070 | 0.035 |
| cover · shown | 0.198 | 0.175 | 0.036 |
| shown · measured | 0.169 | 0.149 | 0.035 |

> **Later (2026-12-09): re-asked on today's data, in `notebook.py`; one
> sentence is undecided.** The verdict is now a function, `claim()` in
> `scripts/replicate/63_subject_vs_footage.py`, run on the frozen
> `spaces.npz` (then) and on today's vectors. Subject and cover were
> re-read from live Chroma; shown and measured were rebuilt by the same
> code from the same tile vectors and `looks.npz`, so they could not have
> drifted. Then reproduces every number above, all 200 shuffles of each
> pair and the four seed-7 layouts with a maximum difference of 0.0. Today
> equals then bit for bit (lowest live-to-frozen cosine
> 0.9999999999999996), so every then-to-today difference is 0. This
> replicates the code, not the corpus. Under thresholds that restate the
> wording after the fact (not registered), the first and third sentences
> hold then and today. The measured look is above chance and well under
> what the subject shares with what is shown (0.44 of it, 95% 0.40 to
> 0.48), not "near the floor". **The second sentence, "what is shown
> follows the subject about as much as the cover does", is undecided.**
> Shown sits 0.014 above cover at every K tried (5: 0.008, 10: 0.013,
> 15: 0.014, 20: 0.015, 30: 0.016). The claim's own bootstrap (seed 8)
> puts the 95% interval at 0.000 to 0.028, its lower bound exactly zero,
> but across 200 bootstrap seeds the interval contains zero for only 34%
> (lower bounds -0.0009 to +0.0017). A normal approximation gives z = 1.99
> (p = 0.047). Resampling whole creators (314) gives -0.002 to 0.029. And
> "the interval contains zero" is absence of evidence, not sameness. The
> sixth pair, cover · measured, was never computed here. Its two readings
> were written down before it was: near 0.085 the cover is mostly
> subject, near 0.169 it carries the kind of screen. It came out at 0.101
> (creators dropped 0.084, shuffle 0.029 to 0.042), nearer the first.
> Paired save by save it sits +0.016 above subject · measured (95% 0.008
> to 0.025, 0.1% of draws at or below zero), so the cover carries a little
> of the kind of screen too; the two marginal intervals overlap, so only
> the paired difference says so. The record had no ceiling. Shown agreeing
> with itself, first half of each video's tiles against the second half,
> gives 0.607 (biased low); a half against the whole gives 0.783 (biased
> high). Random half-splits give 0.832 half against half (0.823 to 0.840
> over 50 splits) and 0.910 half against the whole. So cover · shown at
> 0.198 is about a quarter to a third of what footage agrees with itself.
> UMAP refits with 19 other seeds move a layout by a median Procrustes
> residual of 0.123 (subject), 0.028 (cover), 0.122 (shown) and 0.022
> (measured); today's layouts sit at 0. The field turns every map onto
> subject's; on the x axis, row-shuffled maps turned the same way reach a
> rank correlation of 0.05 (99%: 0.14), against 0.22 (cover), 0.30
> (shown) and 0.27 (measured) as drawn. **Disagreement with this README's
> text:** "426 of the 428 YouTube saves" was already 29 saves stale on the
> day it was drawn. The sprite sweep's corpus stops at 2026-08-22; 30
> YouTube saves were ingested after that (2026-08-24 to 2026-12-09), and
> only one of them ("Your prompts should feel delusional", 2026-12-09)
> after the record's drawing on 2026-11-22. They carry subject vectors
> only and stand in the notebook's subject map by transform. A real "now"
> of about 456 saves waits on the CUDA-laptop rerun listed in the
> notebook, which picks up `now-456-spaces.npz` when it appears. Derived
> files, under `~/.ytk/replications/63-subject-vs-footage/` (umap-learn
> 0.5.12), with their sha256:
> `items.json` fdfd53fcbeaea394ccb2552077ea993af0b0abffb5477ca1518cef55976795f7,
> `today-426-spaces.npz` 946ea80c5b72ee00bf847a913edd2a3686d8e0989b831adf5478a0d89fbefc3a,
> `layers.npz` db054a60e74f031a28ada6ed97ba1425739f2bad694c9ef0b229c0c165a9b6a7,
> `claim-then.json` b4fb285102ee8661d1774c371ae4460146a15508343cf7583c5a10038d366ed9,
> `claim-today.json` a7ecb5b29cd3b95ed65763ce619d5169ed75ce06c06f9f453b6a81e955a5cdba,
> `nulls-then.npz` and `nulls-today.npz` 67a4778eb0534f334568dcb6bb2b5829a7d7009c160483aeba43d79f88201bd0,
> `reseeds.npz` b715f0a4b64074917e0861fa16f649129d7cb254a7cd7fcc7a56eeb40c951479,
> `looks-placed.npz` a27894d31742f62cd047b3774e77ff4524dcb2c1d18fcf730ad45269599f0faa,
> `ceiling.npz` c407cea3331fe550643eb7349ce6d5d92ee40b08c557ea4f089ec0e917fdcb16,
> `newcomers.npz` a86e7760428223a324598f54e3f9fa05611af05bc00d1ed49acc2885bab0a7aa,
> `manifest.json` 1e5fcf400f6b975b6cf91a9b7903dc14701087c7612b4dd8ca16ae3f0a8afc2f.

**What it shows.**

- The cover and the footage agree on one neighbor in five. The objection
  in 62 holds as a measurement: the thumbnail is a different object from
  the video it sells.
- What the image model sees in the footage follows the subject about as
  much as the cover did (0.195 against 0.181). It reads what is depicted,
  so it is partly the subject again, taken from pixels.
- The measured look is close to independent of the subject (0.085 against
  0.035 by chance). It is the one space here that is not the subject in
  another form.

**The eye check.** Four seeds with their nearest saves by measured look and
by what is shown, ten tiles each:

![02](02-look-neighbors.png)
 A fight study's nearest by what is shown
are three more fights; its nearest by measured look are one fight and two
people talking in front of a crowded, brightly lit wall. A math animation
on black finds other white-on-black diagram videos either way. A node-editor
tutorial's nearest by measured look are dark code-editor screencasts; by
what is shown, other node editors. So the measured space sorts by the kind
of screen (dark interface, white on black, bright busy live footage). It
has not been shown to carry anything finer than that.

**Limits.**

- Per-video averages. A video that changes look halfway is one blurred
  point; the tile vectors are kept so this can be undone.
- The tile count is derived from duration, so a video's last tile or two
  can be black padding, and those are in both the average and the
  statistics.
- The measured columns are a first guess, standardized and weighted
  equally except the hue histogram. No column has been tested for whether
  it separates looks the owner cares about.
- YouTube only. Reels and carousels have no sprites.
- The tile vectors were computed on a second machine; five tiles re-embedded
  on the first agree at cosine 1.000.

`results.json` holds the pair scores, their nulls and the four layouts; no
ids, titles or URLs. The tiles, tile vectors and statistics live under
`~/.ytk/sprites` and `~/.ytk/sprites-emb`.
