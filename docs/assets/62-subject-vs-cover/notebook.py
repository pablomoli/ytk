# /// script
# [tool.marimo.opengraph]
# title = "62 · Subject against cover"
# description = "Holds exactly: saves alike in subject have covers alike at 5x chance."
# ///
"""E62, re-asked: do saves alike in subject also have alike covers?

Reads the paired vectors dumped by scripts/replicate/62_subject_vs_cover.py
under ~/.ytk/replications/62-subject-vs-cover/ and the record's sidecar.
If covers-pending.npz has arrived from the CUDA machine, today's claim is
re-asked with those covers added.

    uv run --group figures marimo edit docs/assets/62-subject-vs-cover/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E62 · subject against cover, then and now",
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
    from plot_assets import BG, DIM, GOLD, MUTED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "e62", REPO / "scripts" / "replicate" / "62_subject_vs_cover.py"
    )
    e62 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(e62)

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.30, 0.48, 0.64, 0.80, 0.97)]
    ROSE = to_hex(saturated_magma()(0.58))
    # 713 saves x ~28 neighbor spokes are inlined into one chart
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        DIM,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        ROSE,
        TEXT,
        alt,
        e62,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Subject against cover, then and now

    **The claim (E62, November 22).** Take every save that has both a
    subject vector (Qwen3 over its note) and a cover vector (SigLIP-2 over
    its thumbnail, first slide or reel cover). For each save, ask how many
    of its 15 nearest neighbors by subject are also among its 15 nearest by
    cover. *The two spaces agree about five times more than covers re-dealt
    within each source, still disagree on most neighbors, and the YouTube
    agreement is not one channel reusing a thumbnail template.*

    **Re-asked here.** The record's sidecar holds numbers only, no ids, so
    its input was rebuilt from today's store and checked against it save by
    save: all 713 per-save overlaps and all 400 shuffled draws come back
    identical. Neither index has moved for these saves since November 22.
    The cover index has also not grown: 721 covers then, 721 now, while 29
    covers sit on disk without a vector. Embedding those needs SigLIP-2, so
    that "now" is pending on the CUDA laptop; the band it has to land
    outside of to count as drift is drawn below already.
    """)
    return


@app.cell
def _(e62, mo):
    with mo.status.spinner("re-asking the claim on today's store"):
        DATA = e62.load()
        THEN = e62.record()
        NOW = e62.claim(DATA)
        PLUS = e62.claim(e62.harvest(e62.PENDING)) if e62.PENDING.exists() else None
    ITEMS = DATA["items"]
    IDS = [it["id"] for it in ITEMS]
    return IDS, ITEMS, NOW, PLUS, THEN


@app.cell
def _(NOW, PLUS, THEN, e62, json, mo, np, pd):
    _p = e62.OUT / f"pending-{e62.DAY}.json"
    N_PENDING = len(json.loads(_p.read_text())) if _p.exists() else 0

    def _row(name, c, holds_note=None):
        nw = np.asarray(c["null_within_source"])
        return {
            "input": name,
            "holds": holds_note or ("yes" if c["holds"] else "NO"),
            "saves": c["n"],
            "mean shared": f"{c['overlap_mean']:.3f}",
            "chance": f"{nw.mean():.3f} ± {nw.std():.3f}",
            "x chance": f"{c['ratio']:.1f}x",
            "disagree": f"{c['disagree']:.1%}",
            "share none": f"{c['overlap_zero_share']:.1%}",
            "YouTube vs chance": f"{c['youtube_overlap_no_same_creator']:.3f} / {c['youtube_chance']:.3f}",
        }

    _rows = [
        _row("Nov 22 · the record (sidecar)", THEN),
        _row("Dec 9 · today's store, same 713 saves", NOW),
    ]
    if PLUS is not None:
        _rows.append(_row(f"Dec 9 · plus covers embedded since ({PLUS['n']} saves)", PLUS))
    else:
        _rows.append(
            {
                "input": f"Dec 9 · plus the {N_PENDING} covers waiting for a vector",
                "holds": "pending (CUDA)",
            }
        )
    _same = np.allclose(NOW["overlap"], THEN["overlap"])
    mo.vstack(
        [
            mo.md("## The verdict on each input"),
            mo.ui.table(
                pd.DataFrame(_rows).fillna(""),
                selection=None,
                show_column_summaries=False,
                show_data_types=False,
                show_search=False,
                show_download=False,
                header_tooltip={
                    "mean shared": "share of a save's 15 subject neighbors that are also cover neighbors, averaged",
                    "chance": "the same mean with covers re-dealt within each source, 200 draws",
                    "disagree": "share of subject neighbors that are not cover neighbors",
                    "share none": "saves with no neighbor in common",
                    "YouTube vs chance": "YouTube saves with same-creator neighbors dropped, against chance",
                },
            ),
            mo.md(
                "<span style='color:#9a968f'>mean shared: of a save's 15 nearest by subject, the share also "
                "among its 15 nearest by cover. chance: the same with covers re-dealt within each source "
                "(mean ± sd of 200 draws). YouTube vs chance: YouTube saves with same-creator neighbors "
                "dropped, against chance. Hover a column title for more.</span>"
            ),
            mo.md(
                f"<span style='color:#9a968f'>Per-save overlaps, today against the record: "
                f"{'identical, all ' + str(NOW['n']) if _same else 'DIFFERENT'}. "
                f"Clauses today: "
                + "; ".join(f"{k} {'yes' if v else 'NO'}" for k, v in NOW["clauses"].items())
                + f". Thresholds: at least {e62.RATIO_MIN:.0f}x the within-source null and above its every draw; "
                f"at least {e62.DISAGREE_MIN:.0%} of neighbors in disagreement; YouTube with same-creator "
                f"neighbors dropped at least {e62.CREATOR_RATIO_MIN:.0f}x chance. "
                f"The thresholds are this notebook's reading of the README's words, not the record's.</span>"
            ),
        ]
    )
    return (N_PENDING,)


