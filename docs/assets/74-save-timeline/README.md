# 74 — The saved backlog as a time series

Drawn 2026-12-05. Section 73 asked what the saves are about; this asks when.
The same 24 content themes, laid along the dates the saves carry.

```bash
uv run python scripts/plot_save_timeline.py     # both figures
```

## What the dates are

- **Instagram** rows carry `shared_at`, the day the post was sent to the
  capture thread: a real save date, March to December 2026, 3,335 posts.
  Only the newest 1,265 (September 18 on) are downloaded and read by
  content; the download stopped when the account was suspended (restored
  the same day, Instagram on hold since).
- **TikTok** rows do not carry a save date. Their `shared_at` is the day the
  hub pulled favorites, and there were two pulls: July 19 and December 4.
  The December pull is the favorites added in between. Checked against an
  independent stream, the creators' upload dates: 447 of the 504 December
  posts were uploaded after July 19, while the July batch's median upload is
  July 2025. Queue order within a pull barely tracks upload date (Spearman
  0.18), so it is not used as a clock.

## 01 — Instagram, week by week

![](01-instagram-weeks.png)

Weekly saves climbed from a handful in March to 100-200 a week from July
on. Over the eleven read weeks, 3D and visual tools went from under 10% of
a week's saves in late September to about 40% through November, above
the never-changed band in three of the five weeks from November 3; AI and code fell
from 25-28% to about 10% over the same weeks. Boxing, hardware and
relationship skits stay inside their bands: no trend. The first read week
holds 11 posts and is folded into the next.

## 02 — What moved, and what holds

![](02-what-moved.png)

Left: TikTok before and after July 19. Relationship skits fell from 14.4%
to 5.0%, New York City from 5.6% to 2.2%, games and cooking down too;
trading rose from 1.1% to 8.0% and self-help talks from 5.1% to 10.0%.
Each band is where the later share lands in 2,000 shuffles of batch labels.

Right: the same months on both apps (TikTok July to December, Instagram
September to December). Instagram is 3D and visual tools (29% against 9%),
AI and code, math explainers and boxing; TikTok is cooking (9% against 1%),
trading, self-help, shopping, music and interiors. Relationship skits are
the same on both (5%).

**Correction to what was said in chat before this was drawn:** "TikTok is
where you save skits" compared newest Instagram with mostly pre-July
TikTok. Over the same months skits are even; the skits were a July habit,
not a TikTok one. "Instagram is where you save things to make and learn
from, TikTok is where you save everything else" survives the same-window
check.

## Limits

- Instagram's content mix covers eleven weeks; March to mid-September is
  volume only until the rest downloads.
- TikTok has two time points, not a series.
- Themes are the k=24 shelves from section 73; the finer pieces the
  `/themes` picker shows are not used here.
