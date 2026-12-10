# /// script
# [tool.marimo.opengraph]
# title = "12 · The cone"
# description = "Holds: the vault still leans one way, to three decimals on 63% more notes."
# ///
"""E12, re-asked: is the vault's embedding space still a cone, not a ball?

Reads stored vectors only: the record's frozen array (section 10), the
August sibling (section 17), and today's harvest under
~/.ytk/replications/12-embedding-geometry/ (built by
scripts/replicate/12_embedding_geometry.py harvest + nulls).

    uv run --group figures marimo edit docs/assets/12-embedding-geometry/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E12 · the cone, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import importlib.util
    import json
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from matplotlib.colors import to_hex
    from scipy.linalg import orthogonal_procrustes

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, DIM, FRAME, GOLD, MUTED, PURPLE, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "e12", REPO / "scripts" / "replicate" / "12_embedding_geometry.py"
    )
    e12 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(e12)

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.32, 0.5, 0.66, 0.82, 0.97)]
    # one hue per corpus across every chart; no blue in the house palette
    COLORS = {
        "Jul 28 · the record": PURPLE,
        "Aug 4 · section 17 sibling": TEXT,
        "Dec 9 · today": GOLD,
    }
    # note-pair and per-item layers inline every row
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        COLORS,
        DIM,
        FRAME,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        TEXT,
        alt,
        e12,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
    )


@app.cell
def _(BG, DIM, MUTED, TEXT, alt):
    def house(chart):
        """The notebook's one chart theme: dark ground, serif, muted furniture."""
        return (
            chart.properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#17171c",
                domainColor=DIM,
                tickColor=DIM,
                labelFont="serif",
                titleFont="serif",
                labelFontSize=11,
                titleFontSize=12,
                labelLimit=260,
            )
            .configure_title(
                color=TEXT,
                font="serif",
                fontSize=15,
                anchor="start",
                offset=12,
                subtitleColor=MUTED,
                subtitleFont="serif",
                subtitleFontSize=12,
                subtitlePadding=6,
            )
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont="serif",
                titleFont="serif",
                labelFontSize=11,
                fillColor=BG,
                padding=8,
            )
            .configure_header(
                labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif"
            )
            .configure_view(stroke=None)
        )

    def ttl(question, *lines):
        """A title phrased as the question, with how-to-read lines under it."""
        return alt.TitleParams(question, subtitle=list(lines))

    return house, ttl


@app.cell
def _(mo):
    mo.md(r"""
    # The cone, then and now

    **The claim (E12, July 28).** The vault's notes do not fill the sphere
    their vectors live on. They lean together inside a narrow cone: the
    corpus mean is 11 times longer than chance allows, and that one shared
    direction is most of what any two notes have in common. Subtract it and
    tags that looked 0.70 alike turn out orthogonal, and what is left is a
    genuinely high-dimensional cloud (participation ratio 104 of 1024; no
    component above 5%).

    **Written as a function** (`claim()` in `scripts/replicate/12_embedding_geometry.py`),
    it holds when three things are true at once: the mean is more than 5x
    the isotropic length; tag centroids sit above 0.5 as stored and within
    0.1 of zero once centered; and the centered cloud has a participation
    ratio above 50 with its top component under 10%. Those bars are chosen
    here, not in the record, and they sit far from every value measured.

    **Re-asked on three corpora.** The record's exact input survives (the
    frozen 493-note array of section 10), so "then" is the record itself
    and reproduces it to the fourth decimal. Section 17's August 4 capture
    (568 notes) is the sibling in between. "Now" is the same join (tagged
    notes, their stored vectors) run on December 9's store: 803 notes, 470
    of the 493 still carrying the identical vector.
    """)
    return


@app.cell
def _(e12, json, mo):
    with mo.status.spinner("loading the three corpora"):
        _Xt, _mt = e12.load_then()
        _Xa, _ma = e12.load_aug()
        _now = e12.load_now()
    if _now is None:
        mo.stop(
            True,
            mo.md("_No harvest yet: run `scripts/replicate/12_embedding_geometry.py harvest`._"),
        )
    _Xn, _mn = _now
    ITEMS_NOW = _mn["items"]
    CORPORA = {
        "Jul 28 · the record": (_Xt, _mt["labels"]),
        "Aug 4 · section 17 sibling": (_Xa, _ma["labels"]),
        "Dec 9 · today": (_Xn, [it["labels"] for it in ITEMS_NOW]),
    }
    THEN_NAMES = _mt["names"]
    THEN_SOURCES = _mt["sources"]
    RECORD = json.loads(e12.RECORD.read_text())
    NULLS = json.loads(e12.NULLS.read_text()) if e12.NULLS.exists() else None
    return CORPORA, ITEMS_NOW, NULLS, RECORD, THEN_NAMES, THEN_SOURCES


@app.cell
def _(CORPORA, e12, mo):
    with mo.status.spinner("re-asking the claim on every corpus"):
        CLAIMS = {k: e12.claim(X, lab) for k, (X, lab) in CORPORA.items()}
    return (CLAIMS,)


