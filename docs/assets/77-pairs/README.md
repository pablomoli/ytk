# 77 — What the first pairs sitting can say

Drawn 2026-12-10. On December 7 the owner sat the first `/pairs` queue: two
saved posts on one subject, one keypress for the one kept for how it looks
(left, right), both, or neither. The queue was drawn and frozen before any
answer, half its pairs gated so the style model sees the two far apart, and
one test registered in advance (below). 96 answers came back: of the 90 pairs
shown once, 17 left, 17 right, 15 both and 41 neither; the 6 pairs shown again
with the sides swapped came back the same 6 of 6.

This section reads that sitting for what it can carry. Section 76's question,
whether comparisons improve a word's fit, has no data yet: no `/pairs?w=<word>`
sitting has been held.

```bash
uv run python scripts/e77_pairs.py                     # ~2 min on the Mac, no GPU
uv run --group figures python scripts/plot_pairs.py    # these four figures
uv run --group figures marimo edit docs/assets/77-pairs/notebook.py
```

## Method

- Every taught word is refit with **every post of the sitting removed** from
  its answers (artsy loses 153 answers, hub look 50, hand tracking 29), the
  same fit as section 76: 128 standardized axes per space, balanced logistic,
  C = 0.1. Each post's score is its place among all 3,545 posts.
- Kept against not: the 64 kept posts (both sides of a both, the winner of a
  pick) against the 82 not (both sides of a neither). AUC, a null of 2,000
  label shuffles, an interval from 2,000 resamples of whole pairs.
- Which of two: of the 34 picks shown once, how often the word places the
  kept post above the other; Wilson interval and a two-sided binomial test.
- The registered test is the readout's own: the four image models'
  differences, C = 0.1, trained on the training split's picks, scored on the
  held-out pairs (no shared subject or creator), at least 8 picks required.

## 77.1 — Kept, and which of two

![01](01-kept-not-which.png)

Kept against not, refit without the sitting, **artsy** separates the two at
0.77 on the picture eyes and 0.78 on text (95% from 0.67), clear of every
shuffle (97.5th percentile 0.60). Hand tracking, hub look, node graphs and
point clouds sit at 0.61 to 0.67, above chance with intervals that touch the
shuffles. **Tutorial runs the other way**: on text, 0.29 (0.20 to 0.38), so
the posts kept for how they look are, reliably, not tutorials.

Which of two on one subject: no word beats a coin. The best, artsy and
touchdesigner on the picture eyes, agree with 23 of 34 picks (p = 0.058);
most words sit at 15 to 21.

Read together: the words describe what the owner saves for its look, and say
nothing yet about why one of two similar posts wins. That second question is
the one pairs exist to ask, and it is still open.

## 77.2 — What the sitting could detect

![02](02-what-it-can-detect.png)

- The gated "apart" pairs drew a pick 20 times in 45 and the plain pairs 14 in
  45 (Fisher exact p = 0.28): a lean toward picking when the two look
  different, not a result.
- **The registered test returned no verdict.** 17 of the 24 held-out pairs
  came back both or neither, leaving 7 picks against the 8 it required. The fit
  got 3 of 7, which a coin does 27% of the time.
- Power: a preference that picks the kept post 70% of the time needs 49 picks
  for an 80% chance of being seen (65%: 90 picks; 80%: 20). At this sitting's
  rate, 34 picks in 90 pairs, the next sitting needs about 130 pairs.

## 77.3 — The measures against the reasons

![03](03-measures.png)

Six answers carry a typed reason. Two named editing ("I find
good, thought-out editing artsy", "there's a vibe to this edit"), one named
striking images, one an aesthetic the owner wants to learn and make, one
named a tool (blender). Cuts a
minute and movement within a shot were added to the readout after those
answers. Both lean the way the reasons do (the kept post had more cuts in 9 of
14 picks, more movement in 8 of 12), and both sit inside a coin. The five color
and flatness measures fixed before the sitting sit at 0.39 to 0.55.

## 77.4 — The picks, seen

![04](04-picks-seen.png)

Where the artsy word agreed most, it agreed by a lot (0.87 against 0.39). Where
it disagreed most, the passed-over post was the more "artsy" by the word (0.95,
0.81, 0.78) and the kept ones were a space clip, a face to camera, a sheet of
dance poses and a second face: no single kind of thing the word missed. What
decided those picks is not in the word.

## Limits

- After the sitting, its answers were fed into the live artsy word (52 yes, 78 firm
  no; the version before is kept as `pairs/artsy.before-pairs.yaml`). Every number
  here refits each word with all of the sitting's posts removed, so none of them
  saw these answers; the live artsy file cannot be used to repeat this without the
  same removal.

- 34 picks and 146 kept-or-not posts: every interval here is wide.
- Kept against not mixes two kinds of evidence (a both, a winner), and the 82
  not-kept posts are all from neither answers.
- Removing the sitting's posts from artsy's answers removes 153 of its 786;
  the refit word is weaker than the live one, which is the point.
- Cuts and movement are not blind (added after the reasons).

## Next

A `/pairs?w=artsy` sitting of about 130 pairs, with the same registered fit
declared before the first answer, is the smallest sitting that can see a
preference right 70% of the time.

## Data

`results.json` holds every number drawn. Per-pair answers, post ids and
per-post scores are in `~/.ytk/replications/77-pairs/` (not committed).
