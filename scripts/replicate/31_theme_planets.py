"""Section 31 re-asked: does refitting a theme's own survey still beat slicing
the superplanet, and is the taxonomy still degenerate, on today's data?

    harvest -> ~/.ytk/replications/31-theme-planets/vectors-<sky>.npz
               (one read-only pass over Chroma: each sky's content vectors, matched by url then title)
    nulls   -> ~/.ytk/replications/31-theme-planets/arms-<sky>.json
               claim at seed 42, plus three nulls per planet: the refit reseeded (8 seeds),
               the slice under 8 reseeded superplanets, and 8 random same-size subsets

    uv run --group figures python scripts/replicate/31_theme_planets.py harvest
    uv run --group figures python scripts/replicate/31_theme_planets.py nulls

No model is loaded: vectors come from the store, UMAP is the only fit. The
notebook imports claim(), sky() and the cached arms.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import e31_theme_planets as e31

SEC = REPO / "docs" / "assets" / "31-theme-planets"
REPL = Path.home() / ".ytk" / "replications" / "31-theme-planets"
GAL = Path.home() / ".ytk" / "replications" / "32-galaxy"
# the record's own map (08-10) is gone; the 08-11 rebuild is the closest sibling
SKIES = {
    "aug": GAL / "map-2026-08-11.json",
    "dec-aug": GAL / "map-2026-12-aug-themes.json",
    "dec-oct": GAL / "map-2026-12-oct-themes.json",
}
SKY_NAMES = {
    "aug": "Aug 11 · sibling of the record",
    "dec-aug": "Dec · August themes",
    "dec-oct": "Dec · October themes",
}
# activity is measured back from the day the sky was read: the record's day, and today
SKY_DAY = {
    "aug": datetime.date(2026, 8, 10),
    "dec-aug": datetime.date(2026, 12, 9),
    "dec-oct": datetime.date(2026, 12, 9),
}
# the 8 reseeded superplanets already built for section 32 (December content, 799 points)
SUPER_NULL = GAL / "map-2026-12-aug-themes-refit-null.json"
SEEDS = range(8)
CLAIM_SEED = 42
TOP_N = e31.TOP_N
# a fixed random_state forces UMAP single-threaded; the warning says so on every fit
warnings.filterwarnings("ignore", message="n_jobs value")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def key(p: dict) -> str:
    return p.get("u") or p["t"]


def harvest() -> None:
    import build_map

    REPL.mkdir(parents=True, exist_ok=True)
    vecs, meta, _ = build_map.load_points()
    by_url = {m["url"]: i for i, m in enumerate(meta) if m.get("url")}
    by_title = {m["title"]: i for i, m in enumerate(meta) if m.get("title")}
    for name, path in SKIES.items():
        data = json.loads(path.read_text())
        cpts = [p for p in data["points"] if "c3" in p]
        rows, keys = [], []
        for p in cpts:
            i = by_url.get(p.get("u")) if p.get("u") else None
            if i is None:
                i = by_title.get(p["t"])
            if i is not None:
                rows.append(np.asarray(vecs[i], dtype=np.float32))
                keys.append(key(p))
        out = REPL / f"vectors-{name}.npz"
        np.savez_compressed(out, vecs=np.stack(rows), keys=np.asarray(keys))
        print(f"{name}: matched {len(rows)}/{len(cpts)} content points -> {out.name}")


def sky(name: str) -> dict:
    """One map's content points joined to their stored vectors (unmatched rows dropped)."""
    data = json.loads(SKIES[name].read_text())
    z = np.load(REPL / f"vectors-{name}.npz")
    vec_by = dict(zip(z["keys"].tolist(), z["vecs"]))
    cpts = [p for p in data["points"] if "c3" in p and key(p) in vec_by]
    return {
        "name": name,
        "points": cpts,
        "n_map": sum(1 for p in data["points"] if "c3" in p),
        "keys": [key(p) for p in cpts],
        "c3": np.asarray([p["c3"] for p in cpts], dtype=float),
        "themes": np.asarray([p.get("th", -1) for p in cpts]),
        "dates": [p.get("d") or None for p in cpts],
        "labels": [g["label"] for g in data["content"]["groups"]],
        "vecs": np.stack([vec_by[key(p)] for p in cpts]).astype(float),
        "params": data["content"]["params"],
        "day": SKY_DAY[name],
    }


