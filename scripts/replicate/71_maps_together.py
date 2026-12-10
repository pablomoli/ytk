"""Section 71 re-asked: does keeping every measurement as a map, and reading how the maps
move together, still hold a frame with its own item better than the best averaged family,
while following subject less than the image model's early layers?

    layouts -> ~/.ytk/replications/71-maps-moving-together/layouts.json
               UMAP of each reading on each set of frames, five seeds on the record
    thumbs  -> ~/.ytk/replications/71-maps-moving-together/thumbs.json
               every test frame at 240 px, for the hover

    fresh   -> ~/.ytk/replications/71-maps-moving-together/fresh/{flat/, order.json}
               50 posts judged in the /pairs sitting of Dec 7, up to 8 stored frames each,
               copied as they are; the CUDA pass then measures them (see the README)

    uv run --group figures python scripts/replicate/71_maps_together.py fresh
    uv run --group figures python scripts/replicate/71_maps_together.py layouts
    uv run --group figures python scripts/replicate/71_maps_together.py thumbs

No model is loaded: every set below is statistics already on disk under ~/.ytk/taste-test.
A fresh sample, when the CUDA pass for it lands under REPL/fresh/, joins as one more set.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
import warnings
from pathlib import Path

import numpy as np

T = Path.home() / ".ytk" / "taste-test"
S72 = T / "s72"
REPL = Path.home() / ".ytk" / "replications" / "71-maps-moving-together"
K_IN, K_OUT = 5, 10
SEEDS = range(5)
# the three frames the record's first figure picked by eye
PICKS = {
    "carousel-38_00.jpg": "a render on black",
    "youtube-04_05.jpg": "type on black",
    "tiktok-47_04.jpg": "live footage",
}
# s72 recomputed only the map statistics on the unaltered frames; bank and SigLIP stay the record's
SETS = {
    "the record, Nov 22": (T / "together.npz", T / "bank.npz", T / "siglip.npz"),
    "recomputed, one-pass script": (S72 / "orig/together.npz", T / "bank.npz", T / "siglip.npz"),
    "saved again, JPEG q40": (
        S72 / "jpeg/together.npz",
        S72 / "bank_jpeg.npz",
        S72 / "siglip_jpeg.npz",
    ),
    "half size": (S72 / "half/together.npz", S72 / "bank_half.npz", S72 / "siglip_half.npz"),
    "cropped to central 90%": (
        S72 / "crop/together.npz",
        S72 / "bank_crop.npz",
        S72 / "siglip_crop.npz",
    ),
    "fresh sample (CUDA pass)": (
        REPL / "fresh/together.npz",
        REPL / "fresh/bank.npz",
        REPL / "fresh/siglip.npz",
    ),
}
READINGS = {
    "whole frame": "together_scale_1",
    "blurred 4x": "together_scale_4",
    "blurred 16x": "together_scale_16",
    "blurred 64x": "together_scale_64",
    "by region": "together_by_region",
}
WHERE = {"layout", "thumbnail", "balance", "symmetry", "spread", "regions", "stroke_width"}
MAPS_NAMES = [
    "light", "saturation", "brightness", "chroma", "red-green", "yellow-blue", "hue cos", "hue sin", "dark ground", "colored",
    "edge strength", "edge direction cos", "edge direction sin", "detail 1", "detail 2", "detail 3", "detail 4", "detail 5",
    "local contrast", "edge alignment", "thin stroke", "flat ground",
]  # fmt: skip


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def available() -> dict[str, tuple[Path, Path, Path]]:
    return {k: v for k, v in SETS.items() if all(p.exists() for p in v)}


def order(name: str) -> list[dict]:
    """Rows of a set; the fresh sample carries its own order.json."""
    f = REPL / "fresh/order.json" if name.startswith("fresh") else T / "order.json"
    return json.loads(f.read_text())


def families(name: str) -> dict[str, tuple[np.ndarray, str]]:
    """Every family of section 70 and 71 on one set of frames, as the record built them."""
    tg_p, bank_p, sig_p = SETS[name]
    tg, bank, sig = np.load(tg_p), np.load(bank_p), np.load(sig_p)
    fam: dict[str, tuple[np.ndarray, str]] = {}
    for f in bank["families"]:
        f = str(f)
        x = bank[f]
        # frame size and aspect identify the platform, not the look: the record dropped them
        if f == "complexity":
            x = x[:, :3]
        fam[f] = (x, "where things are" if f in WHERE else "color, light, texture")
    fam["image model, pooled"] = (sig["pooled"], "image model")
    for d in (9, 18, 27):
        fam[f"image model, patch Gram, depth {d}"] = (sig[f"gram_{d}"], "image model")
    for label, key in READINGS.items():
        fam[f"maps together, {label}"] = (tg[key], "maps moving together")
    n = fam["image model, pooled"][0].shape[0]
    fam["random numbers"] = (np.random.default_rng(0).normal(size=(n, 32)), "reference")
    return fam


def sims(x: np.ndarray) -> np.ndarray:
    x = np.nan_to_num(x.astype(np.float64))
    x = (x - x.mean(0)) / (x.std(0) + 1e-9)
    x = x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)
    s = x @ x.T
    np.fill_diagonal(s, -9)
    return s


def neighbors(x: np.ndarray, item: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A frame's 5 nearest overall, and its 10 nearest from other items."""
    s = sims(x)
    nn_in = np.argsort(-s, axis=1)[:, :K_IN]
    s[item[:, None] == item[None, :]] = -9
    return nn_in, np.argsort(-s, axis=1)[:, :K_OUT]


