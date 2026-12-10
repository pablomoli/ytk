# /// script
# [tool.marimo.opengraph]
# title = "15 · The plane through two documents"
# description = "Holds: every pair shows the offset; the record's 8.4x pair was a high draw."
# ///
"""E15, re-asked: does a plane through two documents still show the offset?

Reads stored vectors only: the frozen August harvest in ../10-tag-coherence/
and today's harvest under ~/.ytk/replications/15-plane-geometry/ (built by
scripts/replicate/15_plane.py; sha256 in the README's Later note).

    uv run --group figures marimo edit docs/assets/15-plane-geometry/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E15 · the plane through two documents, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import importlib.util
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from matplotlib.colors import to_hex

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, CYAN, DIM, GOLD, MUTED, RED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location("p15", REPO / "scripts/replicate/15_plane.py")
    p15 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(p15)

    HUB = "http://127.0.0.1:6969/vault-media/"
    # magma lifted out of its near-black end so short shadows stay visible
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.3, 0.45, 0.6, 0.75, 0.88, 0.98)]
    # the null strips inline a few thousand rows
    _ = alt.data_transformers.disable_max_rows()

    def style(chart):
        return (
            chart.configure(background=BG, font="serif")
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#17171d",
                domainColor=DIM,
                tickColor=DIM,
                labelFont="serif",
                titleFont="serif",
                labelLimit=260,
                labelFontSize=12,
                titleFontSize=13,
            )
            .configure_title(
                color=TEXT,
                font="serif",
                fontSize=16,
                anchor="start",
                subtitleColor=MUTED,
                subtitleFontSize=12,
            )
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont="serif",
                titleFont="serif",
                labelFontSize=12,
                titleFontSize=12,
                symbolSize=120,
                symbolOpacity=1,
                symbolStrokeWidth=2,
                labelLimit=380,
            )
            .configure_view(stroke=None)
        )

    return (
        BG,
        CYAN,
        DIM,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        RED,
        TEXT,
        alt,
        mo,
        np,
        p15,
        pd,
        style,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # A plane through two documents, then and now

    **The claim (E15, August 2).** Take any two notes, span the flat plane
    through their two 1024-dimension vectors, and cast every other note's
    shadow onto it. In this vault an arbitrary pair keeps a median shadow
    **8.4x** longer than chance, an isotropic cloud of the same shape stays at
    chance (0.9x), and removing the shared direction drops it to 2.0x: *the
    plane shows the offset every note carries, not the corpus.* Second
    clause: for one query note, a plane fitted to its centered neighborhood
    separates neighbors from the rest **3.3x**, a similar pair 1.7x, an
    arbitrary pair 1.3x. *Choose the plane, not the points.*

    **Re-asked here.** The record's own input survives: the frozen harvest of
    493 rows in section 10 (482 distinct notes: August stored 11 of them
    twice). Against it, the same harvest run on today's store (December 9):
    803 tagged notes, 477 of August's 482 still there, 7 of those
    re-embedded since. Both
    are judged against three nulls drawn in grey: another pair, another
    query note, and another 80% of the notes.
    """)
    return


@app.cell
def _(HUB, np, p15):
    XT, RT = p15.load_then()
    _now = p15.load_now()
    XN, RN = _now or (None, [])
    T2N = p15.pair_index(RT, RN) if _now else {}
    # the frozen tags.json kept only a truncated name; covers, dates and full
    # titles come from the same note in today's harvest
    for _i, _r in enumerate(RT):
        _m = RN[T2N[_i]] if _i in T2N else {}
        _r["title"] = _m.get("title") or _r["name"]
        _r["date"] = _m.get("date", "")
        _r["image"] = HUB + _m["thumb"] if _m.get("thumb") else None
    for _r in RN:
        _r["image"] = HUB + _r["thumb"] if _r.get("thumb") else None
    # August stored 11 notes twice under one key; today's note pairs with the
    # closer copy, so the other copy reads as "stored twice", not as moved
    N2T = {}
    for _i, _j in T2N.items():
        if _j not in N2T or XT[_i] @ XN[_j] > XT[N2T[_j]] @ XN[_j]:
            N2T[_j] = _i
    PAIR_NOW = (T2N[p15.PAIR[0]], T2N[p15.PAIR[1]]) if _now else None
    _f = sorted(p15.REPL.glob("nulls-*.json"))
    import json as _json

    NULLS = _json.loads(_f[-1].read_text()) if _f else None
    ISO = {
        "then": p15.unit(np.random.default_rng(p15.SEED).normal(size=XT.shape)),
        "now": p15.unit(np.random.default_rng(p15.SEED).normal(size=XN.shape)) if _now else None,
    }
    return ISO, N2T, NULLS, PAIR_NOW, RN, RT, T2N, XN, XT


@app.cell
def _(PAIR_NOW, XN, XT, mo, p15):
    with mo.status.spinner("re-asking the claim on both harvests"):
        CLAIMS = {"Aug 2 · frozen harvest": p15.claim(XT)}
        if XN is not None:
            CLAIMS["Dec 9 · today's store"] = p15.claim(XN, PAIR_NOW)
    return (CLAIMS,)


