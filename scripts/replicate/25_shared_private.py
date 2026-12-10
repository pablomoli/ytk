"""Section 25 re-asked: do the two lenses still agree on topic, and only on topic?

    harvest -> ~/.ytk/replications/25-shared-private/items-<date>.json + qwen-<date>.npz
               (one read-only pass over Chroma, the two interest snapshots and a map file)
    claims  -> claim-<universe>-<date>.json for universe in {then, now}
    nulls   -> resample-<universe>-<date>.json: 90% subsamples, fresh fold seeds

    uv run --group figures python scripts/replicate/25_shared_private.py harvest
    uv run --group figures python scripts/replicate/25_shared_private.py claims then
    uv run --group figures python scripts/replicate/25_shared_private.py nulls then

The SAE side is the frozen 2026-08-02 fingerprint batch (section 18); no model is
loaded here. A December fingerprint batch, if one lands at FP_NOW, replaces it for
the "now" universe. The notebook imports claim(), load() and shared_scores().
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

SAE = REPO / "docs" / "assets" / "18-sae-fingerprints"
SEC = REPO / "docs" / "assets" / "25-shared-private"
LENS22 = REPO / "docs" / "assets" / "22-two-lenses"
RECORD = SEC / "shared-private.json"
REPL = Path.home() / ".ytk" / "replications" / "25-shared-private"
SNAPS = {
    "then": Path.home() / ".ytk" / "interest" / "snapshot-20260808T025340Z.json",
    "now": Path.home() / ".ytk" / "interest" / "latest.json",
}
MAP_NOW = Path.home() / ".ytk" / "replications" / "32-galaxy" / "map-2026-12-oct-themes.json"
# written by the CUDA rerun (heavy_reruns_pending); same layout as SAE/fingerprints.npz + manifest.json
FP_NOW = REPL / "fingerprints-now.npz"
MANIFEST_NOW = REPL / "manifest-now.json"

MAX_CHARS = 2000  # sae_batch.py's sha window
PCA_SWEEP = (30, 50, 100)
PRIMARY_D = 50
ALPHAS = (1e-4, 1e-3, 1e-2, 3e-2, 0.1, 0.3, 1.0)
N_FOLDS = 5
N_REPORT = 25
MSWEEP = (1, 2, 5, 10, 25)
SEED = 0
# "overwhelmingly topical": the record measured theme 0.254 vs medium 0.054 (4.7x); 2x is the floor kept
TOPIC_RATIO = 2.0


# --- harvest ----------------------------------------------------------------
def _key_map():
    from ytk import store

    km = {}
    vids = store._videos_collection().get(include=["documents", "metadatas"])
    for doc, meta in zip(vids["documents"], vids["metadatas"]):
        key = str(meta.get("title", meta.get("video_id", "")))[:80]
        km[key] = (str(meta.get("video_id", "")), doc or "", "youtube/web", "youtube")
    mem = store._memories_collection().get(include=["documents", "metadatas"])
    for doc, meta, cid in zip(mem["documents"], mem["metadatas"], mem["ids"]):
        path = str(meta.get("source_path", ""))
        if path:
            src = "instagram" if "/instagram/" in path else "youtube/web"
            parts = path.split("second-brain/")[-1].split("/")
            med = parts[1] if len(parts) > 1 and parts[0] == "sources" else "other"
            km[Path(path).stem[:80]] = (cid, doc or "", src, med)
    return km


def harvest(out_date: str | None = None) -> dict:
    """Every fingerprinted note still in the store, with its Qwen vector today,
    its theme under the 08-08 snapshot and under today's, and its cover."""
    from ytk import store
    from ytk.config import load_config

    out_date = out_date or date.today().isoformat()
    REPL.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SAE / "manifest.json").read_text())["notes"]
    themes = {}
    for u, p in SNAPS.items():
        s = json.loads(p.read_text())
        themes[u] = {nid: th["label"] for th in s["themes"] for nid in th["note_ids"]}
        themes[u + "_at"] = s["generated_at"][:10]
    km = _key_map()
    cfg = load_config()
    emb = {}
    for n in list(store.get_all_videos()) + list(
        store.get_content_memories(cfg.interest.content_sources)
    ):
        if n.get("embedding") is not None:
            emb[n["id"]] = np.asarray(n["embedding"], dtype=np.float32)

    cover = {}
    if MAP_NOW.exists():
        for p in json.loads(MAP_NOW.read_text())["points"]:
            rec = {
                "title": p["t"],
                "date": p.get("d") or "",
                "thumb": p.get("thumb"),
                "url": p.get("u"),
            }
            cover.setdefault(p["t"][:80], rec)
            if p.get("p"):
                cover.setdefault(Path(p["p"]).stem[:80], rec)

    fp_row = {r["name"]: r for r in manifest if not r.get("skipped")}
    by_id = {hit[0]: (name, hit) for name, hit in km.items()}
    want = list(dict.fromkeys(list(themes["then"]) + list(themes["now"])))
    items, vecs, texts = [], [], {}
    for cid in want:
        if cid not in by_id or cid not in emb:
            continue
        name, (_, text, src, med) = by_id[cid]
        r = fp_row.get(name)
        sha = hashlib.sha256(text[:MAX_CHARS].encode()).hexdigest()[:12]
        c = cover.get(name, {})
        items.append(
            {
                "id": cid,
                "fp_row": r["i"] if r else None,
                "name": name,
                "title": c.get("title") or name,
                "date": c.get("date", ""),
                "thumb": c.get("thumb"),
                "url": c.get("url"),
                "src": src,
                "medium": med,
                "loglen": float(np.log1p(len(text))),
                "sha": sha,
                "text_unchanged": bool(r and sha == r["sha256"]),
                "theme_then": themes["then"].get(cid),
                "theme_now": themes["now"].get(cid),
            }
        )
        vecs.append(emb[cid])
        texts[name] = text[:MAX_CHARS]
    meta = {
        "built": out_date,
        "snap_then": themes["then_at"],
        "snap_now": themes["now_at"],
        "n_fingerprinted": sum(not r.get("skipped") for r in manifest),
        "n_themed_then": len(themes["then"]),
        "n_themed_now": len(themes["now"]),
        "items": items,
    }
    fi = REPL / f"items-{out_date}.json"
    fv = REPL / f"qwen-{out_date}.npz"
    ft = REPL / f"texts-{out_date}.json"
    fi.write_text(json.dumps(meta, indent=1))
    np.savez_compressed(fv, Q=np.stack(vecs))
    ft.write_text(json.dumps(texts))
    return {f.name: sha256(f) for f in (fi, fv, ft)}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def latest(prefix: str) -> Path:
    fs = sorted(REPL.glob(f"{prefix}-*"))
    if not fs:
        raise FileNotFoundError(f"no {prefix}-* in {REPL}: run harvest")
    return fs[-1]


