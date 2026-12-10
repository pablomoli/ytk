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
            "shared": f"{c['overlap_mean']:.3f}",
            "null (within source)": f"{nw.mean():.3f} ± {nw.std():.3f}",
            "times chance": f"{c['ratio']:.1f}x",
            "disagree": f"{c['disagree']:.1%}",
            "share none": f"{c['overlap_zero_share']:.1%}",
            "YouTube, creator dropped / chance": f"{c['youtube_overlap_no_same_creator']:.3f} / {c['youtube_chance']:.3f}",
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
                pd.DataFrame(_rows).fillna(""), selection=None, show_column_summaries=False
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
            legend=alt.Legend(title="the clicked save's 15 + 15 neighbors", orient="top-right"),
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
        .properties(width=1180, height=800, background=BG)
        .configure_view(stroke=DIM, fill="#000000")
        .configure_legend(
            labelColor=TEXT,
            titleColor=MUTED,
            labelFont="serif",
            titleFont="serif",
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
            f"<div style='font-size:10.5px;line-height:1.2;color:#9a968f;padding:3px 4px;height:2.5em;overflow:hidden'>{it['title'][:70]}</div></div>"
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
    _rows = [
        {"what": "covers re-dealt within each source", "v": v} for v in NOW["null_within_source"]
    ]
    _rows += [{"what": "covers re-dealt across everything", "v": v} for v in NOW["null_any"]]
    if _g:
        _rows += [
            {"what": f"{N_PENDING} saves withheld at random", "v": v} for v in _g["overlap_mean"]
        ]
    _null = pd.DataFrame(_rows)
    _obs = [
        {"what": "Nov 22 · the record", "v": THEN["overlap_mean"]},
        {"what": "Dec 9 · today's store", "v": NOW["overlap_mean"]},
    ]
    if PLUS is not None:
        _obs.append({"what": "Dec 9 · plus new covers", "v": PLUS["overlap_mean"]})
    _obs = pd.DataFrame(_obs)
    _kinds = list(dict.fromkeys(_null.what)) + list(_obs.what)
    _cols = ["#55555f", "#3a3a42", "#7a7a84"][: _null.what.nunique()] + [TEXT, GOLD, "#ff9e6d"][
        : len(_obs)
    ]
    _sc = alt.Scale(domain=_kinds, range=_cols)
    _dens = (
        alt.Chart(_null)
        .transform_density("v", groupby=["what"], as_=["v", "density"], extent=[0, 0.17], steps=400)
        .mark_area(opacity=0.75, interpolate="monotone")
        .encode(
            x=alt.X(
                "v:Q",
                title="share of subject neighbors that are also cover neighbors",
                scale=alt.Scale(domain=[0, 0.17]),
            ),
            y=alt.Y("density:Q", title=None, axis=None, stack=None),
            color=alt.Color(
                "what:N",
                scale=_sc,
                legend=alt.Legend(title=None, orient="top", columns=3, labelLimit=320),
            ),
        )
    )
    # the record is drawn dashed over today's line: identical values show as a gold line striped white
    _ticks = (
        alt.Chart(_obs.iloc[::-1])
        .mark_rule(strokeWidth=2.6)
        .encode(
            x="v:Q",
            color=alt.Color("what:N", scale=_sc, legend=None),
            strokeDash=alt.StrokeDash(
                "what:N",
                scale=alt.Scale(
                    domain=list(_obs.what), range=[[7, 5], [1, 0], [1, 0]][: len(_obs)]
                ),
                legend=None,
            ),
            tooltip=["what", alt.Tooltip("v:Q", format=".4f")],
        )
    )
    _main = (_dens + _ticks).properties(
        width=1000,
        height=260,
        title="The mean overlap, then (white dashes) and now (gold), inside what chance and a different sample give",
    )

    _yt = pd.DataFrame(
        [
            {"q": "chance", "v": NOW["youtube_chance"], "k": "chance"},
            {"q": "YouTube, all neighbors", "v": NOW["youtube_overlap"], "k": "today"},
            {
                "q": "same creator dropped",
                "v": NOW["youtube_overlap_no_same_creator"],
                "k": "today",
            },
            {"q": "YouTube, all neighbors", "v": THEN["youtube_overlap"], "k": "record"},
            {
                "q": "same creator dropped",
                "v": THEN["youtube_overlap_no_same_creator"],
                "k": "record",
            },
        ]
    )
    _ys = alt.Scale(domain=["chance", "record", "today"], range=[DIM, MUTED, GOLD])
    _ytc = (
        alt.Chart(_yt)
        .mark_bar(height=12)
        .encode(
            y=alt.Y(
                "q:N", sort=["chance", "YouTube, all neighbors", "same creator dropped"], title=None
            ),
            yOffset=alt.YOffset("k:N", sort=["record", "today"]),
            x=alt.X("v:Q", title="shared neighbors, YouTube saves only"),
            color=alt.Color("k:N", scale=_ys, legend=alt.Legend(title=None, orient="bottom")),
            tooltip=["q", "k", alt.Tooltip("v:Q", format=".3f")],
        )
    )
    if _g:
        _gy = pd.DataFrame({"v": _g["youtube_no_same_creator"], "q": "same creator dropped"})
        _ytc = _ytc + alt.Chart(_gy).mark_tick(
            color="#6a6a74", thickness=1, size=22, opacity=0.5
        ).encode(
            x="v:Q",
            y=alt.Y("q:N", sort=["chance", "YouTube, all neighbors", "same creator dropped"]),
        )
    _ytc = _ytc.properties(width=420, height=200, title="Not one channel's thumbnail template")

    _src = pd.DataFrame(
        [
            {"q": "chance", "v": NOW["same_source_chance"], "k": "chance"},
            {"q": "subject neighbors", "v": NOW["subject_neighbors_same_source"], "k": "today"},
            {"q": "cover neighbors", "v": NOW["cover_neighbors_same_source"], "k": "today"},
            {"q": "subject neighbors", "v": THEN["subject_neighbors_same_source"], "k": "record"},
            {"q": "cover neighbors", "v": THEN["cover_neighbors_same_source"], "k": "record"},
        ]
    )
    _srcc = (
        alt.Chart(_src)
        .mark_bar(height=12)
        .encode(
            y=alt.Y("q:N", sort=["chance", "subject neighbors", "cover neighbors"], title=None),
            yOffset=alt.YOffset("k:N", sort=["record", "today"]),
            x=alt.X(
                "v:Q",
                title="neighbors from the save's own source",
                axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1]),
            ),
            color=alt.Color("k:N", scale=_ys, legend=None),
            tooltip=["q", "k", alt.Tooltip("v:Q", format=".2f")],
        )
        .properties(
            width=420,
            height=200,
            title="The cover space sorts by medium (not a finding about taste)",
        )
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
            alt.vconcat(_main, alt.hconcat(_ytc, _srcc).resolve_scale(color="independent"))
            .resolve_scale(color="independent")
            .properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor=DIM,
                labelFont="serif",
                titleFont="serif",
                labelLimit=260,
            )
            .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
            .configure_legend(labelColor=TEXT, titleColor=MUTED, labelFont="serif")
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
            y=alt.Y("saves:Q", scale=alt.Scale(type="symlog"), title="saves (symlog)"),
            color=alt.Color(
                "what:N",
                scale=alt.Scale(
                    domain=["covers re-dealt within source (one draw)", "your saves"],
                    range=[DIM, GOLD],
                ),
                legend=alt.Legend(title=None, orient="top-right", labelLimit=320),
            ),
            tooltip=["what", "shared", "saves"],
        )
        .properties(
            width=760,
            height=260,
            background=BG,
            title="Per save: most share a few neighbors, a handful share most",
        )
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            gridColor="#1a1a20",
            domainColor=DIM,
            labelFont="serif",
            titleFont="serif",
            labelAngle=0,
        )
        .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
        .configure_legend(labelColor=TEXT, labelFont="serif")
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
            f"<div style='width:150px;background:#000;border:1px solid #2e2e36'>{img}"
            f"<div style='font-size:10.5px;color:#9a968f;padding:3px 4px;height:2.5em;overflow:hidden'>"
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
            "seed": "today, one seed against another (the layout null)",
            "record-other": "Nov 22 layout against today's six other seeds",
            "seed7-other": "today's seed-7 refit against today's six other seeds",
            "record": "Nov 22 layout against today's refit, same seed 7",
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
        _sc = alt.Scale(
            domain=[WHAT["seed"], WHAT["record-other"], WHAT["seed7-other"], WHAT["record"]],
            range=[DIM, TEXT, ROSE, GOLD],
        )

        def _strip(metric, title):
            return (
                alt.Chart(_df[_df.metric == metric])
                .mark_tick(thickness=3, size=22, opacity=0.95)
                .encode(
                    x=alt.X("v:Q", title=title, scale=alt.Scale(zero=False)),
                    y=alt.Y("space:N", title=None),
                    yOffset=alt.YOffset("what:N", sort=list(WHAT.values())),
                    color=alt.Color(
                        "what:N",
                        scale=_sc,
                        legend=alt.Legend(title=None, orient="top", columns=2, labelLimit=420),
                    ),
                    tooltip=["space", "what", alt.Tooltip("v:Q", format=".3f")],
                )
                .properties(width=560, height=220)
            )

        _ch = (
            alt.hconcat(
                _strip(
                    "map neighbors kept", "share of a save's 15 map neighbors kept (local shape)"
                ),
                _strip(
                    "median displacement (map radius = 1)",
                    "median displacement after the best rotation (global placement)",
                ),
            )
            .properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor=DIM,
                labelFont="serif",
                titleFont="serif",
            )
            .configure_legend(labelColor=TEXT, labelFont="serif")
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
