# 76 — Which eye sees each word

Drawn 2026-12-10. The owner has taught ten words by hand on the words page
(artsy, hub look, blender, point clouds, node graphs, node editors, hand
tracking, low-poly fantasy, touchdesigner, tutorial): 1,378 yes and 2,409 not
over the 3,545 saved posts. Section 75 gave every post five vectors: text
(speech, caption and the vision model's frame descriptions, embedded as words)
and four image encoders run on the frames themselves. The question: for each
word, which way of seeing ranks the owner's answers best on creators it has
never seen? If a word is ranked best by the pictures, it names a look; if by
the text, a subject.

```bash
uv run python scripts/e76_word_eyes.py                    # ~6 min on the Mac, no GPU
uv run --group figures python scripts/plot_word_eyes.py   # these four figures
uv run --group figures marimo edit docs/assets/76-word-eyes/notebook.py
```

## Method

- Every space is cut to the same 128 standardized principal axes, so each fit
  has identical capacity; one balanced logistic fit (C = 0.1) per space.
- Held out by creator: five folds, twenty random creator splits. A held-out
  post's score is its percentile among all 3,545 posts, the order the words
  page shows, averaged over the splits.
- Observation: AUC of yes against not (skips and firm noes) on those
  percentiles.
- Null: 100 shuffles of the answers, refit the same way (one split each).
- Interval: 2,000 creator resamples, the same draw for every space, so
  differences between spaces are paired.
- Two contrasts fixed before looking: the four picture eyes averaged minus
  text, so no eye is picked after the fact; and CSD (trained to see style and
  ignore content) minus SigLIP 2 (what is shown), both from the same pixels.

## 76.1 — Five eyes, ten words

![01](01-five-eyes.png)

Text is never the best eye. On three words the lead is large: point clouds
(text 0.69, SigLIP 2 0.89), low-poly fantasy (0.74, RADIO 0.90), node graphs
(0.71, RADIO 0.83). On the rest the eyes bunch within a few hundredths, all
far above the shuffles (95th percentile 0.55 to 0.65). Blender is the easiest
word for every eye (0.92 to 0.97); tutorial the hardest (0.64 to 0.74).

## 76.2 — The two contrasts

![02](02-two-contrasts.png)

Pictures against words: the averaged picture eyes beat text with the whole
95% band clear of zero on four words (point clouds +0.18, low-poly fantasy
+0.13, node graphs +0.10, hub look +0.02); text beats them clearly on none.
Tutorial leans toward text (-0.04) without clearing zero.

Style against meaning: CSD loses to SigLIP 2 clearly on blender, hand tracking
and artsy, and wins clearly on one word, tutorial (+0.065). The lead the
pictures hold is what they show, not how it is styled. The single exception is
the one word that names a format rather than a subject: a tutorial looks like
a tutorial, whatever it teaches.

"Artsy" is worth naming: the owner's broadest taste word is not a style word
by this measure. Style ties text on it (0.768 against 0.766) and both trail
what-is-shown (SigLIP 2 0.799, RADIO 0.803) by 0.03 to 0.04.

## 76.3 — The check against the frames

![03](03-disagreements.png)

The yes posts the two kinds of eye disagree on most. For point clouds, the
pictures found particle swarms, a point-rendered brain and fiber tracts that
no caption called a point cloud; the words found lidar houses, a terrain heat
map and a mesh head, posts about point clouds that do not look like the swarm.
For tutorial, the pictures found people teaching to camera and code screens.
Each row reads as its word, so the disagreement is two real kinds of evidence,
not one eye failing.

## 76.4 — The panel that could undo 76.1

![04](04-random-only.png)

The answers were not drawn at random: new words were seeded by SigLIP 2 phrase
matching, and the page then shows its own unsure and sure picks. Seeds ranked
by SigLIP 2 make its near-misses into "not" answers, a handicap on the picture
eyes, and text chose nothing; the confound runs against the finding. Scored
only on posts the page drew at random (artsy 111 yes / 188 not, hub look
54 / 249, tutorial 14 / 101), the order holds: artsy text 0.73 against RADIO
0.83, hub look 0.86 against 0.91, tutorial text 0.68 against CSD 0.72 and
every other eye below text.

## Limits

- Six words were seeded within hub look's yes posts, so their answers sort
  posts that already share the owner's look; the words are then harder to
  separate by look, not easier.
- Most creators have one answered post (artsy: 734 creators for 786 answers),
  so holding out by creator is close to holding out by post.
- "All five joined" (640 axes) depends on the ridge strength (`--c-sweep`:
  first at C = 0.01, last on artsy at C = 1); it is kept out of every claim.
  The order among single spaces mostly holds across C = 0.01 to 1; the
  exception is touchdesigner, where text is second at C = 0.01 and last at C = 1.
- Low-poly fantasy has 32 yes and 28 not; its intervals are the widest drawn.
- Skips count as "not", as they do on the page.

## Data

`results.json` holds every number drawn (AUCs, intervals, null percentiles,
both contrasts, the random-only check). Per-post percentiles, the shuffles
and the resamples are in `~/.ytk/replications/76-word-eyes/` (not committed:
they carry post ids and captions).
