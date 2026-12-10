# /// script
# [tool.marimo.opengraph]
# title = "77 · The first pairs sitting"
# description = "Artsy tells kept posts from the rest; no word tells which of two is kept. The registered test needs a bigger sitting."
# ///
"""Section 77: what the first pairs sitting can and cannot say.

Reads the measurement scripts/e77_pairs.py leaves under
~/.ytk/replications/77-pairs/. Frames come from the hub, on whatever host
this page was opened from.

    uv run --group figures marimo edit docs/assets/77-pairs/notebook.py
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(
    width="full",
    app_title="77 · the first pairs sitting",
    css_file="../notebook.css",
)


@app.cell
def _():
    import json
    import math
    import sys
    from pathlib import Path

    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd
    from scipy.stats import binom, binomtest

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    sys.path.insert(0, str(REPO))
    from plot_assets import BG, BLUE, CYAN, DIM, GOLD, MUTED, PURPLE, RED, TEXT, hub_base

    from ytk.ui.themes import CONTENT

    REPL = Path.home() / ".ytk" / "replications" / "77-pairs"
    MEDIA = hub_base(mo) + "/api/themes/media/"
    SERIF = "Besley, Newsreader, Georgia, serif"
    _ = alt.data_transformers.disable_max_rows()
    _ = alt.renderers.set_embed_options(actions=False)

    def house(c):
        """The house finish for every Altair chart in this notebook."""
        return (
            c.configure(background=BG, font=SERIF)
            .configure_view(stroke=None)
            .configure_axis(
                labelColor=MUTED,
                titleColor=MUTED,
                gridColor="#17171c",
                domainColor=DIM,
                tickColor=DIM,
                labelFont=SERIF,
                titleFont=SERIF,
                labelFontSize=12,
                titleFontSize=12,
                titleFontWeight="normal",
            )
            .configure_axisY(labelColor=TEXT, labelFontSize=14, labelPadding=12, labelLimit=360)
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont=SERIF,
                titleFont=SERIF,
                labelFontSize=12,
                labelLimit=420,
                orient="bottom",
                direction="horizontal",
            )
            .configure_title(
                font=SERIF,
                color=TEXT,
                fontSize=18,
                fontWeight="normal",
                anchor="start",
                subtitleColor=MUTED,
                subtitleFont=SERIF,
                subtitleFontSize=13,
                offset=14,
            )
        )

    def cover(key):
        """The frame a post is shown by: middle prepared frame, else the first slide."""
        d = CONTENT / key
        fr = sorted(
            (p for p in (d / "frames").glob("f-*.jpg") if not p.name.startswith("._")),
            key=lambda p: int(p.stem[2:]),
        )
        if fr:
            return fr[len(fr) // 2].name
        sl = sorted(p.name for p in d.glob("slide-*.webp") if not p.name.startswith("._"))
        return sl[0] if sl else ""

    return (
        BLUE,
        CYAN,
        DIM,
        GOLD,
        MEDIA,
        MUTED,
        PURPLE,
        RED,
        REPL,
        TEXT,
        alt,
        binom,
        binomtest,
        cover,
        house,
        json,
        math,
        mo,
        np,
        pd,
    )


@app.cell
def _(REPL, json, mo, np):
    mo.stop(
        not (REPL / "results.json").exists(),
        mo.md("No measurement yet: run `uv run python scripts/e77_pairs.py` first."),
    )
    META = json.loads((REPL / "results.json").read_text())
    Z = dict(np.load(REPL / "results.npz"))
    TRIALS = json.loads((REPL / "pairs.json").read_text())
    return META, TRIALS, Z


@app.cell
def _(META, mo, np, Z):
    _s, _r = META["sitting"], META["registered"]
    _clear = [
        w["name"]
        for w in META["words"]
        if w["pictures"]["verdict_ci95"][0] > np.percentile(Z[f"{w['slug']}__pictures__null"], 97.5)
    ]
    _best = max(META["words"], key=lambda w: w["pictures"]["agree"])
    _rate = _s["picks"] / _s["first_showings"]
    _need = META["picks_needed_for_80pct_power"]["0.7"]
    mo.md(f"""
    <div style="color:#f2b950;letter-spacing:0.18em;font-size:12px">SECTION 77 · MEASURED {META["drawn"]}</div>

    # The first pairs sitting

    Two saved posts on one subject, one keypress: the one kept for how it looks, both, or
    neither. Of {_s["first_showings"]} pairs shown once: {_s["choices"]["left"]} left,
    {_s["choices"]["right"]} right, {_s["choices"]["both"]} both, {_s["choices"]["neither"]}
    neither. The {_s["repeats"]} pairs shown again came back the same
    **{_s["repeats_same"]} of {_s["repeats"]}**.

    Every taught word was refit with every post of this sitting removed from its answers.
    **{", ".join(_clear)}** tells the kept posts from the rest clear of its shuffles. Within a
    pair on one subject, no word beats a coin: the best, {_best["name"]}, agrees with
    {_best["pictures"]["agree"]} of {_best["pictures"]["of"]} picks. The test registered
    before the sitting got {_r["test_picks"]} of the {_r["declared_minimum_test_picks"]}
    picks it needed and gives no verdict. Seeing a preference right 70% of the time takes
    {_need} picks, about {round(_need / _rate)} pairs at this sitting's rate.
    """)
    return


@app.cell
def _(DIM, META, MUTED, PURPLE, RED, TEXT, Z, alt, binom, house, np, pd):
    _rows, _nulls = [], []
    _n = META["words"][0]["pictures"]["of"]
    for _w in META["words"]:
        for _m in ("pictures", "text"):
            _r = _w[_m]
            _rows.append(
                {
                    "word": _w["name"],
                    "eye": "the four picture eyes, averaged" if _m == "pictures" else "text",
                    "kept vs not": _r["verdict_auc"],
                    "k_lo": _r["verdict_ci95"][0],
                    "k_hi": _r["verdict_ci95"][1],
                    "which of two": _r["agree"] / _r["of"],
                    "w_lo": _r["agree_ci95"][0],
                    "w_hi": _r["agree_ci95"][1],
                    "picks": f"{_r['agree']} of {_r['of']}",
                }
            )
        _nulls.append(
            {
                "word": _w["name"],
                "p975": float(np.percentile(Z[f"{_w['slug']}__pictures__null"], 97.5)),
            }
        )
    _df, _nl = pd.DataFrame(_rows), pd.DataFrame(_nulls)
    _order = list(_df[_df.eye != "text"].sort_values("kept vs not", ascending=False).word)
    _y = alt.Y("word:N", sort=_order, title=None)
    _eye = alt.Color(
        "eye:N",
        scale=alt.Scale(domain=["the four picture eyes, averaged", "text"], range=[PURPLE, TEXT]),
        title=None,
    )
    _shape = alt.Shape(
        "eye:N",
        scale=alt.Scale(
            domain=["the four picture eyes, averaged", "text"], range=["circle", "diamond"]
        ),
        title=None,
    )
    _off = alt.YOffset("eye:N", scale=alt.Scale(domain=["the four picture eyes, averaged", "text"]))
    _x = alt.Scale(domain=[0.15, 0.95])

    def _panel(field, lo, hi, title, band):
        whisk = (
            alt.Chart(_df)
            .mark_rule(strokeWidth=1.6)
            .encode(
                x=alt.X(f"{lo}:Q", scale=_x, title=title),
                x2=f"{hi}:Q",
                y=_y,
                yOffset=_off,
                color=_eye,
            )
        )
        dots = (
            alt.Chart(_df)
            .mark_point(filled=True, size=130, opacity=1, stroke="#08080a", strokeWidth=1.5)
            .encode(
                x=f"{field}:Q",
                y=_y,
                yOffset=_off,
                color=_eye,
                shape=_shape,
                tooltip=["word:N", "eye:N", alt.Tooltip(f"{field}:Q", format=".3f"), "picks:N"],
            )
        )
        chance = (
            alt.Chart(pd.DataFrame({"x": [0.5]}))
            .mark_rule(color=RED, strokeDash=[4, 4])
            .encode(x="x:Q")
        )
        return alt.layer(band, chance, whisk, dots).properties(width=440, height=460)

    _null_tick = (
        alt.Chart(_nl)
        .mark_tick(color=MUTED, thickness=1.5, size=26)
        .encode(
            x=alt.X("p975:Q", scale=_x),
            y=_y,
            tooltip=[alt.Tooltip("p975:Q", format=".3f", title="97.5% of shuffles")],
        )
    )
    _lo, _hi = binom.ppf(0.025, _n, 0.5) / _n, binom.ppf(0.975, _n, 0.5) / _n
    _coin = (
        alt.Chart(pd.DataFrame({"a": [_lo], "b": [_hi]}))
        .mark_rect(color=DIM, opacity=0.45)
        .encode(x=alt.X("a:Q", scale=_x), x2="b:Q")
    )
    house(
        alt.hconcat(
            _panel("kept vs not", "k_lo", "k_hi", "AUC, kept posts over not kept", _null_tick),
            _panel(
                "which of two",
                "w_lo",
                "w_hi",
                f"share of {_n} picks where the word ranks the kept post higher",
                _coin,
            ),
            spacing=60,
        ).properties(
            title=alt.Title(
                "Which posts are kept, and which of two",
                subtitle=[
                    "Left: short grey bar, the 97.5th percentile of 2,000 label shuffles. "
                    f"Right: grey band, 95% of a coin over {_n} picks.",
                    "Whiskers: 95% of pair resamples (left), Wilson (right).",
                ],
            )
        )
    )
    return


@app.cell
def _(TRIALS, mo):
    _labels = {"left": "picks", "right": "picks", "both": "both", "neither": "neither"}
    kind = mo.ui.dropdown(options=["picks", "both", "neither", "all"], value="picks", label="show")
    arm = mo.ui.dropdown(options=["both arms", "apart", "control"], value="both arms", label="arm")
    mo.md(f"""
    ## The pairs, one at a time

    Each pair as it was shown, the kept post framed in gold, and where every taught word
    (refit without this sitting) places each post among all saved posts.

    {mo.hstack([kind, arm], justify="start", gap=2)}
    """)
    return arm, kind


@app.cell
def _(TRIALS, arm, kind, mo):
    SHOWN = [
        t
        for t in TRIALS
        if (
            kind.value == "all"
            or {"left": "picks", "right": "picks"}.get(t["choice"], t["choice"]) == kind.value
        )
        and (arm.value == "both arms" or t["arm"] == arm.value)
        and len(t["at"]) == 2
    ]
    pick = mo.ui.slider(
        0, max(len(SHOWN) - 1, 0), value=0, label=f"pair (of {len(SHOWN)})", full_width=True
    )
    pick  # noqa: B018 -- marimo displays a cell's last expression
    return SHOWN, pick


@app.cell
def _(GOLD, MEDIA, META, MUTED, PURPLE, SHOWN, TEXT, Z, alt, cover, house, mo, pd, pick):
    mo.stop(not SHOWN, mo.md("No pairs match."))
    _t = SHOWN[pick.value]

    def _frame(side):
        k = _t[side]
        kept = _t["choice"] == side or _t["choice"] == "both"
        border = GOLD if kept else "#2e2e36"
        label = {
            True: "kept" if _t["choice"] in ("left", "right") else "both kept",
            False: "passed over" if _t["choice"] in ("left", "right") else "neither kept",
        }[kept]
        return mo.Html(
            f'<div style="display:flex;flex-direction:column;gap:6px;width:240px">'
            f'<img src="{MEDIA}{k}/{cover(k)}" style="width:240px;aspect-ratio:9/16;object-fit:cover;'
            f'border:{4 if kept else 1}px solid {border};background:#000">'
            f'<span style="color:{GOLD if kept else MUTED};font-size:13px">{side}: {label}</span></div>'
        )

    _rows = []
    for _w in META["words"]:
        _p = Z[f"{_w['slug']}__pictures__pct"]
        for side in ("left", "right"):
            _rows.append({"word": _w["name"], "side": side, "place": float(_p[_t["at"][_t[side]]])})
    _df = pd.DataFrame(_rows)
    _kept = _t["choice"] if _t["choice"] in ("left", "right") else None
    _bars = house(
        alt.Chart(_df)
        .mark_bar(height=9)
        .encode(
            x=alt.X(
                "place:Q",
                scale=alt.Scale(domain=[0, 1]),
                title="place among all saved posts (1 = top)",
            ),
            y=alt.Y("word:N", title=None),
            yOffset=alt.YOffset("side:N", scale=alt.Scale(domain=["left", "right"])),
            color=alt.Color(
                "side:N",
                scale=alt.Scale(
                    domain=["left", "right"],
                    range=[GOLD if _kept == "left" else PURPLE, GOLD if _kept == "right" else TEXT],
                ),
                title=None,
            ),
            tooltip=["word:N", "side:N", alt.Tooltip("place:Q", format=".2f")],
        )
        .properties(
            width=420,
            height=430,
            title=alt.Title(
                "Each word's place for each side",
                subtitle="gold: the kept side, where there is one",
            ),
        )
    )
    _why = (
        f"<p style='color:#eceae7;font-style:italic;max-width:520px'>“{_t['reason']}”</p>"
        if _t["reason"]
        else ""
    )
    mo.vstack(
        [
            mo.md(
                f"**{_t['choice']}** · {_t['arm']} arm · {_t['split']} split · subject group {_t['subject']}"
            ),
            mo.hstack(
                [_frame("left"), _frame("right"), _bars], justify="start", gap=2, align="start"
            ),
            mo.Html(_why),
        ]
    )
    return


@app.cell
def _(mo):
    acc = mo.ui.slider(
        0.55, 0.9, step=0.01, value=0.7, label="the preference picks the kept post", show_value=True
    )
    pairs_n = mo.ui.slider(
        30, 300, step=10, value=130, label="pairs in the next sitting", show_value=True
    )
    mo.md(f"""
    ## Planning the next sitting

    A sitting only answers if it has enough picks. Set how often a real preference would pick
    the kept post, and how many pairs you would sit.

    {mo.hstack([acc, pairs_n], justify="start", gap=3)}
    """)
    return acc, pairs_n


@app.cell
def _(BLUE, GOLD, META, MUTED, RED, acc, alt, binomtest, house, math, mo, np, pairs_n, pd):
    _rate = META["sitting"]["picks"] / META["sitting"]["first_showings"]

    def _power(n, a):
        rej = [k for k in range(n + 1) if binomtest(k, n).pvalue <= 0.05]
        return float(sum(math.comb(n, k) * a**k * (1 - a) ** (n - k) for k in rej))

    _picks = round(pairs_n.value * _rate)
    _p = _power(_picks, acc.value)
    _grid = list(range(20, 301, 10))
    _curve = pd.DataFrame(
        {"pairs": _grid, "chance": [_power(round(n * _rate), acc.value) for n in _grid]}
    )
    _need = next(
        (n for n in range(20, 1000, 5) if _power(round(n * _rate), acc.value) >= 0.8), None
    )
    _line = (
        alt.Chart(_curve)
        .mark_line(color=BLUE, strokeWidth=2.5, interpolate="linear")
        .encode(
            x=alt.X("pairs:Q", title="pairs sat"),
            y=alt.Y("chance:Q", scale=alt.Scale(domain=[0, 1]), title="chance the sitting sees it"),
        )
    )
    _now = (
        alt.Chart(pd.DataFrame({"pairs": [pairs_n.value], "chance": [_p]}))
        .mark_point(filled=True, size=220, color=GOLD, stroke="#08080a", strokeWidth=2)
        .encode(x="pairs:Q", y="chance:Q")
    )
    _bar = (
        alt.Chart(pd.DataFrame({"y": [0.8]}))
        .mark_rule(color=RED, strokeDash=[4, 4])
        .encode(y="y:Q")
    )
    _this = (
        alt.Chart(pd.DataFrame({"x": [META["sitting"]["first_showings"]]}))
        .mark_rule(color=MUTED, strokeDash=[2, 3])
        .encode(x="x:Q")
    )
    mo.vstack(
        [
            mo.md(
                f"At this sitting's pick rate ({_rate:.0%} of pairs end in a pick), **{pairs_n.value} pairs** "
                f"give about **{_picks} picks**, and a {acc.value:.0%} preference would be seen with "
                f"**{_p:.0%}** chance. Reaching 80% takes about **{_need} pairs**."
            ),
            house(
                alt.layer(_this, _bar, _line, _now).properties(
                    width="container",
                    height=300,
                    title=alt.Title(
                        "Chance a sitting of a given size sees the preference",
                        subtitle="Red: 80%. Dotted: the size of the December 7 sitting. The steps are real: picks come in whole numbers.",
                    ),
                )
            ),
        ]
    )
    return


@app.cell
def _(DIM, GOLD, META, RED, alt, binom, house, mo, pd):
    _rows = []
    for _m in META["measures"]:
        _n = _m["of"]
        _rows.append(
            {
                "measure": f"{_m['more_label']} ({_n})",
                "share": _m["more"] / _n,
                "lo": _m["ci95"][0],
                "hi": _m["ci95"][1],
                "c_lo": binom.ppf(0.025, _n, 0.5) / _n,
                "c_hi": binom.ppf(0.975, _n, 0.5) / _n,
                "when": "added after the typed reasons"
                if _m["added_after_reasons"]
                else "fixed before the sitting",
                "picks": f"{_m['more']} of {_n}",
            }
        )
    _df = pd.DataFrame(_rows)
    _y = alt.Y("measure:N", sort=list(_df.measure), title=None)
    _x = alt.Scale(domain=[0, 1])
    mo.vstack(
        [
            mo.md("""
    ## The measures against the reasons

    Two typed reasons named editing. Cuts and movement were added after them, so they are
    not blind; both lean the way the reasons do, and both stay inside a coin.
    """),
            house(
                alt.layer(
                    alt.Chart(_df)
                    .mark_bar(color=DIM, opacity=0.5, height=18)
                    .encode(
                        x=alt.X(
                            "c_lo:Q", scale=_x, title="share of picks where the kept post had more"
                        ),
                        x2="c_hi:Q",
                        y=_y,
                    ),
                    alt.Chart(pd.DataFrame({"x": [0.5]}))
                    .mark_rule(color=RED, strokeDash=[4, 4])
                    .encode(x="x:Q"),
                    alt.Chart(_df)
                    .mark_rule(color="#eceae7", strokeWidth=1.6)
                    .encode(x="lo:Q", x2="hi:Q", y=_y),
                    alt.Chart(_df)
                    .mark_point(size=150, strokeWidth=2.2, color=GOLD)
                    .encode(
                        x="share:Q",
                        y=_y,
                        fill=alt.Fill(
                            "when:N",
                            scale=alt.Scale(
                                domain=[
                                    "fixed before the sitting",
                                    "added after the typed reasons",
                                ],
                                range=[GOLD, "#000000"],
                            ),
                            title=None,
                        ),
                        tooltip=["measure:N", "picks:N", "when:N"],
                    ),
                ).properties(width="container", height=300)
            ),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