@app.cell
def _(CLAIMS, NULLS, mo, np, pd):
    def _row(name, c):
        return {
            "harvest": name,
            "holds": "yes" if c["holds"] else "NO",
            "notes": c["n"],
            "pair": f"{c['raw_x']:.1f}x",
            "isotropic": f"{c['isotropic_x']:.2f}x",
            "centered": f"{c['centered_x']:.1f}x",
            "cone basis": f"{c['cone_x']:.1f}x",
            "sep. arbitrary / similar / fitted": (
                f"{c['sep']['pair_raw']:.2f} / {c['sep']['similar_pair']:.2f} / {c['sep']['local_pca']:.2f}"
            ),
            "global SVD sep.": f"{c['sep']['svd_top2']:.2f}",
        }

    _rows = [
        {
            "harvest": "Aug 2 · the record (README)",
            "holds": "yes",
            "notes": 493,
            "pair": "8.4x",
            "isotropic": "0.85x",
            "centered": "2.0x",
            "cone basis": "12.2x",
            "sep. arbitrary / similar / fitted": "1.35 / 1.70 / 3.30",
            "global SVD sep.": "1.56",
        }
    ] + [_row(k, c) for k, c in CLAIMS.items()]
    _extra = ""
    if NULLS:
        _q = NULLS["now"]["queries"]
        _share = np.mean(
            [a > b > c for a, b, c in zip(_q["local_pca"], _q["similar_pair"], _q["pair_raw"])]
        )
        _qt = NULLS["then"]["queries"]
        _share_t = np.mean(
            [a > b > c for a, b, c in zip(_qt["local_pca"], _qt["similar_pair"], _qt["pair_raw"])]
        )
        _extra = (
            f"The record measured clause 2 on one query note. Over {len(_q['pair_raw'])} random query notes, "
            f"the ordering fitted > similar > arbitrary holds for **{_share_t:.0%}** of them then and "
            f"**{_share:.0%}** now."
        )
    mo.vstack(
        [
            mo.md("## The verdict on each harvest"),
            mo.md(
                "<span style='color:#9a968f'>The middle four columns are median shadow length over chance "
                "(chance = 0.044, the share of a random direction that survives in 2 of 1024 dimensions): "
                "the record's pair as stored, an isotropic control cloud, the pair with the shared direction "
                "removed (centered), and a basis along the cone. Separation is the neighbors' median shadow "
                "over everyone else's, for the 24 nearest notes to the interview video.</span>"
            ),
            mo.ui.table(pd.DataFrame(_rows), selection=None, show_column_summaries=False),
            mo.md(_extra),
        ]
    )
    return


@app.cell
def _(CLAIMS, DIM, GOLD, MUTED, NULLS, RED, TEXT, alt, mo, np, pd, style):
    if not NULLS:
        _view = mo.md("_No nulls yet: run `scripts/replicate/15_plane.py nulls`._")
    else:
        _names = list(CLAIMS)
        _tags = {"then": _names[0], "now": _names[-1]}
        _rows_label = {
            "isotropic": "isotropic control",
            "centered": "shared direction removed",
            "raw": "as stored",
        }
        _null = []
        for _t, _h in _tags.items():
            for _k, _lab in _rows_label.items():
                _null += [{"plane": _lab, "harvest": _h, "x": _v} for _v in NULLS[_t]["pairs"][_k]]
        _sub = []
        for _t, _h in _tags.items():
            for _k, _lab in (
                ("raw_x", "as stored"),
                ("centered_x", "shared direction removed"),
                ("isotropic_x", "isotropic control"),
            ):
                _vals = sorted(s[_k] for s in NULLS[_t]["subsample"])
                _sub.append({"plane": _lab, "harvest": _h, "lo": _vals[1], "hi": _vals[-2]})
        _obs = []
        for _h, _c in CLAIMS.items():
            for _k, _lab in (
                ("raw_x", "as stored"),
                ("centered_x", "shared direction removed"),
                ("isotropic_x", "isotropic control"),
            ):
                _obs.append({"plane": _lab, "harvest": _h, "x": _c[_k], "what": _h})
        _p95 = []
        for _t, _h in _tags.items():
            for _k, _lab in _rows_label.items():
                _v = float(np.percentile(NULLS[_t]["pairs"][_k], 95))
                _p95.append({"plane": _lab, "harvest": _h, "x": _v})
        _order = list(_rows_label.values())
        _x = alt.X(
            "x:Q",
            scale=alt.Scale(type="log", domain=[0.5, 14], nice=False),
            title="median shadow length, times chance (log)",
        )
        _y = alt.Y("plane:N", sort=_order, title=None)
        _yo = alt.YOffset("harvest:N", sort=_names, scale=alt.Scale(paddingInner=0.4))
        _nk = ["400 other pairs (thin ticks)", "80% subsamples, 58 of 60 (bar)"]
        _nscale = alt.Scale(domain=_nk, range=[DIM, "#6a6a74"])
        _ticks = (
            alt.Chart(pd.DataFrame(_null).assign(k=_nk[0]))
            .mark_tick(thickness=1.4, size=13, opacity=0.55)
            .encode(
                x=_x,
                y=_y,
                yOffset=_yo,
                color=alt.Color(
                    "k:N", scale=_nscale, legend=alt.Legend(title="null", orient="right")
                ),
                tooltip=[
                    "harvest",
                    "plane",
                    alt.Tooltip("x:Q", format=".2f", title="other pair, x chance"),
                ],
            )
        )
        _p95m = (
            alt.Chart(pd.DataFrame(_p95))
            .mark_tick(color=MUTED, thickness=2, size=22)
            .encode(
                x=_x,
                y=_y,
                yOffset=_yo,
                tooltip=[
                    "harvest",
                    "plane",
                    alt.Tooltip("x:Q", format=".2f", title="95% of other pairs fall below"),
                ],
            )
        )
        _bars = (
            alt.Chart(pd.DataFrame(_sub).assign(k=_nk[1]))
            .mark_rule(strokeWidth=5, opacity=0.9)
            .encode(
                x="lo:Q",
                x2="hi:Q",
                y=_y,
                yOffset=_yo,
                color=alt.Color("k:N", scale=_nscale, legend=None),
            )
        )
        _dots = (
            alt.Chart(pd.DataFrame(_obs))
            .mark_point(size=130, filled=True, opacity=1, stroke="#08080a", strokeWidth=0.8)
            .encode(
                x=_x,
                y=_y,
                yOffset=_yo,
                color=alt.Color(
                    "what:N",
                    scale=alt.Scale(domain=_names, range=[TEXT, GOLD]),
                    legend=alt.Legend(title="the record's pair, measured on", orient="right"),
                ),
                tooltip=[
                    "harvest",
                    "plane",
                    alt.Tooltip("x:Q", format=".2f", title="times chance"),
                ],
            )
        )
        _chance = (
            alt.Chart(pd.DataFrame({"x": [1.0]}))
            .mark_rule(color=RED, strokeDash=[5, 3])
            .encode(x="x:Q")
        )
        _lab = (
            alt.Chart(pd.DataFrame({"x": [1.0], "t": ["chance"]}))
            .mark_text(color=RED, dx=6, dy=-150, align="left", font="serif", fontSize=12)
            .encode(x="x:Q", text="t:N")
        )
        _chart = (
            alt.layer(_ticks, _bars, _chance, _lab, _p95m, _dots)
            .resolve_scale(color="independent")
            .properties(
                width=860,
                height=330,
                title=alt.Title(
                    "Is the record's pair special, or does every pair show the offset?",
                    subtitle=[
                        "Each row has two strips: upper August, lower December. Grey ticks: 400 other pairs; grey bar: 80% subsamples of the notes;",
                        "light tick: 95% of other pairs fall left of it; dot: the record's pair; red dashed: chance. Every pair as stored sits eight to nine times past chance.",
                    ],
                ),
            )
        )
        _view = style(_chart)
    mo.vstack([mo.md("## Is the offset a property of the pair, or of the vault?"), _view])
    return


