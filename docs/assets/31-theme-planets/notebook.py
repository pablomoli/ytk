# /// script
# [tool.marimo.opengraph]
# title = "31 · Theme planets"
# description = "Flipped: refit beats slice on random item sets too, and not everywhere."
# ///
"""E31, re-asked: does each theme still deserve its own survey, and do the
planets still sort into Sudarsky classes, on today's data?

Reads map files and the caches written by scripts/replicate/31_theme_planets.py
(harvest, nulls, seedpos) under ~/.ytk/replications/31-theme-planets/; no
model, no live store.

    uv run --group figures marimo edit docs/assets/31-theme-planets/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full",
    app_title="E31 · theme planets, then and now",
    css_file="../notebook.css",
)


@app.cell
def _():
    import datetime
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
    from plot_assets import BG, DIM, GOLD, MUTED, RED, TEXT, saturated_magma

    _spec = importlib.util.spec_from_file_location(
        "r31", REPO / "scripts" / "replicate" / "31_theme_planets.py"
    )
    r31 = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(r31)

    HUB = "http://127.0.0.1:6969/vault-media/"
    RAMP = [to_hex(saturated_magma()(x)) for x in (0.30, 0.46, 0.62, 0.78, 0.9, 0.98)]
    # globes and the clock inline every item row
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        DIM,
        GOLD,
        HUB,
        MUTED,
        RAMP,
        RED,
        REPO,
        TEXT,
        alt,
        datetime,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
        r31,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Theme planets, then and now

    **The claim (E31, August 10).** Take the five largest themes. For each,
    a UMAP-3D fitted on the theme's notes alone (the *refit*) keeps each
    note's true neighbors better than the theme's corner of the big map
    (the *slice*): trustworthiness rises on all five, mean **+0.0389**.
    Side findings: refit worlds are Pangeas (land 53-63% becomes 71-85%),
    and the Sudarsky taxonomy is degenerate, four of five planets class V,
    because the largest themes are the ones being fed.

    **Re-asked here on three skies.** The record's own map (August 10) is
    gone; the map rebuilt the next morning on the same data is its closest
    sibling, though it already cuts different themes. Against it, two
    December rebuilds: today's 799 items under August's themes (only the
    data moved), and under October's themes (data and themes moved). Every
    difference is drawn inside what a reseed alone produces.
    """)
    return


@app.cell
def _(REPO, json, mo, r31):
    ARMS = {
        k: json.loads((r31.REPL / f"arms-{k}.json").read_text())
        for k in r31.SKIES
        if (r31.REPL / f"arms-{k}.json").exists()
    }
    mo.stop(
        not ARMS,
        mo.md("_No arms yet: run `scripts/replicate/31_theme_planets.py harvest`, then `nulls`._"),
    )
    SEEDPOS = {
        k: json.loads((r31.REPL / f"seedpos-{k}.json").read_text())
        for k in ARMS
        if (r31.REPL / f"seedpos-{k}.json").exists()
    }
    RECORD = json.loads((REPO / "docs/assets/31-theme-planets/planets.json").read_text())
    NAMES = r31.SKY_NAMES
    return ARMS, NAMES, RECORD, SEEDPOS


@app.cell
def _(ARMS, json, np, r31):
    # titles, sources, dates and covers for every item, keyed like the caches
    POINTS = {
        k: {r31.key(p): p for p in json.loads(r31.SKIES[k].read_text())["points"] if "c3" in p}
        for k in ARMS
    }
    VECS = {}
    for _k in ARMS:
        _z = np.load(r31.REPL / f"vectors-{_k}.npz")
        VECS[_k] = dict(zip(_z["keys"].tolist(), _z["vecs"].astype(float)))
    return POINTS, VECS


@app.function
def house(chart, background):
    """Dark ground, serif furniture: the house style for every chart below."""
    return (
        chart.properties(background=background)
        .configure_axis(
            labelColor="#9a968f",
            titleColor="#9a968f",
            gridColor="#1a1a20",
            domainColor="#3a3a42",
            tickColor="#3a3a42",
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
            labelLimit=280,
        )
        .configure_title(
            color="#eceae7",
            font="serif",
            fontSize=15,
            anchor="start",
            subtitleColor="#9a968f",
            subtitleFont="serif",
            subtitleFontSize=12,
        )
        .configure_legend(
            labelColor="#eceae7",
            titleColor="#9a968f",
            labelFont="serif",
            titleFont="serif",
            labelFontSize=12,
            titleFontSize=12,
            labelLimit=320,
        )
        .configure_header(labelColor="#eceae7", labelFont="serif", titleColor="#9a968f")
        .configure_view(stroke=None)
    )


