#!/usr/bin/env python
"""E17 re-asked on today's store: does the geometry still survive growth, and
do the roads still refuse to pave themselves?

    harvest  -> ~/.ytk/replications/17-corpus-growth/vectors-<date>.npz + tags-<date>.json
                (Chroma + vault frontmatter, read-only; same join as
                growth_experiments.harvest, minus the retrieval-only part vectors)
    layout   -> layout-<date>.npz: one UMAP fit on today's vectors, the August
                vectors placed into it, so the notebook can move notes then -> now
    report   -> prints claim(then, now) and its nulls

    uv run --group figures python scripts/replicate/17_corpus_growth.py <phase>

Reads stored vectors only; never loads an embedding model.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

SECTION = REPO / "docs" / "assets" / "17-corpus-growth"
FREEZE = REPO / "docs" / "assets" / "10-tag-coherence"
REPL = Path.home() / ".ytk" / "replications" / "17-corpus-growth"
NOW_TAG = "2026-12-09"

SEED = 20260804  # the record's seed, so the August re-run reproduces results.json
NULL_DRAWS = 400
MIN_NOTES = 6
PATH_STEPS = 41
PAIR_A = "Every Software Engineer Interview Question I Got in 2026 (Coding, System Design "
PAIR_B_RELATED = "Tech interviews with NeetCode"
PAIR_B_UNRELATED = "randyroberts-DWpSK4uDhIO-tribe-brain-heatmap"
TOPK = 48  # answer candidates kept per stop; drop-out nulls remove ~1/3 of notes


def _unit(M: np.ndarray) -> np.ndarray:
    return M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-12)


# --- inputs --------------------------------------------------------------------


def load(which: str) -> tuple[np.ndarray, dict]:
    """freeze (493, 07-28), then (568, 08-02, the record's fresh capture), now."""
    if which == "freeze":
        X = np.load(FREEZE / "vectors.npz")["X"]
        meta = json.loads((FREEZE / "tags.json").read_text())
    elif which == "then":
        X = np.load(SECTION / "vectors-fresh.npz")["X"]
        meta = json.loads((SECTION / "tags-fresh.json").read_text())
    else:
        X = np.load(REPL / f"vectors-{which}.npz")["X"]
        meta = json.loads((REPL / f"tags-{which}.json").read_text())
    return _unit(X.astype(np.float64)), meta


def harvest(tag: str = NOW_TAG) -> Path:
    from tag_coherence import parse_frontmatter_tags

    from ytk import store
    from ytk.vault import _get_brain_path

    REPL.mkdir(parents=True, exist_ok=True)
    brain = _get_brain_path()
    by_path: dict[str, list[str]] = {}
    for note in (brain / "sources").rglob("*.md"):
        tags = parse_frontmatter_tags(note.read_text(encoding="utf-8", errors="ignore"))
        if tags:
            by_path[str(note)] = tags

    vecs, labels, names, sources, ids, paths, dates = [], [], [], [], [], [], []
    vids = store._videos_collection().get(include=["embeddings", "metadatas"])
    for vid, emb, meta in zip(vids["ids"], vids["embeddings"], vids["metadatas"]):
        if "#" in vid:  # retrieval-only part vectors did not exist in August
            continue
        tags = [t.strip() for t in str(meta.get("tags", "")).split(",") if t.strip()]
        if not tags:
            continue
        d = str(meta.get("date", ""))
        vecs.append(np.asarray(emb, dtype=np.float32))
        labels.append(tags)
        names.append(str(meta.get("title", meta.get("video_id", "")))[:80])
        sources.append("youtube")
        ids.append(vid)
        paths.append("")
        dates.append(f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else "")
    mem = store._memories_collection().get(include=["embeddings", "metadatas"])
    for mid, emb, meta in zip(mem["ids"], mem["embeddings"], mem["metadatas"]):
        if "#" in mid:
            continue
        path = str(meta.get("source_path", ""))
        tags = by_path.get(path)
        if not tags:
            continue
        vecs.append(np.asarray(emb, dtype=np.float32))
        labels.append(tags)
        names.append(Path(path).stem[:80])
        sources.append(Path(path).parent.name)
        ids.append(mid)
        paths.append(path.split("second-brain/", 1)[-1])
        dates.append("")

    X = _unit(np.vstack(vecs))
    out = REPL / f"vectors-{tag}.npz"
    np.savez_compressed(out, X=X)
    (REPL / f"tags-{tag}.json").write_text(
        json.dumps(
            {
                "labels": labels,
                "names": names,
                "sources": sources,
                "ids": ids,
                "paths": paths,
                "dates": dates,
                "harvested": date.today().isoformat(),
            }
        )
    )
    print(f"now capture: {len(X)} notes -> {out}")
    return out


# --- the measurements (growth_experiments.py, made fast with one Gram matrix) ---


def cone(X: np.ndarray) -> dict:
    mu = X.mean(0)
    n = len(X)
    G = X @ X.T
    return {
        "n": n,
        "mean_norm": float(np.linalg.norm(mu)),
        "isotropic": float(1 / np.sqrt(n)),
        "background_cos": float((G.sum() - np.trace(G)) / (n * (n - 1))),
        "mean_dir": mu / np.linalg.norm(mu),
    }


def participation(X: np.ndarray) -> float:
    ev = np.linalg.svd(X - X.mean(0), compute_uv=False) ** 2
    ev = ev / ev.sum()
    return float(1.0 / (ev**2).sum())


def tag_z(G: np.ndarray, labels: list[list[str]], rng, draws: int = NULL_DRAWS) -> dict:
    """tag_coherence.analyze's z, read off a precomputed Gram matrix."""

    def mp(idx):
        s = G[np.ix_(idx, idx)]
        n = len(idx)
        return (s.sum() - np.trace(s)) / (n * (n - 1))

    counts = Counter(t for ts in labels for t in ts)
    keep = sorted([t for t, c in counts.items() if c >= MIN_NOTES], key=lambda t: -counts[t])
    cache: dict[int, tuple[float, float]] = {}
    out = {}
    N = len(G)
    for tag in keep:
        idx = np.asarray([i for i, ts in enumerate(labels) if tag in ts])
        n = len(idx)
        if n not in cache:
            d = [mp(rng.choice(N, size=n, replace=False)) for _ in range(draws)]
            cache[n] = (float(np.mean(d)), float(np.std(d)))
        mu, sd = cache[n]
        out[tag] = {"n": int(n), "z": float((mp(idx) - mu) / sd) if sd > 0 else 0.0}
    return out


def slerp_stops(a: np.ndarray, b: np.ndarray, ts: np.ndarray) -> np.ndarray:
    om = float(np.arccos(np.clip(a @ b, -1.0, 1.0)))
    if om < 1e-6:
        return np.repeat(a[None], len(ts), 0)
    return (np.sin((1 - ts) * om)[:, None] * a + np.sin(ts * om)[:, None] * b) / np.sin(om)


def roads(X: np.ndarray, names: list[str], rng_seed: int = SEED) -> dict:
    """The E5 census (every nearest-neighbor pair + 500 random pairs, 39
    interior stops), plus the two fig-05 roads at all 41 stops. Keeps each
    stop's top-K answerers so drop-out nulls need no second pass."""
    n = len(X)
    S = X @ X.T
    np.fill_diagonal(S, -1.0)
    nn = S.argmax(1)
    pairs_nn = sorted({(min(i, int(j)), max(i, int(j))) for i, j in enumerate(nn)})
    rng = np.random.default_rng(rng_seed)
    nnset = set(pairs_nn)
    pairs_rand: set[tuple[int, int]] = set()
    while len(pairs_rand) < 500:
        i, j = (int(v) for v in rng.integers(0, n, 2))
        if i != j and (min(i, j), max(i, j)) not in nnset:
            pairs_rand.add((min(i, j), max(i, j)))
    pairs = pairs_nn + sorted(pairs_rand)
    kind = ["nn"] * len(pairs_nn) + ["random"] * len(pairs_rand)
    R = read_roads(X, pairs, kind)
    named = {}
    for key, b in (("related", PAIR_B_RELATED), ("unrelated", PAIR_B_UNRELATED)):
        if PAIR_A in names and b in names:
            i, j = names.index(PAIR_A), names.index(b)
            full = np.linspace(0, 1, PATH_STEPS)
            sup = slerp_stops(X[i], X[j], full) @ X.T
            sup[:, [i, j]] = -1.0
            best = sup.argmax(1)
            named[key] = {
                "i": i,
                "j": j,
                "support": sup[np.arange(len(full)), best].tolist(),
                "answer": best.tolist(),
            }
    R["named"] = named
    return R


def read_roads(X: np.ndarray, pairs: list[tuple[int, int]], kind: list[str]) -> dict:
    """Each road's 39 interior stops, the top-K answerers kept per stop."""
    ts = np.linspace(0, 1, PATH_STEPS)[1:-1]
    top_idx = np.empty((len(pairs), len(ts), TOPK), dtype=np.int32)
    top_val = np.empty((len(pairs), len(ts), TOPK), dtype=np.float32)
    angle = np.empty(len(pairs))
    for r, (i, j) in enumerate(pairs):
        sup = slerp_stops(X[i], X[j], ts) @ X.T
        sup[:, [i, j]] = -1.0
        part = np.argpartition(-sup, TOPK, axis=1)[:, :TOPK]
        vals = np.take_along_axis(sup, part, 1)
        o = np.argsort(-vals, 1)
        top_idx[r] = np.take_along_axis(part, o, 1)
        top_val[r] = np.take_along_axis(vals, o, 1)
        angle[r] = np.degrees(np.arccos(np.clip(X[i] @ X[j], -1, 1)))
    return {"pairs": pairs, "kind": kind, "angle": angle, "top_idx": top_idx, "top_val": top_val}


def old_roads(
    Xt: np.ndarray, mt: dict, Xn: np.ndarray, mn: dict, n_random: int = 500, seed: int = SEED
) -> dict:
    """Roads chosen from the then-corpus alone (its nearest-neighbor pairs plus
    random pairs of then-notes), read on today's vectors. Today's own nn roads
    cannot be used: an old pair that is still nearest today is one no new note
    landed beside, which biases the paving test toward "growth missed it"."""
    at = {}
    for j, n in enumerate(mn["names"]):
        at.setdefault(n, j)
    S = Xt @ Xt.T
    np.fill_diagonal(S, -1.0)
    nn: set[tuple[int, int]] = set()
    for i, k in enumerate(S.argmax(1)):
        a, b = at.get(mt["names"][i]), at.get(mt["names"][int(k)])
        if a is not None and b is not None and a != b:
            nn.add((min(a, b), max(a, b)))
    pool = np.asarray(sorted({at[n] for n in mt["names"] if n in at}))
    rng = np.random.default_rng(seed)
    rand: set[tuple[int, int]] = set()
    while len(rand) < n_random:
        a, b = (int(v) for v in rng.choice(pool, 2, replace=False))
        if (min(a, b), max(a, b)) not in nn:
            rand.add((min(a, b), max(a, b)))
    pairs = sorted(nn) + sorted(rand)
    return read_roads(Xn, pairs, ["nn"] * len(nn) + ["random"] * len(rand))


def road_support(R: dict, keep: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Per-road min and median stop support, using only notes where keep is True."""
    if keep is None:
        v = R["top_val"][:, :, 0]
    else:
        ok = keep[R["top_idx"]]
        first = ok.argmax(2)
        v = np.take_along_axis(R["top_val"], first[..., None], 2)[..., 0]
        v = np.where(ok.any(2), v, np.nan)
    return np.nanmin(v, 1), np.nanmedian(v, 1)


def hubs(R: dict) -> dict:
    c: Counter[int] = Counter()
    for r in range(len(R["pairs"])):
        c.update(set(R["top_idx"][r, :, 0].tolist()))
    ranked = c.most_common()
    total = len(R["pairs"])
    return {
        "distinct": len(ranked),
        "top_share": ranked[0][1] / total,
        "top": ranked[:15],
        "top10_answer_share": float(sum(n for _, n in ranked[:10]) / sum(n for _, n in ranked)),
    }


def measure(X: np.ndarray, meta: dict, seed: int = SEED) -> dict:
    """Every quantity the section's verdict rests on, for one corpus."""
    rng = np.random.default_rng(seed)
    G = X @ X.T
    c = cone(X)
    R = roads(X, meta["names"], seed)
    mins, meds = road_support(R)
    kind = np.asarray(R["kind"])
    return {
        "n": len(X),
        "cone": c,
        "pr": participation(X),
        "tags": tag_z(G, meta["labels"], rng),
        "roads": R,
        "min_support": mins,
        "median_support": meds,
        "nn_median_min": float(np.median(mins[kind == "nn"])),
        "rand_median_min": float(np.median(mins[kind == "random"])),
        "below_background": float((mins < c["background_cos"]).mean()),
        "hubs": hubs(R),
    }


# --- the nulls -----------------------------------------------------------------


def subsample_null(X: np.ndarray, n: int, draws: int = 200, seed: int = 1) -> dict:
    """What a corpus of n notes drawn at random from X measures: the spread
    the then-corpus should sit inside if it is just an earlier sample."""
    rng = np.random.default_rng(seed)
    full = X.mean(0)
    full /= np.linalg.norm(full)
    norms, rot, pr = [], [], []
    for d in range(draws):
        S = X[rng.choice(len(X), size=n, replace=False)]
        mu = S.mean(0)
        norms.append(float(np.linalg.norm(mu)))
        rot.append(float(np.degrees(np.arccos(np.clip(mu / np.linalg.norm(mu) @ full, -1, 1)))))
        if d < 60:
            pr.append(participation(S))
    return {"mean_norm": norms, "rotation": rot, "pr": pr}


def curve(X: np.ndarray, sizes: list[int], draws: int = 20, seed: int = 2) -> dict:
    """||mean|| and PR against n, the E1/E2 subsample curves."""
    rng = np.random.default_rng(seed)
    out = []
    for n in sizes:
        if n > len(X):
            continue
        for _ in range(draws):
            S = X[rng.choice(len(X), size=n, replace=False)]
            out.append(
                {"n": n, "mean_norm": float(np.linalg.norm(S.mean(0))), "pr": participation(S)}
            )
    return out


def reseed_tag_null(X: np.ndarray, labels: list[list[str]], seeds: range = range(12)) -> list[dict]:
    """The same corpus, z recomputed with other null draws: the jitter a tag's
    z carries before any data changes."""
    G = X @ X.T
    return [tag_z(G, labels, np.random.default_rng(1000 + s)) for s in seeds]


def stratified_null(
    X: np.ndarray, sources: list[str], mix: Counter, draws: int = 200, seed: int = 5
) -> dict:
    """Like subsample_null, but each draw keeps the then-corpus's source mix
    (how many youtube, instagram, ... notes): what is left once the mix is held."""
    rng = np.random.default_rng(seed)
    full = X.mean(0)
    full /= np.linalg.norm(full)
    src = np.asarray(sources)
    pools = {k: np.flatnonzero(src == k) for k in mix}
    norms, rot = [], []
    for _ in range(draws):
        idx = np.concatenate(
            [
                rng.choice(pools[k], size=min(c, len(pools[k])), replace=False)
                for k, c in mix.items()
                if len(pools[k])
            ]
        )
        mu = X[idx].mean(0)
        norms.append(float(np.linalg.norm(mu)))
        rot.append(float(np.degrees(np.arccos(np.clip(mu / np.linalg.norm(mu) @ full, -1, 1)))))
    return {"mean_norm": norms, "rotation": rot}


def past_mask(now_names: list[str], then_names: list[str]) -> np.ndarray:
    have = set(then_names)
    return np.asarray([n in have for n in now_names])


def paving(R_now: dict, past: np.ndarray, draws: int = 300, seed: int = 3) -> dict:
    """The same roads, before and after. Roads are today's census roads whose
    two endpoints already existed then; a stop's support then is read with only
    the notes that existed then. The null makes the past a random set of the
    same size, so its gain is what growth does when nothing aims at a road."""
    rng = np.random.default_rng(seed)
    pairs = np.asarray(R_now["pairs"])
    old = past[pairs[:, 0]] & past[pairs[:, 1]]
    mins_now, _ = road_support(R_now)
    real_then, _ = road_support(R_now, past)
    gain = (mins_now - real_then)[old]
    n_past = int(past.sum())
    null_gain = []
    for _ in range(draws):
        keep = np.zeros(len(past), bool)
        keep[rng.choice(len(past), size=n_past, replace=False)] = True
        m, _ = road_support(R_now, keep)
        null_gain.append((mins_now - m)[old])
    null_gain = np.asarray(null_gain)
    return {
        "roads": np.flatnonzero(old),
        "gain": gain,
        "null_gain": null_gain,
        "mean_gain": float(np.nanmean(gain)),
        "null_mean_gain": np.nanmean(null_gain, 1),
        "kind": np.asarray(R_now["kind"])[old],
        "share_gaining": float((gain > 1e-6).mean()),
        "null_share_gaining": (null_gain > 1e-6).mean(1),
    }


def named_paving_null(
    X: np.ndarray, names: list[str], n_then: int, draws: int = 300, seed: int = 4
):
    """The fig-05 roads under random growth of the same size: min-support
    change from a random n_then-note past (endpoints kept) to today."""
    rng = np.random.default_rng(seed)
    out = {}
    for key, b in (("related", PAIR_B_RELATED), ("unrelated", PAIR_B_UNRELATED)):
        if PAIR_A not in names or b not in names:
            continue
        i, j = names.index(PAIR_A), names.index(b)
        sup = slerp_stops(X[i], X[j], np.linspace(0, 1, PATH_STEPS)) @ X.T
        sup[:, [i, j]] = -1.0
        now_min = float(sup.max(1).min())
        d = []
        for _ in range(draws):
            keep = np.zeros(len(X), bool)
            keep[rng.choice(len(X), size=n_then, replace=False)] = True
            d.append(now_min - float(np.where(keep, sup, -1).max(1).min()))
        out[key] = d
    return out


def tag_resample_null(
    X: np.ndarray, labels: list[list[str]], n: int, draws: int = 24, seed: int = 6
) -> dict:
    """Each tag's z on random n-note subsets of X (fresh null draws each time):
    how far a tag moves when only the sample and the null change."""
    rng = np.random.default_rng(seed)
    G = X @ X.T
    out: dict[str, list[float]] = {}
    for _ in range(draws):
        idx = rng.choice(len(X), size=n, replace=False)
        z = tag_z(G[np.ix_(idx, idx)], [labels[i] for i in idx], rng, draws=150)
        for t, v in z.items():
            out.setdefault(t, []).append(v["z"])
    return out


def batch_lean(Xn: np.ndarray, past: np.ndarray, draws: int = 400, seed: int = 7) -> dict:
    """Angle between the mean of the notes added since then and the mean of
    the notes already there, against random splits of the same sizes."""
    rng = np.random.default_rng(seed)

    def ang(a, b):
        a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
        return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))

    obs = ang(Xn[~past].mean(0), Xn[past].mean(0))
    k = int((~past).sum())
    null = []
    for _ in range(draws):
        m = np.zeros(len(Xn), bool)
        m[rng.choice(len(Xn), size=k, replace=False)] = True
        null.append(ang(Xn[m].mean(0), Xn[~m].mean(0)))
    return {"observed": obs, "null": null, "k": k}