@app.cell
def _(CLAIMS, RECORD, mo, pd):
    def _row(name, c):
        _ck = c["checks"]
        return {
            "corpus": name,
            "holds": "yes" if c["holds"] else "NO",
            "notes · tags": f"{c['n']} · {c['n_tags']}",
            "mean length": f"{c['mean_norm']:.4f}",
            "x chance": f"{c['cone_ratio']:.1f}",
            "angle": f"{c['median_angle_deg']:.1f}°",
            "note pairs, cos": f"{c['mean_pair_cos']:+.3f} → {c['mean_pair_cos_centered']:+.3f}",
            "tag centroids, cos": f"{c['centroid_raw_median']:+.3f} → {c['centroid_cen_median']:+.3f}",
            "participation": f"{c['participation']:.1f}",
            "top component": f"{c['top1']:.1%}",
        }

    _long = {
        "holds": "claim holds",
        "notes · tags": "notes · tags",
        "mean length": "length of the corpus mean",
        "x chance": "times longer than chance",
        "angle": "median angle to the shared direction",
        "note pairs, cos": "mean note-pair cosine, stored → centered",
        "tag centroids, cos": "median tag-centroid cosine, stored → centered",
        "participation": "participation ratio (effective directions)",
        "top component": "top component's share of centered variance",
    }
    _iso = RECORD["isotropy"]
    _rec = {
        "corpus": "Jul 28 · as written (README)",
        "holds": "yes",
        "notes · tags": f"{RECORD['n_notes']} · {RECORD['n_tags']}",
        "mean length": f"{_iso['mean_norm']:.4f}",
        "x chance": f"{_iso['mean_norm'] / _iso['mean_norm_isotropic']:.1f}",
        "angle": "—",
        "note pairs, cos": f"{_iso['mean_pairwise_cos']:+.3f} → {_iso['mean_pairwise_cos_centered']:+.3f}",
        "tag centroids, cos": f"{RECORD['centroids']['raw_median']:+.3f} → {RECORD['centroids']['cen_median']:+.3f}",
        "participation": f"{RECORD['spectrum']['participation_ratio']:.1f}",
        "top component": f"{RECORD['spectrum']['explained'][0]:.1%}",
    }
    mo.vstack(
        [
            mo.md("## The verdict on each corpus"),
            mo.md(
                "<span style='color:#9a968f'>Times longer than chance: "
                "the mean's length over a random corpus's of the same count. Participation ratio: the "
                "centered cloud's effective number of directions.</span>"
            ),
            mo.ui.table(
                # one column per corpus: eleven quantities fit down the page, not across it
                pd.DataFrame([_rec] + [_row(k, c) for k, c in CLAIMS.items()])
                .set_index("corpus")
                .astype(str)
                .T.rename(index=_long)
                .rename_axis("quantity")
                .reset_index(),
                selection=None,
                show_column_summaries=False,
                show_download=False,
            ),
        ]
    )
    return


@app.cell
def _(
    CORPORA,
    ITEMS_NOW,
    THEN_NAMES,
    THEN_SOURCES,
    e12,
    np,
    orthogonal_procrustes,
):
    _Xt, _ = CORPORA["Jul 28 · the record"]
    _Xn, _ = CORPORA["Dec 9 · today"]
    MATCH = e12.match(_Xt, _Xn)
    _Bt, _Bn = e12.cone_basis(_Xt), e12.cone_basis(_Xn)
    _Pt, _Pn = _Xt @ _Bt.T, _Xn @ _Bn.T
    _ok = MATCH >= 0
    # the residual axes are only defined up to rotation; turn today's onto the record's
    _r, _ = orthogonal_procrustes(_Pn[MATCH[_ok]][:, 1:], _Pt[_ok][:, 1:])
    _Pn[:, 1:] = _Pn[:, 1:] @ _r
    _Bn[1:] = _r.T @ _Bn[1:]

    def _centered(X, B):
        return e12.unit(X - X.mean(0)) @ B.T

    _Ct, _Cn = _centered(_Xt, _Bt), _centered(_Xn, _Bn)
    _rng = np.random.default_rng(e12.SEED)
    _Y = e12.unit(_rng.normal(size=_Xn.shape))
    ISO_P = _Y @ e12.cone_basis(_Y).T
    _back = {int(j): i for i, j in enumerate(MATCH) if j >= 0}
    CONE_ROWS = []
    for _j, _it in enumerate(ITEMS_NOW):
        _i = _back.get(_j)
        CONE_ROWS.append(
            {
                "it": _it,
                "a": _Pt[_i] if _i is not None else _Pn[_j],
                "b": _Pn[_j],
                "ac": _Ct[_i] if _i is not None else _Cn[_j],
                "bc": _Cn[_j],
                "state": "in both" if _i is not None else "new since then",
            }
        )
    for _i in np.where(~_ok)[0]:
        CONE_ROWS.append(
            {
                "it": {
                    "title": THEN_NAMES[_i],
                    "source": THEN_SOURCES[_i],
                    "ingested": "before Jul 28",
                    "thumb": None,
                },
                "a": _Pt[_i],
                "b": _Pt[_i],
                "ac": _Ct[_i],
                "bc": _Ct[_i],
                "state": "re-embedded or gone",
            }
        )
    MU_T = float(np.linalg.norm(_Xt.mean(0)))
    MU_N = float(np.linalg.norm(_Xn.mean(0)))
    return CONE_ROWS, ISO_P, MU_N, MU_T


@app.cell
def _(mo):
    t = mo.ui.slider(0, 1, step=0.05, value=1.0, label="Jul 28 → Dec 9", show_value=True)
    center = mo.ui.slider(0, 1, step=0.05, value=0.0, label="as stored → centered", show_value=True)
    return center, t


