"""Section 15 re-asked: does a plane through two documents still show the offset?

    harvest -> ~/.ytk/replications/15-plane-geometry/vectors-<date>.npz + meta-<date>.json
               (the same selection as scripts/tag_coherence.py harvest, read-only)
    nulls   -> nulls-<date>.json: random pairs, random queries, 80% subsamples

    uv run --group figures python scripts/replicate/15_plane.py harvest
    uv run --group figures python scripts/replicate/15_plane.py nulls

The notebook imports claim(), the nulls and the bases from here.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "docs" / "assets" / "10-tag-coherence"
RECORD = REPO / "docs" / "assets" / "15-plane-geometry" / "results.json"
REPL = Path.home() / ".ytk" / "replications" / "15-plane-geometry"
MAPS = Path.home() / ".ytk" / "replications" / "32-galaxy"
SEED = 20260802
PAIR = (0, 250)
K_NEIGHBORS = 24
# the record's bar: an arbitrary pair keeps 8.4x chance; anything past 4x is still "the offset"
OFFSET_BAR = 4.0


def unit(M: np.ndarray) -> np.ndarray:
    return M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-12)


def plane_basis(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Gram-Schmidt; row 0 is a's direction, so a sits on the x-axis."""
    e1 = a / np.linalg.norm(a)
    r = b - (b @ e1) * e1
    n = float(np.linalg.norm(r))
    if n < 1e-9:
        raise ValueError("collinear vectors span a line, not a plane")
    return np.vstack([e1, r / n])


def retained(M: np.ndarray, B: np.ndarray) -> np.ndarray:
    return np.linalg.norm(unit(M) @ B.T, axis=1)


def bases(X: np.ndarray, i: int, j: int, k: int = K_NEIGHBORS) -> dict:
    """The record's bases for pair (i, j): name -> (cloud it projects, basis)."""
    mu = X.mean(0)
    Xc = unit(X - mu)
    order = np.argsort(-(X @ X[i]))
    nb = order[:k]
    N = Xc[nb]
    e1 = mu / np.linalg.norm(mu)
    R = X - np.outer(X @ e1, e1)
    return {
        "pair_raw": (X, plane_basis(X[i], X[j])),
        "pair_centered": (Xc, plane_basis(Xc[i], Xc[j])),
        "svd_top2": (Xc, np.linalg.svd(X - mu, full_matrices=False)[2][:2]),
        "cone": (X, np.vstack([e1, np.linalg.svd(R - R.mean(0), full_matrices=False)[2][0]])),
        "similar_pair": (X, plane_basis(X[i], X[order[1]])),
        "local_pca": (Xc, np.linalg.svd(N - N.mean(0), full_matrices=False)[2][:2]),
        "_nb": nb,
    }


def claim(
    X: np.ndarray, pair: tuple[int, int] = PAIR, k: int = K_NEIGHBORS, seed: int = SEED
) -> dict:
    """Section 15's verdict as a function.

    Clause 1 (the offset): the pair-plane keeps a median shadow past OFFSET_BAR
    times chance while an isotropic cloud of the same shape stays at chance, and
    centering takes most of it away. Clause 2 (choose the plane, not the points):
    the plane fitted to the query's centered neighborhood separates neighbors
    from the rest better than a similar pair does, which beats an arbitrary pair.
    """
    X = unit(np.asarray(X, dtype=np.float64))
    n, dim = X.shape
    i, j = pair
    chance = float(np.sqrt(2 / dim))
    rng = np.random.default_rng(seed)
    Y = unit(rng.normal(size=X.shape))
    b = bases(X, i, j, k)
    nb = b.pop("_nb")
    rest = np.setdiff1d(np.arange(n), nb)
    stats = {}
    for name, (M, B) in b.items():
        r = retained(M, B)
        stats[name] = {
            "median": float(np.median(r)),
            "neighbors": float(np.median(r[nb])),
            "rest": float(np.median(r[rest])),
        }
    stats["isotropic"] = {"median": float(np.median(retained(Y, plane_basis(Y[0], Y[1]))))}
    sep = {
        key: stats[key]["neighbors"] / stats[key]["rest"]
        for key in ("pair_raw", "similar_pair", "svd_top2", "local_pca")
    }
    raw_x = stats["pair_raw"]["median"] / chance
    cen_x = stats["pair_centered"]["median"] / chance
    iso_x = stats["isotropic"]["median"] / chance
    offset = bool(raw_x > OFFSET_BAR and iso_x < 1.5 and cen_x < raw_x / 2)
    plane = bool(sep["local_pca"] > sep["similar_pair"] > sep["pair_raw"])
    return {
        "n": int(n),
        "dim": int(dim),
        "chance": chance,
        "cos_raw": float(X[i] @ X[j]),
        "raw_x": raw_x,
        "centered_x": cen_x,
        "isotropic_x": iso_x,
        "cone_x": stats["cone"]["median"] / chance,
        "svd_x": stats["svd_top2"]["median"] / chance,
        "sep": sep,
        "stats": stats,
        "offset_holds": offset,
        "plane_holds": plane,
        "holds": offset and plane,
    }