def gemma_space(F):
    """log-compress, remove the corpus cone, cosine-normalize (plot_two_lenses.gemma_space)."""
    L = np.log1p(F)
    X = L - L.mean(0, keepdims=True)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9), L


def load(universe: str) -> dict:
    """The paired views for one universe. then: fingerprinted notes themed on
    08-08, under 08-08's themes. now: fingerprinted notes themed today, under
    today's themes. Qwen vectors are today's store in both: August's are gone."""
    meta = json.loads(latest("items").read_text())
    Qall = np.load(latest("qwen"))["Q"]
    key = "theme_then" if universe == "then" else "theme_now"
    if universe == "now" and FP_NOW.exists() and MANIFEST_NOW.exists():
        F = np.load(FP_NOW)["sum"].astype(np.float32)
        row = {
            r["name"]: r["i"]
            for r in json.loads(MANIFEST_NOW.read_text())["notes"]
            if not r.get("skipped")
        }
        fp_source = "December batch"
    else:
        F = np.load(SAE / "fingerprints.npz")["sum"].astype(np.float32)
        row = {it["name"]: it["fp_row"] for it in meta["items"] if it["fp_row"] is not None}
        fp_source = "frozen 2026-08-02 batch"
    # fingerprint-row order, as the record aligned them: seeded KMeans and KFold are order-dependent
    keep = sorted(
        (i for i, it in enumerate(meta["items"]) if it[key] and it["name"] in row),
        key=lambda i: row[meta["items"][i]["name"]],
    )
    items = [meta["items"][i] for i in keep]
    F = F[[row[it["name"]] for it in items]]
    # float32, as the record ran
    Q = Qall[keep].astype(np.float32)
    Qn = Q / np.linalg.norm(Q, axis=1, keepdims=True)
    X, L = gemma_space(F)
    return {
        "universe": universe,
        "snapshot": meta["snap_then" if universe == "then" else "snap_now"],
        "fp_source": fp_source,
        "Qn": Qn,
        "X": X,
        "L": L,
        "items": items,
        "ids": [it["id"] for it in items],
        "srcs": [it["src"] for it in items],
        "medium": [it["medium"] for it in items],
        "loglen": np.array([it["loglen"] for it in items]),
        "themes": [it[key] for it in items],
        "n_unchanged": sum(it["text_unchanged"] for it in items),
        "n_themed": sum(1 for it in meta["items"] if it[key]),
    }


