"""Start a new word on /words from the posts most like a few look phrases.

    uv run python scripts/seed_word.py "node graphs" --within hub-look \\
        --phrases "a node graph editor" "boxes connected by wires"

The word's stack serves that order first, until it has 30 yes and learns on its own.
Nothing is marked yes here: the owner confirms each post. Phrases must be in
scripts/look_words.json (encoded by frame_views_gpu.py --texts).
"""

from __future__ import annotations

import argparse

from ytk.ui import themes, words


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("name")
    ap.add_argument(
        "--within", help="rank only this word's yes posts (its slug); default all posts"
    )
    ap.add_argument("--phrases", nargs="+", required=True)
    ap.add_argument("--caption", help="posts whose caption has this text go first")
    ap.add_argument("--show", type=int, default=0, help="print the first N captions and stop")
    a = ap.parse_args()

    posts = themes.load()["posts"]
    among = words.load_word(a.within)["yes"] if a.within else list(posts)
    v = words.views(wait=True)
    assert v is not None
    order = words.rank_like(v, a.phrases, among)
    if a.caption:
        has = [k for k in order if a.caption.lower() in str(posts[k].get("label") or "").lower()]
        order = has + [k for k in order if k not in set(has)]
    if a.show:
        for k in order[: a.show]:
            print(k, str(posts[k].get("label") or "")[:90])
        return
    if words.slug(a.name) in {w["slug"] for w in words.list_words()}:
        raise SystemExit(f"{a.name!r} exists; a seed is only set when a word is created")
    print(words.create_word(a.name, seed=order), "seeded with", len(order), "posts")


if __name__ == "__main__":
    main()
