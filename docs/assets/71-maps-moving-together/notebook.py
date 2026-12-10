"""E71, re-asked: do maps moving together still beat every averaged family, on the record's
frames recomputed and altered, and on a fresh sample when its CUDA pass lands?

Reads only statistics already on disk (~/.ytk/taste-test, its s72 altered sets) and the
caches written by scripts/replicate/71_maps_together.py under
~/.ytk/replications/71-maps-moving-together/.

    uv run --group figures marimo edit docs/assets/71-maps-moving-together/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E71 · maps moving together, then and now",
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

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, DIM, GOLD, MUTED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "r71", REPO / "scripts" / "replicate" / "71_maps_together.py"
    )
    r71 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(r71)
    # the frame map inlines 417 thumbnails per view
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        Counter,
        DIM,
        GOLD,
        MUTED,
        TEXT,
        alt,
        json,
        mo,
        np,
        pd,
        r71,
        saturated_magma,
        to_hex,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Maps moving together, then and now

    **The claim (section 71, November 22).** Keep every one of 22 measurements as a map of the
    frame and read how the maps move together (the correlation of every pair across all pixels).
    That reading *holds a frame with its own item* 63% of the time against 51% for the best
    averaged family (layout), and it *follows subject* (shares neighbors with the pooled image
    model) 0.10, half of the image model's early layers (0.19). Scale barely matters from 1x to 16x.

    **Re-asked here.** The test set is frozen: 417 frames from 50 items, and no newer set of
    frames has ever been measured this way. So "now" is every sibling that exists: the
    statistics recomputed later by the one-pass script, and the same frames altered three ways
    for section 72 (saved again as JPEG at quality 40, half size, cropped to the central 90%),
    each with every family recomputed. A truly new sample (50 posts from the December 7 /pairs
    sitting, frames already copied) waits for its CUDA pass and joins this page by itself when
    the file appears. Every difference is drawn inside the spread a different draw of 50 items
    gives (dim).
    """)
    return


@app.cell
def _(BG, DIM, GOLD, MUTED, TEXT, r71, saturated_magma, to_hex):
    SETS = list(r71.available())
    _m = saturated_magma()
    _pal = {
        "the record, Nov 22": GOLD,
        "recomputed, one-pass script": TEXT,
        "saved again, JPEG q40": to_hex(_m(0.30)),
        "half size": to_hex(_m(0.50)),
        "cropped to central 90%": to_hex(_m(0.68)),
        "fresh sample (CUDA pass)": to_hex(_m(0.97)),
    }
    SET_COLOR = {k: _pal[k] for k in SETS}
    RAMP = [to_hex(_m(x)) for x in (0.3, 0.48, 0.64, 0.8, 0.96)]

    def house(chart):
        return (
            chart.properties(background=BG)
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
            .configure_title(color=TEXT, font="serif", fontSize=14, anchor="start")
            .configure_legend(
                labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif"
            )
            .configure_view(stroke=None)
        )

    return RAMP, SETS, SET_COLOR, house


@app.cell
def _(SETS, mo, r71):
    with mo.status.spinner("measuring every family on every set"):
        PF = {k: r71.per_frame(k) for k in SETS}
        CLAIMS = {k: {rd: r71.claim(k, rd, PF[k]) for rd in r71.READINGS} for k in SETS}
    return CLAIMS, PF


