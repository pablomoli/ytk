# /// script
# [tool.marimo.opengraph]
# title = "63 · Four spaces, one corpus"
# description = "426 covers fly between subject, cover, shown and measured. One sentence is now undecided."
# ///
"""E63, re-asked: does the look taken from the footage follow the subject?

Reads stored vectors and the caches under ~/.ytk/replications/63-subject-vs-footage/
(built by scripts/replicate/63_subject_vs_footage.py; no model, no network).

    uv run --with anywidget --group figures marimo edit docs/assets/63-subject-vs-footage/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E63 · subject against footage, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import base64
    import importlib.util
    import json
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, DIM, FRAME, GOLD, MUTED, RED, TEXT, vault_media

    HUB = vault_media(mo)

    # the module name starts with a digit, so it cannot be imported by name
    _spec = importlib.util.spec_from_file_location(
        "r63", REPO / "scripts" / "replicate" / "63_subject_vs_footage.py"
    )
    r63 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(r63)
    # every null is drawn whole: 6 pairs x 200 shuffles, and 16 bins x 200 per pair
    _ = alt.data_transformers.disable_max_rows()
    _ = alt.renderers.set_embed_options(actions=False)
    SERIF = "Besley, Newsreader, Georgia, serif"
    RAMP = r63._magma_hex([0.55, 0.7, 0.85, 0.95])

    def house(c):
        """The house finish for every Altair chart in this notebook."""
        return (
            c.configure(background=BG, font=SERIF)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor=DIM,
                tickColor=DIM,
                labelFont=SERIF,
                titleFont=SERIF,
                labelFontSize=12,
                titleFontSize=12,
            )
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont=SERIF,
                titleFont=SERIF,
                labelFontSize=12,
                orient="bottom",
                direction="horizontal",
                columns=4,
                labelLimit=420,
                symbolStrokeWidth=2,
            )
            .configure_title(color=TEXT, font=SERIF, fontSize=15, anchor="start")
            .configure_view(stroke=None)
        )

    def table(rows, cols, num=()):
        """A serif table: rows of dicts, numeric columns right-aligned."""
        _th = "".join(
            f"<th style='text-align:{'right' if c in num else 'left'};color:{MUTED};font-weight:normal;"
            f"padding:4px 16px 6px 0;border-bottom:1px solid {FRAME}'>{c}</th>"
            for c in cols
        )
        _tr = "".join(
            "<tr>"
            + "".join(
                f"<td style='text-align:{'right' if c in num else 'left'};padding:3px 16px 3px 0;"
                f"font-variant-numeric:tabular-nums'>{r[c]}</td>"
                for c in cols
            )
            + "</tr>"
            for r in rows
        )
        return mo.Html(
            f"<table style='font-family:{SERIF};font-size:14px;border-collapse:collapse;color:{TEXT}'>"
            f"<tr>{_th}</tr>{_tr}</table>"
        )

    return (
        BG,
        DIM,
        FRAME,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        RED,
        TEXT,
        alt,
        base64,
        house,
        json,
        mo,
        np,
        pd,
        r63,
        table,
    )


@app.cell
def _(json, np, r63):
    ROWS = r63.items()
    REC = r63.record()
    UP = r63.uploaders(ROWS)
    IDS, THEN_SPACES, THEN_NN = r63.load_then()
    assert [r["id"] for r in ROWS] == IDS
    THEN = r63.claim(THEN_SPACES, UP, with_null_counts=True)
    NULLS = {k: THEN.pop(k) for k in ("_null_counts", "_first_perm", "_nn", "_nn_x")}
    _tids, TODAY_SPACES = r63.load_today()
    assert _tids == IDS
    TODAY = r63.claim(TODAY_SPACES, UP)
    _tz = np.load(r63.TODAY)
    TODAY_LAYOUTS = {s: _tz[f"layout_{s}"] for s in r63.SPACES}
    _now = r63.load_now456()
    NOW = None
    NOW_NOTE = "pending: now-456-spaces.npz has not appeared"
    if _now is not None:
        _z = np.load(r63.NOW456)
        if "uploaders" in _z.files:
            NOW = r63.claim(_now[1], _z["uploaders"])
            NOW_NOTE = f"{NOW['n']} saves"
        else:
            NOW_NOTE = "now-456-spaces.npz has no uploaders array; the claim needs one"
    CEIL = dict(np.load(r63.CEILING))
    RESEEDS = dict(np.load(r63.RESEEDS))
    NEWC = dict(np.load(r63.NEWCOMERS))
    MANIFEST = json.loads(r63.MANIFEST.read_text())
    REPRO = r63.reproduce(THEN)
    assert REPRO["max"] <= 1e-12, REPRO
    print(
        f"E63 decided sentences hold: then {THEN['holds']}, today {TODAY['holds']}; "
        f"undecided: {', '.join(THEN['undecided']) or 'none'}; "
        f"then reproduces the record, max diff {REPRO['max']}"
    )
    LAYERS = r63.layer_bytes()
    ALIGN = r63.alignment_null()
    return (
        ALIGN,
        CEIL,
        IDS,
        LAYERS,
        MANIFEST,
        NEWC,
        NOW,
        NOW_NOTE,
        NULLS,
        REC,
        REPRO,
        RESEEDS,
        ROWS,
        THEN,
        THEN_NN,
        THEN_SPACES,
        TODAY,
        TODAY_LAYOUTS,
        TODAY_SPACES,
    )


@app.cell
def _(CEIL, MANIFEST, THEN, mo):
    _tiles = int(CEIL["tile_counts"].sum())
    _sha = MANIFEST["inputs"]["~/.ytk/sprites/spaces.npz"][:8]
    mo.md(
        f"""
<div style="color:#f2b950;letter-spacing:0.18em;font-size:12px">EXPERIMENT 63 · RE-ASKED 2026-12-09</div>

# A cover is an advertisement. Here is the footage.

<div style="color:#9a968f;font-size:14px;border-top:1px solid #2e2e36;padding-top:8px">
{THEN["n"]} saves · {_tiles:,} tiles of footage · K = {THEN["k"]} nearest neighbors ·
{THEN["n_shuffle"]} shuffles of the pairing · {THEN["n_boot"]:,} bootstrap draws over saves ·
then = spaces.npz sha {_sha} (2026-11-22) · today = live Chroma and the tile vectors on disk, read 2026-12-09
</div>
"""
    )
    return


@app.cell
def _(THEN, TODAY, mo):
    _cs = THEN["pairs"]["cover|shown"]
    _smc = THEN["shown_minus_cover"]
    _mo = THEN["measured_over_shown"]
    _n_hold = sum(v is True for v in THEN["verdicts"].values())
    _same = THEN["verdicts"] == TODAY["verdicts"]
    mo.md(
        f"""
