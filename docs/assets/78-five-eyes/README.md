# 78 — Five readers, one pile of saved posts

Drawn 2026-12-11. Section 75 gave every saved post five vectors: four image
encoders run on its frames (SigLIP 2, DINOv3, CSD, C-RADIOv4) and one text
embedding of its speech, caption and frame descriptions. The hub calls them
subject, structure, style, mixed and words. This section is the plain-words
tour of those five on the 3,545 posts that have all of them, and one check:
do the names fit, judged by something no model reports?

```bash
uv run --group figures python scripts/e78_five_eyes.py     # ~2 min on the Mac, no GPU
uv run --group figures marimo edit docs/assets/78-five-eyes/notebook.py
```

The figures here are the notebook's own charts, shot with
`scripts/notebook_shots.py`; there is no separate plot script.

## Method

- The same 128 standardized axes per space the words page learns from
  (`~/.ytk/content/words_views.npz`); closeness is cosine.
- Agreement: for every post, the share of its 20 nearest that two readers have
  in common, averaged over posts. Chance is 20 / 3,544 = 0.6%.
- What neighbors share: for a post's 10 nearest, the share by the same maker,
  and for each of seven traits measured from the pixels (the words page's
  `TRAITS`), one minus the mean absolute difference over the same quantity
  for random posts. 0 is no more alike than random.
- Null: 200 draws with every post's 10 nearest replaced by random posts.
- Cross-check: the nearest lists against the ones the hub serves at
  `/api/field/kin`, an independent run of `ytk/ui/words.py`. Identical for
  99.97% of posts on subject, style and words and 100% on structure; the
  remainder is not explained here (float32 against float64 ties is the guess).

## 78.0 — The same posts, laid out five ways

![00](00-maps.png)

One UMAP layout per reader; a box drawn on one map lights the same posts in
the other four. The maps are pictures of the neighborhoods, not measurements.

## 78.1 — How often two readers pick the same neighbors

![01](01-agreement.png)

Picture readers share 27% to 51% of a post's 20 nearest. C-RADIOv4 shares the
most with SigLIP 2 (50%) and DINOv3 (51%), which is what a model trained to
copy other models would do. Text shares the least with every picture reader
(13% to 20%), still far above the 0.6% of chance.

## 78.2 — Do the names fit

![02](02-traits.png)
![03](03-same-maker.png)

CSD's neighbors are the most alike on six of the seven pixel traits (bright,
near black, warm or cool, colorful, fine detail, contrast); C-RADIOv4 leads on
motion by a hair. Text's neighbors are the least alike on all seven. So
"style" fits in the narrow sense these traits can see: brightness, color and
detail, not composition or taste.

Same maker does not follow style: SigLIP 2 finds a post's maker among its 10
nearest most often (6.3%), CSD 6.0%, text 3.0%; chance is 0.06%. With 2,817
makers over 3,545 posts most posts have no second post by their maker to find,
so these shares are low by construction.