@app.cell
def _(N2T, RN, T2N, mo, p15):
    def _label(r):
        return f"{r['title'][:72]}  ·  {r['source']}"

    _opts = {}
    for _j in sorted(N2T, key=lambda j: RN[j]["title"].lower()):
        _l = _label(RN[_j])
        if _l in _opts:
            _l = f"{_l} ({_j})"
        _opts[_l] = _j
    _inv = {v: k for k, v in _opts.items()}
    pick_a = mo.ui.dropdown(
        _opts, value=_inv[T2N[p15.PAIR[0]]], searchable=True, label="document A", full_width=True
    )
    pick_b = mo.ui.dropdown(
        _opts, value=_inv[T2N[p15.PAIR[1]]], searchable=True, label="document B", full_width=True
    )
    basis = mo.ui.radio(
        {
            "span(A, B), as stored": "raw",
            "span(A, B), shared direction removed": "centered",
            "fitted to A's 24 nearest notes": "local",
        },
        value="span(A, B), as stored",
        label="plane",
        inline=True,
    )
    when = mo.ui.slider(0, 1, step=0.05, value=1.0, label="August → December", show_value=True)
    return basis, pick_a, pick_b, when


@app.cell
def _(ISO, N2T, RN, RT, XN, XT, basis, np, p15, pick_a, pick_b):
    def plane(X, a, b, mode):
        """(cloud, basis) for the reader's pair; local is oriented so A
        projects positive on both axes, keeping then and now comparable."""
        if mode == "raw":
            return X, p15.plane_basis(X[a], X[b])
        Xc = p15.unit(X - X.mean(0))
        if mode == "centered":
            return Xc, p15.plane_basis(Xc[a], Xc[b])
        nb = np.argsort(-(X @ X[a]))[:24]
        N = Xc[nb]
        B = np.linalg.svd(N - N.mean(0), full_matrices=False)[2][:2]
        B = B * np.sign(B @ Xc[a])[:, None]
        return Xc, B

    def walk(M, B, a, b, rows):
        """Slerp stops from A to B, each decoded to the nearest real note in
        all 1024 dimensions; the arc lies in span(A, B) exactly."""
        om = float(np.arccos(np.clip(M[a] @ M[b], -1, 1)))
        out = []
        for s in (0.25, 0.5, 0.75):
            v = (np.sin((1 - s) * om) * M[a] + np.sin(s * om) * M[b]) / np.sin(om)
            sims = M @ v
            sims[[a, b]] = -2
            k = int(np.argmax(sims))
            xy = v @ B.T
            out.append(
                {
                    "x": float(xy[0]),
                    "y": float(xy[1]),
                    "stop": f"{int(s * 100)}% of the way",
                    "nearest": rows[k]["title"],
                    "cos": float(sims[k]),
                }
            )
        return out, om

    _jn_a, _jn_b = pick_a.value, pick_b.value
    SAME = _jn_a == _jn_b
    if SAME:
        _jn_b = next(j for j in N2T if j != _jn_a)
    _ia, _ib = N2T[_jn_a], N2T[_jn_b]
    MODE = basis.value
    VIEWS = {}
    for _tag, _X, _rows, _a, _b in (("then", XT, RT, _ia, _ib), ("now", XN, RN, _jn_a, _jn_b)):
        _M, _B = plane(_X, _a, _b, MODE)
        _P = _M @ _B.T
        _Y = ISO[_tag]
        _Pi = _Y @ p15.plane_basis(_Y[0], _Y[1]).T
        _w, _om = walk(_M, _B, _a, _b, _rows) if MODE != "local" else ([], None)
        VIEWS[_tag] = {
            "P": _P,
            "r": np.linalg.norm(_P, axis=1),
            "iso": _Pi,
            "walk": _w,
            "omega": _om,
            "a": _a,
            "b": _b,
            "cos": float(_M[_a] @ _M[_b]),
        }
    return MODE, SAME, VIEWS


