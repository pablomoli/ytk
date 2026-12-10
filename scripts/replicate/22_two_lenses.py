"""E22 re-asked: two lenses on one corpus, on the record's themes and on today's.

The Gemma side cannot move: its fingerprints were frozen at 568 notes on
2026-08-02 and recomputing them needs the model. What can move is everything
the Qwen side holds: the store's vectors, the notes still present, and the
production themes. This script aligns the frozen fingerprints to a themed
snapshot exactly as scripts/plot_two_lenses.py did, and states the section's
verdict as a function, claim(), that returns its measures and whether it holds.

    uv run --group figures python scripts/replicate/22_two_lenses.py dump
    uv run --group figures python scripts/replicate/22_two_lenses.py null --draws 40
    uv run --group figures python scripts/replicate/22_two_lenses.py record
    uv run --group figures python scripts/replicate/22_two_lenses.py null-record --draws 40

dump writes the aligned universes (then = the record's 08-08 snapshot, now =
the latest snapshot) to ~/.ytk/replications/22-two-lenses/; null writes the
reseed-and-resample spread of every measure. Reads stored vectors only; never
loads a model (collections are opened without an embedding function).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SAE = REPO / "docs" / "assets" / "18-sae-fingerprints"
SECTION = REPO / "docs" / "assets" / "22-two-lenses"
OUT = Path.home() / ".ytk" / "replications" / "22-two-lenses"
INTEREST = Path.home() / ".ytk" / "interest"
MAPS = Path.home() / ".ytk" / "replications" / "32-galaxy"
THEN_SNAPSHOT = INTEREST / "snapshot-20260808T025340Z.json"
MAX_CHARS = 2000  # sae_batch.py's sha window
PREPS = ("log-center-l2", "log-l2", "l2")
POOLINGS = ("sum", "max")

# Record thresholds the claim is judged by (section 22, 2026-08-08).
PURITY_GAP_MIN = 0.15  # record gap 0.949 - 0.718 = 0.231
TRIPLET_MIN = 0.55  # chance 0.5, record 0.644

sys.path.insert(0, str(REPO))


# --- alignment -------------------------------------------------------------
def _store_rows():
    """Every video and memory row with its vector, keyed the note_texts() way.
    Opens collections without an embedding function so no model loads."""
    from ytk.store import _get_client, epoch_collection_name

    client = _get_client()
    out = {}
    vids = client.get_collection(epoch_collection_name("ytk_videos")).get(
        include=["embeddings", "metadatas", "documents"]
    )
    for vid, emb, meta, doc in zip(
        vids["ids"], vids["embeddings"], vids["metadatas"], vids["documents"]
    ):
        if "#" in vid:
            continue
        key = str(meta.get("title", meta.get("video_id", "")))[:80]
        out[key] = {
            "id": str(meta.get("video_id", "")) or vid,
            "text": doc or "",
            "src": "youtube/web",
            "title": str(meta.get("title", "")),
            "url": str(meta.get("url", "")),
            "date": str(meta.get("date", "") or meta.get("upload_date", "")),
            "emb": np.asarray(emb, dtype=np.float32),
        }
    mem = client.get_collection(epoch_collection_name("ytk_memories")).get(
        include=["embeddings", "metadatas", "documents"]
    )
    for mid, emb, meta, doc in zip(
        mem["ids"], mem["embeddings"], mem["metadatas"], mem["documents"]
    ):
        if "#" in mid:
            continue
        path = str(meta.get("source_path", ""))
        if not path:
            continue
        src = "instagram" if "/instagram/" in path else "youtube/web"
        out[Path(path).stem[:80]] = {
            "id": mid,
            "text": doc or "",
            "src": src,
            "title": Path(path).stem,
            "url": str(meta.get("url", "")),
            "date": str(meta.get("date", "") or meta.get("ingested_at", ""))[:10],
            "emb": np.asarray(emb, dtype=np.float32),
            "path": path,
        }
    return out


def _map_index(path: Path) -> dict:
    """Map points keyed the same way: title[:80] for YouTube, file stem for the rest.
    Positions are the content-only layout (cx, cy), the one /map draws for notes."""
    if not path.exists():
        return {}
    m = json.loads(path.read_text())
    idx = {}
    for p in m["points"]:
        if p.get("c") == "youtube":
            idx.setdefault(p["t"][:80], p)
        if p.get("p"):
            idx.setdefault(Path(p["p"]).stem[:80], p)
    return idx


def align(snapshot: Path, rows: dict) -> dict:
    manifest = json.loads((SAE / "manifest.json").read_text())["notes"]
    snap = json.loads(snapshot.read_text())
    theme_of = {nid: th["label"] for th in snap["themes"] for nid in th["note_ids"]}
    themed_ids = set(theme_of)
    m_then = _map_index(MAPS / "map-2026-08-11.json")
    m_now = _map_index(MAPS / "map-2026-12-oct-themes.json")
    keep, drift, gone = [], 0, 0
    for r in manifest:
        if r.get("skipped"):
            continue
        hit = rows.get(r["name"])
        if hit is None:
            gone += 1
            continue
        if hit["id"] not in theme_of:
            continue
        sha = hashlib.sha256(hit["text"][:MAX_CHARS].encode()).hexdigest()[:12]
        drift += sha != r["sha256"]
        pt, pn = m_then.get(r["name"]), m_now.get(r["name"])
        keep.append(
            {
                "row": int(r["i"]),
                "id": hit["id"],
                "name": r["name"],
                "src": hit["src"],
                "theme": theme_of[hit["id"]],
                "sha_ok": sha == r["sha256"],
                "title": (pn or pt or {}).get("t") or hit["title"],
                "url": (pn or pt or {}).get("u") or hit["url"],
                "date": (pn or pt or {}).get("d") or hit["date"],
                "thumb": (pn or pt or {}).get("thumb"),
                "xy_then": [pt["cx"], pt["cy"]] if pt and "cx" in pt else None,
                "xy_now": [pn["cx"], pn["cy"]] if pn and "cx" in pn else None,
            }
        )
    Q = np.stack([rows[k["name"]]["emb"] for k in keep])
    return {
        "snapshot": snapshot.name,
        "snapshot_at": snap["generated_at"][:10],
        "themed": len(themed_ids),
        "n_themes": len(snap["themes"]),
        "fingerprinted": sum(not r.get("skipped") for r in manifest),
        "fingerprints_gone": gone,
        "content_drift": drift,
        "notes": keep,
        "Q": Q,
    }


def save_universe(u: dict, name: str) -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {k: v for k, v in u.items() if k != "Q"}
    jp, npz = OUT / f"universe-{name}.json", OUT / f"universe-{name}.npz"
    jp.write_text(json.dumps(meta, indent=1))
    np.savez_compressed(npz, Q=u["Q"])
    return [jp, npz]


def load_universe(name: str) -> dict | None:
    jp, npz = OUT / f"universe-{name}.json", OUT / f"universe-{name}.npz"
    if not (jp.exists() and npz.exists()):
        return None
    u = json.loads(jp.read_text())
    u["Q"] = np.load(npz)["Q"]
    return u


_FP: dict[str, np.ndarray] = {}


def fingerprints(pooling: str = "sum") -> np.ndarray:
    if pooling not in _FP:
        _FP[pooling] = np.load(SAE / "fingerprints.npz")[pooling].astype(np.float32)
    return _FP[pooling]


# --- the two spaces --------------------------------------------------------
def gemma_space(F: np.ndarray, prep: str = "log-center-l2"):
    """The record's primary is log-center-l2: log1p, remove the corpus voice
    (cone), L2. The other two are the variants the record compared."""
    L = np.log1p(F)
    if prep == "log-center-l2":
        X = L - L.mean(0, keepdims=True)
    elif prep == "log-l2":
        X = L
    elif prep == "l2":
        X = F.copy()
    else:
        raise ValueError(prep)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9), L


def kmeans(X: np.ndarray, k: int, seed: int = 0) -> np.ndarray:
    """Production cluster_embeddings with the seed exposed (seed 0 is production)."""
    from sklearn.cluster import KMeans

    return KMeans(n_clusters=k, random_state=seed, n_init=10).fit_predict(X)


def purity(labels: np.ndarray, srcs: list[str]) -> float:
    tot = 0
    for c in set(labels.tolist()):
        idx = np.where(labels == c)[0]
        tot += Counter(srcs[j] for j in idx).most_common(1)[0][1]
    return tot / len(labels)


def claim(
    u: dict,
    pooling: str = "sum",
    prep: str = "log-center-l2",
    seed: int = 0,
    subset: np.ndarray | None = None,
    with_labels: bool = False,
) -> dict:
    """Section 22's verdict as a function. It holds when (1) the SAE lens sorts by
    medium far more than the themes do (purity gap >= 0.15), (2) the SAE
    partition agrees with the themes less than a within-Qwen recluster does yet
    above its shuffled null, and (3) the two geometries agree on triplets well
    above chance (>= 0.55). Seed 0 on the full universe is the record's run."""
    from sklearn.metrics import adjusted_rand_score

    from ytk.config import load_config
    from ytk.synthesis import choose_k

    notes = u["notes"]
    idx = np.arange(len(notes)) if subset is None else np.asarray(subset)
    rows = [notes[i]["row"] for i in idx]
    srcs = [notes[i]["src"] for i in idx]
    themes = [notes[i]["theme"] for i in idx]
    X, _ = gemma_space(fingerprints(pooling)[rows], prep)
    Q = u["Q"][idx]
    Qn = Q / np.linalg.norm(Q, axis=1, keepdims=True)
    k = choose_k(len(idx), load_config().interest)
    glab = kmeans(X, k, seed)
    qorder = sorted(set(themes))
    qlab = np.array([qorder.index(t) for t in themes])
    relab = kmeans(Qn, k, seed)
    cross = adjusted_rand_score(glab, qlab)
    ceiling = adjusted_rand_score(relab, qlab)
    rng = np.random.default_rng(seed)
    nulls = np.array([adjusted_rand_score(rng.permutation(glab), qlab) for _ in range(200)])
    tri = rng.integers(0, len(idx), size=(20000, 3))
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 0] != tri[:, 2]) & (tri[:, 1] != tri[:, 2])]
    a, b, c = tri.T
    qp = np.einsum("ij,ij->i", Qn[a], Qn[b]) > np.einsum("ij,ij->i", Qn[a], Qn[c])
    gp = np.einsum("ij,ij->i", X[a], X[b]) > np.einsum("ij,ij->i", X[a], X[c])
    triplet = float((qp == gp).mean())
    pg, pq = purity(glab, srcs), purity(qlab, srcs)
    base = Counter(srcs).most_common(1)[0][1] / len(srcs)
    null_hi = float(np.quantile(nulls, 0.95))
    clauses = {
        "voice": pg - pq >= PURITY_GAP_MIN,
        "distinct": null_hi < cross < ceiling,
        "geometry": triplet >= TRIPLET_MIN,
    }
    out = {
        "n": len(idx),
        "k": int(k),
        "n_themes": len(qorder),
        "instagram_share": float(np.mean([s == "instagram" for s in srcs])),
        "purity_gemma": pg,
        "purity_qwen": pq,
        "purity_base": base,
        "purity_gap": pg - pq,
        "ari_cross": float(cross),
        "ari_ceiling": float(ceiling),
        "ari_null": float(nulls.mean()),
        "ari_null_hi": null_hi,
        "triplet": triplet,
        "clauses": clauses,
        "holds": all(clauses.values()),
    }
    if with_labels:
        out["glab"] = glab.tolist()
        out["qlab"] = qlab.tolist()
        out["qorder"] = qorder
    return out


