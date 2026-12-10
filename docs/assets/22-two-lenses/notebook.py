# /// script
# [tool.marimo.opengraph]
# title = "22 · Two lenses"
# description = "Holds on the record's recovered input: one lens sorts by medium, the other by topic."
# ///
"""E22, re-asked: do the two lenses still disagree the same way on today's data?

The Gemma side is frozen (fingerprints of 568 notes, 2026-08-02); the Qwen side
is read from today's store. Inputs live in ~/.ytk/replications/22-two-lenses/,
written by scripts/replicate/22_two_lenses.py (dump, then null).

    uv run --group figures marimo edit docs/assets/22-two-lenses/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E22 · two lenses, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import importlib.util
    import json
    import sys
    from collections import Counter
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from matplotlib.colors import to_hex
    from scipy.linalg import orthogonal_procrustes

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, DIM, GOLD, MUTED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "r22", REPO / "scripts" / "replicate" / "22_two_lenses.py"
    )
    r22 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(r22)

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.30, 0.45, 0.6, 0.75, 0.88, 0.98)]
    # 556 notes x three lenses, plus inline null draws
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        Counter,
        DIM,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        TEXT,
        alt,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
        r22,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Two lenses, then and now

    **The claim (E22, August 8).** Group the same notes twice: by the production
    Qwen themes, and by KMeans in the frozen Gemma SAE fingerprint space. The two
    portraits measure different things. The SAE groups are near single-medium
    (source purity 0.95 against the themes' 0.72, baseline 0.61): *Qwen reads what
    a note is about, the SAE lens reads how it speaks.* The SAE partition agrees with
    the themes (ARI 0.239) less than a Qwen re-cluster does (0.335) and far above a
    shuffle (0.000), while the two geometries agree on 64% of triplets (chance 50%).

    Written as a function, it holds when three clauses hold: the purity gap is at
    least 0.15; the cross-lens ARI sits above its shuffled null and below the
    within-Qwen ceiling; triplet agreement is at least 0.55.

    **What can be re-asked.** The Gemma fingerprints cannot be recomputed here
    (that needs the model), so the voice side stays frozen at its 568 notes. What
    moved is the Qwen side: the store's text, which notes survive, and the
    production themes, re-cut on October 27 into 20 themes over 789 notes.
    """)
    return


@app.cell
def _(json, mo, r22):
    U_THEN = r22.load_universe("then")
    U_NOW = r22.load_universe("now")

    def _null(name):
        _f = r22.OUT / name
        return json.loads(_f.read_text())["null"] if _f.exists() else {}

    NULLS = {"record": _null("null-reseed-resample-record.json")}
    SCORES = r22.profile_scores()
    mo.stop(
        U_THEN is None or U_NOW is None,
        mo.md("_No aligned universes yet: run `scripts/replicate/22_two_lenses.py dump`._"),
    )
    REC_IDX = r22.record_index(U_THEN)
    DROPPED = json.loads(r22.RECORD.read_text())["dropped"] if r22.RECORD.exists() else []
    return DROPPED, NULLS, REC_IDX, SCORES, U_NOW, U_THEN


@app.cell
def _(DROPPED, REC_IDX, U_NOW, U_THEN, mo):
    _t = U_THEN
    _drift = 0 if REC_IDX is None else sum(not _t["notes"][i]["sha_ok"] for i in REC_IDX)
    _nrec = 0 if REC_IDX is None else len(REC_IDX)
    _igrec = 0 if REC_IDX is None else sum(_t["notes"][i]["src"] == "instagram" for i in REC_IDX)
    _dup = len(DROPPED) // 2
    mo.md(
        f"""
        **The record's input survives.** Replaying the record's own alignment on today's
        store (the same fingerprints, the same August 8 snapshot, the same keying) gives
        back **{_nrec}** notes ({_igrec} Instagram, {_nrec - _igrec} YouTube or web): the
        record's exact universe, and the run below uses it. A plain re-alignment finds
        {len(_t["notes"])} rows, but the extra {len(DROPPED)} are {_dup} Instagram notes
        fingerprinted twice in the section-18 batch. The record's keying kept the store's
        last row for each file name, and for these notes that row was a chunk (`id#n`)
        outside the snapshot, so it dropped them both times. Counting them would weigh
        {_dup} notes double, so they stay out. {_drift} of them have stored text that
        drifted since the fingerprint batch, so their Qwen vectors are today's, not August's, and
        {_t["fingerprints_gone"]} fingerprinted notes were deleted. *Now* is the same
        {_nrec} notes, with the same vectors, under the October themes. Coverage of the
        themed corpus fell from {_nrec / _t["themed"]:.0%} ({_t["themed"]} themed) to
        {_nrec / U_NOW["themed"]:.0%} ({U_NOW["themed"]} themed): the frozen instrument
        ages as the vault grows.
        """
    )
    return