@app.cell
def _(N2T, RN, RT, T2N, VIEWS, np, pd, when):
    _t = when.value
    _vt, _vn = VIEWS["then"], VIEWS["now"]
    _rows = []
    for _jn, _r in enumerate(RN):
        _it = N2T.get(_jn)
        _b = _vn["P"][_jn]
        if _it is not None:
            _a = _vt["P"][_it]
            _xy = (1 - _t) * _a + _t * _b
            _state, _alpha = "in both", 1.0
            _moved = float(np.linalg.norm(_b - _a))
        else:
            _xy, _state, _alpha, _moved = _b, "new since August", 0.7 * _t, None
        _role = "A" if _jn == _vn["a"] else "B" if _jn == _vn["b"] else "other"
        _rows.append(
            {
                "x": float(_xy[0]),
                "y": float(_xy[1]),
                "shadow": float(np.hypot(*_xy)),
                "title": _r["title"],
                "source": _r["source"],
                "date": _r.get("date") or "",
                "tags": _r.get("tags", ""),
                "state": _state,
                "alpha": _alpha,
                "moved": _moved,
                "role": _role,
                "image": _r["image"],
            }
        )
    _gone = set(range(len(RT))) - set(N2T.values())
    for _it in _gone:
        _r = RT[_it]
        _xy = _vt["P"][_it]
        _rows.append(
            {
                "x": float(_xy[0]),
                "y": float(_xy[1]),
                "shadow": float(np.hypot(*_xy)),
                "title": _r["title"],
                "source": _r["source"],
                "date": "",
                "tags": _r.get("tags", ""),
                "state": "August's second copy of a note" if _it in T2N else "gone since August",
                "alpha": 1 - _t,
                "moved": None,
                "role": "other",
                "image": None,
            }
        )
    PTS = pd.DataFrame(_rows)
    _iso = _vt["iso"] if _t < 0.5 else _vn["iso"]
    ISODF = pd.DataFrame(
        {"x": _iso[:, 0], "y": _iso[:, 1], "k": "isotropic cloud, same plane construction"}
    )
    return ISODF, PTS