def subset(U: dict, idx) -> dict:
    idx = np.asarray(idx)
    out = dict(U)
    for k in ("Qn", "X", "L", "loglen"):
        out[k] = U[k][idx]
    for k in ("items", "ids", "srcs", "medium", "themes"):
        out[k] = [U[k][i] for i in idx]
    return out


# --- the estimator (scripts/e3_shared_private.py, unchanged in substance) ---
def inv_sqrt(C, floor=1e-10):
    w, V = np.linalg.eigh(C)
    return (V / np.sqrt(np.maximum(w, floor))) @ V.T


def rcca(Xa, Ya, alpha):
    n = len(Xa)
    Cxx, Cyy, Cxy = Xa.T @ Xa / n, Ya.T @ Ya / n, Xa.T @ Ya / n
    Cxx = Cxx + alpha * (np.trace(Cxx) / len(Cxx)) * np.eye(len(Cxx))
    Cyy = Cyy + alpha * (np.trace(Cyy) / len(Cyy)) * np.eye(len(Cyy))
    ix, iy = inv_sqrt(Cxx), inv_sqrt(Cyy)
    U, S, Vt = np.linalg.svd(ix @ Cxy @ iy)
    return ix @ U, iy @ Vt.T, S


def colcorr(A, B):
    A = A - A.mean(0)
    B = B - B.mean(0)
    den = np.linalg.norm(A, axis=0) * np.linalg.norm(B, axis=0)
    return np.where(den > 0, (A * B).sum(0) / np.maximum(den, 1e-12), 0.0)


def corr(a, b):
    return float(colcorr(np.asarray(a)[:, None], np.asarray(b)[:, None])[0])


def cv_spectrum(Xp, Yp, folds, alpha, m):
    out = np.zeros((len(folds), m))
    for f, (tr, te) in enumerate(folds):
        mx, my = Xp[tr].mean(0), Yp[tr].mean(0)
        Wx, Wy, _ = rcca(Xp[tr] - mx, Yp[tr] - my, alpha)
        out[f] = colcorr((Xp[te] - mx) @ Wx[:, :m], (Yp[te] - my) @ Wy[:, :m])
    return out.mean(0)


def fit_with_selection(Xp, Yp, folds, m):
    grid = {a: cv_spectrum(Xp, Yp, folds, a, m) for a in ALPHAS}
    best = max(ALPHAS, key=lambda a: grid[a][:5].mean())
    return best, grid[best]


