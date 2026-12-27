# 73 — Content themes in the saved backlog

Drawn 2026-12-05. The first picture of what the pending saves are about,
read by content instead of caption. 3,545 TikTok and Instagram posts were
downloaded whole, then a rented A40 transcribed their speech (Whisper
large-v3), described up to six frames each and transcribed their on-screen
text (Qwen3-VL-8B), and embedded the result (Qwen3-Embedding-0.6B). The
caption joins the embedding input last and capped at 300 characters. No
theme was taken from the profile; the groups come from the vectors alone.

```bash
uv run python scripts/content_themes.py --k 24        # groups -> ~/.ytk/content/themes.json
uv run python scripts/plot_content_themes.py          # these four figures
```

GPU pass: 69 min transcription, 113 min vision, 1.5 min embedding, about
$3.45 of pod time. 23 of 3,545 vision answers did not parse.

## 73.1 — The groups

![01](01-groups.png)

Mean-centered cosine, average linkage, cut at 24. Every group is far tighter
than random groups of the same size. Group names are mine, read off the
posts nearest each center and the words over-represented in each group's
speech and frame text. Speech is the weak signal: under half the posts in
3D and visual tools, music and interiors carry eight spoken words; frames
and on-screen text are near universal.

**Caption only** (75 posts) is tight for the wrong reason: 51 of its posts
have no frame reading, so their vectors are the caption alone, and those
look alike. It is a hole in the pass, not a theme.

## 73.2 — The map

![02](02-map.png)

Cooking, boxing and trading form islands. Everything else is one continent
whose groups share borders: AI and code runs into math explainers, CS
student life and type; 3D tools into maps and hardware. The pilot's two
hypotheses at full scale: bodies in motion holds as boxing, among the
tightest groups; 3D capture does not separate at k=24 and sits inside
3D and visual tools.

## 73.3 — The frames

![03](03-frames.png)
![04](04-frames.png)

The eight posts nearest each center, middle prepared frame. This is the
check on the vision model's descriptions: each row reads as one subject,
so the names follow the frames, not only the model's words. One video
appears twice in Self-help talks (saved twice).

## Open

- Why 51 posts reached the GPU with no frames.
- 3D and visual tools (587) needs a finer cut before capture can be judged.
- About 2,000 Instagram posts are not downloaded yet; the picture will move.

> **Later:** the 24 groups are shelves, not buckets. Split one level down they
> hold mixed topics: "New York City" is mostly beaches, mountains and Orlando
> outings; Boxing holds gym workouts, NFL analysis and grappling; Cooking splits
> into recipes, macro meals, coffee and Orlando restaurants. `content_themes.py
> --pieces 25` cuts every shelf into 143 pieces for the hub's `/themes` picker,
> where buckets are assembled by hand. Inside 3D and visual tools a 38-post piece
> holds 34 of the 73 posts that mention 3D capture (splats, scans, point clouds,
> photogrammetry) in speech or frames, stable at k=3, 4 and 6. Time series in
> [74](../74-save-timeline/README.md).

