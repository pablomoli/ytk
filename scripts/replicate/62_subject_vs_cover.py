"""E62 re-asked: do saves alike in subject also have alike covers?

The verdict of section 62 as a function, claim(), on stored vectors only:
the subject vector (Qwen3 note vector) and the cover vector (SigLIP-2) of
every save that has both. No model loads here; collections are opened
without an embedding function.

    uv run --group figures python scripts/replicate/62_subject_vs_cover.py dump
    uv run --group figures python scripts/replicate/62_subject_vs_cover.py layouts
    uv run --group figures python scripts/replicate/62_subject_vs_cover.py growth-null

dump writes today's paired vectors and item rows, layouts refits both UMAPs
under the record's seed and six others, growth-null withholds as many saves
as are waiting for a cover vector. embed-pending is the one step that needs
SigLIP-2 and runs on the CUDA machine (see the section README's Later note).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SECTION = REPO / "docs" / "assets" / "62-subject-vs-cover"
OUT = Path.home() / ".ytk" / "replications" / "62-subject-vs-cover"
DAY = "2026-12-09"
VECTORS = OUT / f"vectors-{DAY}.npz"
ITEMS = OUT / f"items-{DAY}.json"
LAYOUTS = OUT / f"layouts-{DAY}.json"
GROWTH = OUT / f"growth-null-{DAY}.json"
PENDING = OUT / "covers-pending.npz"
GALAXY_MAP = Path.home() / ".ytk" / "replications" / "32-galaxy" / "map-2026-12-oct-themes.json"

K, SEED, NULLS = 15, 7, 200  # the record's values (scripts/two_spaces.py)
# Thresholds the verdict is judged by; record values in comments.
RATIO_MIN = 3.0  # observed / within-source null, record 5.5
DISAGREE_MIN = 0.75  # share of subject neighbors that are not cover neighbors, record 0.857
CREATOR_RATIO_MIN = 3.0  # YouTube, same-creator dropped, over chance, record 4.6

sys.path.insert(0, str(REPO))


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --- loading ---------------------------------------------------------------
def _collections():
    from ytk import store
    from ytk.store import _get_client, epoch_collection_name

    c = _get_client()
    return (
        store._visual_collection(),
        c.get_collection(epoch_collection_name("ytk_videos")),
        c.get_collection(epoch_collection_name("ytk_memories")),
    )


def _text_id(iid: str, note_path: str) -> tuple[str, str] | None:
    """The note vector's id and collection, paired exactly as two_spaces.py did."""
    if iid.startswith("yt:"):
        return iid[3:], "videos"
    if "second-brain/" not in note_path:
        return None
    rel = note_path.split("second-brain/")[1].removesuffix(".md").replace("/", "_")
    return "note_" + rel, "memories"


def _creator(iid: str, note_path: str, uploader: str) -> str:
    if uploader:
        return uploader
    m = re.match(r"(.+?)-\d{4}-\d{2}-\d{2}-", Path(note_path).name)
    return m.group(1) if m else ""


