"""E17, re-asked: does the geometry still survive growth, and do the roads
still refuse to pave themselves?

Then is the record's own fresh capture (vectors-fresh.npz, 568 notes, 08-02).
Now is the live store, harvested read-only into
~/.ytk/replications/17-corpus-growth/ by scripts/replicate/17_corpus_growth.py
(see the section README's Later note for the sha256 of each file).

    uv run --group figures marimo edit docs/assets/17-corpus-growth/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E17 · corpus growth, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import importlib.util
    import sys
    from collections import Counter
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from matplotlib.colors import to_hex

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, DIM, GOLD, MUTED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "repl17", REPO / "scripts" / "replicate" / "17_corpus_growth.py"
    )
    r17 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(r17)

    HUB = "http://127.0.0.1:6969/vault-media/"
    MAPS = Path.home() / ".ytk" / "replications" / "32-galaxy"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.3, 0.45, 0.6, 0.75, 0.9, 0.99)]
    # nulls run hundreds of draws per panel; inline them all
    _ = alt.data_transformers.disable_max_rows()

    def style(ch):
        return (
            ch.properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor=DIM,
                tickColor=DIM,
                labelFont="serif",
                titleFont="serif",
                labelLimit=280,
            )
            .configure_title(
                color=TEXT,
                font="serif",
                fontSize=14,
                anchor="start",
                subtitleColor=MUTED,
                subtitleFont="serif",
            )
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont="serif",
                titleFont="serif",
                fillColor=BG,
            )
            .configure_header(
                labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif"
            )
            .configure_view(stroke=None)
        )

    return (
        BG,
        Counter,
        DIM,
        GOLD,
        HUB,
        MAPS,
        MUTED,
        RAMP,
        TEXT,
        alt,
        mo,
        np,
        pd,
        r17,
        style,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Corpus growth, then and now

    **The claim (E17, August 2).** The corpus grew 493 to 568 notes and every
    geometric claim was re-measured. *The geometry survives growth*: the
    cone's length (‖mean‖ 0.5104 to 0.5106) and its axis (turned 2.3°) held,
    participation ratio rose only because n rose, tag coherence replicated
    (r = 0.984). *The roads do not pave themselves*: 75 new notes moved the
    support along slerp roads between notes by almost nothing, and no road
    anywhere dips below the corpus background.

    **Re-asked here.** Then is the record's own 568-note capture, which
    survives intact in this folder. Now is the live store on December 9:
    803 notes, harvested read-only with the record's join. The verdict is a
    function, `claim(then, now, nulls)`, run on the record's own pair and on
    today's. Every then-to-now difference is drawn inside what chance alone
    produces: random subsamples of today's corpus, the same with August's
    source mix held, other null seeds for the tag z-scores, and random
    growth of the same size for the roads.
    """)
    return


@app.cell
def _(Counter, mo, r17):
    with mo.status.spinner("measuring the freeze, the record's capture and today's store"):
        X = {k: r17.load(k) for k in ("freeze", "then", r17.NOW_TAG)}
        _Xt, _mt = X["then"]
        _Xn, _mn = X[r17.NOW_TAG]
        RUN = r17.run()
        RECORD_RUN = r17.run("freeze", "then")
        PAST = r17.past_mask(_mn["names"], _mt["names"])
        LEAN = r17.batch_lean(_Xn, PAST)
        _Xf, _mf = X["freeze"]
        LEAN_RECORD = r17.batch_lean(_Xt, r17.past_mask(_mt["names"], _mf["names"]))
        MIX = {"then": Counter(_mt["sources"]), "now": Counter(_mn["sources"])}
    return LEAN, LEAN_RECORD, MIX, PAST, RECORD_RUN, RUN, X


@app.cell
def _(RECORD_RUN, RUN, mo, pd):
    def _row(label, c, note=""):
        return {
            "pair": label,
            "holds": "yes" if c["holds"] else "NO",
            "failed clauses": ", ".join(
                k.replace("_", " ") for k, v in c["clauses"].items() if not v
            )
            or note
            or "none",
            "notes": f"{c['n_then']} → {c['n_now']}",
            "‖mean‖": f"{c['mean_norm'][0]:.4f} → {c['mean_norm'][1]:.4f}",
            "axis turned": f"{c['rotation_deg']:.1f}° (chance ≤ {c['rotation_null_hi']:.1f}°, mix held ≤ {c['rotation_mix_null_hi']:.1f}°)",
            "PR": f"{c['pr'][0]:.1f} → {c['pr'][1]:.1f} (n-matched {c['pr_null'][0]:.1f}–{c['pr_null'][1]:.1f})",
            "tag z r": f"{c['tag_r']:.3f} on {c['tags_shared']}",
            "roads below background": f"{c['below_background'][1]:.0%}",
            "roads gaining": f"{c['share_roads_gaining']:.0%} (random growth {c['share_roads_gaining_null'][0]:.0%}–{c['share_roads_gaining_null'][1]:.0%})",
        }

    _rows = [
        {
            "pair": "Aug 2 · the record (README)",
            "holds": "yes",
            "failed clauses": "none",
            "notes": "493 → 568",
            "‖mean‖": "0.5104 → 0.5106",
            "axis turned": "2.3° (no null drawn)",
            "PR": "104.4 → 106.7 (n-matched 103.6)",
            "tag z r": "0.984 on 69",
            "roads below background": "0%",
            "roads gaining": "not measured",
        },
        _row("Aug 2 · the record, through claim()", RECORD_RUN["claim"]),
        _row("Dec 9 · today, against August", RUN["claim"]),
    ]
    mo.vstack(
        [
            mo.md("## The verdict on each pair"),
            mo.ui.table(
                pd.DataFrame(_rows), selection=None, show_column_summaries=False, pagination=False
            ),
            mo.md(
                "<span style='color:#9a968f'>Each clause is a test against a null drawn below. "
                "The record's own numbers reproduce through the function to the third decimal; what the record "
                "never had is the nulls, and against them its own 2.3° turn is already larger than chance.</span>"
            ),
        ]
    )
    return