@app.cell
def _(e62, json, np, orthogonal_procrustes):
    _rec = json.loads((e62.SECTION / "results.json").read_text())
    LAYOUTS = json.loads(e62.LAYOUTS.read_text()) if e62.LAYOUTS.exists() else None

    def norm(xy):
        xy = np.asarray(xy, float)
        xy = xy - xy.mean(axis=0)
        return xy / np.sqrt((xy**2).sum(axis=1).mean())

    def onto(a, b):
        """b rotated (reflection allowed) onto a; both already normalized."""
        r, _ = orthogonal_procrustes(b, a)
        return b @ r

    # Everything is rotated onto the record's subject map, so each slider
    # moves a save only as far as the two layouts genuinely disagree.
    SUBJ = norm(_rec["subject_xy"])
    COVER = onto(SUBJ, norm(_rec["cover_xy"]))
    SUBJ_NOW = onto(SUBJ, norm(LAYOUTS["subject"]["7"])) if LAYOUTS else SUBJ
    COVER_NOW = onto(COVER, norm(LAYOUTS["cover"]["7"])) if LAYOUTS else COVER
    return COVER, COVER_NOW, LAYOUTS, SUBJ, SUBJ_NOW, norm, onto


@app.cell
def _(COVER, COVER_NOW, HUB, IDS, ITEMS, NOW, SUBJ, SUBJ_NOW, np, pd):
    _src = {"yt": "YouTube", "ig": "Instagram", "tt": "TikTok", "pin": "Pinterest"}
    _ov = NOW["overlap"]
    PTS = pd.DataFrame(
        {
            "id": IDS,
            "title": [it["title"] or "(untitled)" for it in ITEMS],
            "source": [_src.get(it["kind"], it["kind"]) for it in ITEMS],
            "creator": [it["creator"] for it in ITEMS],
            "date": [it["date"] for it in ITEMS],
            "shared": [round(15 * o) for o in _ov],
            "sx0": SUBJ[:, 0].round(4),
            "sy0": SUBJ[:, 1].round(4),
            "sx1": SUBJ_NOW[:, 0].round(4),
            "sy1": SUBJ_NOW[:, 1].round(4),
            "cx0": COVER[:, 0].round(4),
            "cy0": COVER[:, 1].round(4),
            "cx1": COVER_NOW[:, 0].round(4),
            "cy1": COVER_NOW[:, 1].round(4),
            "image": [HUB + it["thumb"] if it["thumb"] else None for it in ITEMS],
        }
    )
    _all = np.vstack([SUBJ, SUBJ_NOW, COVER, COVER_NOW])
    _pad = 0.04 * (_all.max(0) - _all.min(0))
    EXTENT = (_all.min(0) - _pad, _all.max(0) + _pad)

    _edges = []
    for _f in range(len(IDS)):
        _s, _c = set(NOW["subject_nn"][_f]), set(NOW["cover_nn"][_f])
        for _j in _s | _c:
            _edges.append(
                {
                    "id": IDS[_f],
                    "nid": IDS[_j],
                    "rel": "neighbor in both"
                    if _j in _s and _j in _c
                    else "neighbor by subject only"
                    if _j in _s
                    else "neighbor by cover only",
                }
            )
    EDGES = pd.DataFrame(_edges)
    FOCUS0 = IDS[int(np.argmax(_ov))]
    return EDGES, EXTENT, FOCUS0, PTS