@app.cell
def _(CLAIMS, mo, pd):
    def _row(name, c):
        return {
            "frames": name,
            "holds": "yes" if c["holds"] else "NO",
            "maps together, holds together": f"{c['maps_holds']:.3f}",
            "best averaged family": c["best_averaged"].replace("_", " "),
            "its holds together": f"{c['best_averaged_holds']:.3f}",
            "gap": f"{c['gap']:+.3f}",
            "maps, follows subject": f"{c['maps_subject']:.3f}",
            "image model Gram 9, follows subject": f"{c['gram9_subject']:.3f}",
            "1x minus 16x": f"{c['scale_1_vs_16']:+.3f}",
            "render vs type / render vs live": " / ".join(
                f"{v:.2f}" for v in c["matrix_distance"].values()
            )
            or "n/a",
        }

    _rows = [
        {
            "frames": "the README, Nov 22",
            "holds": "yes",
            "maps together, holds together": "0.63",
            "best averaged family": "layout",
            "its holds together": "0.51",
            "gap": "+0.12",
            "maps, follows subject": "0.10",
            "image model Gram 9, follows subject": "0.19",
            "1x minus 16x": "barely",
            "render vs type / render vs live": "0.30 / 0.27",
        }
    ] + [_row(k, c["whole frame"]) for k, c in CLAIMS.items()]
    mo.vstack(
        [
            mo.md("## The verdict on each set of frames"),
            mo.md(
                "<span style='color:#9a968f'>`claim()` in `scripts/replicate/71_maps_together.py` "
                "is the record's verdict as a function: it holds when the whole-frame maps reading "
                "holds together better than the best averaged family *and* follows subject less than "
                "the image model's patch Gram at depth 9. Matrix distances are the record's three "
                "hand-picked frames, averaged over the full 22 x 22 matrix as the record did.</span>"
            ),
            mo.ui.table(pd.DataFrame(_rows), selection=None, show_column_summaries=False),
        ]
    )
    return


@app.cell
def _(mo, r71):
    reading = mo.ui.radio(
        list(r71.READINGS), value="whole frame", label="maps reading", inline=True
    )
    return (reading,)


