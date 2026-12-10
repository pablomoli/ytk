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
            labelLimit=280,
        )
        .configure_title(color="#eceae7", font="serif", fontSize=14, anchor="start")
        .configure_legend(
            labelColor="#eceae7",
            titleColor="#9a968f",
            labelFont="serif",
            titleFont="serif",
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
def _(ARMS, BG, DIM, GOLD, MUTED, NAMES, RECORD, RED, TEXT, alt, mo, pd):
    _KINDS = [
        "refit seed × superplanet seed (64 pairs)",
        "a random set of the same size",
        "this sky, seed 42",
        "the record, Aug 10",
    ]
    _color = alt.Scale(domain=_KINDS, range=[DIM, DIM, GOLD, TEXT])
    _shape = alt.Scale(domain=_KINDS, range=["M0,-1.4L0,1.4", "circle", "circle", "diamond"])

    def _panel(title, obs, nulls, order):
        y = alt.Y("planet:N", sort=order, title=None)
        x = alt.X(
            "delta:Q",
            title="trust gain, refit minus slice",
            scale=alt.Scale(domain=[-0.1, 0.16], clamp=True),
        )
        enc = {
            "color": alt.Color(
                "kind:N", scale=_color, legend=alt.Legend(title=None, orient="bottom")
            ),
            "shape": alt.Shape(
                "kind:N", scale=_shape, legend=alt.Legend(title=None, orient="bottom")
            ),
        }
        layers = [
            alt.Chart(pd.DataFrame({"delta": [0.0]}))
            .mark_rule(stroke=RED, strokeDash=[4, 3], strokeWidth=1.5)
            .encode(x="delta:Q")
        ]
        if len(nulls):
            layers += [
                alt.Chart(nulls[nulls.kind == _KINDS[0]])
                .mark_point(size=160, strokeWidth=1.6, opacity=0.9, filled=False)
                .encode(x=x, y=y, **enc),
                alt.Chart(nulls[nulls.kind == _KINDS[1]])
                .transform_calculate(j="(random() - 0.5) * 14")
                .mark_point(size=34, strokeWidth=1.1, filled=False, opacity=1)
                .encode(x=x, y=y, yOffset=alt.YOffset("j:Q", scale=None), **enc),
            ]
        layers.append(
            alt.Chart(obs)
            .mark_point(size=150, filled=True, opacity=1, stroke=BG, strokeWidth=0.8)
            .encode(
                x=x,
                y=y,
                tooltip=["planet:N", "n:Q", alt.Tooltip("delta:Q", format="+.4f")],
                **enc,
            )
        )
        return alt.layer(*layers).properties(width=420, height=210, title=title)

    _rec = pd.DataFrame(
        [
            {
                "planet": p["label"],
                "n": p["n"],
                "delta": p["refit"]["trust"] - p["slice"]["trust"],
                "kind": _KINDS[3],
            }
            for p in RECORD
        ]
    )
    _panels = [_panel("Aug 10 · the record", _rec, pd.DataFrame(), _rec.planet.tolist())]
    for _k, _a in ARMS.items():
        _obs, _nul = [], []
        for _p in _a["planets"]:
            _obs.append(
                {"planet": _p["label"], "n": _p["n"], "delta": _p["delta"], "kind": _KINDS[2]}
            )
            _nul += [
                {"planet": _p["label"], "delta": r["trust"] - s["trust"], "kind": _KINDS[0]}
                for r in _p["null_refit"]
                for s in _p["null_slice"]
            ]
            _nul += [
                {"planet": _p["label"], "delta": r["delta"], "kind": _KINDS[1]}
                for r in _p["null_random"]
            ]
        _order = [p["label"] for p in _a["planets"]]
        _panels.append(_panel(NAMES[_k], pd.DataFrame(_obs), pd.DataFrame(_nul), _order))

    mo.vstack(
        [
            mo.md(
                "## Is the gain bigger than a reseed, and is it about themes at all?\n"
                "Each row is a planet. Grey bars: the gain under every pairing of 8 refit seeds with 8 "
                "reseeded superplanets, so where the gain sits when only the dice change. Grey rings: the "
                "same refit-versus-slice contest run on a random set of items of the same size, no theme at all. "
                f"<span style='color:{MUTED}'>The dashed red line is no gain.</span>"
            ),
            house(
                alt.vconcat(
                    alt.hconcat(*_panels[:2], spacing=40),
                    alt.hconcat(*_panels[2:], spacing=40),
                    spacing=30,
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
    DIM,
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
    )
    _moved = DRIFT.moved.dropna()
    _obs = pd.DataFrame({"deg": _moved, "kind": "then → now (same items)"})
    _nul = pd.DataFrame({"deg": SEED_DRIFT, "kind": "now, refit under another seed"})
    _kinds = alt.Scale(
        domain=["now, refit under another seed", "then → now (same items)"], range=[DIM, GOLD]
    )
    _x = alt.X("deg:Q", title="how far an item moved (deg)", scale=alt.Scale(domain=[0, 120]))
    _c = alt.Color("kind:N", scale=_kinds, legend=alt.Legend(title=None, orient="top-right"))
    _null_area = (
        alt.Chart(_nul)
        .transform_density("deg", groupby=["kind"], as_=["deg", "density"], extent=[0, 120])
        .mark_area(opacity=0.95, interpolate="monotone")
        .encode(x=_x, y=alt.Y("density:Q", title=None, axis=None, stack=None), color=_c)
    )
    _obs_line = (
        alt.Chart(_obs)
        .transform_density("deg", groupby=["kind"], as_=["deg", "density"], extent=[0, 120])
        .mark_line(strokeWidth=2.6, interpolate="monotone")
        .encode(x=_x, y=alt.Y("density:Q", stack=None), color=_c)
    )
    _dens = (_null_area + _obs_line).properties(
        width=440,
        height=280,
        title="Drift then to now (gold), inside the drift a reseed alone makes (grey)",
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
        alt.Chart(pd.DataFrame(_rng).assign(kind="seed spread: 8 superplanets × 8 refits"))
        .mark_rect(opacity=0.45, stroke=DIM)
        .encode(
            fill=alt.Fill(
                "kind:N",
                scale=alt.Scale(range=[DIM]),
                legend=alt.Legend(title=None, orient="bottom-right", symbolOpacity=0.8),
            ),
            x=alt.X("x0:Q", scale=_ax, title="land fraction, slice"),
            x2="x1:Q",
            y=alt.Y("y0:Q", scale=_ax, title="land fraction, refit"),
            y2="y1:Q",
        )
    )
    _dots = (
        alt.Chart(pd.DataFrame(_pts))
        .mark_point(size=110, filled=True, opacity=1)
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
    _ch = (_diag + _boxes + _dots).properties(
        width=560,
        height=520,
        title="Refit worlds are Pangeas: every planet above the dashed no-change line",
    )
    mo.vstack(
        [
            mo.md(
                "## The Pangea finding\n"
                "Each dot is a planet's land fraction under the slice (across) and the refit (up). The grey box "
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
        alt.layer(_bg, _null, _vfloor, _lines, _rule, _now, _blab)
        .add_params(_day)
        .properties(
            width=900,
            height=420,
            title="A planet's temperature is the calendar's: every theme cools at once",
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
