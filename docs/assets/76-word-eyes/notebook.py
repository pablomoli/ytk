# /// script
# [tool.marimo.opengraph]
# title = "76 · Which eye sees each word"
# description = "Text is never the best eye; pictures beat it on 4 of 10 words, style wins only on tutorial."
# ///
"""Section 76: which of five ways of seeing ranks each taught word best.

Reads the measurement scripts/e76_word_eyes.py leaves under
~/.ytk/replications/76-word-eyes/. Covers come from the hub, on whatever
host this page was opened from.

    uv run --group figures marimo edit docs/assets/76-word-eyes/notebook.py
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(
    width="full",
    app_title="76 · which eye sees each word",
    css_file="../notebook.css",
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

    REPO = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPO / "scripts"))
    from plot_assets import BG, BLUE, CYAN, DIM, GOLD, MUTED, PURPLE, RED, TEXT, hub_base

    REPL = Path.home() / ".ytk" / "replications" / "76-word-eyes"
    MEDIA = hub_base(mo) + "/api/themes/media/"
    SERIF = "Besley, Newsreader, Georgia, serif"
    EYES = ["siglip2", "radio", "dinov3", "csd"]
    SPACES = ["text", *EYES]
    COLOR = {"text": TEXT, "siglip2": BLUE, "radio": PURPLE, "dinov3": CYAN, "csd": GOLD}
    NAME = {
        "text": "text: speech, caption, frame descriptions",
        "siglip2": "SigLIP 2: what is shown",
        "radio": "C-RADIOv4: shown and structure",
        "dinov3": "DINOv3: structure",
        "csd": "CSD: style only",
    }
    # 10 words x 500 shuffles and 2 x 2,000 resamples are drawn whole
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
            .configure_axisY(labelColor=TEXT, labelFontSize=14, labelPadding=12)
            .configure_legend(
                labelColor=TEXT,
                titleColor=MUTED,
                labelFont=SERIF,
                titleFont=SERIF,
                labelFontSize=12,
                orient="bottom",
                direction="horizontal",
                columns=3,
                labelLimit=420,
                symbolStrokeWidth=2,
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
            .configure_header(labelColor=TEXT, labelFont=SERIF, labelFontSize=14, title=None)
        )

    return (
        COLOR,
        DIM,
        EYES,
        GOLD,
        MEDIA,
        MUTED,
        NAME,
        PURPLE,
        RED,
        REPL,
        SPACES,
        TEXT,
        alt,
        house,
        json,
        mo,
        np,
        pd,
    )


@app.cell
def _(REPL, json, mo, np):
    mo.stop(
        not (REPL / "results.json").exists(),
        mo.md("No measurement yet: run `uv run python scripts/e76_word_eyes.py` first."),
    )
    META = json.loads((REPL / "results.json").read_text())
    Z = dict(np.load(REPL / "results.npz"))
    POSTS = json.loads((REPL / "posts.json").read_text())
    J = {m: i for i, m in enumerate(META["models"])}
    WORDS = {r["name"]: r for r in META["words"]}
    return J, META, POSTS, WORDS, Z


@app.cell
def _(EYES, J, META, Z, np):
    def pictures(a):
        return float(np.mean([a[m] for m in EYES]))

    def contrast(r, a, b):
        bt = Z[f"{r['slug']}__boot"]
        return bt[:, [J[m] for m in a]].mean(1) - bt[:, [J[m] for m in b]].mean(1)

    def clears(d):
        lo, hi = np.percentile(d, [2.5, 97.5])
        return 1 if lo > 0 else (-1 if hi < 0 else 0)

    ORDER = [
        r["name"]
        for r in sorted(
            META["words"], key=lambda r: max(r["auc"][m] for m in EYES) - r["auc"]["text"]
        )
    ][::-1]
    PIC_UP = [r["name"] for r in META["words"] if clears(contrast(r, EYES, ["text"])) > 0]
    PIC_DOWN = [r["name"] for r in META["words"] if clears(contrast(r, EYES, ["text"])) < 0]
    STYLE_UP = [r["name"] for r in META["words"] if clears(contrast(r, ["csd"], ["siglip2"])) > 0]
    STYLE_DOWN = [r["name"] for r in META["words"] if clears(contrast(r, ["csd"], ["siglip2"])) < 0]
    TEXT_BEST = [
        r["name"] for r in META["words"] if r["auc"]["text"] >= max(r["auc"][m] for m in EYES)
    ]
    return (
        ORDER,
        PIC_DOWN,
        PIC_UP,
        STYLE_DOWN,
        STYLE_UP,
        TEXT_BEST,
        clears,
        contrast,
        pictures,
    )


@app.cell
def _(META, PIC_DOWN, PIC_UP, STYLE_DOWN, STYLE_UP, TEXT_BEST, mo):
    _n_yes = sum(r["yes"] for r in META["words"])
    _n_not = sum(r["not"] for r in META["words"])

    def _list(xs):
        return ", ".join(xs) if xs else "none"

    mo.md(f"""
    <div style="color:#f2b950;letter-spacing:0.18em;font-size:12px">SECTION 76 · MEASURED {META["drawn"]}</div>

    # Which eye sees each word

    Ten words taught by hand on the words page, {_n_yes:,} yes and {_n_not:,} not over
    {META["posts_in_archive"]:,} saved posts. Each post can be seen five ways: as **text**
    (its speech, caption and a vision model's description of its frames) or through four
    **picture** models run on the frames themselves. If a word is ranked best by the
    pictures it names a look; by the text, a subject.

    **Text is the best eye on {len(TEXT_BEST)} of {len(META["words"])} words.**
    The four picture eyes, averaged, beat text with their whole 95% band clear of zero on
    **{_list(PIC_UP)}**; text beats them on {_list(PIC_DOWN)}.
    From the same pixels, style (CSD) beats what-is-shown (SigLIP 2) only on
    **{_list(STYLE_UP)}**, and loses on {_list(STYLE_DOWN)}.
    """)
    return


@app.cell
def _(COLOR, DIM, EYES, J, META, MUTED, NAME, ORDER, RED, SPACES, TEXT, Z, alt, house, mo, np, pd):
    _null, _dots, _ci, _gap = [], [], [], []
    for _r in META["words"]:
        _nl = Z[f"{_r['slug']}__null"][:, [J[m] for m in SPACES]].ravel()
        _null += [{"word": _r["name"], "auc": float(v)} for v in _nl]
        _best = max(EYES, key=lambda m: _r["auc"][m])
        for _m in SPACES:
            _dots.append(
                {
                    "word": _r["name"],
                    "eye": NAME[_m],
                    "space": _m,
                    "auc": _r["auc"][_m],
                    "lo": _r["ci95"][_m][0],
                    "hi": _r["ci95"][_m][1],
                    "answers": f"{_r['yes']} yes / {_r['not']} not, {_r['creators']} creators",
                }
            )
        for _m in ("text", _best):
            _ci.append(
                {"word": _r["name"], "space": _m, "lo": _r["ci95"][_m][0], "hi": _r["ci95"][_m][1]}
            )
        _gap.append(
            {
                "word": _r["name"],
                "a": _r["auc"]["text"],
                "b": _r["auc"][_best],
                "space": _best,
                "label": f"{_r['auc'][_best] - _r['auc']['text']:+.2f}",
                "p95": float(np.percentile(_nl, 95)),
            }
        )
    _null, _dots, _ci, _gap = map(pd.DataFrame, (_null, _dots, _ci, _gap))
    _y = alt.Y("word:N", sort=ORDER, title=None)
    _x = alt.X("auc:Q", scale=alt.Scale(domain=[0.38, 1.0]), title="AUC on creators never seen")
    _space_color = alt.Color(
        "space:N",
        scale=alt.Scale(domain=list(COLOR), range=list(COLOR.values())),
        legend=None,
    )
    _shuffles = (
        alt.Chart(_null).mark_tick(color=DIM, opacity=0.22, thickness=1, size=18).encode(x=_x, y=_y)
    )
    _p95 = (
        alt.Chart(_gap)
        .mark_tick(color=MUTED, thickness=1.5, size=22)
        .encode(
            x="p95:Q",
            y=_y,
            tooltip=[alt.Tooltip("p95:Q", format=".3f", title="95% of shuffles below")],
        )
    )
    _span = (
        alt.Chart(_gap)
        .mark_rule(strokeWidth=9, opacity=0.25, strokeCap="round")
        .encode(x="a:Q", x2="b:Q", y=_y, color=_space_color)
    )
    _whisk = (
        alt.Chart(_ci)
        .mark_rule(strokeWidth=1.6)
        .encode(x="lo:Q", x2="hi:Q", y=_y, color=_space_color)
    )
    _eyes = (
        alt.Chart(_dots)
        .mark_point(filled=True, opacity=1, stroke="#08080a", strokeWidth=2)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color(
                "eye:N",
                scale=alt.Scale(domain=[NAME[m] for m in COLOR], range=list(COLOR.values())),
                legend=None,
            ),
            shape=alt.Shape(
                "eye:N",
                scale=alt.Scale(
                    domain=[NAME[m] for m in COLOR],
                    range=["diamond", "circle", "circle", "circle", "circle"],
                ),
                legend=None,
            ),
            size=alt.condition(alt.datum.space == "text", alt.value(240), alt.value(130)),
            tooltip=[
                "word:N",
                "eye:N",
                alt.Tooltip("auc:Q", format=".3f", title="AUC"),
                alt.Tooltip("lo:Q", format=".3f", title="95% low"),
                alt.Tooltip("hi:Q", format=".3f", title="95% high"),
                "answers:N",
            ],
        )
    )
    _labels = (
        alt.Chart(_gap)
        .mark_text(align="left", dx=10, fontSize=14, color=TEXT)
        .encode(x=alt.datum(1.0), y=_y, text="label:N")
    )
    _chance = (
        alt.Chart(pd.DataFrame({"x": [0.5]}))
        .mark_rule(color=RED, strokeDash=[4, 4])
        .encode(x="x:Q")
    )
    FIVE = house(
        alt.layer(_shuffles, _p95, _chance, _span, _whisk, _eyes, _labels).properties(
            width="container",
            height=560,
            title=alt.Title(
                "Five eyes, ten words",
                subtitle=[
                    "Grey ticks: the same fit on shuffled answers; short bar: their 95th percentile.",
                    "Diamond: text. Whiskers: 95% of creator resamples for text and the best picture eye. "
                    "Right: best picture eye minus text.",
                ],
            ),
        )
    )
    _key = "".join(
        f'<span style="margin-right:26px;white-space:nowrap">'
        f'<span style="color:{COLOR[m]};font-size:{17 if m == "text" else 15}px">'
        f"{'&#9670;' if m == 'text' else '&#9679;'}</span> {NAME[m]}</span>"
        for m in COLOR
    )
    mo.vstack(
        [
            FIVE,
            mo.Html(
                f'<div style="color:#eceae7;font-size:13px;padding-left:12px">{_key}'
                f'<span style="white-space:nowrap"><span style="color:{MUTED}">|</span> '
                "shuffled answers and their 95th percentile</span></div>"
            ),
        ]
    )
    return


@app.cell
def _(GOLD, META, ORDER, PURPLE, RED, alt, contrast, house, mo, np, pd, EYES):
    _rows = []
    for _r in META["words"]:
        for _k, _d in (
            ("pictures minus text", contrast(_r, EYES, ["text"])),
            ("style minus what is shown", contrast(_r, ["csd"], ["siglip2"])),
        ):
            _lo, _hi = np.percentile(_d, [2.5, 97.5])
            _rows += [{"word": _r["name"], "contrast": _k, "d": float(v)} for v in _d[::2]]
    _df = pd.DataFrame(_rows)
    _base = alt.Chart()
    _ridge = (
        _base.transform_density(
            "d", groupby=["word", "contrast"], as_=["d", "density"], extent=[-0.2, 0.3], steps=160
        )
        .mark_area(opacity=0.55, interpolate="monotone", strokeWidth=1.2)
        .encode(
            x=alt.X(
                "d:Q",
                title="AUC difference (paired over creator resamples)",
                scale=alt.Scale(domain=[-0.2, 0.3]),
            ),
            y=alt.Y("density:Q", axis=None),
            color=alt.Color(
                "contrast:N",
                scale=alt.Scale(
                    domain=["pictures minus text", "style minus what is shown"],
                    range=[PURPLE, GOLD],
                ),
                title=None,
            ),
            stroke=alt.Color(
                "contrast:N",
                scale=alt.Scale(
                    domain=["pictures minus text", "style minus what is shown"],
                    range=[PURPLE, GOLD],
                ),
                legend=None,
            ),
        )
    )
    _zero = _base.mark_rule(color=RED, strokeWidth=1.2).encode(x=alt.datum(0))
    RIDGES = house(
        alt.layer(_ridge, _zero, data=_df)
        .properties(width=440, height=56)
        .facet(
            row=alt.Row(
                "word:N",
                sort=ORDER,
                header=alt.Header(labelAngle=0, labelAlign="left", labelOrient="left"),
            ),
            column=alt.Column("contrast:N", header=alt.Header(labelFontSize=15)),
            spacing={"row": 2, "column": 40},
        )
        .properties(
            title=alt.Title(
                "Two contrasts, fixed before looking",
                subtitle=[
                    "Purple: the four picture eyes averaged, minus text. Gold: CSD (style only) minus "
                    "SigLIP 2 (what is shown), both from the pixels.",
                    "Each ridge is 1,000 of the 2,000 paired creator resamples; the red line is no difference.",
                ],
            )
        )
    )
    mo.vstack([RIDGES])
    return


@app.cell
def _(EYES, NAME, ORDER, mo):
    word = mo.ui.dropdown(options=ORDER, value=ORDER[0], label="word")
    eye = mo.ui.dropdown(
        options={"the four picture eyes, averaged": "pictures", **{NAME[m]: m for m in EYES}},
        value="the four picture eyes, averaged",
        label="against",
    )
    mo.md(f"""
    ## One word, post by post

    Every answered post for a word, placed by text (across) and by the picture eyes (up):
    each axis is the post's held-out place among all saved posts, 1 at the top. A yes far
    up and to the left is a post the pictures found and the words missed.
    Hover for the frame; drag a box to lay those posts out below.

    {mo.hstack([word, eye], justify="start", gap=2)}
    """)
    return eye, word


@app.cell
def _(EYES, GOLD, MEDIA, MUTED, POSTS, RED, TEXT, WORDS, Z, alt, eye, house, mo, np, pd, word):
    _r = WORDS[word.value]
    _s = _r["slug"]
    _keys = [str(k) for k in Z[f"{_s}__keys"]]
    _pic = (
        np.mean([Z[f"{_s}__pct__{m}"] for m in EYES], axis=0)
        if eye.value == "pictures"
        else Z[f"{_s}__pct__{eye.value}"]
    )
    _firm = Z[f"{_s}__firm"]
    _y = Z[f"{_s}__y"]
    POSTDF = pd.DataFrame(
        {
            "key": _keys,
            "text": Z[f"{_s}__pct__text"],
            "pictures": _pic,
            "answer": np.where(_y == 1, "yes", np.where(_firm, "firm no", "not (skipped)")),
            "shown": Z[f"{_s}__kind"],
            "creator": [POSTS[k]["creator"] for k in _keys],
            "caption": [POSTS[k]["caption"] for k in _keys],
            "image": [
                MEDIA + f"{k}/{POSTS[k]['cover']}" if POSTS[k]["cover"] else None for k in _keys
            ],
            "url": [POSTS[k]["url"] for k in _keys],
        }
    )
    POSTDF["lean"] = POSTDF["pictures"] - POSTDF["text"]
    _brush = alt.selection_interval(name="box")
    _ans = alt.Scale(domain=["yes", "not (skipped)", "firm no"], range=[GOLD, MUTED, RED])
    _pts = (
        alt.Chart(POSTDF)
        .mark_point(filled=True, opacity=0.85)
        .encode(
            x=alt.X(
                "text:Q",
                scale=alt.Scale(domain=[0, 1]),
                title="placed by text (1 = top of the archive)",
            ),
            y=alt.Y("pictures:Q", scale=alt.Scale(domain=[0, 1]), title="placed by the pictures"),
            color=alt.Color("answer:N", scale=_ans, title=None),
            shape=alt.Shape(
                "answer:N",
                scale=alt.Scale(
                    domain=["yes", "not (skipped)", "firm no"], range=["circle", "circle", "cross"]
                ),
                title=None,
            ),
            size=alt.value(58),
            tooltip=[
                alt.Tooltip("image:N"),
                alt.Tooltip("caption:N"),
                alt.Tooltip("creator:N"),
                alt.Tooltip("answer:N"),
                alt.Tooltip("shown:N", title="shown because"),
                alt.Tooltip("text:Q", format=".2f", title="text place"),
                alt.Tooltip("pictures:Q", format=".2f", title="picture place"),
            ],
        )
        .add_params(_brush)
    )
    _diag = (
        alt.Chart(pd.DataFrame({"a": [0, 1], "b": [0, 1]}))
        .mark_line(color="#3a3a42", strokeDash=[3, 4])
        .encode(x="a:Q", y="b:Q")
    )
    _corners = alt.layer(
        *(
            alt.Chart(pd.DataFrame({"x": [x], "y": [y], "t": [t]}))
            .mark_text(fontSize=13, color=MUTED, fontStyle="italic", align=al)
            .encode(x="x:Q", y="y:Q", text="t:N")
            for x, y, t, al in (
                (0.02, 0.985, "the pictures found, the words missed", "left"),
                (0.98, 0.015, "the words found, the pictures missed", "right"),
            )
        )
    )
    _yes = POSTDF[POSTDF.answer == "yes"]
    _above = float((_yes.lean > 0).mean())
    SCATTER = mo.ui.altair_chart(
        house(
            alt.layer(_diag, _pts, _corners, data=POSTDF).properties(
                width="container",
                height=620,
                title=alt.Title(
                    f"{word.value}: {len(_yes)} yes, {len(POSTDF) - len(_yes)} not",
                    subtitle=f"{_above:.0%} of the yes posts sit above the diagonal: placed higher "
                    f"by the pictures than by the words. AUC text {_r['auc']['text']:.3f}, "
                    f"pictures averaged {np.mean([_r['auc'][m] for m in EYES]):.3f}.",
                ),
            )
        ),
        legend_selection=False,
    )
    SCATTER  # noqa: B018 -- marimo displays a cell's last expression
    return POSTDF, SCATTER


@app.cell
def _(POSTDF, SCATTER, mo, pd):
    _v = SCATTER.value
    _sel = _v if isinstance(_v, pd.DataFrame) and len(_v) else None
    if _sel is None:
        _take = POSTDF[POSTDF.answer == "yes"].sort_values("lean", ascending=False).head(12)
        _head = (
            "The twelve yes posts the pictures lead on most (drag a box above to choose your own)"
        )
    else:
        _take = _sel.sort_values("lean", ascending=False).head(24)
        _head = f"{len(_sel)} posts in the box, the {len(_take)} the pictures lead on most"

    def _card(r):
        _img = f'<img src="{r.image}" loading="lazy">' if r.image else '<div class="noimg"></div>'
        return (
            f'<a class="e76-card" href="{r.url}" target="_blank" rel="noopener">{_img}'
            f'<span class="ans ans-{r.answer.split()[0]}">{r.answer}</span>'
            f'<span class="bars"><i style="width:{r.pictures * 100:.0f}%" class="p"></i>'
            f'<i style="width:{r.text * 100:.0f}%" class="t"></i></span>'
            f'<span class="who">{r.creator}</span></a>'
        )

    mo.vstack(
        [
            mo.md(f"#### {_head}"),
            mo.Html(
                """<style>
                .e76-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px}
                .e76-card{display:flex;flex-direction:column;gap:5px;text-decoration:none;color:#9a968f;font-size:12px}
                .e76-card img,.e76-card .noimg{width:100%;aspect-ratio:9/16;object-fit:cover;border:1px solid #2e2e36;background:#000}
                .e76-card .bars{display:flex;flex-direction:column;gap:3px}
                .e76-card .bars i{display:block;height:4px;background:#1a1a20}
                .e76-card .bars i.p{background:#9159ff}.e76-card .bars i.t{background:#eceae7}
                .e76-card .ans-yes{color:#f2b950}.e76-card .ans-firm{color:#ff4d6d}
                .e76-card .who{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
                </style><div class="e76-grid">"""
                + "".join(_card(r) for r in _take.itertuples())
                + "</div>"
            ),
            mo.md(
                "<span style='color:#9a968f'>Bars: purple, the post's place by the pictures; "
                "ivory, by text; a full bar is the top of the archive.</span>"
            ),
        ]
    )
    return


@app.cell
def _(COLOR, EYES, META, NAME, SPACES, alt, house, mo, pd):
    _rows = []
    for _r in META["words"]:
        if not _r["random_auc"]:
            continue
        for _m in SPACES:
            _rows.append(
                {
                    "word": f"{_r['name']} ({_r['random_shown']['yes']} yes / {_r['random_shown']['not']} not)",
                    "eye": NAME[_m],
                    "space": _m,
                    "all answers": _r["auc"][_m],
                    "random only": _r["random_auc"][_m],
                }
            )
    _df = pd.DataFrame(_rows)
    _c = alt.Scale(domain=[NAME[m] for m in COLOR], range=list(COLOR.values()))
    _link = (
        alt.Chart(_df)
        .mark_rule(strokeWidth=1.2, opacity=0.5)
        .encode(
            x=alt.X("all answers:Q", scale=alt.Scale(domain=[0.55, 0.95]), title="AUC"),
            x2="random only:Q",
            y=alt.Y("word:N", title=None, axis=alt.Axis(labelLimit=420)),
            yOffset=alt.YOffset("space:N", scale=alt.Scale(domain=SPACES)),
            color=alt.Color("eye:N", scale=_c, legend=None),
        )
    )
    _all = _link.mark_point(size=70, filled=False, strokeWidth=1.5).encode(x="all answers:Q")
    _rnd = _link.mark_point(size=110, filled=True).encode(
        x="random only:Q",
        color=alt.Color("eye:N", scale=_c, title=None),
        tooltip=[
            "word:N",
            "eye:N",
            alt.Tooltip("all answers:Q", format=".3f"),
            alt.Tooltip("random only:Q", format=".3f"),
        ],
    )
    _held = sum(
        max(r["random_auc"][m] for m in EYES) > r["random_auc"]["text"]
        for r in META["words"]
        if r["random_auc"]
    )
    mo.vstack(
        [
            mo.md(f"""
    ## The panel that could undo it

    The words page did not show posts at random: new words were seeded by SigLIP 2 phrase
    matching, then the page shows its own unsure and sure picks. Seeds ranked by SigLIP 2
    turn its near-misses into "not" answers, which handicaps the picture eyes, and text chose
    nothing, so the confound runs against the finding. Three words have enough posts the
    page drew at random to score on those alone. A picture eye still leads text on
    **{_held} of 3**.
    """),
            house(
                alt.layer(_link, _all, _rnd).properties(
                    width="container",
                    height=260,
                    title=alt.Title(
                        "Hollow: scored on every answer. Filled: only on posts drawn at random.",
                        subtitle="Colors as in the five-eyes chart: ivory text, blue SigLIP 2, "
                        "purple RADIO, cyan DINOv3, gold CSD.",
                    ),
                )
            ),
        ]
    )
    return


@app.cell
def _(META, mo):
    mo.md(f"""
    ## How it was measured

    - Every space is cut to the same {META["dims_per_space"]} standardized principal axes,
      so each fit has the same capacity; one balanced logistic fit (C = {META["C"]}) per space.
    - Held out by creator: {META["folds"]} folds over {META["repeats"]} random creator splits.
      A held-out post's score is its place among all {META["posts_in_archive"]:,} posts,
      averaged over the splits; AUC of yes against not is taken on those places.
    - Null: {META["shuffles"]} shuffles of the answers, refit the same way.
    - Intervals: {META["bootstraps"]:,} creator resamples, the same draw for every space,
      so differences are paired.
    - "All five joined" moves with the ridge strength and is kept out of every claim.

    Figures and the full write-up: `docs/assets/76-word-eyes/README.md`.
    """)
    return


if __name__ == "__main__":
    app.run()