@app.cell
def _(MAPS, PAST, RUN, X, np, r17):
    # positions: one UMAP fit on today's vectors, August's vectors placed in it
    LAYOUT = np.load(r17.REPL / f"layout-{r17.NOW_TAG}.npz")
    COVERS = r17.covers([MAPS / "map-2026-12-aug-themes.json", MAPS / "map-2026-08-11.json"])
    _Xt, _mt = X["then"]
    _Xn, _mn = X[r17.NOW_TAG]
    _u = lambda v: v / np.linalg.norm(v)
    _a, _b = _u(_Xt.mean(0)), _u(_Xn.mean(0))
    TURN = _u(_b - (_b @ _a) * _a)  # the direction the axis turned toward
    _ti = {}
    for _i, _n in enumerate(_mt["names"]):
        _ti.setdefault(_n, _i)

    def _info(name, src):
        c = COVERS.get(r17.note_key(name, src), {})
        return c.get("title") or name, c.get("date") or "", c.get("thumb")

    NOTES = []
    for _j, (_n, _s) in enumerate(zip(_mn["names"], _mn["sources"])):
        _t, _d, _th = _info(_n, _s)
        _i = _ti.get(_n)
        _p1 = LAYOUT["now"][_j]
        if _i is None:
            _state, _p0, _moved = "new since August", _p1, None
        else:
            _cos = float(_Xt[_i] @ _Xn[_j])
            _changed = _cos < 0.9999
            _p0 = LAYOUT["then"][_i] if _changed else _p1
            _state = "re-embedded since August" if _changed else "in both, unchanged"
            _moved = float(np.degrees(np.arccos(np.clip(_cos, -1, 1))))
        NOTES.append(
            {
                "key": f"n{_j}",
                "title": _t,
                "source": _s,
                "date": _d,
                "thumb": _th,
                "state": _state,
                "x0": float(_p0[0]),
                "y0": float(_p0[1]),
                "x1": float(_p1[0]),
                "y1": float(_p1[1]),
                "lean": float(_Xn[_j] @ TURN),
                "vector_moved": _moved,
            }
        )
    _seen = set(_mn["names"])
    for _i, (_n, _s) in enumerate(zip(_mt["names"], _mt["sources"])):
        if _n in _seen:
            continue
        _t, _d, _th = _info(_n, _s)
        _p = LAYOUT["then"][_i]
        NOTES.append(
            {
                "key": f"t{_i}",
                "title": _t,
                "source": _s,
                "date": _d,
                "thumb": _th,
                "state": "gone since August",
                "x0": float(_p[0]),
                "y0": float(_p[1]),
                "x1": float(_p[0]),
                "y1": float(_p[1]),
                "lean": float(_Xt[_i] @ TURN),
                "vector_moved": None,
            }
        )
    NOW_POS = LAYOUT["now"]
    THEN_POS = LAYOUT["then"]
    _ = RUN, PAST
    return NOTES, NOW_POS, THEN_POS


@app.cell
def _(mo):
    t = mo.ui.slider(0, 1, step=0.05, value=1.0, label="August → December", show_value=True)
    road = mo.ui.dropdown(
        {
            "none": "none",
            "interview video → NeetCode interview (the related road)": "related",
            "interview video → brain-heatmap reel (the unrelated road)": "unrelated",
        },
        value="interview video → brain-heatmap reel (the unrelated road)",
        label="walk a road",
    )
    return road, t