def harvest(extra: Path | None = None) -> dict:
    """Every save with both vectors, in visual-collection order (the record's
    order, verified item for item). `extra` adds covers embedded since."""
    vis, vids, mems = _collections()
    v = vis.get(include=["embeddings", "metadatas"])
    rows = list(zip(v["ids"], v["embeddings"], v["metadatas"], [False] * len(v["ids"])))
    if extra is not None and extra.exists():
        z = np.load(extra, allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        have = set(v["ids"])
        rows += [
            (i, e, m, True)
            for i, e, m in zip(meta["ids"], z["vectors"], meta["metadatas"])
            if i not in have
        ]
    paired = []
    for iid, emb, md, new in rows:
        t = _text_id(iid, md.get("note_path", ""))
        if t:
            paired.append((iid, np.asarray(emb, np.float32), md, t, new))

    def fetch(col, ids):
        out, metas = {}, {}
        for i in range(0, len(ids), 200):
            g = col.get(ids=ids[i : i + 200], include=["embeddings", "metadatas"])
            out.update({k: np.asarray(e, np.float32) for k, e in zip(g["ids"], g["embeddings"])})
            metas.update(dict(zip(g["ids"], g["metadatas"])))
        return out, metas

    tv, tmeta = fetch(vids, [t[0] for _, _, _, t, _ in paired if t[1] == "videos"])
    mv, mmeta = fetch(mems, [t[0] for _, _, _, t, _ in paired if t[1] == "memories"])
    tv |= mv
    tmeta |= mmeta
    paired = [r for r in paired if r[3][0] in tv]

    dated = {}
    if GALAXY_MAP.exists():
        for p in json.loads(GALAXY_MAP.read_text())["points"]:
            if p.get("u"):
                dated[p["u"]] = p.get("d") or ""
    items = []
    for iid, _, md, (tid, _), new in paired:
        tm = tmeta.get(tid) or {}
        img = md.get("image_path", "")
        items.append(
            {
                "id": iid,
                "kind": iid.split(":")[0],
                "title": md.get("title") or tm.get("title") or "",
                "url": md.get("url", ""),
                "thumb": img.split("second-brain/")[1] if "second-brain/" in img else "",
                "date": dated.get(md.get("url", ""), "")
                or str(tm.get("upload_date", "") or tm.get("date", "")),
                "creator": _creator(
                    iid, md.get("note_path", ""), str(tm.get("uploader", "") or "")
                ),
                "new": new,
            }
        )
    S = np.stack([tv[r[3][0]] for r in paired])
    C = np.stack([r[1] for r in paired])
    return {"items": items, "subject": S, "cover": C}


def load(path: Path = VECTORS, items: Path = ITEMS) -> dict:
    z = np.load(path)
    return {"items": json.loads(items.read_text()), "subject": z["subject"], "cover": z["cover"]}


# --- the claim -------------------------------------------------------------
def _unit(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def knn(X: np.ndarray, k: int = K, block: np.ndarray | None = None) -> np.ndarray:
    s = X @ X.T
    np.fill_diagonal(s, -9)
    if block is not None:
        s[block] = -9
    return np.argsort(-s, axis=1)[:, :k]


def overlap(a: np.ndarray, b: np.ndarray, k: int = K) -> np.ndarray:
    return np.array([len(set(x) & set(y)) for x, y in zip(a, b)]) / k


def claim(data: dict, k: int = K, nulls: int = NULLS, seed: int = SEED) -> dict:
    """Section 62's verdict: subject and cover agree on neighbors well above
    covers re-dealt within each source, still disagree on most of them, and
    the YouTube agreement survives dropping same-creator neighbors. The rng
    is consumed in two_spaces.py's order, so the record's nulls reproduce."""
    rng = np.random.default_rng(seed)
    kind = np.array([it["kind"] for it in data["items"]])
    S, C = _unit(data["subject"]), _unit(data["cover"])
    n = len(kind)
    ns, nc = knn(S, k), knn(C, k)
    obs = overlap(ns, nc, k)

    def null_mean(p):
        inv = np.empty(n, int)
        inv[p] = np.arange(n)
        return overlap(ns, inv[nc[p]], k).mean()

    def within():
        p = np.arange(n)
        for s in sorted(set(kind)):
            idx = np.where(kind == s)[0]
            p[idx] = rng.permutation(idx)
        return p

    null_w = np.array([null_mean(within()) for _ in range(nulls)])
    null_a = np.array([null_mean(rng.permutation(n)) for _ in range(nulls)])
    chance_src = float(sum(((kind == s).mean()) ** 2 for s in set(kind)))
    yi = np.where(kind == "yt")[0]
    up = np.array([data["items"][i]["creator"] for i in yi])
    same = up[:, None] == up[None, :]
    yt_all = float(overlap(knn(S[yi], k), knn(C[yi], k), k).mean())
    yt_cross = float(overlap(knn(S[yi], k, same), knn(C[yi], k, same), k).mean())
    yt_chance = k / len(yi)
    ratio = float(obs.mean() / null_w.mean())
    out = {
        "n": int(n),
        "k": k,
        "by_source": {s: int((kind == s).sum()) for s in sorted(set(kind))},
        "overlap_mean": float(obs.mean()),
        "overlap_zero_share": float((obs == 0).mean()),
        "null_within_source": null_w.tolist(),
        "null_any": null_a.tolist(),
        "ratio": ratio,
        "disagree": float(1 - obs.mean()),
        "cover_neighbors_same_source": float((kind[nc] == kind[:, None]).mean()),
        "subject_neighbors_same_source": float((kind[ns] == kind[:, None]).mean()),
        "same_source_chance": chance_src,
        "youtube_overlap": yt_all,
        "youtube_overlap_no_same_creator": yt_cross,
        "youtube_chance": yt_chance,
        "overlap": obs.tolist(),
        "subject_nn": ns.tolist(),
        "cover_nn": nc.tolist(),
    }
    out["clauses"] = {
        "agree above chance": bool(ratio >= RATIO_MIN and obs.mean() > null_w.max()),
        "still disagree on most": bool(out["disagree"] >= DISAGREE_MIN),
        "not one channel's template": bool(yt_cross >= CREATOR_RATIO_MIN * yt_chance),
    }
    out["holds"] = all(out["clauses"].values())
    return out


def record() -> dict:
    """The record's sidecar (numbers only, no ids) as the claim's shape."""
    r = json.loads((SECTION / "results.json").read_text())
    nw = np.asarray(r["null_within_source"])
    r["ratio"] = float(r["overlap_mean"] / nw.mean())
    r["disagree"] = 1 - r["overlap_mean"]
    r["cover_neighbors_same_source"] = r["look_neighbors_same_source"]
    r["clauses"] = {
        "agree above chance": bool(r["ratio"] >= RATIO_MIN and r["overlap_mean"] > nw.max()),
        "still disagree on most": bool(r["disagree"] >= DISAGREE_MIN),
        "not one channel's template": bool(
            r["youtube_overlap_no_same_creator"] >= CREATOR_RATIO_MIN * r["youtube_chance"]
        ),
    }
    r["holds"] = all(r["clauses"].values())
    return r


# --- nulls for drift -------------------------------------------------------
def pending_ids() -> list[str]:
    """Covers on disk with no vector yet, by iter_covers' id scheme, from
    file names alone (no note reads, no model)."""
    from ytk.visual import _vault

    src = _vault() / "second-brain" / "sources"
    ids = {
        f"yt:{p.name.removesuffix('-thumb.jpg')}"
        for p in (src / "youtube/thumbnails").glob("*-thumb.jpg")
    }
    for p in (src / "instagram/slides").glob("*-img-1.*"):
        ids.add("ig:" + re.sub(r"-img-1\.[^.]+$", "", p.name))
    ids |= {
        f"ig:{p.name.removesuffix('-thumb.jpg')}"
        for p in (src / "instagram/thumbnails").glob("*-thumb.jpg")
    }
    if (src / "tiktok/thumbnails").exists():
        ids |= {f"tt:{p.stem}" for p in (src / "tiktok/thumbnails").iterdir()}
    ids |= {f"pin:{p.name.removesuffix('-img.jpg')}" for p in (src / "pinterest").glob("*-img.jpg")}
    vis, _, _ = _collections()
    have = set(vis.get(include=[])["ids"])
    return sorted(ids - have)


def growth_null(data: dict, m: int, draws: int = 200, seed: int = 0) -> dict:
    """The claim's spread when m saves are withheld at random: how far the
    numbers move from which saves happen to be present, nothing else."""
    rng = np.random.default_rng(seed)
    n = len(data["items"])
    keep_n = n - m
    out = {
        "m": m,
        "draws": draws,
        "overlap_mean": [],
        "ratio": [],
        "zero_share": [],
        "youtube_no_same_creator": [],
    }
    for _ in range(draws):
        keep = np.sort(rng.choice(n, keep_n, replace=False))
        sub = {
            "items": [data["items"][i] for i in keep],
            "subject": data["subject"][keep],
            "cover": data["cover"][keep],
        }
        c = claim(sub, nulls=20, seed=int(rng.integers(1 << 31)))
        out["overlap_mean"].append(c["overlap_mean"])
        out["ratio"].append(c["ratio"])
        out["zero_share"].append(c["overlap_zero_share"])
        out["youtube_no_same_creator"].append(c["youtube_overlap_no_same_creator"])
    return out


def layouts(data: dict, seeds=(7, 0, 1, 2, 3, 4, 5)) -> dict:
    """Both UMAPs under the record's parameters, seed 7 first (the record's)."""
    import umap  # type: ignore[import-not-found]

    out = {}
    for name in ("subject", "cover"):
        X = _unit(data[name])
        out[name] = {}
        for s in seeds:
            xy = umap.UMAP(
                n_neighbors=K, min_dist=0.25, metric="cosine", random_state=s
            ).fit_transform(X)
            out[name][str(s)] = np.round(xy, 4).tolist()
            print(f"{name} seed {s}", flush=True)
    return out


# --- the CUDA step ---------------------------------------------------------
def embed_pending(vault: Path, out: Path) -> None:
    """SigLIP-2 over every cover on disk that the store lacks. Writes vectors
    plus the metadata harvest() needs; never writes to Chroma. Paths keep
    their second-brain/ suffix, which is all harvest() reads from them."""
    import os

    os.environ["OBSIDIAN_VAULT_PATH"] = str(vault)
    from ytk.visual import embed_images, iter_covers

    have = set(json.loads(Path(out.with_name("indexed-ids.json")).read_text()))
    items = [it for it in iter_covers() if it.item_id not in have and it.image_path.exists()]
    print(f"{len(items)} covers to embed", flush=True)
    vecs = embed_images([it.image_path for it in items])
    meta = {
        "ids": [it.item_id for it in items],
        "metadatas": [
            {
                "title": it.title,
                "url": it.url,
                "source": it.source,
                "image_path": str(it.image_path),
                "note_path": it.note_path,
            }
            for it in items
        ],
    }
    np.savez(out, vectors=np.asarray(vecs, np.float32), meta=json.dumps(meta))
    print(f"wrote {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "stage", choices=["dump", "layouts", "growth-null", "pending", "embed-pending", "sha"]
    )
    ap.add_argument("--vault", type=Path)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "dump":
        d = harvest()
        np.savez(VECTORS, subject=d["subject"], cover=d["cover"])
        ITEMS.write_text(json.dumps(d["items"]))
        c = claim(d)
        rec = json.loads((SECTION / "results.json").read_text())
        same = (
            np.allclose(c["overlap"], rec["overlap"])
            if len(c["overlap"]) == len(rec["overlap"])
            else False
        )
        print(
            f"{c['n']} saves, overlap {c['overlap_mean']:.4f}, item-for-item equal to the record: {same}"
        )
        print("nulls equal:", np.allclose(c["null_within_source"], rec["null_within_source"]))
        vis, _, _ = _collections()
        (OUT / "indexed-ids.json").write_text(json.dumps(sorted(vis.get(include=[])["ids"])))
    elif args.stage == "pending":
        p = pending_ids()
        (OUT / f"pending-{DAY}.json").write_text(json.dumps(p))
        print(len(p), "covers on disk without a vector")
    elif args.stage == "layouts":
        LAYOUTS.write_text(json.dumps(layouts(load())))
    elif args.stage == "growth-null":
        m = len(json.loads((OUT / f"pending-{DAY}.json").read_text()))
        GROWTH.write_text(json.dumps(growth_null(load(), m)))
        print("wrote", GROWTH)
    elif args.stage == "embed-pending":
        embed_pending(args.vault, OUT / PENDING.name)
    if args.stage in ("dump", "layouts", "growth-null", "pending", "sha"):
        for f in sorted(OUT.glob("*")):
            print(f"{sha256(f)[:8]}  {f.name}")


if __name__ == "__main__":
    main()