def pair_null(X: np.ndarray, n_pairs: int = 400, seed: int = SEED) -> dict:
    """Median retention over chance for random pairs: raw, centered, and the
    isotropic control. The record measured one pair; this is the spread that
    choosing a different pair alone produces."""
    X = unit(np.asarray(X, dtype=np.float64))
    n, dim = X.shape
    chance = np.sqrt(2 / dim)
    rng = np.random.default_rng(seed)
    Xc = unit(X - X.mean(0))
    Y = unit(rng.normal(size=X.shape))
    out = {"raw": [], "centered": [], "isotropic": []}
    for _ in range(n_pairs):
        i, j = rng.choice(n, 2, replace=False)
        out["raw"].append(float(np.median(retained(X, plane_basis(X[i], X[j])))) / chance)
        out["centered"].append(float(np.median(retained(Xc, plane_basis(Xc[i], Xc[j])))) / chance)
        out["isotropic"].append(float(np.median(retained(Y, plane_basis(Y[i], Y[j])))) / chance)
    return out


def query_null(X: np.ndarray, n_queries: int = 200, k: int = K_NEIGHBORS, seed: int = SEED) -> dict:
    """Separation ratio (neighbors / rest) per basis over random query notes.
    The record's 1.3x / 1.7x / 3.3x came from one query; this is its spread."""
    X = unit(np.asarray(X, dtype=np.float64))
    n = len(X)
    rng = np.random.default_rng(seed + 1)
    mu = X.mean(0)
    Xc = unit(X - mu)
    S = X @ X.T
    out = {"pair_raw": [], "similar_pair": [], "local_pca": []}
    for q in rng.choice(n, min(n_queries, n), replace=False):
        order = np.argsort(-S[q])
        nb, rest = order[:k], order[k:]
        other = int(rng.choice(np.setdiff1d(np.arange(n), [q])))
        N = Xc[nb]
        for key, M, B in (
            ("pair_raw", X, plane_basis(X[q], X[other])),
            ("similar_pair", X, plane_basis(X[q], X[order[1]])),
            ("local_pca", Xc, np.linalg.svd(N - N.mean(0), full_matrices=False)[2][:2]),
        ):
            r = retained(M, B)
            out[key].append(float(np.median(r[nb]) / np.median(r[rest])))
    return out


def k_sweep(X: np.ndarray, q: int, ks=(6, 12, 24, 48, 96)) -> list[dict]:
    """The caveat the record left open: separation of the local plane across k."""
    X = unit(np.asarray(X, dtype=np.float64))
    Xc = unit(X - X.mean(0))
    order = np.argsort(-(X @ X[q]))
    rows = []
    for k in ks:
        nb, rest = order[:k], order[k:]
        N = Xc[nb]
        r = retained(Xc, np.linalg.svd(N - N.mean(0), full_matrices=False)[2][:2])
        rows.append({"k": int(k), "sep": float(np.median(r[nb]) / np.median(r[rest]))})
    return rows


def subsample_null(
    X: np.ndarray, pair: tuple[int, int], n_draws: int = 60, frac: float = 0.8, seed: int = SEED
) -> list[dict]:
    """claim() on random 80% subsets that keep the pair and the query: how far
    the verdict's numbers move when only which notes are in the corpus changes."""
    rng = np.random.default_rng(seed + 2)
    n = len(X)
    i, j = pair
    others = np.setdiff1d(np.arange(n), [i, j])
    out = []
    for d in range(n_draws):
        keep = rng.choice(others, int(frac * n) - 2, replace=False)
        idx = np.concatenate([[i, j], keep])
        c = claim(X[idx], (0, 1), seed=seed + 10 + d)
        out.append(
            {k: c[k] for k in ("raw_x", "centered_x", "isotropic_x", "cone_x", "svd_x", "sep")}
        )
    return out


def pair_index(rows_then: list[dict], rows_now: list[dict]) -> dict[int, int]:
    """then row -> now row, by the (name, source) the frozen tags.json kept."""
    now = {}
    for j, r in enumerate(rows_now):
        now.setdefault((r["name"], r["source"]), j)
    return {
        i: now[(r["name"], r["source"])]
        for i, r in enumerate(rows_then)
        if (r["name"], r["source"]) in now
    }


def nulls(path: Path | None = None) -> Path:
    """Every null the notebook draws, for then and now, cached next to the harvest."""
    Xt, rt = load_then()
    Xn, rn = load_now(path)
    m = pair_index(rt, rn)
    pairs = {"then": PAIR, "now": (m[PAIR[0]], m[PAIR[1]])}
    out = {}
    for tag, X in (("then", Xt), ("now", Xn)):
        print(f"{tag}: random pairs, random queries, subsamples", flush=True)
        out[tag] = {
            "pairs": pair_null(X),
            "queries": query_null(X),
            "subsample": subsample_null(X, pairs[tag]),
        }
    f = (path or latest_now()).with_name(
        "nulls-" + (path or latest_now()).name.split("vectors-")[1].replace(".npz", ".json")
    )
    f.write_text(json.dumps(out))
    print(f"{f.name}  sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}")
    return f