@app.cell
def _(ARMS, NAMES, RECORD, mo, np, pd):
    def _row(name, items, planets, holds, wins, deltas, lands, classes, extra=""):
        return {
            "sky": name,
            "claim holds": "yes" if holds else "NO",
            "items": items,
            "refit wins": f"{wins} of {len(planets)}",
            "mean trust gain": f"{np.mean(deltas):+.4f}",
            "largest gain": f"{np.max(deltas):+.4f}",
            "smallest gain": f"{np.min(deltas):+.4f}",
            "land, slice to refit": f"{np.mean([a for a, _ in lands]):.0%} to {np.mean([b for _, b in lands]):.0%}",
            "classes": classes,
            "activity as of": extra,
        }

    def _classes(ps):
        from collections import Counter

        c = Counter(p["cls"] for p in ps)
        return " · ".join(f"{k}×{c[k]}" for k in ("V", "IV", "III", "II", "I") if c[k])

    _rows = [
        _row(
            "Aug 10 · the record (README)",
            641,
            RECORD,
            all(p["refit"]["trust"] > p["slice"]["trust"] for p in RECORD),
            sum(p["refit"]["trust"] > p["slice"]["trust"] for p in RECORD),
            [p["refit"]["trust"] - p["slice"]["trust"] for p in RECORD],
            [(p["slice"]["land_frac"], p["refit"]["land_frac"]) for p in RECORD],
            _classes(RECORD),
            "2026-08-10",
        )
    ] + [
        _row(
            NAMES[k],
            a["n_points"],
            a["planets"],
            a["holds"],
            a["wins"],
            [p["delta"] for p in a["planets"]],
            [(p["slice"]["land_frac"], p["refit"]["land_frac"]) for p in a["planets"]],
            _classes(a["planets"]),
            a["day"],
        )
        for k, a in ARMS.items()
    ]
    mo.vstack(
        [
            mo.md(
                "## The verdict on each sky\n"
                "`claim()` in `scripts/replicate/31_theme_planets.py` is the record's verdict as a "
                "function: top five themes, slice and refit (seed 42) each spread to visibility, "
                "trustworthiness on the theme's own stored vectors. It holds when every planet's gain is positive."
            ),
            mo.ui.table(pd.DataFrame(_rows), selection=None, show_column_summaries=False),
        ]
    )
    return


@app.cell
def _(ARMS, NAMES, mo, np):
    _lines = []
    for _k, _a in ARMS.items():
        _lose = [p for p in _a["planets"] if p["delta"] <= 0]
        _rand = [r["delta"] for p in _a["planets"] for r in p["null_random"]]
        _lines.append(
            f"- **{NAMES[_k]}**: refit wins {_a['wins']} of 5"
            + (f"; it loses on *{_lose[0]['label']}* ({_lose[0]['delta']:+.4f})" if _lose else "")
            + f". The same contest on random same-size sets gains {np.mean(_rand):+.3f} on average,"
            f" positive in {np.mean(np.asarray(_rand) > 0):.0%} of draws."
        )
    mo.md(
        "**What moved.** The one theme that loses is shader craft, on both December skies, and its gain sits "
        "inside the reseed spread. More striking: refit beats slice on random sets of items too, so most of the "
        "win is what any small survey gains by being fitted alone, not something themes earn.\n\n"
        + "\n".join(_lines)
    )
    return


@app.cell
def _(ARMS, BG, GOLD, MUTED, NAMES, RECORD, RED, TEXT, alt, mo, pd):
    _x = alt.X(
        "delta:Q",
        title="trust gain, refit minus slice (trustworthiness)",
        scale=alt.Scale(domain=[-0.1, 0.16]),
    )

    def _panel(title, obs, reseed, rand, order, mark_color, shape):
        y = alt.Y("planet:N", sort=order, title=None)
        layers = [
            alt.Chart(pd.DataFrame({"delta": [0.0]}))
            .mark_rule(stroke=RED, strokeDash=[4, 3], strokeWidth=1.5)
            .encode(x="delta:Q")
        ]
        if len(reseed):
            # 64 faint ticks per row pile into the reseed band
            layers += [
                alt.Chart(reseed)
                .mark_tick(color=MUTED, opacity=0.22, thickness=1.5, size=22)
                .encode(
                    x=_x,
                    y=y,
                    tooltip=[
                        "planet:N",
                        alt.Tooltip("delta:Q", format="+.4f", title="reseed gain"),
                    ],
                ),
                alt.Chart(rand)
                .transform_calculate(j="15 + random() * 7")
                .mark_point(size=40, strokeWidth=1.2, filled=False, color=MUTED, opacity=0.85)
                .encode(
                    x=_x,
                    y=y,
                    yOffset=alt.YOffset("j:Q", scale=None),
                    tooltip=[
                        "planet:N",
                        alt.Tooltip("delta:Q", format="+.4f", title="random-set gain"),
                    ],
                ),
            ]
        layers += [
            alt.Chart(obs)
            .mark_point(size=150, filled=True, opacity=1, color=mark_color, shape=shape, stroke=BG)
            .encode(
                x=_x,
                y=y,
                tooltip=["planet:N", "n:Q", alt.Tooltip("delta:Q", format="+.4f", title="gain")],
            ),
            alt.Chart(obs)
            .transform_calculate(label="format(datum.delta, '+.3f')")
            .mark_text(dy=-14, font="serif", fontSize=12, color=TEXT)
            .encode(x=_x, y=y, text="label:N"),
        ]
        return alt.layer(*layers).properties(width=420, height=260, title=title)

    _rec = pd.DataFrame(
        [
            {
                "planet": p["label"],
                "n": p["n"],
                "delta": p["refit"]["trust"] - p["slice"]["trust"],
            }
            for p in RECORD
        ]
    )
    _panels = [
        _panel(
            "Aug 10 · the record (no seeds kept)",
            _rec,
            pd.DataFrame(),
            pd.DataFrame(),
            _rec.planet.tolist(),
            TEXT,
            "diamond",
        )
    ]
    for _k, _a in ARMS.items():
        _obs, _res, _rnd = [], [], []
        for _p in _a["planets"]:
            _obs.append({"planet": _p["label"], "n": _p["n"], "delta": _p["delta"]})
            _res += [
                {"planet": _p["label"], "delta": r["trust"] - s["trust"]}
                for r in _p["null_refit"]
                for s in _p["null_slice"]
            ]
            _rnd += [{"planet": _p["label"], "delta": r["delta"]} for r in _p["null_random"]]
        _order = [p["label"] for p in _a["planets"]]
        _panels.append(
            _panel(
                NAMES[_k],
                pd.DataFrame(_obs),
                pd.DataFrame(_res),
                pd.DataFrame(_rnd),
                _order,
                GOLD,
                "circle",
            )
        )

    mo.vstack(
        [
            mo.md(
                "## Is the gain bigger than a reseed, and is it about themes at all?\n"
                "Each row is a planet. Grey band: the gain under every pairing of 8 refit seeds with 8 "
                "reseeded superplanets, so where the gain sits when only the dice change. Grey rings: the "
                "same refit-versus-slice contest run on a random set of items of the same size, no theme at all."
            ),
            house(
                alt.vconcat(
                    alt.hconcat(*_panels[:2], spacing=40),
                    alt.hconcat(*_panels[2:], spacing=40),
                    spacing=30,
                    title=alt.TitleParams(
                        "Does fitting a theme alone keep neighbors better than its corner of the big map?",
                        subtitle=[
                            "dot: this sky's gain (seed 42), value above it, rings below the band · white diamond: the record's gain"
                            " · right of the red dashed line = refit wins",
                            "grey band: 64 reseeds of the same theme · grey rings: 8 random item sets"
                            " of the same size, no theme",
                        ],
                    ),
                ).resolve_scale(y="independent"),
                BG,
            ),
        ]
    )
    return