@app.cell
def _(CONE_ROWS, HUB, ISO_P, MU_N, MU_T, center, np, pd, t):
    _s, _c = t.value, center.value
    _out = []
    for _r in CONE_ROWS:
        _raw = (1 - _s) * _r["a"] + _s * _r["b"]
        _cen = (1 - _s) * _r["ac"] + _s * _r["bc"]
        _p = (1 - _c) * _raw + _c * _cen
        if _r["state"] == "new since then":
            _alpha = _s
        elif _r["state"] == "re-embedded or gone":
            _alpha = 1 - _s
        else:
            _alpha = 1.0
        if _alpha <= 0.01:
            continue
        _it = _r["it"]
        _out.append(
            {
                "x": float(_p[0]),
                "y": float(_p[1]),
                "angle": float(np.degrees(np.arccos(np.clip(_raw[0], -1, 1)))),
                "title": _it["title"],
                "source": _it["source"],
                "ingested": _it.get("ingested", ""),
                "published": _it.get("date") or "not recorded",
                "state": _r["state"],
                "alpha": _alpha,
                "image": HUB + _it["thumb"] if _it.get("thumb") else None,
            }
        )
    CONE_DF = pd.DataFrame(_out)
    ISO_DF = pd.DataFrame(
        {"x": ISO_P[:, 0], "y": ISO_P[:, 1], "kind": "random unit vectors, same count"}
    )
    MU_NOW = (1 - _s) * MU_T + _s * MU_N
    return CONE_DF, ISO_DF, MU_NOW


@app.cell
def _(
    CONE_DF,
    FRAME,
    GOLD,
    ISO_DF,
    MUTED,
    MU_NOW,
    RAMP,
    TEXT,
    alt,
    center,
    house,
    np,
    pd,
    ttl,
):
    _lim = 1.02
    _ang = np.linspace(0, 2 * np.pi, 241)
    _circle = (
        alt.Chart(pd.DataFrame({"x": np.cos(_ang), "y": np.sin(_ang), "o": range(241)}))
        .mark_line(stroke=FRAME, strokeWidth=1.2)
        .encode(
            x=alt.X(
                "x:Q",
                scale=alt.Scale(domain=[-_lim, _lim]),
                title="cosine with the shared direction",
                axis=alt.Axis(values=[-1, -0.5, 0, 0.5, 1]),
            ),
            y=alt.Y(
                "y:Q",
                scale=alt.Scale(domain=[-_lim, _lim]),
                title="cosine with the first leftover direction",
                axis=alt.Axis(values=[-1, -0.5, 0, 0.5, 1]),
            ),
            order="o:Q",
        )
    )
    _iso = (
        alt.Chart(ISO_DF)
        .mark_circle(size=14, opacity=0.55)
        .encode(
            x="x:Q",
            y="y:Q",
            fill=alt.Fill(
                "kind:N",
                scale=alt.Scale(range=[MUTED]),
                legend=alt.Legend(title=None, orient="top-left"),
            ),
            tooltip=[alt.Tooltip("kind:N", title="random unit vector")],
        )
    )
    _mu_len = MU_NOW * (1 - center.value)
    _arrow = (
        alt.Chart(
            pd.DataFrame({"x": [0, _mu_len], "y": [0, 0], "k": ["corpus mean", "corpus mean"]})
        )
        .mark_line(stroke=GOLD, strokeWidth=2.5)
        .encode(x="x:Q", y="y:Q", detail="k:N")
    )
    _notes = pd.DataFrame(
        [
            {"x": 0.0, "y": -0.3, "t": "random directions: a ball, centered here", "c": MUTED},
        ]
        + (
            # short, and left of the note cloud: clear of both point clouds
            [{"x": min(_mu_len / 2, 0.19), "y": 0.02, "t": f"mean, {_mu_len:.3f}", "c": GOLD}]
            if _mu_len > 0.05
            else []
        )
    )
    _labels = (
        alt.Chart(_notes)
        .mark_text(font="serif", fontSize=12, baseline="bottom")
        .encode(x="x:Q", y="y:Q", text="t:N", color=alt.Color("c:N", scale=None))
    )
    _origin = (
        alt.Chart(pd.DataFrame({"x": [0], "y": [0]}))
        .mark_point(shape="cross", size=160, color=TEXT, filled=True)
        .encode(x="x:Q", y="y:Q")
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False)
    # inline records, not CSV: CSV type inference turns the date strings into timestamps
    _base = alt.Chart(
        alt.Data(values=CONE_DF.astype(object).where(CONE_DF.notna(), None).to_dict("records"))
    ).encode(
        x="x:Q",
        y="y:Q",
        opacity=alt.Opacity("alpha:Q", scale=None),
        tooltip=[
            alt.Tooltip("title:N"),
            alt.Tooltip("source:N"),
            alt.Tooltip("published:N", title="published"),
            alt.Tooltip("ingested:N", title="indexed"),
            alt.Tooltip("angle:Q", title="angle to shared direction (deg)", format=".1f"),
            alt.Tooltip("state:N"),
            alt.Tooltip("image:N"),
        ],
    )
    _both = (
        _base.transform_filter("datum.state == 'in both'")
        .mark_circle(size=30, stroke="#08080a", strokeWidth=0.3)
        .encode(
            color=alt.Color(
                "angle:Q",
                scale=alt.Scale(range=RAMP[::-1], domain=[40, 75], clamp=True),
                legend=alt.Legend(
                    title="note in both: angle to shared direction (deg)",
                    orient="bottom-left",
                    gradientLength=180,
                    titleLimit=320,
                ),
            )
        )
    )
    _other = (
        _base.transform_filter("datum.state != 'in both'")
        .mark_circle(size=22, filled=False, strokeWidth=0.9)
        .encode(
            stroke=alt.Stroke(
                "state:N",
                scale=alt.Scale(
                    domain=["new since then", "re-embedded or gone"], range=[TEXT, MUTED]
                ),
                legend=alt.Legend(title=None, orient="bottom-right"),
            )
        )
    )
    _ring = (
        _base.mark_circle(size=240, filled=False, stroke=TEXT, strokeWidth=1.6)
        .add_params(_hover)
        .encode(opacity=alt.condition(_hover, alt.value(1), alt.value(0)))
    )
    CONE = house(
        alt.layer(_circle, _iso, _both, _other, _arrow, _origin, _labels, _ring).properties(
            width=760,
            height=760,
            title=ttl(
                "The notes lean off to one side; random directions would sit at the center",
                "each note is drawn by its cosine with the shared direction (x) and the first "
                "leftover direction (y)",
                "color: a note's angle to the shared direction · gray dots: random unit vectors, "
                "same count · gold bar: the corpus mean",
            ),
        )
    )
    return (CONE,)