@app.cell
def _(BG, DIM, EDGES, EXTENT, FOCUS0, GOLD, MUTED, PTS, RAMP, ROSE, TEXT, alt):
    # Both sliders run in the browser. u blends the record's layouts into
    # today's refit; t blends subject position into cover position.
    _t = alt.param(
        name="t",
        value=0.0,
        bind=alt.binding_range(min=0, max=1, step=0.01, name="subject space → cover space "),
    )
    _u = alt.param(
        name="u",
        value=0.0,
        bind=alt.binding_range(
            min=0, max=1, step=0.01, name="Nov 22 layout → today's seed-7 refit "
        ),
    )
    _pos = {
        "x": "(1-t) * (datum.sx0 + u * (datum.sx1 - datum.sx0)) + t * (datum.cx0 + u * (datum.cx1 - datum.cx0))",
        "y": "(1-t) * (datum.sy0 + u * (datum.sy1 - datum.sy0)) + t * (datum.cy0 + u * (datum.cy1 - datum.cy0))",
    }
    PICK = alt.selection_point(
        name="pick", fields=["id"], on="click", value=[{"id": FOCUS0}], clear=False
    )
    _hover = alt.selection_point(on="pointerover", fields=["id"], empty=False)
    _xs = alt.Scale(domain=[float(EXTENT[0][0]), float(EXTENT[1][0])], nice=False)
    _ys = alt.Scale(domain=[float(EXTENT[0][1]), float(EXTENT[1][1])], nice=False)
    _noax = alt.Axis(title=None, labels=False, ticks=False, domain=False, grid=False)
    _rel = alt.Scale(
        domain=["neighbor in both", "neighbor by subject only", "neighbor by cover only"],
        range=[TEXT, GOLD, ROSE],
    )

    _base = alt.Chart(PTS).transform_calculate(**_pos)
    _pts = _base.mark_point(filled=True, size=58, opacity=0.92, strokeWidth=0).encode(
        x=alt.X("x:Q", scale=_xs, axis=_noax),
        y=alt.Y("y:Q", scale=_ys, axis=_noax),
        color=alt.Color(
            "shared:Q",
            scale=alt.Scale(range=RAMP, domain=[0, 10], clamp=True),
            legend=alt.Legend(
                title="subject neighbors that are also cover neighbors (of 15)",
                orient="bottom-left",
                direction="horizontal",
                gradientLength=240,
                titleLimit=400,
            ),
        ),
        shape=alt.Shape(
            "source:N",
            scale=alt.Scale(
                domain=["YouTube", "Instagram", "TikTok", "Pinterest"],
                range=["circle", "square", "triangle-up", "diamond"],
            ),
            legend=alt.Legend(title="source", orient="top-left", symbolFillColor=MUTED),
        ),
    )
    # the invisible ring is the topmost mark under the pointer, so it carries the hover, click and tooltip
    _ring = (
        _base.mark_circle(size=300, filled=False, stroke=TEXT, strokeWidth=1.6)
        .encode(
            x=alt.X("x:Q", scale=_xs),
            y=alt.Y("y:Q", scale=_ys),
            opacity=alt.condition(_hover, alt.value(1), alt.value(0)),
            tooltip=[
                alt.Tooltip("title:N"),
                alt.Tooltip("source:N"),
                alt.Tooltip("creator:N"),
                alt.Tooltip("date:N"),
                alt.Tooltip("shared:Q", title="neighbors shared (of 15)"),
                alt.Tooltip("image:N"),
            ],
        )
        .add_params(_hover, PICK)
    )
    _cols = ["sx0", "sy0", "sx1", "sy1", "cx0", "cy0", "cx1", "cy1"]
    _e = (
        alt.Chart(EDGES)
        .transform_filter(PICK)
        .transform_lookup(lookup="id", from_=alt.LookupData(PTS, "id", _cols))
        .transform_calculate(**{"f" + k: v for k, v in _pos.items()})
        .transform_lookup(lookup="nid", from_=alt.LookupData(PTS, "id", _cols))
        .transform_calculate(**_pos)
    )
    _spokes = _e.mark_rule(strokeWidth=1.2, opacity=0.75).encode(
        x=alt.X("fx:Q", scale=_xs),
        y=alt.Y("fy:Q", scale=_ys),
        x2="x:Q",
        y2="y:Q",
        color=alt.Color(
            "rel:N",
            scale=_rel,
            legend=alt.Legend(
                title="the clicked save's 15 + 15 neighbors", orient="top-right", titleLimit=400
            ),
        ),
    )
    _nb = _e.mark_circle(size=140, filled=False, strokeWidth=2).encode(
        x=alt.X("x:Q", scale=_xs),
        y=alt.Y("y:Q", scale=_ys),
        stroke=alt.Stroke("rel:N", scale=_rel, legend=None),
    )
    _focus = (
        _base.transform_filter(PICK)
        .mark_point(shape="cross", size=520, strokeWidth=2.6, color=TEXT, filled=False)
        .encode(x=alt.X("x:Q", scale=_xs), y=alt.Y("y:Q", scale=_ys))
    )
    TWO = (
        alt.layer(_spokes, _pts, _nb, _ring, _focus)
        .add_params(_t, _u)
        .properties(
            width=1180,
            height=800,
            background=BG,
            title=alt.TitleParams(
                "Do saves about the same thing also have covers that look alike?",
                subtitle=[
                    "each mark is a save placed by subject; brighter = more of its 15 subject neighbors are also cover neighbors",
                    "slide toward cover space and watch what stays together · click a save for its neighbors (cross marks it)",
                ],
                color=TEXT,
                subtitleColor=MUTED,
                font="serif",
                subtitleFont="serif",
                fontSize=15,
                subtitleFontSize=13,
                anchor="start",
                offset=10,
            ),
        )
        .configure_view(stroke=DIM, fill="#000000")
        .configure_legend(
            labelColor=TEXT,
            titleColor=MUTED,
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
            fillColor=BG,
            padding=8,
        )
    )
    return (TWO,)


@app.cell
def _(TWO, mo):
    two_chart = mo.ui.altair_chart(TWO, legend_selection=False)
    return (two_chart,)