@app.cell
def _(CLAIMS, PF, SETS, SET_COLOR, alt, house, mo, np, pd, r71, reading):
    _rec = SETS[0]
    _pf = PF[_rec]
    _fams = [k for k in _pf["holds"] if k != "image model, pooled"]
    _order = sorted(_fams, key=lambda k: -CLAIMS[_rec]["whole frame"]["holds_by_family"][k])
    _null_rows = []
    for _k in _fams:
        _h = _pf["holds"][_k]
        _b = r71.item_bootstrap(_pf, lambda idx, h=_h: h[idx].mean(), draws=400)
        _null_rows += [{"family": _k, "holds": float(v)} for v in _b]
    _shuf = r71.shuffle_null(_pf, f"maps together, {reading.value}", draws=600)
    _null_rows += [{"family": "shuffled item labels", "holds": float(v)} for v in _shuf]
    _obs = pd.DataFrame(
        [
            {"family": _k, "holds": CLAIMS[s]["whole frame"]["holds_by_family"][_k], "set": s}
            for s in SETS
            for _k in _fams
        ]
    )
    _y = alt.Y(
        "family:N",
        sort=[*_order, "shuffled item labels"],
        title=None,
        axis=alt.Axis(labelFontSize=11, labelExpr="replace(datum.label, /_/g, ' ')"),
    )
    _null = (
        alt.Chart(pd.DataFrame(_null_rows))
        .mark_tick(color="#3a3a42", thickness=1.5, size=16, opacity=0.35)
        .encode(
            x=alt.X(
                "holds:Q",
                title="holds together: share of a frame's 5 nearest from its own item",
                scale=alt.Scale(domain=[0, 0.9]),
            ),
            y=_y,
        )
    )
    _ring_rec = (
        alt.Chart(_obs[_obs.set == _rec])
        .mark_circle(size=230, filled=False, strokeWidth=2.2, color=SET_COLOR[_rec])
        .encode(x="holds:Q", y=_y)
    )
    _dots = (
        alt.Chart(_obs[_obs.set != _rec])
        .mark_circle(size=60, opacity=0.95)
        .encode(
            x="holds:Q",
            y=_y,
            color=alt.Color(
                "set:N",
                scale=alt.Scale(domain=SETS, range=[SET_COLOR[s] for s in SETS]),
                legend=alt.Legend(
                    title="frames (the record: gold ring)", orient="bottom-right", symbolSize=120
                ),
            ),
            tooltip=["family", "set", alt.Tooltip("holds:Q", format=".3f")],
        )
    )
    _hl = (
        alt.Chart(pd.DataFrame({"family": [f"maps together, {reading.value}"]}))
        .mark_rect(color="#f2b950", opacity=0.10)
        .encode(y=_y)
    )
    LADDER = house(
        (_hl + _null + _ring_rec + _dots).properties(
            width=760,
            height=640,
            title="Every family on every set; dim ticks are 400 redraws of the 50 items on the record",
        )
    )
    _ = np
    mo.vstack(
        [
            mo.md("## Every family, every set"),
            mo.md(
                "<span style='color:#9a968f'>Each row is one family of section 70 and 71. Dim ticks: "
                "the record's value when the 50 items are redrawn with replacement, the spread one "
                "more sample would give. Bottom row: the highlighted maps reading with its item "
                "labels shuffled, what holding together is by chance. The altered sets sit inside "
                "the record's spread on almost every row.</span>"
            ),
            reading,
            mo.ui.altair_chart(LADDER, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(CLAIMS, DIM, PF, SETS, SET_COLOR, alt, house, mo, pd, r71, reading):
    _rec = SETS[0]
    _pf = PF[_rec]
    _c = CLAIMS[_rec][reading.value]
    _m = _pf["holds"][f"maps together, {reading.value}"]
    _best = _pf["holds"][_c["best_averaged"]]
    _gap = r71.item_bootstrap(_pf, lambda idx: _m[idx].mean() - _best[idx].mean())
    _ms = _pf["subject"][f"maps together, {reading.value}"]
    _gs = _pf["subject"]["image model, patch Gram, depth 9"]
    _sgap = r71.item_bootstrap(_pf, lambda idx: _ms[idx].mean() - _gs[idx].mean())
    _sc = _pf["holds"]["maps together, blurred 16x"]
    _w = _pf["holds"]["maps together, whole frame"]
    _scl = r71.item_bootstrap(_pf, lambda idx: _w[idx].mean() - _sc[idx].mean())
    _null = pd.DataFrame(
        [{"q": "1 · maps minus best averaged, holds together", "v": v} for v in _gap]
        + [{"q": "2 · maps minus image model Gram 9, follows subject", "v": v} for v in _sgap]
        + [{"q": "3 · whole frame minus blurred 16x, holds together", "v": v} for v in _scl]
    )
    _obs = pd.DataFrame(
        [
            {
                "q": "1 · maps minus best averaged, holds together",
                "v": CLAIMS[s][reading.value]["gap"],
                "set": s,
            }
            for s in SETS
        ]
        + [
            {
                "q": "2 · maps minus image model Gram 9, follows subject",
                "v": CLAIMS[s][reading.value]["maps_subject"]
                - CLAIMS[s][reading.value]["gram9_subject"],
                "set": s,
            }
            for s in SETS
        ]
        + [
            {
                "q": "3 · whole frame minus blurred 16x, holds together",
                "v": CLAIMS[s][reading.value]["scale_1_vs_16"],
                "set": s,
            }
            for s in SETS
        ]
    )

    def _one(q):
        _d = (
            alt.Chart(_null[_null.q == q])
            .transform_density("v", as_=["v", "density"], extent=[-0.25, 0.3], steps=200)
            .mark_area(color=DIM, opacity=0.85)
            .encode(
                x=alt.X(
                    "v:Q",
                    title="difference",
                    scale=alt.Scale(domain=[-0.25, 0.3]),
                    axis=alt.Axis(tickCount=12, format="+.2f"),
                ),
                y=alt.Y("density:Q", title=None, axis=None),
            )
        )
        _zero = (
            alt.Chart(pd.DataFrame({"v": [0]}))
            .mark_rule(color="#6a6a74", strokeDash=[4, 3])
            .encode(x="v:Q")
        )
        _r = (
            alt.Chart(_obs[_obs.q == q])
            .mark_rule()
            .encode(
                x="v:Q",
                strokeWidth=alt.condition(f"datum.set == '{SETS[0]}'", alt.value(6), alt.value(2)),
                color=alt.Color(
                    "set:N",
                    scale=alt.Scale(domain=SETS, range=[SET_COLOR[s] for s in SETS]),
                    legend=alt.Legend(title="frames", orient="right"),
                ),
                tooltip=["set", alt.Tooltip("v:Q", format="+.3f")],
            )
        )
        return (_d + _zero + _r).properties(width=760, height=110, title=q)

    _ci = lambda a: (
        f"{a.mean():+.3f}, 95% of redraws {sorted(a)[int(0.025 * len(a))]:+.3f} to {sorted(a)[int(0.975 * len(a))]:+.3f}"
    )

    def _clauses(pf, c):
        return [
            pf["holds"][f"maps together, {reading.value}"] - pf["holds"][c["best_averaged"]],
            pf["subject"][f"maps together, {reading.value}"]
            - pf["subject"]["image model, patch Gram, depth 9"],
            pf["holds"]["maps together, whole frame"] - pf["holds"]["maps together, blurred 16x"],
        ]

    # same 417 frames on every altered set: the paired change is the drift, the item redraw its null
    _qr = _clauses(_pf, _c)
    _drift = []
    for _s in SETS[1:]:
        if len(PF[_s]["item"]) != len(_pf["item"]) or (PF[_s]["item"] != _pf["item"]).any():
            continue
        _qs = _clauses(PF[_s], CLAIMS[_s][reading.value])
        _row = {"set": _s}
        for _n, _a, _b in zip(("clause 1", "clause 2", "clause 3"), _qs, _qr, strict=True):
            _d = _a - _b
            _bs = r71.item_bootstrap(_pf, lambda idx, d=_d: d[idx].mean(), draws=1000)
            _lo, _hi = sorted(_bs)[25], sorted(_bs)[974]
            _row[_n] = f"{_d.mean():+.3f} [{_lo:+.3f}, {_hi:+.3f}]" + (
                "" if _lo <= 0 <= _hi else "  moved"
            )
        _drift.append(_row)
    mo.vstack(
        [
            mo.md("## The three clauses, each inside its own null"),
            mo.md(
                f"<span style='color:#9a968f'>Dim: the record's difference when the 50 items are redrawn "
                f"(2000 draws, paired, so both families see the same redraw). A clause is real when the "
                f"dim hill sits clear of the dashed zero; a line outside the hill is farther than another draw of 50 items would move it. "
                f"Reading: <b>{reading.value}</b>. Clause 1 {_ci(_gap)}. Clause 2 {_ci(_sgap)}. "
                f"Clause 3 {_ci(_scl)}.</span>"
            ),
            mo.ui.altair_chart(
                house(
                    alt.vconcat(*[_one(q) for q in _null.q.unique()]).resolve_scale(color="shared")
                ),
                chart_selection=False,
                legend_selection=False,
            ),
            mo.md(
                "<span style='color:#9a968f'>The hill above is the spread a new draw of items would give. "
                "The altered sets are the same 417 frames, so whether altering them changed a clause is "
                "a paired question: each clause's change from the record, frame by frame, with 95% of "
                "1000 item redraws of that change. <b>moved</b> marks a change whose redraws exclude zero. "
                "A change can be real and still leave the verdict standing.</span>"
            ),
            mo.ui.table(pd.DataFrame(_drift), selection=None, show_column_summaries=False)
            if _drift
            else mo.md(""),
        ]
    )
    return


@app.cell
def _(json, np, pd, r71):
    _f = r71.REPL / "thumbs.json"
    THUMBS = json.loads(_f.read_text()) if _f.exists() else {}
    _f = r71.REPL / "layouts.json"
    LAYOUTS = json.loads(_f.read_text()) if _f.exists() else {}
    # dates come from the vault map rows that share an item's url
    _gal = r71.REPL.parent / "32-galaxy" / "map-2026-12-aug-themes.json"
    _dates = (
        {p.get("u"): p.get("d") for p in json.loads(_gal.read_text())["points"] if p.get("u")}
        if _gal.exists()
        else {}
    )
    _frames = json.loads((r71.T / "frames.json").read_text())
    _rows = []
    for _i, _o in enumerate(r71.order("the record, Nov 22")):
        _it = _frames[_o["item"]]
        _u = _it.get("url", "")
        _rows.append(
            {
                "i": _i,
                "name": _o["name"],
                "item": _o["item"],
                "title": _it.get("title") or _o["item"],
                "source": _o["kind"],
                "date": _dates.get(_u) or _dates.get(_u.rstrip("/")) or "no date on its map row",
                "at": f"{_o['t']:.0f} s" if _o.get("t") is not None else "",
                "image": THUMBS.get(_o["name"]),
            }
        )
    META = pd.DataFrame(_rows)
    _ = np
    return LAYOUTS, META


@app.cell
def _(LAYOUTS, SETS, mo):
    _now = [s for s in SETS[1:] if not s.startswith("fresh")]
    now_pick = mo.ui.dropdown(_now, value=_now[-1] if _now else None, label="now")
    map_reading = mo.ui.dropdown(
        list(LAYOUTS) or ["whole frame"], value="whole frame", label="maps reading"
    )
    return map_reading, now_pick


@app.cell
def _(LAYOUTS, META, PF, RAMP, SETS, alt, map_reading, mo, now_pick, np, pd):
    if not LAYOUTS:
        FRAMEMAP, MOVED, NULL_MOVED = None, None, None
    else:
        _L = LAYOUTS[map_reading.value]
        _a = np.asarray(_L["sets"][SETS[0]])
        _b = np.asarray(_L["sets"][now_pick.value])
        MOVED = np.linalg.norm(_a - _b, axis=1)
        NULL_MOVED = np.concatenate(
            [np.linalg.norm(_a - np.asarray(s), axis=1) for s in _L["seeds"][1:]]
        )
        _df = META.copy()
        _df["ax"], _df["ay"] = _a[:, 0], _a[:, 1]
        _df["bx"], _df["by"] = _b[:, 0], _b[:, 1]
        _key = f"maps together, {map_reading.value}"
        _df["own_then"] = PF[SETS[0]]["holds"][_key]
        _df["own_now"] = PF[now_pick.value]["holds"][_key]
        _df["moved"] = MOVED
        _tm = alt.param(
            name="tmix",
            value=0.0,
            bind=alt.binding_range(min=0, max=1, step=0.01, name="then → now "),
        )
        _hover = alt.selection_point(on="pointerover", fields=["item"], empty=False)
        _base = alt.Chart(_df).transform_calculate(
            x="datum.ax + tmix * (datum.bx - datum.ax)",
            y="datum.ay + tmix * (datum.by - datum.ay)",
            own="datum.own_then + tmix * (datum.own_now - datum.own_then)",
        )
        _all = np.vstack([_a, _b])
        _lo, _hi = _all.min(0) - 0.08, _all.max(0) + 0.08
        _enc = {
            "x": alt.X("x:Q", axis=None, scale=alt.Scale(domain=[float(_lo[0]), float(_hi[0])])),
            "y": alt.Y("y:Q", axis=None, scale=alt.Scale(domain=[float(_lo[1]), float(_hi[1])])),
        }
        _tip = [
            alt.Tooltip("title:N"),
            alt.Tooltip("source:N"),
            alt.Tooltip("date:N", title="saved"),
            alt.Tooltip("at:N", title="frame at"),
            alt.Tooltip("own_then:Q", title="own item, then", format=".0%"),
            alt.Tooltip("own_now:Q", title="own item, now", format=".0%"),
            alt.Tooltip("moved:Q", title="moved (map units)", format=".2f"),
            alt.Tooltip("image:N"),
        ]
        _pts = _base.mark_circle(size=110, stroke="#08080a", strokeWidth=0.5).encode(
            **_enc,
            color=alt.Color(
                "own:Q",
                scale=alt.Scale(range=RAMP, domain=[0, 1]),
                legend=alt.Legend(
                    title="share of its 5 nearest from its own item",
                    orient="bottom-left",
                    gradientLength=220,
                    format=".0%",
                ),
            ),
            opacity=alt.condition(_hover, alt.value(1), alt.value(0.88)),
            tooltip=_tip,
        )
        _item = (
            _base.mark_line(strokeWidth=1.2, color="#eceae7", opacity=0.7)
            .transform_filter(_hover)
            .encode(**_enc, detail="item:N", order="i:Q")
        )
        _ring = (
            _base.mark_circle(size=240, filled=False, stroke="#eceae7", strokeWidth=1.4)
            .encode(**_enc, opacity=alt.condition(_hover, alt.value(1), alt.value(0)), tooltip=_tip)
            .add_params(_hover)
        )
        FRAMEMAP = (
            alt.layer(_item, _pts, _ring)
            .add_params(_tm)
            .properties(width=820, height=820, background="#08080a")
            .configure_view(stroke=None)
            .configure_legend(
                labelColor="#eceae7",
                titleColor="#9a968f",
                labelFont="serif",
                titleFont="serif",
                fillColor="#08080a",
                titleLimit=400,
            )
        )
    _ = pd
    return FRAMEMAP, MOVED, NULL_MOVED


@app.cell
def _(DIM, FRAMEMAP, GOLD, MOVED, NULL_MOVED, alt, house, map_reading, mo, now_pick, np, pd):
    if FRAMEMAP is None:
        _view = mo.md("_No layouts yet: run `scripts/replicate/71_maps_together.py layouts`._")
    else:
        _nd = pd.DataFrame({"moved": NULL_MOVED, "kind": "reseed the record (4 seeds)"})
        _od = pd.DataFrame({"moved": MOVED, "kind": f"record to {now_pick.value}"})
        _dist = (
            alt.Chart(pd.concat([_nd, _od]))
            .transform_density(
                "moved", groupby=["kind"], as_=["moved", "density"], extent=[0, 2.5], steps=200
            )
            .mark_area(opacity=0.75)
            .encode(
                x=alt.X(
                    "moved:Q", title="how far a frame moves on the map (map units, unit spread)"
                ),
                y=alt.Y("density:Q", title=None, axis=None, stack=None),
                color=alt.Color(
                    "kind:N",
                    scale=alt.Scale(
                        domain=["reseed the record (4 seeds)", f"record to {now_pick.value}"],
                        range=[DIM, GOLD],
                    ),
                    legend=alt.Legend(title=None, orient="top-right"),
                ),
            )
            .properties(width=380, height=200, title="Movement, against a reseed alone")
        )
        _view = mo.hstack(
            [
                mo.ui.altair_chart(FRAMEMAP, chart_selection=False, legend_selection=False),
                mo.vstack(
                    [
                        mo.ui.altair_chart(
                            house(_dist), chart_selection=False, legend_selection=False
                        ),
                        mo.md(
                            f"<span style='color:#9a968f'>Median move record to <b>{now_pick.value}</b>: "
                            f"<b>{np.median(MOVED):.2f}</b>; a reseed of the same record moves a frame "
                            f"<b>{np.median(NULL_MOVED):.2f}</b> (median). Each layout is fit on its own "
                            f"and turned onto the record's, so both arms carry the same refit noise.</span>"
                        ),
                    ]
                ),
            ],
            align="start",
            gap=2,
        )
    mo.vstack(
        [
            mo.md("## The frames, on the maps reading"),
            mo.md(
                "<span style='color:#9a968f'>Every point is one of the 417 frames, placed by how its 22 maps "
                "move together (UMAP). Color: how many of its 5 nearest frames come from its own item. Hover a "
                "frame to see it and to draw a line through its siblings. The slider under the map runs in the "
                "browser and moves every frame from the record to the altered set.</span>"
            ),
            mo.hstack([now_pick, map_reading], justify="start", gap=2),
            _view,
        ]
    )
    return


@app.cell
def _(META, mo, r71):
    _opts = {}
    for _r in META.itertuples():
        _lab = r71.PICKS.get(_r.name)
        _k = (
            f"{_lab} · {_r.title[:60]}"
            if _lab
            else f"{_r.title[:60]} · frame {_r.name.split('_')[-1][:2]}"
        )
        _opts[_k] = _r.i
    _first = next(k for k in _opts if k.startswith("a render on black"))
    frame_pick = mo.ui.dropdown(_opts, value=_first, label="frame", searchable=True)
    return (frame_pick,)


@app.cell
def _(META, PF, RAMP, SETS, alt, frame_pick, house, mo, now_pick, np, pd, r71):
    _i = frame_pick.value
    _names = r71.MAPS_NAMES

    def _long(m, which):
        return [
            {"a": _names[p], "b": _names[q], "r": float(m[p, q]), "which": which}
            for p in range(len(_names))
            for q in range(len(_names))
        ]

    _then = r71.matrix(PF[SETS[0]]["tg"][_i])
    _now = r71.matrix(PF[now_pick.value]["tg"][_i])
    _df = pd.DataFrame(_long(_then, "then: the record") + _long(_now, f"now: {now_pick.value}"))

    def _heat(which, title):
        return (
            alt.Chart(_df[_df.which == which])
            .mark_rect()
            .encode(
                x=alt.X(
                    "a:N", sort=_names, title=None, axis=alt.Axis(labelAngle=-50, labelFontSize=9)
                ),
                y=alt.Y("b:N", sort=_names, title=None, axis=alt.Axis(labelFontSize=9)),
                color=alt.Color(
                    "r:Q",
                    scale=alt.Scale(range=RAMP, domain=[-1, 1]),
                    legend=alt.Legend(
                        title="correlation of two maps", orient="bottom", gradientLength=260
                    ),
                ),
                tooltip=["a", "b", alt.Tooltip("r:Q", format="+.2f")],
            )
            .properties(width=360, height=360, title=title)
        )

    _row = META.iloc[_i]
    _img = (
        mo.Html(f"<img src='{_row.image}' style='max-width:340px;border:1px solid #2e2e36'/>")
        if _row.image
        else mo.md("")
    )
    _delta = float(np.abs(_then - _now).mean())
    mo.vstack(
        [
            mo.md("## One frame's maps, moving together"),
            mo.md(
                "<span style='color:#9a968f'>The 22 x 22 matrix the reading is made of, on the record and on the "
                "chosen altered set. Pick any frame by its title; the three frames of the record's first figure come "
                f"first. Mean change between the two matrices: <b>{_delta:.3f}</b>.</span>"
            ),
            frame_pick,
            mo.hstack(
                [
                    mo.vstack(
                        [
                            _img,
                            mo.md(
                                f"<span style='color:#9a968f'>{_row.title}<br>{_row.source} · {_row.date}{(' · at ' + _row['at']) if _row['at'] else ''}</span>"
                            ),
                        ]
                    ),
                    mo.ui.altair_chart(
                        house(
                            alt.hconcat(
                                _heat("then: the record", "then: the record"),
                                _heat(f"now: {now_pick.value}", f"now: {now_pick.value}"),
                            )
                        ),
                        chart_selection=False,
                        legend_selection=False,
                    ),
                ],
                align="start",
                gap=2,
            ),
        ]
    )
    return


@app.cell
def _(Counter, json, mo, pd, r71):
    _log = [
        json.loads(l)
        for l in (r71.CONTENT / "pairs/answers.jsonl").read_text().splitlines()
        if l.strip()
    ]
    _days = Counter(a["at"][:10] for a in _log)
    _choices = Counter(a["choice"] for a in _log)
    _fresh = r71.REPL / "fresh/order.json"
    _fo = json.loads(_fresh.read_text()) if _fresh.exists() else []
    _measured = "fresh sample (CUDA pass)" in r71.available()
    mo.vstack(
        [
            mo.md("## What the /pairs sittings recorded since"),
            mo.md(
                f"<span style='color:#9a968f'>{len(_log)} answers on posts, all from "
                f"{', '.join(f'{d} ({n})' for d, n in sorted(_days.items()))}: "
                f"{', '.join(f'{k} {v}' for k, v in _choices.most_common())}. They judge which of two posts "
                f"on one subject is kept for how it looks; none of those posts is among the 417 frames, so "
                f"they cannot score this reading yet. They do give it a fresh sample: "
                f"{len({o['item'] for o in _fo})} of the judged posts, {len(_fo)} stored frames, copied to "
                f"<code>~/.ytk/replications/71-maps-moving-together/fresh/</code>. "
                + (
                    "<b>Its CUDA pass has landed and it is a set above.</b>"
                    if _measured
                    else "<b>Not measured yet:</b> the bank and maps need the CUDA pass, and follows subject "
                    "needs SigLIP, a model this page never loads. When <code>fresh/together.npz</code>, "
                    "<code>bank.npz</code> and <code>siglip.npz</code> appear, every chart above adds it."
                )
                + "</span>"
            ),
            mo.ui.table(
                pd.DataFrame([{"day": d, "answers": n} for d, n in sorted(_days.items())]),
                selection=None,
                show_column_summaries=False,
            ),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