@app.cell
def _(
    BG,
    CYAN,
    DIM,
    GOLD,
    ISODF,
    MODE,
    MUTED,
    PTS,
    RAMP,
    RED,
    TEXT,
    VIEWS,
    alt,
    np,
    pd,
    when,
):
    _lim = 1.08
    _sc = alt.Scale(domain=[-_lim, _lim], nice=False)
    _x = alt.X("x:Q", scale=_sc, title="along A (shadow coordinate)")
    _y = alt.Y("y:Q", scale=_sc, title="along the part of B not in A")
    if MODE == "local":
        _x = alt.X("x:Q", scale=_sc, title="first axis of A's neighborhood")
        _y = alt.Y("y:Q", scale=_sc, title="second axis of A's neighborhood")

    def _circle(r, n=180, arc=None):
        th = np.linspace(0, arc if arc is not None else 2 * np.pi, n)
        return pd.DataFrame({"x": r * np.cos(th), "y": r * np.sin(th), "o": np.arange(n)})

    _chance = np.sqrt(2 / 1024)
    _unit = (
        alt.Chart(_circle(1.0))
        .mark_line(color="#1d1d24", strokeWidth=1)
        .encode(x=_x, y=_y, order="o:Q")
    )
    _ch = (
        alt.Chart(_circle(_chance).assign(k="chance: a random direction keeps 0.044"))
        .mark_line(strokeDash=[3, 2], strokeWidth=1.4)
        .encode(
            x=_x,
            y=_y,
            order="o:Q",
            color=alt.Color(
                "k:N",
                scale=alt.Scale(range=[RED]),
                legend=alt.Legend(title=None, orient="top-left"),
            ),
        )
    )
    _iso = (
        alt.Chart(ISODF)
        .mark_circle(size=12, opacity=0.55)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "k:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title="null", orient="bottom-left", labelLimit=320),
            ),
        )
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False, nearest=True)
    _tip = [
        alt.Tooltip("title:N"),
        alt.Tooltip("source:N"),
        alt.Tooltip("date:N", title="saved"),
        alt.Tooltip("tags:N"),
        alt.Tooltip("shadow:Q", format=".3f", title="shadow length"),
        alt.Tooltip("moved:Q", format=".3f", title="moved since August"),
        alt.Tooltip("state:N"),
        alt.Tooltip("image:N"),
    ]
    _base = alt.Chart(PTS).encode(
        x=_x, y=_y, tooltip=_tip, opacity=alt.Opacity("alpha:Q", scale=None)
    )
    _pts = (
        _base.transform_filter("datum.state == 'in both' && datum.role == 'other'")
        .mark_circle(size=34, stroke=BG, strokeWidth=0.4)
        .encode(
            color=alt.Color(
                "shadow:Q",
                scale=alt.Scale(range=RAMP, domain=[0, 0.65], clamp=True),
                legend=alt.Legend(
                    title="shadow length on this plane", orient="top-right", gradientLength=180
                ),
            )
        )
        .add_params(_hover)
    )
    _change = (
        _base.transform_filter("datum.state != 'in both'")
        .mark_circle(size=38, filled=False, strokeWidth=1.1)
        .encode(
            stroke=alt.Stroke(
                "state:N",
                scale=alt.Scale(
                    domain=[
                        "new since August",
                        "gone since August",
                        "August's second copy of a note",
                    ],
                    range=[CYAN, MUTED, "#5c5a56"],
                ),
                legend=alt.Legend(title=None, orient="bottom-right"),
            )
        )
    )
    _ring = _base.mark_circle(size=260, filled=False, stroke=TEXT, strokeWidth=1.5).encode(
        opacity=alt.condition(_hover, alt.value(1), alt.value(0))
    )
    _ab = _base.transform_filter("datum.role != 'other'").mark_point(
        shape="diamond", size=220, filled=True, color=GOLD, stroke=BG, strokeWidth=1
    )
    _abt = (
        alt.Chart(PTS)
        .transform_filter("datum.role != 'other'")
        .mark_text(color=GOLD, dx=12, dy=-12, font="serif", fontSize=17, fontWeight="bold")
        .encode(x=_x, y=_y, text="role:N")
    )
    _layers = [_unit, _iso, _ch, _pts, _change, _ab, _abt, _ring]
    _v = VIEWS["now"] if when.value >= 0.5 else VIEWS["then"]
    if _v["walk"]:
        _arc = _circle(1.0, 80, _v["omega"])
        _layers.insert(
            1,
            alt.Chart(_arc)
            .mark_line(color=GOLD, strokeWidth=1.4, opacity=0.7)
            .encode(x=_x, y=_y, order="o:Q"),
        )
        _layers.append(
            alt.Chart(pd.DataFrame(_v["walk"]))
            .mark_point(shape="circle", size=90, filled=False, color=GOLD, strokeWidth=1.8)
            .encode(
                x=_x,
                y=_y,
                tooltip=[
                    alt.Tooltip("stop:N", title="walk from A to B"),
                    alt.Tooltip("nearest:N", title="nearest real note"),
                    alt.Tooltip("cos:Q", format=".2f", title="cosine"),
                ],
            )
        )
    _layers.insert(
        1,
        alt.Chart(
            pd.DataFrame({"x": [0.0], "y": [-1.015], "t": ["shadow 1: the note lies in the plane"]})
        )
        .mark_text(color=MUTED, font="serif", fontSize=12, align="center", baseline="top")
        .encode(x=_x, y=_y, text="t:N"),
    )
    _sub = [
        "Each dot is a note's shadow, colored by its length; A and B are gold diamonds, the gold arc is the walk between them.",
        "Grey speck at the center: the same plane built through an isotropic cloud. Red dashed ring: chance (0.044).",
    ]
    _ttl = "Where does every note land on the plane through A and B?"
    if MODE == "local":
        _ttl = "Where does every note land on the plane fitted around A?"
        _sub[0] = (
            "Each dot is a note's shadow on the plane fitted to A's 24 nearest notes, colored by its length; A is a gold diamond."
        )
    PLANE = (
        alt.layer(*_layers)
        .resolve_scale(color="independent")
        .properties(
            width=720,
            height=720,
            title=alt.Title(_ttl, subtitle=_sub),
        )
    )
    return (PLANE,)