@app.cell
def _(mo, two_chart):
    mo.vstack(
        [
            mo.md("## Two spaces, one corpus"),
            mo.md(
                "<span style='color:#9a968f'>Every mark is a save, laid out by what its note is about. "
                "Drag the first slider under the map and each save glides to where its cover puts it: what "
                "stays together is where the two spaces agree. Click any save to draw its 15 nearest by "
                "subject (gold) and by cover (rose); white spokes are neighbors both spaces agree on, and the "
                "galleries below change with it. Hover for the cover itself. Brightness is how many neighbors a "
                "save shares. The second slider moves both maps from the record's own drawing to today's refit "
                "of the same vectors under the same seed; the last section shows that refit is an unusual draw.</span>"
            ),
            two_chart,
        ]
    )
    return


@app.cell
def _(FOCUS0, ITEMS, mo):
    _titles = sorted({(it["title"] or it["id"]): it["id"] for it in ITEMS}.items())
    by_title = mo.ui.dropdown(
        options=dict(_titles),
        value=None,
        label="or pick a save by title",
        searchable=True,
        full_width=True,
    )
    FOCUS_DEFAULT = FOCUS0
    return FOCUS_DEFAULT, by_title


@app.cell
def _(FOCUS_DEFAULT, HUB, IDS, ITEMS, NOW, PTS, by_title, mo, two_chart):
    # a layered chart exposes its click only through apply_selection
    _sel = two_chart.apply_selection(PTS)
    if by_title.value:
        _fid = by_title.value
    elif 0 < len(_sel) < len(PTS):
        _fid = _sel["id"].iloc[0]
    else:
        _fid = FOCUS_DEFAULT
    _f = IDS.index(_fid)
    _s, _c = NOW["subject_nn"][_f], NOW["cover_nn"][_f]
    _both = set(_s) & set(_c)

    def _card(j, w=128):
        it = ITEMS[j]
        ring = "2px solid #f2b950" if j in _both else "1px solid #2e2e36"
        img = (
            f"<img src='{HUB + it['thumb']}' loading='lazy' style='width:{w}px;height:{int(w * 0.62)}px;object-fit:cover;display:block'>"
            if it["thumb"]
            else f"<div style='width:{w}px;height:{int(w * 0.62)}px;background:#121216'></div>"
        )
        return (
            f"<div title='{(it['title'] or '').replace(chr(39), '&#39;')}' style='width:{w}px;border:{ring};background:#000'>{img}"
            f"<div style='font-size:12px;line-height:1.25;color:#9a968f;padding:3px 4px;height:2.5em;overflow:hidden'>{it['title'][:70]}</div></div>"
        )

    def _row(js):
        return (
            "<div style='display:flex;gap:6px;flex-wrap:wrap'>"
            + "".join(_card(j) for j in js)
            + "</div>"
        )

    _it = ITEMS[_f]
    mo.vstack(
        [
            mo.md("## What it looks like, against what it is about"),
            by_title,
            mo.Html(
                f"<div style='display:flex;gap:22px;align-items:flex-start;margin:6px 0 14px'>"
                f"{_card(_f, 300)}<div style='max-width:620px'>"
                f"<div style='font-size:20px;color:#eceae7'>{_it['title']}</div>"
                f"<div style='color:#9a968f;margin-top:6px'>{_it['creator']} · {_it['date']} · "
                f"{len(_both)} of 15 neighbors shared</div>"
                f"<div style='color:#9a968f;margin-top:10px'>Gold frames mark saves both spaces call near. "
                f"The first row is what this save is about; the second is what its cover looks like.</div>"
                f"</div></div>"
                f"<div style='color:#f2b950;margin:4px 0'>nearest by subject</div>{_row(_s)}"
                f"<div style='color:#eceae7;margin:14px 0 4px'>nearest by cover</div>{_row(_c)}"
            ),
        ]
    )
    return