@app.cell
def _(ARMS, NAMES, mo):
    sky_pick = mo.ui.dropdown(
        {NAMES[k]: k for k in ARMS}, value=NAMES[list(ARMS)[min(1, len(ARMS) - 1)]], label="sky"
    )
    return (sky_pick,)


@app.cell
def _(ARMS, mo, sky_pick):
    _labels = [p["label"] for p in ARMS[sky_pick.value]["planets"]]
    planet_pick = mo.ui.dropdown(_labels, value=_labels[0], label="planet")
    return (planet_pick,)


@app.cell
def _(np, orthogonal_procrustes):
    def lonlat(v):
        return float(np.degrees(np.arctan2(v[1], v[0]))), float(
            np.degrees(np.arcsin(np.clip(v[2], -1, 1)))
        )

    def align(a, b):
        """Rotation (mirror allowed, UMAP may flip) taking b onto a."""
        r, _ = orthogonal_procrustes(b, a)
        out = b @ r
        return out / np.linalg.norm(out, axis=1, keepdims=True), r

    def kept(vecs, pos, k=10):
        """Per item: share of its k nearest notes by meaning that are also
        among its k nearest on the sphere."""
        vn = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
        sv, sp = vn @ vn.T, pos @ pos.T
        np.fill_diagonal(sv, -9)
        np.fill_diagonal(sp, -9)
        nv = np.argsort(-sv, axis=1)[:, :k]
        nq = np.argsort(-sp, axis=1)[:, :k]
        return np.asarray([len(set(a) & set(b)) / k for a, b in zip(nv, nq)])

    def caps(pos, r_deg, arm, n=40):
        """GeoJSON caps of radius r_deg around each item, wound clockwise so
        d3 fills the small side of the sphere."""
        feats = []
        r = np.radians(r_deg)
        for v in pos:
            v = v / np.linalg.norm(v)
            u = np.cross(v, [0, 0, 1.0])
            if np.linalg.norm(u) < 1e-6:
                u = np.cross(v, [0, 1.0, 0])
            u /= np.linalg.norm(u)
            w = np.cross(v, u)
            ring = [
                list(lonlat(np.cos(r) * v + np.sin(r) * (np.cos(a) * u + np.sin(a) * w)))
                for a in np.linspace(0, -2 * np.pi, n + 1)
            ]
            feats.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": [ring]},
                    "properties": {"arm": arm},
                }
            )
        return feats

    return align, caps, kept


