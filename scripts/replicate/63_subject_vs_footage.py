"""E63 re-asked: does the look taken from the footage follow the subject?

Section 63's verdict as a function, claim(), over the four spaces of the
426 sprite-swept YouTube saves (subject, cover, shown, measured), plus the
cached inputs the notebook draws. Stored vectors only: Chroma is read without
an embedding function, tile vectors come from ~/.ytk/sprites-emb, pixel
statistics from ~/.ytk/sprites/looks.npz. No model loads, no network.

    uv run --with anywidget --group figures python scripts/replicate/63_subject_vs_footage.py today
    ... layers | ceiling | newcomers | looks | reseeds | claim | manifest | all

Every stage writes under ~/.ytk/replications/63-subject-vs-footage/ only.
now-456-spaces.npz is the one input this module never writes: it appears
when the CUDA-laptop rerun listed in pending_commands() has been done.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SECTION = REPO / "docs" / "assets" / "63-subject-vs-footage"
RESULTS = SECTION / "results.json"
HOME = Path.home() / ".ytk"
SPRITES, EMB = HOME / "sprites", HOME / "sprites-emb"
FROZEN = SPRITES / "spaces.npz"
LOOKS, MOMENTS = SPRITES / "looks.npz", SPRITES / "moments.npz"
OUT = HOME / "replications" / "63-subject-vs-footage"

ITEMS = OUT / "items.json"
TODAY = OUT / "today-426-spaces.npz"
LAYERS = OUT / "layers.npz"
RESEEDS = OUT / "reseeds.npz"
LOOKS_PLACED = OUT / "looks-placed.npz"
CEILING = OUT / "ceiling.npz"
NEWCOMERS = OUT / "newcomers.npz"
CLAIM_THEN, CLAIM_TODAY = OUT / "claim-then.json", OUT / "claim-today.json"
NULLS_THEN, NULLS_TODAY = OUT / "nulls-then.npz", OUT / "nulls-today.npz"
MANIFEST = OUT / "manifest.json"
NOW456 = OUT / "now-456-spaces.npz"

HUB = "http://127.0.0.1:6969/vault-media/"
SPACES = ("subject", "cover", "shown", "measured")
# The record's five pairs in the record's order; the null rng runs through them first.
PAIRS = [
    ("subject", "cover"),
    ("subject", "shown"),
    ("subject", "measured"),
    ("cover", "shown"),
    ("shown", "measured"),
]
NEW_PAIR = ("cover", "measured")
ALL_PAIRS = PAIRS + [NEW_PAIR]
K, SEED, NULLS = 15, 7, 200  # scripts/three_spaces.py
UMAP_KW = {"n_neighbors": 15, "min_dist": 0.25, "metric": "cosine"}
N_RESEEDS = 20
# Thresholds below restate the README's words after the fact; nothing was registered.
ONE_IN_FIVE = (0.15, 0.25)
MEASURED_FRACTION = 0.5
# The sixth pair's two readings, written before it was computed.
FORK = {"cover is mostly subject": 0.085, "cover carries kind of screen": 0.169}
EYE_SEEDS = [  # figure 02's seeds, read off 02-look-neighbors.png
    "How Usman Nurmagomedov KO'd Colgan (Pro Film Study)",
    "SVD Visualized, Singular Value Decomposition explained",
    "TouchDesigner Tutorial: Video to ParticlesGPU",
    "1 Hour Of Lost Media To Fall Asleep To",
]
CELL_W, CELL_H, COLS, N_TILES = 80, 45, 32, 8
MEASURED_BLUR = 5  # px on an 80x45 cell: no object survives, the color field does
RECORD_DAY = "2026-11-22"  # the day spaces.npz and the record's figures were drawn
CUTOFF = "2026-08-22T23:59:59"  # every one of the 426 was ingested on or before 2026-08-22
FAILED = {
    "r3bkGPobpTw": "Video unavailable on YouTube",
    "r4EXOgbho34": "age-gated: YouTube asks to sign in to confirm age",
}

sys.path.insert(0, str(REPO))


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def _save_npz(path: Path, **arrays) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez(tmp, **arrays)
    tmp.replace(path)


def _save_json(path: Path, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1))


# --- loading -----------------------------------------------------------------
def record() -> dict:
    """results.json; its rows are in spaces.npz's ids order (same three_spaces.py run)."""
    return json.loads(RESULTS.read_text())


def load_then() -> tuple[list[str], dict[str, np.ndarray], dict[str, np.ndarray]]:
    sp = np.load(FROZEN)
    ids = [str(i) for i in sp["ids"]]
    return ids, {k: sp[k] for k in SPACES}, {k: sp[f"nn_{k}"] for k in SPACES}


def load_today() -> tuple[list[str], dict[str, np.ndarray]]:
    sp = np.load(TODAY)
    return [str(i) for i in sp["ids"]], {k: sp[k] for k in SPACES}


def load_now456() -> tuple[list[str], dict[str, np.ndarray]] | None:
    """The pending real 'now' corpus; None until the laptop rerun has written it."""
    if not NOW456.exists():
        return None
    sp = np.load(NOW456)
    return [str(i) for i in sp["ids"]], {k: sp[k] for k in SPACES}


def items() -> list[dict]:
    return json.loads(ITEMS.read_text())


def uploaders(rows: list[dict] | None = None) -> np.ndarray:
    return np.array([r["creator"] for r in (rows or items())])


def _videos():
    from ytk import store

    return store._videos_collection()


def _visual():
    from ytk import store

    return store._visual_collection()


def measured_from_looks(ids: list[str], fit_ids: list[str] | None = None) -> np.ndarray:
    """three_spaces.py's column recipe: 35 standardized columns, hue weighted x4.

    The standardization is fit on fit_ids (default: ids). Fit on a different corpus,
    every vector moves even when no pixel did, so a grown corpus passes the 426.
    """
    lk = np.load(LOOKS)
    row = {str(i): k for k, i in enumerate(lk["ids"])}

    def cols(r):
        return np.hstack(
            [lk["mean"][r], lk["std"][r], lk["hue"][r] * 4, lk["lum"][r], lk["change"][r][:, :1]]
        )

    m = cols([row[i] for i in ids])
    f = m if fit_ids is None else cols([row[i] for i in fit_ids])
    return unit((m - f.mean(0)) / (f.std(0) + 1e-9))


def tile_set(vid: str) -> np.ndarray:
    return np.load(EMB / f"{vid}.npy", mmap_mode="r").astype(np.float32)


# --- the statistic -------------------------------------------------------------
def knn(x: np.ndarray, up: np.ndarray | None = None, k: int = K) -> np.ndarray:
    """three_spaces.knn verbatim: cosine on unit rows, self excluded, optional creator drop."""
    s = x @ x.T
    np.fill_diagonal(s, -9)
    if up is not None:
        s[up[:, None] == up[None, :]] = -9
    return np.argsort(-s, axis=1)[:, :k]


def _member(nn: np.ndarray) -> np.ndarray:
    n = len(nn)
    m = np.zeros((n, n), bool)
    m[np.arange(n)[:, None], nn] = True
    return m