Every picture below is one YouTube save, and it can stand in four places: where its
**subject** puts it (what the note says the video is about), where its **cover** puts it,
where its **shown** footage puts it (what an image model sees across every tile), and where
its **measured** footage puts it (pixel statistics, no model). Pin a save and change the
space; watch whether its neighbors stay.

<div style="font-size:19px;line-height:1.5;margin-top:10px">
Re-asked, <b>{_n_hold} of the record's three sentences hold</b> and one is <b>undecided</b>,
{"the same then and today" if _same else "<span style='color:#ff4d6d'>differently then and today</span>"}.
The cover and the footage share <b>{_cs["observed"]:.3f}</b> of their neighbors (shuffled: {_cs["null_p50"]:.3f}).
What is shown follows the subject <b>{_smc["observed"]:+.3f}</b> more than the cover does, at every K tried;
whether that is "about as much" depends on how the saves are resampled
(its interval contains zero under {_smc["seed_share_inside"]:.0%} of bootstrap seeds).
The measured look is above chance and well under what the subject shares with what is shown
({_mo["observed"]:.2f} of it).
</div>
"""
    )
    return


@app.cell
def _(HUB, NULLS, ROWS, THEN, TODAY_LAYOUTS, mo, r63):
    _SpriteField = r63.sprite_field_class()
    field = _SpriteField(**r63.field_inputs(ROWS, THEN, NULLS, TODAY_LAYOUTS), hub=HUB, height=820)
    get_view, set_view = mo.state(
        {"space": 0, "pinned": -1, "pin_space": -1, "pair": 3, "epoch": "then"}
    )

    def _on_change(_change):
        set_view(
            {
                "space": field.space,
                "pinned": field.pinned,
                "pin_space": field.pin_space,
                "pair": field.pair,
                "epoch": field.epoch,
            }
        )

    field.observe(_on_change, names=["space", "pinned", "pin_space", "pair", "epoch"])
    view = mo.ui.anywidget(field)
    view  # noqa: B018 -- marimo displays a cell's last expression
    return field, get_view


@app.cell
def _(ROWS, get_view, mo, r63):
    _v = get_view()
    _p = _v["pinned"]
    _pair = "·".join(r63.ALL_PAIRS[_v["pair"]])
    _pin = (
        f"pinned <b>{ROWS[_p]['title']}</b> (in {r63.SPACES[_v['pin_space']]})"
        if _p >= 0
        else "nothing pinned"
    )
    mo.md(
        f"<div style='color:#9a968f;font-size:13px'>The field reports to Python: space "
        f"<b style='color:#eceae7'>{r63.SPACES[_v['space']]}</b> · {_pin} · relief pair {_pair} · "
        f"epoch {_v['epoch']}. The widget owns these; Python only reads them.</div>"
    )
    return


@app.cell
def _(CEIL, MUTED, RAMP, ROWS, alt, base64, field, get_view, house, mo, pd, r63):
    def _looks_panel(p):
        import io

        tiles, starts = r63.look_tiles(p, ROWS)
        if field.look_tiles_for != p:
            with field.hold_sync():
                field.look_tiles_for = p
                field.look_tiles = r63.tiles_jpeg(tiles)
        cells = []
        for tile, st in zip(tiles, starts, strict=True):
            buf = io.BytesIO()
            tile.resize((160, 90)).save(buf, "JPEG", quality=85)
            cells.append(
                f"<figure style='margin:0;flex:none'><img src='data:image/jpeg;base64,"
                f"{base64.b64encode(buf.getvalue()).decode()}' style='width:120px;display:block'>"
                f"<figcaption style='color:#9a968f;font-size:12px'>{int(st // 60)}:{int(st % 60):02d}</figcaption></figure>"
            )
        strip = (
            "<div style='display:flex;flex-wrap:wrap;gap:6px;padding-bottom:6px'>"
            + "".join(cells)
            + "</div>"
        )
        dist = CEIL["split_half_distance"]
        df = pd.DataFrame({"distance": dist, "what": "every save"})
        bars = (
            alt.Chart(df)
            .mark_bar(color=RAMP[0], opacity=0.85)
            .encode(
                x=alt.X(
                    "distance:Q",
                    bin=alt.Bin(maxbins=30),
                    axis=alt.Axis(format=".3f", tickCount=8),
                    title="cosine distance between a save's first-half and second-half footage",
                ),
                y=alt.Y("count():Q", title="saves"),
                color=alt.Color(
                    "what:N",
                    scale=alt.Scale(domain=["every save", "this save"], range=[RAMP[0], RAMP[3]]),
                    title=None,
                ),
                tooltip=[
                    alt.Tooltip("distance:Q", bin=alt.Bin(maxbins=30), format=".3f", title="from"),
                    alt.Tooltip("count():Q", title="saves"),
                ],
            )
        )
        me = (
            alt.Chart(pd.DataFrame({"distance": [float(dist[p])], "what": ["this save"]}))
            .mark_rule(strokeWidth=3)
            .encode(
                x="distance:Q",
                color=alt.Color("what:N"),
                tooltip=[alt.Tooltip("distance:Q", format=".4f", title="this save")],
            )
        )
        pct = float((dist < dist[p]).mean())
        title = alt.TitleParams(
            (
                f"How much does this save's footage change? Less than {1 - pct:.0%} of saves' footage does"
                if pct < 0.5
                else f"How much does this save's footage change? More than {pct:.0%} of saves' footage does"
            ),
            subtitle=[
                "bars: every save, by how far its first half of footage sits from its second half",
                "gold line: this save",
            ],
            subtitleColor=MUTED,
            subtitleFontSize=12,
            subtitleFont="Besley, Georgia, serif",
        )
        return mo.vstack(
            [
                mo.md(
                    f"### The looks of {ROWS[p]['title']}\n<span style='color:#9a968f'>"
                    f"{len(cells)} looks in time order, each its representative tile. In the field, with this save "
                    f"pinned in shown, <i>its looks, in time order</i> lays these same tiles along a faint red thread "
                    f"(placed by transform, not fit); a grey thread visits the same looks in shuffled order. This video's halves differ "
                    f"more than {pct:.0%} of saves' do.</span>"
                ),
                mo.Html(strip),
                mo.ui.altair_chart(
                    house((bars + me).properties(width="container", height=170, title=title)),
                    chart_selection=False,
                    legend_selection=False,
                ),
            ]
        )

    _p = get_view()["pinned"]
    (
        _looks_panel(_p)
        if _p >= 0
        else mo.md(
            "<span style='color:#9a968f'>Pin a save in the field to see its looks here: "
            "the distinct looks its footage passes through, in time order.</span>"
        )
    )
    return


@app.cell
def _(NULLS, REC, REPRO, RESEEDS, THEN_NN, mo, np, pd, r63, table):
    _rows = []
    for _a, _b in r63.PAIRS:
        _k = f"{_a}|{_b}"
        for _q in ("observed", "no_same_creator", "null", "zero_share"):
            _rows.append(
                {
                    "check": f"{_a} · {_b}: {_q.replace('_', ' ')}"
                    + (" (all 200)" if _q == "null" else ""),
                    "max difference": REPRO[_k][_q],
                }
            )
    _rows.append(
        {
            "check": "same-creator neighbor share, four spaces",
            "max difference": REPRO["same_creator_neighbor_share"],
        }
    )
    _rows.append(
        {
            "check": "neighbor lists, recomputed vs stored (rows that differ)",
            "max difference": float(
                sum(int((NULLS["_nn"][s] != THEN_NN[s]).any(1).sum()) for s in r63.SPACES)
            ),
        }
    )
    for _i, _s in enumerate(r63.SPACES):
        _rows.append(
            {
                "check": f"{_s} layout, UMAP seed 7 refit vs results.json",
                "max difference": float(RESEEDS["seed7_max_diff"][_i]),
            }
        )
    _ = REC
    _df = pd.DataFrame(_rows)
    _worst = float(np.max(_df["max difference"]))
    mo.vstack(
        [
            mo.md(
                "## Does the code still produce the record?\n"
                f"<span style='color:#9a968f'>Every stored quantity recomputed from the frozen vectors. "
                f"Largest difference anywhere: <b style='color:{'#eceae7' if _worst == 0 else '#ff4d6d'}'>"
                f"{_worst:g}</b>.</span>"
            ),
            table(
                [
                    {"check": r["check"], "max difference": f"{r['max difference']:g}"}
                    for r in _rows
                ],
                ["check", "max difference"],
                num=("max difference",),
            ),
        ]
    )
    return


@app.cell
def _(CEIL, GOLD, MUTED, RAMP, TEXT, THEN, alt, house, mo, pd, r63):
    _ch = THEN["chance"]["count"] / r63.K  # a shared-neighbor share under no association
    _order = [f"{a} · {b}" for a, b in r63.ALL_PAIRS] + ["shown · shown (ceiling)"]
    _rows, _obs_rows = [], []
    for (_a, _b), _lab in zip(r63.ALL_PAIRS, _order, strict=False):
        _q = THEN["pairs"][f"{_a}|{_b}"]
        _lab2 = _lab + ("  (new)" if _q["new"] else "")
        for _v in _q["null"]:
            _rows.append({"pair": _lab2, "mark": "pairing shuffled (200)", "x": _v, "x2": None})
        _rows.append({"pair": _lab2, "mark": "observed", "x": _q["observed"], "x2": None})
        _rows.append(
            {"pair": _lab2, "mark": "same creator removed", "x": _q["no_same_creator"], "x2": None}
        )
        _rows.append(
            {
                "pair": _lab2,
                "mark": "95% over saves",
                "x": _q["boot_ci95"][0],
                "x2": _q["boot_ci95"][1],
            }
        )
        _rows.append(
            {"pair": _lab2, "mark": "99.5% of shuffles", "x": _q["null_p99_5"], "x2": None}
        )
    _cl = "shown · shown (ceiling)"
    _hh = float(CEIL["contiguous_half_half"].mean() / r63.K)
    _hf = float(CEIL["contiguous_half_full"].mean() / r63.K)
    _rh = float(CEIL["random_half_half"].mean())
    _rf = float(CEIL["random_half_full"].mean())
    _rows.append({"pair": _cl, "mark": "ceiling, first vs second half", "x": _hh, "x2": _hf})
    _rows.append({"pair": _cl, "mark": "ceiling, random halves", "x": _rh, "x2": _rf})
    _sixth = "cover · measured  (new)"
    for _v in r63.FORK.values():
        _rows.append({"pair": _sixth, "mark": "written before computing", "x": _v, "x2": None})
    FLOOR_DF = pd.DataFrame(_rows)
    FLOOR_DF["x"] = FLOOR_DF["x"] / _ch
    FLOOR_DF["x2"] = FLOOR_DF["x2"] / _ch
    FLOOR_DF["share"] = FLOOR_DF["x"] * _ch
    FLOOR_DF["share2"] = FLOOR_DF["x2"] * _ch
    FLOOR_DF["label"] = FLOOR_DF["share"].map(lambda v: f"{v:.3f}")
    _pairs = list(FLOOR_DF["pair"].unique())
    _y = alt.Y("pair:N", sort=_pairs, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=13))
    _x = alt.X(
        "x:Q",
        scale=alt.Scale(type="log", domain=[0.7, 32]),
        axis=alt.Axis(values=[0.75, 1, 1.5, 2, 3, 5, 7, 10, 15, 20, 30], format="~g"),
        title="neighbors shared, as a multiple of chance (log scale; 1 = no association)",
    )
    _tip = [
        "pair",
        "mark",
        alt.Tooltip("share:Q", format=".3f", title="share of 15"),
        alt.Tooltip("x:Q", format=".2f", title="times chance"),
    ]
    _tip2 = [
        "pair",
        "mark",
        alt.Tooltip("share:Q", format=".3f", title="from (share of 15)"),
        alt.Tooltip("share2:Q", format=".3f", title="to (share of 15)"),
    ]
    _pick = alt.selection_point(fields=["pair"], on="click", name="pick")
    _base = alt.Chart(FLOOR_DF).encode(y=_y)
    # each shuffle is one faint tick; 200 of them build the grey band
    _null = (
        _base.transform_filter(alt.datum.mark == "pairing shuffled (200)")
        .mark_tick(color=MUTED, thickness=1.5, size=24, opacity=0.08)
        .encode(x=_x)
    )
    _p995 = (
        _base.transform_filter(alt.datum.mark == "99.5% of shuffles")
        .mark_tick(color=TEXT, thickness=2, size=30)
        .encode(x=_x, tooltip=_tip)
    )
    _ci = (
        _base.transform_filter(alt.datum.mark == "95% over saves")
        .mark_rule(color=GOLD, strokeWidth=8, opacity=0.45)
        .encode(x=_x, x2="x2:Q", tooltip=_tip2)
    )
    _ceil = (
        _base.transform_filter(
            alt.FieldOneOfPredicate(
                field="mark", oneOf=["ceiling, first vs second half", "ceiling, random halves"]
            )
        )
        .mark_rule(strokeWidth=5)
        .encode(
            x=_x,
            x2="x2:Q",
            color=alt.Color(
                "mark:N",
                scale=alt.Scale(
                    domain=["ceiling, first vs second half", "ceiling, random halves"],
                    range=[RAMP[3], RAMP[1]],
                ),
                legend=None,
            ),
            tooltip=_tip2,
        )
    )
    _ceil_t = (
        alt.Chart(
            pd.DataFrame(
                {
                    "pair": [_cl, _cl],
                    "x": [_hh / _ch, _rh / _ch],
                    "t": [
                        f"first half vs second {_hh:.2f}, to half vs whole {_hf:.2f}",
                        f"random halves {_rh:.2f} to {_rf:.2f}",
                    ],
                    "dy": [-16, 18],
                }
            )
        )
        .mark_text(fontSize=12, color=TEXT, font="Besley, Georgia, serif", align="right", dx=-4)
        .encode(x="x:Q", y=alt.Y("pair:N", sort=_pairs), text="t:N", yOffset="dy:Q")
    )
    _ns = (
        _base.transform_filter(alt.datum.mark == "same creator removed")
        .mark_point(shape="diamond", filled=False, size=110, strokeWidth=2, color=RAMP[1])
        .encode(x=_x, tooltip=_tip)
    )
    _obs = (
        _base.transform_filter(alt.datum.mark == "observed")
        .mark_circle(size=170, color=GOLD)
        .encode(
            x=_x,
            opacity=alt.condition(_pick, alt.value(1), alt.value(0.35)),
            tooltip=_tip,
        )
        .add_params(_pick)
    )
    _obs_t = (
        _base.transform_filter(alt.datum.mark == "observed")
        .mark_text(dy=-17, fontSize=12, color=TEXT, font="Besley, Georgia, serif")
        .encode(x=_x, text="label:N")
    )
    _fork = (
        _base.transform_filter(alt.datum.mark == "written before computing")
        .mark_tick(color=MUTED, thickness=1.5, size=30, strokeDash=[3, 3])
        .encode(x=_x, tooltip=_tip)
    )
    _fv = list(r63.FORK.values())
    _forkt = (
        alt.Chart(
            pd.DataFrame(
                {
                    "pair": [_sixth, _sixth],
                    "x": [v / _ch for v in _fv],
                    "t": [
                        f"written first: near {_fv[0]:.3f}, cover is mostly subject",
                        f"near {_fv[1]:.3f}, cover carries the kind of screen",
                    ],
                    "align": ["right", "left"],
                    "dx": [-4, 4],
                }
            )
        )
        .mark_text()
        .encode(x="x:Q", y=alt.Y("pair:N", sort=_pairs), text="t:N")
    )
    # Vega-Lite cannot encode text alignment per row, so the two readings are two layers
    _forkt = alt.layer(
        _forkt.transform_filter(alt.datum.align == "right").mark_text(
            dy=25, dx=-6, align="right", fontSize=12, color=MUTED, font="Besley, Georgia, serif"
        ),
        _forkt.transform_filter(alt.datum.align == "left").mark_text(
            dy=25, dx=6, align="left", fontSize=12, color=MUTED, font="Besley, Georgia, serif"
        ),
    )
    _title = alt.TitleParams(
        "Every pair of spaces agrees well above chance, and well under footage agreeing with itself",
        subtitle=[
            "grey band: 200 shuffled pairings, one faint tick each · white tick: 99.5% of shuffles fall left of it",
            "gold dot: the observed share (value above it) · gold bar: 95% over resampled saves · "
            "hollow diamond: with same-creator neighbors removed",
            "last row, the ceiling: the same footage split in two, two ways · dashed ticks: the two readings "
            "written down before cover · measured was computed",
        ],
        subtitleColor=MUTED,
        subtitleFontSize=12,
        subtitleFont="Besley, Georgia, serif",
    )
    floor_chart = mo.ui.altair_chart(
        house(
            (
                _null + _ci + _p995 + _ceil + _ceil_t + _fork + _forkt + _ns + _obs + _obs_t
            ).properties(width="container", height=520, title=_title)
        ),
        legend_selection=False,
    )
    _sm = THEN["sixth_pair"]
    mo.vstack(
        [
            mo.md(
                "## Six pairs between the floor and the ceiling\n"
                "<span style='color:#9a968f'>Each row is a pair of spaces, drawn as a multiple of chance "
                f"(a shared-neighbor share of {_ch:.4f}) on a log scale, so the floor spreads out: grey ticks are "
                "200 shuffled pairings each. The record had a floor and no ceiling: the last row is shown agreeing "
                "with itself. Two statistics bracket it. A save's first half of footage against its second half "
                f"gives {_hh:.3f} (biased low: each half is noisier than the whole), and a half against the whole "
                f"gives {_hf:.3f} (biased high: the half is inside the whole). Random halves interleave neighboring "
                f"frames: half against half {_rh:.3f} (from {CEIL['random_half_half'].min():.3f} to "
                f"{CEIL['random_half_half'].max():.3f} over {len(CEIL['random_half_half'])} splits), half against the "
                f"whole {_rf:.3f}. So the cover and the footage agreeing on "
                f"{THEN['pairs']['cover|shown']['observed']:.3f} is about a quarter to a third of what footage "
                "agrees with itself. Measured has no ceiling: there are no per-tile statistics to split.<br>"
                "The sixth pair, cover · measured, was never computed in the record. Its two readings were "
                "written down first (dashed): near 0.085 the cover is mostly subject; near 0.169 it carries "
                f"the kind of screen. It came out at <b style='color:#eceae7'>{_sm['observed']:.3f}</b>, nearer "
                "the first. Its interval overlaps subject · measured's, but paired save by save it sits "
                f"<b style='color:#eceae7'>{_sm['minus_subject_measured']:+.3f}</b> above it (95% "
                f"{_sm['minus_subject_measured_ci95'][0]:.3f} to {_sm['minus_subject_measured_ci95'][1]:.3f}; "
                f"{_sm['minus_share_at_or_below_zero']:.1%} of draws at or below zero), so the cover carries a "
                "little of the kind of screen too. A reading, not a test. Click a row's gold dot to light its five most "
                "agreeing saves in the field.</span>"
            ),
            floor_chart,
        ]
    )
    return (floor_chart,)


@app.cell
def _(THEN, field, floor_chart, r63):
    # layered charts expose the raw selection, not filtered rows
    _sel = (floor_chart.selections or {}).get("pick") or {}
    _labels = [f"{a} · {b}" for a, b in r63.ALL_PAIRS]
    _hl = []
    if _sel.get("pair"):
        _p = str(_sel["pair"][0]).replace("  (new)", "")
        if _p in _labels:
            _a, _b = r63.ALL_PAIRS[_labels.index(_p)]
            _ps = THEN["pairs"][f"{_a}|{_b}"]["per_save"]
            _hl = sorted(range(len(_ps)), key=lambda i: -_ps[i])[:5]
    field.highlight = _hl
    return


@app.cell
def _(MUTED, NULLS, ROWS, THEN, alt, get_view, house, mo, np, pd, r63):
    _v = get_view()
    _pi = _v["pair"]
    if _v["pinned"] >= 0 and _v["pin_space"] >= 0 and _v["pin_space"] != _v["space"]:
        _s = {r63.SPACES[_v["pin_space"]], r63.SPACES[_v["space"]]}
        _pi = next(i for i, p in enumerate(r63.ALL_PAIRS) if set(p) == _s)
    _a, _b = r63.ALL_PAIRS[_pi]
    _key = f"{_a}|{_b}"
    _obs = np.asarray(THEN["pairs"][_key]["per_save"])
    _nc = NULLS["_null_counts"][_key]
    _K = r63.K
    _hist_null = np.stack([np.bincount(r, minlength=_K + 1) for r in _nc])
    _lo, _hi = np.percentile(_hist_null, [0.5, 99.5], axis=0)
    _top_c = int(
        max(
            np.flatnonzero(np.bincount(_obs, minlength=_K + 1)).max(),
            np.flatnonzero(_hi >= 1).max(),
        )
    )
    _rows = []
    for _c in range(_top_c + 2):
        _who = np.flatnonzero(_obs == _c)
        _top = sorted(_who, key=lambda i: -ROWS[i]["steadiness"])[:5]
        _rows.append(
            {
                "shared": _c,
                "saves": len(_who),
                "lo": float(_lo[_c]),
                "hi": float(_hi[_c]),
                "titles": " | ".join(ROWS[i]["title"][:60] for i in _top),
                "what": "saves, observed",
            }
        )
    HIST_DF = pd.DataFrame(_rows)
    HIST_IDX = {c: np.flatnonzero(_obs == c).tolist() for c in range(_K + 1)}
    _dom = ["saves, observed", "where 99% of 200 shuffled pairings put each bar"]
    _mid = r63._magma_hex([0.62])[0]
    _col = alt.Color(
        "what:N",
        scale=alt.Scale(domain=_dom, range=[_mid, MUTED]),
        title=None,
        legend=alt.Legend(symbolOpacity=1),
    )
    _hpick = alt.selection_point(fields=["shared"], on="click", name="bar")
    _env = (
        alt.Chart(HIST_DF.assign(what=_dom[1]))
        .mark_bar(opacity=0.35, width=34)
        .encode(
            x=alt.X(
                "shared:O",
                axis=alt.Axis(labelAngle=0),
                title=f"neighbors a save keeps between {_a} and {_b} (of 15)",
            ),
            y="lo:Q",
            y2="hi:Q",
            color=_col,
            tooltip=[
                alt.Tooltip("shared:O", title="shared"),
                alt.Tooltip("lo:Q", format=".0f", title="shuffled, 0.5th percentile"),
                alt.Tooltip("hi:Q", format=".0f", title="shuffled, 99.5th percentile"),
            ],
        )
    )
    _bars = (
        alt.Chart(HIST_DF)
        .mark_bar(width=12)
        .encode(
            x="shared:O",
            y=alt.Y("saves:Q", title="saves"),
            color=_col,
            opacity=alt.condition(_hpick, alt.value(1), alt.value(0.45)),
            tooltip=[
                alt.Tooltip("shared:O", title="shared"),
                alt.Tooltip("saves:Q"),
                alt.Tooltip("titles:N", title="steadiest five"),
            ],
        )
        .add_params(_hpick)
    )
    _z = THEN["pairs"][_key]["zero_share"]
    _htitle = alt.TitleParams(
        f"Do saves keep more of their {_a} neighbors in {_b} than a shuffled pairing would?",
        subtitle=[
            "colored bars: how many saves keep 0, 1, 2 ... of their 15 neighbors",
            "grey boxes: where 99% of 200 shuffled pairings put each bar; bars above the box at the "
            "right and below it at the left mean real agreement",
        ],
        subtitleColor=MUTED,
        subtitleFontSize=12,
        subtitleFont="Besley, Georgia, serif",
    )
    hist_chart = mo.ui.altair_chart(
        house((_env + _bars).properties(width="container", height=280, title=_htitle)),
        legend_selection=False,
    )
    mo.vstack(
        [
            mo.md(
                f"## Every save's agreement, {_a} · {_b}\n<span style='color:#9a968f'>Follows the field: "
                "the relief pair, or the two spaces a pinned save was carried between. Grey is the range "
                "200 shuffled pairings put in each bin (0.5th to 99.5th percentile); bins past "
                f"{_top_c + 1} are empty in both and cut. {_z:.0%} of saves share none of their neighbors. "
                "Click a bar to light its saves in the field.</span>"
            ),
            hist_chart,
        ]
    )
    return HIST_IDX, hist_chart


@app.cell
def _(HIST_IDX, field, hist_chart):
    _sel = (hist_chart.selections or {}).get("bar") or {}
    if _sel.get("shared"):
        field.highlight = [int(i) for i in HIST_IDX[int(_sel["shared"][0])]]
    return


@app.cell
def _(LAYERS, ROWS, THEN, base64, mo, np, r63):
    def _strip(k):
        cells = [r63.cell_png(LAYERS[0], k, 2)] + [r63.cell_png(LAYERS[j], k) for j in range(1, 9)]
        imgs = "".join(
            f"<img src='data:image/png;base64,{base64.b64encode(c).decode()}' "
            f"style='height:{68 if j == 0 else 45}px;{'margin-right:10px;' if j == 0 else ''}'>"
            for j, c in enumerate(cells)
        )
        r = ROWS[k]
        return (
            f"<div style='display:flex;align-items:center;gap:3px;margin:6px 0'>{imgs}"
            f"<div style='margin-left:12px;font-size:13px;max-width:340px'>{r['title']}"
            f"<div style='color:#9a968f;font-size:12px'>{r['creator']} · {r['date']} · youtube · "
            f"{THEN['pairs']['cover|shown']['per_save'][k]} of 15 shared</div></div></div>"
        )

    _cs = np.asarray(THEN["pairs"]["cover|shown"]["per_save"])
    _st = np.asarray([r["steadiness"] for r in ROWS])
    _agree = np.argsort(-_cs * 10 - _st)[:5]
    _zero = np.flatnonzero(_cs == 0)
    _adv = _zero[np.argsort(-_st[_zero])][:5]
    mo.vstack(
        [
            mo.md(
                "## Where the cover agrees with the footage, and where it advertises\n"
                "<span style='color:#9a968f'>Each row: the cover, then eight tiles spread over the video. "
                "Above, the saves whose cover and footage share the most neighbors; below, saves that share "
                "none even though their footage is steady (one look the whole way through), so the "
                "disagreement is not the footage wandering.</span>"
            ),
            mo.md("### Cover and footage agree"),
            mo.Html("".join(_strip(int(k)) for k in _agree)),
            mo.md("### The cover sells something the footage does not show"),
            mo.Html("".join(_strip(int(k)) for k in _adv)),
        ]
    )
    return


@app.cell
def _(GOLD, MUTED, NOW, NOW_NOTE, TEXT, THEN, TODAY, alt, house, mo, pd, r63, table):
    _rows, _diff = [], []
    for _a, _b in r63.ALL_PAIRS:
        _k = f"{_a}|{_b}"
        _t, _d = THEN["pairs"][_k], TODAY["pairs"][_k]
        _rows.append(
            {
                "pair": f"{_a} · {_b}" + (" (new)" if _t["new"] else ""),
                "then": f"{_t['observed']:.3f}",
                "today": f"{_d['observed']:.3f}",
                "now (456)": f"{NOW['pairs'][_k]['observed']:.3f}" if NOW else "pending",
                "today minus then": f"{_d['observed'] - _t['observed']:+.3f}",
                "same creator removed": f"{_t['no_same_creator']:.3f}",
                "shuffled, 0.5% to 99.5%": f"{_t['null_p0_5']:.3f} to {_t['null_p99_5']:.3f}",
            }
        )
        _lab = f"{_a} · {_b}"
        _diff += [
            {
                "pair": _lab,
                "what": "a resample of the saves alone (95%)",
                "x": _t["boot_ci95"][0] - _t["observed"],
                "x2": _t["boot_ci95"][1] - _t["observed"],
            },
            {
                "pair": _lab,
                "what": "today minus then",
                "x": _d["observed"] - _t["observed"],
                "x2": None,
            },
        ]
    _dom = ["a resample of the saves alone (95%)", "today minus then"]
    _col = alt.Color("what:N", scale=alt.Scale(domain=_dom, range=[MUTED, GOLD]), legend=None)
    _df = pd.DataFrame(_diff)
    _df["label"] = _df["x"].map(lambda v: f"{v:+.3f}")
    _x = alt.X(
        "x:Q",
        title="difference in shared-neighbor share",
        scale=alt.Scale(domain=[-0.03, 0.03]),
        axis=alt.Axis(values=[-0.03, -0.02, -0.01, 0, 0.01, 0.02, 0.03], format="+.2f"),
    )
    _y = alt.Y("pair:N", sort=None, title=None, axis=alt.Axis(labelLimit=240))
    _band = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == _dom[0])
        .mark_rule(strokeWidth=14, opacity=0.35)
        .encode(
            x=_x,
            x2="x2:Q",
            y=_y,
            color=_col,
            tooltip=[
                "pair",
                alt.Tooltip("x:Q", format="+.4f", title="95% from"),
                alt.Tooltip("x2:Q", format="+.4f", title="95% to"),
            ],
        )
    )
    _tick = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == _dom[1])
        .mark_circle(size=150, opacity=1)
        .encode(
            x=_x,
            y=_y,
            color=_col,
            tooltip=["pair", alt.Tooltip("x:Q", format="+.4f", title="today minus then")],
        )
    )
    _tick_t = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == _dom[1])
        .mark_text(dx=12, align="left", fontSize=12, color=TEXT, font="Besley, Georgia, serif")
        .encode(x=_x, y=_y, text="label:N")
    )
    _maxd = float(_df.loc[_df["what"] == _dom[1], "x"].abs().max())
    _dtitle = alt.TitleParams(
        "Did any pair's agreement change between then and today? "
        + ("No: every difference is zero" if _maxd == 0 else f"At most {_maxd:.4f}"),
        subtitle=[
            "gold dot: today's shared-neighbor share minus the record's, per pair",
            "grey bar: how far resampling the saves alone moves that share (95%), for scale",
        ],
        subtitleColor=MUTED,
        subtitleFontSize=12,
        subtitleFont="Besley, Georgia, serif",
    )
    _v = {
        "cover_is_one_in_five": "The cover and the footage agree on about one neighbor in five, far above the shuffle.",
        "shown_follows_subject_like_cover": "What is shown follows the subject about as much as the cover does.",
        "measured_near_independent": "The measured look is close to independent of the subject: above chance, under half of what shown carries.",
    }

    def _word(c, k):
        if c is None:
            return "<span style='color:#9a968f'>pending</span>"
        _r = c["verdicts"][k]
        if _r is None:
            return "<i style='color:#f2b950'>undecided</i>"
        return "holds" if _r else "<span style='color:#ff4d6d'>fails</span>"

    _vr = "".join(
        f"<tr><td style='padding:4px 18px 4px 0'>{t}</td><td style='padding-right:18px'>{_word(THEN, k)}</td>"
        f"<td style='padding-right:18px'>{_word(TODAY, k)}</td><td>{_word(NOW, k)}</td></tr>"
        for k, t in _v.items()
    )
    _disagree = [k for k in _v if THEN["verdicts"][k] != TODAY["verdicts"][k]]
    _smc = THEN["shown_minus_cover"]
    _byk = ", ".join(f"{k}: {v:+.3f}" for k, v in _smc["by_k"].items())
    _cols = list(_rows[0])
    mo.vstack(
        [
            mo.md(
                "## The claim, run twice\n<span style='color:#9a968f'>claim() in "
                "scripts/replicate/63_subject_vs_footage.py returns the measured quantities and whether "
                "each sentence of the record holds. The thresholds (cover · shown within 0.15 to 0.25 and "
                "above the shuffle's 99.5th percentile; subject · measured above the shuffle and under half of "
                "subject · shown) encode the README's wording after the fact and were not registered beforehand. "
                "The middle sentence is decided only when every resampler agrees; it is undecided when they "
                "do not.</span>"
            ),
            mo.Html(
                "<table style='font-size:15px;border-collapse:collapse'><tr style='color:#9a968f'>"
                "<td></td><td style='padding-right:18px'>then</td><td style='padding-right:18px'>today</td>"
                f"<td>now ({NOW_NOTE})</td></tr>{_vr}</table>"
            ),
            table(_rows, _cols, num=tuple(_cols[1:])),
            mo.ui.altair_chart(
                house(
                    (_band + _tick + _tick_t).properties(
                        width="container", height=230, title=_dtitle
                    )
                ),
                chart_selection=False,
                legend_selection=False,
            ),
            mo.md(
                f"""