@app.cell
def _(BG, DIM, MUTED, TEXT, alt):
    def globe(
        df,
        mix_name,
        mix_label,
        color,
        land=None,
        width=640,
        title=None,
        extra_calc=None,
        states=False,
    ):
        """An orthographic globe whose items slerp from (ax,ay,az) to (bx,by,bz)
        as the browser-side slider moves; turn and tilt also run in the browser."""
        mix = alt.param(
            name=mix_name,
            value=1.0,
            bind=alt.binding_range(min=0, max=1, step=0.01, name=mix_label),
        )
        turn = alt.param(
            name="turn", value=-30, bind=alt.binding_range(min=-180, max=180, step=1, name="turn ")
        )
        tilt = alt.param(
            name="tilt", value=-20, bind=alt.binding_range(min=-90, max=90, step=1, name="tilt ")
        )
        m = mix_name
        base = (
            alt.Chart(df)
            .transform_calculate(
                d="clamp(datum.ax * datum.bx + datum.ay * datum.by + datum.az * datum.bz, -1, 1)"
            )
            .transform_calculate(w="acos(datum.d)")
            .transform_calculate(
                s0=f"datum.w < 1e-6 ? 1 - {m} : sin((1 - {m}) * datum.w) / sin(datum.w)",
                s1=f"datum.w < 1e-6 ? {m} : sin({m} * datum.w) / sin(datum.w)",
            )
            .transform_calculate(
                x="datum.s0 * datum.ax + datum.s1 * datum.bx",
                y="datum.s0 * datum.ay + datum.s1 * datum.by",
                z="datum.s0 * datum.az + datum.s1 * datum.bz",
            )
            .transform_calculate(
                lon="atan2(datum.y, datum.x) * 180 / PI",
                lat="asin(clamp(datum.z / sqrt(datum.x * datum.x + datum.y * datum.y + datum.z * datum.z), -1, 1)) * 180 / PI",
                alpha=f"datum.state == 'new since then' ? {m} : datum.state == 'gone since then' ? 1 - {m} : 1",
            )
        )
        if extra_calc:
            base = base.transform_calculate(**extra_calc)
        # a projected point is never clipped: hide the far hemisphere or it shows through the globe
        base = (
            base.transform_calculate(
                cosc="sin(-tilt * PI / 180) * sin(datum.lat * PI / 180) + cos(-tilt * PI / 180) * cos(datum.lat * PI / 180) * cos((datum.lon + turn) * PI / 180)"
            )
            .transform_filter("datum.cosc > 0")
            .encode(longitude="lon:Q", latitude="lat:Q")
        )
        sphere = alt.Chart(alt.sphere()).mark_geoshape(fill="#0c0c10", stroke=DIM, strokeWidth=1)
        grat = alt.Chart(alt.graticule(step=[30, 30])).mark_geoshape(
            stroke=DIM, strokeWidth=0.4, strokeOpacity=0.5
        )
        layers = [sphere, grat]
        if land:
            # each item's coast-radius cap; where caps pile up, that is land. The
            # slice's caps fade out as the refit's fade in.
            layers.append(
                alt.Chart(alt.Data(values=land))
                .transform_calculate(
                    fo=f"datum.properties.arm == 'slice' ? 0.075 * (1 - {m}) : 0.075 * {m}"
                )
                .mark_geoshape(fill=MUTED, stroke=None)
                .encode(opacity=alt.Opacity("fo:Q", scale=None))
            )
        tips = [
            alt.Tooltip("title:N"),
            alt.Tooltip("source:N"),
            alt.Tooltip("date:N", title="dated"),
            *[alt.Tooltip(c, title=t, format=".2f") for c, t in df.attrs.get("tips", [])],
            alt.Tooltip("state:N"),
            alt.Tooltip("image:N"),
        ]
        hover = alt.selection_point(on="pointerover", fields=["title"], empty=False, nearest=True)
        dots = base.mark_circle(size=64, stroke=BG, strokeWidth=0.4).encode(
            color=color, opacity=alt.Opacity("alpha:Q", scale=None), tooltip=tips
        )
        layers.append(dots)
        if states:
            layers.append(
                base.transform_filter("datum.state != 'in both'")
                .mark_circle(size=110, filled=False, strokeWidth=1.2)
                .encode(
                    stroke=alt.Stroke(
                        "state:N",
                        scale=alt.Scale(
                            domain=["new since then", "gone since then"], range=[TEXT, MUTED]
                        ),
                        legend=alt.Legend(title=None, orient="right"),
                    ),
                    opacity=alt.Opacity("alpha:Q", scale=None),
                )
            )
        # nearest-point hover lays a voronoi over everything, so the ring carries the tooltip
        layers.append(
            base.mark_circle(size=320, filled=False, stroke=TEXT, strokeWidth=1.6)
            .add_params(hover)
            .encode(opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=tips)
        )
        ch = (
            alt.layer(*layers)
            .add_params(mix, turn, tilt)
            .project(type="orthographic", rotate=alt.expr("[turn, tilt, 0]"))
            .properties(width=width, height=width)
        )
        if title:
            ch = ch.properties(title=title)
        return ch

    return (globe,)


@app.cell
def _(
    ARMS,
    HUB,
    POINTS,
    VECS,
    align,
    caps,
    kept,
    np,
    pd,
    planet_pick,
    r31,
    sky_pick,
):
    _a = ARMS[sky_pick.value]
    PLANET = next(p for p in _a["planets"] if p["label"] == planet_pick.value)
    _sl = np.asarray(PLANET["slice"]["pos"])
    _rf, _ = align(_sl, np.asarray(PLANET["refit"]["pos"]))
    _vecs = np.stack([VECS[sky_pick.value][k] for k in PLANET["keys"]])
    _ks, _kr = kept(_vecs, _sl), kept(_vecs, _rf)
    COAST_DEG = float(r31.e31.e30.ocean_radius(r31.e31.fibonacci(PLANET["n"])))
    _rows = []
    for _i, _k in enumerate(PLANET["keys"]):
        _p = POINTS[sky_pick.value][_k]
        _rows.append(
            {
                "ax": _sl[_i, 0],
                "ay": _sl[_i, 1],
                "az": _sl[_i, 2],
                "bx": _rf[_i, 0],
                "by": _rf[_i, 1],
                "bz": _rf[_i, 2],
                "kept_slice": _ks[_i],
                "kept_refit": _kr[_i],
                "title": _p["t"],
                "source": _p["c"],
                "date": _p.get("d") or "",
                "state": "in both",
                "image": HUB + _p["thumb"] if _p.get("thumb") else None,
            }
        )
    SURVEY = pd.DataFrame(_rows)
    SURVEY.attrs["tips"] = [
        ("kept_slice:Q", "neighbors kept, slice"),
        ("kept_refit:Q", "neighbors kept, refit"),
    ]
    LAND = caps(_sl, COAST_DEG, "slice") + caps(_rf, COAST_DEG, "refit")
    KEPT = (float(_ks.mean()), float(_kr.mean()))
    return COAST_DEG, KEPT, LAND, PLANET, SURVEY