def per_frame(name: str) -> dict:
    """Per-frame scores for every family: share of 5 nearest from its own item, and share of
    10 nearest from other items that pooled SigLIP also picks."""
    rows = order(name)
    item = np.array([o["item"] for o in rows])
    fam = families(name)
    nn = {k: neighbors(x, item) for k, (x, _) in fam.items()}
    ref = nn["image model, pooled"][1]
    holds = {k: (item[v[0]] == item[:, None]).mean(1) for k, v in nn.items()}
    subject = {
        k: np.array([len(set(a) & set(b)) / K_OUT for a, b in zip(v[1], ref, strict=True)])
        for k, v in nn.items()
    }
    return {
        "item": item,
        "rows": rows,
        "group": {k: g for k, (_, g) in fam.items()},
        "holds": holds,
        "subject": subject,
        "nn_in": {k: v[0] for k, v in nn.items()},
        "tg": np.load(SETS[name][0])["together_scale_1"],
    }


def matrix(tg_row: np.ndarray) -> np.ndarray:
    c = len(MAPS_NAMES)
    m = np.eye(c)
    iu = np.triu_indices(c, 1)
    m[iu] = tg_row[: len(iu[0])]
    return np.triu(m, 1) + np.triu(m, 1).T + np.eye(c)


def claim(name: str, reading: str = "whole frame", pf: dict | None = None) -> dict:
    """The record's verdict as a function. Clause 1: the maps-together reading holds a frame with
    its own item more often than the best averaged family. Clause 2: it follows subject less than
    the image model's patch Gram at depth 9. Also measured: the 1x-vs-16x scale gap, and the
    record's matrix distances between its three hand-picked frames."""
    pf = pf or per_frame(name)
    h = {k: float(v.mean()) for k, v in pf["holds"].items()}
    s = {k: float(v.mean()) for k, v in pf["subject"].items()}
    averaged = [
        k for k, g in pf["group"].items() if g in ("color, light, texture", "where things are")
    ]
    best = max(averaged, key=lambda k: h[k])
    maps = f"maps together, {reading}"
    gram = "image model, patch Gram, depth 9"
    names = [r["name"] for r in pf["rows"]]
    dist = {}
    if all(p in names for p in PICKS):
        m = {lab: matrix(pf["tg"][names.index(p)]) for p, lab in PICKS.items()}

        # the record averaged over the full 22 x 22 matrix, diagonal included
        def gap(a, b):
            return float(np.abs(m[a] - m[b]).mean())

        dist = {
            "render vs type": gap("a render on black", "type on black"),
            "render vs live": gap("a render on black", "live footage"),
        }
    c1 = h[maps] > h[best]
    c2 = s[maps] < s[gram]
    return {
        "set": name,
        "reading": reading,
        "frames": len(names),
        "maps_holds": h[maps],
        "best_averaged": best,
        "best_averaged_holds": h[best],
        "gap": h[maps] - h[best],
        "maps_subject": s[maps],
        "gram9_subject": s[gram],
        "scale_1_vs_16": h["maps together, whole frame"] - h["maps together, blurred 16x"],
        "matrix_distance": dist,
        "holds_by_family": h,
        "subject_by_family": s,
        "clause_holds_better": bool(c1),
        "clause_follows_less": bool(c2),
        "holds": bool(c1 and c2),
    }


def item_bootstrap(pf: dict, fn, draws: int = 2000, seed: int = 0) -> np.ndarray:
    """Resample the items, with replacement, and recompute fn(frame_index) each time: the spread
    a different draw of 50 items would give on the same readings."""
    item = pf["item"]
    uniq = np.unique(item)
    by = {u: np.flatnonzero(item == u) for u in uniq}
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for b in range(draws):
        idx = np.concatenate([by[u] for u in rng.choice(uniq, len(uniq))])
        out[b] = fn(idx)
    return out


def shuffle_null(pf: dict, family: str, draws: int = 1000, seed: int = 0) -> np.ndarray:
    """Holds-together when the item labels are shuffled over the frames, neighbors fixed."""
    item = pf["item"]
    nn = pf["nn_in"][family]
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for b in range(draws):
        p = rng.permutation(item)
        out[b] = float((p[nn] == p[:, None]).mean())
    return out