<div style="font-size:16px;line-height:1.55">

<b>Then and today agree exactly</b>{"" if not _disagree else ", <span style='color:#ff4d6d'>except " + ", ".join(_disagree) + "</span>"}.
Subject and cover were re-read from live Chroma and are the record's to the last bit (lowest cosine between a live
vector and its frozen copy: 0.9999999999999996). Shown and measured were rebuilt by the same code from the same tile
vectors and looks.npz, so they cannot drift unless those files change. Every difference above is 0 and sits in the
middle of the spread a resample of the saves alone produces. <b>This replicates the code, not the corpus.</b>

<b>One sentence is undecided.</b> What is shown sits {_smc["observed"]:+.3f} above the cover in how much it follows the
subject, and about that much at every K tried ({_byk}). Whether that counts as "about as much" depends on the method.
The bootstrap the claim runs (seed 8) puts the 95% interval at {_smc["boot_ci95"][0]:.3f} to {_smc["boot_ci95"][1]:.3f},
its lower bound exactly zero; across {_smc["n_boot_seeds"]} bootstrap seeds the interval contains zero under only
{_smc["seed_share_inside"]:.1%} of them (lower bounds {_smc["seed_lower_bounds"][0]:+.4f} to {_smc["seed_lower_bounds"][1]:+.4f}).
A normal approximation gives z = {_smc["z"]:.2f} (p = {_smc["z_p"]:.3f}). Resampling whole creators
({_smc["n_creators"]} of them, since one creator's saves are not independent) gives {_smc["creator_ci95"][0]:+.3f} to
{_smc["creator_ci95"][1]:+.3f}, which contains zero. And "the interval contains zero" was never a test of sameness:
it is absence of evidence, so more saves would make the sentence fail more often. The record's sentence is neither
confirmed nor refuted.
</div>
"""
            ),
        ]
    )
    return


@app.cell
def _(ALIGN, GOLD, MUTED, RESEEDS, TEXT, alt, house, mo, np, pd, r63):
    _rows = []
    _others = [k for k in range(r63.N_RESEEDS) if k != r63.SEED]
    for _i, _s in enumerate(r63.SPACES):
        for _seed in _others:
            _rows.append(
                {
                    "space": _s,
                    "what": "19 other UMAP seeds",
                    "residual": float(RESEEDS["residual"][_i][_seed]),
                }
            )
        _rows.append(
            {
                "space": _s,
                "what": "today's layout",
                "residual": float(RESEEDS["residual"][_i][r63.SEED]),
            }
        )
    _df = pd.DataFrame(_rows)
    _df["label"] = _df["residual"].map(lambda v: f"{v:.3f}")
    _rx = alt.X(
        "residual:Q",
        scale=alt.Scale(domain=[-0.012, float(_df["residual"].max()) * 1.04], nice=False),
        axis=alt.Axis(values=[0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35], format=".2f"),
        title="Procrustes residual against the record's layout (0 = the same map)",
    )
    _ry = alt.Y("space:N", sort=list(r63.SPACES), title=None, axis=alt.Axis(labelFontSize=13))
    _rtip = ["space", "what", alt.Tooltip("residual:Q", format=".3f")]
    _seeds_m = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == "19 other UMAP seeds")
        .mark_tick(color=MUTED, thickness=2, size=24, opacity=0.55)
        .encode(x=_rx, y=_ry, tooltip=_rtip)
    )
    _today_m = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == "today's layout")
        .mark_circle(color=GOLD, size=150, opacity=1)
        .encode(x=_rx, y=_ry, tooltip=_rtip)
    )
    _today_t = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == "today's layout")
        .mark_text(
            dx=10, dy=-11, align="left", fontSize=12, color=TEXT, font="Besley, Georgia, serif"
        )
        .encode(x=_rx, y=_ry, text="label:N")
    )
    _c = (_seeds_m + _today_m + _today_t).properties(
        title=alt.TitleParams(
            "Did the maps move between then and today? No: today's layout sits on the record's, at zero",
            subtitle=[
                "grey ticks: the same vectors refit with 19 other UMAP seeds, how far a refit alone moves the map",
                "gold dot: today's layout (seed 7), its distance from the record's",
            ],
            subtitleColor=MUTED,
            subtitleFontSize=12,
            subtitleFont="Besley, Georgia, serif",
        )
    )
    _med = {s: float(np.median(RESEEDS["residual"][i][_others])) for i, s in enumerate(r63.SPACES)}
    _ar, _ap = [], []
    for _s, _q in ALIGN.items():
        for _v in _q["null"]:
            _ar.append(
                {"space": _s, "what": "row-shuffled, then turned onto subject (200)", "r": _v}
            )
        _ap.append(
            {"space": _s, "r": _q["observed"], "p99": _q["p99"], "label": f"{_q['observed']:.2f}"}
        )
    _ax = alt.X(
        "r:Q",
        scale=alt.Scale(domain=[-0.05, 0.4]),
        axis=alt.Axis(format=".2f", tickCount=9),
        title="rank correlation of x with subject's x, as drawn in the field",
    )
    _ay = alt.Y("space:N", sort=list(r63.SPACES), title=None, axis=alt.Axis(labelFontSize=13))
    _apdf = pd.DataFrame(_ap)
    _ac = (
        alt.Chart(pd.DataFrame(_ar))
        .mark_tick(color=MUTED, thickness=1.5, size=24, opacity=0.1)
        .encode(x=_ax, y=_ay)
        + alt.Chart(_apdf)
        .mark_tick(color=TEXT, thickness=2, size=30)
        .encode(
            x=alt.X("p99:Q", scale=alt.Scale(domain=[-0.05, 0.4])),
            y=_ay,
            tooltip=["space", alt.Tooltip("p99:Q", format=".3f", title="99% of shuffles below")],
        )
        + alt.Chart(_apdf)
        .mark_circle(color=GOLD, size=150, opacity=1)
        .encode(x=_ax, y=_ay, tooltip=["space", alt.Tooltip("r:Q", format=".3f", title="as drawn")])
        + alt.Chart(_apdf)
        .mark_text(dx=12, align="left", fontSize=12, color=TEXT, font="Besley, Georgia, serif")
        .encode(x=_ax, y=_ay, text="label:N")
    ).properties(
        title=alt.TitleParams(
            "Does each map line up with subject more than turning it alone would make it?",
            subtitle=[
                "grey band: 200 maps with their rows shuffled, then turned onto subject, one faint tick each",
                "white tick: 99% of those fall left of it · gold dot: the map as drawn",
            ],
            subtitleColor=MUTED,
            subtitleFontSize=12,
            subtitleFont="Besley, Georgia, serif",
        )
    )
    _al = "; ".join(
        f"{s} {q['observed']:.2f} against {q['p50']:.2f} (99%: {q['p99']:.2f})"
        for s, q in ALIGN.items()
    )
    _above = [s for s, q in ALIGN.items() if q["observed"] > q["p99"]]
    _above_t = (
        "All three sit above"
        if len(_above) == len(ALIGN)
        else f"{', '.join(_above) or 'None'} sit above; the rest cannot be told from"
    )
    mo.vstack(
        [
            mo.md(
                "## Did the maps move?\n<span style='color:#9a968f'>Each map refit with 20 UMAP seeds; "
                "grey is how far a refit alone moves the whole layout. Today's layout (the same vectors, seed 7) "
                f"sits at zero. Median residual over the 19 other seeds: subject {_med['subject']:.3f}, cover {_med['cover']:.3f}, "
                f"shown {_med['shown']:.3f}, measured {_med['measured']:.3f}. In the field, <i>today</i> plays those "
                "refits as a jitter, then lands.</span>"
            ),
            mo.ui.altair_chart(
                house(_c.properties(width="container", height=220)),
                chart_selection=False,
                legend_selection=False,
            ),
            mo.md(
                "### How much of the agreement in the field is the turning?\n<span style='color:#9a968f'>"
                "The field turns every map onto subject's (rotation and mirror), so any map would line up a "
                "little. Grey is the same turn fitted to the map with its rows shuffled: the agreement turning "
                f"makes on its own. Drawn map against that: {_al}. {_above_t} what turning alone makes, "
                "on this one axis; the neighbor counts on this page are computed in the full spaces and do not "
                "depend on any turn.</span>"
            ),
            mo.ui.altair_chart(
                house(_ac.properties(width="container", height=190)),
                chart_selection=False,
                legend_selection=False,
            ),
        ]
    )
    return


@app.cell
def _(LAYERS, NULLS, ROWS, base64, field, mo, r63):
    import html as _html

    _seeds = r63.eye_seeds(ROWS)

    def _tiles(idx):
        return "".join(
            f'<img title="{_html.escape(ROWS[j]["title"], quote=True)}" src="data:image/png;base64,'
            f'{base64.b64encode(r63.cell_png(LAYERS[5], int(j))).decode()}" '
            'style="height:45px;width:80px;flex:none;display:block">'
            for j in idx
        )

    _count = {"n": 0}

    def _pin(k):
        def go(_):
            _count["n"] += 1
            field.request = {"pin": int(k), "pin_space": 2, "space": 3, "n": _count["n"]}

        return go

    # a UI element only talks back to Python when it is bound to a global
    eye_buttons = mo.ui.array(
        [mo.ui.button(label="pin in shown, carry to measured", on_click=_pin(k)) for k in _seeds]
    )
    _row = "display:flex;flex-direction:row;flex-wrap:nowrap;gap:3px;overflow:hidden;min-width:0"
    _blocks = []
    for _k, _b in zip(_seeds, eye_buttons, strict=True):
        _sh = len(set(NULLS["_nn"]["shown"][_k]) & set(NULLS["_nn"]["measured"][_k]))
        _blocks.append(
            mo.vstack(
                [
                    mo.hstack(
                        [
                            mo.md(
                                f"**{ROWS[_k]['title']}** <span style='color:#9a968f'>· {_sh} of 15 neighbors in both</span>"
                            ),
                            _b,
                        ],
                        justify="start",
                        gap=1,
                    ),
                    mo.Html(
                        "<div style='display:grid;grid-template-columns:110px minmax(0,1fr);gap:4px;align-items:center;width:100%'>"
                        f"<span style='color:#9a968f;font-size:13px'>by measured</span><div style='{_row}'>{_tiles(NULLS['_nn']['measured'][_k][:10])}</div>"
                        f"<span style='color:#9a968f;font-size:13px'>by shown</span><div style='{_row}'>{_tiles(NULLS['_nn']['shown'][_k][:10])}</div></div>"
                    ),
                ]
            )
        )
    mo.vstack(
        [
            mo.md(
                "## The eye check, live\n<span style='color:#9a968f'>Figure 02's four seeds with their ten "
                "nearest saves by measured look and by what is shown, one middle tile each. A button pins the seed "
                "in shown, sets its 15 nearest around it, then carries it to measured, so the field shows which of "
                "its neighbors survive. The tour at the top ends on the first of these.</span>"
            ),
            *_blocks,
        ]
    )
    return (eye_buttons,)


@app.cell
def _(MANIFEST, NEWC, mo, r63):
    import html as _html

    _n = len(NEWC["ids"])
    _has = int(NEWC["has_thumb"].sum())
    _ing = [str(x) for x in NEWC["ingested_at"]]
    _after = [str(t) for t, d in zip(NEWC["titles"], _ing, strict=True) if d[:10] > r63.RECORD_DAY]
    _failed = "".join(
        f"<li>{t}: {r}</li>"
        for t, r in zip(NEWC["failed_titles"], NEWC["failed_reasons"], strict=True)
    )
    _cmds = "".join(
        f"<div style='color:{'#9a968f' if c.startswith('#') else '#eceae7'};padding-left:{0 if c.startswith('#') else 14}px'>"
        f"{_html.escape(c)}</div>"
        for c in r63.pending_commands()
    )
    _shas = "".join(
        f"<tr><td style='color:#9a968f;padding-right:14px;font-variant-numeric:tabular-nums'>{v[:16]}</td><td>{k}</td></tr>"
        for k, v in {**MANIFEST["inputs"], **MANIFEST["derived"]}.items()
    )
    mo.vstack(
        [
            mo.md(
                f"""
## What is pending, and where everything came from

**Newcomers.** {_n} YouTube saves were ingested after the sprite sweep's corpus, whose last save came in on
{str(NEWC["corpus_last_ingested"])[:10]} ({min(_ing)[:10]} to {max(_ing)[:10]}).
{_n - len(_after)} of them predate the record's drawing on {r63.RECORD_DAY}, so the record already covered YouTube
saves only through {str(NEWC["corpus_last_ingested"])[:10]}; <b>this disagrees with the record's "426 of the 428
YouTube saves"</b>, which was {_n - len(_after)} saves stale on the day it was drawn.
{len(_after)} came after it ({", ".join(_after)}). Each has a subject vector, so the field places them in subject
only, by transform on the seed-7 fit (approximate). {_has} have a cover on disk, {_n - _has} do not; none has
sprites, tile vectors or a cover vector yet. Two saves never return:
<ul>{_failed}</ul>

**The real "now".** A rerun on the CUDA laptop turns today into a corpus of about 456 saves. When
now-456-spaces.npz appears in the replication folder this notebook runs the claim on it as a third column.
Measured standardizes its columns over whatever corpus it is given, so adding saves would move all 426 measured
vectors with no pixel changed; the recipe fits the standardization on the 426 and applies it to the newcomers.
The commands are a sketch; check the paths before running them (&lt;laptop&gt; is the CUDA laptop's ssh destination):
"""
            ),
            mo.Html(
                "<div style='font-family:Besley,Georgia,serif;font-size:13px;line-height:1.7;padding:10px 14px;"
                f"border-left:2px solid #2e2e36;background:#0d0d10'>{_cmds}</div>"
            ),
            mo.md(
                f"**Provenance.** umap-learn {MANIFEST['umap_learn']}, numpy {MANIFEST['numpy']}. sha256 prefixes:"
            ),
            mo.Html(f"<table style='font-size:13px'>{_shas}</table>"),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
