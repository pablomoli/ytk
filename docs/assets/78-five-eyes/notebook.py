# /// script
# [tool.marimo.opengraph]
# title = "78 · Five readers, one pile of saved posts"
# description = "Four picture models and one text model sort the same posts. The style model's neighbors look most alike; the text model agrees with the pictures least."
# ///
"""Section 78: the five models that read every saved post, shown side by side.

Reads the measurement scripts/e78_five_eyes.py leaves under
~/.ytk/replications/78-five-eyes/. Covers come from the hub, on whatever
host this page was opened from.

    uv run --group figures marimo edit docs/assets/78-five-eyes/notebook.py
"""

import marimo

__generated_with = "0.26.1"
app = marimo.App(
    width="full",
    app_title="78 · five readers, one pile of saved posts",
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

    REPL = Path.home() / ".ytk" / "replications" / "78-five-eyes"
    MEDIA = hub_base(mo) + "/api/themes/media/"
    SERIF = "Besley, Newsreader, Georgia, serif"
    READERS = ["siglip2", "dinov3", "csd", "radio", "text"]
    COLOR = {"siglip2": BLUE, "dinov3": CYAN, "csd": GOLD, "radio": PURPLE, "text": TEXT}
    SHORT = {
        "siglip2": "what is shown",
        "dinov3": "how it is built",
        "csd": "the style",
        "radio": "a mix",
        "text": "the words",
    }
    MODEL = {
        "siglip2": "SigLIP 2",
        "dinov3": "DINOv3",
        "csd": "CSD",
        "radio": "C-RADIOv4",
        "text": "Qwen3 text",
    }
    PLAIN = {
        "siglip2": "Learned from pictures paired with their captions, so it knows what things "
        "are called. Two posts sit close when they show the same kind of thing: a cat, a "
        "keyboard, a node graph.",
        "dinov3": "Learned from pictures alone, with no words at all. It attends to shapes "
        "and layout: a face in the middle, a grid of panels, a screen recording.",
        "csd": "Trained to tell artists apart, whatever they paint. Two posts sit close when "
        "they share a palette, a texture, a hand.",
        "radio": "A student trained to copy several picture models at once, so it has no "
        "single way of looking. It should land near the first two.",
        "text": "Never sees the frames. It reads what was said, the caption, and a written "
        "description of the frames.",
    }
    TRAIT = {
        "brightness": "how bright",
        "dark": "how much is near black",
        "warmth": "warm or cool color",
        "saturation": "how colorful",
        "detail": "fine detail",
        "contrast": "contrast",
        "motion": "how much it moves",
    }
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
                titleFontSize=12,
                titleFontWeight="normal",
                gradientLength=220,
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

    def key_line(extra=""):
        """The five readers by color, for under a chart."""
        dots = "".join(
            f'<span style="margin-right:24px;white-space:nowrap">'
            f'<span style="color:{COLOR[r]}">&#9679;</span> {SHORT[r]} '
            f'<span style="color:{MUTED}">({MODEL[r]})</span></span>'
            for r in READERS
        )
        return mo.Html(
            f'<div style="color:#eceae7;font-size:13px;padding-left:12px">{dots}{extra}</div>'
        )

    return (
        COLOR,
        DIM,
        MEDIA,
        MODEL,
        MUTED,
        PLAIN,
        READERS,
        RED,
        REPL,
        SHORT,
        TEXT,
        TRAIT,
        alt,
        house,
        json,
        key_line,
        mo,
        np,
        pd,
    )


@app.cell
def _(MEDIA, READERS, REPL, json, mo, np, pd):
    mo.stop(
        not (REPL / "results.json").exists(),
        mo.md("No measurement yet: run `uv run --group figures python scripts/e78_five_eyes.py`."),
    )
    META = json.loads((REPL / "results.json").read_text())
    Z = dict(np.load(REPL / "results.npz"))
    POSTS = json.loads((REPL / "posts.json").read_text())
    KEYS = [str(k) for k in Z["keys"]]

    def cover_url(k):
        return MEDIA + f"{k}/{POSTS[k]['cover']}" if POSTS[k]["cover"] else None

    DF = pd.DataFrame(
        {
            "i": range(len(KEYS)),
            "key": KEYS,
            "creator": [POSTS[k]["creator"] for k in KEYS],
            "caption": [POSTS[k]["caption"] for k in KEYS],
            "url": [POSTS[k]["url"] for k in KEYS],
            "image": [cover_url(k) for k in KEYS],
            "agree": Z["agree_eyes"],
        }
    )
    for _r in READERS:
        DF[f"x_{_r}"] = Z[f"map__{_r}"][:, 0]
        DF[f"y_{_r}"] = Z[f"map__{_r}"][:, 1]
    return DF, META, Z


@app.cell
def _(COLOR, META, MODEL, MUTED, PLAIN, READERS, SHORT, mo):
    _a = META["agree"]
    _sh = META["share"]
    _traits = list(META["traits"])
    _csd_leads = sum(max(READERS, key=lambda r: _sh[r]["alike"][t]) == "csd" for t in _traits)
    _text_last = sum(min(READERS, key=lambda r: _sh[r]["alike"][t]) == "text" for t in _traits)
    _cards = "".join(
        f'<div style="border:1px solid #2e2e36;padding:14px 16px;background:#000">'
        f'<div style="color:{COLOR[r]};font-size:19px">{SHORT[r]}</div>'
        f'<div style="color:{MUTED};font-size:12px;letter-spacing:0.08em;margin:2px 0 8px">'
        f"{MODEL[r]}</div>"
        f'<div style="font-size:14px;line-height:1.45">{PLAIN[r]}</div></div>'
        for r in READERS
    )
    _check = META["hub_check"]
    _lists = _check.get("same_lists") or {}
    _checked = (
        "The nearest-post lists below were compared with the ones the hub serves to its field "
        "page: " + ", ".join(f"{k} {v:.2%}" for k, v in _lists.items()) + " of posts identical."
        if _check.get("asked") and _check.get("same_posts")
        else "The hub was not reachable when this was measured, so the nearest-post lists "
        "below were not compared with the ones its field page shows."
    )
    mo.vstack(
        [
            mo.md(f"""
    <div style="color:#f2b950;letter-spacing:0.18em;font-size:12px">SECTION 78 · MEASURED {META["drawn"]}</div>

    # Five readers, one pile of saved posts

    {META["posts"]:,} posts saved from TikTok and Instagram, by {META["makers"]:,} makers.
    Each post was handed to five models. A model reads a post and answers with a long list
    of numbers, a kind of address: posts it finds alike get addresses close together. No
    model is told what to look for, and each one learned to look in its own way, so the
    same pile gets sorted five different ways.

    **What came out.** Give two picture models the same post and ask each for its
    {META["among"]} closest: they share between {min(_a[a][b] for a in READERS[:4] for b in READERS[:4] if a != b):.0%}
    and {max(_a[a][b] for a in READERS[:4] for b in READERS[:4] if a != b):.0%} of the list.
    The mix shares the most with *what is shown* ({_a["radio"]["siglip2"]:.0%}) and
    *how it is built* ({_a["radio"]["dinov3"]:.0%}), as a model trained to copy others would. The words
    share the least with every picture model ({min(_a["text"][r] for r in READERS[:4]):.0%} to
    {max(_a["text"][r] for r in READERS[:4]):.0%}). Measured from the pixels, the style
    model's neighbors are the most alike on {_csd_leads} of {len(_traits)} traits, and the
    words' neighbors the least alike on {_text_last} of {len(_traits)}.
    """),
            mo.Html(
                '<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:14px;'
                f'color:#eceae7">{_cards}</div>'
            ),
            mo.md(f"<span style='color:{MUTED};font-size:13px'>{_checked}</span>"),
        ]
    )
    return


@app.cell
def _(COLOR, DF, META, MODEL, READERS, SHORT, alt, house, mo):
    _brush = alt.selection_interval(name="patch")
    _base = alt.Chart(DF)

    def _map(r):
        return (
            _base.mark_circle(size=13)
            .encode(
                x=alt.X(f"x_{r}:Q", axis=None, scale=alt.Scale(domain=[-0.02, 1.02])),
                y=alt.Y(f"y_{r}:Q", axis=None, scale=alt.Scale(domain=[-0.02, 1.02])),
                color=alt.condition(_brush, alt.value(COLOR[r]), alt.value("#24242a")),
                opacity=alt.condition(_brush, alt.value(0.8), alt.value(0.35)),
                tooltip=[
                    alt.Tooltip("image:N"),
                    alt.Tooltip("caption:N"),
                    alt.Tooltip("creator:N", title="maker"),
                ],
            )
            .add_params(_brush)
            .properties(
                width=292,
                height=292,
                title=alt.Title(SHORT[r], subtitle=MODEL[r], color=COLOR[r], fontSize=17),
            )
        )

    MAPS = mo.ui.altair_chart(
        house(alt.hconcat(*[_map(r) for r in READERS], spacing=14)),
        chart_selection=False,
        legend_selection=False,
    )
    mo.vstack(
        [
            mo.md(f"""
    ## The same posts, laid out five ways

    Each square is one reader's map of all {META["posts"]:,} posts: a dot is a post, and
    dots that sit together are posts that reader finds alike. The maps are flattened from
    {META["dims_per_space"]} numbers per post down to two, so only who is near whom means
    anything; left, right, up and down mean nothing.

    **Drag a box around a clump in any map.** The same posts light up in the other four.
    If they stay together, those readers agree the posts belong together; if they scatter,
    that clump exists only for the reader you drew on. Hover a dot for its frame.
    """),
            MAPS,
        ]
    )
    return (MAPS,)


@app.cell
def _(DF, MAPS, MUTED, mo, pd):
    _v = MAPS.value
    PATCH = _v if isinstance(_v, pd.DataFrame) and 0 < len(_v) < len(DF) else None

    def card(r, extra=""):
        img = f'<img src="{r.image}" loading="lazy">' if r.image else '<div class="noimg"></div>'
        return (
            f'<a class="e78-card" href="{r.url}" target="_blank" rel="noopener">{img}{extra}'
            f'<span class="who">{r.creator}</span></a>'
        )

    STYLE = mo.Html(
        """<style>
        .e78-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:12px}
        .e78-row{display:grid;grid-template-columns:170px repeat(8,1fr);gap:10px;align-items:start;margin-bottom:14px}
        .e78-card{display:flex;flex-direction:column;gap:4px;text-decoration:none;color:#9a968f;font-size:11px;min-width:0}
        .e78-card img,.e78-card .noimg{width:100%;aspect-ratio:9/16;object-fit:cover;border:1px solid #2e2e36;background:#000}
        .e78-card .who{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
        .e78-card .also{display:flex;gap:4px;height:8px}
        .e78-card .also i{width:8px;height:8px;border-radius:50%;background:#1c1c22}
        .e78-name{font-size:17px;line-height:1.25}
        .e78-name small{display:block;color:#9a968f;font-size:12px;margin-top:4px}
        </style>"""
    )
    if PATCH is None:
        _out = mo.md(
            f"<span style='color:{MUTED}'>No box drawn yet. The posts inside your box will be "
            "laid out here.</span>"
        )
    else:
        _take = PATCH.sample(min(len(PATCH), 30), random_state=0)
        _out = mo.vstack(
            [
                mo.md(
                    f"#### {len(PATCH)} posts in the box"
                    + (f", {len(_take)} of them drawn at random" if len(_take) < len(PATCH) else "")
                ),
                mo.Html(
                    '<div class="e78-grid">'
                    + "".join(card(r) for r in _take.itertuples())
                    + "</div>"
                ),
            ]
        )
    mo.vstack([STYLE, _out])
    return PATCH, card


@app.cell
def _(mo):
    pick_from = mo.ui.dropdown(
        options=[
            "any post",
            "a post the picture readers disagree on",
            "a post the picture readers agree on",
            "a post from the box I drew",
        ],
        value="a post the picture readers disagree on",
        label="show me",
    )
    another = mo.ui.button(value=0, on_click=lambda v: v + 1, label="another post")
    mo.md(f"""
    ## One post, and who each reader seats next to it

    Pick a post. Each row is one reader's eight closest posts to it, closest first.
    The five small dots under a frame say which readers also have that post among their
    {20} closest: a frame with one dot lit was found by that reader alone.

    {mo.hstack([pick_from, another], justify="start", gap=2)}
    """)
    return another, pick_from


@app.cell
def _(COLOR, DF, META, MUTED, PATCH, READERS, SHORT, Z, another, card, mo, np, pick_from):
    _rng = np.random.default_rng(another.value)
    _agree = DF["agree"].to_numpy()
    _order = np.argsort(_agree)
    _tenth = max(len(DF) // 10, 1)
    if pick_from.value == "a post the picture readers disagree on":
        _pool = _order[:_tenth]
    elif pick_from.value == "a post the picture readers agree on":
        _pool = _order[-_tenth:]
    elif pick_from.value == "a post from the box I drew" and PATCH is not None:
        _pool = PATCH["i"].to_numpy()
    else:
        _pool = np.arange(len(DF))
    _i = int(_rng.choice(_pool))
    _me = DF.iloc[_i]
    _has = {r: set(Z[f"near__{r}"][_i].tolist()) for r in READERS}

    def _dots(j):
        return (
            '<span class="also">'
            + "".join(
                f'<i style="background:{COLOR[r]}"></i>' if j in _has[r] else "<i></i>"
                for r in READERS
            )
            + "</span>"
        )

    _rows = ""
    for _r in READERS:
        _near = Z[f"near__{_r}"][_i, :8].tolist()
        _alone = sum(all(j not in _has[o] for o in READERS if o != _r) for j in _near)
        _rows += (
            f'<div class="e78-row"><div class="e78-name" style="color:{COLOR[_r]}">{SHORT[_r]}'
            f"<small>{_alone} of 8 found by this reader alone</small></div>"
            + "".join(card(DF.iloc[j], _dots(j)) for j in _near)
            + "</div>"
        )
    _note = (
        "No box drawn above, so this is any post."
        if pick_from.value == "a post from the box I drew" and PATCH is None
        else ""
    )
    mo.hstack(
        [
            mo.Html(
                f'<div style="width:250px"><div class="e78-card" style="font-size:13px">'
                f'<img src="{_me.image}"><span style="color:#eceae7">{_me.creator}</span>'
                f"<span>{_me.caption}</span>"
                f'<a href="{_me.url}" target="_blank" rel="noopener" style="color:#f2b950">'
                f"open the post</a>"
                f'<span style="margin-top:8px">The picture readers share '
                f"{_me.agree:.0%} of their {META['among']} closest for this post"
                f" (typical: {float(np.median(_agree)):.0%}).</span>"
                f'<span style="color:{MUTED}">{_note}</span></div></div>'
            ),
            mo.Html(f'<div style="flex:1;min-width:0">{_rows}</div>'),
        ],
        align="start",
        gap=2,
        widths=[0, 1],
    )
    return


@app.cell
def _(META, MODEL, READERS, SHORT, alt, house, mo, pd):
    _lab = {r: f"{SHORT[r]} ({MODEL[r]})" for r in READERS}
    _rows = [
        {"a": _lab[a], "b": _lab[b], "share": META["agree"][a][b]}
        for a in READERS
        for b in READERS
        if a != b
    ]
    _df = pd.DataFrame(_rows)
    _order = [_lab[r] for r in READERS]
    _cells = (
        alt.Chart(_df)
        .mark_rect(stroke="#08080a", strokeWidth=3)
        .encode(
            x=alt.X(
                "b:N",
                sort=_order,
                title=None,
                axis=alt.Axis(labelAngle=0, orient="top", labelLimit=300),
            ),
            y=alt.Y("a:N", sort=_order, title=None, axis=alt.Axis(labelLimit=300)),
            color=alt.Color(
                "share:Q",
                scale=alt.Scale(scheme="magma", domain=[0, 0.6]),
                legend=alt.Legend(
                    title=f"share of the {META['among']} closest posts two readers have in common",
                    format=".0%",
                    orient="bottom",
                    direction="horizontal",
                    titleLimit=520,
                ),
            ),
            tooltip=["a:N", "b:N", alt.Tooltip("share:Q", format=".1%")],
        )
    )
    _text = (
        alt.Chart(_df)
        .mark_text(fontSize=20)
        .encode(
            x=alt.X("b:N", sort=_order),
            y=alt.Y("a:N", sort=_order),
            text=alt.Text("share:Q", format=".0%"),
            color=alt.condition(alt.datum.share > 0.38, alt.value("#08080a"), alt.value("#eceae7")),
        )
    )
    mo.vstack(
        [
            mo.md(f"""
    ## How often two readers pick the same neighbors

    For every post, take each reader's {META["among"]} closest posts and count how many two
    readers have in common, then average over all {META["posts"]:,} posts. Two readers
    choosing at random would share {META["agree_chance"]:.1%}. Bright is more agreement.
    """),
            house(
                alt.layer(_cells, _text).properties(
                    width=900,
                    height=420,
                    title=alt.Title(
                        "Every pair of readers",
                        subtitle=f"Chance is {META['agree_chance']:.1%}; the square of a reader "
                        "with itself is left empty.",
                    ),
                )
            ),
        ]
    )
    return


@app.cell
def _(COLOR, DIM, META, MODEL, MUTED, READERS, RED, SHORT, TRAIT, Z, alt, house, key_line, mo, pd):
    _traits = list(META["traits"])
    _order = [TRAIT[t] for t in TRAIT]
    _null = [
        {"trait": TRAIT[t], "alike": float(v)}
        for j, t in enumerate(_traits)
        for v in Z["null_alike"][:, j]
    ]
    _dots = [
        {
            "trait": TRAIT[t],
            "reader": SHORT[r],
            "model": MODEL[r],
            "alike": META["share"][r]["alike"][t],
        }
        for t in _traits
        for r in READERS
    ]
    _scale = alt.Scale(domain=[SHORT[r] for r in READERS], range=[COLOR[r] for r in READERS])
    _y = alt.Y("trait:N", sort=_order, title=None)
    _x = alt.X(
        "alike:Q",
        title="how much more alike a post's 10 closest are than 10 random posts (0 = no more alike)",
        axis=alt.Axis(format=".0%"),
    )
    _ticks = (
        alt.Chart(pd.DataFrame(_null))
        .mark_tick(color=DIM, opacity=0.5, thickness=1, size=22)
        .encode(x=_x, y=_y)
    )
    _zero = (
        alt.Chart(pd.DataFrame({"x": [0.0]}))
        .mark_rule(color=RED, strokeDash=[4, 4])
        .encode(x="x:Q")
    )
    _pts = (
        alt.Chart(pd.DataFrame(_dots))
        .mark_point(filled=True, size=190, opacity=1, stroke="#08080a", strokeWidth=2)
        .encode(
            x=_x,
            y=_y,
            color=alt.Color("reader:N", scale=_scale, legend=None),
            tooltip=["trait:N", "reader:N", "model:N", alt.Tooltip("alike:Q", format=".1%")],
        )
    )
    _mk = pd.DataFrame(
        [
            {
                "reader": SHORT[r],
                "model": MODEL[r],
                "share": META["share"][r]["maker"],
                "row": "same maker",
            }
            for r in READERS
        ]
    )
    _mk_null = pd.DataFrame({"share": [float(v) for v in Z["null_maker"]], "row": "same maker"})
    _mx = alt.X(
        "share:Q",
        title="share of a post's 10 closest that come from the same maker",
        axis=alt.Axis(format=".0%", values=[0, 0.02, 0.04, 0.06, 0.08]),
        scale=alt.Scale(domain=[0, 0.08]),
    )
    _maker = alt.layer(
        alt.Chart(_mk_null)
        .mark_tick(color=DIM, opacity=0.5, thickness=1, size=22)
        .encode(x=_mx, y=alt.Y("row:N", title=None)),
        alt.Chart(_mk)
        .mark_point(filled=True, size=190, opacity=1, stroke="#08080a", strokeWidth=2)
        .encode(
            x=_mx,
            y=alt.Y("row:N", title=None),
            color=alt.Color("reader:N", scale=_scale, legend=None),
            tooltip=["reader:N", "model:N", alt.Tooltip("share:Q", format=".1%")],
        ),
    ).properties(width="container", height=70)
    _lead = {t: max(READERS, key=lambda r: META["share"][r]["alike"][t]) for t in _traits}
    _mk_lead = max(READERS, key=lambda r: META["share"][r]["maker"])
    mo.vstack(
        [
            mo.md(f"""
    ## Do the names fit? What each reader's neighbors have in common

    "The style" and "what is shown" are names given to these models, not something they
    report. Here is a check that does not ask any model: seven plain measurements taken
    straight from each post's pixels (how bright, how colorful, how much it moves), and
    who made the post. If a reader really goes by style, the posts it seats together
    should be the most alike in brightness and color.

    The style model's neighbors are the most alike on
    **{", ".join(TRAIT[t] for t in _traits if _lead[t] == "csd") or "none"}**.
    {"The mix leads on " + ", ".join(TRAIT[t] for t in _traits if _lead[t] == "radio") + "." if any(v == "radio" for v in _lead.values()) else ""}
    The words come last on every row where they could have come first: a model that never
    sees the frames seats posts together that do not look alike. Posts by the same maker
    are found most often by *{SHORT[_mk_lead]}* ({META["share"][_mk_lead]["maker"]:.1%} of
    the 10 closest; chance is {META["maker_chance"]:.2%}), not by the style model.
    """),
            house(
                alt.layer(_ticks, _zero, _pts).properties(
                    width="container",
                    height=420,
                    title=alt.Title(
                        "Seven traits measured from the pixels",
                        subtitle=[
                            f"Grey ticks: {META['draws']} draws of 10 random posts in place of the "
                            "10 closest. Red line: no more alike than random.",
                            "Further right: the reader's neighbors look more alike on that trait.",
                        ],
                    ),
                )
            ),
            house(_maker),
            key_line(
                f'<span style="white-space:nowrap"><span style="color:{MUTED}">|</span> '
                "random posts in place of the closest</span>"
            ),
        ]
    )
    return


@app.cell
def _(META, mo):
    mo.md(f"""
    ## How it was measured

    - The posts are the {META["posts"]:,} saved posts that have all five readings. A video is
      read frame by frame and its frames are averaged; a slideshow, slide by slide.
    - Every reader's answer is cut to the same {META["dims_per_space"]} standardized axes, the
      same vectors the words page learns from.
    - "Closest" is the angle between two posts' answers. Agreement uses each post's
      {META["among"]} closest; makers and traits use its {META["k"]} closest.
    - The grey ticks are {META["draws"]} draws in which every post's closest are replaced by
      random posts.
    - The maps are UMAP layouts, one per reader. They are pictures of the neighborhoods,
      not measurements: every number on this page comes from the full answers.
    - One thing this does not settle: the pixel traits are simple, so "style" here means
      brightness, color and detail, not composition or taste.

    Write-up: `docs/assets/78-five-eyes/README.md`.
    """)
    return


if __name__ == "__main__":
    app.run()
