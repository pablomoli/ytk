"""Section 12 re-asked: is the vault's embedding space still a cone, not a ball?

Reads stored vectors only (Chroma via the client, never an embedding
function) and the vault's frontmatter tags. Writes derived inputs under
~/.ytk/replications/12-embedding-geometry/ and nothing else.

    uv run --group figures python scripts/replicate/12_embedding_geometry.py harvest
    uv run --group figures python scripts/replicate/12_embedding_geometry.py nulls
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

THEN_DIR = REPO / "docs" / "assets" / "10-tag-coherence"
AUG_DIR = REPO / "docs" / "assets" / "17-corpus-growth"
RECORD = REPO / "docs" / "assets" / "12-embedding-geometry" / "results.json"
OUT = Path.home() / ".ytk" / "replications" / "12-embedding-geometry"
NOW_VECTORS = OUT / "vectors-2026-12-09.npz"
NOW_ITEMS = OUT / "items-2026-12-09.json"
NULLS = OUT / "nulls-2026-12-09.json"
MAPS = Path.home() / ".ytk" / "replications" / "32-galaxy"
MIN_NOTES = 6  # tag_coherence.MIN_NOTES: the record's 69 tags
SEED = 20260728  # the record's seed

# The claim's bars, chosen here and stated in the notebook: the offset must sit
# far outside isotropy, it must carry the centroid similarity (centering takes it
# to orthogonality), and what remains must not collapse onto a few directions.
BAR_CONE_RATIO = 5.0  # ||mean|| / isotropic expectation
BAR_RAW_CENTROID = 0.5  # median tag-centroid cosine as stored
BAR_CEN_CENTROID = 0.1  # |median| after centering
BAR_PR = 50.0  # participation ratio of the centered cloud
BAR_TOP1 = 0.10  # share of variance in the top component


def unit(M: np.ndarray) -> np.ndarray:
    return M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-12)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip(X: np.ndarray, k: int) -> np.ndarray:
    """Center, then remove the top k principal directions (k=0: centering only)."""
    Xc = X - X.mean(0)
    if k > 0:
        _, _, Vt = np.linalg.svd(Xc, full_matrices=False)
        Xc = Xc - (Xc @ Vt[:k].T) @ Vt[:k]
    return unit(Xc)


def spectrum(X: np.ndarray) -> np.ndarray:
    sv = np.linalg.svd(X - X.mean(0), compute_uv=False) ** 2
    return sv / sv.sum()


def participation(ev: np.ndarray) -> float:
    return float(ev.sum() ** 2 / (ev**2).sum())


def tag_index(labels: list[list[str]]) -> dict[str, list[int]]:
    from collections import Counter

    counts = Counter(t for ts in labels for t in ts)
    keep = sorted([t for t, c in counts.items() if c >= MIN_NOTES], key=lambda t: -counts[t])
    return {t: [i for i, ts in enumerate(labels) if t in ts] for t in keep}


def centroid_cos(M: np.ndarray, idx: dict[str, list[int]]) -> np.ndarray:
    C = unit(np.array([M[i].mean(0) for i in idx.values()]))
    S = C @ C.T
    return S[np.triu_indices(len(C), k=1)]


def cone_stats(X: np.ndarray, idx: dict[str, list[int]] | None = None) -> dict:
    """Every quantity the verdict reads, on one corpus. Cheap: one SVD."""
    n, d = X.shape
    mu = X.mean(0)
    norm = float(np.linalg.norm(mu))
    e1 = mu / norm
    ax = X @ e1
    G = X @ X.T
    iu = np.triu_indices(n, k=1)
    Xc = unit(X - mu)
    ev = spectrum(X)
    out = {
        "n": int(n),
        "dim": int(d),
        "mean_norm": norm,
        "mean_norm_isotropic": float(1 / np.sqrt(n)),
        "cone_ratio": float(norm * np.sqrt(n)),
        "mean_pair_cos": float(G[iu].mean()),
        "mean_pair_cos_centered": float((Xc @ Xc.T)[iu].mean()),
        "median_angle_deg": float(np.degrees(np.arccos(np.clip(np.median(ax), -1, 1)))),
        "participation": participation(ev),
        "top1": float(ev[0]),
        "cum30": float(ev[:30].sum()),
        "cum100": float(ev[:100].sum()),
    }
    if idx:
        out["n_tags"] = len(idx)
        out["centroid_raw_median"] = float(np.median(centroid_cos(X, idx)))
        out["centroid_cen_median"] = float(np.median(centroid_cos(Xc, idx)))
    return out


def claim(X: np.ndarray, labels: list[list[str]]) -> dict:
    """Section 12's verdict as a function: the corpus is offset far beyond
    isotropy (a cone), that offset is what makes tags look alike (centered,
    they are orthogonal), and behind it the cloud is high-dimensional."""
    s = cone_stats(X, tag_index(labels))
    checks = {
        "cone": s["cone_ratio"] > BAR_CONE_RATIO,
        "offset carries similarity": s["centroid_raw_median"] > BAR_RAW_CENTROID
        and abs(s["centroid_cen_median"]) < BAR_CEN_CENTROID,
        "high-dimensional behind it": s["participation"] > BAR_PR and s["top1"] < BAR_TOP1,
    }
    return {**s, "checks": checks, "holds": all(checks.values())}


def tag_z(M: np.ndarray, idx: dict[str, list[int]], draws: int = 300, seed: int = SEED) -> dict:
    """Per-tag observed mean pair cosine against size-matched random note sets."""
    rng = np.random.default_rng(seed)

    def mp(S):
        k = len(S)
        return float((S.sum() - np.trace(S)) / (k * (k - 1)))

    cache: dict[int, tuple[float, float]] = {}
    out = {}
    for t, i in idx.items():
        k = len(i)
        if k not in cache:
            ds = [
                mp(M[p] @ M[p].T)
                for p in (rng.choice(len(M), size=k, replace=False) for _ in range(draws))
            ]
            cache[k] = (float(np.mean(ds)), float(np.std(ds)))
        m, s = cache[k]
        obs = mp(M[i] @ M[i].T)
        out[t] = {"n": k, "obs": obs, "null": m, "z": (obs - m) / s if s > 0 else 0.0}
    return out


def cone_basis(X: np.ndarray) -> np.ndarray:
    """First axis is the shared direction; then the top two of what is left."""
    mu = X.mean(0)
    e1 = mu / np.linalg.norm(mu)
    R = X - np.outer(X @ e1, e1)
    _, _, Vt = np.linalg.svd(R - R.mean(0), full_matrices=False)
    return np.vstack([e1, Vt[0], Vt[1]])


def load_then() -> tuple[np.ndarray, dict]:
    X = np.load(THEN_DIR / "vectors.npz")["X"].astype(np.float64)
    return unit(X), json.loads((THEN_DIR / "tags.json").read_text())


def load_aug() -> tuple[np.ndarray, dict]:
    X = np.load(AUG_DIR / "vectors-fresh.npz")["X"].astype(np.float64)
    return unit(X), json.loads((AUG_DIR / "tags-fresh.json").read_text())


def load_now() -> tuple[np.ndarray, dict] | None:
    if not NOW_VECTORS.exists():
        return None
    X = np.load(NOW_VECTORS)["X"].astype(np.float64)
    return unit(X), json.loads(NOW_ITEMS.read_text())


def harvest() -> None:
    """The record's join (tag_coherence.harvest) on today's store, read-only.
    Collections are opened without an embedding function, so no model loads.
    Retrieval-only part vectors ('#' in the id) are skipped: they did not exist
    when the record was captured."""
    from tag_coherence import parse_frontmatter_tags

    from ytk.store import _get_client, epoch_collection_name
    from ytk.vault import _get_brain_path

    OUT.mkdir(parents=True, exist_ok=True)
    brain = _get_brain_path()
    vault = brain.parent
    by_path: dict[str, list[str]] = {}
    for note in (brain / "sources").rglob("*.md"):
        tags = parse_frontmatter_tags(note.read_text(encoding="utf-8", errors="ignore"))
        if tags:
            by_path[str(note)] = tags

    thumbs: dict[str, str] = {}
    mp = MAPS / "map-2026-12-aug-themes.json"
    if mp.exists():
        for p in json.loads(mp.read_text())["points"]:
            if p.get("thumb"):
                for key in (p.get("u"), p.get("p")):
                    if key:
                        thumbs[key] = p["thumb"]

    client = _get_client()
    vecs, items = [], []
    skipped_parts = 0
    vids = client.get_collection(epoch_collection_name("ytk_videos")).get(
        include=["embeddings", "metadatas"]
    )
    for vid, emb, m in zip(vids["ids"], vids["embeddings"], vids["metadatas"]):
        tags = [t.strip() for t in str(m.get("tags", "")).split(",") if t.strip()]
        if not tags:
            continue
        if "#" in vid:
            skipped_parts += 1
            continue
        d = str(m.get("date", ""))
        vecs.append(np.asarray(emb, dtype=np.float32))
        items.append(
            {
                "labels": tags,
                "title": str(m.get("title", "")),
                "source": "youtube",
                "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else "",
                "ingested": str(m.get("ingested_at", ""))[:10],
                "url": str(m.get("url", "")),
                "thumb": thumbs.get(str(m.get("url", ""))),
            }
        )
    mem = client.get_collection(epoch_collection_name("ytk_memories")).get(
        include=["embeddings", "metadatas"]
    )
    for mid, emb, m in zip(mem["ids"], mem["embeddings"], mem["metadatas"]):
        path = str(m.get("source_path", ""))
        tags = by_path.get(path)
        if not tags:
            continue
        if "#" in mid:
            skipped_parts += 1
            continue
        rel = path[len(str(vault)) + 1 :] if path.startswith(str(vault)) else path
        vecs.append(np.asarray(emb, dtype=np.float32))
        items.append(
            {
                "labels": tags,
                "title": str(m.get("title") or Path(path).stem),
                "source": Path(path).parent.name,
                "date": "",
                "ingested": str(m.get("ingested_at", ""))[:10],
                "url": str(m.get("url", "")),
                "thumb": thumbs.get(rel) or thumbs.get(str(m.get("url", ""))),
            }
        )
    X = unit(np.vstack(vecs).astype(np.float64)).astype(np.float32)
    np.savez_compressed(NOW_VECTORS, X=X)
    NOW_ITEMS.write_text(json.dumps({"items": items, "skipped_parts": skipped_parts}))
    print(f"{len(X)} notes, {skipped_parts} part vectors skipped")
    for f in (NOW_VECTORS, NOW_ITEMS):
        print(f"{f.name}  sha256 {sha(f)}")


def match(A: np.ndarray, B: np.ndarray, tol: float = 0.9999) -> np.ndarray:
    """For each row of A, the row of B holding the same vector, or -1.
    Identity by vector, not title: the record kept 80-char names only."""
    S = A @ B.T
    j = S.argmax(1)
    return np.where(S[np.arange(len(A)), j] >= tol, j, -1)


def nulls(draws: int = 200) -> None:
    """Everything resampling alone produces, written once so the notebook
    opens in seconds:
      - today's corpus subsampled to the record's n (then sits inside this
        if nothing but the sample changed)
      - an isotropic cloud at the same n and dimension (what a ball gives)
      - the corpus as of each ingest date, and today's corpus subsampled to
        that date's n (does the cone open with time or only with n?)"""
    rng = np.random.default_rng(SEED)
    Xt, mt = load_then()
    now = load_now()
    assert now is not None, "run harvest first"
    Xn, mn = now
    labels_n = [it["labels"] for it in mn["items"]]
    n_then = len(Xt)

    sub = []
    for _ in range(draws):
        p = rng.choice(len(Xn), size=n_then, replace=False)
        sub.append(cone_stats(Xn[p], tag_index([labels_n[i] for i in p])))

    iso = []
    pair_iso = None
    for b in range(draws // 4):
        Y = unit(rng.normal(size=Xt.shape))
        s = cone_stats(Y)
        iso.append({k: s[k] for k in ("mean_norm", "cone_ratio", "participation", "top1")})
        if b == 0:
            G = Y @ Y.T
            pair_iso = rng.choice(G[np.triu_indices(len(Y), 1)], size=8000, replace=False)
    iso_ev = spectrum(unit(rng.normal(size=Xt.shape)))[:200]

    dates = sorted({it["ingested"] for it in mn["items"] if it["ingested"]})
    ing = np.array([it["ingested"] or "0000" for it in mn["items"]])
    cuts = [d for d in dates if (ing <= d).sum() >= 48]
    if len(cuts) > 40:
        cuts = [cuts[round(i)] for i in np.linspace(0, len(cuts) - 1, 40)]
    mu_final = Xn.mean(0)
    mu_final /= np.linalg.norm(mu_final)
    growth = []
    for d in cuts:
        keep = np.where(ing <= d)[0]
        s = cone_stats(Xn[keep])
        mu = Xn[keep].mean(0)
        band = []
        for _ in range(30):
            p = rng.choice(len(Xn), size=len(keep), replace=False)
            band.append(cone_stats(Xn[p]))
        growth.append(
            {
                "date": d,
                **s,
                "axis_to_today_deg": float(
                    np.degrees(np.arccos(np.clip(mu @ mu_final / np.linalg.norm(mu), -1, 1)))
                ),
                "band": {
                    k: [float(np.percentile([b[k] for b in band], q)) for q in (2.5, 50, 97.5)]
                    for k in ("mean_norm", "participation", "median_angle_deg", "mean_pair_cos")
                },
            }
        )
    NULLS.write_text(
        json.dumps(
            {
                "draws": draws,
                "seed": SEED,
                "subsample_now_at_then_n": sub,
                "isotropic": iso,
                "isotropic_pairs": [round(float(v), 4) for v in pair_iso],
                "isotropic_spectrum": [float(v) for v in iso_ev],
                "growth": growth,
            }
        )
    )
    print(f"{NULLS.name}  sha256 {sha(NULLS)}")


if __name__ == "__main__":
    {"harvest": harvest, "nulls": nulls}[sys.argv[1]]()