def _umap(x: np.ndarray, seed: int) -> np.ndarray:
    import umap

    x = np.nan_to_num(x.astype(np.float64))
    x = (x - x.mean(0)) / (x.std(0) + 1e-9)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        y = umap.UMAP(
            n_neighbors=15, min_dist=0.15, metric="cosine", random_state=seed
        ).fit_transform(x)
    y = y - y.mean(0)
    return y / np.sqrt((y**2).sum(1).mean())


def align(ref: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Rotation (reflection allowed) taking y onto ref; both already centered, unit RMS."""
    from scipy.linalg import orthogonal_procrustes

    r, _ = orthogonal_procrustes(y, ref)
    return y @ r


def build_layouts() -> Path:
    REPL.mkdir(parents=True, exist_ok=True)
    out: dict = {}
    sets = [k for k in available() if not k.startswith("fresh")]
    total = len(READINGS) * (len(SEEDS) + len(sets) - 1)
    done = 0
    for label, key in READINGS.items():
        base = np.load(SETS[sets[0]][0])[key]
        ref = _umap(base, 0)
        out[label] = {"seeds": [ref.round(5).tolist()], "sets": {sets[0]: ref.round(5).tolist()}}
        done += 1
        for s in list(SEEDS)[1:]:
            out[label]["seeds"].append(align(ref, _umap(base, s)).round(5).tolist())
            done += 1
            print(f"{done}/{total}  {label} seed {s}", flush=True)
        for name in sets[1:]:
            y = align(ref, _umap(np.load(SETS[name][0])[key], 0))
            out[label]["sets"][name] = y.round(5).tolist()
            done += 1
            print(f"{done}/{total}  {label} {name}", flush=True)
    f = REPL / "layouts.json"
    f.write_text(json.dumps(out))
    print(f, sha(f))
    return f


CONTENT = Path.home() / ".ytk" / "content"
FRESH_ITEMS, FRESH_MIN, FRESH_MAX = 50, 5, 8


def build_fresh() -> Path:
    """A new set of items for the same question: posts he judged on /pairs, frames already
    extracted by the content pipeline. No network, no model; only copies."""
    import shutil

    q = json.loads((CONTENT / "pairs/queue.json").read_text())
    keys = sorted({k for t in q["trials"] for k in (t["left"], t["right"])})
    pool = []
    for k in keys:
        post = CONTENT / k
        imgs = sorted(
            (p for p in (post / "frames").glob("f-*.jpg") if not p.name.startswith("._")),
            key=lambda p: int(p.stem.split("-")[1]),
        ) + sorted(
            (p for p in post.glob("slide-*.webp") if not p.name.startswith("._")),
            key=lambda p: int(p.stem.split("-")[1]),
        )
        if len(imgs) >= FRESH_MIN:
            pool.append((k, imgs))
    rng = np.random.default_rng(0)
    pick = [
        pool[i] for i in sorted(rng.choice(len(pool), min(FRESH_ITEMS, len(pool)), replace=False))
    ]
    flat = REPL / "fresh" / "flat"
    flat.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, imgs in pick:
        read = json.loads((CONTENT / k / "read.json").read_text())
        url = read.get("url", "")
        src = next((s for s in ("tiktok", "instagram", "youtube") if s in url), "other")
        d = str(read.get("upload_date") or "")
        step = max(1, -(-len(imgs) // FRESH_MAX))
        for j, p in enumerate(imgs[::step][:FRESH_MAX]):
            name = f"{k}_{j:02d}{p.suffix}"
            shutil.copyfile(p, flat / name)
            rows.append(
                {
                    "name": name,
                    "item": k,
                    "kind": src,
                    "title": (read.get("caption") or read.get("title") or k)[:120],
                    "url": url,
                    "date": f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else d,
                }
            )
    f = REPL / "fresh" / "order.json"
    f.write_text(json.dumps(rows, indent=1))
    print(f"{len(pick)} posts, {len(rows)} frames  ->  {f}  {sha(f)}")
    return f


def build_thumbs() -> Path:
    from PIL import Image

    REPL.mkdir(parents=True, exist_ok=True)
    out = {}
    rows = [(T / "flat", r) for r in order("the record, Nov 22")]
    if (REPL / "fresh/order.json").exists():
        rows += [(REPL / "fresh/flat", r) for r in order("fresh sample (CUDA pass)")]
    for i, (root, r) in enumerate(rows):
        with Image.open(root / r["name"]) as im:
            im.draft("RGB", (480, 480))
            im = im.convert("RGB")
            im.thumbnail((240, 240))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=72)
        out[r["name"]] = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
        if i % 50 == 0:
            print(f"{i}/{len(rows)}", flush=True)
    f = REPL / "thumbs.json"
    f.write_text(json.dumps(out))
    print(f, sha(f))
    return f


if __name__ == "__main__":
    {"layouts": build_layouts, "thumbs": build_thumbs, "fresh": build_fresh}[sys.argv[1]]()