def _named_features() -> dict[int, tuple[str, bool]]:
    """Token-probed 18.x names first, then the record's Neuronpedia auto-names
    (auto=True: unprobed hypotheses)."""
    names: dict[int, tuple[str, bool]] = {}

    def harvest(obj):
        if isinstance(obj, dict):
            if "index" in obj and obj.get("name"):
                try:
                    names.setdefault(int(obj["index"]), (str(obj["name"]).strip(), False))
                except (TypeError, ValueError):
                    pass
            for v in obj.values():
                harvest(v)
        elif isinstance(obj, list):
            for v in obj:
                harvest(v)

    for f in ("tag-regions.json", "cone-features.json", "road-diffs.json"):
        harvest(json.loads((SAE / f).read_text()))
    for k, v in json.loads((SECTION / "feature-names.json").read_text()).items():
        names.setdefault(int(k), (v, True))
    return names


def _short(name: str, n: int = 32) -> str:
    for lead in (
        "terms related to ",
        "words and phrases related to ",
        "references to ",
        "phrases related to ",
    ):
        if name.lower().startswith(lead):
            name = name[len(lead) :]
    if len(name) <= n:
        return name
    return name[:n].rsplit(" ", 1)[0] + "…"


def voice_labels(u: dict, glab: list[int], pooling: str = "sum") -> dict[int, dict]:
    """Name each SAE cluster. A cluster whose top-8 differential features share
    3+ with a record cluster inherits the record's hand label; otherwise it is
    named by its strongest named feature, marked * when that name is unprobed."""
    rec = json.loads((SECTION / "two-lenses.json").read_text())
    rec_top = {int(c["cluster"]): {f["index"] for f in c["top_features"]} for c in rec["clusters"]}
    rec_lab = {int(k): v for k, v in rec["cluster_labels"].items()}
    names = _named_features()
    rows = [n["row"] for n in u["notes"]]
    L = np.log1p(fingerprints(pooling)[rows])
    sd = L.std(0) + 1e-9
    g = np.asarray(glab)
    out = {}
    for c in sorted(set(g.tolist())):
        inside = g == c
        z = (L[inside].mean(0) - L[~inside].mean(0)) / sd
        top = [int(i) for i in np.argsort(-z)[:8]]
        best, overlap = None, 0
        for rc, feats in rec_top.items():
            o = len(feats & set(top))
            if o > overlap:
                best, overlap = rc, o
        feats = [
            {
                "index": i,
                "z": round(float(z[i]), 2),
                "name": names.get(i, (None, False))[0],
                "auto": names.get(i, (None, False))[1],
            }
            for i in top
        ]
        if best is not None and overlap >= 3:
            label, how = rec_lab[best], f"record cluster, {overlap}/8 features shared"
        else:
            named = next((f for f in feats if f["name"]), None)
            label = (
                (_short(named["name"]) + ("*" if named["auto"] else ""))
                if named
                else f"unnamed feature {top[0]}"
            )
            how = "strongest named feature"
        out[c] = {"label": label, "how": how, "features": feats, "n": int(inside.sum())}
    return out