def eta2(score, labels, rng=None, n_shuf=200):
    score = np.asarray(score, float)
    lab = np.asarray(labels)
    groups = [np.where(lab == g)[0] for g in sorted(set(labels))]
    tot = float(((score - score.mean()) ** 2).sum())

    def raw(s):
        return float(sum(len(g) * (s[g].mean() - s.mean()) ** 2 for g in groups)) / tot

    val = raw(score)
    if rng is None:
        return val, None
    return val, float(np.mean([raw(rng.permutation(score)) for _ in range(n_shuf)]))


def purity(labels, srcs):
    lab = np.asarray(labels)
    tot = 0
    for c in set(labels):
        idx = np.where(lab == c)[0]
        tot += Counter(srcs[j] for j in idx).most_common(1)[0][1]
    return tot / len(labels)


def orthonormal(dirs):
    return np.linalg.qr(dirs)[0]


def residual(V, dirs):
    B = orthonormal(dirs)
    R = V - (V @ B) @ B.T
    return R / np.maximum(np.linalg.norm(R, axis=1, keepdims=True), 1e-9)


def _pca(V, d):
    from sklearn.decomposition import PCA

    return PCA(n_components=d, random_state=SEED).fit(V)


def _folds(n, seed):
    from sklearn.model_selection import KFold

    return list(KFold(n_splits=N_FOLDS, shuffle=True, random_state=seed).split(np.arange(n)))


def fit_shared(U: dict, d: int = PRIMARY_D, fold_seed: int = SEED) -> dict:
    """PCA both views, select alpha by CV, fit CCA on everything: the shared
    scores (Instagram-positive), and each view's shared directions."""
    n = len(U["ids"])
    m = min(N_REPORT, d)
    px, py = _pca(U["Qn"], d), _pca(U["X"], d)
    Xp, Yp = px.transform(U["Qn"]), py.transform(U["X"])
    folds = _folds(n, fold_seed)
    alpha, heldout = fit_with_selection(Xp, Yp, folds, m)
    Wx, Wy, S = rcca(Xp - Xp.mean(0), Yp - Yp.mean(0), alpha)
    Sq = (Xp - Xp.mean(0)) @ Wx[:, :m]
    Sg = (Yp - Yp.mean(0)) @ Wy[:, :m]
    Sq /= Sq.std(0)
    Sg /= Sg.std(0)
    shared = (Sq + Sg) / 2
    is_ig = np.array([s == "instagram" for s in U["srcs"]], float)
    sign = np.array([1.0 if corr(shared[:, j], is_ig) >= 0 else -1.0 for j in range(m)])
    return {
        "d": d,
        "m": m,
        "alpha": alpha,
        "heldout": heldout,
        "in_sample": S[:m],
        "Xp": Xp,
        "Yp": Yp,
        "folds": folds,
        "shared": shared * sign,
        "Dq": px.components_.T @ Wx,
        "Dg": py.components_.T @ Wy[:, :m],
        "Wy": Wy[:, :m] * sign,
        "py": py,
        "explained_var": [
            float(px.explained_variance_ratio_.sum()),
            float(py.explained_variance_ratio_.sum()),
        ],
    }


def topic_or_medium(U, shared, rng, n_shuf=200):
    rows = []
    for j in range(shared.shape[1]):
        sc = shared[:, j]
        em, em0 = eta2(sc, U["medium"], rng, n_shuf)
        et, et0 = eta2(sc, U["themes"], rng, n_shuf)
        rows.append(
            {"dim": j + 1, "theme": et - et0, "medium": em - em0, "loglen_r": corr(sc, U["loglen"])}
        )
    th = float(np.mean([r["theme"] for r in rows]))
    md = float(np.mean([r["medium"] for r in rows]))
    return rows, th, md, int(sum(r["medium"] > r["theme"] for r in rows))


