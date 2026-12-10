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
        return f"shared {j + 1} · {_n[:48]}"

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

    CENT = pd.concat(
        [
            _centroids("theme then", SKYDF.ax, SKYDF.ay, "then"),
            _centroids("theme now", SKYDF.bx, SKYDF.by, "now"),
        ]
    )
    CENT = CENT[CENT.theme != ""]
    return CENT, SKYDF, SKY_SHIFT


@app.cell
def _(BG, CENT, GOLD, MUTED, RAMP, SKYDF, TEXT, alt, x_pick, y_pick):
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
                "loglen:Q",
                scale=alt.Scale(range=RAMP),
                legend=alt.Legend(
                    title="note length (log chars)", orient="bottom-left", gradientLength=160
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
    _lab = (
        alt.Chart(CENT)
        .transform_calculate(
            a="datum.when == 'then' ? 1 - tmix : tmix",
            short="length(datum.theme) > 30 ? substring(datum.theme, 0, 29) + '…' : datum.theme",
        )
        .mark_text(font="serif", fontSize=12.5, fontWeight=500, dy=-2)
        .encode(
            x="cx:Q",
            y="cy:Q",
            text="short:N",
            color=alt.Color(
                "when:N",
                scale=alt.Scale(domain=["then", "now"], range=[TEXT, GOLD]),
                legend=alt.Legend(title="theme centroids", orient="top-right", symbolType="circle"),
            ),
            opacity=alt.Opacity("a:Q", scale=None),
            tooltip=[alt.Tooltip("theme:N"), alt.Tooltip("n:Q", title="members"), "when:N"],
        )
    )
    SKYCHART = (
        alt.layer(_pts, _lab)
        .add_params(_tm)
        .properties(width=1100, height=720, background=BG)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#16161b",
            domainColor="#2e2e36",
            labelFont="serif",
            titleFont="serif",
            titleFontSize=13,
        )
        .configure_legend(
            labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif", fillColor=BG
        )
        .configure_view(stroke=None)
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
    BG,
    CLAIMS,
    CYAN,
    DIM,
    GOLD,
    MUTED,
    RECORD,
    RESAMPLES,
    TEXT,
    alt,
    d_pick,
    mo,
    pd,
):
    _d = str(d_pick.value)
    _perm = []
    for _p in CLAIMS["then"]["spectra"][_d]["perm"]:
        _perm += [{"dim": j + 1, "r": r} for j, r in enumerate(_p)]
    _res = []
    if _d == "50":
        for _u in ("then", "now"):
            for _s in RESAMPLES[_u]:
                _res += [{"dim": j + 1, "r": r} for j, r in enumerate(_s["heldout"])]
    _obs = []
    for _u, _name in (("then", "Dec · Aug 8 themes"), ("now", "Dec · Oct 27 themes")):
        _obs += [
            {"dim": j + 1, "r": r, "input": _name}
            for j, r in enumerate(CLAIMS[_u]["spectra"][_d]["heldout"])
        ]
    _obs += [
        {"dim": j + 1, "r": r, "input": "Aug 8 · the record"}
        for j, r in enumerate(RECORD["sweep"][_d]["heldout"])
    ]
    _strat = [{"dim": j + 1, "r": r} for j, r in enumerate(CLAIMS["then"]["strat_mean"])]
    _inputs = ["Aug 8 · the record", "Dec · Aug 8 themes", "Dec · Oct 27 themes"]
    _cs = alt.Scale(domain=_inputs, range=[TEXT, CYAN, GOLD])
    _x = alt.X("dim:O", title="canonical dimension", axis=alt.Axis(labelAngle=0))
    _y = alt.Y("r:Q", title="held-out canonical correlation", scale=alt.Scale(domain=[-0.3, 1]))
    _nullm = (
        alt.Chart(pd.DataFrame(_perm))
        .mark_tick(color=DIM, thickness=1.2, size=16, opacity=0.55)
        .encode(x=_x, y=_y)
    )
    _strm = (
        alt.Chart(pd.DataFrame(_strat).assign(what="within-medium shuffle (mean)"))
        .mark_line(strokeDash=[4, 3], color="#6a6a74", strokeWidth=1.4)
        .encode(x=_x, y=_y)
    )
    _resm = (
        alt.Chart(pd.DataFrame(_res) if _res else pd.DataFrame({"dim": [], "r": []}))
        .mark_tick(color="#6a6a74", thickness=1.5, size=10, opacity=0.6)
        .encode(x=_x, y=_y)
    )
    _o = (
        alt.Chart(pd.DataFrame(_obs))
        .mark_line(point=alt.OverlayMarkDef(size=36, filled=True), strokeWidth=1.8)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "input:N", scale=_cs, legend=alt.Legend(orient="bottom-left", title=None)
            ),
            strokeDash=alt.condition(
                alt.datum.input == "Aug 8 · the record", alt.value([2, 2]), alt.value([1, 0])
            ),
            tooltip=["input", "dim", alt.Tooltip("r:Q", format=".3f")],
        )
    )
    _key = pd.DataFrame(
        {
            "what": [
                "pairing shuffled (200 nulls)",
                "90% resamples (null)",
                "medium kept, notes shuffled",
            ],
            "x": [0, 0, 0],
        }
    )
    _keyc = (
        alt.Chart(_key)
        .mark_point(opacity=0)
        .encode(
            color=alt.Color(
                "what:N",
                scale=alt.Scale(domain=list(_key.what), range=[DIM, "#6a6a74", "#6a6a74"]),
                legend=alt.Legend(title="nulls", orient="top-right", symbolType="stroke"),
            )
        )
    )
    _ch = (
        alt.layer(_nullm, _resm, _strm, _o, _keyc)
        .resolve_scale(color="independent")
        .properties(width=1100, height=380, background=BG)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#16161b",
            domainColor="#2e2e36",
            labelFont="serif",
            titleFont="serif",
        )
        .configure_legend(labelColor=TEXT, titleColor=MUTED, labelFont="serif", fillColor=BG)
        .configure_view(stroke=None)
    )
    _s = CLAIMS["now"]["spectra"][_d]
    mo.vstack(
        [
            mo.md("## Clause 1: is the shared subspace real?"),
            mo.md(
                f"<span style='color:#9a968f'>At width {_d}, {_s['n_survive']} of 25 dimensions clear their "
                f"permutation null's 95th percentile; the best any shuffled pairing ever reached is "
                f"{max(_s['perm_max']):.3f}. The dashed grey line is the within-medium shuffle: it stays high "
                f"only on the one medium axis. The two December lines coincide: the spectrum never reads the theme labels, and the labels are all that changed.{' Resample ticks are drawn at width 50, where they were run.' if _d != '50' else ''}</span>"
            ),
            d_pick,
            _ch,
        ]
    )
    return