@app.cell
def _(HUB, NOTES, NOW_POS, RUN, THEN_POS, X, np, pd, r17, road, t):
    _rows = []
    for _r in NOTES:
        _s = t.value
        if _r["state"] == "new since August":
            _alpha = _s
        elif _r["state"] == "gone since August":
            _alpha = 1 - _s
        else:
            _alpha = 1.0
        _rows.append(
            {
                "title": _r["title"],
                "source": _r["source"],
                "date": _r["date"],
                "state": _r["state"],
                "x": (1 - _s) * _r["x0"] + _s * _r["x1"],
                "y": (1 - _s) * _r["y0"] + _s * _r["y1"],
                "lean": _r["lean"],
                "alpha": _alpha,
                "moved": _r["vector_moved"],
                "image": HUB + _r["thumb"] if _r["thumb"] else None,
            }
        )
    MAPDF = pd.DataFrame(_rows)

    _chain = []
    if road.value != "none":
        _mn = X[r17.NOW_TAG][1]
        _mt = X["then"][1]
        for _when, _run, _pos, _meta in (
            ("August", RUN["then"], THEN_POS, _mt),
            ("today", RUN["now"], NOW_POS, _mn),
        ):
            _nm = _run["roads"]["named"].get(road.value)
            if not _nm:
                continue
            _stops = [_nm["i"], *_nm["answer"][1:-1], _nm["j"]]
            _sup = _nm["support"]
            for _k, _idx in enumerate(_stops):
                _chain.append(
                    {
                        "when": _when,
                        "stop": _k,
                        "t": round(_k / (len(_stops) - 1), 3),
                        "x": float(_pos[_idx][0]),
                        "y": float(_pos[_idx][1]),
                        "title": _meta["names"][_idx],
                        "support": float(_sup[_k]) if 0 < _k < len(_stops) - 1 else None,
                    }
                )
    CHAIN = pd.DataFrame(_chain)
    _ = np
    return CHAIN, MAPDF


@app.cell
def _(BG, CHAIN, GOLD, MAPDF, MUTED, RAMP, TEXT, alt, pd):
    _lo, _hi = MAPDF.lean.quantile([0.02, 0.98])
    _x = alt.X("x:Q", axis=None, scale=alt.Scale(zero=False, padding=12))
    _y = alt.Y("y:Q", axis=None, scale=alt.Scale(zero=False, padding=12))
    _tip = [
        alt.Tooltip("title:N"),
        alt.Tooltip("source:N"),
        alt.Tooltip("date:N", title="saved"),
        alt.Tooltip("state:N"),
        alt.Tooltip("lean:Q", title="lean toward the turn", format="+.3f"),
        alt.Tooltip("moved:Q", title="vector moved (deg)", format=".1f"),
        alt.Tooltip("image:N"),
    ]
    _base = alt.Chart(MAPDF).encode(
        x=_x, y=_y, opacity=alt.Opacity("alpha:Q", scale=None), tooltip=_tip
    )
    _dots = (
        _base.transform_filter("datum.state != 'gone since August'")
        .mark_circle(size=34, stroke=BG, strokeWidth=0.3)
        .encode(
            color=alt.Color(
                "lean:Q",
                scale=alt.Scale(range=RAMP, domain=[float(_lo), float(_hi)], clamp=True),
                legend=alt.Legend(
                    title="lean toward where the axis turned",
                    orient="bottom-left",
                    gradientLength=220,
                    direction="horizontal",
                ),
            )
        )
    )
    _rings = (
        _base.transform_filter("datum.state != 'in both, unchanged'")
        .mark_circle(size=120, filled=False, strokeWidth=1.2)
        .encode(
            stroke=alt.Stroke(
                "state:N",
                scale=alt.Scale(
                    domain=["new since August", "re-embedded since August", "gone since August"],
                    range=[TEXT, GOLD, MUTED],
                ),
                legend=alt.Legend(title=None, orient="bottom-right"),
            ),
            strokeOpacity=alt.StrokeOpacity("alpha:Q", scale=None),
        )
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False, nearest=True)
    _halo = (
        _base.mark_circle(size=320, filled=False, stroke=TEXT, strokeWidth=1.6)
        .add_params(_hover)
        .encode(opacity=alt.condition(_hover, alt.value(1), alt.value(0)))
    )
    _layers = [_dots, _rings, _halo]
    if len(CHAIN):
        _wscale = alt.Scale(domain=["August", "today"], range=[MUTED, GOLD])
        _line = (
            alt.Chart(CHAIN)
            .mark_line(strokeWidth=2.2, opacity=0.9, interpolate="linear")
            .encode(
                x=_x,
                y=_y,
                order="stop:Q",
                color=alt.Color(
                    "when:N",
                    scale=_wscale,
                    legend=alt.Legend(title="road answered by", orient="top-left"),
                ),
                strokeDash=alt.StrokeDash(
                    "when:N",
                    scale=alt.Scale(domain=["August", "today"], range=[[5, 3], [1, 0]]),
                    legend=None,
                ),
            )
        )
        _stops = (
            alt.Chart(CHAIN)
            .mark_circle(size=70, opacity=1)
            .encode(
                x=_x,
                y=_y,
                color=alt.Color("when:N", scale=_wscale, legend=None),
                tooltip=[
                    "when:N",
                    alt.Tooltip("t:Q", title="stop t"),
                    "title:N",
                    alt.Tooltip("support:Q", format=".3f"),
                ],
            )
        )
        _ends = (
            alt.Chart(CHAIN[CHAIN.support.isna() & (CHAIN.when == "today")])
            .mark_point(
                shape="diamond", size=260, filled=True, color=TEXT, stroke=BG, strokeWidth=1
            )
            .encode(x=_x, y=_y, tooltip=["title:N"])
        )
        _layers += [_line, _stops, _ends]
    MAPCHART = (
        alt.layer(*_layers)
        .properties(width=1040, height=700, background=BG)
        .configure_view(stroke=None)
        .configure_legend(
            labelColor=TEXT,
            titleColor=MUTED,
            labelFont="serif",
            titleFont="serif",
            fillColor=BG,
            padding=8,
        )
    )
    _ = pd
    return (MAPCHART,)