@app.cell
def _(
    BG,
    DIM,
    GOLD,
    MUTED,
    NOW,
    N_PENDING,
    PLUS,
    TEXT,
    THEN,
    alt,
    e62,
    json,
    mo,
    pd,
):
    _g = json.loads(e62.GROWTH.read_text()) if e62.GROWTH.exists() else None
    _obs_now = [("Nov 22 · the record", THEN), ("Dec 9 · today's store", NOW)]
    if PLUS is not None:
        _obs_now.append(("Dec 9 · plus new covers", PLUS))
    _mark = {
        "Nov 22 · the record": {"size": 360, "filled": False, "strokeWidth": 2, "color": TEXT},
        "Dec 9 · today's store": {"size": 110, "filled": True, "color": GOLD},
        "Dec 9 · plus new covers": {"size": 110, "filled": True, "color": "#ff9e6d"},
    }

    def _panel(nulls, obs, rows, x, title, subtitle, labels, edges, chance=None):
        """One row per question: faint null ticks, white edge ticks, ring = record, dot = today."""
        _y = alt.Y("row:N", sort=rows, title=None, axis=alt.Axis(labelLimit=320, labelFontSize=12))
        _x = x
        layers = []
        if len(nulls):
            layers.append(
                alt.Chart(nulls)
                .mark_tick(color=MUTED, opacity=0.12, thickness=1.5, size=26)
                .encode(
                    x=_x,
                    y=_y,
                    tooltip=["row", alt.Tooltip("v:Q", format=".3f", title="one draw")],
                )
            )
        if len(edges):
            layers.append(
                alt.Chart(edges)
                .mark_tick(color=TEXT, thickness=2, size=34)
                .encode(
                    x=_x,
                    y=_y,
                    tooltip=["row", "edge", alt.Tooltip("v:Q", format=".3f")],
                )
            )
        if chance is not None:
            _c = pd.DataFrame({"v": [chance], "t": [f"chance {chance:.3g}"]})
            layers.append(
                alt.Chart(_c)
                .mark_rule(color=MUTED, strokeDash=[5, 4], strokeWidth=1.5)
                .encode(x=_x)
            )
            layers.append(
                alt.Chart(_c)
                .mark_text(
                    align="left",
                    dx=5,
                    dy=-6,
                    baseline="bottom",
                    font="serif",
                    fontSize=12,
                    color=MUTED,
                )
                .encode(x=_x, y=alt.value(0), text="t:N")
            )
        for _who, _kw in _mark.items():
            _o = obs[obs.who == _who]
            if len(_o):
                layers.append(
                    alt.Chart(_o)
                    .mark_point(opacity=1, **_kw)
                    .encode(
                        x=_x,
                        y=_y,
                        tooltip=["row", "who", alt.Tooltip("v:Q", format=".3f")],
                    )
                )
        layers.append(
            alt.Chart(labels)
            .mark_text(align="left", dx=16, font="serif", fontSize=13, color=TEXT)
            .encode(x=_x, y=_y, text="label:N")
        )
        return alt.layer(*layers).properties(
            width=900 if len(rows) > 2 else 400,
            height=62 * len(rows),
            title=alt.TitleParams(title, subtitle=subtitle),
        )

    # panel 1: the mean overlap against two chances and against a different sample
    _r = [
        "chance: covers re-dealt within each source",
        "chance: covers re-dealt across all saves",
    ]
    _nl = [{"row": _r[0], "v": v} for v in NOW["null_within_source"]]
    _nl += [{"row": _r[1], "v": v} for v in NOW["null_any"]]
    _ed = [
        {"row": _r[0], "edge": "highest draw", "v": max(NOW["null_within_source"])},
        {"row": _r[1], "edge": "highest draw", "v": max(NOW["null_any"])},
    ]
    if _g:
        _r.append(f"a different sample: {N_PENDING} saves withheld at random")
        _nl += [{"row": _r[2], "v": v} for v in _g["overlap_mean"]]
        _ed += [
            {"row": _r[2], "edge": "lowest draw", "v": min(_g["overlap_mean"])},
            {"row": _r[2], "edge": "highest draw", "v": max(_g["overlap_mean"])},
        ]
    _ob = pd.DataFrame(
        [{"row": r, "who": w, "v": c["overlap_mean"]} for r in _r for w, c in _obs_now]
    )
    _m = NOW["overlap_mean"]
    _lb = [
        {"row": _r[0], "v": _m, "label": f"{_m:.3f} · {NOW['ratio']:.1f}x chance"},
        {
            "row": _r[1],
            "v": _m,
            "label": f"{_m:.3f} · {_m / pd.Series(NOW['null_any']).mean():.1f}x",
        },
    ]
    if _g:
        _inside = min(_g["overlap_mean"]) <= _m <= max(_g["overlap_mean"])
        _lb.append(
            {
                "row": _r[2],
                "v": max(_g["overlap_mean"]),
                "label": "inside the band" if _inside else "outside the band",
            }
        )
    _main = _panel(
        pd.DataFrame(_nl),
        _ob,
        _r,
        alt.X(
            "v:Q",
            title="mean share of a save's 15 subject neighbors that are also cover neighbors",
            scale=alt.Scale(domain=[0, 0.17]),
        ),
        "Do subject and cover agree more than chance, and would a different sample move it?",
        [
            f"grey ticks: {len(NOW['null_within_source'])} re-deals each (a band) · white ticks: the highest draw, "
            "or the two edges of the withheld band",
            "white ring: the Nov 22 record · gold dot: today (a dot inside the ring means unchanged)",
        ],
        pd.DataFrame(_lb),
        pd.DataFrame(_ed),
    )

    # panel 2: YouTube, with and without same-creator neighbors
    _yr = ["all YouTube neighbors", "same-creator neighbors dropped"]
    _ynl = pd.DataFrame(
        [{"row": _yr[1], "v": v} for v in _g["youtube_no_same_creator"]] if _g else [],
        columns=["row", "v"],
    )
    _yed = (
        pd.DataFrame(
            [
                {
                    "row": _yr[1],
                    "edge": "lowest withheld draw",
                    "v": min(_g["youtube_no_same_creator"]),
                },
                {
                    "row": _yr[1],
                    "edge": "highest withheld draw",
                    "v": max(_g["youtube_no_same_creator"]),
                },
            ]
        )
        if _g
        else pd.DataFrame(columns=["row", "edge", "v"])
    )
    _ych = NOW["youtube_chance"]
    _yob = pd.DataFrame(
        [{"row": _yr[0], "who": w, "v": c["youtube_overlap"]} for w, c in _obs_now]
        + [
            {"row": _yr[1], "who": w, "v": c["youtube_overlap_no_same_creator"]}
            for w, c in _obs_now
        ]
    )
    _ylb = pd.DataFrame(
        [
            {
                "row": _yr[0],
                "v": NOW["youtube_overlap"],
                "label": f"{NOW['youtube_overlap']:.3f} · {NOW['youtube_overlap'] / _ych:.1f}x",
            },
            {
                "row": _yr[1],
                "v": max(NOW["youtube_overlap_no_same_creator"], _yed.v.max() if len(_yed) else 0),
                "label": f"{NOW['youtube_overlap_no_same_creator']:.3f} · "
                f"{NOW['youtube_overlap_no_same_creator'] / _ych:.1f}x",
            },
        ]
    )
    _ytc = _panel(
        _ynl,
        _yob,
        _yr,
        alt.X(
            "v:Q",
            title="mean share of neighbors shared, YouTube saves only",
            scale=alt.Scale(domain=[0, 0.24]),
            axis=alt.Axis(values=[0, 0.05, 0.1, 0.15, 0.2]),
        ),
        "Is the YouTube agreement one channel reusing a thumbnail template?",
        [
            "dashed line: chance · ring: Nov 22 record · gold dot: today",
            "No if the dot stays far right of chance once same-creator neighbors are dropped",
        ],
        _ylb,
        _yed,
        chance=_ych,
    )

    # panel 3: how much of each space's neighborhood comes from the save's own source
    _sr = ["subject neighbors", "cover neighbors"]
    _sob = pd.DataFrame(
        [{"row": _sr[0], "who": w, "v": c["subject_neighbors_same_source"]} for w, c in _obs_now]
        + [{"row": _sr[1], "who": w, "v": c["cover_neighbors_same_source"]} for w, c in _obs_now]
    )
    _slb = pd.DataFrame(
        [
            {
                "row": _sr[0],
                "v": NOW["subject_neighbors_same_source"],
                "label": f"{NOW['subject_neighbors_same_source']:.0%}",
            },
            {
                "row": _sr[1],
                "v": NOW["cover_neighbors_same_source"],
                "label": f"{NOW['cover_neighbors_same_source']:.0%}",
            },
        ]
    )
    _srcc = _panel(
        pd.DataFrame(columns=["row", "v"]),
        _sob,
        _sr,
        alt.X(
            "v:Q",
            title="share of a save's 15 neighbors from its own source (YouTube, Instagram...)",
            axis=alt.Axis(format="%", values=[0, 0.25, 0.5, 0.75, 1]),
            scale=alt.Scale(domain=[0, 1]),
        ),
        "Does the cover space mostly group saves by medium?",
        [
            "dashed line: chance · ring: Nov 22 record · gold dot: today",
            "covers lean on their own source more than subjects do: a fact about media, not taste",
        ],
        _slb,
        pd.DataFrame(columns=["row", "edge", "v"]),
        chance=NOW["same_source_chance"],
    )
    _note = (
        f"Withholding {N_PENDING} saves at random ({len(_g['overlap_mean'])} draws) moves the mean between "
        f"{min(_g['overlap_mean']):.3f} and {max(_g['overlap_mean']):.3f}: when the pending covers land, "
        f"a mean outside that band is drift, inside it is sampling."
        if _g
        else "_The withheld-saves band is not computed yet: run `62_subject_vs_cover.py growth-null`._"
    )
    mo.vstack(
        [
            mo.md("## Against chance, and against a different sample"),
            mo.md(f"<span style='color:#9a968f'>{_note}</span>"),
            alt.vconcat(_main, alt.hconcat(_ytc, _srcc, spacing=60), spacing=40)
            .properties(background=BG, padding=16)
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
                subtitleFontSize=13,
                offset=10,
            )
            .configure_view(stroke=None),
        ]
    )
    return