@app.cell
def _(BG, CLAIMS, CYAN, GOLD, MUTED, RED, TEXT, alt, mo, pd):
    _rows = []
    for _u, _name in (("then", "Dec · Aug 8 themes"), ("now", "Dec · Oct 27 themes")):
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
    _cs = alt.Scale(domain=["Dec · Aug 8 themes", "Dec · Oct 27 themes"], range=[CYAN, GOLD])
    _diag = (
        alt.Chart(pd.DataFrame({"x": [0, _top], "y": [0, _top]}))
        .mark_line(color=RED, strokeDash=[5, 4], strokeWidth=1)
        .encode(x="x:Q", y="y:Q")
    )
    _pairs = (
        alt.Chart(_df)
        .mark_line(color="#55555e", strokeWidth=0.8)
        .encode(x="theme:Q", y="medium:Q", detail="dim:O")
    )
    _pts = (
        alt.Chart(_df)
        .mark_circle(size=110, opacity=0.95)
        .encode(
            x=alt.X(
                "theme:Q",
                title="theme explains (excess eta²)",
                scale=alt.Scale(domain=[-0.02, _top]),
            ),
            y=alt.Y(
                "medium:Q",
                title="medium explains (excess eta²)",
                scale=alt.Scale(domain=[-0.02, _top]),
            ),
            color=alt.Color(
                "input:N", scale=_cs, legend=alt.Legend(orient="top-right", title=None)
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
    _txt = (
        alt.Chart(_df[_df.input == "Dec · Aug 8 themes"])
        .mark_text(dx=9, dy=-6, font="serif", fontSize=11, color=MUTED)
        .encode(x="theme:Q", y="medium:Q", text="dim:O")
    )
    _ch = (
        alt.layer(_diag, _pairs, _pts, _txt)
        .properties(
            width=560,
            height=520,
            background=BG,
            title="each shared dimension: topic or medium? (red: equal)",
        )
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#16161b",
            domainColor="#2e2e36",
            labelFont="serif",
            titleFont="serif",
        )
        .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
        .configure_legend(labelColor=TEXT, labelFont="serif", fillColor=BG)
        .configure_view(stroke=None)
    )
    _t, _n = CLAIMS["then"], CLAIMS["now"]
    mo.vstack(
        [
            mo.md("## Clause 2: topic, or medium?"),
            mo.md(
                f"<span style='color:#9a968f'>Each dot is one of the 25 shared directions; a thin line joins its "
                f"two readings. Below the red line, theme explains it better than medium. Under August's themes "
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
def _(BG, CLAIMS, CYAN, DIM, GOLD, MUTED, RECORD, TEXT, alt, mo, pd):
    _obs, _ctrl = [], []
    for _u, _name in (("then", "Dec · Aug 8 themes"), ("now", "Dec · Oct 27 themes")):
        for _m, _v in CLAIMS[_u]["payoff"]["sweep"].items():
            _obs.append(
                {
                    "m": int(_m),
                    "input": _name,
                    "ARI vs themes": _v["ari_themes"],
                    "source purity": _v["purity"],
                }
            )
            _ctrl += [
                {
                    "m": int(_m),
                    "input": _name,
                    "ARI vs themes": c["ari_themes"],
                    "source purity": c["purity"],
                }
                for c in _v["control"]
            ]
    for _m, _v in RECORD["payoff"]["m_sweep"].items():
        _obs.append(
            {
                "m": int(_m),
                "input": "Aug 8 · the record",
                "ARI vs themes": _v["qwen_private"]["ari_themes"],
                "source purity": _v["qwen_private"]["purity"],
            }
        )
    _O, _C = pd.DataFrame(_obs), pd.DataFrame(_ctrl)
    _inputs = ["Aug 8 · the record", "Dec · Aug 8 themes", "Dec · Oct 27 themes"]
    _cs = alt.Scale(domain=_inputs, range=[TEXT, CYAN, GOLD])
    _x = alt.X("m:O", title="shared directions removed from Qwen", axis=alt.Axis(labelAngle=0))

    def _panel(q, title, refs):
        c = (
            alt.Chart(_C)
            .mark_tick(color=DIM, thickness=2.2, size=22, opacity=0.95)
            .encode(
                x=_x, y=alt.Y(f"{q}:Q", title=q, scale=alt.Scale(zero=False)), xOffset="input:N"
            )
        )
        o = (
            alt.Chart(_O)
            .mark_line(point=alt.OverlayMarkDef(size=60, filled=True), strokeWidth=2)
            .encode(
                x=_x,
                y=f"{q}:Q",
                color=alt.Color(
                    "input:N", scale=_cs, legend=alt.Legend(orient="bottom", title=None)
                ),
                tooltip=["input", "m", alt.Tooltip(f"{q}:Q", format=".3f")],
            )
        )
        lay = [c, o]
        if refs:
            rdf = pd.DataFrame(refs)
            lay.append(
                alt.Chart(rdf)
                .mark_rule(strokeDash=[3, 3], color=MUTED)
                .encode(y="v:Q", tooltip=["what", alt.Tooltip("v:Q", format=".3f")])
            )
        return alt.layer(*lay).properties(width=520, height=340, title=title)

    _ref = CLAIMS["then"]["payoff"]["ref"]
    _p25 = {u: CLAIMS[u]["payoff"]["sweep"]["25"]["purity"] for u in ("then", "now")}
    _prec = RECORD["payoff"]["qwen_private"]["purity"]
    _cmin = min(
        c["purity"] for u in ("then", "now") for c in CLAIMS[u]["payoff"]["sweep"]["25"]["control"]
    )
    _maj = _ref["purity_majority"]
    _ch = (
        alt.hconcat(
            _panel(
                "ARI vs themes",
                "agreement with the themes, private residual vs random removal (grey)",
                [],
            ),
            _panel(
                "source purity",
                "source purity: lower is more source-neutral (dashed: plain re-cluster, majority share)",
                [
                    {"what": "plain Qwen re-cluster", "v": _ref["purity_recluster"]},
                    {
                        "what": "majority share (clusters carrying no source signal)",
                        "v": _ref["purity_majority"],
                    },
                ],
            ),
        )
        .properties(background=BG)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#16161b",
            domainColor="#2e2e36",
            labelFont="serif",
            titleFont="serif",
        )
        .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
        .configure_legend(labelColor=TEXT, labelFont="serif", fillColor=BG)
        .configure_view(stroke=None)
    )
    mo.vstack(
        [
            mo.md("## Clause 3: does the private residual buy anything?"),
            mo.md(
                f"<span style='color:#9a968f'>Grey ticks: the same number of random directions removed "
                f"({len(CLAIMS['then']['payoff']['sweep']['25']['control'])} seeds per step, per input; this is "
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
    BG,
    CLAIMS,
    CYAN,
    DIM,
    GOLD,
    MUTED,
    RECORD,
    RESAMPLES,
    TEXT,
    alt,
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
    _cs = alt.Scale(domain=_kinds, range=[DIM, TEXT, CYAN, DIM, GOLD])

    def _one(w):
        return (
            alt.Chart(_df[_df.what == w])
            .transform_calculate(jitter="(random() - 0.5) * 14")
            .mark_circle(opacity=0.9)
            .encode(
                x=alt.X("v:Q", title=w, scale=alt.Scale(zero=False)),
                y=alt.Y("kind:N", sort=_kinds, title=None, axis=alt.Axis(labelLimit=150)),
                yOffset=alt.YOffset("jitter:Q", scale=None),
                size=alt.condition(
                    "indexof(datum.kind, 'resample') == 0", alt.value(40), alt.value(140)
                ),
                color=alt.Color(
                    "kind:N", scale=_cs, legend=alt.Legend(orient="bottom", title=None, columns=5)
                ),
                tooltip=["kind", alt.Tooltip("v:Q", format=".3f")],
            )
            .properties(width=280, height=170)
        )

    _ks = list(_q)
    _ch = (
        alt.vconcat(
            alt.hconcat(*[_one(k) for k in _ks[:3]]),
            alt.hconcat(*[_one(k) for k in _ks[3:]]),
        )
        .properties(background=BG)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#16161b",
            domainColor="#2e2e36",
            labelFont="serif",
            titleFont="serif",
        )
        .configure_legend(labelColor=TEXT, labelFont="serif", fillColor=BG)
        .configure_view(stroke=None)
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