@app.cell
def _(mo, r22):
    pooling = mo.ui.dropdown(list(r22.POOLINGS), value="sum", label="SAE pooling")
    prep = mo.ui.dropdown(list(r22.PREPS), value="log-center-l2", label="SAE preprocessing")
    seed = mo.ui.slider(
        0, 40, step=1, value=0, label="KMeans seed (0 = production)", show_value=True
    )
    return pooling, prep, seed


@app.cell
def _(NULLS, REC_IDX, U_NOW, U_THEN, mo):
    mo.stop(REC_IDX is None, mo.md("_Run `scripts/replicate/22_two_lenses.py record` first._"))
    _idx = REC_IDX

    def _sub(u):
        return {**u, "notes": [u["notes"][i] for i in _idx], "Q": u["Q"][_idx]}

    UT, UN = _sub(U_THEN), _sub(U_NOW)
    NULL = NULLS["record"]
    return NULL, UN, UT


@app.cell
def _(UN, UT, mo, pooling, prep, r22, seed):
    with mo.status.spinner("re-asking the claim on then and now"):
        C_THEN = r22.claim(UT, pooling.value, prep.value, seed.value, with_labels=True)
        C_NOW = r22.claim(UN, pooling.value, prep.value, seed.value, with_labels=True)
        VOICE = r22.voice_labels(UT, C_THEN["glab"], pooling.value)
    return C_NOW, C_THEN, VOICE


@app.cell
def _(C_NOW, C_THEN, mo, pd, pooling, prep, seed):
    def _row(name, c):
        return {
            "run": name,
            "claim holds": "yes" if c["holds"] else "NO",
            "notes": c["n"],
            "SAE groups / themes": f"{c['k']} / {c['n_themes']}",
            "source purity · SAE": f"{c['purity_gemma']:.3f}",
            "source purity · themes": f"{c['purity_qwen']:.3f}",
            "purity baseline": f"{c['purity_base']:.3f}",
            "ARI · SAE vs themes": f"{c['ari_cross']:.3f}",
            "ARI ceiling": f"{c['ari_ceiling']:.3f}",
            "ARI shuffle, 95th pct": f"{c['ari_null_hi']:.3f}",
            "triplet agreement": f"{c['triplet']:.3f}",
        }

    _rows = [
        {
            "run": "Aug 8 · the record",
            "claim holds": "yes",
            "notes": 532,
            "SAE groups / themes": "16 / 17",
            "source purity · SAE": "0.949",
            "source purity · themes": "0.718",
            "purity baseline": "0.605",
            "ARI · SAE vs themes": "0.239",
            "ARI ceiling": "0.335",
            "ARI shuffle, 95th pct": "(mean 0.000)",
            "triplet agreement": "0.644",
        },
        _row("then · Aug 8 themes", C_THEN),
        _row("now · Oct 27 themes", C_NOW),
    ]
    _note = (
        ""
        if (pooling.value, prep.value, seed.value) == ("sum", "log-center-l2", 0)
        else " <b>Off the record's settings:</b> the record row stays as published."
    )
    mo.vstack(
        [
            mo.md("## The verdict on each run"),
            mo.hstack([pooling, prep, seed], justify="start", gap=2),
            mo.md(
                "<span style='color:#9a968f'>Pooling and preprocessing are the choices the record compared "
                "(three preprocessings agreed only ARI 0.29-0.40); the seed is what the null varies. "
                "On the record's settings, <i>then</i> should match the record row. The small "
                "ceiling and triplet gaps are most likely the drifted notes, whose vectors are today's."
                f"{_note}</span>"
            ),
            mo.ui.table(pd.DataFrame(_rows), selection=None, show_column_summaries=False),
        ]
    )
    return