def note_key(name: str, source: str) -> str:
    return f"{source}|{name}"


def covers(map_paths: list[Path]) -> dict[str, dict]:
    """Title, source, date and thumbnail for each note, keyed the way the
    harvest names notes (youtube by title, everything else by file stem)."""
    out: dict[str, dict] = {}
    for mp in map_paths:
        if not mp.exists():
            continue
        for p in json.loads(mp.read_text())["points"]:
            cat = p.get("c", "")
            name = p["t"][:80] if cat == "youtube" else Path(p.get("p", "")).stem[:80]
            src = "youtube" if cat == "youtube" else Path(p.get("p", "")).parent.name
            out.setdefault(
                note_key(name, src),
                {
                    "title": p["t"],
                    "date": p.get("d") or "",
                    "thumb": p.get("thumb"),
                    "url": p.get("u"),
                },
            )
    return out


# --- the verdict ---------------------------------------------------------------


def claim(then: dict, now: dict, null: dict, record_tag_r: float = 0.984) -> dict:
    """E17's verdict as a function. The geometry survives growth: the then
    corpus measures like a random sample of today's (||mean||, its direction,
    PR at matched n all inside the subsample null), and tag z replicates
    (r >= 0.9 on shared tags). The roads do not pave themselves: no road dips
    below background, and roads chosen from the then-corpus gained no more
    minimum support (mean over roads) than random growth of the same size gives."""
    tc, nc = then["cone"], now["cone"]
    rot = float(np.degrees(np.arccos(np.clip(tc["mean_dir"] @ nc["mean_dir"], -1, 1))))

    def inside(v, dist):
        lo, hi = np.percentile(dist, [2.5, 97.5])
        return bool(lo <= v <= hi), float(lo), float(hi)

    norm_ok, nlo, nhi = inside(tc["mean_norm"], null["sub"]["mean_norm"])
    rot_hi = float(np.percentile(null["sub"]["rotation"], 97.5))
    rot_mix_hi = float(np.percentile(null["mix"]["rotation"], 97.5))
    pr_ok, plo, phi = inside(then["pr"], null["sub"]["pr"])
    shared = sorted(set(then["tags"]) & set(now["tags"]))
    zt = np.asarray([then["tags"][t]["z"] for t in shared])
    zn = np.asarray([now["tags"][t]["z"] for t in shared])
    r = float(np.corrcoef(zt, zn)[0, 1])
    pv = null["paving"]
    pave_ok, dlo, dhi = inside(pv["mean_gain"], pv["null_mean_gain"])
    _, slo, shi = inside(pv["share_gaining"], pv["null_share_gaining"])
    by_kind = {}
    for k in ("nn", "random"):
        m = pv["kind"] == k
        if m.any():
            share_null = (pv["null_gain"][:, m] > 1e-6).mean(1)
            gain_null = np.nanmean(pv["null_gain"][:, m], 1)
            by_kind[k] = {
                "roads": int(m.sum()),
                "share": float((pv["gain"][m] > 1e-6).mean()),
                "share_null": tuple(float(v) for v in np.percentile(share_null, [2.5, 97.5])),
                "mean_gain": float(np.nanmean(pv["gain"][m])),
                "mean_gain_null": tuple(float(v) for v in np.percentile(gain_null, [2.5, 97.5])),
            }
    clauses = {
        "cone_norm": norm_ok,
        "cone_direction": rot <= rot_mix_hi,
        "pr_matched_n": pr_ok,
        "tags_replicate": r >= 0.9,
        "no_desert": now["below_background"] == 0.0,
        "no_paving": bool(pv["mean_gain"] <= dhi),
    }
    return {
        "n_then": then["n"],
        "n_now": now["n"],
        "mean_norm": (tc["mean_norm"], nc["mean_norm"]),
        "mean_norm_null": (nlo, nhi),
        "rotation_deg": rot,
        "rotation_null_hi": rot_hi,
        "rotation_mix_null_hi": rot_mix_hi,
        "pr": (then["pr"], now["pr"]),
        "pr_null": (plo, phi),
        "tag_r": r,
        "tag_r_record": record_tag_r,
        "tags_shared": len(shared),
        "tags_gained": sorted(set(now["tags"]) - set(then["tags"])),
        "tags_lost": sorted(set(then["tags"]) - set(now["tags"])),
        "nn_median_min": (then["nn_median_min"], now["nn_median_min"]),
        "rand_median_min": (then["rand_median_min"], now["rand_median_min"]),
        "roads_compared": len(pv["gain"]),
        "road_mean_gain": pv["mean_gain"],
        "road_mean_gain_null": (dlo, dhi),
        "share_roads_gaining": pv["share_gaining"],
        "share_roads_gaining_null": (slo, shi),
        "road_gain_by_kind": by_kind,
        "below_background": (then["below_background"], now["below_background"]),
        "distinct_answerers": (then["hubs"]["distinct"], now["hubs"]["distinct"]),
        "top_share": (then["hubs"]["top_share"], now["hubs"]["top_share"]),
        "clauses": clauses,
        "holds": all(clauses.values()),
    }