@app.cell
def _(BG, DIM, GOLD, ITEMS, MUTED, NOW, TEXT, alt, mo, np, pd):
    # one within-source re-deal of covers, drawn per save beside the observed
    _rng = np.random.default_rng(7)
    _kind = np.array([it["kind"] for it in ITEMS])
    _n = len(_kind)
    _p = np.arange(_n)
    for _s in sorted(set(_kind)):
        _idx = np.where(_kind == _s)[0]
        _p[_idx] = _rng.permutation(_idx)
    _inv = np.empty(_n, int)
    _inv[_p] = np.arange(_n)
    _ns, _nc = np.asarray(NOW["subject_nn"]), np.asarray(NOW["cover_nn"])
    _null = np.array([len(set(a) & set(b)) for a, b in zip(_ns, _inv[_nc[_p]])])
    _obs = np.round(np.asarray(NOW["overlap"]) * 15).astype(int)
    _rows = [
        {"shared": k, "what": "your saves", "saves": int((_obs == k).sum())} for k in range(16)
    ]
    _rows += [
        {
            "shared": k,
            "what": "covers re-dealt within source (one draw)",
            "saves": int((_null == k).sum()),
        }
        for k in range(16)
    ]
    _df = pd.DataFrame(_rows)
    _df = _df[_df.saves > 0]
    _ch = (
        alt.Chart(_df)
        .mark_bar(width=14)
        .encode(
            x=alt.X(
                "shared:O", title="neighbors shared, of 15", scale=alt.Scale(domain=list(range(16)))
            ),
            xOffset=alt.XOffset(
                "what:N", sort=["covers re-dealt within source (one draw)", "your saves"]
            ),
            y=alt.Y(
                "saves:Q",
                scale=alt.Scale(type="symlog"),
                title="number of saves (log-like scale)",
                axis=alt.Axis(values=[0, 1, 3, 10, 30, 100, 300]),
            ),
            color=alt.Color(
                "what:N",
                scale=alt.Scale(
                    domain=["covers re-dealt within source (one draw)", "your saves"],
                    range=["#6a6a74", GOLD],
                ),
                legend=alt.Legend(title=None, orient="top-right", labelLimit=320),
            ),
            tooltip=["what", "shared", "saves"],
        )
        .properties(
            width=860,
            height=300,
            background=BG,
            padding=16,
            title=alt.TitleParams(
                "How many neighbors does each save share between subject and cover?",
                subtitle=[
                    f"gold: your {_n} saves · grey: the same saves with covers re-dealt within each source, one draw",
                    f"chance shares at most {_null.max()} of 15; most real saves share a few, a handful share most",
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
            labelAngle=0,
        )
        .configure_title(
            color=TEXT,
            font="serif",
            fontSize=15,
            anchor="start",
            subtitleColor=MUTED,
            subtitleFont="serif",
            subtitleFontSize=13,
            offset=10,
        )
        .configure_legend(labelColor=TEXT, labelFont="serif", labelFontSize=12)
        .configure_view(stroke=None)
    )
    mo.vstack([mo.md("## Save by save"), _ch])
    return


@app.cell
def _(HUB, ITEMS, NOW, mo, np):
    _ov = np.asarray(NOW["overlap"])
    _top = np.argsort(-_ov)[:18]

    def _tile(j):
        it = ITEMS[j]
        img = f"<img src='{HUB + it['thumb']}' loading='lazy' style='width:150px;height:94px;object-fit:cover;display:block'>"
        return (
            f"<div title='{(it['title'] or '').replace(chr(39), '&#39;')}' style='width:150px;background:#000;border:1px solid #2e2e36'>{img}"
            f"<div style='font-size:12px;line-height:1.25;color:#9a968f;padding:3px 4px;height:2.5em;overflow:hidden'>"
            f"<span style='color:#f2b950'>{round(15 * _ov[j])}/15</span> {it['title'][:60]}</div></div>"
        )

    mo.vstack(
        [
            mo.md("## Where the two spaces agree most"),
            mo.md(
                "<span style='color:#9a968f'>The 18 saves whose subject neighbors are most often also their cover "
                "neighbors. The README's caution stands on them: SigLIP-2 is trained to match images to captions, "
                "so a cover vector carries what is depicted, and a fighter on a thumbnail may be subject read from "
                "pixels rather than a shared look.</span>"
            ),
            mo.Html(
                "<div style='display:flex;gap:6px;flex-wrap:wrap'>"
                + "".join(_tile(j) for j in _top)
                + "</div>"
            ),
        ]
    )
    return


@app.cell
def _(BG, DIM, GOLD, LAYOUTS, MUTED, ROSE, TEXT, alt, e62, json, mo, norm, np, onto, pd):
    if LAYOUTS is None:
        _view = mo.md("_No refits yet: run `62_subject_vs_cover.py layouts`._")
    else:

        def _disp(a, b):
            return float(np.median(np.linalg.norm(a - onto(a, b), axis=1)))

        def _kept(a, b, k=15):
            # share of a save's 15 nearest on one map that are among its 15 nearest on the other
            def nn(x):
                d = ((x[:, None] - x[None]) ** 2).sum(-1)
                np.fill_diagonal(d, np.inf)
                return np.argsort(d, axis=1)[:, :k]

            return float(np.mean([len(set(p) & set(q)) / k for p, q in zip(nn(a), nn(b))]))

        _rec = json.loads((e62.SECTION / "results.json").read_text())
        WHAT = {
            "seed": "any two of today's seeds (the null)",
            "record-other": "Nov 22 map vs six other seeds",
            "seed7-other": "today's seed 7 vs six other seeds",
            "record": "Nov 22 map vs today's seed 7",
        }
        _rows = []
        for _space in ("subject", "cover"):
            _fits = {s: norm(v) for s, v in LAYOUTS[_space].items()}
            _then = norm(_rec[f"{_space}_xy"])
            _seeds = [s for s in _fits if s != "7"]
            _pairs = [("record", _then, _fits["7"])]
            _pairs += [("record-other", _then, _fits[s]) for s in _seeds]
            _pairs += [("seed7-other", _fits["7"], _fits[s]) for s in _seeds]
            _pairs += [
                ("seed", _fits[a], _fits[b]) for i, a in enumerate(_seeds) for b in _seeds[i + 1 :]
            ]
            for _kind, _a, _b in _pairs:
                _what = WHAT[_kind]
                _rows.append(
                    {
                        "space": _space + " map",
                        "what": _what,
                        "metric": "map neighbors kept",
                        "v": _kept(_a, _b),
                    }
                )
                _rows.append(
                    {
                        "space": _space + " map",
                        "what": _what,
                        "metric": "median displacement (map radius = 1)",
                        "v": _disp(_a, _b),
                    }
                )
        _df = pd.DataFrame(_rows)
        _order = [WHAT["seed"], WHAT["record-other"], WHAT["seed7-other"], WHAT["record"]]
        _sc = alt.Scale(domain=_order, range=[MUTED, TEXT, ROSE, GOLD])

        def _strip(metric, space, title, left):
            _d = _df[(_df.metric == metric) & (_df.space == space)]
            _y = alt.Y(
                "what:N",
                sort=_order,
                title=None,
                axis=alt.Axis(labels=left, ticks=left, labelLimit=320, labelFontSize=12),
            )
            _x = alt.X(
                "v:Q",
                title=title,
                scale=alt.Scale(
                    domain=[0.5, 0.72] if metric == "map neighbors kept" else [0, 0.42]
                ),
            )
            _tip = ["space", "what", alt.Tooltip("v:Q", format=".3f")]
            _null = (
                alt.Chart(_d[_d.what == WHAT["seed"]])
                .mark_tick(thickness=2, size=24, opacity=0.45)
                .encode(x=_x, y=_y, color=alt.Color("what:N", scale=_sc, legend=None), tooltip=_tip)
            )
            _rest = (
                alt.Chart(_d[_d.what != WHAT["seed"]])
                .mark_tick(thickness=3, size=24, opacity=1)
                .encode(x=_x, y=_y, color=alt.Color("what:N", scale=_sc, legend=None), tooltip=_tip)
            )
            return (_null + _rest).properties(
                width=520, height=150, title=alt.TitleParams(space, fontSize=13, subtitle=[])
            )

        _kt = "share of a save's 15 map neighbors kept (local shape)"
        _dt = "median displacement after the best rotation (map radius = 1)"
        _ch = (
            alt.vconcat(
                alt.hconcat(
                    _strip("map neighbors kept", "subject map", _kt, True),
                    _strip("median displacement (map radius = 1)", "subject map", _dt, False),
                    spacing=30,
                ),
                alt.hconcat(
                    _strip("map neighbors kept", "cover map", _kt, True),
                    _strip("median displacement (map radius = 1)", "cover map", _dt, False),
                    spacing=30,
                ),
                spacing=26,
            )
            .properties(
                background=BG,
                padding=16,
                title=alt.TitleParams(
                    "Does today's refit redraw the November map?",
                    subtitle=[
                        "each tick compares two drawings of the same vectors; left: neighbors kept (higher = same), "
                        "right: how far saves move (lower = same)",
                        "faint grey ticks: any two of today's seeds, the spread a new seed alone gives · "
                        "gold: the record against its own seed redrawn today",
                    ],
                    fontSize=15,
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
                anchor="start",
                subtitleColor=MUTED,
                subtitleFont="serif",
                subtitleFontSize=13,
                offset=10,
            )
            .configure_view(stroke=None)
        )
        _r = _df[_df.what == WHAT["record"]].set_index(["space", "metric"]).v
        _s = _df[_df.what == WHAT["seed"]].groupby(["space", "metric"]).v
        _lo, _hi = _s.min(), _s.max()
        _ro = _df[_df.what == WHAT["record-other"]].groupby(["space", "metric"]).v
        _o7 = _df[_df.what == WHAT["seed7-other"]].groupby(["space", "metric"]).v
        _k, _d = "map neighbors kept", "median displacement (map radius = 1)"

        def _where(key):
            return (
                "inside the seed band"
                if _lo[key] <= _r[key] <= _hi[key]
                else "outside the seed band"
            )

        _view = mo.vstack(
            [
                mo.md(
                    "<span style='color:#9a968f'>The maps are drawings, not data. Today's refit under the record's "
                    "seed 7 does not redraw the November map, although the vectors are identical: the subject map "
                    f"keeps {_r[('subject map', _k)]:.2f} of each save's map neighbors (seed band "
                    f"{_lo[('subject map', _k)]:.2f}-{_hi[('subject map', _k)]:.2f}, {_where(('subject map', _k))}) and "
                    f"moves a median {_r[('subject map', _d)]:.2f} of the map's radius (band "
                    f"{_lo[('subject map', _d)]:.2f}-{_hi[('subject map', _d)]:.2f}, {_where(('subject map', _d))}). "
                    "But the odd one out is today's seed-7 draw, not the record: against today's six other seeds, the "
                    f"November subject map keeps {_ro.min()[('subject map', _k)]:.2f}-{_ro.max()[('subject map', _k)]:.2f} "
                    f"and moves {_ro.min()[('subject map', _d)]:.2f}-{_ro.max()[('subject map', _d)]:.2f}, close to how any two "
                    f"seeds differ, while today's seed-7 refit keeps only {_o7.min()[('subject map', _k)]:.2f}-"
                    f"{_o7.max()[('subject map', _k)]:.2f} and moves {_o7.min()[('subject map', _d)]:.2f}-"
                    f"{_o7.max()[('subject map', _d)]:.2f} against the same six. The November picture reproduces; its "
                    "seed does not replay. The cover map stays near its seed band throughout. The second slider above "
                    "plays the record-to-seed-7 move, the largest one on this chart. None of it touches the claim, "
                    "which is measured on the vectors.</span>"
                ),
                _ch,
            ]
        )
    mo.vstack([mo.md("## Is the picture itself reproducible?"), _view])
    return


if __name__ == "__main__":
    app.run()
