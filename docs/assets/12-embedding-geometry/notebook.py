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
    from plot_assets import BG, CYAN, DIM, FRAME, GOLD, MUTED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "e12", REPO / "scripts" / "replicate" / "12_embedding_geometry.py"
    )
    e12 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(e12)

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.32, 0.5, 0.66, 0.82, 0.97)]
    # note-pair and per-item layers inline every row
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        CYAN,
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
def _(BG, DIM, MUTED, TEXT):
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
            .configure_title(color=TEXT, font="serif", fontSize=14, anchor="start", offset=10)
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

    return (house,)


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
            "notes": c["n"],
            "tags": c["n_tags"],
            "|mean|": f"{c['mean_norm']:.4f}",
            "x isotropic": f"{c['cone_ratio']:.1f}",
            "angle to axis": f"{c['median_angle_deg']:.1f}°",
            "note pairs": f"{c['mean_pair_cos']:+.3f} → {c['mean_pair_cos_centered']:+.3f}",
            "tag centroids": f"{c['centroid_raw_median']:+.3f} → {c['centroid_cen_median']:+.3f}",
            "PR": f"{c['participation']:.1f}",
            "top PC": f"{c['top1']:.1%}",
        }

    _iso = RECORD["isotropy"]
    _rec = {
        "corpus": "Jul 28 · as written (README)",
        "holds": "yes",
        "notes": RECORD["n_notes"],
        "tags": RECORD["n_tags"],
        "|mean|": f"{_iso['mean_norm']:.4f}",
        "x isotropic": f"{_iso['mean_norm'] / _iso['mean_norm_isotropic']:.1f}",
        "angle to axis": "—",
        "note pairs": f"{_iso['mean_pairwise_cos']:+.3f} → {_iso['mean_pairwise_cos_centered']:+.3f}",
        "tag centroids": f"{RECORD['centroids']['raw_median']:+.3f} → {RECORD['centroids']['cen_median']:+.3f}",
        "PR": f"{RECORD['spectrum']['participation_ratio']:.1f}",
        "top PC": f"{RECORD['spectrum']['explained'][0]:.1%}",
    }
    mo.vstack(
        [
            mo.md("## The verdict on each corpus"),
            mo.ui.table(
                pd.DataFrame([_rec] + [_row(k, c) for k, c in CLAIMS.items()]),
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
    ISO_DF = pd.DataFrame({"x": ISO_P[:, 0], "y": ISO_P[:, 1], "kind": "isotropic control, same n"})
    MU_NOW = (1 - _s) * MU_T + _s * MU_N
    return CONE_DF, ISO_DF, MU_NOW


@app.cell
def _(
    CONE_DF,
    DIM,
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
                title="along the shared direction",
                axis=alt.Axis(values=[-1, -0.5, 0, 0.5, 1]),
            ),
            y=alt.Y(
                "y:Q",
                scale=alt.Scale(domain=[-_lim, _lim]),
                title="first direction of what is left",
                axis=alt.Axis(values=[-1, -0.5, 0, 0.5, 1]),
            ),
            order="o:Q",
        )
    )
    _iso = (
        alt.Chart(ISO_DF)
        .mark_circle(size=14, color=DIM, opacity=0.9)
        .encode(
            x="x:Q",
            y="y:Q",
            fill=alt.Fill(
                "kind:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title=None, orient="top-left"),
            ),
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
                    title="angle to shared direction (deg)",
                    orient="bottom-left",
                    gradientLength=160,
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
        alt.layer(_circle, _iso, _arrow, _both, _other, _origin, _ring).properties(
            width=760,
            height=760,
            title="Every tagged note on the unit sphere, seen from the side the shared direction points to",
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
def _(
    CORPORA,
    CYAN,
    DIM,
    GOLD,
    MUTED,
    NULLS,
    alt,
    e12,
    geometry,
    house,
    np,
    pd,
):
    _rng = np.random.default_rng(e12.SEED)
    _rows = []
    _colors = {
        "Jul 28 · the record": MUTED,
        "Aug 4 · section 17 sibling": CYAN,
        "Dec 9 · today": GOLD,
    }
    for _name, (_X, _) in CORPORA.items():
        _M = _X if geometry.value == "as stored" else e12.unit(_X - _X.mean(0))
        _G = _M @ _M.T
        _v = _rng.choice(_G[np.triu_indices(len(_M), 1)], size=8000, replace=False)
        _rows += [{"cos": float(c), "corpus": _name} for c in _v]
    _pairs = pd.DataFrame(_rows)
    _iso = pd.DataFrame(
        {"cos": NULLS["isotropic_pairs"] if NULLS else [], "corpus": "isotropic null"}
    )
    _x = alt.X("cos:Q", title="cosine between two notes", scale=alt.Scale(domain=[-0.35, 0.9]))
    _null = (
        alt.Chart(_iso)
        .transform_density("cos", as_=["cos", "density"], extent=[-0.35, 0.9], steps=300)
        .mark_area(color=DIM, opacity=0.85)
        .encode(x=_x, y=alt.Y("density:Q", title="density"))
    )
    _lines = (
        alt.Chart(_pairs)
        .transform_density(
            "cos", groupby=["corpus"], as_=["cos", "density"], extent=[-0.35, 0.9], steps=300
        )
        .mark_line(strokeWidth=2.2)
        .encode(
            x=_x,
            y="density:Q",
            color=alt.Color(
                "corpus:N",
                scale=alt.Scale(
                    domain=[*_colors, "isotropic null"], range=[*_colors.values(), DIM]
                ),
                legend=alt.Legend(title=None, orient="top-right"),
            ),
            tooltip=[
                "corpus:N",
                alt.Tooltip("cos:Q", format=".3f"),
                alt.Tooltip("density:Q", format=".2f"),
            ],
        )
    )
    _zero = (
        alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(stroke=DIM, strokeDash=[4, 3]).encode(x="x:Q")
    )
    PAIRS = house(
        (_null + _zero + _lines).properties(
            width=620,
            height=300,
            title=f"Note-pair cosines, {geometry.value}, against random directions (gray)",
        )
    )
    return (PAIRS,)


@app.cell
def _(CLAIMS, CYAN, DIM, GOLD, MUTED, NULLS, alt, house, pd):
    _colors = {
        "Jul 28 · the record": MUTED,
        "Aug 4 · section 17 sibling": CYAN,
        "Dec 9 · today": GOLD,
    }
    _rows = []
    for _name, _c in CLAIMS.items():
        _rows.append({"corpus": _name, "v": _c["mean_norm"], "n": _c["n"]})
    _rows += [
        {"corpus": "isotropic null, n = 493", "v": r["mean_norm"], "n": 493}
        for r in (NULLS["isotropic"] if NULLS else [])
    ]
    _x = alt.X("v:Q", title="length of the corpus mean vector", scale=alt.Scale(domain=[0, 0.6]))
    _obs = (
        alt.Chart(pd.DataFrame(_rows))
        .mark_tick(thickness=3, size=30)
        .encode(
            x=_x,
            color=alt.Color(
                "corpus:N",
                scale=alt.Scale(
                    domain=["isotropic null, n = 493", *_colors], range=[DIM, *_colors.values()]
                ),
                legend=alt.Legend(title=None, orient="top", columns=4),
            ),
            tooltip=["corpus:N", "n:Q", alt.Tooltip("v:Q", format=".4f", title="|mean|")],
        )
    )
    MEANLEN = house(
        _obs.properties(
            width=620,
            height=60,
            title="How far the corpus mean sits from the origin (a ball sits at the left edge)",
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
                "(gray). Two vault notes meet near +0.26, on every date. Center the corpus and the curves land on "
                "the null's axis: the shared lean is a single offset, not a crowd.</span>"
            ),
            geometry,
            mo.ui.altair_chart(PAIRS, chart_selection=False, legend_selection=False),
            mo.ui.altair_chart(MEANLEN, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(CLAIMS, CORPORA, CYAN, DIM, GOLD, MUTED, NULLS, alt, e12, house, pd):
    _colors = {
        "Jul 28 · the record": MUTED,
        "Aug 4 · section 17 sibling": CYAN,
        "Dec 9 · today": GOLD,
    }
    _rows = []
    for _name, (_X, _) in CORPORA.items():
        _ev = e12.spectrum(_X)[:200]
        _rows += [{"k": i + 1, "share": float(v), "corpus": _name} for i, v in enumerate(_ev)]
    _iso = pd.DataFrame(
        [
            {"k": i + 1, "share": v, "corpus": "isotropic null"}
            for i, v in enumerate(NULLS["isotropic_spectrum"] if NULLS else [])
        ]
    )
    _dom = [*_colors, "isotropic null"]
    _rng = [*_colors.values(), DIM]
    _x = alt.X(
        "k:Q",
        scale=alt.Scale(type="log", domain=[1, 200], clamp=True),
        title="component (largest first)",
    )
    _y = alt.Y(
        "share:Q",
        scale=alt.Scale(type="log", domain=[8e-4, 0.06], clamp=True),
        title="share of the centered variance",
    )
    _null = alt.Chart(_iso).mark_line(color=DIM, strokeWidth=7, opacity=0.95).encode(x=_x, y=_y)
    _lines = (
        alt.Chart(pd.DataFrame(_rows))
        .mark_line(strokeWidth=2)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "corpus:N",
                scale=alt.Scale(domain=_dom, range=_rng),
                legend=alt.Legend(title=None, orient="bottom-left"),
            ),
            tooltip=["corpus:N", "k:Q", alt.Tooltip("share:Q", format=".2%")],
        )
    )
    _pr = pd.DataFrame([{"corpus": k, "pr": c["participation"]} for k, c in CLAIMS.items()])
    _prr = (
        alt.Chart(_pr)
        .mark_rule(strokeDash=[5, 3], strokeWidth=1.4)
        .encode(
            x=alt.X("pr:Q", scale=alt.Scale(type="log", domain=[1, 200])),
            color=alt.Color("corpus:N", scale=alt.Scale(domain=_dom, range=_rng), legend=None),
            tooltip=["corpus:N", alt.Tooltip("pr:Q", format=".1f", title="participation ratio")],
        )
    )
    SPECTRUM = house(
        (_null + _lines + _prr).properties(
            width=620,
            height=360,
            title="Behind the offset: the spectrum (dashed: each corpus's participation ratio)",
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
def _(DIM, GOLD, MUTED, TAGZ, alt, house, pd, strip_k):
    _rows = []
    for _name, _z in TAGZ.items():
        for _t, _v in _z.items():
            _rows.append({"tag": _t, "corpus": _name, **_v})
    _df = pd.DataFrame(_rows)
    _order = _df[_df.corpus == "Dec 9 · today"].sort_values(
        "z", ascending=False
    ).tag.tolist() + sorted(set(_df.tag) - set(_df[_df.corpus == "Dec 9 · today"].tag))
    _y = alt.Y("tag:N", sort=_order, title=None, axis=alt.Axis(labelFontSize=10))
    _band = (
        alt.Chart(pd.DataFrame({"x": [-2], "x2": [2], "k": ["null: |z| < 2"]}))
        .mark_rect(color=DIM, opacity=0.55)
        .encode(
            x="x:Q",
            x2="x2:Q",
            fill=alt.Fill(
                "k:N", scale=alt.Scale(range=[DIM]), legend=alt.Legend(title=None, orient="top")
            ),
        )
    )
    _dots = (
        alt.Chart(_df)
        .mark_circle(size=55, opacity=0.95)
        .encode(
            x=alt.X(
                "z:Q",
                title="coherence z against size-matched random notes",
                axis=alt.Axis(orient="top"),
            ),
            y=_y,
            color=alt.Color(
                "corpus:N",
                scale=alt.Scale(
                    domain=["Jul 28 · the record", "Dec 9 · today"], range=[MUTED, GOLD]
                ),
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
    _label = {-1: "as stored", 0: "centered"}.get(
        strip_k.value, f"centered, top {strip_k.value} removed"
    )
    TAGCHART = house(
        (_band + _dots).properties(
            width=620, height=max(10 * len(_order), 300), title=f"Every tag's coherence, {_label}"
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
                "gray and gold dots with care: z divides by the null's spread, which shrinks as a tag gains notes, "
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
def _(CLAIMS, CYAN, DIM, GOLD, MUTED, NULLS, alt, house, mo, pd):
    _q = [
        ("mean_norm", "|mean|"),
        ("median_angle_deg", "median angle to axis (deg)"),
        ("mean_pair_cos", "mean note-pair cos"),
        ("centroid_raw_median", "tag centroid cos, stored"),
        ("centroid_cen_median", "tag centroid cos, centered"),
        ("participation", "participation ratio"),
        ("top1", "top component share"),
    ]
    _colors = {
        "Jul 28 · the record": MUTED,
        "Aug 4 · section 17 sibling": CYAN,
        "Dec 9 · today": GOLD,
    }
    _dom = ["today, subsampled to 493", *_colors]
    _rng = [DIM, *_colors.values()]

    def _one(key, title):
        _nulls = pd.DataFrame(
            [{"v": s[key], "kind": _dom[0]} for s in NULLS["subsample_now_at_then_n"]]
        )
        _obs = pd.DataFrame([{"v": c[key], "kind": k, "n": c["n"]} for k, c in CLAIMS.items()])
        _x = alt.X("v:Q", title=title, scale=alt.Scale(zero=False))
        _a = (
            alt.Chart(_nulls)
            .transform_calculate(j="(random() - 0.5) * 18")
            .mark_circle(size=22, opacity=0.9)
            .encode(
                x=_x,
                yOffset=alt.YOffset("j:Q", scale=None),
                color=alt.Color(
                    "kind:N",
                    scale=alt.Scale(domain=_dom, range=_rng),
                    legend=alt.Legend(title=None, orient="top") if key == "mean_norm" else None,
                ),
            )
        )
        _b = (
            alt.Chart(_obs)
            .mark_tick(thickness=3, size=34)
            .encode(
                x=_x,
                color=alt.Color("kind:N", scale=alt.Scale(domain=_dom, range=_rng), legend=None),
                tooltip=["kind:N", "n:Q", alt.Tooltip("v:Q", format=".4f")],
            )
        )
        return (_a + _b).properties(width=560, height=44)

    if NULLS is None:
        _view = mo.md("_No nulls yet: run `scripts/replicate/12_embedding_geometry.py nulls`._")
    else:
        _view = mo.ui.altair_chart(
            house(
                alt.vconcat(*[_one(k, t) for k, t in _q], spacing=14).properties(
                    title="Each quantity, then and now, inside today's corpus resampled to the record's size (gray)"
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
                "today's corpus, each run through the same function. If July's value sits inside the gray, "
                "nothing moved but the sample. July sits inside the gray on every row: the record replicates. "
                "Today's own tick leaves the gray on two rows. Participation ratio grows with n (section 17), so "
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
def _(CLAIMS, CYAN, DIM, GOLD, MUTED, NULLS, alt, house, metric, pd):
    _key = metric.value
    _g = NULLS["growth"] if NULLS else []
    _df = pd.DataFrame([{"date": r["date"], "n": r["n"], "v": r[_key]} for r in _g])
    _band = pd.DataFrame(
        [
            {
                "date": r["date"],
                "lo": r["band"][_key][0],
                "hi": r["band"][_key][2],
                "k": "random subset of today, same n",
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
            .mark_area(color=DIM, opacity=0.8)
            .encode(
                x=_x,
                y=alt.Y("lo:Q", scale=alt.Scale(zero=False)),
                y2="hi:Q",
                fill=alt.Fill(
                    "k:N",
                    scale=alt.Scale(range=[DIM]),
                    legend=alt.Legend(title=None, orient="bottom-right"),
                ),
            )
        )
    _layers.append(
        alt.Chart(_df)
        .mark_line(color=GOLD, strokeWidth=2, point=alt.OverlayMarkDef(color=GOLD, size=30))
        .encode(
            x=_x, y=_y, tooltip=[alt.Tooltip("date:T"), "n:Q", alt.Tooltip("v:Q", format=".4f")]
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
                    scale=alt.Scale(domain=list(_snap), range=[MUTED, CYAN, GOLD]),
                    legend=alt.Legend(title="real snapshots", orient="top-right"),
                ),
                tooltip=["snapshot:N", "n:Q", alt.Tooltip("v:Q", format=".4f")],
            )
        )
    GROWTH = house(
        alt.layer(*_layers).properties(width=760, height=340, title="The cone as the corpus grew")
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