@app.cell
def _(DIM, GOLD, ISO, MODE, MUTED, NULLS, RED, VIEWS, alt, np, p15, pd, when):
    _tag = "now" if when.value >= 0.5 else "then"
    _v = VIEWS[_tag]
    _chance = float(np.sqrt(2 / 1024))
    _Y = ISO[_tag]
    _ri = np.linalg.norm(_Y @ p15.plane_basis(_Y[0], _Y[1]).T, axis=1)
    _h = pd.concat(
        [
            pd.DataFrame({"shadow": _v["r"], "cloud": "this plane, the vault"}),
            pd.DataFrame({"shadow": _ri, "cloud": "isotropic cloud (null)"}),
        ]
    )
    _hist = (
        alt.Chart(_h)
        .mark_bar(opacity=0.85, binSpacing=0)
        .encode(
            x=alt.X(
                "shadow:Q",
                bin=alt.Bin(extent=[0, 1], step=0.02),
                title="shadow length (1 = the note lies in the plane)",
            ),
            y=alt.Y("count():Q", stack=None, title="notes"),
            tooltip=[
                alt.Tooltip("cloud:N"),
                alt.Tooltip("shadow:Q", bin=alt.Bin(extent=[0, 1], step=0.02), title="shadow from"),
                alt.Tooltip("count():Q", title="notes"),
            ],
            color=alt.Color(
                "cloud:N",
                scale=alt.Scale(
                    domain=["this plane, the vault", "isotropic cloud (null)"], range=[GOLD, DIM]
                ),
                legend=alt.Legend(title=None, orient="top-right"),
            ),
        )
    )
    _cr = (
        alt.Chart(pd.DataFrame({"x": [_chance]}))
        .mark_rule(color=RED, strokeDash=[4, 3])
        .encode(x="x:Q")
    )
    HIST = (_hist + _cr).properties(
        width=470,
        height=250,
        title=alt.Title(
            f"Do the vault's shadows clear chance? ({'December' if _tag == 'now' else 'August'})",
            subtitle=[
                "gold: every note's shadow on this plane; grey: the same plane through an isotropic cloud",
                "red dashed: chance, 0.044. Bars count notes per 0.02 of shadow length.",
            ],
        ),
    )

    _med = float(np.median(_v["r"])) / _chance
    _key = {"raw": "raw", "centered": "centered", "local": None}[MODE]
    if NULLS and _key:
        _nd = pd.concat(
            [
                pd.DataFrame(
                    {"x": NULLS[_tag]["pairs"][_key], "k": "400 random pairs, this plane"}
                ),
                pd.DataFrame(
                    {"x": NULLS[_tag]["pairs"]["isotropic"], "k": "400 pairs of an isotropic cloud"}
                ),
            ]
        )
        _xs = alt.X(
            "x:Q",
            scale=alt.Scale(type="log", domain=[0.5, 14], nice=False),
            title="median shadow, times chance (log)",
        )
        _ys = alt.Y(
            "k:N",
            title=None,
            sort=["400 random pairs, this plane", "400 pairs of an isotropic cloud"],
        )
        _null = (
            alt.Chart(_nd)
            .mark_tick(thickness=1.3, size=26, opacity=0.6, color=DIM)
            .encode(
                x=_xs,
                y=_ys,
                tooltip=[
                    alt.Tooltip("k:N", title="null"),
                    alt.Tooltip("x:Q", format=".2f", title="x chance"),
                ],
            )
        )
        _p95 = _nd.groupby("k", as_index=False)["x"].quantile(0.95)
        _p95m = (
            alt.Chart(_p95)
            .mark_tick(color=MUTED, thickness=2, size=34)
            .encode(
                x=_xs,
                y=_ys,
                tooltip=[
                    alt.Tooltip("k:N", title="null"),
                    alt.Tooltip("x:Q", format=".2f", title="95% fall below"),
                ],
            )
        )
        _rank = float(np.mean(np.asarray(NULLS[_tag]["pairs"][_key]) < _med))
        _obs = (
            alt.Chart(
                pd.DataFrame(
                    {
                        "x": [_med],
                        "k": ["400 random pairs, this plane"],
                        "t": [f"your pair {_med:.1f}x, above {_rank:.0%} of pairs"],
                    }
                )
            )
            .mark_point(shape="diamond", size=260, filled=True, color=GOLD, stroke="#08080a")
            .encode(x=_xs, y=_ys, tooltip=[alt.Tooltip("t:N", title="this pair")])
        )
        _obst = (
            alt.Chart(
                pd.DataFrame(
                    {
                        "x": [_med],
                        "k": ["400 random pairs, this plane"],
                        "t": [f"your pair: {_med:.1f}x, above {_rank:.0%}"],
                    }
                )
            )
            .mark_text(color=GOLD, font="serif", fontSize=12, dy=-22, align="right")
            .encode(x=_xs, y=_ys, text="t:N")
        )
        _cr2 = (
            alt.Chart(pd.DataFrame({"x": [1.0]}))
            .mark_rule(color=RED, strokeDash=[4, 3])
            .encode(x="x:Q")
        )
        RANK = alt.layer(_null, _p95m, _cr2, _obs, _obst).properties(
            width=470,
            height=160,
            title=alt.Title(
                "Is your pair unusual among pairs?",
                subtitle=[
                    "grey ticks: 400 random pairs per row; light tick: 95% of them fall left of it",
                    "gold diamond: your pair's median shadow; red dashed: chance",
                ],
            ),
        )
    else:
        RANK = (
            alt.Chart(
                pd.DataFrame(
                    {
                        "t": [
                            "A plane fitted to a neighborhood has no pair to rank;",
                            "see clause 2 below.",
                        ]
                    }
                )
            )
            .mark_text(color=MUTED, font="serif", fontSize=13, align="left")
            .encode(text="t:N", y=alt.Y("t:N", axis=None, sort=None))
            .properties(width=470, height=60)
        )
    MEDIAN_X = _med
    return HIST, MEDIAN_X, RANK


