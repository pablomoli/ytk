# /// script
# [tool.marimo.opengraph]
# title = "32 · The galaxy"
# description = "Holds on every sky and seed; three planets moved more than a refit moves them."
# ///
"""E32, re-asked: does the galaxy's verdict still hold on today's data?

Reads only map files, never the live store: the frozen August map, and the
December rebuilds under ~/.ytk/replications/32-galaxy/ (see the README there
for how each was built and its sha256).

    uv run --group figures marimo edit docs/assets/32-galaxy/notebook.py
"""

import marimo

__generated_with = "0.23.15"
app = marimo.App(
    width="full", app_title="E32 · the galaxy, then and now", css_file="../notebook.css"
)


@app.cell
def _():
    import json
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from scipy.linalg import orthogonal_procrustes

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    import e32_galaxy as e32
    from plot_assets import BG, DIM, GOLD, MUTED, TEXT, saturated_magma

    REPL = Path.home() / ".ytk" / "replications" / "32-galaxy"
    HUB = "http://127.0.0.1:6969/vault-media/"
    # the shuffled-identity nulls run 2000 draws per sky; inline them all
    _ = alt.data_transformers.disable_max_rows()
    return (
        BG,
        DIM,
        GOLD,
        HUB,
        MUTED,
        REPL,
        REPO,
        TEXT,
        alt,
        e32,
        json,
        mo,
        np,
        orthogonal_procrustes,
        pd,
        saturated_magma,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        # The galaxy, then and now

        **The claim (E32, August 11).** Place every theme planet at its members'
        centroid under the map's own projection (arm A). At the scale where the
        smallest planet still draws tile-sized, less than 5% of disc area is
        hidden, and the sky agrees with /map well clear of an
        identity-shuffled null. *No de-overlap pass is needed.*

        **Re-asked here on three skies.** The record's own input is gone: the
        map was rebuilt the next day with the same data and the same themes, so
        that sibling is the closest "then" that still exists. Against it, two
        December rebuilds: today's data under August's themes (only the data
        moved), and today's data under October's themes (data and themes moved).
        """
    )
    return


@app.cell
def _(REPL, json):
    SKIES = {
        "Aug 12 · refit of the record": REPL / "map-2026-08-11.json",
        "Dec · August themes": REPL / "map-2026-12-aug-themes.json",
        "Dec · October themes": REPL / "map-2026-12-oct-themes.json",
    }
    SKIES = {k: v for k, v in SKIES.items() if v.exists()}
    MAPS = {k: json.loads(v.read_text()) for k, v in SKIES.items()}
    return MAPS, SKIES


@app.cell
def _(REPO, SKIES, e32, json, mo):
    with mo.status.spinner("re-asking the claim on every sky"):
        CLAIMS = {k: e32.claim(v) for k, v in SKIES.items()}
    RECORD = json.loads((REPO / "docs/assets/32-galaxy/galaxy.json").read_text())
    return CLAIMS, RECORD


@app.cell
def _(CLAIMS, RECORD, mo, pd):
    def _row(name, c):
        i3 = c["k_grid"].index(3.0)
        return {
            "sky": name,
            "holds": "yes" if c["holds"] else "NO",
            "items": c["n_points"],
            "planets": c["n_planets"],
            "K* (largest scale under 5%)": f"{c['k_star']:.2f}°",
            "hidden at K=3.00°": f"{c['occl'][i3]:.1%}",
            "K_min (tile floor)": f"{c['k_min']:.2f}°",
            "agreement rho": f"{c['rho']:.3f}",
            "null 95th pct": f"{c['null_hi']:.3f}",
        }

    _rows = [
        {
            "sky": "Aug 11 · the record (README)",
            "holds": "yes",
            "items": 655,
            "planets": 18,
            "K* (largest scale under 5%)": "3.00°",
            "hidden at K=3.00°": "4.2%",
            "K_min (tile floor)": "1.34°",
            "agreement rho": f"{RECORD['agreement_rho']:.3f}",
            "null 95th pct": "0.139",
        }
    ] + [_row(k, c) for k, c in CLAIMS.items()]
    mo.vstack(
        [
            mo.md("## The verdict on each sky"),
            mo.ui.table(pd.DataFrame(_rows), selection=None, show_column_summaries=False),
        ]
    )
    return


@app.cell
def _(MAPS, np, orthogonal_procrustes):
    def directions(m):
        """Items as directions from the content cloud's center, keyed by url
        (title when a row has none), the same origin arm A uses."""
        pts = [p for p in m["points"] if "c3" in p]
        c3 = np.asarray([p["c3"] for p in pts], dtype=float)
        v = c3 - c3.mean(axis=0)
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        keys = [p.get("u") or p["t"] for p in pts]
        return pts, keys, v

    def align(then, now):
        """Rotation (reflection allowed: UMAP may mirror) taking `now` onto
        `then` over the items both skies hold; drift is read after it."""
        tp, tk, tv = then
        np_, nk, nv = now
        ti = {k: i for i, k in enumerate(tk)}
        shared = [(ti[k], j) for j, k in enumerate(nk) if k in ti]
        a = np.asarray([tv[i] for i, _ in shared])
        b = np.asarray([nv[j] for _, j in shared])
        r, _ = orthogonal_procrustes(b, a)
        return nv @ r, r, shared

    DIRS = {k: directions(m) for k, m in MAPS.items()}
    return DIRS, align, directions


@app.cell
def _(MAPS, mo):
    names = list(MAPS)
    then_pick = mo.ui.dropdown(names, value=names[0], label="then")
    now_pick = mo.ui.dropdown(names, value=names[min(1, len(names) - 1)], label="now")
    return now_pick, then_pick


@app.cell
def _(DIRS, align, now_pick, np, then_pick):
    _then = DIRS[then_pick.value]
    _now = DIRS[now_pick.value]
    now_aligned, ROT, SHARED = align(_then, _now)
    _tp, _tk, then_v = _then
    _np, _nk, _ = _now
    _ti = {k: _i for _i, k in enumerate(_tk)}
    _nmap = {_j: _i for _i, _j in SHARED}

    _rows = []
    for _j, _p in enumerate(_np):
        _i = _nmap.get(_j)
        _a = then_v[_i] if _i is not None else now_aligned[_j]
        _b = now_aligned[_j]
        _moved = float(np.degrees(np.arccos(np.clip(_a @ _b, -1, 1)))) if _i is not None else None
        _rows.append({"p": _p, "a": _a, "b": _b, "moved": _moved, "new": _i is None})
    _seen = {_nk[_j] for _j in range(len(_np))}
    for _i, _p in enumerate(_tp):
        if _tk[_i] not in _seen:
            _rows.append({"p": _p, "a": then_v[_i], "b": then_v[_i], "moved": None, "gone": True})
    ITEMS = _rows
    return ITEMS, SHARED


@app.cell
def _(HUB, ITEMS, np, pd):
    def lonlat(v):
        return float(np.degrees(np.arctan2(v[1], v[0]))), float(np.degrees(np.arcsin(v[2])))

    _out = []
    for _r in ITEMS:
        _state = (
            "new since then"
            if _r.get("new")
            else "gone since then"
            if _r.get("gone")
            else "in both"
        )
        _p = _r["p"]
        _out.append(
            {
                "ax": float(_r["a"][0]),
                "ay": float(_r["a"][1]),
                "az": float(_r["a"][2]),
                "bx": float(_r["b"][0]),
                "by": float(_r["b"][1]),
                "bz": float(_r["b"][2]),
                "title": _p["t"],
                "source": _p["c"],
                "date": _p.get("d") or "",
                "state": _state,
                "moved": _r["moved"],
                "image": HUB + _p["thumb"] if _p.get("thumb") else None,
            }
        )
    SKYDF = pd.DataFrame(_out)
    return SKYDF, lonlat


@app.cell
def _(MAPS, ROT, e32, lonlat, now_pick, np, then_pick):
    def caps(name, rot=None):
        """Planet discs as true spherical caps: radius = K_ship * n^(1/3)."""
        s = e32.sky_from_map(_path_of(name))
        pos = s["pos"] if rot is None else s["pos"] @ rot
        k = MAPS[name]["content"].get("galaxy", {}).get("k_deg", 3.0)
        out = []
        for pl, v in zip(s["planets"], pos):
            out.append({"label": pl["label"], "n": pl["n"], "v": v, "r": k * pl["cbrt"]})
        return out

    def _path_of(name):
        from pathlib import Path

        return (
            Path.home()
            / ".ytk/replications/32-galaxy"
            / {
                "Aug 12 · refit of the record": "map-2026-08-11.json",
                "Dec · August themes": "map-2026-12-aug-themes.json",
                "Dec · October themes": "map-2026-12-oct-themes.json",
            }[name]
        )

    def ring(v, r_deg, n=64):
        """GeoJSON ring of a cap; clockwise on the sphere so d3 fills the
        small side, not the rest of the globe."""
        v = v / np.linalg.norm(v)
        u = np.cross(v, [0, 0, 1.0])
        if np.linalg.norm(u) < 1e-6:
            u = np.cross(v, [0, 1.0, 0])
        u /= np.linalg.norm(u)
        w = np.cross(v, u)
        r = np.radians(r_deg)
        pts = []
        for a in np.linspace(0, -2 * np.pi, n + 1):
            q = np.cos(r) * v + np.sin(r) * (np.cos(a) * u + np.sin(a) * w)
            pts.append(list(lonlat(q)))
        return pts

    def features(caps_list, moved=None):
        return [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring(_c["v"], _c["r"])]},
                "properties": {
                    "label": _c["label"],
                    "n": _c["n"],
                    "moved": None if moved is None else round(moved[_k], 1),
                    "radius_deg": round(_c["r"], 2),
                },
            }
            for _k, _c in enumerate(caps_list)
        ]

    _then_caps = caps(then_pick.value)
    _now_caps = caps(now_pick.value, ROT)
    same_themes = [c["label"] for c in _then_caps] == [c["label"] for c in _now_caps]
    _moved = (
        [
            float(np.degrees(np.arccos(np.clip(_a["v"] @ _b["v"], -1, 1))))
            for _a, _b in zip(_then_caps, _now_caps)
        ]
        if same_themes
        else None
    )
    PLANETS = [
        {**_c, "moved": None if _moved is None else _moved[_k]} for _k, _c in enumerate(_now_caps)
    ]
    THEN_FEATURES = features(_then_caps, _moved)
    FEATURES = features(_now_caps, _moved)
    return FEATURES, PLANETS, THEN_FEATURES, same_themes


@app.cell
def _(BG, DIM, FEATURES, GOLD, MUTED, SKYDF, TEXT, THEN_FEATURES, alt, saturated_magma):
    from matplotlib.colors import to_hex

    # turn, tilt and then->now are Vega params: they run in the browser, no cell re-run
    _tm = alt.param(
        name="tmix", value=1.0, bind=alt.binding_range(min=0, max=1, step=0.01, name="then → now ")
    )
    _turn = alt.param(
        name="turn", value=-20, bind=alt.binding_range(min=-180, max=180, step=1, name="turn ")
    )
    _tilt = alt.param(
        name="tilt", value=-15, bind=alt.binding_range(min=-90, max=90, step=1, name="tilt ")
    )
    _ramp = [to_hex(saturated_magma()(x)) for x in (0.32, 0.5, 0.66, 0.82, 0.97)]
    _w = 860

    _sphere = alt.Chart(alt.sphere()).mark_geoshape(fill="#101014", stroke=DIM, strokeWidth=1)
    _grat = alt.Chart(alt.graticule(step=[30, 30])).mark_geoshape(
        stroke=DIM, strokeWidth=0.4, strokeOpacity=0.6
    )
    _cap_tip = [
        alt.Tooltip("properties.label:N", title="planet"),
        alt.Tooltip("properties.n:Q", title="members"),
        alt.Tooltip("properties.radius_deg:Q", title="disc radius (deg)"),
        alt.Tooltip("properties.moved:Q", title="moved (deg)"),
    ]
    _then_discs = (
        alt.Chart(alt.Data(values=THEN_FEATURES))
        .mark_geoshape(
            fillOpacity=0,
            stroke=MUTED,
            strokeDash=[3, 3],
            strokeWidth=1,
            strokeOpacity=alt.expr("0.8 * (1 - tmix)"),
        )
        .encode(tooltip=_cap_tip)
    )
    _discs = (
        alt.Chart(alt.Data(values=FEATURES))
        .mark_geoshape(
            fill=GOLD,
            fillOpacity=alt.expr("0.10 * tmix"),
            stroke=GOLD,
            strokeWidth=1.1,
            strokeOpacity=alt.expr("0.75 * tmix"),
        )
        .encode(tooltip=_cap_tip)
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False)
    _base = (
        alt.Chart(SKYDF)
        .transform_calculate(
            d="clamp(datum.ax * datum.bx + datum.ay * datum.by + datum.az * datum.bz, -1, 1)"
        )
        .transform_calculate(w="acos(datum.d)")
        .transform_calculate(
            s0="datum.w < 1e-6 ? 1 - tmix : sin((1 - tmix) * datum.w) / sin(datum.w)",
            s1="datum.w < 1e-6 ? tmix : sin(tmix * datum.w) / sin(datum.w)",
        )
        .transform_calculate(
            x="datum.s0 * datum.ax + datum.s1 * datum.bx",
            y="datum.s0 * datum.ay + datum.s1 * datum.by",
            z="datum.s0 * datum.az + datum.s1 * datum.bz",
        )
        .transform_calculate(
            lon="atan2(datum.y, datum.x) * 180 / PI",
            lat="asin(clamp(datum.z / sqrt(datum.x * datum.x + datum.y * datum.y + datum.z * datum.z), -1, 1)) * 180 / PI",
            alpha="datum.state == 'new since then' ? tmix : datum.state == 'gone since then' ? 1 - tmix : 1",
            # d3 clips geoshapes to the front hemisphere but not points; rotate [turn, tilt]
            # faces the globe toward lon -turn, lat -tilt, so keep points on that side
            facing="datum.x * cos(-tilt * PI / 180) * cos(-turn * PI / 180) + datum.y * cos(-tilt * PI / 180) * sin(-turn * PI / 180) + datum.z * sin(-tilt * PI / 180)",
        )
        .transform_filter("datum.facing > 0")
        .encode(
            longitude="lon:Q",
            latitude="lat:Q",
            opacity=alt.Opacity("alpha:Q", scale=None),
            tooltip=[
                alt.Tooltip("title:N"),
                alt.Tooltip("source:N"),
                alt.Tooltip("date:N", title="saved"),
                alt.Tooltip("moved:Q", title="moved (deg)", format=".1f"),
                alt.Tooltip("state:N"),
                alt.Tooltip("image:N"),
            ],
        )
    )
    _both = (
        _base.transform_filter("datum.state == 'in both'")
        .mark_circle(size=26, stroke=BG, strokeWidth=0.3)
        .encode(
            color=alt.Color(
                "moved:Q",
                scale=alt.Scale(range=_ramp, domain=[0, 30], clamp=True),
                legend=alt.Legend(title="moved since then (deg)", orient="bottom-left"),
            )
        )
    )
    _new = (
        _base.transform_filter("datum.state != 'in both'")
        .mark_circle(size=30, filled=False, strokeWidth=1.1)
        .encode(
            stroke=alt.Stroke(
                "state:N",
                scale=alt.Scale(domain=["new since then", "gone since then"], range=[TEXT, MUTED]),
                legend=alt.Legend(title=None, orient="bottom-right"),
            )
        )
    )
    _ring = (
        _base.mark_circle(size=220, filled=False, stroke=TEXT, strokeWidth=1.6)
        .add_params(_hover)
        .encode(opacity=alt.condition(_hover, alt.value(1), alt.value(0)))
    )
    SKY = (
        alt.layer(_sphere, _grat, _then_discs, _discs, _both, _new, _ring)
        .add_params(_tm, _turn, _tilt)
        .project(type="orthographic", rotate=alt.expr("[turn, tilt, 0]"))
        .properties(width=_w, height=_w, background=BG)
        .configure_view(stroke=None)
        .configure_legend(
            labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif", fillColor=BG
        )
    )
    return (SKY,)


@app.cell
def _(SKY, SHARED, SKYDF, mo, now_pick, same_themes, then_pick):
    _n_new = int((SKYDF.state == "new since then").sum())
    _n_gone = int((SKYDF.state == "gone since then").sum())
    _med = SKYDF.moved.median()
    _note = (
        ""
        if same_themes
        else " The two skies cut different themes, so planets fade between their two cuts instead of moving."
    )
    mo.vstack(
        [
            mo.md("## The sky"),
            mo.hstack([then_pick, now_pick], justify="start", gap=2),
            mo.md(
                f"<span style='color:#9a968f'>{len(SHARED)} items on both skies, "
                f"median drift {_med:.1f}° after the best rotation; {_n_new} new, {_n_gone} gone. "
                f"Gold caps are planets at their render radius, dashed grey where they were. "
                f"The sliders under the sky run in the browser. Hover any item for its cover.{_note}</span>"
            ),
            mo.ui.altair_chart(SKY, chart_selection=False, legend_selection=False),
        ]
    )
    return


@app.cell
def _(BG, CLAIMS, DIM, GOLD, MUTED, TEXT, alt, mo, pd):
    _rows = []
    for name, c in CLAIMS.items():
        for k, o in zip(c["k_grid"], c["occl"]):
            _rows.append({"sky": name, "K": k, "hidden": o})
    _df = pd.DataFrame(_rows)
    _kmin = min(c["k_min"] for c in CLAIMS.values())
    _sky_scale = alt.Scale(domain=list(CLAIMS), range=[MUTED, GOLD, TEXT][: len(CLAIMS)])
    _lines = (
        alt.Chart(_df)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("K:Q", title="disc scale K (deg per cube-root of members)"),
            y=alt.Y("hidden:Q", title="hidden disc area", axis=alt.Axis(format="%")),
            color=alt.Color("sky:N", scale=_sky_scale, legend=alt.Legend(orient="top-left")),
            tooltip=["sky", "K", alt.Tooltip("hidden:Q", format=".1%")],
        )
    )
    _bar = (
        alt.Chart(pd.DataFrame({"y": [0.05]}))
        .mark_rule(stroke=DIM, strokeDash=[4, 3])
        .encode(y="y:Q")
    )
    _floor = alt.Chart(pd.DataFrame({"x": [_kmin]})).mark_rule(stroke=DIM).encode(x="x:Q")
    _frontier = (_floor + _bar + _lines).properties(
        width=520,
        height=320,
        title="How large a sky each map affords (5% bar dashed, tile floor solid)",
    )

    _nrows = []
    for name, c in CLAIMS.items():
        _nrows += [{"sky": name, "rho": r} for r in c["null"]]
    _obs = pd.DataFrame(
        [
            {"sky": k, "rho": c["rho"], "p95": c["null_hi"], "label": f"{c['rho']:.2f}"}
            for k, c in CLAIMS.items()
        ]
    )
    _y = alt.Y("sky:N", sort=list(CLAIMS), title=None, axis=alt.Axis(labelLimit=220))
    _x = alt.X(
        "rho:Q",
        title="agreement with /map (Spearman rho)",
        scale=alt.Scale(domain=[-0.4, 1.0]),
    )
    # each shuffle is one faint tick; 2000 of them build the grey band
    _null = (
        alt.Chart(pd.DataFrame(_nrows))
        .mark_tick(color=MUTED, opacity=0.06, thickness=1.5, size=26)
        .encode(x=_x, y=_y)
    )
    _p95 = (
        alt.Chart(_obs)
        .mark_tick(color=TEXT, thickness=2, size=34)
        .encode(
            x="p95:Q",
            y=_y,
            tooltip=["sky", alt.Tooltip("p95:Q", format=".3f", title="95% of shuffles below")],
        )
    )
    _dots = (
        alt.Chart(_obs)
        .mark_circle(size=170, opacity=1)
        .encode(
            x="rho:Q",
            y=_y,
            color=alt.Color("sky:N", scale=_sky_scale, legend=None),
            tooltip=["sky", alt.Tooltip("rho:Q", format=".3f", title="real sky")],
        )
    )
    _vals = (
        alt.Chart(_obs)
        .mark_text(dx=16, align="left", font="serif", fontSize=13, color=TEXT)
        .encode(x="rho:Q", y=_y, text="label:N")
    )
    _agree = (_null + _p95 + _dots + _vals).properties(
        width=440,
        height=200,
        title=alt.TitleParams(
            "Does each sky agree with /map more than chance?",
            subtitle=[
                "grey band: 2000 skies with the planet names shuffled",
                "white tick: 95% of shuffles fall left of it · dot: the real sky",
            ],
            subtitleColor=MUTED,
            subtitleFont="serif",
        ),
    )
    mo.vstack(
        [
            mo.md("## The two clauses"),
            alt.hconcat(_frontier, _agree)
            .properties(background=BG)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#1a1a20",
                domainColor=DIM,
                labelFont="serif",
                titleFont="serif",
            )
            .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
            .configure_legend(labelColor=TEXT, titleColor=MUTED, labelFont="serif")
            .configure_view(stroke=None),
        ]
    )
    return


@app.cell
def _(PLANETS, mo, pd, same_themes):
    _df = (
        pd.DataFrame(
            [
                {"planet": p["label"], "members now": p["n"], "moved (deg)": round(p["moved"], 1)}
                for p in PLANETS
            ]
        ).sort_values("moved (deg)", ascending=False)
        if same_themes
        else pd.DataFrame()
    )
    mo.vstack(
        [
            mo.md("## Which planets moved"),
            mo.ui.table(_df, selection=None, show_column_summaries=False)
            if same_themes
            else mo.md("_The two skies cut different themes; pick two with the same themes._"),
        ]
    )
    return


@app.cell
def _(REPL, align, directions, e32, json, mo, np):
    _f = REPL / "map-2026-12-aug-themes-refit-null.json"
    REFITS = json.loads(_f.read_text()) if _f.exists() else []
    with mo.status.spinner("re-asking the claim on every seed"):
        NULL_CLAIMS = [e32.claim(m) for m in REFITS]
    # pairwise refits: how far items and planets move when only the seed changes
    _dirs = [directions(m) for m in REFITS]
    _skies = [e32.sky_from_map(m) for m in REFITS]
    NULL_ITEM, NULL_PLANET = [], []
    for _i in range(len(REFITS)):
        for _j in range(_i + 1, len(REFITS)):
            _al, _rot, _sh = align(_dirs[_i], _dirs[_j])
            _a = np.asarray([_dirs[_i][2][x] for x, _ in _sh])
            _b = np.asarray([_al[y] for _, y in _sh])
            NULL_ITEM.append(
                float(np.median(np.degrees(np.arccos(np.clip((_a * _b).sum(1), -1, 1)))))
            )
            _pa, _pb = _skies[_i]["pos"], _skies[_j]["pos"] @ _rot
            NULL_PLANET.append(np.degrees(np.arccos(np.clip((_pa * _pb).sum(1), -1, 1))).tolist())
    return NULL_CLAIMS, NULL_ITEM, NULL_PLANET, REFITS


@app.cell
def _(
    BG,
    CLAIMS,
    DIM,
    GOLD,
    MUTED,
    NULL_CLAIMS,
    NULL_ITEM,
    NULL_PLANET,
    PLANETS,
    REFITS,
    SKYDF,
    TEXT,
    alt,
    mo,
    pd,
    same_themes,
):
    if not REFITS:
        _view = mo.md("_No refit null yet: run `scripts/e32_galaxy.py refit-null`._")
    else:
        _labels = [p["label"] for p in PLANETS]
        _nrows = [
            {"planet": _labels[_k], "moved": _d}
            for _pair in NULL_PLANET
            for _k, _d in enumerate(_pair)
        ]
        _obs = pd.DataFrame(
            [{"planet": p["label"], "moved": p["moved"]} for p in PLANETS] if same_themes else []
        )
        _order = (
            _obs.sort_values("moved", ascending=False).planet.tolist() if same_themes else _labels
        )
        _y = alt.Y("planet:N", sort=_order, title=None)
        _null = (
            alt.Chart(pd.DataFrame(_nrows))
            .mark_tick(color=DIM, thickness=2, size=14, opacity=0.9)
            .encode(x=alt.X("moved:Q", title="degrees moved"), y=_y)
        )
        _dots = (
            alt.Chart(_obs)
            .mark_circle(size=90, color=GOLD, opacity=1)
            .encode(x="moved:Q", y=_y, tooltip=["planet", alt.Tooltip("moved:Q", format=".1f")])
        )
        _planets = (_null + _dots if same_themes else _null).properties(
            width=520,
            height=420,
            title=alt.TitleParams(
                "Did any planet move more than a refit moves it?",
                subtitle=[
                    f"grey ticks: how far the planet moves between two seeds on identical data ({len(NULL_PLANET)} pairs)",
                    "gold dot: how far it moved from August to December; right of every tick = a real move",
                ],
                subtitleColor=MUTED,
            ),
        )
        _SEEDS = f"{len(REFITS)} seed refits"
        _rows = [_SEEDS, "Aug 11 · the record", *CLAIMS]
        _cl = pd.DataFrame(
            [
                {"what": w, "v": c[key], "kind": _SEEDS, "label": ""}
                for c in NULL_CLAIMS
                for w, key in (("K", "k_star"), ("rho", "rho"))
            ]
            + [
                {"what": w, "v": c[key], "kind": k, "label": f"{c[key]:.2f}"}
                for k, c in CLAIMS.items()
                for w, key in (("K", "k_star"), ("rho", "rho"))
            ]
            + [
                {"what": "K", "v": 3.0, "kind": "Aug 11 · the record", "label": "3.00"},
                {"what": "rho", "v": 0.710, "kind": "Aug 11 · the record", "label": "0.71"},
            ]
        )
        _bars = {
            "K": (min(c["k_min"] for c in CLAIMS.values()), "pass: at least the tile floor"),
            "rho": (max(c["null_hi"] for c in CLAIMS.values()), "pass: beyond 95% of shuffles"),
        }
        _titles = {
            "K": (
                "Clause 1: how big can the planets be drawn?",
                "largest disc scale before 5% of the sky is hidden (deg per cube-root of members)",
            ),
            "rho": (
                "Clause 2: does the sky keep /map's neighbors?",
                "Spearman rho with /map; both clauses must clear the dotted line",
            ),
        }

        def _one(what):
            _y = alt.Y("kind:N", sort=_rows, title=None, axis=alt.Axis(labelLimit=200))
            _x = alt.X("v:Q", title=_titles[what][1], scale=alt.Scale(zero=False, padding=18))
            _d = _cl[_cl.what == what]
            _seeds = (
                alt.Chart(_d[_d.kind == _SEEDS])
                .mark_tick(color=MUTED, thickness=2, size=16, opacity=0.8)
                .encode(x=_x, y=_y, tooltip=[alt.Tooltip("v:Q", format=".3f", title="seed refit")])
            )
            _skies = _d[_d.kind != _SEEDS]
            _dots = (
                alt.Chart(_skies)
                .mark_circle(size=110, opacity=1)
                .encode(
                    x=_x,
                    y=_y,
                    color=alt.Color(
                        "kind:N",
                        scale=alt.Scale(
                            domain=_rows[1:], range=[TEXT, MUTED, GOLD, "#f7e3b0"][: len(_rows) - 1]
                        ),
                        legend=None,
                    ),
                    tooltip=["kind", alt.Tooltip("v:Q", format=".3f")],
                )
            )
            _vals = (
                alt.Chart(_skies)
                .mark_text(dx=10, align="left", font="serif", fontSize=12, color=TEXT)
                .encode(x=_x, y=_y, text="label:N")
            )
            _bar_v, _bar_t = _bars[what]
            _bar = (
                alt.Chart(pd.DataFrame([{"v": _bar_v, "t": _bar_t}]))
                .mark_rule(color=TEXT, strokeDash=[2, 3], opacity=0.7)
                .encode(x=_x, tooltip=["t", alt.Tooltip("v:Q", format=".3f")])
            )
            return (_bar + _seeds + _dots + _vals).properties(
                width=330,
                height=150,
                title=alt.TitleParams(_titles[what][0], subtitle=_bar_t, subtitleColor=MUTED),
            )

        _strip = alt.vconcat(_one("K"), _one("rho"))
        _med = float(SKYDF.moved.median())
        _view = mo.vstack(
            [
                mo.md(
                    f"Median item drift then to now is **{_med:.1f}°**; between two seeds on identical data it is "
                    f"**{min(NULL_ITEM):.1f}° to {max(NULL_ITEM):.1f}°** ({len(NULL_ITEM)} seed pairs, {len(REFITS)} seeds)."
                ),
                alt.hconcat(_planets, _strip)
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
                .configure_view(stroke=None),
            ]
        )
    mo.vstack([mo.md("## Is the drift bigger than a refit?"), _view])
    return


if __name__ == "__main__":
    app.run()