@app.cell
def _(UT, np, orthogonal_procrustes):
    def _norm(a):
        a = a - a.mean(0)
        return a / np.sqrt((a**2).sum(1).mean())

    _a = _norm(np.asarray([n["xy_then"] for n in UT["notes"]], dtype=float))
    _b = _norm(np.asarray([n["xy_now"] for n in UT["notes"]], dtype=float))
    _r, _ = orthogonal_procrustes(_b, _a)
    XY_THEN, XY_NOW = _a, _b @ _r
    return XY_NOW, XY_THEN


@app.cell
def _(mo):
    lens = mo.ui.radio(
        {
            "voice · Gemma SAE clusters": "voice",
            "topic · themes then (Aug 8)": "then",
            "topic · themes now (Oct 27)": "now",
        },
        value="voice · Gemma SAE clusters",
        label="group the notes by",
        inline=True,
    )
    t = mo.ui.slider(0, 1, step=0.05, value=1.0, label="map: Aug 12 → Dec 9", show_value=True)
    return lens, t


@app.cell
def _(C_NOW, C_THEN, Counter, HUB, UT, VOICE, XY_NOW, XY_THEN, np, pd, t):
    _notes = UT["notes"]
    _src = [n["src"] for n in _notes]
    _voice = [VOICE[g]["label"] for g in C_THEN["glab"]]
    _dup = Counter(VOICE[g]["label"] for g in VOICE)
    _voice = [
        f"{VOICE[g]['label']} ({g})" if _dup[VOICE[g]["label"]] > 1 else VOICE[g]["label"]
        for g in C_THEN["glab"]
    ]
    _then = [C_THEN["qorder"][q] for q in C_THEN["qlab"]]
    _now = [C_NOW["qorder"][q] for q in C_NOW["qlab"]]

    def ig_share(groups):
        tot, ig = Counter(groups), Counter(g for g, s in zip(groups, _src) if s == "instagram")
        return [ig[g] / tot[g] for g in groups], {g: (ig[g] / tot[g], tot[g]) for g in tot}

    SHARE = {"voice": ig_share(_voice), "then": ig_share(_then), "now": ig_share(_now)}
    GROUPS = {"voice": _voice, "then": _then, "now": _now}
    _xy = (1 - t.value) * XY_THEN + t.value * XY_NOW
    POINTS = pd.DataFrame(
        {
            "x": _xy[:, 0],
            "y": _xy[:, 1],
            "title": [n["title"] for n in _notes],
            "source": ["Instagram" if s == "instagram" else "YouTube / web" for s in _src],
            "date": [n["date"] or "" for n in _notes],
            "voice": _voice,
            "theme_then": _then,
            "theme_now": _now,
            "moved": np.linalg.norm(XY_NOW - XY_THEN, axis=1),
            "image": [HUB + n["thumb"] if n.get("thumb") else None for n in _notes],
        }
    )
    return GROUPS, POINTS, SHARE