@app.cell
def _(
    HIST,
    MEDIAN_X,
    MODE,
    PLANE,
    PTS,
    RANK,
    SAME,
    VIEWS,
    basis,
    mo,
    pick_a,
    pick_b,
    style,
    when,
):
    _v = VIEWS["now"] if when.value >= 0.5 else VIEWS["then"]
    _n_new = int((PTS.state == "new since August").sum())
    _n_gone = int((PTS.state == "gone since August").sum())
    _n_twin = int((PTS.state == "August's second copy of a note").sum())
    _moved = PTS.moved.dropna()
    _walk = ""
    if _v["walk"]:
        _mid = _v["walk"][1]
        _walk = (
            f" The gold arc is the walk from A to B on the sphere; its midpoint decodes to "
            f"*{_mid['nearest'][:70]}* (cosine {_mid['cos']:.2f})."
        )
    _note = (
        f"cos(A, B) = {_v['cos']:+.3f} in this plane's cloud. Median shadow **{MEDIAN_X:.1f}x chance**."
        f" {_n_new} notes new since August (cyan rings), {_n_gone} gone and {_n_twin} second copies August stored twice (grey rings); shared notes moved a median "
        f"{_moved.median():.3f} in this plane between the two harvests.{_walk}"
    )
    if SAME:
        _note = "_A and B are the same note; B falls back to another note._ " + _note
    if MODE == "raw":
        _note += " The grey blob at the center is an isotropic cloud through the same construction: that is what a plane through two documents shows when there is no shared direction."
    mo.vstack(
        [
            mo.md("## Pick two documents and watch the plane"),
            mo.hstack([pick_a, pick_b], widths=[1, 1], gap=2),
            mo.hstack([basis, when], justify="start", gap=3),
            mo.md(f"<span style='color:#9a968f'>{_note} Hover any note for its cover.</span>"),
            mo.hstack(
                [
                    mo.ui.altair_chart(style(PLANE), chart_selection=False, legend_selection=False),
                    mo.vstack([style(HIST), style(RANK)], gap=2),
                ],
                justify="start",
                gap=2,
                align="start",
            ),
        ]
    )
    return