MEASURES = ("purity_gemma", "purity_qwen", "purity_gap", "ari_cross", "ari_ceiling", "triplet")


def null_draws(
    u: dict, draws: int, frac: float = 0.9, start: int = 1, base: np.ndarray | None = None
) -> list[dict]:
    """The spread a reseed plus a 90% resample of the same notes produces:
    what the claim's numbers do when nothing but chance changes."""
    rng = np.random.default_rng(12345)
    out, t0 = [], time.time()
    pool = np.arange(len(u["notes"])) if base is None else np.asarray(base)
    for d in range(draws):
        sub = np.sort(rng.choice(pool, size=round(frac * len(pool)), replace=False))
        c = claim(u, seed=start + d, subset=sub)
        out.append({m: c[m] for m in MEASURES} | {"seed": start + d, "holds": c["holds"]})
        el = time.time() - t0
        print(
            f"  {d + 1}/{draws}  {el:5.0f}s  ~{el / (d + 1) * (draws - d - 1):4.0f}s left",
            flush=True,
        )
    return out


def profile_scores() -> list[dict]:
    """Every scored snapshot (quarantine excluded, as the record did), with its
    eval cohort so a cohort change is visible rather than averaged over."""
    out = []
    for f in sorted(INTEREST.glob("snapshot-*.json")):
        d = json.loads(f.read_text())
        ps = d.get("profile_score") or {}
        if ps.get("score") is None:
            continue
        cohort = hashlib.sha256(
            json.dumps(
                [sorted(ps.get("positive_ids", [])), sorted(ps.get("negative_ids", []))]
            ).encode()
        ).hexdigest()[:8]
        out.append(
            {
                "ts": f.name[9:24],
                "date": f"{f.name[9:13]}-{f.name[13:15]}-{f.name[15:17]}",
                "n": d["note_count"],
                "score": float(ps["score"]),
                "cohort": cohort,
            }
        )
    return out