def counts(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per save, how many of its K neighbors in a are also neighbors in b."""
    return _member(a)[np.arange(len(a))[:, None], b].sum(1)


def chance(n: int, k: int = K) -> dict:
    return {"share": k / n, "count": k * k / (n - 1)}


def claim(
    spaces: dict[str, np.ndarray],
    uploaders: np.ndarray,
    k: int = K,
    seed: int = SEED,
    n_shuffle: int = NULLS,
    n_boot: int = 1000,
    with_null_counts: bool = False,
) -> dict:
    """Section 63's three sentences, measured and judged.

    The shuffle rng runs through the record's five pairs in order, then the new
    cover·measured pair, so the stored five reproduce bit-exactly. Bootstrap
    draws come from a separate rng (seed + 1) and never disturb the nulls.
    """
    up = np.asarray(uploaders)
    n = len(up)
    nn = {s: knn(spaces[s], k=k) for s in SPACES}
    nn_x = {s: knn(spaces[s], up, k=k) for s in SPACES}
    rng = np.random.default_rng(seed)
    boot = np.random.default_rng(seed + 1).integers(0, n, (n_boot, n))
    rows = np.arange(n)[:, None]
    pairs, null_counts, first_perm = {}, {}, {}
    for a, b in ALL_PAIRS:
        ma = _member(nn[a])
        obs = ma[rows, nn[b]].sum(1)
        null, per_save = [], np.empty((n_shuffle, n), np.uint8)
        for j in range(n_shuffle):
            p = rng.permutation(n)
            inv = np.empty(n, int)
            inv[p] = np.arange(n)
            c = ma[rows, inv[nn[b][p]]].sum(1)
            per_save[j] = c
            null.append(float((c / k).mean()))
            if j == 0:
                first_perm[f"{a}|{b}"] = p
        share = obs / k
        bs = share[boot].mean(1)
        key = f"{a}|{b}"
        null_counts[key] = per_save
        pairs[key] = {
            "new": (a, b) == NEW_PAIR,
            "observed": float(share.mean()),
            "no_same_creator": float((counts(nn_x[a], nn_x[b]) / k).mean()),
            "null": null,
            "null_p0_5": float(np.percentile(null, 0.5)),
            "null_p50": float(np.percentile(null, 50)),
            "null_p99_5": float(np.percentile(null, 99.5)),
            "zero_share": float((obs == 0).mean()),
            "per_save": obs.astype(int).tolist(),
            "boot_ci95": [float(x) for x in np.percentile(bs, [2.5, 97.5])],
        }
    s_sh = np.asarray(pairs["subject|shown"]["per_save"])
    s_co = np.asarray(pairs["subject|cover"]["per_save"])
    d = s_sh - s_co
    # Integer counts first: a float mean put the lower bound at 2.6e-17 instead of 0.
    diff = d[boot].sum(1) / (k * n)
    diff_ci = [float(x) for x in np.percentile(diff, [2.5, 97.5])]
    robust = _robust_paired(d, up, k, n_boot)
    sm_c = np.asarray(pairs["subject|measured"]["per_save"])
    cm_c = np.asarray(pairs["cover|measured"]["per_save"])
    d6 = (cm_c - sm_c)[boot].sum(1) / (k * n)
    ratio = sm_c[boot].sum(1) / np.asarray(pairs["subject|shown"]["per_save"])[boot].sum(1)
    cs, sm, ss = pairs["cover|shown"], pairs["subject|measured"], pairs["subject|shown"]
    inside = [diff_ci[0] <= 0 <= diff_ci[1], robust["z_p"] >= 0.05, robust["creator_ci95"][0] <= 0]
    seed_share = robust["seed_share_inside"]
    # "Contains zero" is absence of evidence, not equivalence: a sentence that more
    # data would break is decided only when every resampling method agrees.
    like_cover = (
        True
        if all(inside) and seed_share >= 0.95
        else False
        if not any(inside) and seed_share <= 0.05
        else None
    )
    verdicts = {
        "cover_is_one_in_five": bool(
            ONE_IN_FIVE[0] <= cs["observed"] <= ONE_IN_FIVE[1] and cs["observed"] > cs["null_p99_5"]
        ),
        "shown_follows_subject_like_cover": like_cover,
        "measured_near_independent": bool(
            sm["null_p99_5"] < sm["observed"] < MEASURED_FRACTION * ss["observed"]
        ),
    }
    cm = pairs["cover|measured"]["observed"]
    out = {
        "n": n,
        "k": k,
        "seed": seed,
        "n_shuffle": n_shuffle,
        "n_boot": n_boot,
        "chance": chance(n, k),
        "pairs": pairs,
        "same_creator_neighbor_share": {
            s: float((up[v] == up[:, None]).mean()) for s, v in nn.items()
        },
        "shown_minus_cover": {
            "observed": float(d.mean() / k),
            "boot_ci95": diff_ci,
            "boot_p0_5_p99_5": [float(x) for x in np.percentile(diff, [0.5, 99.5])],
            "boot_share_at_or_below_zero": float((diff <= 0).mean()),
            "on_edge": bool(min(abs(diff_ci[0]), abs(diff_ci[1])) < 1 / (k * n)),
            **robust,
            "by_k": _shown_minus_cover_by_k(spaces),
        },
        "measured_over_shown": {
            "observed": float(sm_c.sum() / np.asarray(pairs["subject|shown"]["per_save"]).sum()),
            "boot_ci95": [float(x) for x in np.percentile(ratio, [2.5, 97.5])],
        },
        "sixth_pair": {
            "observed": cm,
            "fork": FORK,
            "nearer": min(FORK, key=lambda r: abs(FORK[r] - cm)),
            "minus_subject_measured": float((cm_c - sm_c).mean() / k),
            "minus_subject_measured_ci95": [float(x) for x in np.percentile(d6, [2.5, 97.5])],
            "minus_share_at_or_below_zero": float((d6 <= 0).mean()),
        },
        "thresholds": {
            "one_in_five": ONE_IN_FIVE,
            "measured_fraction_of_subject_shown": MEASURED_FRACTION,
            "registered": False,
        },
        "verdicts": verdicts,
        "undecided": [v for v, ok in verdicts.items() if ok is None],
        "holds": all(ok for ok in verdicts.values() if ok is not None),
    }
    if with_null_counts:
        out["_null_counts"] = null_counts
        out["_first_perm"] = first_perm
        out["_nn"] = nn
        out["_nn_x"] = nn_x
    return out


def _robust_paired(d: np.ndarray, up: np.ndarray, k: int, n_boot: int, n_seeds: int = 200) -> dict:
    """The same paired difference under other resamplers: bootstrap seeds, a normal
    approximation, and whole creators resampled (saves of one creator are not independent)."""
    from math import erfc, sqrt

    n = len(d)
    inside, lows = 0, []
    for s in range(n_seeds):
        x = d[np.random.default_rng(s).integers(0, n, (n_boot, n))].sum(1) / (k * n)
        lo, hi = np.percentile(x, [2.5, 97.5])
        inside += bool(lo <= 0 <= hi)
        lows.append(float(lo))
    z = float(d.mean() / (d.std(ddof=1) / np.sqrt(n)))
    g = np.unique(up, return_inverse=True)[1]
    ng = int(g.max()) + 1
    sums, cnt = np.bincount(g, d, ng), np.bincount(g, minlength=ng)
    pick = np.random.default_rng(SEED + 2).integers(0, ng, (4000, ng))
    cl = sums[pick].sum(1) / (cnt[pick].sum(1) * k)
    return {
        "seed_share_inside": inside / n_seeds,
        "n_boot_seeds": n_seeds,
        "seed_lower_bounds": [min(lows), max(lows)],
        "z": z,
        "z_p": float(erfc(abs(z) / sqrt(2))),
        "creator_ci95": [float(x) for x in np.percentile(cl, [2.5, 97.5])],
        "n_creators": ng,
    }


def _shown_minus_cover_by_k(spaces: dict[str, np.ndarray], ks=(5, 10, 15, 20, 30)) -> dict:
    out = {}
    for kk in ks:
        nn = {s: knn(spaces[s], k=kk) for s in ("subject", "cover", "shown")}
        out[str(kk)] = float(
            (counts(nn["subject"], nn["shown"]).mean() - counts(nn["subject"], nn["cover"]).mean())
            / kk
        )
    return out


def alignment_null(n_shuffle: int = 200, seed: int = SEED) -> dict:
    """How much left-to-right agreement the rotation onto subject makes by itself.

    Rank correlation of each displayed map's x with displayed subject x, against the
    same rotation fitted to row-shuffled copies of that map.
    """
    from scipy.linalg import orthogonal_procrustes
    from scipy.stats import spearmanr

    rec = record()
    tf = layout_transforms(rec["layouts"])
    ref = apply_transform(tf["subject"], rec["layouts"]["subject"]).astype(float)
    refn = (ref - ref.mean(0)) / np.linalg.norm(ref - ref.mean(0))
    rng = np.random.default_rng(seed)
    out = {}
    for s in SPACES[1:]:
        x = np.asarray(rec["layouts"][s], float)
        obs = float(spearmanr(apply_transform(tf[s], x)[:, 0], ref[:, 0]).correlation)
        null = []
        for _ in range(n_shuffle):
            xc = x[rng.permutation(len(x))]
            xc = xc - xc.mean(0)
            r, _ = orthogonal_procrustes(xc / np.linalg.norm(xc), refn)
            null.append(float(spearmanr((xc @ r)[:, 0], ref[:, 0]).correlation))
        out[s] = {
            "observed": obs,
            "null": null,
            "p50": float(np.median(null)),
            "p99": float(np.percentile(null, 99)),
        }
    return out


def reproduce(c: dict, rec: dict | None = None) -> dict:
    """Max absolute difference between a claim run and the stored record, per quantity."""
    rec = rec or record()
    d = {}
    for a, b in PAIRS:
        key, r = f"{a}|{b}", rec["pairs"][f"{a}|{b}"]
        q = c["pairs"][key]
        d[key] = {
            "observed": abs(q["observed"] - r["observed"]),
            "no_same_creator": abs(q["no_same_creator"] - r["no_same_creator"]),
            "null": float(np.max(np.abs(np.asarray(q["null"]) - r["null"]))),
            "zero_share": abs(q["zero_share"] - r["zero_share"]),
        }
    d["same_creator_neighbor_share"] = max(
        abs(c["same_creator_neighbor_share"][s] - rec["same_creator_neighbor_share"][s])
        for s in SPACES
    )
    d["max"] = max(
        [v for p in d.values() if isinstance(p, dict) for v in p.values()]
        + [d["same_creator_neighbor_share"]]
    )
    return d


# --- layouts -----------------------------------------------------------------
def fit(x: np.ndarray, seed: int = SEED):
    import umap

    return umap.UMAP(random_state=seed, **UMAP_KW).fit(x)


def carrier(subject_xy: np.ndarray) -> np.ndarray:
    n = len(subject_xy)
    return np.argsort(np.argsort(subject_xy[:, 0])) / (n - 1)


def procrustes_residual(ref: np.ndarray, x: np.ndarray) -> float:
    from scipy.spatial import procrustes

    return float(procrustes(ref, x)[2])


# --- stages ------------------------------------------------------------------
def stage_today() -> None:
    """Re-read subject and cover from live Chroma, rebuild shown and measured; refit seed 7."""
    t0 = time.time()
    ids, frozen, frozen_nn = load_then()
    rec = record()
    g = _videos().get(ids=ids, include=["embeddings", "metadatas"])
    subj = {i: np.asarray(e, float) for i, e in zip(g["ids"], g["embeddings"], strict=True)}
    meta = dict(zip(g["ids"], g["metadatas"], strict=True))
    c = _visual().get(ids=[f"yt:{i}" for i in ids], include=["embeddings", "metadatas"])
    cov = {i[3:]: np.asarray(e, float) for i, e in zip(c["ids"], c["embeddings"], strict=True)}
    vmeta = {i[3:]: m for i, m in zip(c["ids"], c["metadatas"], strict=True)}
    missing = [i for i in ids if i not in subj or i not in cov]
    assert not missing, f"missing in live Chroma: {missing}"
    tiles = [tile_set(i) for i in ids]
    steady = np.array([float(np.linalg.norm(t.mean(0))) for t in tiles])
    today = {
        "subject": unit(np.stack([subj[i] for i in ids])),
        "cover": unit(np.stack([cov[i] for i in ids])),
        "shown": unit(np.stack([t.mean(0) for t in tiles])),
        "measured": measured_from_looks(ids),
    }
    drift = {}
    for s in SPACES:
        cos = np.sum(unit(today[s].astype(float)) * unit(frozen[s].astype(float)), 1)
        drift[s] = {
            "max_abs": float(np.max(np.abs(today[s] - frozen[s]))),
            "min_cosine": float(cos.min()),
        }
    lay = {s: fit(today[s]).embedding_ for s in SPACES}
    lay_diff = {s: float(np.max(np.abs(lay[s] - np.asarray(rec["layouts"][s])))) for s in SPACES}
    _save_npz(
        TODAY,
        ids=np.array(ids),
        **today,
        **{f"layout_{s}": lay[s] for s in SPACES},
        carrier=carrier(lay["subject"]),
        steadiness=steady,
    )
    lk = np.load(LOOKS)
    row = {str(i): k for k, i in enumerate(lk["ids"])}
    rows = []
    for k, i in enumerate(ids):
        m, vm = meta[i], vmeta[i]
        d = str(m.get("date", ""))
        rows.append(
            {
                "id": i,
                "title": m.get("title", "") or i,
                "creator": m.get("uploader", ""),
                "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d,
                "url": m.get("url", f"https://www.youtube.com/watch?v={i}"),
                "source": "youtube",
                "ingested_at": m.get("ingested_at", ""),
                "thumb": vm["image_path"].split("second-brain/")[1],
                "steadiness": rec["steadiness"][k],
                "carrier": rec["carrier"][k],
                "hue": [round(float(x), 5) for x in lk["hue"][row[i]]],
                "lum": [round(float(x), 5) for x in lk["lum"][row[i]]],
            }
        )
    _save_json(ITEMS, rows)
    steady_diff = float(np.max(np.abs(steady - np.asarray(rec["steadiness"]))))
    print(
        json.dumps(
            {"drift": drift, "layout_vs_record": lay_diff, "steadiness_diff": steady_diff}, indent=1
        )
    )
    print(f"today: {len(ids)} saves, {time.time() - t0:.1f}s")


def _cell(im, box, size=(CELL_W, CELL_H)):
    """Center-crop box to 16:9, resize into one cell."""
    from PIL import Image

    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w / h > 16 / 9:
        cw = h * 16 / 9
        x0, x1 = x0 + (w - cw) / 2, x0 + (w + cw) / 2
    else:
        ch = w * 9 / 16
        y0, y1 = y0 + (h - ch) / 2, y0 + (h + ch) / 2
    return im.resize(size, Image.BOX, box=(x0, y0, x1, y1))


def footage_picks(tiles: int) -> np.ndarray:
    """Eight tiles spread evenly; the last two (often black padding) are skipped."""
    return np.linspace(0, max(tiles - 3, 0), N_TILES).round().astype(int)


def stage_layers() -> None:
    """Ten JPEG atlases: cover, eight footage tiles, the blurred mean of all tiles."""
    import io

    from PIL import Image, ImageFilter

    t0 = time.time()
    rows = items()
    vault = Path(
        _visual().get(ids=[f"yt:{rows[0]['id']}"], include=["metadatas"])["metadatas"][0][
            "image_path"
        ]
    ).parents[3]
    n = len(rows)
    nrow = -(-n // COLS)
    atlas = [np.zeros((nrow * CELL_H, COLS * CELL_W, 3), np.uint8) for _ in range(N_TILES + 2)]
    picks_all = np.zeros((n, N_TILES), int)
    for k, r in enumerate(rows):
        gy, gx = divmod(k, COLS)
        sl = (slice(gy * CELL_H, (gy + 1) * CELL_H), slice(gx * CELL_W, (gx + 1) * CELL_W))
        with Image.open(vault / r["thumb"]) as im:
            im = im.convert("RGB")
            atlas[0][sl] = np.asarray(_cell(im, (0, 0, im.width, im.height)))
        d = SPRITES / r["id"]
        grid = json.loads((d / "grid.json").read_text())
        per, total = grid["rows"] * grid["cols"], grid["tiles"]
        picks = footage_picks(total)
        picks_all[k] = picks
        want = {int(p): j for j, p in enumerate(picks)}
        acc, seen = np.zeros((CELL_H, CELL_W, 3), np.float64), 0
        for frag in range(-(-total // per)):
            with Image.open(d / f"{frag:03d}.jpg") as im:
                im.draft("RGB", (im.width // 2, im.height // 2))
                im = im.convert("RGB")
                tw, th = im.width / grid["cols"], im.height / grid["rows"]
                for t in range(per):
                    i = frag * per + t
                    if i >= total:
                        break
                    rr, cc = divmod(t, grid["cols"])
                    cell = _cell(im, (cc * tw, rr * th, (cc + 1) * tw, (rr + 1) * th))
                    a = np.asarray(cell)
                    acc += a
                    seen += 1
                    if i in want:
                        atlas[1 + want[i]][sl] = a
        mean = Image.fromarray((acc / max(seen, 1)).round().astype(np.uint8))
        atlas[-1][sl] = np.asarray(mean.filter(ImageFilter.GaussianBlur(MEASURED_BLUR)))
        if k % 50 == 0:
            print(f"layers {k}/{n}  {time.time() - t0:.0f}s", flush=True)
    enc = {}
    for j, a in enumerate(atlas):
        buf = io.BytesIO()
        Image.fromarray(a).save(buf, "JPEG", quality=88)
        enc[f"layer_{j}"] = np.frombuffer(buf.getvalue(), np.uint8)
    _save_npz(
        LAYERS,
        ids=np.array([r["id"] for r in rows]),
        picks=picks_all,
        geometry=np.array([CELL_W, CELL_H, COLS, nrow]),
        names=np.array(["cover"] + [f"footage {j + 1}" for j in range(N_TILES)] + ["measured"]),
        **enc,
    )
    print(
        f"layers: {len(atlas)} x {COLS * CELL_W}x{nrow * CELL_H}, "
        f"{sum(v.nbytes for v in enc.values()) / 1e6:.2f} MB, {time.time() - t0:.1f}s"
    )


def layer_bytes() -> list[bytes]:
    z = np.load(LAYERS)
    return [z[f"layer_{j}"].tobytes() for j in range(N_TILES + 2)]


def cell_png(layer: bytes, k: int, scale: int = 1) -> bytes:
    """One save's cell from an atlas layer, as PNG bytes (for HTML strips)."""
    import io

    from PIL import Image

    with Image.open(io.BytesIO(layer)) as im:
        gy, gx = divmod(k, COLS)
        c = im.crop((gx * CELL_W, gy * CELL_H, (gx + 1) * CELL_W, (gy + 1) * CELL_H))
        if scale != 1:
            c = c.resize((CELL_W * scale, CELL_H * scale), Image.LANCZOS)
        buf = io.BytesIO()
        c.save(buf, "PNG")
        return buf.getvalue()


def stage_ceiling(n_splits: int = 50) -> None:
    """How much shown agrees with itself: half of each video's tiles against the other half."""
    t0 = time.time()
    ids, frozen, _ = load_then()
    full = frozen["shown"]
    tiles = [tile_set(i) for i in ids]
    rows = np.arange(len(ids))[:, None]

    def halves(order_of):
        a = unit(
            np.stack([t[o[: len(o) // 2]].mean(0) for t, o in zip(tiles, order_of, strict=True)])
        )
        b = unit(
            np.stack([t[o[len(o) // 2 :]].mean(0) for t, o in zip(tiles, order_of, strict=True)])
        )
        return a, b

    def scores(a, b):
        na, nb, nf = knn(a), knn(b), knn(full)
        hh = _member(na)[rows, nb].sum(1)
        hf = (_member(na)[rows, nf].sum(1) + _member(nb)[rows, nf].sum(1)) / 2
        return hh, hf, 1 - np.sum(a * b, 1)

    a, b = halves([np.arange(len(t)) for t in tiles])
    hh_c, hf_c, dist_c = scores(a, b)
    rng = np.random.default_rng(63)
    hh_r, hf_r = [], []
    for j in range(n_splits):
        ra, rb = halves([rng.permutation(len(t)) for t in tiles])
        hh, hf, _ = scores(ra, rb)
        hh_r.append(hh / K)
        hf_r.append(hf / K)
    hh_r, hf_r = np.array(hh_r), np.array(hf_r)
    _save_npz(
        CEILING,
        ids=np.array(ids),
        contiguous_half_half=hh_c,
        contiguous_half_full=hf_c,
        split_half_distance=dist_c,
        random_half_half=hh_r.mean(1),
        random_half_full=hf_r.mean(1),
        tile_counts=np.array([len(t) for t in tiles]),
    )
    print(
        f"ceiling (shown, K={K}): contiguous half-vs-half {hh_c.mean() / K:.3f}, half-vs-full {hf_c.mean() / K:.3f}; "
        f"random splits half-vs-half {hh_r.mean():.3f} [{hh_r.mean(1).min():.3f}, {hh_r.mean(1).max():.3f}], "
        f"half-vs-full {hf_r.mean():.3f}; split-half distance median {np.median(dist_c):.4f}; {time.time() - t0:.1f}s"
    )


def stage_newcomers() -> None:
    """YouTube notes ingested after the record: subject only, placed by transform on the seed-7 fit."""
    t0 = time.time()
    ids, frozen, _ = load_then()
    corpus = set(ids)
    g = _videos().get(include=["embeddings", "metadatas"])
    new = [
        (i, e, m)
        for i, e, m in zip(g["ids"], g["embeddings"], g["metadatas"], strict=True)
        if i not in corpus and i not in FAILED and m.get("ingested_at", "") > CUTOFF
    ]
    new.sort(key=lambda r: r[2].get("ingested_at", ""))
    late_corpus = max(
        m.get("ingested_at", "")
        for i, m in zip(g["ids"], g["metadatas"], strict=True)
        if i in corpus
    )
    vault = Path(
        _visual().get(ids=[f"yt:{ids[0]}"], include=["metadatas"])["metadatas"][0]["image_path"]
    ).parents[3]
    x = unit(np.stack([np.asarray(e, float) for _, e, _ in new]))
    xy = fit(frozen["subject"]).transform(x)
    thumb = [f"sources/youtube/thumbnails/{i}-thumb.jpg" for i, _, _ in new]
    has = np.array([(vault / t).exists() for t in thumb])
    fmeta = dict(zip(g["ids"], g["metadatas"], strict=True))
    _save_npz(
        NEWCOMERS,
        ids=np.array([i for i, _, _ in new]),
        titles=np.array([m.get("title", "") for _, _, m in new]),
        creators=np.array([m.get("uploader", "") for _, _, m in new]),
        dates=np.array([str(m.get("date", "")) for _, _, m in new]),
        ingested_at=np.array([m.get("ingested_at", "") for _, _, m in new]),
        thumbs=np.array(thumb),
        has_thumb=has,
        subject=x,
        xy=xy,
        failed_ids=np.array(list(FAILED)),
        failed_titles=np.array([fmeta.get(i, {}).get("title", i) for i in FAILED]),
        failed_reasons=np.array(list(FAILED.values())),
        corpus_last_ingested=np.array(late_corpus),
    )
    print(
        f"newcomers: {len(new)} ({int(has.sum())} with a thumbnail), corpus last ingested {late_corpus}, "
        f"newest {new[-1][2].get('ingested_at')}; failed: {[fmeta.get(i, {}).get('title') for i in FAILED]}; "
        f"{time.time() - t0:.1f}s"
    )


def stage_looks() -> None:
    """Each video's distinct looks, placed by transform on the seed-7 shown fit (not fit)."""
    t0 = time.time()
    ids, frozen, _ = load_then()
    rec = record()
    f = fit(frozen["shown"])
    diff = float(np.max(np.abs(f.embedding_ - np.asarray(rec["layouts"]["shown"]))))
    mo = np.load(MOMENTS)
    row = {i: k for k, i in enumerate(ids)}
    lv = np.array([row[str(v)] for v in mo["look_video"]])
    xy = f.transform(mo["look_vec"])
    mv = np.array([row[str(v)] for v in mo["moment_video"]])
    order = np.lexsort((mo["moment_start"], mv))
    _save_npz(
        LOOKS_PLACED,
        ids=np.array(ids),
        look_row=lv,
        look_id=mo["look_id"],
        look_rep=mo["look_rep"],
        look_share=mo["look_share"],
        look_xy=xy.astype(np.float32),
        moment_row=mv[order],
        moment_look=mo["moment_look"][order],
        moment_start=mo["moment_start"][order],
        moment_end=mo["moment_end"][order],
        moment_rep=mo["moment_rep"][order],
        shown_refit_max_diff=np.array(diff),
    )
    print(
        f"looks: {len(xy)} looks, {len(mv)} moments placed by transform; shown seed-7 refit vs record max diff {diff}; "
        f"{time.time() - t0:.1f}s"
    )


def stage_reseeds() -> None:
    """Twenty UMAP seeds per space: the jitter a refit alone produces. Partial per space, resumable."""
    rec = record()
    ids, frozen, _ = load_then()
    for s in SPACES:
        part = OUT / f"reseeds-{s}.tmp-part.npz"
        if part.exists():
            continue
        t0 = time.time()
        lays = np.stack([fit(frozen[s], seed).embedding_ for seed in range(N_RESEEDS)]).astype(
            np.float32
        )
        ref = np.asarray(rec["layouts"][s])
        _save_npz(
            part,
            layouts=lays,
            residual=np.array([procrustes_residual(ref, x) for x in lays]),
            seed7_max_diff=np.array(float(np.max(np.abs(lays[SEED] - ref)))),
        )
        print(f"reseeds {s}: {time.time() - t0:.1f}s", flush=True)
    parts = {s: np.load(OUT / f"reseeds-{s}.tmp-part.npz") for s in SPACES}
    _save_npz(
        RESEEDS,
        spaces=np.array(SPACES),
        seeds=np.arange(N_RESEEDS),
        layouts=np.stack([parts[s]["layouts"] for s in SPACES]),
        residual=np.stack([parts[s]["residual"] for s in SPACES]),
        seed7_max_diff=np.array([float(parts[s]["seed7_max_diff"]) for s in SPACES]),
    )
    for s in SPACES:
        (OUT / f"reseeds-{s}.tmp-part.npz").unlink()
    z = np.load(RESEEDS)
    for s, r, d in zip(SPACES, z["residual"], z["seed7_max_diff"], strict=True):
        print(
            f"reseeds {s}: residual vs record median {np.median(r):.4f} [{r.min():.4f}, {r.max():.4f}], seed 7 max diff {d}"
        )


def _run_claim(spaces, up, path_json, path_npz) -> dict:
    c = claim(spaces, up, with_null_counts=True)
    nc, fp, nn, nnx = (c.pop(k) for k in ("_null_counts", "_first_perm", "_nn", "_nn_x"))
    _save_npz(
        path_npz,
        pairs=np.array([f"{a}|{b}" for a, b in ALL_PAIRS]),
        null_counts=np.stack([nc[f"{a}|{b}"] for a, b in ALL_PAIRS]),
        first_perm=np.stack([fp[f"{a}|{b}"] for a, b in ALL_PAIRS]),
        nn=np.stack([nn[s] for s in SPACES]).astype(np.int16),
        nn_no_same_creator=np.stack([nnx[s] for s in SPACES]).astype(np.int16),
    )
    _save_json(path_json, c)
    return c


def stage_claim() -> None:
    t0 = time.time()
    up = uploaders()
    ids, frozen, frozen_nn = load_then()
    then = _run_claim(frozen, up, CLAIM_THEN, NULLS_THEN)
    rep = reproduce(then)
    nn_same = all(np.array_equal(knn(frozen[s]), frozen_nn[s]) for s in SPACES)
    then["reproduces_record"] = rep
    then["nn_equal_stored"] = nn_same
    _save_json(CLAIM_THEN, then)
    tids, today = load_today()
    assert tids == ids
    now = _run_claim(today, up, CLAIM_TODAY, NULLS_TODAY)
    now["reproduces_record"] = reproduce(now)
    _save_json(CLAIM_TODAY, now)
    for name, c in (("then", then), ("today", now)):
        print(f"\n{name}: holds={c['holds']} {c['verdicts']}")
        for key, q in c["pairs"].items():
            print(
                f"  {key:18s} obs {q['observed']:.6f}  no-same {q['no_same_creator']:.6f}  "
                f"null p0.5/50/99.5 {q['null_p0_5']:.4f}/{q['null_p50']:.4f}/{q['null_p99_5']:.4f}  "
                f"zero {q['zero_share']:.3f}  CI {q['boot_ci95'][0]:.3f}-{q['boot_ci95'][1]:.3f}"
                + ("  NEW" if q["new"] else "")
            )
        print(
            f"  shown-cover {c['shown_minus_cover']}; sixth pair nearer: {c['sixth_pair']['nearer']}"
        )
        print(f"  reproduces record max diff {c['reproduces_record']['max']}")
    print(f"nn equal stored: {nn_same}; {time.time() - t0:.1f}s")


def stage_manifest() -> None:
    import umap

    derived = {
        p.name: sha256(p)
        for p in sorted(OUT.iterdir())
        if p.is_file() and p.name != MANIFEST.name and ".tmp" not in p.name
    }
    inputs = {str(p).replace(str(Path.home()), "~"): sha256(p) for p in (FROZEN, LOOKS, MOMENTS)}
    inputs[str(RESULTS.relative_to(REPO))] = sha256(RESULTS)
    _save_json(
        MANIFEST,
        {
            "day": "2026-12-09",
            "umap_learn": umap.__version__,
            "numpy": np.__version__,
            "inputs": inputs,
            "derived": derived,
        },
    )
    for k, v in {**inputs, **derived}.items():
        print(f"{v[:16]}  {k}")


def eye_seeds(rows: list[dict] | None = None) -> list[int]:
    """Row indexes of figure 02's four seeds, matched by title prefix."""
    rows = rows or items()
    out = []
    for q in EYE_SEEDS:
        hit = [k for k, r in enumerate(rows) if r["title"].lower().startswith(q.lower())]
        out.append(hit[0] if hit else -1)
    return out


def pending_commands() -> list[str]:
    """The laptop rerun that turns 'today' into a real 'now' (about 456 saves).

    <laptop> stands for the CUDA laptop's ssh destination (user, host and port), kept out of a public repo.
    """
    rep = "~/.ytk/replications/63-subject-vs-footage"
    return [
        "# Mac: sprites for the new saves, into the replication folder (network, resumable)",
        f"uv run python scripts/sprite_sweep.py   # writes ~/.ytk/sprites; point it at {rep}/sprites to keep the record's folder frozen",
        "uv run python scripts/sprite_looks.py   # no model, about 5 min",
        f"rsync -av {rep}/sprites/ <laptop>:~/ytk/sprites/",
        "ssh <laptop> \"tmux new-window -d -n embed 'cd ~/ytk && .venv/bin/python sprite_embed_cuda.py sprites emb'\"",
        "# laptop: SigLIP-2 over the new covers with the ytk visual indexer (same checkpoint and revision)",
        f"rsync -av <laptop>:~/ytk/emb/ {rep}/sprites-emb/",
        f"# Mac: build {rep}/now-456-spaces.npz (ids, subject, cover, shown, measured, uploaders) with three_spaces.py's recipe;",
        "#   measured: measured_from_looks(ids, fit_ids=the 426) so the standardization stays the record's",
    ]


# --- the field: covers as sprites, one draw call, morphing between spaces -------


def _vault() -> Path:
    from ytk.vault import _get_vault_path

    return _get_vault_path().resolve() / "second-brain"


VAULT = _vault()
BOX = (1.38, 0.70)  # half-width, half-height the field fills at camera distance 2.25
RELIEF_H = 1.6  # height of a save that agrees on all 15


def _fit_box(x: np.ndarray) -> float:
    return float(min(BOX[0] / np.abs(x[:, 0]).max(), BOX[1] / np.abs(x[:, 1]).max()))


def layout_transforms(lay: dict[str, np.ndarray]) -> dict[str, tuple]:
    """Per space (mean, rotation, scale). Subject is turned to its long axis; every
    other map is rotated (mirror allowed) onto subject's, never stretched."""
    from scipy.linalg import orthogonal_procrustes

    out = {}
    s0 = np.asarray(lay["subject"], float)
    mu0 = s0.mean(0)
    _, _, vt = np.linalg.svd(s0 - mu0, full_matrices=False)
    r0 = vt.T
    ref = (s0 - mu0) @ r0
    out["subject"] = (mu0, r0, _fit_box(ref))
    ref = ref / np.linalg.norm(ref)
    for s in SPACES[1:]:
        x = np.asarray(lay[s], float)
        mu = x.mean(0)
        xc = (x - mu) / np.linalg.norm(x - mu)
        r, _ = orthogonal_procrustes(xc, ref)
        out[s] = (mu, r, _fit_box((x - mu) @ r))
    return out


def apply_transform(t: tuple, x: np.ndarray) -> np.ndarray:
    mu, r, s = t
    return ((np.asarray(x, float) - mu) @ r * s).astype(np.float32)


def align_to(ref: np.ndarray, x: np.ndarray) -> np.ndarray:
    """x rotated, mirrored and scaled onto ref (Procrustes), in ref's own frame."""
    from scipy.linalg import orthogonal_procrustes

    mr, mx = ref.mean(0), x.mean(0)
    xc, rc = x - mx, ref - mr
    r, _ = orthogonal_procrustes(xc, rc)
    b = np.trace((xc @ r).T @ rc) / np.sum(xc**2)
    return b * xc @ r + mr


def _magma_hex(stops) -> list[str]:
    import matplotlib.colors as mcolors
    from plot_assets import saturated_magma

    cm = saturated_magma()
    return [mcolors.to_hex(cm(float(v))) for v in stops]


def look_tiles(p: int, rows: list[dict] | None = None) -> tuple[list, list[float]]:
    """Save p's distinct looks in time order, each its representative tile (80x45 PIL images).

    Consecutive moments of one look collapse to one, the same walk as field_inputs' look_seq.
    """
    from PIL import Image

    rows = rows or items()
    lp = np.load(LOOKS_PLACED)
    sel = np.flatnonzero(lp["moment_row"] == p)
    d = SPRITES / rows[p]["id"]
    g = json.loads((d / "grid.json").read_text())
    per = g["rows"] * g["cols"]
    sheets, tiles, starts, last = {}, [], [], -1
    for j in sel:
        look = int(lp["moment_look"][j])
        if look == last:
            continue
        last = look
        sh, k = divmod(int(lp["moment_rep"][j]), per)
        if sh not in sheets:
            sheets[sh] = Image.open(d / f"{sh:03d}.jpg").convert("RGB")
        im = sheets[sh]
        tw, th = im.width / g["cols"], im.height / g["rows"]
        rr, cc = divmod(k, g["cols"])
        tiles.append(_cell(im, (cc * tw, rr * th, (cc + 1) * tw, (rr + 1) * th)))
        starts.append(float(lp["moment_start"][j]))
    return tiles, starts


def tiles_jpeg(tiles: list) -> bytes:
    """One row of 80x45 cells, as the field's look_tiles."""
    import io

    from PIL import Image

    a = Image.new("RGB", (CELL_W * max(len(tiles), 1), CELL_H))
    for k, t in enumerate(tiles):
        a.paste(t.resize((CELL_W, CELL_H)), (k * CELL_W, 0))
    buf = io.BytesIO()
    a.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def newcomer_atlas(thumbs: list[str]) -> tuple[bytes, list[int], int, int]:
    """The newcomers' covers that exist on disk, one 16:9 cell each, as one JPEG."""
    import io

    from PIL import Image

    have = [t for t in thumbs if (VAULT / t).exists()]
    cols = max(1, min(COLS, len(have)))
    nrow = max(1, -(-len(have) // cols))
    a = np.zeros((nrow * CELL_H, cols * CELL_W, 3), np.uint8)
    cell = []
    k = 0
    for t in thumbs:
        if not (VAULT / t).exists():
            cell.append(-1)
            continue
        with Image.open(VAULT / t) as im:
            im = im.convert("RGB")
            gy, gx = divmod(k, cols)
            a[gy * CELL_H : (gy + 1) * CELL_H, gx * CELL_W : (gx + 1) * CELL_W] = np.asarray(
                _cell(im, (0, 0, im.width, im.height))
            )
        cell.append(k)
        k += 1
    buf = io.BytesIO()
    Image.fromarray(a).save(buf, "JPEG", quality=90)
    return buf.getvalue(), cell, cols, nrow


def field_inputs(rows: list[dict], then: dict, nulls: dict, today_layouts: dict) -> dict:
    """Every trait SpriteField needs, from the claim run on the frozen record.

    `then` is claim(..., with_null_counts=True) on spaces.npz; `nulls` its
    _null_counts/_first_perm/_nn/_nn_x. Positions are the record's own layouts.
    """
    from plot_assets import BG, DIM, FRAME, GOLD, MUTED, RED, TEXT

    rec = record()
    n = len(rows)
    tf = layout_transforms(rec["layouts"])
    pos = np.stack([apply_transform(tf[s], rec["layouts"][s]) for s in SPACES])
    pos_today = np.stack([apply_transform(tf[s], today_layouts[s]) for s in SPACES])
    rs = np.load(RESEEDS)
    trails, jitter = [], {}
    for k, s in enumerate(SPACES):
        ref = np.asarray(rec["layouts"][s], float)
        al = np.stack([apply_transform(tf[s], align_to(ref, x)) for x in rs["layouts"][k]])
        trails.append(al)
        jitter[s] = float(np.median(np.linalg.norm(al - pos[k][None], axis=2)))
    keys = [f"{a}|{b}" for a, b in ALL_PAIRS]
    ov = np.stack([np.asarray(then["pairs"][p]["per_save"], np.uint8) for p in keys])
    ovx = np.stack(
        [counts(nulls["_nn_x"][a], nulls["_nn_x"][b]).astype(np.uint8) for a, b in ALL_PAIRS]
    )
    nc = np.stack([nulls["_null_counts"][p] for p in keys]).astype(np.uint8)
    perm = np.stack([nulls["_first_perm"][p] for p in keys]).astype(np.int16)
    nn = np.stack([nulls["_nn"][s] for s in SPACES]).astype(np.int16)

    nw = np.load(NEWCOMERS)
    natlas, ncell, ncols, nrows = newcomer_atlas([str(t) for t in nw["thumbs"]])
    nxy = apply_transform(tf["subject"], nw["xy"])
    newcomers = [
        {
            "title": str(t),
            "creator": str(c),
            "date": f"{str(d)[:4]}-{str(d)[4:6]}-{str(d)[6:8]}" if len(str(d)) == 8 else str(d),
            "thumb": str(th) if ce >= 0 else "",
            "cell": int(ce),
            "x": float(x),
            "y": float(y),
        }
        for t, c, d, th, ce, (x, y) in zip(
            nw["titles"], nw["creators"], nw["dates"], nw["thumbs"], ncell, nxy, strict=True
        )
    ]

    lp = np.load(LOOKS_PLACED)
    lxy = apply_transform(tf["shown"], lp["look_xy"])
    gl = {
        (int(r), int(i)): g
        for g, (r, i) in enumerate(zip(lp["look_row"], lp["look_id"], strict=True))
    }
    ptr, seq, t0 = [0], [], []
    mrow, mlook, mstart = lp["moment_row"], lp["moment_look"], lp["moment_start"]
    for r in range(n):
        sel = np.flatnonzero(mrow == r)
        last = -1
        for j in sel:
            g = gl[(r, int(mlook[j]))]
            if g != last:
                seq.append(g)
                t0.append(float(mstart[j]))
                last = g
        ptr.append(len(seq))

    stats = [
        {
            "key": p,
            "a": SPACES.index(a),
            "b": SPACES.index(b),
            "label": f"{a} · {b}",
            "observed": then["pairs"][p]["observed"],
            "null_p50": then["pairs"][p]["null_p50"],
            "no_same": then["pairs"][p]["no_same_creator"],
            "new": then["pairs"][p]["new"],
        }
        for (a, b), p in zip(ALL_PAIRS, keys, strict=True)
    ]
    meta = [
        {
            "title": r["title"],
            "creator": r["creator"],
            "date": r["date"],
            "thumb": r["thumb"],
            "steady": r["steadiness"],
            "carrier": r["carrier"],
            "hue": r["hue"],
            "lum": r["lum"],
        }
        for r in rows
    ]
    z = np.load(LAYERS)
    seeds = eye_seeds(rows)
    return {
        "tour_pin": seeds[0],
        "layers": layer_bytes(),
        "grid": {"cols": int(z["geometry"][2]), "rows": int(z["geometry"][3])},
        "pos": pos.astype("<f4").tobytes(),
        "pos_today": pos_today.astype("<f4").tobytes(),
        "trails": np.stack(trails).astype("<f4").tobytes(),
        "nn": nn.astype("<i2").tobytes(),
        "perm": perm.astype("<i2").tobytes(),
        "overlap": ov.tobytes(),
        "overlap_x": ovx.tobytes(),
        "null_counts": nc.tobytes(),
        "pair_stats": stats,
        "meta": meta,
        "newcomers": newcomers,
        "newcomer_atlas": natlas,
        "newcomer_grid": {"cols": ncols, "rows": nrows},
        "look_xy": lxy.astype("<f4").tobytes(),
        "look_share": lp["look_share"].astype("<f4").tobytes(),
        "look_ptr": np.asarray(ptr, "<i4").tobytes(),
        "look_seq": np.asarray(seq, "<i4").tobytes(),
        "stats": {
            "k": K,
            "n": n,
            "n_shuffle": NULLS,
            "chance_count": K * K / (n - 1),
            "jitter": jitter,
            "today_moved": float(np.abs(pos_today - pos).max()),
            "relief_h": RELIEF_H,
            "seed": SEED,
            "align": {
                k: {"observed": v["observed"], "p50": v["p50"], "p99": v["p99"]}
                for k, v in alignment_null().items()
            },
        },
        "palette": {
            "bg": BG,
            "dim": DIM,
            "gold": GOLD,
            "muted": MUTED,
            "text": TEXT,
            "frame": FRAME,
            "red": RED,
            "ramp": _magma_hex([0.55, 0.7, 0.85, 0.95]),
        },
    }


_FIELD_CSS = r"""
.sf-root { position: relative; width: 100%; background: var(--bg); overflow: hidden;
  font-family: "Besley", "CMU Serif", Georgia, serif; color: var(--text); user-select: none; }
.sf-root canvas { display: block; cursor: grab; }
.sf-fade { position: absolute; left: 0; right: 0; pointer-events: none; z-index: 1; }
.sf-fade.t { top: 0; height: 120px; background: linear-gradient(100deg, var(--bg) 0%, var(--bg) 22%, rgba(0,0,0,0) 48%),
  linear-gradient(180deg, var(--bg) 0%, rgba(0,0,0,0) 100%); opacity: 0.92; }
.sf-fade.b { bottom: 0; height: 96px; background: linear-gradient(0deg, var(--bg) 0%, var(--bg) 18%, rgba(0,0,0,0) 100%); opacity: 0.9; }
.sf-top { position: absolute; left: 22px; top: 16px; display: flex; flex-direction: column; gap: 8px; pointer-events: none; z-index: 2; }
.sf-row { display: flex; gap: 20px; align-items: baseline; pointer-events: auto; flex-wrap: wrap; width: fit-content;
  background: rgba(8, 8, 10, 0.8); padding: 2px 10px; margin-left: -10px; border-radius: 2px; }
.sf-row.sm { gap: 16px; }
.sf-root button { background: none; border: 0; color: var(--muted); font: inherit; cursor: pointer; padding: 0; }
.sf-spaces button { font-size: 21px; letter-spacing: 0.005em; }
.sf-row.sm button { font-size: 14px; }
.sf-root button.on { color: var(--gold); }
.sf-root button:hover { color: var(--text); }
.sf-root button.on:hover { color: var(--gold); }
.sf-top .sep { color: var(--frame); font-size: 14px; }
.sf-top sup { font-size: 11px; color: var(--muted); margin-left: 2px; }
.sf-read { position: absolute; left: 22px; bottom: 16px; max-width: min(64%, 900px); font-size: 15px; line-height: 1.45; pointer-events: none; z-index: 2;
  background: rgba(8, 8, 10, 0.84); padding: 6px 12px; margin-left: -12px; border-radius: 2px; }
.sf-read:empty { display: none; }
.sf-read .big { font-size: 20px; color: var(--text); }
.sf-read .g { color: var(--gold); } .sf-read .d { color: var(--muted); } .sf-read .r { color: var(--red); }
.sf-legend { position: absolute; right: 22px; bottom: 16px; max-width: min(440px, 34%); font-size: 13px; line-height: 1.55; color: var(--muted); text-align: right; z-index: 2; }
.sf-legend .sf-key { font-size: 13px; border-bottom: 1px solid var(--frame); background: rgba(8, 8, 10, 0.84); padding: 4px 8px; }
.sf-legend .sf-keybody { display: none; text-align: left; margin-bottom: 8px; padding: 10px 12px; background: rgba(8, 8, 10, 0.9); border: 1px solid var(--frame); }
.sf-legend.open .sf-keybody { display: block; }
.sf-legend.open { display: flex; flex-direction: column-reverse; }
.sf-legend b { color: var(--text); font-weight: normal; }
.sf-card { position: absolute; pointer-events: none; opacity: 0; transition: opacity 140ms; width: 288px;
  background: rgba(8, 8, 10, 0.92); border: 1px solid var(--frame); padding: 10px; z-index: 3; }
.sf-card img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; margin-bottom: 8px; background: #000; }
.sf-card .t { font-size: 15px; line-height: 1.25; }
.sf-card .s { font-size: 12px; color: var(--muted); margin-top: 4px; }
.sf-card .strip { display: grid; grid-template-columns: repeat(8, 1fr); gap: 2px; margin-top: 8px; }
.sf-card .strip canvas { width: 100%; display: block; }
.sf-card .sw { margin-top: 8px; }
.sf-card .sw canvas { width: 100%; height: 12px; display: block; margin-top: 2px; }
.sf-card .k { font-size: 11px; color: var(--muted); margin-top: 6px; }
.sf-card .o { font-size: 13px; margin-top: 6px; }
@media (max-width: 900px) { .sf-legend { max-width: 60%; } .sf-read { max-width: 92%; bottom: 44px; } .sf-spaces button { font-size: 18px; } }
"""

_FIELD_ESM = r"""
import * as THREE from "https://esm.sh/three@0.170.0";
import { OrbitControls } from "https://esm.sh/three@0.170.0/examples/jsm/controls/OrbitControls.js?deps=three@0.170.0";

const SPACES = ["subject", "cover", "shown", "measured"];
const KIND = [0, 0, 1, 2];  // picture per space: cover, cover, footage, blurred mean tile
const DUR = 2.6, STAGGER = 0.5, ARC = 0.34, FOV = 40;
const TAN = Math.tan(THREE.MathUtils.degToRad(FOV / 2));
const PAD = { top: 104, bottom: 118, side: 30 };  // px kept clear for the words over the field
const TILT = THREE.MathUtils.degToRad(55);
// past about 2x the 80x45 atlas cells blur, so the wheel stops there
const ZOOM_IN = 0.5, ZOOM_OUT = 1.5;
const LAGS = [0.08, 0.16, 0.24];  // seconds each flight ghost runs behind its save
const RING = [0.66, 0.42];  // the pinned save's neighbors, set on an ellipse (half-axes)

const VERT = `
precision highp float;
uniform float uMix, uSize, uTime, uFrames, uStag, uArc, uHover;
attribute vec3 aFrom; attribute vec3 aTo; attribute vec2 aKind; attribute vec2 aSz;
attribute vec2 aCell; attribute float aDelay; attribute float aPhase; attribute float aRate; attribute float aId;
attribute vec4 aLook;
varying vec2 vUv; varying vec2 vCell; varying float vW; varying float vFoot; varying vec4 vLook;
varying float vHot; varying vec2 vKind; varying float vLift;
void main(){
  float w = clamp((uMix - aDelay * ${STAGGER.toFixed(2)} * uStag) / (1.0 - ${STAGGER.toFixed(2)} * uStag), 0.0, 1.0);
  w = w * w * (3.0 - 2.0 * w);
  float lift = sin(3.14159265 * w);
  vec3 p = mix(aFrom, aTo, w);
  p.z += lift * uArc;
  float hot = 1.0 - step(0.5, abs(aId - uHover));
  float sz = uSize * mix(aSz.x, aSz.y, w) * (1.0 + 1.5 * hot);
  p.xy += position.xy * sz * vec2(16.0 / 9.0, 1.0);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  mv.z += hot * 0.03;
  gl_Position = projectionMatrix * mv;
  vUv = uv; vCell = aCell; vW = w; vLook = aLook; vHot = hot; vKind = aKind; vLift = lift;
  vFoot = 1.0 + mod(floor(uTime * aRate + aPhase * uFrames), uFrames);
}`;

const FRAG = `
precision highp float;
precision highp sampler2DArray;
uniform sampler2DArray uAtlas; uniform vec2 uGrid; uniform float uMeasured; uniform float uAlpha; uniform float uPlate;
uniform vec3 uGold; uniform vec3 uDim;
varying vec2 vUv; varying vec2 vCell; varying float vW; varying float vFoot; varying vec4 vLook;
varying float vHot; varying vec2 vKind; varying float vLift;
vec3 pic(float kind, vec2 uv){
  float layer = kind < 0.5 ? 0.0 : (kind < 1.5 ? vFoot : uMeasured);
  vec3 c = texture(uAtlas, vec3(uv, layer)).rgb;
  if (kind > 1.5) {  // a mean of hundreds of tiles is a dull grey: lift it into the visible ramp
    float g = dot(c, vec3(0.299, 0.587, 0.114));
    c = clamp(mix(vec3(g), c, 1.8), 0.0, 1.0);
    c = pow(c, vec3(0.72));
  }
  return c;
}
void main(){
  vec2 d = min(vUv, 1.0 - vUv);
  float edge = min(d.x * 16.0 / 9.0, d.y);
  if (vKind.x > 2.5) {  // a relief null plate
    float pb = 1.0 - smoothstep(0.03, 0.06, edge);
    float pa = (0.14 + 0.5 * pb) * uPlate;
    if (pa < 0.01) discard;
    gl_FragColor = vec4(uDim * 1.9, pa);
    return;
  }
  vec2 uv = (vCell + vec2(vUv.x, 1.0 - vUv.y)) / uGrid;
  vec3 c = mix(pic(vKind.x, uv), pic(vKind.y, uv), vW);
  float g = dot(c, vec3(0.299, 0.587, 0.114));
  c = mix(c, vec3(g) * 0.8, vLook.w);
  vec2 e2 = smoothstep(0.0, 0.1, vUv) * smoothstep(0.0, 0.1, 1.0 - vUv);
  float a = mix(e2.x * e2.y, 1.0, vHot);
  float border = 1.0 - smoothstep(0.045, 0.075, edge);
  float frame = vLook.y;
  if (vLook.z > 0.5) { a *= mix(0.1, 1.0, border); if (frame < 0.5) frame = 2.0; }
  if (frame > 0.5) {
    vec3 fc = frame < 1.5 ? uGold : uDim * 1.8;
    c = mix(c, fc, border);
    a = max(a, border);
  }
  a *= vLook.x * mix(uAlpha, 1.0, vHot);
  if (a < 0.02) discard;
  gl_FragColor = vec4(c, a);
}`;

// a flight ghost: the save's outline a moment behind it, only while it is in the air
const TRAIL_FRAG = `
precision highp float;
uniform vec3 uDim; uniform float uFade;
varying vec2 vUv; varying vec4 vLook; varying float vLift; varying vec2 vKind;
void main(){
  if (vKind.x > 2.5) discard;
  vec2 d = min(vUv, 1.0 - vUv);
  float edge = min(d.x * 16.0 / 9.0, d.y);
  float border = 1.0 - smoothstep(0.03, 0.08, edge);
  float a = (0.06 + 0.5 * border) * vLift * uFade * min(vLook.x * 2.0, 1.0);
  if (a < 0.01) discard;
  gl_FragColor = vec4(uDim * 2.0, a);
}`;

const NEW_VERT = `
precision highp float;
uniform float uSize;
attribute vec3 aP; attribute vec2 aCell; attribute float aHas;
varying vec2 vUv; varying vec2 vCell; varying float vHas;
void main(){
  vec3 p = aP; p.xy += position.xy * uSize * vec2(16.0 / 9.0, 1.0);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  vUv = uv; vCell = aCell; vHas = aHas;
}`;
const NEW_FRAG = `
precision highp float;
uniform sampler2D uTex; uniform vec2 uGrid; uniform vec3 uDim; uniform float uAlpha;
varying vec2 vUv; varying vec2 vCell; varying float vHas;
void main(){
  vec2 d = min(vUv, 1.0 - vUv);
  float edge = min(d.x * 16.0 / 9.0, d.y);
  float border = 1.0 - smoothstep(0.04, 0.07, edge);
  if (vHas < 0.5) { gl_FragColor = vec4(uDim * 1.3, border * uAlpha * 0.75); return; }
  vec2 uv = (vCell + vec2(vUv.x, 1.0 - vUv.y)) / uGrid;
  vec3 c = texture2D(uTex, uv).rgb;
  vec2 e2 = smoothstep(0.0, 0.1, vUv) * smoothstep(0.0, 0.1, 1.0 - vUv);
  gl_FragColor = vec4(c, e2.x * e2.y * uAlpha);
}`;
// the pinned save's looks, each its own representative tile, in time order
const TILE_VERT = `
precision highp float;
uniform float uSize;
attribute vec3 aP; attribute float aK;
varying vec2 vUv; varying float vK;
void main(){
  vec3 p = aP; p.xy += position.xy * uSize * vec2(16.0 / 9.0, 1.0);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  vUv = uv; vK = aK;
}`;
const TILE_FRAG = `
precision highp float;
uniform sampler2D uTex; uniform float uCount; uniform float uAlpha; uniform vec3 uEdge;
varying vec2 vUv; varying float vK;
void main(){
  vec2 uv = vec2((vK + vUv.x) / uCount, 1.0 - vUv.y);
  vec3 c = texture2D(uTex, uv).rgb;
  vec2 d = min(vUv, 1.0 - vUv);
  float edge = min(d.x * 16.0 / 9.0, d.y);
  float border = 1.0 - smoothstep(0.03, 0.06, edge);
  gl_FragColor = vec4(mix(c, uEdge, border * 0.8), uAlpha);
}`;

const view = (dv, T) => new T(dv.buffer.slice(dv.byteOffset, dv.byteOffset + dv.byteLength));
const hex3 = (h) => new THREE.Color(h);

async function decode(dv) {
  const bytes = new Uint8Array(dv.buffer, dv.byteOffset, dv.byteLength);
  const bmp = await createImageBitmap(new Blob([bytes], { type: "image/jpeg" }));
  const cv = new OffscreenCanvas(bmp.width, bmp.height);
  const cx = cv.getContext("2d");
  cx.drawImage(bmp, 0, 0);
  return { bmp, w: bmp.width, h: bmp.height, px: cx.getImageData(0, 0, bmp.width, bmp.height).data };
}

function quadGeo(n) {
  const g = new THREE.InstancedBufferGeometry();
  const q = new THREE.PlaneGeometry(1, 1);
  g.index = q.index;
  g.setAttribute("position", q.getAttribute("position"));
  g.setAttribute("uv", q.getAttribute("uv"));
  g.instanceCount = n;
  return g;
}

async function render({ model, el, signal }) {
  const pal = model.get("palette");
  let H = 600;
  el.classList.add("sf-root");
  for (const [k, v] of Object.entries(pal)) if (typeof v === "string") el.style.setProperty("--" + k, v);

  const top = document.createElement("div"); top.className = "sf-top";
  const read = document.createElement("div"); read.className = "sf-read";
  const legend = document.createElement("div"); legend.className = "sf-legend";
  const card = document.createElement("div"); card.className = "sf-card";
  const fadeT = document.createElement("div"); fadeT.className = "sf-fade t";
  const fadeB = document.createElement("div"); fadeB.className = "sf-fade b";
  el.append(fadeT, fadeB, top, read, legend, card);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setClearColor(new THREE.Color(pal.bg), 1);
  el.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.01, 60);
  camera.position.set(0, 0, 2.4);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.enableZoom = false;  // the wheel scrolls the page; ctrl, cmd or a pinch zooms (below)
  controls.autoRotate = false;
  controls.maxPolarAngle = 1.2;  // past about 70 degrees flat covers turn edge-on and read as streaks

  // ---- data
  const meta = model.get("meta"), n = meta.length;
  const stats = model.get("stats"), K = stats.k;
  const pairs = model.get("pair_stats");
  const pos = view(model.get("pos"), Float32Array);
  const posToday = view(model.get("pos_today"), Float32Array);
  const trails = view(model.get("trails"), Float32Array);
  const NN = view(model.get("nn"), Int16Array);
  const PERM = view(model.get("perm"), Int16Array);
  const OV = view(model.get("overlap"), Uint8Array);
  const OVX = view(model.get("overlap_x"), Uint8Array);
  const NC = view(model.get("null_counts"), Uint8Array);
  const NS = stats.n_shuffle, NSEED = trails.length / (4 * n * 2);
  const lookXY = view(model.get("look_xy"), Float32Array);
  const lookPtr = view(model.get("look_ptr"), Int32Array);
  const lookSeq = view(model.get("look_seq"), Int32Array);
  const grid = model.get("grid");
  const imgs = await Promise.all(model.get("layers").map(decode));
  if (signal.aborted) return;
  const AW = imgs[0].w, AH = imgs[0].h, L = imgs.length;
  const stack = new Uint8Array(AW * AH * 4 * L);
  imgs.forEach((im, i) => stack.set(im.px, i * AW * AH * 4));
  const tex = new THREE.DataArrayTexture(stack, AW, AH, L);
  tex.colorSpace = THREE.NoColorSpace;  // raw bytes out; an sRGB decode here darkens every cover
  tex.minFilter = THREE.LinearFilter; tex.magFilter = THREE.LinearFilter; tex.needsUpdate = true;

  const pairIndex = (a, b) => pairs.findIndex(p => (p.a === a && p.b === b) || (p.a === b && p.b === a));
  const nnOf = (s, i) => NN.subarray((s * n + i) * K, (s * n + i + 1) * K);
  const xy = (arr, s, i) => [arr[(s * n + i) * 2], arr[(s * n + i) * 2 + 1]];
  const steadyLo = Math.min(...meta.map(m => m.steady)), steadyHi = Math.max(...meta.map(m => m.steady));

  // per space, each save's size: smaller where the map is crowded (distance to its 4th nearest)
  const crowd = SPACES.map((_, s) => {
    const out = new Float32Array(n), d = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const [xi, yi] = xy(pos, s, i);
      for (let j = 0; j < n; j++) { const [xj, yj] = xy(pos, s, j); d[j] = j === i ? 1e9 : Math.hypot(xi - xj, yi - yj); }
      out[i] = Array.from(d).sort((a, b) => a - b)[3];
    }
    const med = Array.from(out).sort((a, b) => a - b)[n >> 1];
    for (let i = 0; i < n; i++) out[i] = Math.min(Math.max(Math.sqrt(out[i] / med), 0.5), 1.15);
    return out;
  });

  // ---- canonical per-save state; the GPU copy is the same, sorted back to front each frame
  const N2 = 2 * n;  // instances n..2n-1 are the relief null plates, sorted with the saves
  const cF = new Float32Array(N2 * 3), cT = new Float32Array(N2 * 3), cur = new Float32Array(N2 * 3);
  const cKind = new Float32Array(N2 * 2), cSz = new Float32Array(N2 * 2), cLook = new Float32Array(N2 * 4);
  const cCell = new Float32Array(N2 * 2), cDelay = new Float32Array(N2), cPhase = new Float32Array(N2), cRate = new Float32Array(N2);
  const sxRank = Array.from({ length: n }, (_, i) => i).sort((a, b) => pos[2 * a] - pos[2 * b]);
  sxRank.forEach((i, r) => { cDelay[i] = r / (n - 1); });  // the pour crosses the subject map as drawn, left to right
  for (let i = 0; i < n; i++) {
    cCell[2 * i] = i % grid.cols; cCell[2 * i + 1] = Math.floor(i / grid.cols);
    cPhase[i] = ((i * 0.6180339) % 1);
    const flick = (steadyHi - meta[i].steady) / (steadyHi - steadyLo);
    cRate[i] = 0.35 + 3.2 * flick;
    cLook[4 * i] = 1;
    cKind[2 * (n + i)] = cKind[2 * (n + i) + 1] = 3;
  }
  const geo = quadGeo(N2);
  const mk = (size) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(N2 * size), size); a.setUsage(THREE.DynamicDrawUsage); return a; };
  const G = {
    aFrom: [mk(3), cF, 3], aTo: [mk(3), cT, 3], aKind: [mk(2), cKind, 2], aSz: [mk(2), cSz, 2], aLook: [mk(4), cLook, 4],
    aCell: [mk(2), cCell, 2], aDelay: [mk(1), cDelay, 1], aPhase: [mk(1), cPhase, 1], aRate: [mk(1), cRate, 1],
  };
  const aId = mk(1);
  for (const [k, [a]] of Object.entries(G)) geo.setAttribute(k, a);
  geo.setAttribute("aId", aId);
  const order = Array.from({ length: N2 }, (_, i) => i), key = new Float32Array(N2);
  const uniforms = {
    uMix: { value: 1 }, uSize: { value: 0.09 }, uTime: { value: 0 }, uFrames: { value: L - 2 }, uStag: { value: 1 }, uArc: { value: 0 },
    uHover: { value: -1 }, uAtlas: { value: tex }, uGrid: { value: new THREE.Vector2(grid.cols, grid.rows) },
    uMeasured: { value: L - 1 }, uGold: { value: hex3(pal.gold) }, uDim: { value: hex3(pal.dim) }, uAlpha: { value: 1 }, uPlate: { value: 0 },
  };
  // sorted back to front, so no depth buffer: coplanar covers would fight in it
  const mat = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms, transparent: true, depthWrite: false, depthTest: false });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;  // positions live in the shader; the CPU bounding box is wrong
  mesh.renderOrder = 2;
  scene.add(mesh);
  const trailMeshes = LAGS.map((lag, k) => {
    const u = { ...uniforms, uMix: { value: 1 }, uFade: { value: 0.75 - 0.2 * k } };
    const m = new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: TRAIL_FRAG, uniforms: u, transparent: true, depthWrite: false, depthTest: false }));
    m.frustumCulled = false; m.renderOrder = 1; scene.add(m);
    return { lag, u, m };
  });

  // ---- newcomers: subject only, placed by transform
  const NEW = model.get("newcomers"), nN = NEW.length;
  const nimg = await decode(model.get("newcomer_atlas"));
  if (signal.aborted) return;
  const ntex = new THREE.DataTexture(nimg.px, nimg.w, nimg.h, THREE.RGBAFormat);
  ntex.colorSpace = THREE.NoColorSpace; ntex.flipY = false; ntex.minFilter = THREE.LinearFilter; ntex.magFilter = THREE.LinearFilter; ntex.needsUpdate = true;
  const nGeo = quadGeo(nN);
  const nP = new Float32Array(nN * 3), nCell = new Float32Array(nN * 2), nHas = new Float32Array(nN);
  const ng = model.get("newcomer_grid");
  NEW.forEach((m, j) => {
    nP[3 * j] = m.x; nP[3 * j + 1] = m.y; nP[3 * j + 2] = 0.01;
    nHas[j] = m.cell >= 0 ? 1 : 0;
    nCell[2 * j] = Math.max(m.cell, 0) % ng.cols; nCell[2 * j + 1] = Math.floor(Math.max(m.cell, 0) / ng.cols);
  });
  nGeo.setAttribute("aP", new THREE.InstancedBufferAttribute(nP, 3));
  nGeo.setAttribute("aCell", new THREE.InstancedBufferAttribute(nCell, 2));
  nGeo.setAttribute("aHas", new THREE.InstancedBufferAttribute(nHas, 1));
  const nUni = { uSize: { value: 0.085 }, uTex: { value: ntex }, uGrid: { value: new THREE.Vector2(ng.cols, ng.rows) }, uDim: { value: hex3(pal.dim) }, uAlpha: { value: 0 } };
  const nMat = new THREE.ShaderMaterial({ vertexShader: NEW_VERT, fragmentShader: NEW_FRAG, uniforms: nUni, transparent: true, depthWrite: false });
  const newMesh = new THREE.Mesh(nGeo, nMat); newMesh.frustumCulled = false; newMesh.renderOrder = 4; scene.add(newMesh);

  // ---- reseed dust (today), threads (pin), the looks path (pin, shown)
  const tGeo = new THREE.BufferGeometry();
  const tPos = new Float32Array(NSEED * n * 3);
  tGeo.setAttribute("position", new THREE.BufferAttribute(tPos, 3));
  const tMat = new THREE.PointsMaterial({ color: hex3(pal.dim).multiplyScalar(2.2), size: 2.4, sizeAttenuation: false, transparent: true, opacity: 0, depthWrite: false });
  const dust = new THREE.Points(tGeo, tMat); dust.frustumCulled = false; dust.renderOrder = 0; scene.add(dust);

  const thGeo = new THREE.BufferGeometry();
  const thPos = new Float32Array(K * 2 * 3), thCol = new Float32Array(K * 2 * 3);
  thGeo.setAttribute("position", new THREE.BufferAttribute(thPos, 3));
  thGeo.setAttribute("color", new THREE.BufferAttribute(thCol, 3));
  const thMat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.5, depthWrite: false, depthTest: false });
  const threads = new THREE.LineSegments(thGeo, thMat); threads.frustumCulled = false; threads.visible = false; threads.renderOrder = 1; scene.add(threads);

  const pathMat = new THREE.LineBasicMaterial({ color: hex3(pal.ramp[0]), transparent: true, opacity: 0.45, depthWrite: false, depthTest: false });
  const ghostPathMat = new THREE.LineBasicMaterial({ color: hex3(pal.dim).multiplyScalar(2.6), transparent: true, opacity: 0.8, depthWrite: false, depthTest: false });
  const path = new THREE.Line(new THREE.BufferGeometry(), pathMat); path.frustumCulled = false; path.renderOrder = 5;
  const ghostPath = new THREE.Line(new THREE.BufferGeometry(), ghostPathMat); ghostPath.frustumCulled = false; ghostPath.renderOrder = 5;
  const tileUni = { uSize: { value: 0.05 }, uTex: { value: null }, uCount: { value: 1 }, uAlpha: { value: 1 }, uEdge: { value: hex3(pal.ramp[1]) } };
  const tileMat = new THREE.ShaderMaterial({ vertexShader: TILE_VERT, fragmentShader: TILE_FRAG, uniforms: tileUni, transparent: true, depthWrite: false, depthTest: false });
  let tileMesh = null;
  scene.add(path, ghostPath);
  path.visible = ghostPath.visible = false;

  // ---- morph state
  const kF = new Float32Array(n), kT = new Float32Array(n);
  let mixv = 1, dur = DUR, pinSpace = -1, lastShown = -1, refit = null, showLooks = false;
  const mixHist = [];
  const S = () => model.get("space");
  const today = () => model.get("epoch") === "today";
  const epochPos = () => (today() ? posToday : pos);
  function activePair() {
    const p = model.get("pinned"), s = S();
    if (p >= 0 && pinSpace >= 0 && pinSpace !== s) return pairIndex(pinSpace, s);
    return model.get("pair");
  }
  const permFor = (pr) => PERM.subarray(pr * n, (pr + 1) * n);
  const ringOn = () => model.get("pinned") >= 0 && S() === pinSpace && !model.get("shuffled") && !model.get("relief") && !refit && !showLooks;
  function fillTarget() {
    const s = S(), P = epochPos(), shuf = model.get("shuffled"), relief = model.get("relief");
    const pr = activePair(), perm = permFor(pr), ov = model.get("no_same") ? OVX : OV;
    for (let i = 0; i < n; i++) {
      const j = shuf ? perm[i] : i;
      let x, y;
      if (refit) { const o = ((s * NSEED + refit.seeds[refit.k]) * n + i) * 2; x = trails[o]; y = trails[o + 1]; }
      else[x, y] = xy(P, s, j);
      cT[3 * i] = x; cT[3 * i + 1] = y;
      cT[3 * i + 2] = relief ? (ov[pr * n + i] / K) * stats.relief_h : 0;
      kT[i] = KIND[s];
      cSz[2 * i + 1] = crowd[s][shuf ? j : i];
    }
    const p = model.get("pinned");
    if (p >= 0) {
      cSz[2 * p + 1] = 1.45;
      if (ringOn()) {
        const cx = cT[3 * p], cy = cT[3 * p + 1];
        const nb = Array.from(nnOf(pinSpace, p)).map(j => [j, Math.atan2(cT[3 * j + 1] - cy, cT[3 * j] - cx)]).sort((a, b) => a[1] - b[1]);
        nb.forEach(([j], k) => {
          const t = nb[0][1] + (2 * Math.PI * k) / nb.length;
          cT[3 * j] = cx + RING[0] * Math.cos(t); cT[3 * j + 1] = cy + RING[1] * Math.sin(t); cSz[2 * j + 1] = 1.2;
        });
      } else for (const j of nnOf(pinSpace, p)) cSz[2 * j + 1] = Math.max(cSz[2 * j + 1], 1.05);
    }
  }
  function wOf(i, m = mixv) {
    const st = uniforms.uStag.value;
    let w = Math.min(Math.max((m - cDelay[i] * STAGGER * st) / (1 - STAGGER * st), 0), 1);
    return w * w * (3 - 2 * w);
  }
  function retarget(instant, opts = {}) {
    for (let i = 0; i < n; i++) { kF[i] = wOf(i) > 0.5 ? kT[i] : kF[i]; cSz[2 * i] = cSz[2 * i] + (cSz[2 * i + 1] - cSz[2 * i]) * wOf(i); }
    cF.set(cur.subarray(0, 3 * n));
    fillTarget();
    dur = opts.dur || DUR;
    uniforms.uStag.value = opts.stag ?? 1;
    uniforms.uArc.value = opts.arc ?? ARC;
    mixv = instant ? 1 : 0;
    mixHist.length = 0;
    if (instant) { cF.set(cT.subarray(0, 3 * n)); kF.set(kT); for (let i = 0; i < n; i++) cSz[2 * i] = cSz[2 * i + 1]; }
    for (let i = 0; i < n; i++) { cKind[2 * i] = kF[i]; cKind[2 * i + 1] = kT[i]; }
    updatePlates(); updateDust(); updateLooks(); fitView();
  }
  function cpuPositions() {
    const arc = uniforms.uArc.value;
    for (let i = 0; i < N2; i++) {
      const w = wOf(i);
      for (let d = 0; d < 3; d++) cur[3 * i + d] = cF[3 * i + d] + (cT[3 * i + d] - cF[3 * i + d]) * w;
      cur[3 * i + 2] += Math.sin(Math.PI * w) * arc;
    }
  }
  function updatePlates() {
    const pr = activePair(), ov = model.get("no_same") ? OVX : OV;
    let above = 0;
    const h = new Uint16Array(K + 1);
    for (let i = 0; i < n; i++) {
      h.fill(0);
      for (let k = 0; k < NS; k++) h[NC[(pr * NS + k) * n + i]]++;
      // 99.5th percentile of 200: the value with at most 1 shuffle above it
      let c = K, acc = 0;
      for (; c > 0; c--) { acc += h[c]; if (acc > NS * 0.005) break; }
      const q = 3 * (n + i);
      cF[q] = cT[q] = cT[3 * i]; cF[q + 1] = cT[q + 1] = cT[3 * i + 1]; cF[q + 2] = cT[q + 2] = (c / K) * stats.relief_h - 0.002;
      cSz[2 * (n + i)] = cSz[2 * (n + i) + 1] = cSz[2 * i + 1];
      cLook[4 * (n + i)] = 1;
      above += ov[pr * n + i] > c ? 1 : 0;
    }
    stats._above = above;
  }
  function updateDust() {
    const s = S();
    for (let k = 0; k < NSEED; k++) for (let i = 0; i < n; i++) {
      const o = ((s * NSEED + k) * n + i) * 2, q = (k * n + i) * 3;
      tPos[q] = trails[o]; tPos[q + 1] = trails[o + 1]; tPos[q + 2] = -0.004;
    }
    tGeo.attributes.position.needsUpdate = true;
  }

  // ---- neighbors, lighting and the readout
  function neighborsIn(s, i) {
    if (model.get("shuffled") && pinSpace >= 0 && s !== pinSpace) {
      const perm = permFor(pairIndex(pinSpace, s));
      const inv = new Int32Array(n);
      for (let j = 0; j < n; j++) inv[perm[j]] = j;
      return Array.from(nnOf(s, perm[i]), q => inv[q]);
    }
    return Array.from(nnOf(s, i));
  }
  const f3 = (x) => x.toFixed(3);
  let pinN = [], pinShared = new Set();
  function updateLooks() {
    const p = model.get("pinned"), s = S(), hl = model.get("highlight") || [];
    const A = cLook;
    for (let i = 0; i < n; i++) { A[4 * i] = 1; A[4 * i + 1] = 0; A[4 * i + 2] = 0; A[4 * i + 3] = 0; }
    threads.visible = false;
    let html = "";
    if (p >= 0) {
      for (let i = 0; i < n; i++) { A[4 * i] = 0.1; A[4 * i + 3] = 0.7; }
      pinN = Array.from(nnOf(pinSpace, p));
      const nb = new Set(neighborsIn(s, p));
      pinShared = new Set(pinN.filter(j => nb.has(j)));
      const moved = s !== pinSpace;
      for (const j of pinN) {
        A[4 * j] = 1; A[4 * j + 3] = 0;
        if (moved) { const sh = pinShared.has(j); A[4 * j + 1] = sh ? 1 : 2; A[4 * j + 3] = sh ? 0 : 0.6; A[4 * j] = sh ? 1 : 0.75; }
        if (meta[j].creator && meta[j].creator === meta[p].creator) A[4 * j + 2] = 1;
      }
      A[4 * p] = 1; A[4 * p + 3] = 0; A[4 * p + 1] = 1;
      threads.visible = true;
      const t = meta[p].title;
      if (!moved) {
        html = `<div class="big">${esc(t)}</div><div class="d">pinned in ${SPACES[pinSpace]}: its ${K} nearest ` +
          (ringOn() ? `stand around it in a ring (their order around it kept, distances not)` : `are lit`) +
          `. Change the space and watch whether they stay.</div>`;
      } else {
        const pr = pairIndex(pinSpace, s), ps = pairs[pr], c = pinShared.size;
        let ge = 0;
        for (let k = 0; k < NS; k++) if (NC[(pr * NS + k) * n + p] >= c) ge++;
        const y = Math.round((100 * ge) / NS);
        const shuf = model.get("shuffled");
        html = `<div class="big"><span class="g">${c} of ${K}</span> still near${shuf ? ' <span class="d">(pairing shuffled)</span>' : ""}</div>` +
          `<div class="d">${SPACES[pinSpace]} to ${SPACES[s]} · chance ${stats.chance_count.toFixed(2)} · corpus ${f3(ps.observed)} · shuffled ${f3(ps.null_p50)} · ` +
          (y > 5 ? `within chance: as high or higher in ${y}% of this save's ${NS} shuffles`
            : ge === 0 ? `higher than in any of this save's ${NS} shuffles`
            : `as high or higher in only ${ge} of this save's ${NS} shuffles`) + `</div>` +
          `<div class="d">${esc(t)}</div>`;
      }
    } else if (hl.length) {
      const set = new Set(hl);
      for (let i = 0; i < n; i++) { A[4 * i] = set.has(i) ? 1 : 0.14; A[4 * i + 3] = set.has(i) ? 0 : 0.6; A[4 * i + 1] = set.has(i) ? 1 : 0; }
      html = `<div class="d">lit from the page below: ${hl.length} saves</div>`;
    } else {
      html = `<div class="d">Click a save to pin it, then change the space.</div>`;
    }
    if (refit) {
      html = `<div class="big"><span class="g">refit ${refit.k + 1} of ${refit.seeds.length}</span> <span class="d">UMAP seed ${refit.seeds[refit.k]}, the same vectors</span></div>` +
        `<div class="d">a refit alone moves the median save ${stats.jitter[SPACES[s]].toFixed(3)} in ${SPACES[s]}; the ghosts are where it has just been</div>`;
    } else if (today()) {
      html += `<div class="d">today lands exactly on then: the largest move of any save is <span class="g">${stats.today_moved.toFixed(3)}</span>, ` +
        `inside a refit's own spread (median ${stats.jitter[SPACES[s]].toFixed(3)}; grey dust, ${NSEED} seeds). ` +
        (s === 0 ? `${nN} newcomers stand in subject only, placed by transform.` : `Newcomers show in subject only.`) + `</div>`;
    }
    if (model.get("relief")) {
      const pr = activePair(), ps = pairs[pr];
      html += `<div class="d">relief: height = how many of ${K} neighbors ${ps.label} agree on${model.get("no_same") ? ", same creator removed" : ""}; ` +
        `the faint plates stand at each save's own 99.5th percentile over ${NS} shuffles. <span class="g">${stats._above}</span> of ${n} stand above theirs.</div>`;
    }
    read.innerHTML = html;
    lookPath();
  }
  function lookPath() {
    const p = model.get("pinned");
    const on = showLooks && p >= 0 && pinSpace === 2 && S() === 2 && !model.get("relief") && !model.get("shuffled") && !refit;
    path.visible = ghostPath.visible = on;
    if (tileMesh) tileMesh.visible = on && model.get("look_tiles_for") === p;
    if (!on) return;
    const a = lookPtr[p], b = lookPtr[p + 1], m = b - a;
    const pts = new Float32Array(m * 3);
    for (let k = 0; k < m; k++) { const g = lookSeq[a + k]; pts[3 * k] = lookXY[2 * g]; pts[3 * k + 1] = lookXY[2 * g + 1]; pts[3 * k + 2] = 0.02; }
    path.geometry.setAttribute("position", new THREE.BufferAttribute(pts, 3));
    const ord = Array.from({ length: m }, (_, k) => k);
    let seed = p + 1;
    for (let k = m - 1; k > 0; k--) { seed = (seed * 16807) % 2147483647; const r = seed % (k + 1); [ord[k], ord[r]] = [ord[r], ord[k]]; }
    const gp = new Float32Array(m * 3);
    ord.forEach((o, k) => { gp[3 * k] = pts[3 * o]; gp[3 * k + 1] = pts[3 * o + 1]; gp[3 * k + 2] = 0.015; });
    ghostPath.geometry.setAttribute("position", new THREE.BufferAttribute(gp, 3));
    if (tileMesh && tileMesh.visible) {
      const ap = tileMesh.geometry.getAttribute("aP");
      for (let k = 0; k < Math.min(m, ap.count); k++) { ap.array[3 * k] = pts[3 * k]; ap.array[3 * k + 1] = pts[3 * k + 1]; ap.array[3 * k + 2] = 0.03 + 0.0004 * k; }
      ap.needsUpdate = true;
    }
  }
  async function loadTiles() {
    const b = model.get("look_tiles");
    if (tileMesh) { scene.remove(tileMesh); tileMesh.geometry.dispose(); tileMesh = null; }
    if (!b || !b.byteLength) return;
    const im = await decode(b);
    if (signal.aborted) return;
    const m = Math.round(im.w / 80);
    const t = new THREE.DataTexture(im.px, im.w, im.h, THREE.RGBAFormat);
    t.colorSpace = THREE.NoColorSpace; t.flipY = false; t.minFilter = THREE.LinearFilter; t.magFilter = THREE.LinearFilter; t.needsUpdate = true;
    if (tileUni.uTex.value) tileUni.uTex.value.dispose();
    tileUni.uTex.value = t; tileUni.uCount.value = m;
    const g = quadGeo(m);
    g.setAttribute("aP", new THREE.InstancedBufferAttribute(new Float32Array(m * 3), 3));
    g.setAttribute("aK", new THREE.InstancedBufferAttribute(Float32Array.from({ length: m }, (_, k) => k), 1));
    tileMesh = new THREE.Mesh(g, tileMat); tileMesh.frustumCulled = false; tileMesh.renderOrder = 6; scene.add(tileMesh);
    lookPath();
  }
  function updateThreads() {
    const p = model.get("pinned");
    if (p < 0 || !threads.visible) return;
    const gold = hex3(pal.gold), dim = hex3(pal.dim).multiplyScalar(1.6), moved = S() !== pinSpace;
    pinN.forEach((j, k) => {
      for (let d = 0; d < 3; d++) { thPos[6 * k + d] = cur[3 * p + d]; thPos[6 * k + 3 + d] = cur[3 * j + d]; }
      const c = !moved || pinShared.has(j) ? gold : dim;
      for (let e = 0; e < 2; e++) { thCol[6 * k + 3 * e] = c.r; thCol[6 * k + 3 * e + 1] = c.g; thCol[6 * k + 3 * e + 2] = c.b; }
    });
    thGeo.attributes.position.needsUpdate = true; thGeo.attributes.color.needsUpdate = true;
  }
  const esc = (s) => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // ---- camera: fit the cloud into the canvas clear of the words, tilt for relief
  const goal = { pos: new THREE.Vector3(0, 0, 2.4), tgt: new THREE.Vector3() };
  let camTween = 0, fitD = 2.4;
  function fitView() {
    const W = el.clientWidth || 800;
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (let i = 0; i < n; i++) {
      const hw = 0.1 * cSz[2 * i + 1] * 0.9, hh = 0.05 * cSz[2 * i + 1];
      x0 = Math.min(x0, cT[3 * i] - hw); x1 = Math.max(x1, cT[3 * i] + hw);
      y0 = Math.min(y0, cT[3 * i + 1] - hh); y1 = Math.max(y1, cT[3 * i + 1] + hh);
    }
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, hx = (x1 - x0) / 2, hy = (y1 - y0) / 2;
    const fy = (H - PAD.top - PAD.bottom) / H, fx = (W - 2 * PAD.side) / W, asp = W / H;
    const d = Math.max(hy / (TAN * fy), hx / (TAN * asp * fx));
    fitD = d;
    if (model.get("relief")) {
      let zmax = 0;
      for (let i = 0; i < n; i++) zmax = Math.max(zmax, cT[3 * i + 2]);
      // raised saves come toward the camera: back off by their height so the tallest stays in frame
      const dr = d * 1.35 + 1.8 * zmax;
      goal.tgt.set(cx, cy + 0.1 * hy, 0.2);
      goal.pos.set(cx, cy + 0.1 * hy - dr * Math.sin(TILT), 0.2 + dr * Math.cos(TILT));
    } else {
      const off = ((PAD.top - PAD.bottom) / 2 / H) * 2 * d * TAN;
      goal.tgt.set(cx, cy + off, 0);
      goal.pos.set(cx, cy + off, d);
    }
    camTween = 2.2;
  }
  controls.addEventListener("start", () => { camTween = 0; });

  // ---- controls: words only, gold when on
  const mkBtn = (parent, label, on) => { const b = document.createElement("button"); b.innerHTML = label; b.onclick = (e) => { e.stopPropagation(); on(); }; parent.append(b); return b; };
  const rowSpaces = document.createElement("div"); rowSpaces.className = "sf-row sf-spaces";
  const rowTog = document.createElement("div"); rowTog.className = "sf-row sm";
  const rowPair = document.createElement("div"); rowPair.className = "sf-row sm";
  top.append(rowSpaces, rowTog, rowPair);
  const setT = (k, v) => { stopTour(); refit = null; model.set(k, v); model.save_changes(); };
  const bSpace = SPACES.map((nm, k) => mkBtn(rowSpaces, nm, () => setT("space", k)));
  const bRel = mkBtn(rowTog, "relief", () => setT("relief", !model.get("relief")));
  const bShuf = mkBtn(rowTog, "shuffle the pairing", () => setT("shuffled", !model.get("shuffled")));
  const bNoSame = mkBtn(rowTog, "same creator removed", () => setT("no_same", !model.get("no_same")));
  const sep = document.createElement("span"); sep.className = "sep"; sep.textContent = "|"; rowTog.append(sep);
  const bThen = mkBtn(rowTog, "then", () => setT("epoch", "then"));
  const bToday = mkBtn(rowTog, "today", () => setT("epoch", "today"));
  const bRefit = mkBtn(rowTog, "replay the refits", () => { stopTour(); playRefits(); });
  const bLooks = mkBtn(rowTog, "its looks, in time order", () => { stopTour(); showLooks = !showLooks; syncBar(); retarget(false, { arc: 0.08 }); });
  const bPair = pairs.map((p, k) => mkBtn(rowPair, p.label + (p.new ? "<sup>new</sup>" : ""), () => setT("pair", k)));
  function syncBar() {
    bSpace.forEach((b, k) => b.classList.toggle("on", S() === k));
    bShuf.classList.toggle("on", model.get("shuffled"));
    bRel.classList.toggle("on", model.get("relief"));
    bNoSame.classList.toggle("on", model.get("no_same"));
    bNoSame.style.display = model.get("relief") ? "" : "none";
    bThen.classList.toggle("on", !today());
    bToday.classList.toggle("on", today());
    bRefit.style.display = today() && !model.get("relief") ? "" : "none";
    bRefit.classList.toggle("on", !!refit);
    bLooks.style.display = model.get("pinned") >= 0 && pinSpace === 2 && S() === 2 && !model.get("relief") ? "" : "none";
    bLooks.classList.toggle("on", showLooks);
    rowPair.style.display = model.get("relief") ? "" : "none";
    bPair.forEach((b, k) => b.classList.toggle("on", model.get("pair") === k));
  }
  const al = stats.align || {};
  const alTxt = Object.entries(al).map(([s, v]) => `${s} ${v.observed.toFixed(2)} (shuffled then turned: ${v.p50.toFixed(2)}, 99% ${v.p99.toFixed(2)})`).join("; ");
  legend.innerHTML =
    `<button class="sf-key">how to read the field</button><div class="sf-keybody">` +
    `<b>Each picture is one save</b>, ${n} YouTube saves. In subject and cover it shows its cover; in shown it plays eight tiles of its own footage; ` +
    `in measured it shows its mean tile blurred, its color lifted so it reads on the dark, a picture of what pixel statistics keep, not the statistics.<br>` +
    `Flicker: less steady footage flickers faster (norm of the mean tile vector), an expressive mapping with no test behind it. ` +
    `Size: a save shrinks where its map is crowded, so fewer covers hide each other.<br>` +
    `The pour starts at the left of the subject map as drawn and crosses it; each save rises while it travels, its grey ghosts a moment behind.<br>` +
    `Every map is turned onto subject's (rotation and mirror, never a stretch). Turning alone makes some agreement: rank correlation of x with subject's x, ${alTxt}.<br>` +
    `Pinned: <span style="color:var(--gold)">gold frame</span> = still a neighbor, grey = lost, hollow = same creator. ` +
    `Pinned in shown, <i>its looks</i> lays its own look tiles along a faint red thread in time order (placed by transform, not fit); the grey thread visits the same looks shuffled.<br>` +
    `Hold ctrl or cmd (or pinch) to zoom; drag to turn.</div>`;
  legend.querySelector(".sf-key").onclick = (e) => { e.stopPropagation(); legend.classList.toggle("open"); };

  function playRefits() {
    if (!today()) { model.set("epoch", "today"); model.save_changes(); }
    const seeds = []; for (let k = 0; k < NSEED; k++) if (k !== stats.seed) seeds.push(k);
    refit = { seeds, k: 0 };
    syncBar(); retarget(false, { dur: 0.42, stag: 0, arc: 0 });
  }
  function stepRefit() {
    if (!refit) return;
    refit.k++;
    if (refit.k >= refit.seeds.length) { refit = null; syncBar(); retarget(false, { dur: 1.6, stag: 0, arc: 0.12 }); return; }
    retarget(false, { dur: 0.42, stag: 0, arc: 0 });
  }

  const handlers = {
    "change:space": () => { syncBar(); retarget(false); },
    "change:shuffled": () => { syncBar(); retarget(false); },
    "change:relief": () => { syncBar(); retarget(false); },
    "change:no_same": () => { syncBar(); retarget(false); },
    "change:pair": () => { syncBar(); retarget(false); },
    "change:epoch": () => { syncBar(); if (today() && !refit) playRefits(); else retarget(false); },
    "change:pinned": () => { pinSpace = model.get("pinned") >= 0 ? model.get("pin_space") : -1; showLooks = false; syncBar(); retarget(false, { arc: 0.1 }); },
    "change:highlight": () => updateLooks(),
    "change:look_tiles": () => loadTiles(),
    "change:request": () => {
      const r = model.get("request") || {};
      stopTour(); refit = null;
      if (typeof r.pin === "number") carry(r.pin, typeof r.pin_space === "number" ? r.pin_space : S(), r.space);
    },
  };
  for (const [k, f] of Object.entries(handlers)) model.on(k, f);

  // pin a save in one space (its neighbors in a ring), then carry it to another
  const timers = [];
  function carry(p, from, to) {
    pinSpace = from;
    model.set("relief", false); model.set("shuffled", false);
    model.set("pin_space", from); model.set("pinned", p); model.set("space", from); model.save_changes();
    syncBar(); retarget(false, { arc: 0.12 });
    if (typeof to === "number" && to !== from) timers.push(setTimeout(() => { model.set("space", to); model.save_changes(); }, 5200));
  }

  // ---- the tour, once: the four spaces, then one save pinned in shown and carried to measured
  function stopTour() {
    if (!timers.length) return;
    timers.splice(0).forEach(clearTimeout);
    model.set("toured", true); model.save_changes();
  }
  if (!model.get("toured")) {
    model.set("space", 1); model.save_changes();
    const go = (s) => () => { model.set("space", s); model.save_changes(); };
    const tp = model.get("tour_pin");
    const steps = [[2600, go(2)], [5600, go(3)], [8600, go(0)]];
    if (tp >= 0) steps.push([11800, () => { pinSpace = 2; model.set("pin_space", 2); model.set("pinned", tp); model.set("space", 2); model.save_changes(); }], [17200, go(3)]);
    steps.forEach(([t, f]) => timers.push(setTimeout(f, t)));
    timers.push(setTimeout(() => { timers.length = 0; model.set("toured", true); model.save_changes(); }, 21000));
  }

  // ---- picking: nearest projected save within its half width
  const mouse = { x: -1e9, y: -1e9 }; let down = null;
  const cv = renderer.domElement;
  cv.addEventListener("pointermove", (e) => { const r = cv.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; }, { signal });
  cv.addEventListener("pointerleave", () => { mouse.x = mouse.y = -1e9; }, { signal });
  cv.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; stopTour(); }, { signal });
  cv.addEventListener("pointerup", (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
    const hit = lastShown;
    if (hit >= 0 && hit < n && hit !== model.get("pinned")) { pinSpace = S(); model.set("pin_space", pinSpace); model.set("pinned", hit); }
    else { pinSpace = -1; model.set("pin_space", -1); model.set("pinned", -1); }
    model.save_changes();
  }, { signal });
  cv.addEventListener("wheel", (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;  // a plain wheel belongs to the page
    e.preventDefault(); stopTour(); camTween = 0;
    const dir = camera.position.clone().sub(controls.target), len = dir.length();
    const nl = THREE.MathUtils.clamp(len * Math.exp(e.deltaY * 0.0025), fitD * ZOOM_IN, fitD * ZOOM_OUT);
    camera.position.copy(controls.target).add(dir.multiplyScalar(nl / len));
  }, { passive: false, signal });
  const v = new THREE.Vector3();
  function pickAt(W, Hh) {
    let best = -1, bd = 1e9;
    const dist = camera.position.distanceTo(controls.target);
    const px = (uniforms.uSize.value / (2 * TAN * dist)) * Hh;
    const A = cLook;
    for (let i = 0; i < n; i++) {
      if (A[4 * i] < 0.3) continue;
      v.set(cur[3 * i], cur[3 * i + 1], cur[3 * i + 2]).project(camera);
      if (v.z > 1) continue;
      const R = Math.max(8, px * 0.62 * cSz[2 * i + 1]);
      const dx = (v.x * 0.5 + 0.5) * W - mouse.x, dy = (-v.y * 0.5 + 0.5) * Hh - mouse.y, d = dx * dx + dy * dy;
      if (d < R * R && d < bd) { bd = d; best = i; }
    }
    if (nUni.uAlpha.value > 0.5) for (let j = 0; j < nN; j++) {
      v.set(nP[3 * j], nP[3 * j + 1], nP[3 * j + 2]).project(camera);
      const R = Math.max(8, px * 0.5);
      const dx = (v.x * 0.5 + 0.5) * W - mouse.x, dy = (-v.y * 0.5 + 0.5) * Hh - mouse.y, d = dx * dx + dy * dy;
      if (d < R * R && d < bd) { bd = d; best = n + j; }
    }
    return best;
  }
  const tileCanvas = (layer, i) => {
    const c = document.createElement("canvas"); c.width = 80; c.height = 45;
    const gx = i % grid.cols, gy = Math.floor(i / grid.cols);
    c.getContext("2d").drawImage(imgs[layer].bmp, gx * 80, gy * 45, 80, 45, 0, 0, 80, 45);
    return c;
  };
  function swatch(m) {
    const c = document.createElement("canvas"); c.width = 288; c.height = 24;
    const g = c.getContext("2d");
    let x = 0; const hs = m.hue.reduce((a, b) => a + b, 0) || 1;
    m.hue.forEach((h, k) => { const w = (h / hs) * 288; g.fillStyle = `hsl(${k * 30 + 15}, 70%, 52%)`; g.fillRect(x, 0, w + 0.5, 11); x += w; });
    x = 0; const ls = m.lum.reduce((a, b) => a + b, 0) || 1;
    m.lum.forEach((l, k) => { const w = (l / ls) * 288; const v2 = Math.round(255 * (k + 0.5) / 8); g.fillStyle = `rgb(${v2},${v2},${v2})`; g.fillRect(x, 13, w + 0.5, 11); x += w; });
    return c;
  }
  function showCard(i) {
    if (i === lastShown) return;
    lastShown = i;
    if (i < 0) { card.style.opacity = 0; model.set("hovered", -1); model.save_changes(); return; }
    const hub = model.get("hub");
    if (i >= n) {
      const m = NEW[i - n];
      card.innerHTML = `${m.thumb ? `<img src="${hub}${encodeURI(m.thumb)}">` : ""}<div class="t">${esc(m.title)}</div>` +
        `<div class="s">${esc(m.creator)} · ${m.date} · youtube</div><div class="o">subject only: no footage, no cover vector yet</div>` +
        `<div class="k">placed by transform on the subject fit, not fit</div>`;
    } else {
      const m = meta[i], pr = activePair(), ps = pairs[pr], ov = model.get("no_same") ? OVX : OV;
      card.innerHTML = `<img src="${hub}${encodeURI(m.thumb)}"><div class="t">${esc(m.title)}</div>` +
        `<div class="s">${esc(m.creator)} · ${m.date} · youtube</div><div class="strip"></div>` +
        `<div class="o">agrees on <span style="color:var(--gold)">${ov[pr * n + i]} of ${K}</span> in ${ps.label} · corpus ${f3(ps.observed)}</div>` +
        (S() === 3 ? `<div class="sw"><div class="k">measured, exactly: hue share, then brightness share</div></div>` : "");
      const strip = card.querySelector(".strip");
      for (let l = 1; l < L - 1; l++) strip.append(tileCanvas(l, i));
      const sw = card.querySelector(".sw"); if (sw) sw.append(swatch(m));
    }
    card.style.opacity = 1;
    if (i < n) { model.set("hovered", i); model.save_changes(); }
  }

  // ---- back-to-front: dim saves first, then by depth; pinned and hovered last
  const vz = new THREE.Vector3();
  function sortAndUpload(hover) {
    const m = camera.matrixWorldInverse.elements;
    const p = model.get("pinned");
    const plates = uniforms.uPlate.value > 0.01;
    for (let i = 0; i < N2; i++) {
      const z = m[2] * cur[3 * i] + m[6] * cur[3 * i + 1] + m[10] * cur[3 * i + 2] + m[14];
      const pri = i >= n ? (plates ? 1 : -1) : i === hover ? 4 : i === p ? 3 : cLook[4 * i] >= 0.99 ? 1 : 0;
      key[i] = pri * 1000 + z;
    }
    order.sort((a, b) => key[a] - key[b]);
    for (const [, [a, src, sz]] of Object.entries(G)) {
      const dst = a.array;
      for (let k = 0; k < N2; k++) { const o = order[k] * sz, q = k * sz; for (let d = 0; d < sz; d++) dst[q + d] = src[o + d]; }
      a.needsUpdate = true;
    }
    for (let k = 0; k < N2; k++) aId.array[k] = order[k];
    aId.needsUpdate = true;
  }

  // ---- loop
  const clock = new THREE.Clock();
  let raf = 0, elapsed = 0;
  const resize = () => {
    H = Math.max(460, Math.min(model.get("height"), window.innerHeight - 80));
    el.style.height = H + "px";
    const W = el.clientWidth; renderer.setSize(W, H); camera.aspect = W / H; camera.updateProjectionMatrix(); fitView();
  };
  const ro = new ResizeObserver(resize); ro.observe(el);
  window.addEventListener("resize", resize, { signal });
  fillTarget(); updatePlates(); cF.set(cT); kF.set(kT); cur.set(cT); retarget(true); resize();
  camera.position.copy(goal.pos); controls.target.copy(goal.tgt); camTween = 0;
  syncBar();
  function frame() {
    const dt = Math.min(clock.getDelta(), 0.05);
    elapsed += dt;
    uniforms.uTime.value += dt;
    if (mixv < 1) { mixv = Math.min(1, mixv + dt / dur); if (mixv >= 1 && refit) stepRefit(); }
    uniforms.uMix.value = mixv;
    mixHist.push([elapsed, mixv]); while (mixHist.length > 40) mixHist.shift();
    for (const t of trailMeshes) {
      let m = mixHist[0] ? mixHist[0][1] : mixv;
      for (const [te, mv] of mixHist) if (te <= elapsed - t.lag) m = mv;
      t.u.uMix.value = m;
    }
    if (camTween > 0) {
      camTween -= dt;
      const k = 1 - Math.exp(-dt * 3.2);
      camera.position.lerp(goal.pos, k); controls.target.lerp(goal.tgt, k);
    }
    controls.update();
    cpuPositions();
    const ease = (u, to, r = 4) => { u.value += (to - u.value) * (1 - Math.exp(-dt * r)); };
    ease(uniforms.uAlpha, today() && !refit && !model.get("relief") ? 0.32 : 1);
    ease(nUni.uAlpha, S() === 0 && today() && !refit && mixv > 0.6 ? 1 : 0);
    ease(uniforms.uPlate, model.get("relief") && mixv >= 1 ? 1 : 0);
    tMat.opacity += ((today() && !model.get("relief") && !refit && mixv >= 1 ? 0.9 : 0) - tMat.opacity) * (1 - Math.exp(-dt * 4));
    updateThreads();
    const hit = pickAt(el.clientWidth, H);
    uniforms.uHover.value = hit < n ? hit : -1;
    showCard(hit);
    if (hit >= 0) {
      const W = el.clientWidth;
      card.style.left = Math.min(mouse.x + 20, W - 310) + "px";
      card.style.top = Math.max(8, Math.min(mouse.y + 20, H - card.offsetHeight - 10)) + "px";
    }
    sortAndUpload(hit < n ? hit : -1);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  el.dataset.ready = "1";
  if (model.get("look_tiles") && model.get("look_tiles").byteLength) loadTiles();

  return () => {
    cancelAnimationFrame(raf); ro.disconnect(); timers.forEach(clearTimeout);
    for (const [k, f] of Object.entries(handlers)) model.off(k, f);
    controls.dispose();
    [geo, nGeo, tGeo, thGeo, path.geometry, ghostPath.geometry].forEach(g => g.dispose());
    if (tileMesh) tileMesh.geometry.dispose();
    [mat, nMat, tMat, thMat, pathMat, ghostPathMat, tileMat, ...trailMeshes.map(t => t.m.material)].forEach(m => m.dispose());
    tex.dispose(); ntex.dispose(); if (tileUni.uTex.value) tileUni.uTex.value.dispose(); renderer.dispose();
  };
}

export default { render };
"""


def sprite_field_class():
    """The widget class, built lazily so the data stages never import anywidget."""
    import anywidget
    import traitlets as t

    class SpriteField(anywidget.AnyWidget):
        _esm = _FIELD_ESM
        _css = _FIELD_CSS
        # Python to JS
        layers = t.List(t.Bytes()).tag(sync=True)
        grid = t.Dict().tag(sync=True)
        pos = t.Bytes().tag(sync=True)
        pos_today = t.Bytes().tag(sync=True)
        trails = t.Bytes().tag(sync=True)
        nn = t.Bytes().tag(sync=True)
        perm = t.Bytes().tag(sync=True)
        overlap = t.Bytes().tag(sync=True)
        overlap_x = t.Bytes().tag(sync=True)
        null_counts = t.Bytes().tag(sync=True)
        pair_stats = t.List(t.Dict()).tag(sync=True)
        meta = t.List(t.Dict()).tag(sync=True)
        newcomers = t.List(t.Dict()).tag(sync=True)
        newcomer_atlas = t.Bytes().tag(sync=True)
        newcomer_grid = t.Dict().tag(sync=True)
        look_xy = t.Bytes().tag(sync=True)
        look_share = t.Bytes().tag(sync=True)
        look_ptr = t.Bytes().tag(sync=True)
        look_seq = t.Bytes().tag(sync=True)
        stats = t.Dict().tag(sync=True)
        palette = t.Dict().tag(sync=True)
        hub = t.Unicode(HUB).tag(sync=True)
        height = t.Int(820).tag(sync=True)
        highlight = t.List(t.Int()).tag(sync=True)
        request = t.Dict().tag(sync=True)
        # JS to Python: the widget owns these; Python only reads them
        space = t.Int(0).tag(sync=True)
        pinned = t.Int(-1).tag(sync=True)
        pin_space = t.Int(-1).tag(sync=True)
        hovered = t.Int(-1).tag(sync=True)
        pair = t.Int(3).tag(sync=True)
        shuffled = t.Bool(False).tag(sync=True)
        relief = t.Bool(False).tag(sync=True)
        no_same = t.Bool(False).tag(sync=True)
        epoch = t.Unicode("then").tag(sync=True)
        toured = t.Bool(False).tag(sync=True)
        tour_pin = t.Int(-1).tag(sync=True)
        look_tiles = t.Bytes(b"").tag(sync=True)
        look_tiles_for = t.Int(-1).tag(sync=True)

    return SpriteField


STAGES = {
    "today": stage_today,
    "layers": stage_layers,
    "ceiling": stage_ceiling,
    "newcomers": stage_newcomers,
    "looks": stage_looks,
    "reseeds": stage_reseeds,
    "claim": stage_claim,
    "manifest": stage_manifest,
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=[*STAGES, "all"])
    args = ap.parse_args()
    for name in STAGES if args.stage == "all" else [args.stage]:
        print(f"== {name}", flush=True)
        STAGES[name]()
