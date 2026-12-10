# /// script
# [tool.marimo.opengraph]
# title = "25 · Shared and private"
# description = "Weakened: the shared space is real and topical, but the residual is not source-neutral."
# ///
"""E3 (section 25), re-asked: do the two lenses still agree on topic, and only on topic?

Reads stored vectors only: today's Qwen vectors and theme snapshots, harvested
once into ~/.ytk/replications/25-shared-private/, and the frozen section-18
SAE fingerprints. The claims and their nulls are computed by
scripts/replicate/25_shared_private.py and cached there.

    uv run --group figures marimo edit docs/assets/25-shared-private/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E3 · shared and private, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import importlib
    import json
    import sys
    from functools import cache
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from matplotlib.colors import to_hex
    from scipy.linalg import orthogonal_procrustes

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    sys.path.insert(0, str(REPO / "scripts" / "replicate"))
    e3r = importlib.import_module("25_shared_private")
    from plot_assets import BG, CYAN, DIM, GOLD, MUTED, RED, TEXT, saturated_magma

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.3, 0.45, 0.6, 0.75, 0.9, 0.98)]
    # 200 permutations x 25 dims x 3 widths are inlined as rows
    _ = alt.data_transformers.disable_max_rows()

    def house(ch):
        """The record's dark serif chart chrome; text no smaller than 11 px."""
        return (
            ch.properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor="#2e2e36",
                labelFont="serif",
                titleFont="serif",
                labelFontSize=12,
                titleFontSize=13,
            )
            .configure_title(
                color=TEXT,
                font="serif",
                fontSize=15,
                anchor="start",
                subtitleColor=MUTED,
                subtitleFont="serif",
                subtitleFontSize=12,
            )
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont="serif",
                titleFont="serif",
                labelFontSize=12,
                titleFontSize=12,
                fillColor=BG,
                labelLimit=320,
                titleLimit=420,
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
        cache,
        e3r,
        house,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Shared and private, then and now

    **The claim (E3, August 8).** Two lenses read the same notes: Qwen, the
    production encoder, which sorts by subject, and the gemma-2-2b SAE
    fingerprint, which sorts by voice. Regularized CCA finds what they agree
    on. Three clauses: *(1)* all 25 reported shared dimensions beat a
    pairing-permutation null; *(2)* the shared subspace is topic, not
    medium: theme explains far more of it than medium does; *(3)* so
    stripping it from Qwen buys nothing: the residual loses the themes
    (ARI below every random-direction control) without clustering any more
    source-neutrally. *There is no clean topic axis under the voice,
    because topic is what the two lenses agree on.*

    **Re-asked here on two inputs.** *Then* is the record's own universe:
    the 532 fingerprinted notes themed on 08-08, under that day's 17
    themes. *Now* is the same 532 notes under today's 20 themes (the
    October 27 snapshot). The SAE side cannot move: the fingerprints are
    the frozen August 2 batch, and recomputing them needs gemma-2-2b on the
    CUDA laptop. Until that run lands, *now* differs from *then* only in
    its theme labels and in whatever the Qwen vectors drifted since August.
    """)
    return


@app.cell
def _(e3r, json, mo):
    def _latest(prefix):
        fs = sorted(e3r.REPL.glob(f"{prefix}-*.json"))
        return json.loads(fs[-1].read_text()) if fs else None

    RECORD = json.loads(e3r.RECORD.read_text())
    ITEMS = _latest("items")
    CLAIMS, RESAMPLES = {}, {}
    for _u in ("then", "now"):
        _c = _latest(f"claim-{_u}")
        _stale = (
            _c is not None
            and _u == "now"
            and e3r.FP_NOW.exists()
            and _c["fp_source"] != "December batch"
        )
        if _c is None or _stale:
            with mo.status.spinner(f"re-asking the claim on {_u} (no cached claim)"):
                _c = e3r.claim(e3r.load(_u), n_perm=100)
        # re-judged by the current rule, so a cached verdict never outlives a fix to it
        CLAIMS[_u] = {**_c, **e3r.clauses_from(_c)}
        RESAMPLES[_u] = _latest(f"resample-{_u}") or []
    return CLAIMS, ITEMS, RECORD, RESAMPLES


@app.cell
def _(CLAIMS, ITEMS, RECORD, e3r, mo, pd):
    def _ctrl(c):
        last = c["payoff"]["sweep"]["25"]["control"]
        a = [x["ari_themes"] for x in last]
        p = [x["purity"] for x in last]
        return f"{min(a):.2f}-{max(a):.2f}", f"{min(p):.3f}-{max(p):.3f}"

    def _row(name, c):
        s = c["spectra"]["50"]
        last = c["payoff"]["sweep"]["25"]
        ca, cp = _ctrl(c)
        return {
            "input": name,
            "holds": "yes" if c["holds"] else "NO",
            "notes": c["n"],
            "themes": c["n_themes"],
            "dims over null (of 25)": s["n_survive"],
            "held-out r, dim 1 / 25": f"{s['heldout'][0]:.3f} / {s['heldout'][24]:.3f}",
            "excess eta² theme / medium": f"{c['excess_theme']:.3f} / {c['excess_medium']:.3f}",
            "Qwen-private ARI vs themes (25 out)": f"{last['ari_themes']:.3f}",
            "random control ARI": ca,
            "Qwen-private purity": f"{last['purity']:.3f}",
            "control purity": cp,
            "clauses": _clauses(c["clauses"]),
        }

    def _clauses(cl):
        bad = [k.replace("_", " ") for k, v in cl.items() if not v]
        return f"{len(cl) - len(bad)} of {len(cl)}" + (f"; fails: {', '.join(bad)}" if bad else "")

    _r = RECORD
    _pay = _r["payoff"]
    _rc = [x["ari_themes"] for x in _pay["m_sweep"]["25"]["random_control"]]
    _rp = [x["purity"] for x in _pay["m_sweep"]["25"]["random_control"]]
    # the record's own numbers, judged by the same rule as the reruns
    _rj = e3r.clauses_from(
        {
            "spectra": {"50": {"n_survive": _r["sweep"]["50"]["n_survive"]}},
            "excess_theme": _r["e2_prediction"]["mean_excess_eta2_theme"],
            "excess_medium": _r["e2_prediction"]["mean_excess_eta2_medium"],
            "payoff": {
                "sweep": {
                    "25": {
                        **_pay["qwen_private"],
                        "control": _pay["m_sweep"]["25"]["random_control"],
                    }
                }
            },
        }
    )
    _rows = [
        {
            "input": "Aug 8 · the record (README)",
            "holds": "yes" if _rj["holds"] else "NO",
            "notes": _r["n_notes"],
            "themes": 17,
            "dims over null (of 25)": _r["sweep"]["50"]["n_survive"],
            "held-out r, dim 1 / 25": f"{_r['sweep']['50']['heldout'][0]:.3f} / {_r['sweep']['50']['heldout'][24]:.3f}",
            "excess eta² theme / medium": f"{_r['e2_prediction']['mean_excess_eta2_theme']:.3f} / {_r['e2_prediction']['mean_excess_eta2_medium']:.3f}",
            "Qwen-private ARI vs themes (25 out)": f"{_pay['qwen_private']['ari_themes']:.3f}",
            "random control ARI": f"{min(_rc):.2f}-{max(_rc):.2f}",
            "Qwen-private purity": f"{_pay['qwen_private']['purity']:.3f}",
            "control purity": f"{min(_rp):.3f}-{max(_rp):.3f}",
            "clauses": _clauses(_rj["clauses"]),
        },
        _row("Dec · the record's notes, Aug 8 themes", CLAIMS["then"]),
        _row("Dec · same notes, Oct 27 themes", CLAIMS["now"]),
    ]
    _n_now = sum(1 for it in ITEMS["items"] if it["theme_now"])
    _n_fp = sum(1 for it in ITEMS["items"] if it["theme_now"] and it["fp_row"] is not None)
    _unch = CLAIMS["then"]["n_text_unchanged"]
    mo.vstack(
        [
            mo.md("## The verdict on each input"),
            mo.ui.table(
                pd.DataFrame(_rows).astype(str).set_index("input").T.reset_index(names="quantity"),
                selection=None,
                show_column_summaries=False,
                show_data_types=False,
                pagination=False,
            ),
            mo.md(
                "<span style='color:#9a968f'>Clauses: <i>real</i> (25 of 25 dims over the null), <i>topical</i> "
                "(theme at least 2x medium), <i>themes lost</i> (residual ARI below every random-removal "
                "control), <i>not more neutral</i> (residual source purity not below every control). The last "
                "one fails on all three readings, the record's own numbers included: see clause 3.</span>"
            ),
            mo.md(
                f"<span style='color:#9a968f'>{_unch} of {CLAIMS['then']['n']} notes still carry the exact text "
                f"that was fingerprinted. Today {_n_now} notes are themed and only {_n_fp} of them have a "
                f"fingerprint; the other {_n_now - _n_fp} wait on the December batch. Fingerprints used for "
                f"*now*: {CLAIMS['now']['fp_source']}.</span>"
            ),
        ]
    )
    return


@app.cell
def _(mo):
    d_pick = mo.ui.dropdown(
        options={"30": 30, "50 (primary)": 50, "100": 100},
        value="50 (primary)",
        label="PCA width",
    )
    return (d_pick,)


@app.cell
def _(CLAIMS, mo):
    def _label(j):
        _f = CLAIMS["then"]["loadings"][j][0]
        _n = (_f["name"] or f"feature {_f['index']}").rstrip("*")
        if len(_n) > 56:
            _n = _n[:56].rsplit(" ", 1)[0] + "…"
        return f"shared {j + 1} · {_n}"

    _opts = {_label(j): j for j in range(25)}
    _keys = list(_opts)
    x_pick = mo.ui.dropdown(_opts, value=_keys[0], label="across")
    y_pick = mo.ui.dropdown(_opts, value=_keys[4], label="up")
    return x_pick, y_pick


@app.cell
def _(cache, e3r, np, orthogonal_procrustes):
    @cache
    def universe(u):
        return e3r.load(u)

    @cache
    def sky(d):
        """Shared scores of every note, then and now; now rotated onto then over
        the notes both hold (reflection allowed: a refit may flip an axis)."""
        T, N = universe("then"), universe("now")
        st, sn = e3r.shared_scores(T, d), e3r.shared_scores(N, d)
        ti = {k: i for i, k in enumerate(T["ids"])}
        pairs = [(ti[k], j) for j, k in enumerate(N["ids"]) if k in ti]
        a = st[[i for i, _ in pairs]]
        b = sn[[j for _, j in pairs]]
        r, _ = orthogonal_procrustes(b, a)
        return T, N, st, sn @ r, float(np.median(np.linalg.norm(b @ r - a, axis=1)))

    return (sky,)


@app.cell
def _(HUB, d_pick, np, pd, sky, x_pick, y_pick):
    T, N, ST, SN, SKY_SHIFT = sky(d_pick.value)
    _xj, _yj = x_pick.value, y_pick.value
    _ni = {k: j for j, k in enumerate(N["ids"])}
    _rows = []
    for _i, _it in enumerate(T["items"]):
        _j = _ni.get(_it["id"])
        _b = SN[_j] if _j is not None else ST[_i]
        _rows.append(
            {
                "ax": float(ST[_i, _xj]),
                "ay": float(ST[_i, _yj]),
                "bx": float(_b[_xj]),
                "by": float(_b[_yj]),
                "title": _it["title"],
                "source": _it["medium"],
                "lens": "Instagram" if _it["src"] == "instagram" else "YouTube and web",
                "date": _it["date"],
                "theme then": _it["theme_then"] or "",
                "theme now": _it["theme_now"] or "",
                "length (chars)": int(np.expm1(_it["loglen"])),
                "loglen": _it["loglen"],
                "image": HUB + _it["thumb"] if _it.get("thumb") else None,
            }
        )
    SKYDF = pd.DataFrame(_rows)

    def _centroids(col, xs, ys, when):
        g = SKYDF.assign(_x=xs, _y=ys).groupby(col)
        return pd.DataFrame(
            {
                "theme": [k for k, _ in g],
                "cx": g["_x"].mean().values,
                "cy": g["_y"].mean().values,
                "n": g.size().values,
                "when": when,
            }
        )

    def _repel(c, xs, ys):
        """Push overlapping labels apart vertically; 1100 x 720 px is the chart's plot area."""
        sx = 1100 / max(xs.max() - xs.min(), 1e-9)
        sy = 720 / max(ys.max() - ys.min(), 1e-9)
        c = c.reset_index(drop=True).copy()
        c["short"] = [t if len(t) <= 30 else t[:29] + "…" for t in c.theme]
        px, py = c.cx.to_numpy() * sx, c.cy.to_numpy() * sy
        w = np.array([len(t) * 6.6 + 6 for t in c.short])
        ly = py.copy()
        for _ in range(300):
            moved = False
            for a in range(len(c)):
                for b in range(a + 1, len(c)):
                    if abs(px[a] - px[b]) < (w[a] + w[b]) / 2 and abs(ly[a] - ly[b]) < 16:
                        d = (16 - abs(ly[a] - ly[b])) / 2 + 0.5
                        sgn = 1 if ly[a] >= ly[b] else -1
                        ly[a] += sgn * d
                        ly[b] -= sgn * d
                        moved = True
            if not moved:
                break
        c["lx"], c["ly"] = c.cx, ly / sy
        return c

    _allx = np.concatenate([SKYDF.ax, SKYDF.bx])
    _ally = np.concatenate([SKYDF.ay, SKYDF.by])
    _parts = []
    for _col, _xs, _ys, _when in (
        ("theme then", SKYDF.ax, SKYDF.ay, "then"),
        ("theme now", SKYDF.bx, SKYDF.by, "now"),
    ):
        _c = _centroids(_col, _xs, _ys, _when)
        _parts.append(_repel(_c[_c.theme != ""], _allx, _ally))
    CENT = pd.concat(_parts, ignore_index=True)
    return CENT, SKYDF, SKY_SHIFT