@app.cell
def _(LEAN, MAPCHART, MAPDF, MIX, mo, road, t):
    _n_new = int((MAPDF.state == "new since August").sum())
    _n_re = int((MAPDF.state == "re-embedded since August").sum())
    _n_gone = int((MAPDF.state == "gone since August").sum())

    def _mix(c):
        tot = sum(c.values())
        return ", ".join(f"{k} {v / tot:.0%}" for k, v in c.most_common(4))

    mo.vstack(
        [
            mo.md("## Where the corpus grew"),
            mo.hstack([t, road], justify="start", gap=3),
            mo.md(
                f"<span style='color:#9a968f'>Every note in the store, placed by one map fitted to today's vectors. "
                f"Slide back to August: {_n_new} notes fade out, {_n_gone} return, and {_n_re} notes whose stored "
                f"vector changed (re-enriched) walk back to where their August vector sits. Color is each note's lean "
                f"along the direction the cone's axis turned; the new notes as a batch lean "
                f"{LEAN['observed']:.1f}° away from the old ones. Mix then: {_mix(MIX['then'])}; now: {_mix(MIX['now'])}. "
                f"A road is drawn through the note that answers each of its 39 stops, August dashed, today solid. "
                f"Hover any note for its cover.</span>"
            ),
            mo.ui.altair_chart(MAPCHART, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(
    DIM,
    GOLD,
    LEAN,
    LEAN_RECORD,
    MUTED,
    RECORD_RUN,
    RUN,
    TEXT,
    alt,
    mo,
    np,
    pd,
    style,
):
    def _density(vals, label, extent):
        return alt.Chart(pd.DataFrame({"v": vals, "null": label})).transform_density(
            "v", groupby=["null"], as_=["v", "density"], extent=extent, steps=200
        )

    def _panel(nulls, obs, title, xtitle, extent, subtitle):
        _nd = pd.DataFrame([{"v": v, "null": k} for k, vals in nulls.items() for v in vals])
        _ns = alt.Scale(domain=list(nulls), range=[DIM, "#5a5a64"][: len(nulls)])
        _area = (
            alt.Chart(_nd)
            .transform_density(
                "v", groupby=["null"], as_=["v", "density"], extent=extent, steps=240
            )
            .mark_area(opacity=0.75, interpolate="monotone")
            .encode(
                x=alt.X("v:Q", title=xtitle, scale=alt.Scale(domain=extent)),
                y=alt.Y("density:Q", title=None, axis=None, stack=None),
                color=alt.Color(
                    "null:N", scale=_ns, legend=alt.Legend(title="chance alone", orient="top-right")
                ),
            )
        )
        _od = pd.DataFrame(obs)
        _os = alt.Scale(domain=[o["pair"] for o in obs], range=[MUTED] * (len(obs) - 1) + [GOLD])
        _rule = (
            alt.Chart(_od)
            .mark_rule(strokeWidth=3)
            .encode(
                x="v:Q",
                color=alt.Color(
                    "pair:N", scale=_os, legend=alt.Legend(title="observed", orient="top-left")
                ),
                tooltip=["pair:N", alt.Tooltip("v:Q", format=".3f")],
            )
        )
        return (
            alt.layer(_area, _rule)
            .resolve_scale(color="independent")
            .properties(width=470, height=230, title=alt.Title(title, subtitle=subtitle))
        )

    _c, _rc = RUN["claim"], RECORD_RUN["claim"]
    _turn = _panel(
        {
            "random 568 of today's notes": RUN["null"]["sub"]["rotation"],
            "same, August's source mix held": RUN["null"]["mix"]["rotation"],
        },
        [{"pair": "Dec · August to today", "v": _c["rotation_deg"]}],
        "The axis turned more than sampling turns it",
        "degrees between the cone's axis then and now",
        [0, 6],
        "How far a random earlier corpus would sit from today's axis, with and without the source mix held",
    )
    _norm = _panel(
        {"random 568 of today's notes": RUN["null"]["sub"]["mean_norm"]},
        [
            {"pair": "August (568)", "v": _c["mean_norm"][0]},
            {"pair": "today (803)", "v": _c["mean_norm"][1]},
        ],
        "The cone's length did not move",
        "‖mean‖, the length of the average note",
        [0.504, 0.517],
        "August's value sits in the middle of what any 568 of today's notes measure",
    )
    _lean = _panel(
        {
            "a random batch of the same size": LEAN["null"],
            "the record's step, random batch": LEAN_RECORD["null"],
        },
        [
            {"pair": f"Aug: the {LEAN_RECORD['k']} new notes", "v": LEAN_RECORD["observed"]},
            {"pair": f"Dec: the {LEAN['k']} new notes", "v": LEAN["observed"]},
        ],
        "Because the new notes lean",
        "degrees between the new notes' mean and the old notes' mean",
        [0, 24],
        "A batch drawn at random from the corpus sits a few degrees off; what was actually saved sits far outside",
    )
    mo.vstack(
        [
            mo.md("## The cone: same length, new lean"),
            mo.md(
                f"The length of the cone is a property of the encoder: August {_c['mean_norm'][0]:.4f}, today "
                f"{_c['mean_norm'][1]:.4f}. Its direction is not frozen. It turned **{_c['rotation_deg']:.1f}°** "
                f"(the record's step turned {_rc['rotation_deg']:.1f}°), and random sampling turns it at most "
                f"{_c['rotation_null_hi']:.1f}°; holding August's source mix barely helps ({_c['rotation_mix_null_hi']:.1f}°). "
                f"The turn is what got saved, not which app it came from: the vectors of the old notes moved the axis "
                f"under a degree, the new notes moved the rest."
            ),
            style(
                alt.vconcat(
                    alt.hconcat(_turn, _norm).resolve_scale(color="independent"), _lean
                ).resolve_scale(color="independent")
            ),
        ]
    )
    return


@app.cell
def _(DIM, GOLD, MUTED, RUN, TEXT, X, alt, mo, pd, r17, style):
    with mo.status.spinner("participation ratio against n"):
        _sizes = [64, 128, 256, 384, 493, 568, 680, 803]
        _ct = pd.DataFrame(r17.curve(X["then"][0], _sizes)).assign(corpus="August (568)")
        _cn = pd.DataFrame(r17.curve(X[r17.NOW_TAG][0], _sizes)).assign(corpus="today (803)")
    _cd = pd.concat([_ct, _cn])
    _cs = alt.Scale(domain=["August (568)", "today (803)"], range=[MUTED, GOLD])
    _band = (
        alt.Chart(_cd)
        .mark_errorband(extent="ci", opacity=0.35)
        .encode(
            x=alt.X(
                "n:Q",
                title="notes in the sample",
                scale=alt.Scale(type="log", base=2, nice=False, domain=[60, 820]),
            ),
            y="pr:Q",
            color=alt.Color("corpus:N", scale=_cs, legend=None),
        )
    )
    _line = (
        alt.Chart(_cd)
        .mark_line(point=True, strokeWidth=2)
        .encode(
            x="n:Q",
            y=alt.Y(
                "mean(pr):Q",
                title="participation ratio (effective dimensions)",
                scale=alt.Scale(zero=False),
            ),
            color=alt.Color(
                "corpus:N", scale=_cs, legend=alt.Legend(title="subsampled from", orient="top-left")
            ),
            tooltip=["corpus:N", "n:Q", alt.Tooltip("mean(pr):Q", format=".1f")],
        )
    )
    _pr_curve = alt.layer(_band, _line).properties(
        width=470,
        height=280,
        title=alt.Title(
            "Still climbing with n, and slower",
            subtitle="20 random subsets per size; band is the spread",
        ),
    )
    _c = RUN["claim"]
    _nd = pd.DataFrame({"v": RUN["null"]["sub"]["pr"], "null": "random 568 of today's notes"})
    _area = (
        alt.Chart(_nd)
        .transform_density(
            "v", groupby=["null"], as_=["v", "density"], extent=[103, 114], steps=200
        )
        .mark_area(opacity=0.75, color=DIM)
        .encode(
            x=alt.X("v:Q", title="participation ratio at n = 568"),
            y=alt.Y("density:Q", axis=None, title=None),
            color=alt.Color(
                "null:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title="chance alone", orient="top-right"),
            ),
        )
    )
    _obs = (
        alt.Chart(pd.DataFrame([{"pair": "August (568)", "v": _c["pr"][0]}]))
        .mark_rule(strokeWidth=3, color=TEXT)
        .encode(x="v:Q", tooltip=[alt.Tooltip("v:Q", format=".1f")])
    )
    _pr_null = alt.layer(_area, _obs).properties(
        width=380,
        height=280,
        title=alt.Title(
            "August's PR is what 568 of today's notes give",
            subtitle=f"observed {_c['pr'][0]:.1f}, chance {_c['pr_null'][0]:.1f} to {_c['pr_null'][1]:.1f}",
        ),
    )
    mo.vstack(
        [
            mo.md("## Participation ratio: still n-limited"),
            mo.md(
                f"The record read 104 as an n-limit, not an encoder ceiling. Today's {_c['n_now']} notes measure "
                f"**{_c['pr'][1]:.1f}** effective dimensions, up from {_c['pr'][0]:.1f}, and the curve from today's corpus is "
                f"still rising at 803. At matched n the August number sits inside today's spread, so the gap is still n."
            ),
            style(alt.hconcat(_pr_curve, _pr_null).resolve_scale(color="independent")),
        ]
    )
    return


@app.cell
def _(mo):
    zcut = mo.ui.slider(1.0, 4.0, step=0.25, value=2.0, label="coherence bar (z)", show_value=True)
    return (zcut,)


@app.cell
def _(DIM, GOLD, MUTED, RUN, TEXT, X, alt, mo, np, pd, r17, style, zcut):
    with mo.status.spinner("resampling today's corpus to August's size for every tag"):
        TAGNULL = r17.tag_resample_null(
            X[r17.NOW_TAG][0], X[r17.NOW_TAG][1]["labels"], RUN["then"]["n"]
        )
    _zt, _zn = RUN["then"]["tags"], RUN["now"]["tags"]
    _rows = []
    for _tag in sorted(set(_zt) | set(_zn)):
        _null = TAGNULL.get(_tag, [])
        _lo, _hi = np.percentile(_null, [2.5, 97.5]) if len(_null) >= 5 else (np.nan, np.nan)
        _a = _zt.get(_tag, {}).get("z")
        _b = _zn.get(_tag, {}).get("z")
        _state = (
            "new tag"
            if _a is None
            else ("outside chance" if (_a < _lo or _a > _hi) else "inside chance")
        )
        _rows.append(
            {
                "tag": _tag,
                "z then": _a if _a is not None else -0.6,
                "z now": _b,
                "lo": _lo,
                "hi": _hi,
                "n then": _zt.get(_tag, {}).get("n", 0),
                "n now": _zn.get(_tag, {}).get("n"),
                "state": _state,
                "crossed": (_a is not None and (_a >= zcut.value) != (_b >= zcut.value)),
            }
        )
    _df = pd.DataFrame(_rows)
    _lim = [
        min(-1.0, float(_df["z then"].min()) - 0.5),
        float(np.nanmax([_df["z now"].max(), _df["z then"].max(), np.nanmax(_df.hi)])) + 1,
    ]
    _x = alt.X("z then:Q", title="z in August (568 notes)", scale=alt.Scale(domain=_lim))
    _y = alt.Y("z now:Q", title="z today (803 notes)", scale=alt.Scale(domain=_lim))
    _diag = (
        alt.Chart(pd.DataFrame({"a": _lim, "b": _lim}))
        .mark_line(stroke=MUTED, strokeDash=[2, 3], strokeWidth=0.8)
        .encode(x="a:Q", y="b:Q")
    )
    _bar = alt.Chart(pd.DataFrame({"v": [zcut.value]}))
    _bars = _bar.mark_rule(stroke=MUTED, strokeDash=[5, 4], strokeWidth=0.8).encode(
        x="v:Q"
    ) + _bar.mark_rule(stroke=MUTED, strokeDash=[5, 4], strokeWidth=0.8).encode(y="v:Q")
    _known = _df[_df.state != "new tag"]
    _null = (
        alt.Chart(_known)
        .mark_rule(stroke=DIM, strokeWidth=5, opacity=0.9)
        .encode(x=alt.X("lo:Q", scale=alt.Scale(domain=_lim)), x2="hi:Q", y="z now:Q")
    )
    _tip = [
        "tag:N",
        alt.Tooltip("z then:Q", format=".2f"),
        alt.Tooltip("z now:Q", format=".2f"),
        "n then:Q",
        "n now:Q",
        "state:N",
    ]
    _ss = alt.Scale(
        domain=["inside chance", "outside chance", "new tag"], range=[MUTED, GOLD, TEXT]
    )
    _pts = (
        alt.Chart(_df)
        .mark_circle(size=70, opacity=0.95)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "state:N",
                scale=_ss,
                legend=alt.Legend(title="August z against chance", orient="bottom-right"),
            ),
            tooltip=_tip,
        )
    )
    _lab = (
        alt.Chart(_df[(_df.state == "outside chance") | (_df.crossed & (_df.state != "new tag"))])
        .mark_text(align="left", dx=7, dy=-4, font="serif", fontSize=11, color=TEXT)
        .encode(x=_x, y=_y, text="tag:N")
    )
    _chart = alt.layer(_null, _diag, _bars, _pts, _lab).properties(
        width=720,
        height=560,
        title=alt.Title(
            "Tag coherence, August against today",
            subtitle="grey bar: the z a tag shows across random 568-note samples of today's corpus (95%); a gold point fell outside it",
        ),
    )
    _out = _df[_df.state == "outside chance"].sort_values("z now")
    _c = RUN["claim"]
    mo.vstack(
        [
            mo.md("## Tags: replicated, with named movers"),
            mo.md(
                f"r = **{_c['tag_r']:.3f}** on {_c['tags_shared']} shared tags (the record's step: 0.984). "
                f"{len(_c['tags_gained'])} tags reached the six-note floor since August "
                f"({', '.join(_c['tags_gained'])}); none were lost. "
                f"{len(_out)} tags sit outside what resampling explains: "
                + ", ".join(
                    f"{r_['tag']} ({r_['z then']:.1f} → {r_['z now']:.1f})"
                    for _, r_ in _out.iterrows()
                )
                + ". New tags sit in the white column at the left edge. The bar slider only moves the threshold the record used to name crossings."
            ),
            zcut,
            style(_chart),
        ]
    )
    return


@app.cell
def _(mo):
    pop = mo.ui.radio(
        ["nearest-neighbor roads", "random roads", "all roads"],
        value="all roads",
        label="road population",
        inline=True,
    )
    return (pop,)


@app.cell
def _(DIM, GOLD, PAST, RUN, alt, mo, np, pd, pop, style):
    _pv = RUN["null"]["paving"]
    _kind = _pv["kind"]
    _sel = {
        "nearest-neighbor roads": _kind == "nn",
        "random roads": _kind == "random",
        "all roads": np.ones(len(_kind), bool),
    }[pop.value]
    _gain = _pv["gain"][_sel]
    _ng = _pv["null_gain"][:, _sel]
    _bins = np.linspace(-0.005, 0.06, 27)
    _hr, _ = np.histogram(_gain, _bins)
    _hn = np.stack([np.histogram(g, _bins)[0] for g in _ng])
    _mid = (_bins[:-1] + _bins[1:]) / 2
    _hd = pd.DataFrame(
        {
            "gain": _mid,
            "real": _hr / max(1, _hr.sum()),
            "lo": np.percentile(_hn, 2.5, 0) / max(1, _sel.sum()),
            "hi": np.percentile(_hn, 97.5, 0) / max(1, _sel.sum()),
            "null_med": np.median(_hn, 0) / max(1, _sel.sum()),
        }
    )
    _x = alt.X(
        "gain:Q",
        title="minimum support gained by a road, August to today (cosine)",
        axis=alt.Axis(values=[0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06], format=".2f"),
    )
    _band = (
        alt.Chart(_hd.assign(what="random growth of the same size (95%)"))
        .mark_area(opacity=0.8, interpolate="step-after")
        .encode(
            x=_x,
            y=alt.Y(
                "lo:Q",
                title="share of roads",
                axis=alt.Axis(format="%"),
                scale=alt.Scale(type="symlog", constant=0.01),
            ),
            y2="hi:Q",
            color=alt.Color(
                "what:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title="chance alone", orient="top-right"),
            ),
        )
    )
    _real = (
        alt.Chart(_hd.assign(what="what the real growth did"))
        .mark_line(interpolate="step-after", strokeWidth=2.4)
        .encode(
            x=_x,
            y="real:Q",
            color=alt.Color(
                "what:N",
                scale=alt.Scale(range=[GOLD]),
                legend=alt.Legend(title="observed", orient="top-left"),
            ),
            tooltip=[
                alt.Tooltip("gain:Q", format=".3f"),
                alt.Tooltip("real:Q", format=".1%", title="share of roads"),
                alt.Tooltip("null_med:Q", format=".1%", title="random growth median"),
            ],
        )
    )
    _hist = (
        alt.layer(_band, _real)
        .resolve_scale(color="independent")
        .properties(
            width=520,
            height=300,
            title=alt.Title(
                "Gain per road",
                subtitle=f"{int(_sel.sum())} roads chosen from August's notes alone; same roads read before and after",
            ),
        )
    )
    _share_real = float((_gain > 1e-6).mean())
    _share_null = (_ng > 1e-6).mean(1)
    _sd = pd.DataFrame({"v": _share_null, "what": "random growth of the same size"})
    _sarea = (
        alt.Chart(_sd)
        .transform_density("v", groupby=["what"], as_=["v", "density"], extent=[0.1, 0.7])
        .mark_area(opacity=0.8)
        .encode(
            x=alt.X(
                "v:Q",
                title="share of roads that gained anything",
                axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0.1, 0.7]),
            ),
            y=alt.Y("density:Q", axis=None),
            color=alt.Color(
                "what:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title="chance alone", orient="top-right"),
            ),
        )
    )
    _srule = (
        alt.Chart(pd.DataFrame({"v": [_share_real], "what": ["what the real growth did"]}))
        .mark_rule(strokeWidth=3)
        .encode(
            x="v:Q",
            color=alt.Color(
                "what:N",
                scale=alt.Scale(range=[GOLD]),
                legend=alt.Legend(title="observed", orient="top-left"),
            ),
            tooltip=[alt.Tooltip("v:Q", format=".1%")],
        )
    )
    _share = (
        alt.layer(_sarea, _srule)
        .resolve_scale(color="independent")
        .properties(
            width=360,
            height=300,
            title=alt.Title(
                "Share of roads that gained",
                subtitle=f"real {_share_real:.0%}; random growth {np.percentile(_share_null, 2.5):.0%} to {np.percentile(_share_null, 97.5):.0%}",
            ),
        )
    )
    _c = RUN["claim"]
    _bk = _c["road_gain_by_kind"]
    _nnk, _rk = _bk["nn"], _bk["random"]
    mo.vstack(
        [
            mo.md("## The roads: growth paves where it is already dense"),
            mo.md(
                f"A road is the slerp arc between two notes, read at 39 stops; its support is how close the nearest real "
                f"note comes to each stop. Today, {_c['below_background'][1]:.0%} of {len(RUN['now']['roads']['pairs'])} roads dip "
                f"below the corpus background anywhere (August: {_c['below_background'][0]:.0%}). To ask whether growth paved "
                f"them, the roads are chosen from August's notes alone (August's nearest-neighbor pairs and random pairs of "
                f"August notes) and read with August's notes and with today's. Pooled, the mean gain "
                f"{_c['road_mean_gain']:.4f} sits at the top edge of random growth "
                f"({_c['road_mean_gain_null'][0]:.4f}–{_c['road_mean_gain_null'][1]:.4f}), but the two populations disagree: "
                f"**{_nnk['share']:.0%}** of the {_nnk['roads']} short roads between August neighbors gained, against "
                f"{_nnk['share_null'][0]:.0%}–{_nnk['share_null'][1]:.0%} from {int((~PAST).sum())} random notes, while only "
                f"**{_rk['share']:.0%}** of the {_rk['roads']} random roads gained, against "
                f"{_rk['share_null'][0]:.0%}–{_rk['share_null'][1]:.0%}. The new notes pave the dense country more than chance "
                f"and the long crossings less. Toggle the population to see each."
            ),
            pop,
            style(alt.hconcat(_hist, _share).resolve_scale(color="independent")),
        ]
    )
    return