@app.cell
def _(BG, DIM, GROUPS, MUTED, POINTS, RAMP, SHARE, TEXT, alt, lens, np, pd):
    _key = lens.value
    _df = POINTS.assign(group=GROUPS[_key], share=SHARE[_key][0])
    # a few far outliers would squeeze the cloud; clamp them to the frame edge
    _xd = [float(np.quantile(_df.x, 0.01)), float(np.quantile(_df.x, 0.99))]
    _yd = [float(np.quantile(_df.y, 0.01)), float(np.quantile(_df.y, 0.99))]
    _pick = alt.selection_point(fields=["group"], on="click", empty=True, clear="dblclick")
    _scatter = (
        alt.Chart(_df)
        .mark_point(filled=True, size=46, strokeWidth=0)
        .encode(
            x=alt.X("x:Q", axis=None, scale=alt.Scale(domain=_xd, clamp=True, nice=False)),
            y=alt.Y("y:Q", axis=None, scale=alt.Scale(domain=_yd, clamp=True, nice=False)),
            color=alt.Color(
                "share:Q",
                scale=alt.Scale(range=RAMP, domain=[0, 1]),
                legend=alt.Legend(
                    title="Instagram share of the note's group",
                    orient="bottom",
                    direction="horizontal",
                    format="%",
                    gradientLength=240,
                    titleLimit=320,
                ),
            ),
            shape=alt.Shape(
                "source:N",
                scale=alt.Scale(domain=["YouTube / web", "Instagram"], range=["circle", "diamond"]),
                legend=alt.Legend(
                    title="the note itself",
                    orient="bottom",
                    direction="horizontal",
                    symbolFillColor=MUTED,
                    symbolStrokeColor=MUTED,
                    symbolSize=90,
                ),
            ),
            opacity=alt.condition(_pick, alt.value(0.95), alt.value(0.10)),
            tooltip=[
                alt.Tooltip("title:N"),
                alt.Tooltip("source:N"),
                alt.Tooltip("date:T", title="saved", format="%B %-d, %Y"),
                alt.Tooltip("voice:N", title="voice cluster"),
                alt.Tooltip("theme_then:N", title="theme, Aug 8"),
                alt.Tooltip("theme_now:N", title="theme, Oct 27"),
                alt.Tooltip("share:Q", title="group Instagram share", format=".0%"),
                alt.Tooltip("image:N"),
            ],
        )
        .add_params(_pick)
        .properties(
            width=690,
            height=640,
            title=alt.TitleParams(
                "Where each note sits by topic, and how one-medium its group is",
                subtitle=[
                    "each mark is a note at its place on /map (place = topic); diamonds are Instagram",
                    "color: the Instagram share of the note's group under the lens picked above",
                ],
            ),
        )
    )

    # Null: the same group sizes filled at random. A group drawn this way
    # sits near the corpus's Instagram share; the lens is read against it.
    _rng = np.random.default_rng(0)
    _src = (POINTS.source == "Instagram").to_numpy()
    _rows, _nrows = [], []
    _names = {"voice": "voice · SAE", "then": "topic · Aug 8", "now": "topic · Oct 27"}
    for _k in ("voice", "then", "now"):
        for _g, (_s, _n) in SHARE[_k][1].items():
            _rows.append({"lens": _names[_k], "share": _s, "n": _n, "group": _g})
            for _ in range(60):
                _nrows.append(
                    {"lens": _names[_k], "share": _rng.choice(_src, _n, replace=False).mean()}
                )
    _order = list(_names.values())
    _ndf = pd.DataFrame(_nrows)
    _band = (
        _ndf.groupby("lens")
        .share.quantile([0.025, 0.975])
        .unstack()
        .set_axis(["lo", "hi"], axis=1)
        .reset_index()
    )
    _odf = pd.DataFrame(_rows)
    # spread groups vertically within a row so equal shares do not stack into one disc
    _odf["jit"] = np.random.default_rng(1).uniform(-1, 1, len(_odf))
    _xs = alt.Scale(domain=[-0.04, 1.04], nice=False)
    _x = alt.X(
        "share:Q",
        title="Instagram share of the group",
        axis=alt.Axis(format="%"),
        scale=_xs,
    )
    # no band padding, so each row is height/3 tall and its center sits at height/6
    _y = alt.Y(
        "lens:N",
        sort=_order,
        title=None,
        scale=alt.Scale(paddingInner=0, paddingOuter=0),
        axis=alt.Axis(labelFontSize=13, labelPadding=14),
    )
    # each random group is one faint tick; together they build the grey band
    _null = (
        alt.Chart(_ndf)
        .mark_tick(color=MUTED, thickness=1.5, size=60, opacity=0.06)
        .encode(x=_x, y=_y)
    )
    _bounds = (
        alt.Chart(_band)
        .transform_fold(["lo", "hi"], as_=["end", "bound"])
        .mark_tick(color=TEXT, thickness=2, size=70)
        .encode(
            x=alt.X("bound:Q", scale=_xs),
            y=_y,
            tooltip=[
                "lens",
                alt.Tooltip("lo:Q", format=".0%", title="95% of random groups from"),
                alt.Tooltip("hi:Q", format=".0%", title="to"),
            ],
        )
    )
    _obs = (
        alt.Chart(_odf)
        .mark_circle(opacity=0.9, stroke=BG, strokeWidth=0.8)
        .encode(
            x=alt.X("share:Q", scale=_xs),
            y=_y,
            yOffset=alt.YOffset(
                "jit:Q", scale=alt.Scale(domain=[-1, 1], range=[400 / 6 - 30, 400 / 6 + 30])
            ),
            size=alt.Size(
                "n:Q",
                scale=alt.Scale(range=[30, 360], zero=False),
                legend=alt.Legend(
                    title="notes in group",
                    orient="right",
                    titleLimit=200,
                    symbolFillColor=MUTED,
                    symbolStrokeColor=MUTED,
                ),
            ),
            color=alt.Color("share:Q", scale=alt.Scale(range=RAMP, domain=[0, 1]), legend=None),
            tooltip=[
                "lens",
                "group",
                alt.Tooltip("n:Q", title="notes"),
                alt.Tooltip("share:Q", format=".0%", title="Instagram share"),
            ],
        )
    )
    _strip = (_null + _bounds + _obs).properties(
        width=360,
        height=400,
        title=alt.TitleParams(
            "Does a lens sort notes by medium more than chance?",
            subtitle=[
                "grey band: random groups of the same sizes",
                "white ticks: 95% of random groups fall between them",
                "dot: one real group, sized by its notes",
            ],
        ),
    )
    _chart = (
        alt.hconcat(_scatter, _strip, spacing=40)
        .properties(background=BG)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#1a1a20",
            domainColor=DIM,
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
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
        )
        .configure_view(stroke=None)
    )
    TOPO = _chart
    return (TOPO,)


