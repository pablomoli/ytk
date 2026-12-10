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
    t = mo.ui.slider(0, 1, step=0.02, value=1.0, label="then → now", show_value=True)
    lon = mo.ui.slider(-180, 180, step=2, value=-20, label="turn", show_value=True)
    lat = mo.ui.slider(-90, 90, step=2, value=-15, label="tilt", show_value=True)
    return lat, lon, now_pick, t, then_pick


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
def _(HUB, ITEMS, np, pd, t):
    def slerp(a, b, s):
        w = np.arccos(np.clip(a @ b, -1, 1))
        if w < 1e-6:
            return a
        return (np.sin((1 - s) * w) * a + np.sin(s * w) * b) / np.sin(w)

    def lonlat(v):
        return float(np.degrees(np.arctan2(v[1], v[0]))), float(np.degrees(np.arcsin(v[2])))

    _out = []
    for _r in ITEMS:
        _v = slerp(_r["a"], _r["b"], t.value)
        _lo, _la = lonlat(_v)
        if _r.get("new"):
            _state, _alpha = "new since then", t.value
        elif _r.get("gone"):
            _state, _alpha = "gone since then", 1 - t.value
        else:
            _state, _alpha = "in both", 1.0
        _p = _r["p"]
        _out.append(
            {
                "lon": _lo,
                "lat": _la,
                "title": _p["t"],
                "source": _p["c"],
                "date": _p.get("d") or "",
                "state": _state,
                "moved": _r["moved"],
                "alpha": _alpha,
                "image": HUB + _p["thumb"] if _p.get("thumb") else None,
            }
        )
    SKYDF = pd.DataFrame(_out)
    return SKYDF, lonlat


@app.cell
def _(MAPS, ROT, e32, lonlat, now_pick, np, t, then_pick):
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

        return Path.home() / ".ytk/replications/32-galaxy" / {
            "Aug 12 · refit of the record": "map-2026-08-11.json",
            "Dec · August themes": "map-2026-12-aug-themes.json",
            "Dec · October themes": "map-2026-12-oct-themes.json",
        }[name]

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

    _then_caps = caps(then_pick.value)
    _now_caps = caps(now_pick.value, ROT)
    same_themes = [c["label"] for c in _then_caps] == [c["label"] for c in _now_caps]
    PLANETS = []
    if same_themes:
        for _a, _b in zip(_then_caps, _now_caps):
            _v = (1 - t.value) * _a["v"] + t.value * _b["v"]
            _r = (1 - t.value) * _a["r"] + t.value * _b["r"]
            _moved = float(np.degrees(np.arccos(np.clip(_a["v"] @ _b["v"], -1, 1))))
            PLANETS.append({**_b, "v": _v, "r": _r, "moved": _moved})
    else:
        _src = _now_caps if t.value >= 0.5 else _then_caps
        PLANETS = [{**c, "moved": None} for c in _src]
    FEATURES = [
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [ring(_p["v"], _p["r"])]},
            "properties": {
                "label": _p["label"],
                "n": _p["n"],
                "moved": round(_p["moved"], 1) if _p["moved"] is not None else None,
                "radius_deg": round(_p["r"], 2),
            },
        }
        for _p in PLANETS
    ]
    return FEATURES, PLANETS, same_themes


@app.cell
def _(BG, DIM, FEATURES, GOLD, MUTED, SKYDF, TEXT, alt, lat, lon, saturated_magma):
    from matplotlib.colors import to_hex

    _ramp = [to_hex(saturated_magma()(x)) for x in (0.32, 0.5, 0.66, 0.82, 0.97)]
    _proj = {"type": "orthographic", "rotate": [lon.value, lat.value, 0]}
    _w = 860

    _sphere = alt.Chart(alt.sphere()).mark_geoshape(fill="#101014", stroke=DIM, strokeWidth=1)
    _grat = alt.Chart(alt.graticule(step=[30, 30])).mark_geoshape(
        stroke=DIM, strokeWidth=0.4, strokeOpacity=0.6
    )
    _discs = (
        alt.Chart(alt.Data(values=FEATURES))
        .mark_geoshape(fill=GOLD, fillOpacity=0.10, stroke=GOLD, strokeWidth=1.1, strokeOpacity=0.75)
        .encode(
            tooltip=[
                alt.Tooltip("properties.label:N", title="planet"),
                alt.Tooltip("properties.n:Q", title="members"),
                alt.Tooltip("properties.radius_deg:Q", title="disc radius (deg)"),
                alt.Tooltip("properties.moved:Q", title="moved (deg)"),
            ]
        )
    )
    _hover = alt.selection_point(on="pointerover", fields=["title"], empty=False)
    _base = alt.Chart(SKYDF).encode(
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
                scale=alt.Scale(
                    domain=["new since then", "gone since then"], range=[TEXT, MUTED]
                ),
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
        alt.layer(_sphere, _grat, _discs, _both, _new, _ring)
        .project(**_proj)
        .properties(width=_w, height=_w, background=BG)
        .configure_view(stroke=None)
        .configure_legend(
            labelColor=TEXT, titleColor=MUTED, labelFont="serif", titleFont="serif", fillColor=BG
        )
    )
    return (SKY,)


