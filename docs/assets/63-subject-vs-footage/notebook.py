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
    from plot_assets import BG, DIM, FRAME, GOLD, MUTED, RED, TEXT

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
def _(NULLS, ROWS, THEN, TODAY_LAYOUTS, mo, r63):
    _SpriteField = r63.sprite_field_class()
    field = _SpriteField(**r63.field_inputs(ROWS, THEN, NULLS, TODAY_LAYOUTS), height=820)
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
def _(CEIL, RAMP, ROWS, alt, base64, field, get_view, house, mo, pd, r63):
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
                    axis=alt.Axis(format=".2f", tickCount=8),
                    title="cosine distance between a save's first-half and second-half footage",
                ),
                y=alt.Y("count():Q", title="saves"),
                color=alt.Color(
                    "what:N",
                    scale=alt.Scale(domain=["every save", "this save"], range=[RAMP[0], RAMP[3]]),
                    title=None,
                ),
            )
        )
        me = (
            alt.Chart(pd.DataFrame({"distance": [float(dist[p])], "what": ["this save"]}))
            .mark_rule(strokeWidth=3)
            .encode(x="distance:Q", color=alt.Color("what:N"))
        )
        pct = float((dist < dist[p]).mean())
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
                    house((bars + me).properties(width="container", height=140)),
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
def _(CEIL, DIM, MUTED, THEN, alt, house, mo, pd, r63):
    _ch = THEN["chance"]["count"] / r63.K  # a shared-neighbor share under no association
    _order = [f"{a} · {b}" for a, b in r63.ALL_PAIRS] + ["shown · shown (ceiling)"]
    _rows = []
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
    _pairs = list(FLOOR_DF["pair"].unique())
    _dom = [
        "pairing shuffled (200)",
        "observed",
        "same creator removed",
        "95% over saves",
        "ceiling, first vs second half",
        "ceiling, random halves",
        "written before computing",
    ]
    _r5 = r63._magma_hex([0.5, 0.62, 0.74, 0.86, 0.95])
    _rng = [DIM, _r5[2], _r5[1], _r5[0], _r5[4], _r5[3], MUTED]
    _col = alt.Color("mark:N", scale=alt.Scale(domain=_dom, range=_rng), title=None)
    _y = alt.Y("pair:N", sort=_pairs, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=13))
    _x = alt.X(
        "x:Q",
        scale=alt.Scale(type="log", domain=[0.7, 32]),
        axis=alt.Axis(values=[0.75, 1, 1.5, 2, 3, 5, 7, 10, 15, 20, 30], format="~g"),
        title="shared-neighbor share as a multiple of chance (log scale; 1 = no association)",
    )
    _tip = [
        "pair",
        "mark",
        alt.Tooltip("share:Q", format=".3f", title="share of 15"),
        alt.Tooltip("x:Q", format=".2f", title="times chance"),
    ]
    _pick = alt.selection_point(fields=["pair"], on="click", name="pick")
    _base = alt.Chart(FLOOR_DF).encode(y=_y)
    _null = (
        _base.transform_filter(alt.datum.mark == "pairing shuffled (200)")
        .mark_tick(thickness=1, size=22, opacity=0.5)
        .encode(x=_x, color=_col)
    )
    _ci = (
        _base.transform_filter(alt.datum.mark == "95% over saves")
        .mark_rule(strokeWidth=7, opacity=0.55)
        .encode(x=_x, x2="x2:Q", color=_col)
    )
    _ceil = (
        _base.transform_filter(alt.FieldOneOfPredicate(field="mark", oneOf=_dom[4:6]))
        .mark_rule(strokeWidth=4)
        .encode(
            x=_x,
            x2="x2:Q",
            color=_col,
            tooltip=["mark", alt.Tooltip("x:Q", format=".1f"), alt.Tooltip("x2:Q", format=".1f")],
        )
    )
    _ceil_t = (
        alt.Chart(
            pd.DataFrame(
                {
                    "pair": [_cl, _cl],
                    "x": [(_hh * _hf) ** 0.5 / _ch, (_rh * _rf) ** 0.5 / _ch],
                    "t": ["first half vs second, to half vs whole", "random halves"],
                    "dy": [-14, 16],
                }
            )
        )
        .mark_text(fontSize=11, color=MUTED, font="Besley, Georgia, serif")
        .encode(x="x:Q", y=alt.Y("pair:N", sort=_pairs), text="t:N", yOffset="dy:Q")
    )
    _obs = (
        _base.transform_filter(alt.datum.mark == "observed")
        .mark_tick(thickness=4, size=26)
        .encode(
            x=_x,
            color=_col,
            opacity=alt.condition(_pick, alt.value(1), alt.value(0.4)),
            tooltip=_tip,
        )
        .add_params(_pick)
    )
    _ns = (
        _base.transform_filter(alt.datum.mark == "same creator removed")
        .mark_point(shape="diamond", filled=False, size=120, strokeWidth=2)
        .encode(x=_x, color=_col, tooltip=_tip)
    )
    _fork = (
        _base.transform_filter(alt.datum.mark == "written before computing")
        .mark_tick(thickness=1.5, size=30, strokeDash=[3, 3])
        .encode(x=_x, color=_col)
    )
    _forkt = (
        alt.Chart(
            pd.DataFrame(
                {
                    "pair": [_sixth, _sixth],
                    "x": [v / _ch for v in r63.FORK.values()],
                    "t": ["cover is mostly subject", "cover carries kind of screen"],
                }
            )
        )
        .mark_text(dy=24, fontSize=11, color=MUTED, font="Besley, Georgia, serif")
        .encode(x="x:Q", y=alt.Y("pair:N", sort=_pairs), text="t:N")
    )
    floor_chart = mo.ui.altair_chart(
        house(
            (_null + _ci + _ceil + _ceil_t + _obs + _ns + _fork + _forkt).properties(
                width="container", height=470
            )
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
                "little of the kind of screen too. A reading, not a test. Click a row to light its five most "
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
def _(DIM, NULLS, ROWS, THEN, alt, get_view, house, mo, np, pd, r63):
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
                "what": "observed",
            }
        )
    HIST_DF = pd.DataFrame(_rows)
    HIST_IDX = {c: np.flatnonzero(_obs == c).tolist() for c in range(_K + 1)}
    _dom = ["observed", "pairing shuffled, 99% of 200"]
    _mid = r63._magma_hex([0.62])[0]
    _col = alt.Color("what:N", scale=alt.Scale(domain=_dom, range=[_mid, DIM]), title=None)
    _hpick = alt.selection_point(fields=["shared"], on="click", name="bar")
    _env = (
        alt.Chart(HIST_DF.assign(what=_dom[1]))
        .mark_bar(opacity=0.9, width=30)
        .encode(
            x=alt.X(
                "shared:O",
                axis=alt.Axis(labelAngle=0),
                title=f"neighbors shared by {_a} and {_b}, of 15",
            ),
            y="lo:Q",
            y2="hi:Q",
            color=_col,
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
    hist_chart = mo.ui.altair_chart(
        house((_env + _bars).properties(width="container", height=260)),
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
def _(DIM, NOW, NOW_NOTE, RAMP, THEN, TODAY, alt, house, mo, pd, r63, table):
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
    _col = alt.Color("what:N", scale=alt.Scale(domain=_dom, range=[DIM, RAMP[2]]), title=None)
    _df = pd.DataFrame(_diff)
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
        .mark_rule(strokeWidth=14)
        .encode(x=_x, x2="x2:Q", y=_y, color=_col)
    )
    _tick = (
        alt.Chart(_df)
        .transform_filter(alt.datum.what == _dom[1])
        .mark_tick(thickness=4, size=24)
        .encode(x=_x, y=_y, color=_col)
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
                house((_band + _tick).properties(width="container", height=230)),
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
def _(ALIGN, DIM, RAMP, RESEEDS, alt, house, mo, np, pd, r63):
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
        _rows.append({"space": _s, "what": "today's layout", "residual": 0.0})
    _df = pd.DataFrame(_rows)
    _col = alt.Color(
        "what:N",
        scale=alt.Scale(domain=["19 other UMAP seeds", "today's layout"], range=[DIM, RAMP[2]]),
        title=None,
    )
    _c = (
        alt.Chart(_df)
        .mark_tick(thickness=3, size=26)
        .encode(
            x=alt.X(
                "residual:Q",
                axis=alt.Axis(tickCount=8, format=".2f"),
                title="Procrustes residual against the record's layout (0 = the same map)",
            ),
            y=alt.Y("space:N", sort=list(r63.SPACES), title=None),
            color=_col,
            tooltip=["space", "what", alt.Tooltip("residual:Q", format=".3f")],
        )
    )
    _med = {s: float(np.median(RESEEDS["residual"][i][_others])) for i, s in enumerate(r63.SPACES)}
    _ar = []
    for _s, _q in ALIGN.items():
        for _v in _q["null"]:
            _ar.append(
                {"space": _s, "what": "row-shuffled, then turned onto subject (200)", "r": _v}
            )
        _ar.append({"space": _s, "what": "the map as drawn", "r": _q["observed"]})
    _adom = ["row-shuffled, then turned onto subject (200)", "the map as drawn"]
    _ac = (
        alt.Chart(pd.DataFrame(_ar))
        .mark_tick(thickness=2, size=24)
        .encode(
            x=alt.X(
                "r:Q",
                scale=alt.Scale(domain=[-0.05, 0.4]),
                axis=alt.Axis(format=".2f", tickCount=9),
                title="rank correlation of x with subject's x, as drawn in the field",
            ),
            y=alt.Y("space:N", sort=list(r63.SPACES), title=None),
            color=alt.Color(
                "what:N", scale=alt.Scale(domain=_adom, range=[DIM, RAMP[1]]), title=None
            ),
            opacity=alt.condition(alt.datum.what == _adom[1], alt.value(1), alt.value(0.5)),
            tooltip=["space", "what", alt.Tooltip("r:Q", format=".3f")],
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
                house(_c.properties(width="container", height=200)),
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
                house(_ac.properties(width="container", height=160)),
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