@app.cell
def _(CONE, CONE_DF, MU_NOW, center, mo, t):
    _n = int((CONE_DF.alpha > 0.5).sum())
    mo.vstack(
        [
            mo.md("## The cone, drawn"),
            mo.hstack([t, center], justify="start", gap=2),
            mo.md(
                f"<span style='color:#9a968f'>{_n} notes in view. The cross is the origin, the gold bar the "
                f"corpus mean (length {MU_NOW:.3f}); gray dots are random unit vectors at the same count and "
                "dimension, which is what a ball looks like from here. Slide to centered to watch the cone "
                "become a ball. Hover any note for its cover.</span>"
            ),
            mo.ui.altair_chart(CONE, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(mo):
    geometry = mo.ui.radio(
        ["as stored", "centered"], value="as stored", label="geometry", inline=True
    )
    return (geometry,)


@app.cell
def _(COLORS, CORPORA, GOLD, MUTED, NULLS, TEXT, alt, e12, geometry, house, np, pd, ttl):
    _rng = np.random.default_rng(e12.SEED)
    _null_name = "random directions (null)"
    _rows = [
        {"cos": float(c), "row": _null_name} for c in (NULLS["isotropic_pairs"] if NULLS else [])
    ]
    for _name, (_X, _) in CORPORA.items():
        _M = _X if geometry.value == "as stored" else e12.unit(_X - _X.mean(0))
        _G = _M @ _M.T
        _v = _rng.choice(_G[np.triu_indices(len(_M), 1)], size=8000, replace=False)
        _rows += [{"cos": float(c), "row": _name} for c in _v]
    _pairs = pd.DataFrame(_rows)
    _order = [_null_name, *COLORS]
    _scale = alt.Scale(domain=_order, range=[MUTED, *COLORS.values()])
    _stats = (
        _pairs.groupby("row")
        .cos.agg(mean="mean", p95=lambda s: float(np.percentile(s, 95)), pairs="size")
        .reset_index()
    )
    _stats["label"] = _stats["mean"].map(lambda v: f"mean {v:+.3f}")
    _y = alt.Y("row:N", sort=_order, title=None, axis=alt.Axis(labelLimit=240))
    _x = alt.X(
        "cos:Q",
        title="cosine between two notes (0 = unrelated)",
        scale=alt.Scale(domain=[-0.35, 0.9]),
    )
    # each pair is one faint tick; 8000 of them build each row's band
    _band = (
        alt.Chart(_pairs)
        .mark_tick(opacity=0.03, thickness=1.2, size=24)
        .encode(x=_x, y=_y, color=alt.Color("row:N", scale=_scale, legend=None))
    )
    _p95 = (
        alt.Chart(_stats[_stats.row == _null_name])
        .mark_tick(color=TEXT, thickness=2, size=32)
        .encode(
            x="p95:Q",
            y=_y,
            tooltip=[alt.Tooltip("p95:Q", format="+.3f", title="95% of random pairs below")],
        )
    )
    _dots = (
        alt.Chart(_stats)
        .mark_circle(size=150, opacity=1, stroke="#08080a", strokeWidth=1)
        .encode(
            x="mean:Q",
            y=_y,
            color=alt.Color("row:N", scale=_scale, legend=None),
            tooltip=[
                alt.Tooltip("row:N", title="corpus"),
                alt.Tooltip("pairs:Q", title="pairs drawn"),
                alt.Tooltip("mean:Q", format="+.3f", title="mean cosine"),
                alt.Tooltip("p95:Q", format="+.3f", title="95th percentile"),
            ],
        )
    )
    _vals = (
        alt.Chart(_stats)
        .mark_text(dy=-17, font="serif", fontSize=12, color=GOLD)
        .encode(x="mean:Q", y=_y, text="label:N")
    )
    _zero = (
        alt.Chart(pd.DataFrame({"x": [0]}))
        .mark_rule(stroke=MUTED, strokeDash=[4, 3])
        .encode(x="x:Q")
    )
    PAIRS = house(
        (_zero + _band + _p95 + _dots + _vals).properties(
            width=620,
            height=260,
            title=ttl(
                f"Do two notes lean together more than two random directions? ({geometry.value})",
                "each row: 8000 note pairs, one faint tick per pair · dot: the row's mean cosine",
                "top row is the null: random unit vectors in 1024 dimensions; white tick: 95% of "
                "random pairs fall left of it",
            ),
        )
    )
    return (PAIRS,)


@app.cell
def _(CLAIMS, COLORS, GOLD, MUTED, NULLS, TEXT, alt, house, np, pd, ttl):
    _null_name = "random directions, 493 notes"
    _order = [_null_name, *COLORS]
    _scale = alt.Scale(domain=_order, range=[MUTED, *COLORS.values()])
    _nulls = pd.DataFrame(
        [{"row": _null_name, "v": r["mean_norm"]} for r in (NULLS["isotropic"] if NULLS else [])]
    )
    _obs = pd.DataFrame(
        [
            {
                "row": k,
                "v": c["mean_norm"],
                "n": c["n"],
                "ratio": c["cone_ratio"],
                "label": f"{c['mean_norm']:.3f}, {c['cone_ratio']:.1f}x chance",
            }
            for k, c in CLAIMS.items()
        ]
    )
    _p95 = float(np.percentile(_nulls.v, 95)) if len(_nulls) else 0.0
    _y = alt.Y("row:N", sort=_order, title=None, axis=alt.Axis(labelLimit=240))
    _x = alt.X(
        "v:Q",
        title="length of the corpus mean vector (0 = no shared lean, 1 = every note identical)",
        scale=alt.Scale(domain=[0, 0.6]),
    )
    _null = (
        alt.Chart(_nulls)
        .mark_tick(color=MUTED, opacity=0.35, thickness=1.5, size=24)
        .encode(x=_x, y=_y, tooltip=[alt.Tooltip("v:Q", format=".4f", title="random corpus")])
    )
    _tick = (
        alt.Chart(pd.DataFrame({"row": [_null_name], "v": [_p95]}))
        .mark_tick(color=TEXT, thickness=2, size=32)
        .encode(x="v:Q", y=_y, tooltip=[alt.Tooltip("v:Q", format=".4f", title="95% below")])
    )
    _dots = (
        alt.Chart(_obs)
        .mark_circle(size=150, opacity=1)
        .encode(
            x="v:Q",
            y=_y,
            color=alt.Color("row:N", scale=_scale, legend=None),
            tooltip=[
                alt.Tooltip("row:N", title="corpus"),
                alt.Tooltip("n:Q", title="notes"),
                alt.Tooltip("v:Q", format=".4f", title="length of mean"),
                alt.Tooltip("ratio:Q", format=".1f", title="times chance at this n"),
            ],
        )
    )
    _vals = (
        alt.Chart(_obs)
        .mark_text(dx=-12, align="right", font="serif", fontSize=12, color=GOLD)
        .encode(x="v:Q", y=_y, text="label:N")
    )
    MEANLEN = house(
        (_null + _tick + _dots + _vals).properties(
            width=620,
            height=170,
            title=ttl(
                "Is the corpus mean longer than chance allows?",
                f"top row: {len(_nulls)} corpora of 493 random directions, one tick each · white "
                "tick: 95% fall left of it",
                "dots: the real corpora; the label gives the length and its multiple of chance at "
                "that corpus's own count",
            ),
        )
    )
    return (MEANLEN,)


@app.cell
def _(MEANLEN, PAIRS, geometry, mo):
    mo.vstack(
        [
            mo.md("## Every pair leans the same way"),
            mo.md(
                "<span style='color:#9a968f'>Two random directions in 1024 dimensions meet at a cosine near 0 "
                "(top row). Two vault notes meet near +0.26, on every date. Center the corpus and every row lands on "
                "the null's axis: the shared lean is a single offset, not a crowd.</span>"
            ),
            geometry,
            mo.ui.altair_chart(PAIRS, chart_selection=False, legend_selection=False),
            mo.ui.altair_chart(MEANLEN, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(CLAIMS, COLORS, CORPORA, MUTED, NULLS, alt, e12, house, pd, ttl):
    _null_name = "random directions, 493 notes"
    _rows = []
    for _name, (_X, _) in CORPORA.items():
        _ev = e12.spectrum(_X)[:200]
        _rows += [{"k": i + 1, "share": float(v), "corpus": _name} for i, v in enumerate(_ev)]
    _iso = pd.DataFrame(
        [
            {"k": i + 1, "share": v, "corpus": _null_name}
            for i, v in enumerate(NULLS["isotropic_spectrum"] if NULLS else [])
        ]
    )
    _dom = [*COLORS, _null_name]
    _rng = [*COLORS.values(), MUTED]
    _x = alt.X(
        "k:Q",
        scale=alt.Scale(type="log", domain=[1, 200], clamp=True),
        title="component, largest first (log scale)",
    )
    _y = alt.Y(
        "share:Q",
        scale=alt.Scale(type="log", domain=[8e-4, 0.06], clamp=True),
        title="share of the centered variance (log scale)",
        axis=alt.Axis(format=".1%", values=[0.001, 0.002, 0.005, 0.01, 0.02, 0.05]),
    )
    _color = alt.Color(
        "corpus:N",
        scale=alt.Scale(domain=_dom, range=_rng),
        legend=alt.Legend(title=None, orient="bottom-left"),
    )
    _tip = ["corpus:N", alt.Tooltip("k:Q", title="component"), alt.Tooltip("share:Q", format=".2%")]
    _null = (
        alt.Chart(_iso)
        .mark_line(strokeWidth=7, opacity=0.45)
        .encode(x=_x, y=_y, color=_color, tooltip=_tip)
    )
    _df = pd.DataFrame(_rows)
    # widest first, so the three nearly identical spectra stay visible on top of each other
    _lines = [
        alt.Chart(_df[_df.corpus == _name])
        .mark_line(strokeWidth=_w)
        .encode(x=_x, y=_y, color=_color, tooltip=_tip)
        for _name, _w in zip(COLORS, (4.5, 2.8, 1.4))
    ]
    _pr = pd.DataFrame(
        [
            {
                "corpus": k,
                "pr": c["participation"],
                "y": yy,
                "xl": 92.0,
                "label": f"{k.split(' · ')[0]}: {c['participation']:.0f}",
            }
            for (k, c), yy in zip(CLAIMS.items(), (0.042, 0.034, 0.0275))
        ]
    )
    _prx = alt.X("pr:Q", scale=alt.Scale(type="log", domain=[1, 200]))
    _prr = (
        alt.Chart(_pr)
        .mark_rule(strokeDash=[5, 3], strokeWidth=1.4)
        .encode(
            x=_prx,
            color=alt.Color("corpus:N", scale=alt.Scale(domain=_dom, range=_rng), legend=None),
            tooltip=["corpus:N", alt.Tooltip("pr:Q", format=".1f", title="participation ratio")],
        )
    )
    _prt = (
        alt.Chart(_pr)
        # labels sit left of the rules, in empty space, so the close rules do not cross them
        .mark_text(align="right", font="serif", fontSize=12)
        .encode(
            x=alt.X("xl:Q", scale=alt.Scale(type="log", domain=[1, 200])),
            y=alt.Y("y:Q", scale=alt.Scale(type="log", domain=[8e-4, 0.06])),
            text="label:N",
            color=alt.Color("corpus:N", scale=alt.Scale(domain=_dom, range=_rng), legend=None),
        )
    )
    _prh = (
        alt.Chart(pd.DataFrame({"pr": [92.0], "y": [0.052], "t": ["participation ratio"]}))
        .mark_text(align="right", font="serif", fontSize=12, color=MUTED)
        .encode(
            x=_prx, y=alt.Y("y:Q", scale=alt.Scale(type="log", domain=[8e-4, 0.06])), text="t:N"
        )
    )
    SPECTRUM = house(
        alt.layer(_null, *_lines, _prr, _prt, _prh).properties(
            width=620,
            height=380,
            title=ttl(
                "Once the offset is removed, does a small set of directions carry the cloud? No",
                "lines: each centered component's share of variance; the three corpora lie almost "
                "on top of each other",
                "wide gray: random directions, the flattest a cloud can be · dashed: each corpus's "
                "participation ratio, its effective number of directions",
            ),
        )
    )
    return (SPECTRUM,)


@app.cell
def _(SPECTRUM, mo):
    mo.vstack(
        [
            mo.md("## What the offset was hiding"),
            mo.md(
                "<span style='color:#9a968f'>Gray is the spectrum of random directions at the record's count, "
                "the flattest a cloud can be. The vault falls off smoothly with no cliff: no small set of "
                "directions carries it. The effective dimension rises with the corpus (104 → 107 → 115), "
                "which section 17 already read as a sample-size limit, not an encoder ceiling.</span>"
            ),
            mo.ui.altair_chart(SPECTRUM, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(mo):
    strip_k = mo.ui.slider(
        -1,
        10,
        step=1,
        value=0,
        label="geometry: −1 as stored · 0 centered · k strips the top k too",
        show_value=True,
    )
    return (strip_k,)


@app.cell
def _(CORPORA, e12, mo, strip_k):
    with mo.status.spinner("scoring every tag against its size-matched null"):
        TAGZ = {}
        for _name in ("Jul 28 · the record", "Dec 9 · today"):
            _X, _lab = CORPORA[_name]
            _M = _X if strip_k.value < 0 else e12.strip(_X, strip_k.value)
            TAGZ[_name] = e12.tag_z(_M, e12.tag_index(_lab), draws=200)
    return (TAGZ,)


@app.cell
def _(COLORS, MUTED, TAGZ, alt, house, pd, strip_k, ttl):
    _rows = []
    for _name, _z in TAGZ.items():
        for _t, _v in _z.items():
            _rows.append({"tag": _t, "corpus": _name, **_v})
    _df = pd.DataFrame(_rows)
    _now, _then = "Dec 9 · today", "Jul 28 · the record"
    _order = _df[_df.corpus == _now].sort_values("z", ascending=False).tag.tolist() + sorted(
        set(_df.tag) - set(_df[_df.corpus == _now].tag)
    )
    _xdom = [min(-5.0, float(_df.z.min()) - 2), float(_df.z.max()) * 1.04]
    _half = (len(_order) + 1) // 2

    def _panel(tags):
        _y = alt.Y("tag:N", sort=tags, title=None, axis=alt.Axis(labelFontSize=11))
        _x = alt.X(
            "z:Q",
            title="coherence z: standard deviations above random notes",
            axis=alt.Axis(orient="top"),
            scale=alt.Scale(domain=_xdom),
        )
        _band = (
            alt.Chart(
                pd.DataFrame({"z": [-2], "z2": [2], "k": ["where a random set lands: |z| < 2"]})
            )
            .mark_rect(opacity=0.3)
            .encode(
                x=_x,
                x2="z2:Q",
                fill=alt.Fill(
                    "k:N",
                    scale=alt.Scale(range=[MUTED]),
                    legend=alt.Legend(title=None, orient="top"),
                ),
            )
        )
        _dots = (
            alt.Chart(_df[_df.tag.isin(tags)])
            # the two dates sit a few pixels apart on each row, so equal values do not hide
            .transform_calculate(dy=f"datum.corpus == '{_then}' ? -3 : 3")
            .mark_circle(size=55, opacity=0.95)
            .encode(
                x=_x,
                y=_y,
                yOffset=alt.YOffset("dy:Q", scale=None),
                color=alt.Color(
                    "corpus:N",
                    scale=alt.Scale(domain=[_then, _now], range=[COLORS[_then], COLORS[_now]]),
                    legend=alt.Legend(title=None, orient="top"),
                ),
                tooltip=[
                    "tag:N",
                    "corpus:N",
                    alt.Tooltip("n:Q", title="notes"),
                    alt.Tooltip("obs:Q", format="+.3f", title="observed pair cos"),
                    alt.Tooltip("null:Q", format="+.3f", title="null pair cos"),
                    alt.Tooltip("z:Q", format=".1f"),
                ],
            )
        )
        return (_band + _dots).properties(width=330, height=15 * _half)

    _label = {-1: "as stored", 0: "centered"}.get(
        strip_k.value, f"centered, top {strip_k.value} removed"
    )
    TAGCHART = house(
        alt.hconcat(_panel(_order[:_half]), _panel(_order[_half:]), spacing=40).properties(
            title=ttl(
                f"Does each tag hold together more than random notes of the same count? ({_label})",
                "one row per tag, sorted by today's score, continuing in the right column · dot: how "
                "many standard deviations its notes' mean pair cosine sits above random sets",
                "gray band: |z| < 2, where a random set lands · purple dot: the Jul 28 record · gold "
                "dot: today",
            ),
        )
    )
    TAGSUMM = (
        _df.groupby("corpus")
        .agg(
            mean_z=("z", "mean"),
            median_z=("z", "median"),
            passing=("z", lambda s: int((s > 2).sum())),
            tags=("z", "size"),
        )
        .reset_index()
        .rename(columns={"mean_z": "mean z", "median_z": "median z", "passing": "tags above z = 2"})
    )
    return TAGCHART, TAGSUMM


@app.cell
def _(TAGCHART, TAGSUMM, mo, strip_k):
    mo.vstack(
        [
            mo.md("## The tags, before and after the offset"),
            mo.md(
                "<span style='color:#9a968f'>The record measured mean z 5.4 as stored and 23.0 centered, and "
                "found that also stripping the top components falls back to 5.9. Slide to see both on today's "
                "notes. The gray band is where a random set of notes of the same size lands. Read the gap between "
                "purple and gold dots with care: z divides by the null's spread, which shrinks as a tag gains notes, "
                "so a tag's z climbs with its size even when its notes are no more alike. The observed pair "
                "cosine in the tooltip is the size-free number.</span>"
            ),
            strip_k,
            mo.ui.table(
                TAGSUMM.round(2), selection=None, show_column_summaries=False, show_download=False
            ),
            mo.ui.altair_chart(TAGCHART, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(CLAIMS, COLORS, GOLD, MUTED, NULLS, TEXT, alt, house, mo, np, pd, ttl):
    _q = [
        ("mean_norm", "length of the corpus mean", ".4f"),
        ("median_angle_deg", "median angle to the shared direction (deg)", ".2f"),
        ("mean_pair_cos", "mean note-pair cosine", ".4f"),
        ("centroid_raw_median", "median tag-centroid cosine, as stored", ".3f"),
        ("centroid_cen_median", "median tag-centroid cosine, centered", "+.3f"),
        ("participation", "participation ratio (effective directions)", ".1f"),
        ("top1", "top component's share of variance", ".2%"),
    ]
    _null_name = "today, resampled to 493"
    _dom = [_null_name, *COLORS]
    _scale = alt.Scale(domain=_dom, range=[MUTED, *COLORS.values()])
    _y = alt.Y("kind:N", sort=_dom, title=None, axis=alt.Axis(labelLimit=240))

    def _one(key, title, fmt):
        _vals = [s[key] for s in NULLS["subsample_now_at_then_n"]]
        _nulls = pd.DataFrame([{"v": v, "kind": _null_name} for v in _vals])
        _lo, _hi = np.percentile(_vals, [2.5, 97.5])
        _obs = pd.DataFrame(
            [
                {
                    "v": c[key],
                    "kind": k,
                    "n": c["n"],
                    "where": "inside" if _lo <= c[key] <= _hi else "OUTSIDE",
                    "label": format(c[key], fmt),
                }
                for k, c in CLAIMS.items()
            ]
        )
        _x = alt.X("v:Q", title=title, scale=alt.Scale(zero=False, nice=False, padding=40))
        _a = (
            alt.Chart(_nulls)
            .mark_tick(color=MUTED, opacity=0.3, thickness=1.5, size=14)
            .encode(x=_x, y=_y, tooltip=[alt.Tooltip("v:Q", format=fmt, title="one resample")])
        )
        _w = (
            alt.Chart(pd.DataFrame({"v": [_lo, _hi], "kind": _null_name}))
            .mark_tick(color=TEXT, thickness=2, size=18)
            .encode(x="v:Q", y=_y, tooltip=[alt.Tooltip("v:Q", format=fmt, title="95% bound")])
        )
        _b = (
            alt.Chart(_obs)
            .mark_circle(size=110, opacity=1)
            .encode(
                x="v:Q",
                y=_y,
                color=alt.Color("kind:N", scale=_scale, legend=None),
                tooltip=[
                    alt.Tooltip("kind:N", title="corpus"),
                    alt.Tooltip("n:Q", title="notes"),
                    alt.Tooltip("v:Q", format=fmt, title=title),
                    alt.Tooltip("where:N", title="vs the middle 95% of resamples"),
                ],
            )
        )
        _t = (
            alt.Chart(_obs)
            .mark_text(dx=10, align="left", font="serif", fontSize=11, color=GOLD)
            .encode(x="v:Q", y=_y, text="label:N")
        )
        return (_a + _w + _b + _t).properties(width=560, height=76)

    if NULLS is None:
        _view = mo.md("_No nulls yet: run `scripts/replicate/12_embedding_geometry.py nulls`._")
    else:
        _view = mo.ui.altair_chart(
            house(
                alt.vconcat(*[_one(*q) for q in _q], spacing=18).properties(
                    title=ttl(
                        "Did any quantity move more than resampling alone would move it?",
                        f"top row of each panel: {NULLS['draws']} random 493-note subsets of "
                        "today's corpus, one gray tick each · white ticks: their middle 95%",
                        "dots: the three real corpora; a dot outside the white ticks moved more "
                        "than a resample would",
                    )
                )
            ),
            chart_selection=False,
            legend_selection=False,
        )
    mo.vstack(
        [
            mo.md("## Is the drift bigger than a resample?"),
            mo.md(
                f"<span style='color:#9a968f'>Gray: {NULLS['draws'] if NULLS else 0} random 493-note subsets of "
                "today's corpus, each run through the same function. If July's dot sits inside the white ticks, "
                "nothing moved but the sample. July sits inside on every panel: the record replicates. "
                "Today's own dot leaves on two panels. Participation ratio grows with n (section 17), so "
                "115 at 803 notes is the expected count, not a new geometry. The stored tag-centroid median "
                "(+0.676) sits just below every subsample; the tag set itself grows with n (84 tags at 803 notes "
                "against 60 to 68 in a 493-note subset), so this too is partly a count effect, and it is the one "
                "number here that moved past its null. It drifted 0.02 toward the claim's 0.5 bar and stays far above it.</span>"
            ),
            _view,
        ]
    )
    return


@app.cell
def _(mo):
    metric = mo.ui.dropdown(
        {
            "length of the corpus mean": "mean_norm",
            "median angle to the shared direction (deg)": "median_angle_deg",
            "mean note-pair cosine": "mean_pair_cos",
            "participation ratio": "participation",
            "shared direction's turn from today's (deg)": "axis_to_today_deg",
        },
        value="length of the corpus mean",
        label="watch",
    )
    return (metric,)


@app.cell
def _(CLAIMS, COLORS, GOLD, MUTED, NULLS, alt, house, metric, pd, ttl):
    _key = metric.value
    _g = NULLS["growth"] if NULLS else []
    _df = pd.DataFrame([{"date": r["date"], "n": r["n"], "v": r[_key]} for r in _g])
    _band = pd.DataFrame(
        [
            {
                "date": r["date"],
                "lo": r["band"][_key][0],
                "hi": r["band"][_key][2],
                "k": "middle 95% of random subsets of today, same count",
            }
            for r in _g
            if _key in r["band"]
        ]
    )
    _x = alt.X("date:T", title="corpus as of (ingest date)")
    _y = alt.Y("v:Q", title=metric.selected_key, scale=alt.Scale(zero=False))
    _layers = []
    if len(_band):
        _layers.append(
            alt.Chart(_band)
            .mark_area(opacity=0.3)
            .encode(
                x=_x,
                y=alt.Y("lo:Q", scale=alt.Scale(zero=False)),
                y2="hi:Q",
                fill=alt.Fill(
                    "k:N",
                    scale=alt.Scale(range=[MUTED]),
                    legend=alt.Legend(title=None, orient="bottom-right", labelLimit=360),
                ),
            )
        )
    _layers.append(
        alt.Chart(_df)
        .mark_line(color=GOLD, strokeWidth=2, point=alt.OverlayMarkDef(color=GOLD, size=30))
        .encode(
            x=_x,
            y=_y,
            tooltip=[
                alt.Tooltip("date:T", title="corpus as of"),
                alt.Tooltip("n:Q", title="notes"),
                alt.Tooltip("v:Q", format=".4f", title=metric.selected_key),
            ],
        )
    )
    _snap = {
        "Jul 28 · the record": "2026-07-28",
        "Aug 4 · section 17 sibling": "2026-08-04",
        "Dec 9 · today": "2026-12-09",
    }
    if _key in CLAIMS["Dec 9 · today"]:
        _s = pd.DataFrame(
            [
                {"date": _snap[k], "v": c[_key], "snapshot": k, "n": c["n"]}
                for k, c in CLAIMS.items()
            ]
        )
        _layers.append(
            alt.Chart(_s)
            .mark_point(size=160, filled=False, strokeWidth=2.2)
            .encode(
                x=_x,
                y="v:Q",
                color=alt.Color(
                    "snapshot:N",
                    scale=alt.Scale(domain=list(_snap), range=list(COLORS.values())),
                    legend=alt.Legend(title="real snapshots", orient="top-right"),
                ),
                tooltip=[
                    "snapshot:N",
                    alt.Tooltip("n:Q", title="notes"),
                    alt.Tooltip("v:Q", format=".4f", title=metric.selected_key),
                ],
            )
        )
    GROWTH = house(
        alt.layer(*_layers).properties(
            width=760,
            height=340,
            title=ttl(
                "Did the cone change with time, or only with the note count?",
                "gold line: today's notes cut at each ingest date · gray band: the middle 95% of "
                "random subsets of today with the same count",
                "rings: the three real snapshots · where gold leaves gray, the corpus changed with "
                "time, not just with size",
            ),
        )
    )
    # the last cut is the whole corpus, where the band has zero width
    _out = [
        r
        for r in _g[:-1]
        if _key in r["band"] and not r["band"][_key][0] <= r[_key] <= r["band"][_key][2]
    ]
    _scored = sum(1 for r in _g[:-1] if _key in r["band"])
    GROWTH_OUT = (
        f"Gold leaves gray at {len(_out)} of {_scored} cuts"
        + (f" ({', '.join(r['date'][5:] for r in _out)})." if _out else ".")
        if _scored
        else "No same-n band for this quantity."
    )
    return GROWTH, GROWTH_OUT


@app.cell
def _(GROWTH, GROWTH_OUT, metric, mo):
    mo.vstack(
        [
            mo.md("## The cone as the corpus grew"),
            mo.md(
                "<span style='color:#9a968f'>Gold: today's notes, cut at each ingest date. Gray: a random "
                "subset of today's notes of the same size. Where gold leaves gray, the corpus changed with time, "
                "not just with count. The ingest stamps are a reconstruction (480 notes stamped by Jul 28 against "
                "the record's 493), so the real snapshots are ringed. The bands are nested and come from 30 draws "
                "each, so a stray exit or two is noise; a run of exits is not. Participation ratio is the run: "
                "through mid-July the early corpus spreads over fewer directions than any same-size subset of today's (34 against "
                "38 to 41 at 58 notes), and its mean length rides the top of the band. The cone's lean holds at "
                "every date, but its early shape depended on what was ingested first, not only on how much.</span>"
            ),
            metric,
            mo.md(f"<span style='color:#9a968f'>{GROWTH_OUT}</span>"),
            mo.ui.altair_chart(GROWTH, chart_selection=False, legend_selection=False),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