@app.cell
def _(SKY, SHARED, SKYDF, lat, lon, mo, now_pick, same_themes, t, then_pick):
    _n_new = int((SKYDF.state == "new since then").sum())
    _n_gone = int((SKYDF.state == "gone since then").sum())
    _med = SKYDF.moved.median()
    _note = (
        ""
        if same_themes
        else " The two skies cut different themes, so planets swap at the midpoint instead of moving."
    )
    mo.vstack(
        [
            mo.md("## The sky"),
            mo.hstack([then_pick, now_pick, t], justify="start", gap=2),
            mo.hstack([lon, lat], justify="start", gap=2),
            mo.md(
                f"<span style='color:#9a968f'>{len(SHARED)} items on both skies, "
                f"median drift {_med:.1f}° after the best rotation; {_n_new} new, {_n_gone} gone. "
                f"Gold caps are planets at their render radius. Hover any item for its cover.{_note}</span>"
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
    _bar = alt.Chart(pd.DataFrame({"y": [0.05]})).mark_rule(stroke=DIM, strokeDash=[4, 3]).encode(y="y:Q")
    _floor = alt.Chart(pd.DataFrame({"x": [_kmin]})).mark_rule(stroke=DIM).encode(x="x:Q")
    _frontier = (_floor + _bar + _lines).properties(
        width=520, height=320, title="How large a sky each map affords (5% bar dashed, tile floor solid)"
    )

    _nrows = []
    for name, c in CLAIMS.items():
        _nrows += [{"sky": name, "rho": r} for r in c["null"]]
    _obs = pd.DataFrame([{"sky": k, "rho": c["rho"]} for k, c in CLAIMS.items()])
    _null = (
        alt.Chart(pd.DataFrame(_nrows))
        .transform_density("rho", groupby=["sky"], as_=["rho", "density"], extent=[-0.6, 1])
        .mark_area(opacity=0.35, color=DIM)
        .encode(x=alt.X("rho:Q", title="agreement with /map (Spearman rho)"), y=alt.Y("density:Q", title=None))
    )
    _ticks = (
        alt.Chart(_obs)
        .mark_rule(strokeWidth=2.5)
        .encode(x="rho:Q", color=alt.Color("sky:N", scale=_sky_scale, legend=None), tooltip=["sky", alt.Tooltip("rho:Q", format=".3f")])
    )
    _agree = (
        (_null + _ticks)
        .properties(width=420, height=320, title="Each sky's agreement against its shuffled-identity null")
    )
    mo.vstack(
        [
            mo.md("## The two clauses"),
            alt.hconcat(_frontier, _agree)
            .properties(background=BG)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#1a1a20", domainColor=DIM, labelFont="serif", titleFont="serif")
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
            [{"planet": p["label"], "members now": p["n"], "moved (deg)": round(p["moved"], 1)} for p in PLANETS]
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
            NULL_ITEM.append(float(np.median(np.degrees(np.arccos(np.clip((_a * _b).sum(1), -1, 1))))))
            _pa, _pb = _skies[_i]["pos"], _skies[_j]["pos"] @ _rot
            NULL_PLANET.append(np.degrees(np.arccos(np.clip((_pa * _pb).sum(1), -1, 1))).tolist())
    return NULL_CLAIMS, NULL_ITEM, NULL_PLANET, REFITS


@app.cell
def _(BG, CLAIMS, DIM, GOLD, MUTED, NULL_CLAIMS, NULL_ITEM, NULL_PLANET, PLANETS, REFITS, SKYDF, TEXT, alt, mo, pd, same_themes):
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
            title="Each planet's move, then to now (gold), inside seed-to-seed refits of the same data (grey)",
        )
        _cl = pd.DataFrame(
            [{"what": "K* (deg)", "v": c["k_star"], "kind": "seed refit"} for c in NULL_CLAIMS]
            + [{"what": "agreement rho", "v": c["rho"], "kind": "seed refit"} for c in NULL_CLAIMS]
            + [{"what": "K* (deg)", "v": c["k_star"], "kind": k} for k, c in CLAIMS.items()]
            + [{"what": "agreement rho", "v": c["rho"], "kind": k} for k, c in CLAIMS.items()]
            + [{"what": "K* (deg)", "v": 3.0, "kind": "Aug 11 · the record"}, {"what": "agreement rho", "v": 0.710, "kind": "Aug 11 · the record"}]
        )
        _kinds = ["seed refit", "Aug 11 · the record", *CLAIMS]
        def _one(what):
            return (
                alt.Chart(_cl[_cl.what == what])
                .transform_calculate(jitter="(random() - 0.5) * 16")
                .mark_circle(size=90, opacity=0.85)
                .encode(
                    yOffset=alt.YOffset("jitter:Q", scale=None),
                    x=alt.X("v:Q", title=what, scale=alt.Scale(zero=False)),
                    y=alt.Y("kind:N", sort=_kinds, title=None),
                    color=alt.Color(
                        "kind:N",
                        scale=alt.Scale(
                            domain=_kinds,
                            range=["#6a6a74", TEXT, MUTED, GOLD, "#ff4d6d"][: len(_kinds)],
                        ),
                        legend=None,
                    ),
                    tooltip=["kind", alt.Tooltip("v:Q", format=".3f")],
                )
                .properties(width=300, height=150)
            )

        _strip = alt.vconcat(_one("K* (deg)"), _one("agreement rho"))
        _med = float(SKYDF.moved.median())
        _view = mo.vstack(
            [
                mo.md(
                    f"Median item drift then to now is **{_med:.1f}°**; between two seeds on identical data it is "
                    f"**{min(NULL_ITEM):.1f}° to {max(NULL_ITEM):.1f}°** ({len(NULL_ITEM)} seed pairs, {len(REFITS)} seeds)."
                ),
                alt.hconcat(_planets, _strip)
                .properties(background=BG)
                .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#1a1a20", domainColor=DIM, labelFont="serif", titleFont="serif", labelLimit=260)
                .configure_title(color=TEXT, font="serif", fontSize=13, anchor="start")
                .configure_view(stroke=None),
            ]
        )
    mo.vstack([mo.md("## Is the drift bigger than a refit?"), _view])
    return


if __name__ == "__main__":
    app.run()
