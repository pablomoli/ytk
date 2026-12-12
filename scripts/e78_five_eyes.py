"""Section 78: five readers on the same saved posts, and what each one's neighbors share.

Reads the cached vectors the words page uses (~/.ytk/content/words_views.npz) and leaves
under ~/.ytk/replications/78-five-eyes/:

    results.npz   each reader's 20 nearest posts, a 2D map per reader, the null draws
    results.json  agreement between readers, what neighbors share, the check against the hub
    posts.json    creator, caption, url and cover per post

    uv run --group figures python scripts/e78_five_eyes.py     # ~2 min on the Mac, no GPU
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import numpy as np

from ytk.ui import words

CONTENT = words.CONTENT
OUT = Path.home() / ".ytk" / "replications" / "78-five-eyes"
READERS = ["siglip2", "dinov3", "csd", "radio", "text"]
AMONG = 20  # nearest posts compared between readers, as on /field
K = 10  # nearest posts whose makers and traits are compared
DRAWS = 200
HUB_KIN = {"subject": "siglip2", "structure": "dinov3", "style": "csd", "words": "text"}


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(1e-9)


def nearest(x: np.ndarray, k: int) -> np.ndarray:
    u = unit(x).astype(np.float32)
    sim = u @ u.T
    np.fill_diagonal(sim, -np.inf)
    top = np.argpartition(-sim, k, axis=1)[:, :k]
    order = np.argsort(-np.take_along_axis(sim, top, axis=1), axis=1)
    return np.take_along_axis(top, order, axis=1).astype(np.int32)


def cover(key: str) -> str:
    """The frame the post is shown by: middle prepared frame, else the first slide."""
    d = CONTENT / key
    frames = [p for p in (d / "frames").glob("f-*.jpg") if not p.name.startswith("._")]
    frames.sort(key=lambda p: int(p.stem[2:]))
    if frames:
        return frames[len(frames) // 2].name
    slides = sorted(p.name for p in d.glob("slide-*.webp") if not p.name.startswith("._"))
    return slides[0] if slides else ""


def main() -> None:
    import umap  # type: ignore[reportMissingTypeStubs]

    OUT.mkdir(parents=True, exist_ok=True)
    z = np.load(CONTENT / "words_views.npz")
    keys = [str(k) for k in z["keys"]]
    n = len(keys)
    rng = np.random.default_rng(78)
    arrays: dict[str, np.ndarray] = {"keys": np.array(keys)}

    near = {r: nearest(np.asarray(z[r]), AMONG) for r in READERS}
    sets = {r: [set(row.tolist()) for row in near[r]] for r in READERS}
    for r in READERS:
        arrays[f"near__{r}"] = near[r]

    def overlap(a: str, b: str) -> np.ndarray:
        return np.array([len(sets[a][i] & sets[b][i]) / AMONG for i in range(n)])

    agree = {a: {b: round(float(overlap(a, b).mean()), 4) for b in READERS} for a in READERS}
    eyes = READERS[:4]
    pairs = [(a, b) for i, a in enumerate(eyes) for b in eyes[i + 1 :]]
    arrays["agree_eyes"] = np.mean([overlap(a, b) for a, b in pairs], axis=0).astype(np.float32)

    # the hub's own lists, built by ytk/ui/words.py for /field
    check: dict[str, object] = {"asked": False}
    try:
        with urllib.request.urlopen("http://127.0.0.1:6969/api/field/kin", timeout=60) as f:
            hub = json.load(f)
        same_keys = hub["keys"] == keys
        k_hub = len(hub["near"]["subject"][0])
        check = {
            "asked": True,
            "same_posts": same_keys,
            "same_lists": {
                name: round(
                    float(
                        np.mean(
                            [hub["near"][name][i] == near[r][i, :k_hub].tolist() for i in range(n)]
                        )
                    ),
                    4,
                )
                if same_keys
                else None
                for name, r in HUB_KIN.items()
            },
        }
    except OSError as e:
        check = {"asked": False, "why": str(e)}
    print("check against the hub:", check, flush=True)

    t0 = time.monotonic()
    who = words.creators(CONTENT)
    posts = {}
    for i, k in enumerate(keys, 1):
        r = json.loads((CONTENT / k / "read.json").read_text())
        posts[k] = {
            "creator": who.get(k, r.get("author") or ""),
            "caption": (r.get("caption") or "")[:160],
            "url": r.get("url") or "",
            "cover": cover(k),
        }
        if i % 500 == 0 or i == n:
            rate = i / max(time.monotonic() - t0, 1e-9)
            print(f"posts: {i}/{n}, {rate:.0f}/s, {(n - i) / rate:.0f} s left", flush=True)
    (OUT / "posts.json").write_text(json.dumps(posts))

    # what the 10 nearest share: the maker, and each trait measured from the pixels
    maker = np.array([posts[k]["creator"] for k in keys])
    known = maker != ""
    _, maker_id = np.unique(maker, return_inverse=True)
    traits = np.asarray(z["traits"], dtype=np.float64)
    tz = (traits - np.nanmean(traits, 0)) / np.nanstd(traits, 0).clip(1e-9)

    def shared(idx: np.ndarray) -> list[float]:
        same = (maker_id[idx] == maker_id[:, None]) & known[idx] & known[:, None]
        out = [float(same[known].mean())]
        for j in range(tz.shape[1]):
            out.append(float(np.nanmean(np.abs(tz[idx, j] - tz[:, None, j]))))
        return out

    null = np.array(
        [shared(rng.integers(0, n, size=(n, K))) for _ in range(DRAWS)]
    )  # draws x (maker, traits...)
    chance = null.mean(0)
    arrays["null_maker"] = null[:, 0].astype(np.float32)
    arrays["null_alike"] = (1 - null[:, 1:] / chance[1:]).astype(np.float32)
    share = {}
    for r in READERS:
        s = shared(near[r][:, :K])
        share[r] = {
            "maker": round(s[0], 4),
            "alike": {
                t: round(1 - s[j + 1] / chance[j + 1], 4) for j, t in enumerate(words.TRAITS)
            },
        }
        print(r, share[r], flush=True)

    for i, r in enumerate(READERS, 1):
        t1 = time.monotonic()
        xy = umap.UMAP(
            n_neighbors=15, min_dist=0.15, metric="cosine", random_state=78
        ).fit_transform(np.asarray(z[r]))
        xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0))
        arrays[f"map__{r}"] = xy.astype(np.float32)
        print(f"map {i}/{len(READERS)} {r}: {time.monotonic() - t1:.0f} s", flush=True)

    np.savez_compressed(OUT / "results.npz", **arrays)
    meta = {
        "drawn": time.strftime("%Y-%m-%d"),
        "posts": n,
        "makers": len(set(maker[known])),
        "readers": READERS,
        "among": AMONG,
        "k": K,
        "draws": DRAWS,
        "dims_per_space": int(np.asarray(z["siglip2"]).shape[1]),
        "agree": agree,
        "agree_chance": round(AMONG / (n - 1), 4),
        "maker_chance": round(float(chance[0]), 4),
        "share": share,
        "traits": dict(words.TRAITS),
        "hub_check": check,
    }
    (OUT / "results.json").write_text(json.dumps(meta, indent=1))
    print("DONE", OUT, flush=True)


if __name__ == "__main__":
    main()