RECORD = OUT / "record-subset.json"


def record_subset_ids() -> dict:
    """The record's own 532 notes. plot_two_lenses.align() keyed memories by file
    stem with the last store row winning; where that row was a chunk ("id#n"), the
    id missed the snapshot and the note dropped out. Replaying that keying on
    today's store recovers the record's universe exactly (532 notes, 210 Instagram)."""
    from ytk.store import _get_client, epoch_collection_name

    last: dict[str, str] = {}
    mem = (
        _get_client()
        .get_collection(epoch_collection_name("ytk_memories"))
        .get(include=["metadatas"])
    )
    for mid, meta in zip(mem["ids"], mem["metadatas"]):
        path = str(meta.get("source_path", ""))
        if path:
            last[Path(path).stem[:80]] = mid
    u = load_universe("then")
    assert u is not None, "run dump first"
    keep = [n["id"] for n in u["notes"] if "#" not in last.get(n["name"], "")]
    dropped = [n["title"] for n in u["notes"] if "#" in last.get(n["name"], "")]
    return {"ids": keep, "dropped": dropped}


def record_index(u: dict) -> np.ndarray | None:
    """Positions of the record's notes inside a universe, or None before `record` ran."""
    if not RECORD.exists():
        return None
    ids = set(json.loads(RECORD.read_text())["ids"])
    return np.array([i for i, n in enumerate(u["notes"]) if n["id"] in ids])


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dump")
    nl = sub.add_parser("null")
    nl.add_argument("--draws", type=int, default=40)
    sub.add_parser("sha")
    sub.add_parser("record")
    nr = sub.add_parser("null-record")
    nr.add_argument("--draws", type=int, default=40)
    a = ap.parse_args()
    if a.cmd == "dump":
        rows = _store_rows()
        latest = INTEREST / "latest.json"
        for name, snap in (("then", THEN_SNAPSHOT), ("now", latest)):
            u = align(snap, rows)
            for p in save_universe(u, name):
                print(p.name, sha(p)[:8])
            print(
                f"{name}: {len(u['notes'])} notes of {u['themed']} themed / {u['fingerprinted']} "
                f"fingerprinted; {u['content_drift']} drifted, {u['fingerprints_gone']} gone"
            )
    elif a.cmd == "null":
        res = {}
        for name in ("then", "now"):
            u = load_universe(name)
            assert u is not None, "run dump first"
            print(f"null on {name}: {a.draws} draws")
            res[name] = null_draws(u, a.draws)
        p = OUT / "null-reseed-resample.json"
        p.write_text(json.dumps({"frac": 0.9, "draws": a.draws, "null": res}, indent=1))
        print(p.name, sha(p)[:8])
    elif a.cmd == "record":
        r = record_subset_ids()
        RECORD.write_text(json.dumps(r, indent=1))
        print(f"{len(r['ids'])} record notes, {len(r['dropped'])} dropped by the August keying")
        print(RECORD.name, sha(RECORD)[:8])
    elif a.cmd == "null-record":
        res = {}
        for name in ("then", "now"):
            u = load_universe(name)
            assert u is not None, "run dump first"
            base = record_index(u)
            assert base is not None, "run record first"
            print(f"null on {name}, record's {len(base)} notes: {a.draws} draws")
            res[name] = null_draws(u, a.draws, base=base)
        p = OUT / "null-reseed-resample-record.json"
        p.write_text(
            json.dumps({"frac": 0.9, "draws": a.draws, "notes": "record", "null": res}, indent=1)
        )
        print(p.name, sha(p)[:8])
    elif a.cmd == "sha":
        for p in sorted(OUT.glob("*")):
            print(p.name, sha(p)[:8])


if __name__ == "__main__":
    main()