@app.cell
def _(BG, CENT, GOLD, RAMP, SKYDF, TEXT, alt, house, x_pick, y_pick):
    _tm = alt.param(
        name="tmix", value=0.0, bind=alt.binding_range(min=0, max=1, step=0.01, name="then → now ")
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False, nearest=True)
    _xt = x_pick.selected_key
    _yt = y_pick.selected_key
    _pts = (
        alt.Chart(SKYDF)
        .transform_calculate(
            x="(1 - tmix) * datum.ax + tmix * datum.bx", y="(1 - tmix) * datum.ay + tmix * datum.by"
        )
        .mark_point(filled=True, size=46, opacity=0.9, stroke=BG, strokeWidth=0.4)
        .encode(
            x=alt.X("x:Q", title=_xt, axis=alt.Axis(labelLimit=400)),
            y=alt.Y("y:Q", title=_yt, axis=alt.Axis(labelLimit=400)),
            color=alt.Color(
                "length (chars):Q",
                scale=alt.Scale(type="log", range=RAMP),
                legend=alt.Legend(
                    title="note length (characters)",
                    orient="bottom-left",
                    gradientLength=180,
                    format="~s",
                ),
            ),
            shape=alt.Shape(
                "lens:N",
                scale=alt.Scale(
                    domain=["YouTube and web", "Instagram"], range=["circle", "diamond"]
                ),
                legend=alt.Legend(
                    title=None,
                    orient="bottom-right",
                    symbolFillColor=TEXT,
                    symbolStrokeColor=TEXT,
                    symbolSize=70,
                ),
            ),
            size=alt.condition(_hover, alt.value(220), alt.value(46)),
            tooltip=[
                alt.Tooltip("title:N"),
                alt.Tooltip("source:N"),
                alt.Tooltip("date:N", title="saved"),
                alt.Tooltip("theme then:N"),
                alt.Tooltip("theme now:N"),
                alt.Tooltip("length (chars):Q", format=","),
                alt.Tooltip("image:N"),
            ],
        )
        .add_params(_hover)
    )
    _cent = alt.Chart(CENT).transform_calculate(a="datum.when == 'then' ? 1 - tmix : tmix")
    _halo = _cent.mark_text(
        font="serif", fontSize=12.5, fontWeight=500, stroke=BG, strokeWidth=4, strokeJoin="round"
    ).encode(x="lx:Q", y="ly:Q", text="short:N", opacity=alt.Opacity("a:Q", scale=None))
    _lead = _cent.mark_rule(strokeWidth=0.8).encode(
        x="cx:Q",
        y="cy:Q",
        x2="lx:Q",
        y2="ly:Q",
        color=alt.Color(
            "when:N", scale=alt.Scale(domain=["then", "now"], range=[TEXT, GOLD]), legend=None
        ),
        opacity=alt.Opacity("a:Q", scale=None),
    )
    _lab = _cent.mark_text(font="serif", fontSize=12.5, fontWeight=500).encode(
        x="lx:Q",
        y="ly:Q",
        text="short:N",
        color=alt.Color(
            "when:N",
            scale=alt.Scale(domain=["then", "now"], range=[TEXT, GOLD]),
            legend=alt.Legend(
                title="theme names, at each theme's center",
                orient="top-right",
                symbolType="circle",
                labelExpr="datum.label == 'then' ? 'Aug 8 themes (slider left)' : 'Oct 27 themes (slider right)'",
            ),
        ),
        opacity=alt.Opacity("a:Q", scale=None),
        tooltip=[alt.Tooltip("theme:N"), alt.Tooltip("n:Q", title="members"), "when:N"],
    )
    SKYCHART = house(
        alt.layer(_pts, _lead, _halo, _lab)
        .add_params(_tm)
        .properties(
            width=1100,
            height=720,
            title=alt.TitleParams(
                "Do the themes sit apart on the directions both lenses agree on?",
                subtitle=[
                    "dot: one note (diamond Instagram, circle YouTube and web), colored by length",
                    "name: a theme's center, joined by a thin line when pushed clear of a neighbor · slider below trades August's themes for October's",
                ],
            ),
        )
    )
    return (SKYCHART,)