@app.cell
def _(
    BG,
    COAST_DEG,
    KEPT,
    LAND,
    MUTED,
    PLANET,
    RAMP,
    SURVEY,
    alt,
    globe,
    mo,
    planet_pick,
    sky_pick,
):
    _w = 660
    _g = globe(
        SURVEY,
        "survey",
        "slice → refit ",
        alt.Color(
            "kept:Q",
            scale=alt.Scale(domain=[0, 1], range=RAMP),
            legend=alt.Legend(
                title="neighbors kept (of its 10 nearest by meaning)",
                orient="right",
                gradientLength=220,
                titleLimit=360,
            ),
        ),
        land=LAND,
        width=_w,
        title=alt.TitleParams(
            "How many of each item's true neighbors does the globe keep?",
            subtitle=[
                "dot color: of its 10 nearest notes by meaning, the share also nearest on the globe",
                "faint grey caps: each item's coast radius, so piled caps are land"
                " · slider at 0 is the slice, at 1 the refit",
            ],
        ),
        extra_calc={"kept": "(1 - survey) * datum.kept_slice + survey * datum.kept_refit"},
    )
    mo.vstack(
        [
            mo.md(
                "## One planet, two surveys\n"
                "Slide from the slice (the theme's corner of the big map, spread to visibility) to the refit "
                "(the theme fitted alone), rotated onto the slice so only the shape changes. Each item glows by how "
                "many of its ten nearest notes by meaning are also its nearest on this globe; the faint caps are "
                f"each item's coast radius ({COAST_DEG:.1f}°), so where they pile up is land. Hover for the cover."
            ),
            mo.hstack([sky_pick, planet_pick], justify="start", gap=2),
            mo.md(
                f"<span style='color:{MUTED}'>{PLANET['n']} items · neighbors kept {KEPT[0]:.0%} on the slice, "
                f"{KEPT[1]:.0%} on the refit · trust {PLANET['slice']['trust']:.3f} → {PLANET['refit']['trust']:.3f} "
                f"· land {PLANET['slice']['land_frac']:.0%} → {PLANET['refit']['land_frac']:.0%}, continents "
                f"{PLANET['slice']['n_continents']} → {PLANET['refit']['n_continents']}</span>"
            ),
            mo.ui.altair_chart(house(_g, BG), chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(ARMS, NAMES, mo, sky_pick):
    _opts = {NAMES[k]: k for k in ARMS if k != sky_pick.value}
    then_pick = mo.ui.dropdown(_opts, value=next(iter(_opts)), label="then")
    return (then_pick,)


@app.cell
def _(ARMS, HUB, PLANET, POINTS, SEEDPOS, align, np, pd, sky_pick, then_pick):
    # the same planet on the other sky: the theme sharing the most items
    _then = ARMS[then_pick.value]
    _now_keys = set(PLANET["keys"])

    def _jac(p):
        s = set(p["keys"])
        return len(s & _now_keys) / len(s | _now_keys)

    THEN_PLANET = max(_then["planets"], key=_jac)
    MATCH = _jac(THEN_PLANET)
    _tk, _nk = THEN_PLANET["keys"], PLANET["keys"]
    _tpos, _npos = np.asarray(THEN_PLANET["refit"]["pos"]), np.asarray(PLANET["refit"]["pos"])
    _ti = {k: i for i, k in enumerate(_tk)}
    _shared = [(_ti[k], j) for j, k in enumerate(_nk) if k in _ti]
    if len(_shared) >= 4:
        _, _rot = align(_tpos[[i for i, _ in _shared]], _npos[[j for _, j in _shared]])
        _now = _npos @ _rot
    else:
        _now = _npos
    _nmap = {j: i for i, j in _shared}

    def _deg(a, b):
        return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))

    _rows = []
    for _j, _k in enumerate(_nk):
        _p = POINTS[sky_pick.value][_k]
        _i = _nmap.get(_j)
        _rows.append(
            {
                "a": _tpos[_i] if _i is not None else _now[_j],
                "b": _now[_j],
                "moved": _deg(_tpos[_i], _now[_j]) if _i is not None else None,
                "state": "in both" if _i is not None else "new since then",
                "p": _p,
            }
        )
    for _i, _k in enumerate(_tk):
        if _k not in set(_nk):
            _rows.append(
                {
                    "a": _tpos[_i],
                    "b": _tpos[_i],
                    "moved": None,
                    "state": "gone since then",
                    "p": POINTS[then_pick.value][_k],
                }
            )
    DRIFT = pd.DataFrame(
        [
            {
                "ax": r["a"][0],
                "ay": r["a"][1],
                "az": r["a"][2],
                "bx": r["b"][0],
                "by": r["b"][1],
                "bz": r["b"][2],
                "moved": r["moved"],
                "state": r["state"],
                "title": r["p"]["t"],
                "source": r["p"]["c"],
                "date": r["p"].get("d") or "",
                "image": HUB + r["p"]["thumb"] if r["p"].get("thumb") else None,
            }
            for r in _rows
        ]
    )
    DRIFT.attrs["tips"] = [("moved:Q", "moved (deg)")]

    # null: the same now-planet refit under other seeds, item drift after the best rotation
    SEED_DRIFT = []
    for _alt in SEEDPOS.get(sky_pick.value, {}).get(PLANET["label"], []):
        _b, _ = align(_npos, np.asarray(_alt))
        SEED_DRIFT += np.degrees(np.arccos(np.clip((_npos * _b).sum(1), -1, 1))).tolist()
    return DRIFT, MATCH, SEED_DRIFT, THEN_PLANET


@app.cell
def _(
    BG,
    DRIFT,
    GOLD,
    MATCH,
    MUTED,
    NAMES,
    RAMP,
    SEED_DRIFT,
    THEN_PLANET,
    alt,
    globe,
    mo,
    np,
    pd,
    sky_pick,
    TEXT,
    then_pick,
):
    _g = globe(
        DRIFT,
        "tmix",
        "then → now ",
        alt.Color(
            "moved:Q",
            scale=alt.Scale(domain=[0, 90], range=RAMP, clamp=True),
            legend=alt.Legend(title="moved since then (deg)", orient="right", gradientLength=220),
        ),
        width=560,
        states=True,
        title=alt.TitleParams(
            "Where did this planet's items go between the two skies?",
            subtitle=[
                "dot color: degrees an item moved since then · white ring alone: item new since then",
                "grey ring: item gone since then, fading out as the slider reaches now (1)",
            ],
        ),
    )
    _moved = DRIFT.moved.dropna()
    _rows = ["a reseed of the same data", "then → now, same items"]
    _items = DRIFT.dropna(subset=["moved"]).assign(row=_rows[1])[["row", "moved", "title"]]
    _nul = pd.DataFrame({"row": _rows[0], "moved": SEED_DRIFT})
    _meds = pd.DataFrame(
        [
            {"row": r, "moved": float(np.median(v)), "label": f"median {np.median(v):.0f}°"}
            for r, v in ((_rows[0], SEED_DRIFT), (_rows[1], _moved))
            if len(v)
        ]
    )
    _x = alt.X("moved:Q", title="how far an item moved (degrees)", scale=alt.Scale(domain=[0, 120]))
    _y = alt.Y("row:N", sort=_rows, title=None, axis=alt.Axis(labelLimit=220))
    _dens = alt.layer(
        alt.Chart(_nul)
        .mark_tick(color=MUTED, opacity=0.12, thickness=1.5, size=34)
        .encode(x=_x, y=_y),
        alt.Chart(_items)
        .mark_tick(color=GOLD, opacity=0.55, thickness=1.5, size=34)
        .encode(
            x=_x,
            y=_y,
            tooltip=["title:N", alt.Tooltip("moved:Q", format=".1f", title="moved (deg)")],
        ),
        alt.Chart(_meds)
        .mark_circle(size=170, opacity=1, stroke=BG, strokeWidth=1)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "row:N", scale=alt.Scale(domain=_rows, range=[TEXT, GOLD]), legend=None
            ),
            tooltip=["row:N", alt.Tooltip("moved:Q", format=".1f", title="median (deg)")],
        ),
        alt.Chart(_meds)
        .mark_text(dy=-24, font="serif", fontSize=13, color=TEXT)
        .encode(x=_x, y=_y, text="label:N"),
    ).properties(
        width=440,
        height=200,
        title=alt.TitleParams(
            "Did the planet move more than a reseed alone moves it?",
            subtitle=[
                "each tick: one item · grey row: the same planet refit under other seeds",
                "gold row: then to now · dot: the row's median, labeled",
            ],
        ),
    )
    _medn = float(np.median(SEED_DRIFT)) if SEED_DRIFT else float("nan")
    mo.vstack(
        [
            mo.md(
                "## The same planet, then and now\n"
                "The planet above, beside the theme on the other sky that shares the most of its items "
                f"(**{THEN_PLANET['label']}**, overlap {MATCH:.0%} by Jaccard). Both are refits; the later one is rotated "
                "onto the earlier over the items they share. New items fade in, items gone fade out."
            ),
            then_pick,
            mo.md(
                f"<span style='color:{MUTED}'>{NAMES[then_pick.value]} → {NAMES[sky_pick.value]} · "
                f"{len(_moved)} items in both, median drift {np.median(_moved) if len(_moved) else float('nan'):.0f}° · "
                f"a reseed of the same data moves the median item {_medn:.0f}°</span>"
            ),
            mo.hstack(
                [
                    mo.ui.altair_chart(
                        house(_g, BG), chart_selection=False, legend_selection=False
                    ),
                    mo.ui.altair_chart(
                        house(_dens, BG), chart_selection=False, legend_selection=False
                    ),
                ],
                justify="start",
                gap=2,
                align="center",
            ),
        ]
    )
    return