@app.cell
def _(
    CLAIMS,
    DIM,
    GOLD,
    MUTED,
    N2T,
    NULLS,
    TEXT,
    VIEWS,
    XN,
    XT,
    alt,
    mo,
    np,
    p15,
    pd,
    style,
):
    _names = list(CLAIMS)
    _qa = {"then": VIEWS["then"]["a"], "now": VIEWS["now"]["a"]}
    _lab = {
        "pair_raw": "arbitrary pair through the query",
        "similar_pair": "query + its nearest note",
        "local_pca": "fitted to the query's 24 nearest",
    }

    def _sep(X, q, other):
        Xc = p15.unit(X - X.mean(0))
        order = np.argsort(-(X @ X[q]))
        nb, rest = order[:24], order[24:]
        N = Xc[nb]
        out = {}
        for key, M, B in (
            ("pair_raw", X, p15.plane_basis(X[q], X[other])),
            ("similar_pair", X, p15.plane_basis(X[q], X[order[1]])),
            ("local_pca", Xc, np.linalg.svd(N - N.mean(0), full_matrices=False)[2][:2]),
        ):
            r = np.linalg.norm(M @ B.T, axis=1)
            out[key] = float(np.median(r[nb]) / np.median(r[rest]))
        return out

    _obs = []
    for _tag, _X, _h in (("then", XT, _names[0]), ("now", XN, _names[-1])):
        _s = _sep(_X, _qa[_tag], VIEWS[_tag]["b"])
        _obs += [
            {"plane": _lab[k], "harvest": _h, "sep": v, "who": "document A as the query"}
            for k, v in _s.items()
        ]
        _c = CLAIMS[_h]["sep"]
        _obs += [
            {
                "plane": _lab[k],
                "harvest": _h,
                "sep": _c[k],
                "who": "the record's query (interview video)",
            }
            for k in _lab
        ]
    _null = []
    if NULLS:
        for _tag, _h in (("then", _names[0]), ("now", _names[-1])):
            for _k in _lab:
                _null += [
                    {"plane": _lab[_k], "harvest": _h, "sep": v} for v in NULLS[_tag]["queries"][_k]
                ]
    _y = alt.Y("plane:N", sort=list(_lab.values()), title=None)
    _yo = alt.YOffset("harvest:N", sort=_names, scale=alt.Scale(paddingInner=0.4))
    _x = alt.X(
        "sep:Q",
        scale=alt.Scale(type="log", domain=[0.9, 8], nice=False),
        title="separation: neighbors' median shadow over the rest's (log)",
    )
    _nl = (
        alt.Chart(pd.DataFrame(_null).assign(k="200 random query notes (null)"))
        .mark_tick(thickness=1.4, size=13, opacity=0.6)
        .encode(
            x=_x,
            y=_y,
            yOffset=_yo,
            color=alt.Color(
                "k:N", scale=alt.Scale(range=[DIM]), legend=alt.Legend(title="null", orient="right")
            ),
        )
    )
    _odf = pd.DataFrame(_obs)
    _shape = alt.Shape(
        "who:N",
        scale=alt.Scale(
            domain=["document A as the query", "the record's query (interview video)"],
            range=["diamond", "circle"],
        ),
        legend=alt.Legend(
            title="query",
            orient="right",
            symbolFillColor=TEXT,
            symbolStrokeColor=TEXT,
            labelLimit=320,
        ),
    )
    _hcol = alt.Color(
        "harvest:N",
        scale=alt.Scale(domain=_names, range=[TEXT, GOLD]),
        legend=alt.Legend(title="measured on", orient="right"),
    )
    _tipo = ["harvest", "plane", "who", alt.Tooltip("sep:Q", format=".2f", title="separation")]
    # the record's query is filled and small, document A hollow and large, so
    # the two stay visible when A is the interview video and they coincide
    _ob = (
        alt.Chart(_odf[_odf.who != "document A as the query"])
        .mark_point(size=110, filled=True, stroke="#08080a", strokeWidth=0.8)
        .encode(x=_x, y=_y, yOffset=_yo, shape=_shape, color=_hcol, tooltip=_tipo)
    )
    _oa = (
        alt.Chart(_odf[_odf.who == "document A as the query"])
        .mark_point(size=330, filled=False, strokeWidth=1.8)
        .encode(
            x=_x,
            y=_y,
            yOffset=_yo,
            shape=_shape,
            color=alt.Color(
                "harvest:N", scale=alt.Scale(domain=_names, range=[TEXT, GOLD]), legend=None
            ),
            tooltip=_tipo,
        )
    )
    _p95 = (
        pd.DataFrame(_null).groupby(["plane", "harvest"], as_index=False)["sep"].quantile(0.95)
        if _null
        else pd.DataFrame(columns=["plane", "harvest", "sep"])
    )
    _p95m = (
        alt.Chart(_p95)
        .mark_tick(color=MUTED, thickness=2, size=22)
        .encode(
            x=_x,
            y=_y,
            yOffset=_yo,
            tooltip=[
                "harvest",
                "plane",
                alt.Tooltip("sep:Q", format=".2f", title="95% fall below"),
            ],
        )
    )
    _strip = (
        alt.layer(_nl, _p95m, _oa, _ob)
        .resolve_scale(color="independent")
        .properties(
            width=860,
            height=300,
            title=alt.Title(
                "Does a plane fitted to the neighborhood separate neighbors best?",
                subtitle=[
                    "Each row has two strips: upper August, lower December. Grey ticks: the same plane for 200 random query notes;",
                    "light tick: 95% of them fall left of it. Filled dot: the record's query; hollow diamond: document A from the picker.",
                ],
            ),
        )
    )
    _ks = []
    for _tag, _X, _h in (("then", XT, _names[0]), ("now", XN, _names[-1])):
        for _q, _who in (
            (_qa[_tag], "document A"),
            (
                p15.PAIR[0]
                if _tag == "then"
                else next(j for j, i in N2T.items() if i == p15.PAIR[0]),
                "interview video",
            ),
        ):
            _ks += [{**r, "harvest": _h, "query": _who} for r in p15.k_sweep(_X, _q)]
    _ksdf = pd.DataFrame(_ks)
    _kline = (
        alt.Chart(_ksdf)
        .mark_line(point=True, strokeWidth=2)
        .encode(
            x=alt.X(
                "k:Q",
                scale=alt.Scale(type="log", domain=[5, 110], nice=False),
                title="neighborhood size k (the record fixed 24)",
            ),
            y=alt.Y(
                "sep:Q",
                title="separation, neighbors over the rest (x)",
                scale=alt.Scale(zero=False),
            ),
            color=alt.Color(
                "harvest:N",
                scale=alt.Scale(domain=_names, range=[TEXT, GOLD]),
                legend=alt.Legend(title="harvest", orient="right"),
            ),
            strokeDash=alt.StrokeDash(
                "query:N",
                legend=None,
                scale=alt.Scale(domain=["document A", "interview video"], range=[[1, 0], [5, 3]]),
            ),
            tooltip=["harvest", "query", "k", alt.Tooltip("sep:Q", format=".2f")],
        )
    )
    _k24 = (
        alt.Chart(pd.DataFrame({"k": [24]})).mark_rule(color=DIM, strokeDash=[3, 3]).encode(x="k:Q")
    )
    _k24t = (
        alt.Chart(pd.DataFrame({"k": [24], "t": ["k = 24, the record's choice"]}))
        .mark_text(color=MUTED, font="serif", fontSize=12, align="left", dx=5, baseline="top", y=4)
        .encode(x="k:Q", text="t:N")
    )
    _sweep = (_k24 + _k24t + _kline).properties(
        width=700,
        height=300,
        title=alt.Title(
            "Does the fitted plane's edge depend on the record's k = 24?",
            subtitle=[
                "Separation of the fitted plane as the neighborhood grows. White: August; gold: December.",
                "Solid: document A as the query; dashed: the record's query (the lines coincide when A is the interview video).",
            ],
        ),
    )
    mo.vstack(
        [
            mo.md("## Does choosing the plane still beat choosing the points?"),
            mo.md(
                "<span style='color:#9a968f'>Hollow diamonds follow document A from the picker above; filled dots are the record's query. "
                "Grey ticks: the same three planes built for 200 random query notes.</span>"
            ),
            style(_strip),
            style(_sweep),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