def load_then() -> tuple[np.ndarray, list[dict]]:
    X = np.load(FROZEN / "vectors.npz")["X"].astype(np.float64)
    meta = json.loads((FROZEN / "tags.json").read_text())
    rows = [
        {"name": nm, "source": src, "tags": ", ".join(lb[:4])}
        for nm, src, lb in zip(meta["names"], meta["sources"], meta["labels"])
    ]
    return X, rows


def latest_now() -> Path | None:
    files = sorted(REPL.glob("vectors-*.npz"))
    return files[-1] if files else None


def load_now(path: Path | None = None) -> tuple[np.ndarray, list[dict]] | None:
    path = path or latest_now()
    if path is None or not path.exists():
        return None
    X = np.load(path)["X"].astype(np.float64)
    rows = json.loads(
        path.with_name(path.name.replace("vectors-", "meta-").replace(".npz", ".json")).read_text()
    )
    return X, rows


def _thumb_index() -> dict:
    """title/url/path -> (thumb, date, full title) from December's map, read-only."""
    idx: dict = {}
    f = MAPS / "map-2026-12-aug-themes.json"
    if not f.exists():
        return idx
    for p in json.loads(f.read_text())["points"]:
        info = {"thumb": p.get("thumb"), "date": p.get("d") or "", "title": p.get("t", "")}
        for key in (p.get("u"), p.get("p"), p.get("t", "")[:80]):
            if key:
                idx.setdefault(key, info)
    return idx


def harvest() -> Path:
    """tag_coherence.harvest's selection on today's store, part vectors skipped,
    plus the hover metadata the frozen tags.json never kept."""
    sys.path.insert(0, str(REPO))
    from ytk import store
    from ytk.vault import _get_brain_path

    sys.path.insert(0, str(REPO / "scripts"))
    from tag_coherence import parse_frontmatter_tags

    brain = _get_brain_path()
    notes = list((brain / "sources").rglob("*.md"))
    by_path: dict[str, list[str]] = {}
    for n_, note in enumerate(notes):
        tags = parse_frontmatter_tags(note.read_text(encoding="utf-8", errors="ignore"))
        if tags:
            by_path[str(note)] = tags
        if n_ % 500 == 0:
            print(f"frontmatter {n_}/{len(notes)}", flush=True)
    print(f"{len(by_path)} notes carry interest_tags", flush=True)
    thumbs = _thumb_index()

    vecs, rows = [], []
    vids = store._videos_collection().get(include=["embeddings", "metadatas"])
    for vid, emb, m in zip(vids["ids"], vids["embeddings"], vids["metadatas"]):
        if "#" in vid:
            continue
        tags = [t.strip() for t in str(m.get("tags", "")).split(",") if t.strip()]
        if not tags:
            continue
        name = str(m.get("title", m.get("video_id", "")))[:80]
        info = thumbs.get(m.get("url", "")) or thumbs.get(name) or {}
        d = str(m.get("date", ""))
        vecs.append(np.asarray(emb, dtype=np.float32))
        rows.append(
            {
                "name": name,
                "title": str(m.get("title", name)),
                "source": "youtube",
                "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else info.get("date", ""),
                "thumb": info.get("thumb"),
                "tags": ", ".join(tags[:4]),
            }
        )
    mem = store._memories_collection().get(include=["embeddings", "metadatas"])
    for mid, emb, m in zip(mem["ids"], mem["embeddings"], mem["metadatas"]):
        if "#" in mid:
            continue
        path = str(m.get("source_path", ""))
        tags = by_path.get(path)
        if not tags:
            continue
        rel = path[path.find("second-brain/") :] if "second-brain/" in path else path
        info = thumbs.get(rel) or thumbs.get(Path(path).stem[:80]) or {}
        vecs.append(np.asarray(emb, dtype=np.float32))
        rows.append(
            {
                "name": Path(path).stem[:80],
                "title": info.get("title") or Path(path).stem,
                "source": Path(path).parent.name,
                "date": info.get("date", ""),
                "thumb": info.get("thumb"),
                "tags": ", ".join(tags[:4]),
            }
        )
    X = unit(np.vstack(vecs).astype(np.float64)).astype(np.float32)
    REPL.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    out = REPL / f"vectors-{stamp}.npz"
    np.savez_compressed(out, X=X)
    meta = REPL / f"meta-{stamp}.json"
    meta.write_text(json.dumps(rows))
    for f in (out, meta):
        print(f"{f.name}  sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}")
    print(f"{len(X)} notes with vectors, {sum(1 for r in rows if r['thumb'])} with covers")
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["harvest"]:
        harvest()
    elif sys.argv[1:] == ["nulls"]:
        nulls()
    else:
        X, _ = load_then()
        print(json.dumps({k: v for k, v in claim(X).items() if k != "stats"}, indent=1))