@app.cell
def _(DIM, GOLD, MUTED, RUN, X, alt, mo, np, pd, r17, style):
    with mo.status.spinner("random growth along the two fig-05 roads"):
        _Xn, _mn = X[r17.NOW_TAG]
        _rng = np.random.default_rng(11)
        _rows, _null = [], []
        for _key, _label in (
            ("related", "interview video → NeetCode interview"),
            ("unrelated", "interview video → brain-heatmap reel"),
        ):
            for _when, _run in (("August", RUN["then"]), ("today", RUN["now"])):
                _nm = _run["roads"]["named"].get(_key)
                if _nm:
                    for _k, _v in enumerate(_nm["support"][1:-1], 1):
                        _rows.append({"road": _label, "when": _when, "t": _k / 40, "support": _v})
            _i, _j = (
                _mn["names"].index(r17.PAIR_A),
                _mn["names"].index(
                    r17.PAIR_B_RELATED if _key == "related" else r17.PAIR_B_UNRELATED
                ),
            )
            _sup = r17.slerp_stops(_Xn[_i], _Xn[_j], np.linspace(0, 1, 41)) @ _Xn.T
            _sup[:, [_i, _j]] = -1
            _draws = []
            for _ in range(200):
                _keep = np.zeros(len(_Xn), bool)
                _keep[_rng.choice(len(_Xn), size=RUN["then"]["n"], replace=False)] = True
                _draws.append(np.where(_keep, _sup, -1).max(1)[1:-1])
            _draws = np.asarray(_draws)
            for _k in range(39):
                _null.append(
                    {
                        "road": _label,
                        "t": (_k + 1) / 40,
                        "lo": float(np.percentile(_draws[:, _k], 2.5)),
                        "hi": float(np.percentile(_draws[:, _k], 97.5)),
                        "what": "a random 568-note past (95%)",
                    }
                )
    _rd, _nd = pd.DataFrame(_rows), pd.DataFrame(_null)
    _x = alt.X("t:Q", title="stop along the road (t)")

    def _one(label):
        _band = (
            alt.Chart(_nd[_nd.road == label])
            .mark_area(opacity=0.8)
            .encode(
                x=_x,
                y=alt.Y(
                    "lo:Q",
                    title="support (cosine of nearest note)",
                    scale=alt.Scale(domain=[0.38, 0.72]),
                ),
                y2="hi:Q",
                color=alt.Color(
                    "what:N",
                    scale=alt.Scale(range=[DIM]),
                    legend=alt.Legend(title="chance alone", orient="bottom-left"),
                ),
            )
        )
        _ln = (
            alt.Chart(_rd[_rd.road == label])
            .mark_line(strokeWidth=2.2)
            .encode(
                x=_x,
                y="support:Q",
                color=alt.Color(
                    "when:N",
                    scale=alt.Scale(domain=["August", "today"], range=[MUTED, GOLD]),
                    legend=alt.Legend(title="observed", orient="bottom-right"),
                ),
                strokeDash=alt.StrokeDash(
                    "when:N",
                    scale=alt.Scale(domain=["August", "today"], range=[[5, 3], [1, 0]]),
                    legend=None,
                ),
                tooltip=[
                    "when:N",
                    alt.Tooltip("t:Q", format=".3f"),
                    alt.Tooltip("support:Q", format=".3f"),
                ],
            )
        )
        return (
            alt.layer(_band, _ln)
            .resolve_scale(color="independent")
            .properties(width=520, height=260, title=label)
        )

    _ch = alt.hconcat(*[_one(l_) for l_ in _rd.road.unique()]).resolve_scale(color="independent")
    _c_n = RUN["now"]["n"] - RUN["then"]["n"]
    _mins = {k: min(v["support"]) for k, v in RUN["now"]["roads"]["named"].items()}
    _mint = {k: min(v["support"]) for k, v in RUN["then"]["roads"]["named"].items()}
    mo.vstack(
        [
            mo.md("## The two roads the record walked"),
            mo.md(
                f"The record's fig-05 roads, minimum support over all 41 stops (the record's measure), August → today: related {_mint['related']:.3f} → {_mins['related']:.3f}, "
                f"unrelated {_mint['unrelated']:.3f} → {_mins['unrelated']:.3f}. The grey band is today's corpus with "
                f"{_c_n} random notes taken away, so it is where August would sit had growth been random. Where August's dashed "
                f"line sits inside the band, the real growth did what random growth does; where it rides at today's line, the "
                f"notes answering those stops were already there in August."
            ),
            style(_ch),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