def run(then_key: str = "then", now_key: str = NOW_TAG) -> dict:
    Xt, mt = load(then_key)
    Xn, mn = load(now_key)
    then = measure(Xt, mt)
    now = measure(Xn, mn)
    null = {
        "sub": subsample_null(Xn, len(Xt)),
        "mix": stratified_null(Xn, mn["sources"], Counter(mt["sources"])),
        "paving": paving(old_roads(Xt, mt, Xn, mn), past_mask(mn["names"], mt["names"])),
    }
    return {"then": then, "now": now, "null": null, "claim": claim(then, now, null)}


def layout(now_key: str = NOW_TAG, seed: int = 0) -> Path:
    """One 2-D UMAP on today's vectors; August's vectors are placed into the
    same fit, so a note whose vector changed moves, and one that did not stays."""
    import umap  # type: ignore[import-not-found]

    Xt, _ = load("then")
    Xf, _ = load("freeze")
    Xn, _ = load(now_key)
    fit = umap.UMAP(n_neighbors=20, min_dist=0.08, metric="cosine", random_state=seed)
    xy_now = fit.fit_transform(Xn)
    xy_then = fit.transform(Xt)
    xy_freeze = fit.transform(Xf)
    out = REPL / f"layout-{now_key}.npz"
    np.savez_compressed(out, now=xy_now, then=xy_then, freeze=xy_freeze)
    print(f"layout -> {out}")
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "harvest":
        harvest()
    elif cmd == "layout":
        layout()
    elif cmd == "report":
        import time

        t0 = time.time()
        res = run("freeze", "then") if "--record" in sys.argv else run()
        c = res["claim"]
        for k, v in c.items():
            print(f"{k:22s} {v}")
        print(f"{time.time() - t0:.1f}s")
    else:
        raise SystemExit(f"unknown phase: {cmd}")