@app.cell
def _(SKYCHART, SKY_SHIFT, d_pick, mo, x_pick, y_pick):
    mo.vstack(
        [
            mo.md("## The shared sky"),
            mo.md(
                "<span style='color:#9a968f'>Every point is a note, placed by its scores on two of the "
                "directions both lenses agree on (each axis is named by its strongest SAE feature; names "
                "are unprobed Neuronpedia guesses). Labels sit at each theme's center: drag "
                "*then → now* to trade August's 17 themes for October's 20. If topic is what the lenses "
                "share, the themes spread apart along these axes; color is length, which is how medium "
                "shows up (shared 5). "
                f"Notes moved a median {SKY_SHIFT:.3f} units between the then and now fits"
                f"{' (no move: the inputs are identical until December fingerprints land)' if SKY_SHIFT < 1e-6 else ''}. "
                "Hover any note for its cover.</span>"
            ),
            mo.hstack([d_pick, x_pick, y_pick], justify="start", gap=2),
            mo.ui.altair_chart(SKYCHART, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(
    CLAIMS,
    CYAN,
    GOLD,
    MUTED,
    RECORD,
    RESAMPLES,
    TEXT,
    alt,
    d_pick,
    house,
    mo,
    np,
    pd,
):
    _d = str(d_pick.value)
    _inputs = ["Aug 8 · the record", "Dec · Aug 8 themes", "Dec · Oct 27 themes"]
    # the three readings sit side by side inside each dimension's column
    _off = dict(zip(_inputs, (-0.24, 0.0, 0.24)))
    _permarr = np.asarray(CLAIMS["then"]["spectra"][_d]["perm"])
    _perm = [{"pos": j + 1, "r": float(r)} for _p in _permarr for j, r in enumerate(_p)]
    _p95 = pd.DataFrame(
        {"pos": np.arange(1, _permarr.shape[1] + 1), "p95": np.percentile(_permarr, 95, axis=0)}
    )
    _p95["dim"] = _p95.pos
    _res = []
    if _d == "50":
        for _u, _name in (("then", _inputs[1]), ("now", _inputs[2])):
            for _s0 in RESAMPLES[_u]:
                _res += [{"pos": j + 1 + _off[_name], "r": r} for j, r in enumerate(_s0["heldout"])]
    _obs = []
    for _u, _name in (("then", _inputs[1]), ("now", _inputs[2])):
        _obs += [
            {"dim": j + 1, "pos": j + 1 + _off[_name], "r": r, "input": _name}
            for j, r in enumerate(CLAIMS[_u]["spectra"][_d]["heldout"])
        ]
    _obs += [
        {"dim": j + 1, "pos": j + 1 + _off[_inputs[0]], "r": r, "input": _inputs[0]}
        for j, r in enumerate(RECORD["sweep"][_d]["heldout"])
    ]
    _strat = pd.DataFrame(
        [{"pos": j + 1, "r": r} for j, r in enumerate(CLAIMS["then"]["strat_mean"])]
    )
    _cs = alt.Scale(domain=_inputs, range=[TEXT, CYAN, GOLD])
    _x = alt.X(
        "pos:Q",
        title="shared dimension (strongest first)",
        scale=alt.Scale(domain=[0.4, 25.6], nice=False),
        axis=alt.Axis(values=list(range(1, 26)), format="d", grid=False),
    )
    _y = alt.Y(
        "r:Q",
        title="held-out correlation between the two lenses",
        scale=alt.Scale(domain=[-0.3, 1]),
    )
    # each shuffled pairing is one faint tick; 200 of them build the grey band
    _nullm = (
        alt.Chart(pd.DataFrame(_perm))
        .mark_tick(color=MUTED, opacity=0.07, thickness=1.5, size=34, orient="horizontal")
        .encode(x=_x, y=_y)
    )
    _p95m = (
        alt.Chart(_p95)
        .mark_tick(color=TEXT, thickness=2, size=36, orient="horizontal")
        .encode(
            x=_x,
            y=alt.Y("p95:Q"),
            tooltip=[
                alt.Tooltip("dim:Q", title="shared dim"),
                alt.Tooltip("p95:Q", format=".3f", title="95% of shuffles below"),
            ],
        )
    )
    _resm = (
        alt.Chart(pd.DataFrame(_res) if _res else pd.DataFrame({"pos": [], "r": []}))
        .mark_tick(color=MUTED, opacity=0.25, thickness=1.2, size=9, orient="horizontal")
        .encode(x=_x, y=_y)
    )
    _strm = (
        alt.Chart(_strat)
        .mark_line(strokeDash=[4, 3], color=MUTED, strokeWidth=1.4)
        .encode(x=_x, y=_y)
    )
    _o = alt.Chart(pd.DataFrame(_obs)).encode(
        x=_x,
        y=_y,
        color=alt.Color(
            "input:N",
            scale=_cs,
            legend=alt.Legend(orient="top-right", title="the real fit, three readings"),
        ),
        tooltip=[
            "input",
            alt.Tooltip("dim:Q", title="shared dim"),
            alt.Tooltip("r:Q", format=".3f", title="held-out r"),
        ],
    )
    _ol = _o.mark_line(strokeWidth=1, opacity=0.5)
    _od = _o.mark_circle(size=46, opacity=1)
    _notes = pd.DataFrame(
        [
            {
                "pos": 1.5,
                "r": float(_strat.r.iloc[0]) - 0.02,
                "t": "← medium kept, notes shuffled (dashed)",
            },
            {"pos": 13, "r": -0.24, "t": "grey band: 200 fits with the note pairing shuffled"},
        ]
    )
    _nt = (
        alt.Chart(_notes)
        .mark_text(align="left", font="serif", fontSize=12, color=MUTED)
        .encode(x=_x, y=_y, text="t:N")
    )
    _ch = house(
        alt.layer(_nullm, _resm, _strm, _p95m, _ol, _od, _nt).properties(
            width=1100,
            height=420,
            title=alt.TitleParams(
                "Is each shared dimension stronger than chance?",
                subtitle=[
                    "grey band: fits with the note pairing shuffled · white tick: 95% of them fall below it",
                    "dots: the real fit (record, December on August themes, December on October themes, left to right)"
                    + (" · faint ticks around the dots: 90% resamples" if _res else ""),
                ],
            ),
        )
    )
    _s = CLAIMS["now"]["spectra"][_d]
    mo.vstack(
        [
            mo.md("## Clause 1: is the shared subspace real?"),
            mo.md(
                f"<span style='color:#9a968f'>At width {_d}, {_s['n_survive']} of 25 dimensions clear their "
                f"permutation null's 95th percentile; the best any shuffled pairing ever reached is "
                f"{max(_s['perm_max']):.3f}. The dashed grey line is the within-medium shuffle: it stays high "
                f"only on its first dimension. That is the medium axis (dimension 5 of the real fit): the shuffle refits and ranks its own dimensions, and with note identity gone the medium is the only shared signal left, so it comes first. The two December readings coincide: the spectrum never reads the theme labels, and the labels are all that changed.{' Resample ticks are drawn at width 50, where they were run.' if _d != '50' else ''}</span>"
            ),
            d_pick,
            _ch,
        ]
    )
    return


@app.cell
def _(CLAIMS, CYAN, GOLD, MUTED, RED, TEXT, alt, house, mo, pd):
    _inputs = ["Dec · Aug 8 themes", "Dec · Oct 27 themes"]
    _rows = []
    for _u, _name in zip(("then", "now"), _inputs):
        for _r, _l in zip(CLAIMS[_u]["dims"], CLAIMS[_u]["loadings"]):
            _rows.append(
                {
                    **_r,
                    "input": _name,
                    "features": " · ".join((f["name"] or str(f["index"]))[:40] for f in _l),
                }
            )
    _df = pd.DataFrame(_rows)
    _top = float(max(_df.theme.max(), _df.medium.max())) * 1.08
    _cs = alt.Scale(domain=_inputs, range=[CYAN, GOLD])
    _sc = alt.Scale(domain=[-0.02, _top], nice=False)
    _guides = pd.DataFrame(
        [
            {"x": 0, "y": 0, "g": "equal"},
            {"x": _top, "y": _top, "g": "equal"},
            {"x": 0, "y": 0, "g": "half"},
            {"x": _top, "y": _top / 2, "g": "half"},
        ]
    )
    _diag = alt.layer(
        *[
            alt.Chart(_guides[_guides.g == g])
            .mark_line(strokeDash=[5, 4], strokeWidth=1, color=col)
            .encode(x=alt.X("x:Q", scale=_sc), y=alt.Y("y:Q", scale=_sc))
            for g, col in (("equal", RED), ("half", MUTED))
        ]
    )
    _gl = (
        alt.Chart(
            pd.DataFrame(
                [
                    {"x": _top * 0.62, "y": _top * 0.62, "t": "theme = medium"},
                    {"x": _top * 0.80, "y": _top * 0.40, "t": "theme = 2 × medium"},
                ]
            )
        )
        .mark_text(align="left", dx=8, dy=10, font="serif", fontSize=12, color=MUTED)
        .encode(x="x:Q", y="y:Q", text="t:N")
    )
    _pairs = (
        alt.Chart(_df)
        .mark_line(color="#6a6a74", strokeWidth=1)
        .encode(x="theme:Q", y="medium:Q", detail="dim:O")
    )
    _pts = (
        alt.Chart(_df)
        .mark_circle(size=110, opacity=0.95)
        .encode(
            x=alt.X(
                "theme:Q",
                title="share of the dimension explained by theme (excess eta²)",
                scale=_sc,
            ),
            y=alt.Y("medium:Q", title="share explained by medium (excess eta²)", scale=_sc),
            color=alt.Color(
                "input:N",
                scale=_cs,
                legend=alt.Legend(orient="top-left", title="one dot per dimension, theme labels"),
            ),
            tooltip=[
                "input",
                alt.Tooltip("dim:O", title="shared dim"),
                alt.Tooltip("theme:Q", format=".3f"),
                alt.Tooltip("medium:Q", format=".3f"),
                alt.Tooltip("loglen_r:Q", title="r with log length", format=".2f"),
                alt.Tooltip("features:N", title="top SAE features (* auto-named)"),
            ],
        )
    )
    _means = pd.DataFrame(
        [
            {
                "input": _name,
                "theme": CLAIMS[_u]["excess_theme"],
                "medium": CLAIMS[_u]["excess_medium"],
            }
            for _u, _name in zip(("then", "now"), _inputs)
        ]
    )
    _mean = (
        alt.Chart(_means)
        .mark_point(shape="cross", size=260, strokeWidth=2.5, filled=False, opacity=1)
        .encode(
            x="theme:Q",
            y="medium:Q",
            color=alt.Color("input:N", scale=_cs, legend=None),
            tooltip=[
                "input",
                alt.Tooltip("theme:Q", format=".3f", title="mean theme"),
                alt.Tooltip("medium:Q", format=".3f", title="mean medium"),
            ],
        )
    )
    # numbers only where the dots stand clear of the crowd near the origin
    _txt = (
        alt.Chart(_df[(_df.input == _inputs[1]) & ((_df.theme > 0.45) | (_df.medium > 0.1))])
        .mark_text(dx=10, dy=-8, font="serif", fontSize=12, color=TEXT)
        .encode(x="theme:Q", y="medium:Q", text=alt.Text("dim:O"))
    )
    _ch = house(
        alt.layer(_diag, _gl, _pairs, _pts, _mean, _txt).properties(
            width=600,
            height=560,
            title=alt.TitleParams(
                "Does theme explain the shared dimensions more than medium does?",
                subtitle=[
                    "dot: one shared dimension, read with each theme set (a grey line joins the two)",
                    "below the red line theme wins · cross: the mean, which must sit below the grey 2× line",
                ],
            ),
        )
    )
    _t, _n = CLAIMS["then"], CLAIMS["now"]
    mo.vstack(
        [
            mo.md("## Clause 2: topic, or medium?"),
            mo.md(
                f"<span style='color:#9a968f'>Each dot is one of the 25 shared directions; a thin line joins its "
                f"two readings; numbered dots are the ones standing clear of the crowd. Below the red line, theme explains it better than medium. Under August's themes "
                f"the mean is {_t['excess_theme']:.3f} theme against {_t['excess_medium']:.3f} medium "
                f"({_t['excess_theme'] / max(_t['excess_medium'], 1e-9):.1f}x); under October's, "
                f"{_n['excess_theme']:.3f} against {_n['excess_medium']:.3f} "
                f"({_n['excess_theme'] / max(_n['excess_medium'], 1e-9):.1f}x). Medium does not change between them: "
                f"only the theme labels did. Hover a dot for the SAE features that load on it.</span>"
            ),
            _ch,
        ]
    )
    return


@app.cell
def _(CLAIMS, CYAN, GOLD, MUTED, RECORD, TEXT, alt, house, mo, pd):
    _inputs = ["Aug 8 · the record", "Dec · Aug 8 themes", "Dec · Oct 27 themes"]
    _off = dict(zip(_inputs, (-0.25, 0.0, 0.25)))
    _ms = [1, 2, 5, 10, 25]
    _obs, _ctrl = [], []

    def _add(name, m, v, ctrl):
        pos = _ms.index(m) + _off[name]
        _obs.append(
            {
                "m": m,
                "pos": pos,
                "input": name,
                "ARI vs themes": v["ari_themes"],
                "source purity": v["purity"],
            }
        )
        _ctrl.extend(
            {
                "m": m,
                "pos": pos,
                "input": name,
                "ARI vs themes": c["ari_themes"],
                "source purity": c["purity"],
            }
            for c in ctrl
        )

    for _m, _v in RECORD["payoff"]["m_sweep"].items():
        _add(_inputs[0], int(_m), _v["qwen_private"], _v["random_control"])
    for _u, _name in (("then", _inputs[1]), ("now", _inputs[2])):
        for _m, _v in CLAIMS[_u]["payoff"]["sweep"].items():
            _add(_name, int(_m), _v, _v["control"])
    _O, _C = pd.DataFrame(_obs), pd.DataFrame(_ctrl)
    _cs = alt.Scale(domain=_inputs, range=[TEXT, CYAN, GOLD])
    _x = alt.X(
        "pos:Q",
        title="shared directions removed from Qwen",
        scale=alt.Scale(domain=[-0.5, 5.9], nice=False),
        axis=alt.Axis(
            values=list(range(5)),
            labelExpr=f"{_ms}[datum.value]",
            grid=False,
        ),
    )

    def _panel(q, title, subtitle, refs):
        y = alt.Y(f"{q}:Q", title=q, scale=alt.Scale(zero=False))
        c = (
            alt.Chart(_C)
            .mark_tick(color=MUTED, thickness=1.5, size=22, opacity=0.45, orient="horizontal")
            .encode(
                x=_x,
                y=y,
                tooltip=[
                    alt.Tooltip("input:N", title="random removal for"),
                    alt.Tooltip("m:Q", title="directions removed"),
                    alt.Tooltip(f"{q}:Q", format=".3f"),
                ],
            )
        )
        lo = (
            alt.Chart(_C)
            .mark_tick(color=TEXT, thickness=2, size=26, orient="horizontal")
            .encode(
                x=alt.X("pos:Q"),
                y=alt.Y(f"min({q}):Q"),
                detail="pos:Q",
                tooltip=[
                    alt.Tooltip("input:N"),
                    alt.Tooltip(f"min({q}):Q", format=".3f", title="lowest random removal"),
                ],
            )
        )
        o = alt.Chart(_O).encode(
            x=_x,
            y=f"{q}:Q",
            color=alt.Color(
                "input:N",
                scale=_cs,
                legend=alt.Legend(
                    orient="bottom",
                    title="residual after removing shared directions",
                    direction="horizontal",
                ),
            ),
            tooltip=[
                "input",
                alt.Tooltip("m:Q", title="directions removed"),
                alt.Tooltip(f"{q}:Q", format=".3f"),
            ],
        )
        lay = [c, lo, o.mark_line(strokeWidth=1.5, opacity=0.6), o.mark_circle(size=80, opacity=1)]
        if refs:
            rdf = pd.DataFrame(refs)
            lay.append(
                alt.Chart(rdf)
                .mark_rule(strokeDash=[3, 3], color=MUTED)
                .encode(y="v:Q", tooltip=["what", alt.Tooltip("v:Q", format=".3f")])
            )
            lay.append(
                alt.Chart(rdf.assign(pos=4.5))
                .mark_text(align="left", dy=-8, font="serif", fontSize=12, color=MUTED)
                .encode(x=_x, y="v:Q", text="what:N")
            )
        return alt.layer(*lay).properties(
            width=520,
            height=360,
            title=alt.TitleParams(title, subtitle=subtitle),
        )

    _ref = CLAIMS["then"]["payoff"]["ref"]
    _p25 = {u: CLAIMS[u]["payoff"]["sweep"]["25"]["purity"] for u in ("then", "now")}
    _prec = RECORD["payoff"]["qwen_private"]["purity"]
    _cmin = min(
        c["purity"] for u in ("then", "now") for c in CLAIMS[u]["payoff"]["sweep"]["25"]["control"]
    )
    _maj = _ref["purity_majority"]
    _ch = house(
        alt.hconcat(
            _panel(
                "ARI vs themes",
                "Does removing shared directions erase the themes?",
                [
                    "grey ticks: random directions removed instead · white tick: the lowest of them",
                    "dot below its white tick: themes lost beyond any random removal",
                ],
                [],
            ),
            _panel(
                "source purity",
                "Does the residual cluster more source-neutrally?",
                [
                    "lower is more neutral · ticks as on the left · dashed: plain Qwen re-cluster,",
                    "and the majority share that clusters with no source signal would show",
                ],
                [
                    {"what": "plain re-cluster", "v": _ref["purity_recluster"]},
                    {"what": "majority share", "v": _ref["purity_majority"]},
                ],
            ),
            spacing=60,
        )
    )
    mo.vstack(
        [
            mo.md("## Clause 3: does the private residual buy anything?"),
            mo.md(
                f"<span style='color:#9a968f'>Grey ticks: the same number of random directions removed "
                f"({len(CLAIMS['then']['payoff']['sweep']['25']['control'])} seeds per step for each December input, "
                f"{len(RECORD['payoff']['m_sweep']['25']['random_control'])} in the record; this is "
                "the null). Removing shared directions destroys the themes; removing random ones does not. "
                f"Source purity is where the record and this rerun disagree with the record's prose: with 25 "
                f"directions out, the residual's purity ({_p25['then']:.3f} then, {_p25['now']:.3f} now; the "
                f"record's own {_prec:.3f}) sits <b>below every</b> random-removal control "
                f"({_cmin:.3f} and up), close to the {_maj:.3f} majority share that clusters with no source "
                "signal would show. So the residual is more source-neutral than random removal, not "
                '"no more" as the claim reads; it gets there by carrying almost no topic (ARI near zero), '
                "which is why it is still no use as a product. The two December purity lines coincide: purity "
                "never reads the theme labels.</span>"
            ),
            _ch,
        ]
    )
    return


@app.cell
def _(
    CLAIMS,
    CYAN,
    GOLD,
    MUTED,
    RECORD,
    RESAMPLES,
    TEXT,
    alt,
    house,
    mo,
    pd,
):
    _q = {
        "held-out r, dim 1": lambda s: s["heldout"][0],
        "held-out r, dim 25": lambda s: s["heldout"][24],
        "excess eta² theme": lambda s: s["excess_theme"],
        "excess eta² medium": lambda s: s["excess_medium"],
        "Qwen-private ARI (25 out)": lambda s: s["ari_private_25"],
        "Qwen-private purity (25 out)": lambda s: s["purity_private_25"],
    }

    def _claimq(c):
        return {
            "held-out r, dim 1": c["spectra"]["50"]["heldout"][0],
            "held-out r, dim 25": c["spectra"]["50"]["heldout"][24],
            "excess eta² theme": c["excess_theme"],
            "excess eta² medium": c["excess_medium"],
            "Qwen-private ARI (25 out)": c["payoff"]["sweep"]["25"]["ari_themes"],
            "Qwen-private purity (25 out)": c["payoff"]["sweep"]["25"]["purity"],
        }

    _rec = {
        "held-out r, dim 1": RECORD["sweep"]["50"]["heldout"][0],
        "held-out r, dim 25": RECORD["sweep"]["50"]["heldout"][24],
        "excess eta² theme": RECORD["e2_prediction"]["mean_excess_eta2_theme"],
        "excess eta² medium": RECORD["e2_prediction"]["mean_excess_eta2_medium"],
        "Qwen-private ARI (25 out)": RECORD["payoff"]["qwen_private"]["ari_themes"],
        "Qwen-private purity (25 out)": RECORD["payoff"]["qwen_private"]["purity"],
    }
    _rows = []
    for _u, _name in (("then", "resample · Aug 8 themes"), ("now", "resample · Oct 27 themes")):
        for _s in RESAMPLES[_u]:
            _rows += [{"what": k, "v": f(_s), "kind": _name} for k, f in _q.items()]
    for _k, _v in _rec.items():
        _rows.append({"what": _k, "v": _v, "kind": "Aug 8 · the record"})
    for _u, _name in (("then", "Dec · Aug 8 themes"), ("now", "Dec · Oct 27 themes")):
        for _k, _v in _claimq(CLAIMS[_u]).items():
            _rows.append({"what": _k, "v": _v, "kind": _name})
    _df = pd.DataFrame(_rows)
    _kinds = [
        "resample · Aug 8 themes",
        "Aug 8 · the record",
        "Dec · Aug 8 themes",
        "resample · Oct 27 themes",
        "Dec · Oct 27 themes",
    ]
    _cs = alt.Scale(domain=_kinds, range=[MUTED, TEXT, CYAN, MUTED, GOLD])
    _plain = {
        "held-out r, dim 1": "lens agreement, strongest dimension",
        "held-out r, dim 25": "lens agreement, 25th dimension",
        "excess eta² theme": "share explained by theme",
        "excess eta² medium": "share explained by medium",
        "Qwen-private ARI (25 out)": "theme agreement after 25 removed (ARI)",
        "Qwen-private purity (25 out)": "source purity after 25 removed",
    }

    def _one(w):
        return (
            alt.Chart(_df[_df.what == w])
            .transform_calculate(
                rs="indexof(datum.kind, 'resample') == 0",
            )
            .transform_calculate(jitter="datum.rs ? (random() - 0.5) * 16 : 0")
            .mark_circle()
            .encode(
                x=alt.X(
                    "v:Q",
                    title=_plain[w],
                    scale=alt.Scale(zero=False),
                    axis=alt.Axis(tickCount=5, labelOverlap=True),
                ),
                y=alt.Y(
                    "kind:N",
                    sort=_kinds,
                    title=None,
                    scale=alt.Scale(type="point", padding=0.5),
                    axis=alt.Axis(labelLimit=200, labelPadding=6),
                ),
                yOffset=alt.YOffset("jitter:Q", scale=None),
                size=alt.condition("datum.rs", alt.value(36), alt.value(150)),
                opacity=alt.condition("datum.rs", alt.value(0.35), alt.value(1)),
                color=alt.Color("kind:N", scale=_cs, legend=None),
                tooltip=["kind", alt.Tooltip("v:Q", format=".3f")],
            )
            .properties(width=250, height=180)
        )

    _ks = list(_q)
    _ch = house(
        alt.vconcat(
            alt.hconcat(*[_one(k) for k in _ks[:3]], spacing=24),
            alt.hconcat(*[_one(k) for k in _ks[3:]], spacing=24),
            spacing=30,
        ).properties(
            title=alt.TitleParams(
                "Is the change from August to now bigger than resampling noise?",
                subtitle=[
                    "grey cloud: the same claim on 90% subsamples of each input · big dot: the full input",
                    "a change counts only where a colored dot leaves the other input's grey cloud",
                ],
            )
        )
    )
    _n = len(RESAMPLES["then"])
    mo.vstack(
        [
            mo.md("## Is the drift bigger than a resample?"),
            mo.md(
                f"<span style='color:#9a968f'>Grey: the same claim on {_n} random 90% subsamples of each input "
                "with fresh fold seeds (the null). A then-to-now difference counts only where the colored marks "
                "leave each other's grey cloud.</span>"
                if _n
                else "_No resample null yet: run `scripts/replicate/25_shared_private.py nulls then` and `nulls now`._"
            ),
            _ch,
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## What would move the SAE side

    The *now* column cannot change its geometry until today's notes are
    fingerprinted. On the CUDA laptop (gemma-2-2b in bf16 fits the 8 GB
    card), after copying `scripts/` and
    `~/.ytk/replications/25-shared-private/texts-*.json` across:

    ```
    uv run --with sae-lens --with torch python scripts/replicate/25_shared_private.py fingerprint cuda
    ```

    It writes `fingerprints-now.npz` and `manifest-now.json`. Copy both into
    `~/.ytk/replications/25-shared-private/` on the Mac and this notebook
    re-asks *now* on every themed note it can fingerprint, December text,
    December fingerprints, October themes.
    """)
    return


if __name__ == "__main__":
    app.run()
