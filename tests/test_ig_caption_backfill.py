"""Instagram caption capture and the backfill of rows discovery missed (#182).

The invariant these defend: a row is repaired on missing content, never on the
`hydrated_at` stamp, because the old refuse-to-fetch branch stamped 459 rows it
never actually fetched.
"""

import importlib.util
import sys
from pathlib import Path

from ytk import hydrate, reels

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


backfill = _load("backfill_ig_captions")


def _row(code: str, **kw):
    return reels.ReelItem(url=f"https://www.instagram.com/reel/{code}/", source="instagram", **kw)


# --- selection ---------------------------------------------------------------


def test_stamped_but_empty_row_is_still_a_candidate():
    """The old branch stamped without fetching; the stamp must not mean 'done'."""
    assert backfill.needs_caption(_row("a", hydrated_at="2026-08-01"))


def test_row_with_content_is_not_a_candidate():
    assert not backfill.needs_caption(_row("a", title="Has a title"))
    assert not backfill.needs_caption(_row("a", text="Has body text"))


def test_non_instagram_rows_are_never_candidates():
    tiktok = reels.ReelItem(url="https://www.tiktok.com/@u/video/1", source="tiktok")
    web = reels.ReelItem(url="https://example.com/post", source="web")
    assert not backfill.needs_caption(tiktok)
    assert not backfill.needs_caption(web)


def test_select_is_newest_first_and_limited():
    state = reels.ReelsState(pending=[_row(str(i)) for i in range(5)])
    got = backfill.select(state, limit=2)
    assert [i.url for i in got] == [
        "https://www.instagram.com/reel/4/",
        "https://www.instagram.com/reel/3/",
    ]


# --- capture, end to end through hydrate -------------------------------------


def test_real_shape_row_before_and_after_capture(monkeypatch):
    """A row as DM discovery actually left it, then as media_info repairs it."""
    item = _row("Cxy12", author="somehandle", hydrated_at="2026-08-01")
    assert (item.title, item.text) == (None, None)

    monkeypatch.setenv("INSTAGRAM_SESSIONID", "cookie")
    monkeypatch.setattr(
        hydrate,
        "default_fetch_instagram",
        lambda url: {
            "caption": "Resawing on a bandsaw\n\nDrift is the fence's fault. #woodworking",
            "author": "somehandle",
            "preview_url": "https://scontent.cdninstagram.com/fresh.jpg",
        },
    )
    hydrate.hydrate_item(item)

    assert item.title == "Resawing on a bandsaw"
    assert item.text.startswith("Resawing on a bandsaw")
    assert item.author == "somehandle"
    assert item.hydrate_error is None
    assert not backfill.needs_caption(item)


def test_post_without_caption_keeps_the_honest_neutral_state(monkeypatch):
    item = _row("Cxy12")
    monkeypatch.setenv("INSTAGRAM_SESSIONID", "cookie")
    monkeypatch.setattr(
        hydrate, "default_fetch_instagram", lambda url: {"caption": None, "author": "h"}
    )
    hydrate.hydrate_item(item)
    assert item.title is None
    assert item.text is None
    assert item.author == "h"


# --- merging back into a queue another process also writes -------------------


def test_merge_applies_to_live_rows_still_missing_content(tmp_path):
    path = tmp_path / "state.json"
    reels.save_state(reels.ReelsState(pending=[_row("a"), _row("b")]), path)

    captured = {
        "https://www.instagram.com/reel/a/": _row(
            "a", title="Captured", text="Captured body", hydrated_at="2026-08-12"
        )
    }
    assert backfill.merge_into_live(captured, path) == 1

    live = reels.load_state(path)
    by_url = {i.url: i for i in live.pending}
    assert by_url["https://www.instagram.com/reel/a/"].title == "Captured"
    assert by_url["https://www.instagram.com/reel/b/"].title is None


def test_merge_does_not_clobber_a_concurrent_writer(tmp_path):
    """The hub may have filled the row while the sweep was fetching."""
    path = tmp_path / "state.json"
    reels.save_state(reels.ReelsState(pending=[_row("a", title="Hub got there first")]), path)

    captured = {"https://www.instagram.com/reel/a/": _row("a", title="Stale capture")}
    assert backfill.merge_into_live(captured, path) == 0
    assert reels.load_state(path).pending[0].title == "Hub got there first"


def test_merge_preserves_rows_it_did_not_capture(tmp_path):
    path = tmp_path / "state.json"
    other = reels.ReelItem(url="https://example.com/keep", source="web", title="Keep")
    reels.save_state(reels.ReelsState(pending=[_row("a"), other]), path)

    backfill.merge_into_live({"https://www.instagram.com/reel/a/": _row("a", title="New")}, path)

    live = reels.load_state(path)
    assert len(live.pending) == 2
    assert live.pending[1].title == "Keep"


# --- the adapter-fixed-after-queueing repair path ----------------------------


def test_pinterest_row_queued_before_its_adapter_was_fixed_is_repairable():
    """Pinterest rows predate the title fix; the web branch must reach them."""
    item = reels.ReelItem(url="https://www.pinterest.com/pin/123/", source="pinterest")
    assert hydrate.fetch_plan(item.url) == "net"

    html = '<html><head><meta property="og:title" content="A pin title"></head></html>'
    hydrate.hydrate_item(item, fetch_json=lambda u: {}, fetch_html=lambda u: html)
    assert item.title == "A pin title"