def top_themes(s: dict, n: int = TOP_N) -> list[int]:
    ids, counts = np.unique(s["themes"][s["themes"] >= 0], return_counts=True)
    return [int(t) for t in ids[np.argsort(-counts, kind="stable")[:n]]]


def refit(vecs: np.ndarray, params: dict, seed: int) -> np.ndarray:
    import umap  # type: ignore[import-not-found]

    nn = int(min(params.get("n_neighbors", 30), max(5, len(vecs) - 2)))
    return umap.UMAP(
        n_neighbors=nn,
        min_dist=float(params.get("min_dist", 0.05)),
        n_components=3,
        metric="cosine",
        random_state=seed,
    ).fit_transform(vecs)


def arm(vecs: np.ndarray, pos3: np.ndarray, geo: bool = True) -> dict:
    """E31's scoring of one survey: radial + spread, then trust and geography."""
    pos = e31.spread(e31.radial(np.asarray(pos3, dtype=float)))
    out = {"trust": e31.trust(vecs, pos), "pos": pos}
    if geo:
        g = e31.geography(pos)
        out.update(land_frac=g["land_frac"], n_continents=g["n_continents"])
    return out


def taxonomy(s: dict, m: np.ndarray) -> dict:
    vecs = s["vecs"][m]
    dates = [x for x, k in zip(s["dates"], m) if k and x]
    recent = [(s["day"] - datetime.date.fromisoformat(x)).days for x in dates]
    flags = [0 <= d <= e31.ACTIVE_DAYS for d in recent]
    activity = float(np.mean(flags)) if flags else 0.0
    vn = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
    cent = vn.mean(axis=0)
    cent /= np.linalg.norm(cent)
    cls, cls_label, hue = e31.classify(activity)
    return {
        "activity": activity,
        "active_flags": flags,
        "date_coverage": len(dates) / int(m.sum()),
        "cohesion": float((vn @ cent).mean()),
        "cls": cls,
        "cls_label": cls_label,
        "hue": hue,
    }


def claim(name: str, seed: int = CLAIM_SEED) -> dict:
    """E31's verdict as a function: on each of the top five themes, a UMAP-3D
    refit on the theme alone is more trustworthy than its slice of the
    superplanet. Holds when every planet's delta is positive."""
    s = sky(name)
    planets = []
    for t in top_themes(s):
        m = s["themes"] == t
        vecs = s["vecs"][m]
        sl = arm(vecs, s["c3"][m])
        rf = arm(vecs, refit(vecs, s["params"], seed))
        planets.append(
            {
                "theme": t,
                "label": s["labels"][t],
                "n": int(m.sum()),
                "keys": [k for k, x in zip(s["keys"], m) if x],
                "slice": sl,
                "refit": rf,
                "delta": rf["trust"] - sl["trust"],
                **taxonomy(s, m),
            }
        )
    deltas = [p["delta"] for p in planets]
    return {
        "sky": name,
        "n_points": len(s["keys"]),
        "n_map": s["n_map"],
        "planets": planets,
        "mean_delta": float(np.mean(deltas)),
        "max_delta": float(np.max(deltas)),
        "wins": int(sum(d > 0 for d in deltas)),
        "n_class_v": int(sum(p["cls"] == "V" for p in planets)),
        "holds": bool(all(d > 0 for d in deltas)),
    }


def super_refits(s: dict) -> list[np.ndarray]:
    """Superplanet c3 under other UMAP seeds, aligned to s's rows. December
    skies reuse section 32's refits; August gets its own (656 points, 3D only)."""
    if s["name"].startswith("dec") and SUPER_NULL.exists():
        fits = json.loads(SUPER_NULL.read_text())
        out = []
        for f in fits:
            by = {key(p): p["c3"] for p in f["points"]}
            out.append(np.asarray([by[k] for k in s["keys"]], dtype=float))
        return out
    import umap  # type: ignore[import-not-found]

    out = []
    for seed in SEEDS:
        c3 = umap.UMAP(
            n_neighbors=int(s["params"].get("n_neighbors", 30)),
            min_dist=float(s["params"].get("min_dist", 0.05)),
            n_components=3,
            metric="cosine",
            random_state=seed,
        ).fit_transform(s["vecs"])
        out.append(c3)
        print(f"  superplanet seed {seed} refit ({len(c3)} points)", flush=True)
    return out