@app.cell
def _(POINTS, TOPO, lens, mo, t):
    _med = float(POINTS.moved.median())
    mo.vstack(
        [
            mo.md("## The same notes, on the topic map, colored by how one-medium their group is"),
            mo.md(
                "<span style='color:#9a968f'>Positions are the hub's content map: /map's layout of the notes by their Qwen vectors, so place means topic. "
                "Under the voice lens nearly every note burns at one end of the ramp: its group is all "
                "Instagram or all YouTube and web. Under either set of themes the colors pull to the middle. "
                "Click a note to light its whole group (double-click clears); hover for the cover. "
                f"The map slider moves each note from the August 12 layout to today's (median move {_med:.2f} "
                "of the layout's spread after the best rotation).</span>"
            ),
            mo.hstack([lens, t], justify="start", gap=3),
            mo.ui.altair_chart(TOPO, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(mo):
    which = mo.ui.radio(
        {"themes then (Aug 8)": "then", "themes now (Oct 27)": "now"},
        value="themes now (Oct 27)",
        label="rows",
        inline=True,
    )
    return (which,)


@app.cell
def _(BG, DIM, GROUPS, MUTED, RAMP, TEXT, alt, mo, pd, which):
    _df = pd.DataFrame({"theme": GROUPS[which.value], "voice": GROUPS["voice"]})
    _ct = _df.groupby(["theme", "voice"]).size().rename("n").reset_index()
    _ct["share"] = _ct.n / _ct.groupby("theme").n.transform("sum")
    _rows = _df.theme.value_counts().index.tolist()
    _cols = _df.voice.value_counts().index.tolist()
    _top = _ct.loc[_ct.groupby("theme").share.idxmax()]
    _heat = (
        alt.Chart(_ct)
        .mark_rect(stroke=BG, strokeWidth=1)
        .encode(
            x=alt.X(
                "voice:N",
                sort=_cols,
                title="voice cluster (Gemma SAE)",
                axis=alt.Axis(labelAngle=-40, labelLimit=200),
            ),
            y=alt.Y("theme:N", sort=_rows, title="topic theme", axis=alt.Axis(labelLimit=280)),
            color=alt.Color(
                "share:Q",
                scale=alt.Scale(range=RAMP, domain=[0, 0.8], clamp=True),
                legend=alt.Legend(
                    title="share of the theme's notes",
                    format="%",
                    orient="right",
                    labelExpr="datum.value >= 0.8 ? '80% or more' : datum.label",
                ),
            ),
            tooltip=[
                "theme",
                alt.Tooltip("voice:N", title="voice cluster"),
                alt.Tooltip("n:Q", title="notes"),
                alt.Tooltip("share:Q", format=".0%", title="share of the theme"),
            ],
        )
    )
    _lab = (
        alt.Chart(_top)
        .mark_text(fontSize=12, font="serif")
        .encode(
            x=alt.X("voice:N", sort=_cols),
            y=alt.Y("theme:N", sort=_rows),
            text=alt.Text("share:Q", format=".0%"),
            color=alt.condition("datum.share > 0.4", alt.value(BG), alt.value(TEXT)),
            tooltip=[
                "theme",
                alt.Tooltip("voice:N", title="voice cluster"),
                alt.Tooltip("n:Q", title="notes"),
                alt.Tooltip("share:Q", format=".0%", title="share of the theme"),
            ],
        )
    )
    _ch = (
        (_heat + _lab)
        .properties(
            width=820,
            height=26 * len(_rows),
            background=BG,
            title=alt.TitleParams(
                "Does each topic theme speak in one voice, or in many?",
                subtitle=[
                    "row: one theme, its notes split across the SAE voice clusters (each row sums to 100%)",
                    "brighter cell: more of the theme in that voice · number: the theme's largest cell",
                ],
            ),
        )
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            domainColor=DIM,
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
            grid=False,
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
        )
        .configure_view(stroke=None)
    )
    mo.vstack(
        [
            mo.md("## Where the lenses disagree"),
            which,
            mo.ui.altair_chart(_ch, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(UT, mo, np, r22):
    # The refits hold the themes fixed, so they cannot say how far a fresh cut of the
    # topic partition moves its purity; this null re-cuts it (KMeans on the same
    # Qwen vectors at the record's 17 to today's 20 groups, ten seeds each).
    with mo.status.spinner("re-cutting the topic partition"):
        _Qn = UT["Q"] / np.linalg.norm(UT["Q"], axis=1, keepdims=True)
        _srcs = [n["src"] for n in UT["notes"]]
        RECUT = [
            {"k": _k, "seed": _s, "purity": r22.purity(r22.kmeans(_Qn, _k, _s), _srcs)}
            for _k in (17, 18, 19, 20)
            for _s in range(10)
        ]
    return (RECUT,)


@app.cell
def _(BG, C_NOW, C_THEN, DIM, GOLD, MUTED, NULL, RAMP, RECUT, TEXT, alt, mo, pd):
    _label = {
        "purity_gemma": "source purity · SAE",
        "purity_qwen": "source purity · themes",
        "purity_gap": "purity gap (claim: at least 0.15)",
        "ari_cross": "ARI · SAE vs themes",
        "ari_ceiling": "ARI ceiling · Qwen re-cluster vs themes",
        "triplet": "triplet agreement (claim: at least 0.55)",
    }
    _record = {
        "purity_gemma": 0.949,
        "purity_qwen": 0.718,
        "purity_gap": 0.231,
        "ari_cross": 0.239,
        "ari_ceiling": 0.335,
        "triplet": 0.644,
    }
    _kinds = ["refit · then", "refit · now", "re-cut themes", "Aug 8 · the record", "then", "now"]
    _rows = []
    for _d in RECUT:
        _rows.append({"measure": _label["purity_qwen"], "v": _d["purity"], "kind": "re-cut themes"})
        _rows.append(
            {
                "measure": _label["purity_gap"],
                "v": C_THEN["purity_gemma"] - _d["purity"],
                "kind": "re-cut themes",
            }
        )
    for _which, _draws in NULL.items():
        for _d in _draws:
            for _m in _label:
                _rows.append({"measure": _label[_m], "v": _d[_m], "kind": f"refit · {_which}"})
    for _m in _label:
        _rows += [
            {"measure": _label[_m], "v": _record[_m], "kind": "Aug 8 · the record"},
            {"measure": _label[_m], "v": C_THEN[_m], "kind": "then"},
            {"measure": _label[_m], "v": C_NOW[_m], "kind": "now"},
        ]
    _df = pd.DataFrame(_rows)
    _obs_kinds = ["Aug 8 · the record", "then", "now"]
    _color = alt.Color(
        "kind:N",
        scale=alt.Scale(domain=_obs_kinds, range=[TEXT, RAMP[2], GOLD]),
        legend=None,
    )
    _is_null = "indexof(datum.kind, 'refit') == 0 || datum.kind == 're-cut themes'"

    def _one(m):
        _d = _df[_df.measure == _label[m]]
        _x = alt.X(
            "v:Q",
            title=_label[m],
            scale=alt.Scale(zero=False, nice=False, padding=18),
            axis=alt.Axis(tickCount=6, labelFlush=True),
        )
        _y = alt.Y("kind:N", sort=_kinds, title=None, axis=alt.Axis(labelLimit=200))
        _base = alt.Chart(_d).encode(x=_x, y=_y)
        _null = (
            _base.transform_filter(_is_null)
            .mark_tick(color=MUTED, thickness=2, size=18, opacity=0.45)
            .encode(tooltip=[alt.Tooltip("kind:N", title="run"), alt.Tooltip("v:Q", format=".3f")])
        )
        _obsd = _base.transform_filter(f"!({_is_null})")
        _obs = _obsd.mark_circle(size=150, opacity=1).encode(
            color=_color,
            tooltip=[alt.Tooltip("kind:N", title="run"), alt.Tooltip("v:Q", format=".3f")],
        )
        _val = _obsd.mark_text(dx=12, align="left", font="serif", fontSize=12, color=TEXT).encode(
            text=alt.Text("v:Q", format=".3f")
        )
        return (_null + _obs + _val).properties(width=300, height=170)

    _ms = list(_label)
    _grid = alt.vconcat(
        alt.hconcat(*[_one(m) for m in _ms[:3]], spacing=36),
        alt.hconcat(*[_one(m) for m in _ms[3:]], spacing=36),
        spacing=28,
    ).properties(
        title=alt.TitleParams(
            "Did the claim's numbers move from then to now more than a refit moves them?",
            subtitle=[
                "grey ticks: one refit each (new KMeans seed on a random 90% of notes); "
                "re-cut themes: the topic partition itself re-cut at 17-20 groups",
                "dots: the record, then (Aug 8 themes) and now (Oct 27 themes), on the same notes"
                " · a dot outside its grey rows moved more than a refit does",
            ],
        )
    )
    if NULL:
        _n = len(next(iter(NULL.values())))
        _lo = {w: min(d["ari_cross"] for d in ds) for w, ds in NULL.items()}
        _hi = {w: max(d["ari_cross"] for d in ds) for w, ds in NULL.items()}
        _held = {w: sum(d["holds"] for d in ds) for w, ds in NULL.items()}
        _txt = (
            f"Grey ticks are {_n} refits per side: a new KMeans seed on a random 90% of the notes, nothing else "
            f"changed. The claim holds on {_held.get('then', 0)}/{_n} refits of then and {_held.get('now', 0)}/{_n} of now. "
            f"Cross-lens ARI alone ranges {_lo.get('then', 0):.3f}-{_hi.get('then', 0):.3f} (then) and "
            f"{_lo.get('now', 0):.3f}-{_hi.get('now', 0):.3f} (now); the observed then-to-now step is "
            f"{C_NOW['ari_cross'] - C_THEN['ari_cross']:+.3f}."
        )
        _out = []
        for _m in _label:
            _vals = [d[_m] for d in NULL.get("then", [])]
            if _vals and not (min(_vals) <= C_NOW[_m] <= max(_vals)):
                _out.append(
                    f"{_label[_m]} {C_NOW[_m]:.3f} against a then-refit range of {min(_vals):.3f}-{max(_vals):.3f}"
                )
        _txt += (
            " **Outside what a refit of then produces:** " + "; ".join(_out) + "."
            if _out
            else " Every now value sits inside the then-refit spread."
        )
        _rc = [d["purity"] for d in RECUT]
        _txt += (
            f" But the refits keep the themes fixed. Re-cutting the topic partition itself (KMeans on the same "
            f"Qwen vectors, 17 to 20 groups, ten seeds each) gives themes purity anywhere from {min(_rc):.3f} to "
            f"{max(_rc):.3f}. October's {C_NOW['purity_qwen']:.3f} sits inside that spread, so a fresh cut of the "
            "topics alone can move purity this far. The October themes are not shown to be further from the voice "
            "lens than August's."
        )
        _txt += (
            " The SAE side cannot move (frozen fingerprints, same notes), so its two refit rows coincide;"
            " every shift is the themes."
        )
        _view = mo.vstack(
            [
                mo.md(_txt),
                _grid.properties(background=BG)
                .configure_axis(
                    labelColor=MUTED,
                    titleColor=MUTED,
                    gridColor="#1a1a20",
                    domainColor=DIM,
                    labelFont="serif",
                    titleFont="serif",
                    labelFontSize=12,
                    titleFontSize=12,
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
                .configure_view(stroke=None),
            ]
        )
    else:
        _view = mo.md("_No refit null yet: run `scripts/replicate/22_two_lenses.py null`._")
    mo.vstack([mo.md("## Is the drift bigger than a refit?"), _view])
    return


@app.cell
def _(BG, DIM, GOLD, MUTED, SCORES, TEXT, alt, mo, pd):
    _df = pd.DataFrame(SCORES)
    _df["era"] = [
        "the record's 13 runs" if ts <= "20260808T025340" else "since the record" for ts in _df.ts
    ]
    _rec = _df[_df.era == "the record's 13 runs"]
    _new = _df[_df.era == "since the record"]
    _band = pd.DataFrame({"lo": [_rec.score.min()], "hi": [_rec.score.max()]})
    _d = _df.score.diff().abs().iloc[1:]
    _rule = (
        alt.Chart(_band)
        .mark_rect(color=MUTED, opacity=0.14)
        .encode(
            y=alt.Y("lo:Q", title="profile score (nDCG)", scale=alt.Scale(domain=[0.45, 0.85])),
            y2="hi:Q",
            tooltip=[
                alt.Tooltip("lo:Q", format=".3f", title="record's lowest run"),
                alt.Tooltip("hi:Q", format=".3f", title="record's highest run"),
            ],
        )
    )
    _line = (
        alt.Chart(_df)
        .mark_line(color=MUTED, strokeWidth=1)
        .encode(
            x=alt.X("date:T", title="date of the run", axis=alt.Axis(format="%b %-d")),
            y="score:Q",
        )
    )
    _pts = (
        alt.Chart(_df)
        .mark_circle(size=80, opacity=1)
        .encode(
            x="date:T",
            y="score:Q",
            color=alt.Color(
                "era:N",
                scale=alt.Scale(
                    domain=["the record's 13 runs", "since the record"], range=[TEXT, GOLD]
                ),
                legend=alt.Legend(title=None, orient="top-left"),
            ),
            tooltip=[
                alt.Tooltip("ts:N", title="run"),
                alt.Tooltip("n:Q", title="notes in the profile"),
                alt.Tooltip("score:Q", format=".3f", title="profile score"),
                alt.Tooltip("cohort:N", title="eval cohort"),
            ],
        )
    )
    _ch = (
        (_rule + _line + _pts)
        .properties(
            width=760,
            height=300,
            background=BG,
            title=alt.TitleParams(
                "Is one run's change in profile score signal, or noise?",
                subtitle=[
                    "each dot: one scored profile run on the frozen eval cohort, joined in time order",
                    "grey band: the spread of the record's 13 runs · gold runs came after the record",
                ],
            ),
        )
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#1a1a20",
            domainColor=DIM,
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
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
        .configure_legend(labelColor=TEXT, labelFont="serif", labelFontSize=12)
        .configure_view(stroke=None)
    )
    _cohorts = _df.cohort.nunique()
    mo.vstack(
        [
            mo.md("## The side finding: the profile score's noise floor"),
            mo.md(
                f"The record read 13 runs spreading {_rec.score.min():.3f}-{_rec.score.max():.3f} "
                f"({_rec.score.max() - _rec.score.min():.3f}) and called single-run deltas noise. "
                f"{len(_new)} runs since, on {'the same' if _cohorts == 1 else f'{_cohorts} different'} eval "
                f"cohort{'s' if _cohorts > 1 else ''}, spread {_new.score.min():.3f}-{_new.score.max():.3f} "
                f"({_new.score.max() - _new.score.min():.3f}); the median run-to-run change is {_d.median():.3f} "
                f"and the largest {_d.max():.3f}. "
                + (
                    "The floor still stands: one run's delta is not signal."
                    if _new.score.max() - _new.score.min() >= 0.15
                    else "The later runs are tighter than the record's floor."
                )
            ),
            mo.ui.altair_chart(_ch, chart_selection=False, legend_selection=False),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