@app.cell
def _(ARMS, BG, DIM, GOLD, MUTED, NAMES, RAMP, RECORD, TEXT, alt, mo, pd):
    _skies = ["Aug 10 · the record", *[NAMES[k] for k in ARMS]]
    _sc = alt.Scale(domain=_skies, range=[TEXT, MUTED, GOLD, RAMP[2]][: len(_skies)])
    _pts, _rng = [], []
    for _p in RECORD:
        _pts.append(
            {
                "sky": _skies[0],
                "top": 1,
                "planet": _p["label"],
                "slice": _p["slice"]["land_frac"],
                "refit": _p["refit"]["land_frac"],
            }
        )
    for _k, _a in ARMS.items():
        for _p in _a["planets"]:
            _pts.append(
                {
                    "sky": NAMES[_k],
                    "top": 0,
                    "planet": _p["label"],
                    "slice": _p["slice"]["land_frac"],
                    "refit": _p["refit"]["land_frac"],
                }
            )
            _xs = [s["land_frac"] for s in _p["null_slice"]]
            _ys = [r["land_frac"] for r in _p["null_refit"]]
            _rng.append(
                {
                    "sky": NAMES[_k],
                    "planet": _p["label"],
                    "x0": min(_xs),
                    "x1": max(_xs),
                    "y0": min(_ys),
                    "y1": max(_ys),
                }
            )
    _ax = alt.Scale(domain=[0.3, 0.9])
    _diag = (
        alt.Chart(pd.DataFrame({"v": [0.3, 0.9]}))
        .mark_line(stroke=DIM, strokeDash=[5, 4])
        .encode(x=alt.X("v:Q", scale=_ax), y=alt.Y("v:Q", scale=_ax))
    )
    _boxes = (
        alt.Chart(pd.DataFrame(_rng))
        .mark_rect(fillOpacity=0.14, strokeOpacity=0.7, strokeWidth=1)
        .encode(
            fill=alt.Fill(
                "sky:N",
                scale=_sc,
                legend=alt.Legend(title=None, orient="bottom-right", symbolOpacity=1),
            ),
            stroke=alt.Stroke("sky:N", scale=_sc, legend=None),
            x=alt.X("x0:Q", scale=_ax, title="land fraction, slice", axis=alt.Axis(format="%")),
            x2="x1:Q",
            y=alt.Y("y0:Q", scale=_ax, title="land fraction, refit", axis=alt.Axis(format="%")),
            y2="y1:Q",
            tooltip=[
                "sky",
                "planet",
                alt.Tooltip("x0:Q", format=".0%", title="slice, lowest seed"),
                alt.Tooltip("x1:Q", format=".0%", title="slice, highest seed"),
                alt.Tooltip("y0:Q", format=".0%", title="refit, lowest seed"),
                alt.Tooltip("y1:Q", format=".0%", title="refit, highest seed"),
            ],
        )
    )
    _dots = (
        alt.Chart(pd.DataFrame(_pts))
        .mark_point(size=110, filled=True, opacity=1, stroke=BG, strokeWidth=1)
        .encode(
            x=alt.X("slice:Q", scale=_ax),
            y=alt.Y("refit:Q", scale=_ax),
            color=alt.Color(
                "sky:N", scale=_sc, legend=alt.Legend(title=None, orient="bottom-right")
            ),
            shape=alt.Shape(
                "sky:N",
                scale=alt.Scale(domain=_skies, range=["diamond", "circle", "circle", "circle"]),
                legend=None,
            ),
            tooltip=[
                "sky",
                "planet",
                alt.Tooltip("slice:Q", format=".0%"),
                alt.Tooltip("refit:Q", format=".0%"),
            ],
        )
    )
    _ch = (
        _diag
        + _boxes
        + _dots.transform_filter("datum.top == 0")
        + _dots.transform_filter("datum.top == 1")
    ).properties(
        width=560,
        height=520,
        title=alt.TitleParams(
            "Refit worlds are Pangeas: every planet sits above the dashed no-change line",
            subtitle=[
                "dot: one planet's land fraction, slice across, refit up · diamond: the record",
                "box in the dot's color: the range over 8 superplanet seeds across, 8 refit seeds up",
            ],
        ),
    )
    mo.vstack(
        [
            mo.md(
                "## The Pangea finding\n"
                "Each dot is a planet's land fraction under the slice (across) and the refit (up). The box "
                "around each re-asked planet spans 8 reseeded superplanets across and 8 refit seeds up: what the land "
                "fraction does when only the seed changes."
            ),
            house(_ch, BG),
        ]
    )
    return