def nulls(name: str) -> dict:
    t0 = time.time()
    c = claim(name)
    s = sky(name)
    supers = super_refits(s)
    rng = np.random.default_rng(31)
    pool = np.arange(len(s["keys"]))
    out_planets = []
    for k, p in enumerate(c["planets"]):
        m = s["themes"] == p["theme"]
        vecs = s["vecs"][m]
        refit_seeds = [arm(vecs, refit(vecs, s["params"], sd)) for sd in SEEDS]
        slice_seeds = [arm(vecs, sup[m]) for sup in supers]
        rand = []
        for _ in SEEDS:
            idx = rng.choice(pool, size=p["n"], replace=False)
            rv = s["vecs"][idx]
            a, b = (
                arm(rv, s["c3"][idx], geo=False),
                arm(rv, refit(rv, s["params"], CLAIM_SEED), geo=False),
            )
            rand.append(
                {"slice": a["trust"], "refit": b["trust"], "delta": b["trust"] - a["trust"]}
            )
        out_planets.append(
            {
                "label": p["label"],
                "n": p["n"],
                "theme": p["theme"],
                "keys": p["keys"],
                "activity": p["activity"],
                "active_flags": p["active_flags"],
                "date_coverage": p["date_coverage"],
                "cohesion": p["cohesion"],
                "cls": p["cls"],
                "cls_label": p["cls_label"],
                "hue": p["hue"],
                "slice": {
                    "trust": p["slice"]["trust"],
                    "land_frac": p["slice"]["land_frac"],
                    "n_continents": p["slice"]["n_continents"],
                    "pos": np.round(p["slice"]["pos"], 4).tolist(),
                },
                "refit": {
                    "trust": p["refit"]["trust"],
                    "land_frac": p["refit"]["land_frac"],
                    "n_continents": p["refit"]["n_continents"],
                    "pos": np.round(p["refit"]["pos"], 4).tolist(),
                },
                "delta": p["delta"],
                "null_refit": [
                    {k2: a[k2] for k2 in ("trust", "land_frac", "n_continents")}
                    for a in refit_seeds
                ],
                "null_slice": [
                    {k2: a[k2] for k2 in ("trust", "land_frac", "n_continents")}
                    for a in slice_seeds
                ],
                "null_random": rand,
            }
        )
        print(
            f"  {p['label']!r} n={p['n']} delta {p['delta']:+.4f} "
            f"refit seeds {min(a['trust'] for a in refit_seeds):.3f}-{max(a['trust'] for a in refit_seeds):.3f} "
            f"slice seeds {min(a['trust'] for a in slice_seeds):.3f}-{max(a['trust'] for a in slice_seeds):.3f} "
            f"random delta {np.mean([r['delta'] for r in rand]):+.4f}",
            flush=True,
        )
    out = {k: v for k, v in c.items() if k != "planets"} | {
        "planets": out_planets,
        "map": SKIES[name].name,
        "map_sha256": sha256(SKIES[name]),
        "seeds": list(SEEDS),
        "claim_seed": CLAIM_SEED,
        "day": SKY_DAY[name].isoformat(),
    }
    dst = REPL / f"arms-{name}.json"
    dst.write_text(json.dumps(out))
    print(
        f"{name}: holds={c['holds']} mean delta {c['mean_delta']:+.4f} in {time.time() - t0:.0f}s -> {dst.name}"
    )
    return out


def seedpos(name: str, seeds: range = range(4)) -> None:
    """Refit positions of each top planet under a few other seeds, so the
    notebook can draw how far an item moves when only the seed changes."""
    s = sky(name)
    out = {}
    for t in top_themes(s):
        m = s["themes"] == t
        vecs = s["vecs"][m]
        out[s["labels"][t]] = [
            np.round(arm(vecs, refit(vecs, s["params"], sd), geo=False)["pos"], 4).tolist()
            for sd in seeds
        ]
        print(f"  {s['labels'][t]!r}: {len(seeds)} seed refits", flush=True)
    dst = REPL / f"seedpos-{name}.json"
    dst.write_text(json.dumps(out))
    print(f"{name} -> {dst.name}")


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "nulls"
    if stage == "harvest":
        harvest()
    elif stage == "seedpos":
        for n in sys.argv[2:] or list(SKIES):
            seedpos(n)
    elif stage == "nulls":
        names = sys.argv[2:] or list(SKIES)
        for n in names:
            print(f"== {SKY_NAMES[n]}", flush=True)
            nulls(n)
        for f in sorted(REPL.glob("*")):
            print(f"{sha256(f)[:8]}  {f.name}")
    else:
        raise SystemExit(f"unknown stage {stage}")


if __name__ == "__main__":
    main()