def payoff(U, fit, ms=MSWEEP, n_ctrl=10):
    """Re-cluster Qwen with the first m shared directions removed, against the
    same number of random directions removed (n_ctrl seeds)."""
    from sklearn.metrics import adjusted_rand_score

    from ytk.config import load_config
    from ytk.synthesis import choose_k, cluster_embeddings

    n = len(U["ids"])
    k = choose_k(n, load_config().interest)
    order = sorted(set(U["themes"]))
    qlab = np.array([order.index(t) for t in U["themes"]])
    relab = np.array(cluster_embeddings(U["Qn"], k))
    out = {
        "k": k,
        "ref": {
            "purity_themes": purity(qlab, U["srcs"]),
            "purity_recluster": purity(relab, U["srcs"]),
            "purity_majority": Counter(U["srcs"]).most_common(1)[0][1] / n,
            "ari_recluster_vs_themes": adjusted_rand_score(relab, qlab),
        },
        "sweep": {},
    }
    for mm in ms:
        lab = np.array(cluster_embeddings(residual(U["Qn"], fit["Dq"][:, :mm]), k))
        ctrl = []
        for s in range(n_ctrl):
            g = np.random.default_rng(100 + s).normal(size=(U["Qn"].shape[1], mm))
            cl = np.array(cluster_embeddings(residual(U["Qn"], g), k))
            ctrl.append(
                {"purity": purity(cl, U["srcs"]), "ari_themes": adjusted_rand_score(cl, qlab)}
            )
        out["sweep"][str(mm)] = {
            "purity": purity(lab, U["srcs"]),
            "ari_themes": adjusted_rand_score(lab, qlab),
            "control": ctrl,
        }
    return out


def feature_names() -> dict[int, str]:
    """Local caches only (18's probed names, 22's and 25's Neuronpedia auto-names)."""
    names: dict[int, str] = {}

    def harvest_names(obj):
        if isinstance(obj, dict):
            if "index" in obj and obj.get("name"):
                try:
                    names.setdefault(int(obj["index"]), str(obj["name"]).strip())
                except (TypeError, ValueError):
                    pass
            for v in obj.values():
                harvest_names(v)
        elif isinstance(obj, list):
            for v in obj:
                harvest_names(v)

    for f in ["tag-regions.json", "cone-features.json", "road-diffs.json"]:
        harvest_names(json.loads((SAE / f).read_text()))
    for src in (LENS22 / "feature-names.json", SEC / "feature-names.json"):
        for k, v in json.loads(src.read_text()).items():
            names.setdefault(int(k), v + "*")
    return names


def loadings(U, shared, top=3):
    names = feature_names()
    Lz = (U["L"] - U["L"].mean(0)) / (U["L"].std(0) + 1e-9)
    out = []
    for j in range(shared.shape[1]):
        sc = shared[:, j] - shared[:, j].mean()
        r = (Lz * sc[:, None]).sum(0) / (np.sqrt((sc**2).sum()) * np.sqrt(len(sc)) + 1e-12)
        idx = np.argsort(-np.abs(r))[:top]
        out.append(
            [{"index": int(i), "r": round(float(r[i]), 3), "name": names.get(int(i))} for i in idx]
        )
    return out