@app.cell
def _(ARMS, NAMES, mo):
    clock_pick = mo.ui.dropdown(
        {NAMES[k]: k for k in ARMS}, value=NAMES[list(ARMS)[min(1, len(ARMS) - 1)]], label="sky"
    )
    return (clock_pick,)


@app.cell
def _(
    ARMS,
    BG,
    DIM,
    MUTED,
    POINTS,
    RAMP,
    RED,
    TEXT,
    alt,
    clock_pick,
    datetime,
    mo,
    np,
    pd,
    r31,
):
    _E = datetime.date(2026, 8, 10)
    _a = ARMS[clock_pick.value]
    _of = {k: p["label"] for p in _a["planets"] for k in p["keys"]}
    _dated = [
        (_of.get(k, "other"), datetime.date.fromisoformat(p["d"]))
        for k, p in POINTS[clock_pick.value].items()
        if p.get("d")
    ]
    _lab = np.asarray([x for x, _ in _dated])
    _off = np.asarray([(d - _E).days for _, d in _dated])
    _days = np.arange(-120, 122)
    _order = [p["label"] for p in _a["planets"]]
    _nmed = float(np.median([int((_lab == l).sum()) for l in _order]))
    _curves, _band = [], []
    for _d in _days:
        _act = ((_d - _off) >= 0) & ((_d - _off) <= r31.e31.ACTIVE_DAYS)
        _date = (_E + datetime.timedelta(days=int(_d))).isoformat()
        _c = float(_act.mean())
        _sd = np.sqrt(_c * (1 - _c) / _nmed)
        _band.append(
            {"date": _date, "lo": max(0.0, _c - 1.96 * _sd), "hi": min(1.0, _c + 1.96 * _sd)}
        )
        for _l in _order:
            _m = _lab == _l
            _curves.append(
                {"date": _date, "dayi": int(_d), "planet": _l, "activity": float(_act[_m].mean())}
            )
    _curves = pd.DataFrame(_curves)
    _bands = pd.DataFrame(
        [
            {"y0": lo, "y1": hi, "cls": f"{name} · {label}", "fill": f}
            for (name, lo, label, _h), hi, f in zip(
                r31.e31.CLASSES,
                [1.0, 0.5, 0.3, 0.15, 0.05],
                ["#1f1712", "#18130f", "#131115", "#0f0f12", "#0c0c0e"],
            )
        ]
    )
    _day0 = (datetime.date.fromisoformat(_a["day"]) - _E).days
    _day = alt.param(
        name="day",
        value=_day0,
        bind=alt.binding_range(min=-120, max=121, step=1, name="measured on, days after Aug 10 "),
    )
    _xs = alt.X("date:T", title=None, axis=alt.Axis(format="%b %-d", tickCount=9))
    _ys = alt.Scale(domain=[0, 1])
    _bg = (
        alt.Chart(_bands)
        .mark_rect(stroke=BG, strokeWidth=2)
        .encode(
            y=alt.Y(
                "y0:Q", scale=_ys, title="activity: share of items dated in the 90 days before"
            ),
            y2="y1:Q",
            color=alt.Color("fill:N", scale=None),
        )
    )
    _blab = (
        alt.Chart(_bands)
        .transform_calculate(ym="(datum.y0 + datum.y1) / 2")
        .mark_text(color=MUTED, font="serif", fontSize=11, align="left", dx=8)
        .encode(y=alt.Y("ym:Q", scale=_ys), x=alt.value(900), text="cls:N")
    )
    _null = (
        alt.Chart(pd.DataFrame(_band).assign(kind="null: random same-size draw, 95%"))
        .mark_area(opacity=0.9)
        .encode(
            x=_xs,
            y=alt.Y("lo:Q", scale=_ys),
            y2="hi:Q",
            fill=alt.Fill(
                "kind:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title=None, orient="bottom"),
            ),
        )
    )
    _pc = alt.Color(
        "planet:N",
        scale=alt.Scale(domain=_order, range=RAMP[1:][: len(_order)][::-1]),
        legend=alt.Legend(title="planet (by members)", orient="bottom", columns=3),
    )
    _lines = (
        alt.Chart(_curves)
        .mark_line(strokeWidth=2.2)
        .encode(x=_xs, y=alt.Y("activity:Q", scale=_ys), color=_pc)
    )
    _now = (
        alt.Chart(_curves)
        .transform_filter("datum.dayi == day")
        .mark_circle(size=150, opacity=1, stroke=TEXT, strokeWidth=0.8)
        .encode(
            x=_xs,
            y=alt.Y("activity:Q", scale=_ys),
            color=alt.Color(
                "planet:N",
                scale=alt.Scale(domain=_order, range=RAMP[1:][: len(_order)][::-1]),
                legend=None,
            ),
            tooltip=[
                "planet:N",
                alt.Tooltip("date:T", format="%b %-d, %Y"),
                alt.Tooltip("activity:Q", format=".0%"),
            ],
        )
    )
    _tips = (
        alt.Chart(_curves)
        .mark_point(size=60, opacity=0)
        .encode(
            x=_xs,
            y=alt.Y("activity:Q", scale=_ys),
            tooltip=[
                "planet:N",
                alt.Tooltip("date:T", format="%b %-d, %Y"),
                alt.Tooltip("activity:Q", format=".0%"),
            ],
        )
    )
    _rule = (
        alt.Chart(pd.DataFrame({"x": [0]}))
        .transform_calculate(date="datetime(2026, 7, 10 + day)")
        .mark_rule(stroke=TEXT, strokeWidth=1, strokeDash=[2, 3])
        .encode(x=_xs)
    )
    _vfloor = (
        alt.Chart(pd.DataFrame({"y": [0.5]}))
        .mark_rule(stroke=RED, strokeDash=[4, 3], strokeWidth=1.4)
        .encode(y=alt.Y("y:Q", scale=_ys))
    )
    _ch = (
        alt.layer(_bg, _null, _vfloor, _lines, _tips, _rule, _now, _blab)
        .add_params(_day)
        .properties(
            width=900,
            height=420,
            title=alt.TitleParams(
                "A planet's temperature is the calendar's: every theme cools at once",
                subtitle=[
                    "line: one planet's activity on each day · grey band: 95% of random same-size"
                    " sets, so a line inside it is no hotter than chance",
                    "shaded bands: classes I to V (labeled right) · red dashed: class V floor"
                    " · dotted rule and dots: the day on the slider",
                ],
            ),
        )
    )
    mo.vstack(
        [
            mo.md(
                "## The taxonomy, and the clock it runs on\n"
                "Class comes from activity: the share of a planet's dated items whose date falls in the 90 days before "
                "the day you measure (the map's date is the publish date for YouTube items, so this mixes upload "
                "recency with save recency). Bands I to V are the classes; red dashed is class V's floor. Each line is one of this sky's five planets, "
                "measured on every day from April to today. The grey band is the null: the 95% range of a random set "
                "of items of the median planet's size drawn from the whole map. Drag the day to read the classes on any date."
            ),
            clock_pick,
            mo.ui.altair_chart(house(_ch, BG), chart_selection=False, legend_selection=False),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