# --- the claim --------------------------------------------------------------
def claim(U: dict, n_perm: int = 200, sweep=PCA_SWEEP, n_ctrl: int = 20, seed: int = SEED) -> dict:
    """E3's verdict as a function. Holds when (1) every one of the 25 reported
    shared dimensions beats its pairing-permutation null's 95th percentile at
    d=50, (2) the shared subspace is topical (mean excess eta2 of theme at least
    TOPIC_RATIO x that of medium), and (3) stripping it from Qwen buys nothing:
    (3a) ARI against the themes falls below every random-direction control and
    (3b) source purity is not below every control (no more source-neutral)."""
    rng = np.random.default_rng(seed)
    n = len(U["ids"])
    spectra = {}
    primary = None
    for d in sweep:
        f = fit_shared(U, d)
        m = f["m"]
        perm = np.zeros((n_perm, m))
        for p in range(n_perm):
            _, perm[p] = fit_with_selection(f["Xp"], f["Yp"][rng.permutation(n)], f["folds"], m)
        p95 = np.percentile(perm, 95, axis=0) if n_perm else np.zeros(m)
        ok = f["heldout"] > p95
        spectra[str(d)] = {
            "alpha": f["alpha"],
            "heldout": f["heldout"].tolist(),
            "in_sample": f["in_sample"].tolist(),
            "perm": perm.tolist(),
            "perm_p95": p95.tolist(),
            "perm_max": perm.max(0).tolist() if n_perm else [],
            "n_survive": int(m if ok.all() else np.argmax(~ok)),
            "explained_var": f["explained_var"],
        }
        if d == PRIMARY_D:
            primary = f
    assert primary is not None
    # within-medium null: medium kept, identity destroyed (the E2 medium axis)
    groups = [np.where(np.array(U["medium"]) == g)[0] for g in sorted(set(U["medium"]))]
    strat = np.zeros((max(n_perm // 4, 1), primary["m"]))
    for p in range(len(strat)):
        idx = np.arange(n)
        for g in groups:
            idx[g] = rng.permutation(g)
        _, strat[p] = fit_with_selection(
            primary["Xp"], primary["Yp"][idx], primary["folds"], primary["m"]
        )

    rows, th, md, n_med = topic_or_medium(U, primary["shared"], rng)
    pay = payoff(U, primary, n_ctrl=n_ctrl)
    out = {
        "universe": U["universe"],
        "snapshot": U["snapshot"],
        "fp_source": U["fp_source"],
        "n": n,
        "n_text_unchanged": U["n_unchanged"],
        "n_themes": len(set(U["themes"])),
        "spectra": spectra,
        "strat_mean": strat.mean(0).tolist(),
        "strat_p95": np.percentile(strat, 95, axis=0).tolist(),
        "dims": rows,
        "loadings": loadings(U, primary["shared"]),
        "excess_theme": th,
        "excess_medium": md,
        "n_medium_dominant": n_med,
        "payoff": pay,
    }
    return {**out, **clauses_from(out)}


def clauses_from(c: dict) -> dict:
    """The verdict from a claim's measured numbers, so a cached claim is re-judged
    by the current rule. Lower source purity is MORE source-neutral, so clause 3b
    fails when the residual's purity sits below every random-removal control."""
    last = c["payoff"]["sweep"][str(MSWEEP[-1])]
    ctrl_ari = [x["ari_themes"] for x in last["control"]]
    ctrl_pur = [x["purity"] for x in last["control"]]
    cl = {
        "real": c["spectra"][str(PRIMARY_D)]["n_survive"] == N_REPORT,
        "topical": c["excess_theme"] >= TOPIC_RATIO * c["excess_medium"],
        "themes_lost": last["ari_themes"] < min(ctrl_ari),
        "not_more_neutral": last["purity"] >= min(ctrl_pur),
    }
    return {"clauses": {k: bool(v) for k, v in cl.items()}, "holds": bool(all(cl.values()))}


def light(U: dict, fold_seed: int) -> dict:
    """The claim's headline quantities without the permutation null: what one
    resample of the notes reports."""
    from sklearn.metrics import adjusted_rand_score

    from ytk.config import load_config
    from ytk.synthesis import choose_k, cluster_embeddings

    f = fit_shared(U, PRIMARY_D, fold_seed)
    rng = np.random.default_rng(fold_seed)
    _, th, md, n_med = topic_or_medium(U, f["shared"], rng, n_shuf=40)
    k = choose_k(len(U["ids"]), load_config().interest)
    order = sorted(set(U["themes"]))
    qlab = np.array([order.index(t) for t in U["themes"]])
    lab = np.array(cluster_embeddings(residual(U["Qn"], f["Dq"][:, :N_REPORT]), k))
    return {
        "heldout": f["heldout"].tolist(),
        "alpha": f["alpha"],
        "excess_theme": th,
        "excess_medium": md,
        "n_medium_dominant": n_med,
        "ari_private_25": adjusted_rand_score(lab, qlab),
        "purity_private_25": purity(lab, U["srcs"]),
    }


def resample_null(U: dict, n_draws: int = 100, frac: float = 0.9) -> list[dict]:
    """The same claim on 90% subsamples with fresh fold seeds: how far its
    numbers move when only the sample changes."""
    rng = np.random.default_rng(7)
    n = len(U["ids"])
    out = []
    t0 = time.time()
    for b in range(n_draws):
        idx = np.sort(rng.choice(n, int(frac * n), replace=False))
        out.append(light(subset(U, idx), fold_seed=1000 + b))
        el = time.time() - t0
        print(
            f"  resample {b + 1}/{n_draws}  {el:.0f}s  ~{el / (b + 1) * (n_draws - b - 1):.0f}s left",
            flush=True,
        )
    return out


def shared_scores(U: dict, d: int = PRIMARY_D) -> np.ndarray:
    return fit_shared(U, d)["shared"]


def fingerprint(device: str = "cuda") -> None:
    """The December fingerprint batch for every harvested note, on the
    section-18 rig (gemma-2-2b + gemma-scope 16k, layer 20). Runs on the CUDA
    laptop; writes FP_NOW + MANIFEST_NOW, checkpointing every 50 notes."""
    from sae_batch import WIDTH, encode_sums, load_rig

    texts = json.loads(latest("texts").read_text())
    names = sorted(texts)
    S = np.zeros((len(names), WIDTH), dtype=np.float16)
    man = []
    model, sae_module = load_rig(device)
    t0 = time.time()
    for k, name in enumerate(names):
        text = texts[name]
        if not text.strip():
            man.append({"i": k, "name": name, "skipped": True})
            continue
        s, _, ntok = encode_sums(model, sae_module, text)
        S[k] = s.astype(np.float16)
        man.append(
            {
                "i": k,
                "name": name,
                "tokens": ntok,
                "skipped": False,
                "sha256": hashlib.sha256(text.encode()).hexdigest()[:12],
            }
        )
        if (k + 1) % 50 == 0 or k + 1 == len(names):
            rate = (k + 1) / (time.time() - t0)
            print(
                f"{k + 1}/{len(names)}  {rate:.2f} notes/s  eta {(len(names) - k - 1) / rate / 60:.0f} min",
                flush=True,
            )
    np.savez_compressed(FP_NOW, sum=S)
    MANIFEST_NOW.write_text(json.dumps({"device": device, "notes": man}))


def main(argv):
    cmd = argv[0] if argv else "harvest"
    today = date.today().isoformat()
    if cmd == "harvest":
        print(json.dumps(harvest(), indent=1))
        return
    if cmd == "fingerprint":
        fingerprint(argv[1] if len(argv) > 1 else "cuda")
        return
    universe = argv[1]
    U = load(universe)
    print(
        f"{universe}: n={len(U['ids'])} themes={len(set(U['themes']))} fp={U['fp_source']}",
        flush=True,
    )
    t0 = time.time()
    if cmd == "claims":
        c = claim(U)
        out = REPL / f"claim-{universe}-{today}.json"
        out.write_text(json.dumps(c))
        print(
            json.dumps(
                {k: c[k] for k in ("n", "clauses", "holds", "excess_theme", "excess_medium")}
            )
        )
    elif cmd == "nulls":
        out = REPL / f"resample-{universe}-{today}.json"
        out.write_text(json.dumps(resample_null(U)))
    print(f"{out.name} {sha256(out)[:8]}  {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
