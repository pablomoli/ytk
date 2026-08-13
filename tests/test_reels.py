"""Tests for ytk.reels — Instagram DM self-thread link discovery."""

from types import SimpleNamespace

import pytest

from ytk import reels
from ytk.reels import (
    ReelItem,
    ReelsState,
    extract_links,
    fetch_new_links,
    find_self_thread,
    load_state,
    save_state,
)


def _clip(msg_id: str, code: str, **payload):
    return SimpleNamespace(id=msg_id, item_type="clip", clip=SimpleNamespace(code=code, **payload))


def _media_share(msg_id: str, code: str, **payload):
    return SimpleNamespace(
        id=msg_id, item_type="media_share", media_share=SimpleNamespace(code=code, **payload)
    )


def _text(msg_id: str, text: str):
    return SimpleNamespace(id=msg_id, item_type="text", text=text)


# --- extract_links -----------------------------------------------------------


def test_extract_clip_becomes_reel_url():
    assert extract_links([_clip("1", "AbC-12_x")]) == ["https://www.instagram.com/reel/AbC-12_x/"]


def test_extract_media_share_becomes_post_url():
    assert extract_links([_media_share("1", "XyZ99")]) == ["https://www.instagram.com/p/XyZ99/"]


def test_extract_bare_links_from_text():
    msg = _text(
        "1",
        "look at these https://www.instagram.com/reel/aaa/ and "
        "https://www.instagram.com/p/bbb/?igsh=tracking",
    )
    assert extract_links([msg]) == [
        "https://www.instagram.com/reel/aaa/",
        "https://www.instagram.com/p/bbb/",
    ]


def test_extract_ignores_plain_text_and_unknown_types():
    msgs = [
        _text("1", "note to self: buy milk"),
        SimpleNamespace(id="2", item_type="voice_media"),
    ]
    assert extract_links(msgs) == []


def test_extract_ignores_clip_with_missing_payload():
    msg = SimpleNamespace(id="1", item_type="clip", clip=None)
    assert extract_links([msg]) == []


def test_extract_dedupes_preserving_order():
    msgs = [
        _clip("1", "aaa"),
        _clip("2", "bbb"),
        _text("3", "https://www.instagram.com/reel/aaa/"),
    ]
    assert extract_links(msgs) == [
        "https://www.instagram.com/reel/aaa/",
        "https://www.instagram.com/reel/bbb/",
    ]


# --- caption_fields ----------------------------------------------------------


@pytest.mark.parametrize("caption", [None, "", "   ", "\n\n"])
def test_caption_fields_empty_stays_neutral(caption):
    assert reels.caption_fields(caption) == {"title": None, "text": None}


def test_caption_fields_single_line_is_title_and_text():
    got = reels.caption_fields("A pasta machine made from bicycle parts")
    assert got["title"] == "A pasta machine made from bicycle parts"
    assert got["text"] == "A pasta machine made from bicycle parts"


def test_caption_fields_title_is_first_line_text_is_whole():
    caption = "Sourdough, day 3\n\nFed it twice. The starter finally doubled."
    got = reels.caption_fields(caption)
    assert got["title"] == "Sourdough, day 3"
    assert got["text"] == caption.strip()


def test_caption_fields_long_title_truncates_on_word_boundary():
    caption = " ".join(["alpha"] * 60)
    got = reels.caption_fields(caption)
    assert len(got["title"]) <= reels.MAX_TITLE_CHARS + 1
    assert got["title"].endswith("…")
    assert "alph…" not in got["title"]  # never cuts mid-word
    assert got["text"] == caption


def test_caption_fields_hashtag_only_caption_keeps_text_but_no_title():
    got = reels.caption_fields("#pottery #wheelthrowing\n#glaze")
    assert got["title"] is None
    assert got["text"] == "#pottery #wheelthrowing\n#glaze"


def test_caption_fields_strips_trailing_hashtags_from_title():
    got = reels.caption_fields("Trimming a foot ring #pottery #ceramics")
    assert got["title"] == "Trimming a foot ring"


def test_caption_fields_skips_leading_hashtag_line_for_title():
    got = reels.caption_fields("#ad\nHow I actually sharpen a chisel")
    assert got["title"] == "How I actually sharpen a chisel"


# --- discovery-time caption capture -----------------------------------------


def test_extract_clip_captures_caption():
    msg = _clip("1", "aaa", caption_text="Bending plywood with a steam box")
    (item,) = reels.extract_items([msg])
    assert item.title == "Bending plywood with a steam box"
    assert item.text == "Bending plywood with a steam box"


def test_extract_media_share_captures_caption():
    msg = _media_share("1", "bbb", caption_text="Three ways to sharpen a plane iron")
    (item,) = reels.extract_items([msg])
    assert item.title == "Three ways to sharpen a plane iron"


def test_extract_caption_never_becomes_the_author():
    msg = _clip(
        "1",
        "aaa",
        caption_text="A caption",
        user=SimpleNamespace(username="somehandle"),
    )
    (item,) = reels.extract_items([msg])
    assert item.author == "somehandle"
    assert item.title == "A caption"


def test_extract_without_caption_stays_neutral():
    (item,) = reels.extract_items([_clip("1", "aaa")])
    assert item.title is None
    assert item.text is None


# --- find_self_thread --------------------------------------------------------


class FakeClient:
    def __init__(self, threads, messages_by_thread=None, user_id="42"):
        self.user_id = user_id
        self._threads = threads
        self._messages = messages_by_thread or {}

    def direct_threads(self, amount=0):
        return self._threads

    def direct_messages(self, thread_id, amount=0):
        return self._messages[thread_id]


def _thread(thread_id: str, user_pks: list[str]):
    return SimpleNamespace(id=thread_id, users=[SimpleNamespace(pk=pk) for pk in user_pks])


def test_find_self_thread_empty_users():
    client = FakeClient([_thread("t1", ["7"]), _thread("t2", [])])
    assert find_self_thread(client).id == "t2"


def test_find_self_thread_only_me():
    client = FakeClient([_thread("t1", ["7", "8"]), _thread("t2", ["42"])])
    assert find_self_thread(client).id == "t2"


def test_find_self_thread_missing_raises():
    client = FakeClient([_thread("t1", ["7"])])
    with pytest.raises(ValueError, match="self"):
        find_self_thread(client)


# --- fetch_new_links (cursor) ------------------------------------------------


def _client_with_thread(messages):
    """Client whose self-thread 'ts' holds messages, newest first (API order)."""
    return FakeClient([_thread("ts", [])], {"ts": messages})


def test_first_run_drains_backlog_oldest_first():
    # API returns newest first: msg 3, 2, 1
    msgs = [_clip("3", "ccc"), _clip("2", "bbb"), _clip("1", "aaa")]
    links, state = fetch_new_links(_client_with_thread(msgs), ReelsState())
    assert links == [
        "https://www.instagram.com/reel/aaa/",
        "https://www.instagram.com/reel/bbb/",
        "https://www.instagram.com/reel/ccc/",
    ]
    assert state.last_seen_message_id == "3"
    assert state.thread_id == "ts"


def test_cursor_skips_already_seen_messages():
    msgs = [_clip("3", "ccc"), _clip("2", "bbb"), _clip("1", "aaa")]
    links, state = fetch_new_links(
        _client_with_thread(msgs), ReelsState(thread_id="ts", last_seen_message_id="2")
    )
    assert links == ["https://www.instagram.com/reel/ccc/"]
    assert state.last_seen_message_id == "3"


def test_cursor_at_newest_yields_nothing():
    msgs = [_clip("3", "ccc"), _clip("2", "bbb")]
    links, state = fetch_new_links(
        _client_with_thread(msgs), ReelsState(thread_id="ts", last_seen_message_id="3")
    )
    assert links == []
    assert state.last_seen_message_id == "3"


# --- cached thread id (skip thread-list discovery) ----------------------------


class NoDiscoveryClient(FakeClient):
    """Client whose thread listing must never be hit — the expensive call."""

    def direct_threads(self, amount=0):
        raise AssertionError("direct_threads must not be called when thread_id is cached")


def test_cached_thread_id_skips_thread_discovery():
    msgs = [_clip("3", "ccc"), _clip("2", "bbb")]
    client = NoDiscoveryClient([], {"ts": msgs})
    links, state = fetch_new_links(client, ReelsState(thread_id="ts", last_seen_message_id="2"))
    assert links == ["https://www.instagram.com/reel/ccc/"]
    assert state.thread_id == "ts"
    assert state.last_seen_message_id == "3"


def test_stale_cached_thread_id_falls_back_to_discovery():
    class StaleThenGoodClient(FakeClient):
        def direct_messages(self, thread_id, amount=0):
            if thread_id == "gone":
                raise RuntimeError("thread not found")
            return super().direct_messages(thread_id, amount)

    msgs = [_clip("1", "aaa")]
    client = StaleThenGoodClient([_thread("ts", [])], {"ts": msgs})
    links, state = fetch_new_links(client, ReelsState(thread_id="gone"))
    assert links == ["https://www.instagram.com/reel/aaa/"]
    assert state.thread_id == "ts"
    assert state.last_seen_message_id == "1"


# --- state persistence -------------------------------------------------------


def test_state_round_trip(tmp_path):
    path = tmp_path / "reels_state.json"
    save_state(ReelsState(thread_id="ts", last_seen_message_id="99"), path)
    state = load_state(path)
    assert state.thread_id == "ts"
    assert state.last_seen_message_id == "99"


def test_load_state_missing_file_returns_empty(tmp_path):
    state = load_state(tmp_path / "nope.json")
    assert state.thread_id is None
    assert state.last_seen_message_id is None


def test_load_state_empty_file_does_not_crash(tmp_path):
    path = tmp_path / "reels_state.json"
    path.write_text("", encoding="utf-8")  # 0-byte, as a killed-mid-write leaves it
    assert load_state(path).pending == []


def test_load_state_corrupt_falls_back_to_backup(tmp_path):
    path = tmp_path / "reels_state.json"
    # a good save leaves a .bak on the next save
    save_state(ReelsState(pending=[ReelItem(url="u1", source="web")]), path)
    save_state(ReelsState(pending=[ReelItem(url="u2", source="web")]), path)
    # now corrupt the primary; loader should recover the prior good state
    path.write_text("{ this is not json", encoding="utf-8")
    assert [i.url for i in load_state(path).pending] == ["u1"]


def test_save_state_is_atomic_and_backs_up(tmp_path):
    path = tmp_path / "reels_state.json"
    save_state(ReelsState(thread_id="v1"), path)
    save_state(ReelsState(thread_id="v2"), path)
    assert load_state(path).thread_id == "v2"
    assert path.with_suffix(".json.bak").exists()
    assert not path.with_suffix(".json.tmp").exists()  # temp cleaned up by rename


# --- get_client (session persistence contract) --------------------------------


class FakeInstagrapiClient:
    def __init__(self):
        self.calls = []

    def load_settings(self, path):
        self.calls.append(("load_settings", str(path)))

    def login_by_sessionid(self, sessionid):
        self.calls.append(("login_by_sessionid", sessionid))

    def dump_settings(self, path):
        self.calls.append(("dump_settings", str(path)))


def _patch_instagrapi(monkeypatch, fake):
    import sys
    import types

    mod = types.ModuleType("instagrapi")
    mod.Client = lambda: fake
    monkeypatch.setitem(sys.modules, "instagrapi", mod)


@pytest.mark.real_instagram_client
def test_get_client_fresh_login_dumps_settings(monkeypatch, tmp_path):
    from ytk.reels import get_client

    fake = FakeInstagrapiClient()
    _patch_instagrapi(monkeypatch, fake)
    settings = tmp_path / "instagram_session.json"

    client = get_client("sess-123", settings_path=settings)

    assert client is fake
    assert fake.calls == [
        ("login_by_sessionid", "sess-123"),
        ("dump_settings", str(settings)),
    ]


@pytest.mark.real_instagram_client
def test_get_client_reuses_persisted_device(monkeypatch, tmp_path):
    from ytk.reels import get_client

    fake = FakeInstagrapiClient()
    _patch_instagrapi(monkeypatch, fake)
    settings = tmp_path / "instagram_session.json"
    settings.write_text("{}", encoding="utf-8")

    get_client("sess-123", settings_path=settings)

    assert fake.calls == [
        ("load_settings", str(settings)),
        ("login_by_sessionid", "sess-123"),
        ("dump_settings", str(settings)),
    ]


@pytest.mark.real_instagram_client
def test_get_client_requires_sessionid(tmp_path):
    from ytk.reels import get_client

    with pytest.raises(ValueError, match="INSTAGRAM_SESSIONID"):
        get_client("", settings_path=tmp_path / "s.json")


# --- find_peer_thread (two-account capture thread) -----------------------------


def _thread_named(thread_id: str, users: list[tuple[str, str]]):
    return SimpleNamespace(
        id=thread_id,
        users=[SimpleNamespace(pk=pk, username=name) for pk, name in users],
    )


def test_find_peer_thread_matches_username():
    from ytk.reels import find_peer_thread

    client = FakeClient(
        [
            _thread_named("t1", [("7", "somefriend")]),
            _thread_named("t2", [("8", "integratederivate")]),
        ]
    )
    assert find_peer_thread(client, "integratederivate").id == "t2"


def test_find_peer_thread_is_case_insensitive():
    from ytk.reels import find_peer_thread

    client = FakeClient([_thread_named("t2", [("8", "IntegrateDerivate")])])
    assert find_peer_thread(client, "integratederivate").id == "t2"


def test_find_peer_thread_ignores_group_threads():
    from ytk.reels import find_peer_thread

    client = FakeClient(
        [
            _thread_named("g1", [("8", "integratederivate"), ("9", "other")]),
            _thread_named("t2", [("8", "integratederivate")]),
        ]
    )
    assert find_peer_thread(client, "integratederivate").id == "t2"


def test_find_peer_thread_missing_raises():
    from ytk.reels import find_peer_thread

    client = FakeClient([_thread_named("t1", [("7", "somefriend")])])
    with pytest.raises(ValueError, match="integratederivate"):
        find_peer_thread(client, "integratederivate")


def test_fetch_new_links_uses_peer_thread_when_given():
    msgs = [_clip("2", "bbb"), _clip("1", "aaa")]
    client = FakeClient(
        [_thread_named("tp", [("8", "integratederivate")]), _thread("ts", [])],
        {"tp": msgs, "ts": []},
    )
    links, state = fetch_new_links(client, ReelsState(), peer="integratederivate")
    assert links == [
        "https://www.instagram.com/reel/aaa/",
        "https://www.instagram.com/reel/bbb/",
    ]
    assert state.thread_id == "tp"


# --- xma message shapes (current Instagram share format) -----------------------


def _xma(msg_id: str, item_type: str, **fields):
    return SimpleNamespace(id=msg_id, item_type=item_type, xma_share=SimpleNamespace(**fields))


def test_extract_xma_clip_video_url():
    msg = _xma(
        "1",
        "xma_clip",
        video_url="https://www.instagram.com/reel/DZr18tXD01B/?id=39214_735&is_sponsored=false",
        target_url=None,
    )
    assert extract_links([msg]) == ["https://www.instagram.com/reel/DZr18tXD01B/"]


def test_extract_xma_media_share_target_url():
    msg = _xma(
        "1",
        "xma_media_share",
        video_url=None,
        target_url="https://www.instagram.com/p/Cpost123/?igsh=xyz",
    )
    assert extract_links([msg]) == ["https://www.instagram.com/p/Cpost123/"]


def test_extract_xma_without_payload_ignored():
    msg = SimpleNamespace(id="1", item_type="xma_clip", xma_share=None)
    assert extract_links([msg]) == []


@pytest.mark.real_instagram_client
def test_get_client_is_cached_per_session(monkeypatch, tmp_path):
    from ytk.reels import get_client

    fake = FakeInstagrapiClient()
    _patch_instagrapi(monkeypatch, fake)
    settings = tmp_path / "instagram_session.json"

    first = get_client("sess-123", settings_path=settings)
    second = get_client("sess-123", settings_path=settings)

    assert first is second
    # exactly one login, not one per call
    assert [c for c in fake.calls if c[0] == "login_by_sessionid"] == [
        ("login_by_sessionid", "sess-123")
    ]


# --- pending queue + selection -------------------------------------------------


def test_state_pending_round_trip(tmp_path):
    path = tmp_path / "reels_state.json"
    save_state(
        ReelsState(thread_id="ts", last_seen_message_id="9", pending=["u1", "u2"]),
        path,
    )
    assert [i.url for i in load_state(path).pending] == ["u1", "u2"]


def test_load_state_legacy_file_defaults_pending(tmp_path):
    path = tmp_path / "reels_state.json"
    path.write_text('{"thread_id": "ts", "last_seen_message_id": "9"}')
    assert load_state(path).pending == []


def test_refresh_appends_new_links_to_pending_and_advances_cursor():
    from ytk.reels import refresh

    msgs = [_clip("3", "ccc"), _clip("2", "bbb")]
    state = ReelsState(
        thread_id="ts",
        last_seen_message_id="2",
        pending=["https://www.instagram.com/reel/old1/"],
    )
    new_state = refresh(_client_with_thread(msgs), state)
    assert [i.url for i in new_state.pending] == [
        "https://www.instagram.com/reel/old1/",
        "https://www.instagram.com/reel/ccc/",
    ]
    assert new_state.last_seen_message_id == "3"


def test_refresh_dedupes_against_existing_pending():
    from ytk.reels import refresh

    msgs = [_clip("3", "ccc")]
    state = ReelsState(
        thread_id="ts",
        last_seen_message_id="1",
        pending=["https://www.instagram.com/reel/ccc/"],
    )
    new_state = refresh(_client_with_thread(msgs), state)
    assert [i.url for i in new_state.pending] == ["https://www.instagram.com/reel/ccc/"]


def test_parse_selection_forms():
    from ytk.reels import parse_selection

    assert parse_selection("all", 5) == [0, 1, 2, 3, 4]
    assert parse_selection("none", 5) == []
    assert parse_selection("", 5) == []
    assert parse_selection("1,3", 5) == [0, 2]
    assert parse_selection("2-4", 5) == [1, 2, 3]
    assert parse_selection("1, 3-4", 5) == [0, 2, 3]
    assert parse_selection("3,1,3", 5) == [0, 2]  # sorted, deduped


def test_parse_selection_rejects_out_of_range_and_garbage():
    from ytk.reels import parse_selection

    with pytest.raises(ValueError):
        parse_selection("6", 5)
    with pytest.raises(ValueError):
        parse_selection("0", 5)
    with pytest.raises(ValueError):
        parse_selection("banana", 5)


# --- rich pending items (metadata from the DM payload) --------------------------


def _xma_full(msg_id: str, code: str, author: str, preview: str, ts):

    return SimpleNamespace(
        id=msg_id,
        item_type="xma_clip",
        timestamp=ts,
        xma_share=SimpleNamespace(
            video_url=f"https://www.instagram.com/reel/{code}/?id=123",
            target_url=None,
            preview_url=preview,
            header_title_text=author,
        ),
    )


def test_extract_items_captures_xma_metadata():
    from datetime import datetime

    from ytk.reels import extract_items

    msg = _xma_full(
        "1",
        "DZr18tXD01B",
        "hancept_japan",
        "https://cdn.example/cover.jpg",
        datetime(2026, 7, 4, 16, 45),
    )
    items = extract_items([msg])
    assert len(items) == 1
    item = items[0]
    assert item.url == "https://www.instagram.com/reel/DZr18tXD01B/"
    assert item.author == "hancept_japan"
    assert item.preview_url == "https://cdn.example/cover.jpg"
    assert item.shared_at == "2026-07-04"


def test_extract_items_bare_text_has_url_only():
    from ytk.reels import extract_items

    msg = _text("1", "https://www.instagram.com/reel/aaa/")
    items = extract_items([msg])
    assert items[0].url == "https://www.instagram.com/reel/aaa/"
    assert items[0].author is None
    assert items[0].preview_url is None


def test_state_round_trip_with_items(tmp_path):
    from ytk.reels import ReelItem

    path = tmp_path / "reels_state.json"
    item = ReelItem(
        url="https://www.instagram.com/reel/aaa/",
        author="someone",
        shared_at="2026-07-04",
        preview_url="https://cdn.example/c.jpg",
    )
    save_state(ReelsState(thread_id="ts", pending=[item]), path)
    loaded = load_state(path)
    assert loaded.pending == [item]


def test_load_state_migrates_bare_url_strings(tmp_path):
    path = tmp_path / "reels_state.json"
    path.write_text(
        '{"thread_id": "ts", "last_seen_message_id": "9",'
        ' "pending": ["https://www.instagram.com/reel/aaa/"]}'
    )
    loaded = load_state(path)
    assert loaded.pending[0].url == "https://www.instagram.com/reel/aaa/"
    assert loaded.pending[0].author is None


def test_refresh_merges_items_by_url_keeping_metadata():
    from datetime import datetime

    from ytk.reels import ReelItem, refresh

    msgs = [
        _xma_full("3", "ccc", "author3", "https://cdn.example/3.jpg", datetime(2026, 7, 4)),
    ]
    old = ReelItem(url="https://www.instagram.com/reel/ccc/", author="known")
    state = ReelsState(thread_id="ts", last_seen_message_id="1", pending=[old])
    new_state = refresh(_client_with_thread(msgs), state)
    assert len(new_state.pending) == 1
    assert new_state.pending[0].author == "known"  # existing entry wins


def test_refresh_updates_preview_url_on_rediscovery():
    from ytk.reels import ReelItem, refresh

    msg = _clip("9", "aaa")
    msg.clip.thumbnail_url = "https://cdn.example/new.jpg"
    old = ReelItem(
        url="https://www.instagram.com/reel/aaa/",
        author="someone",
        title="Kept title",
        preview_url="https://instagram.ftpa1-1.fna.fbcdn.net/old.jpg",
    )
    state = ReelsState(thread_id="ts", last_seen_message_id="1", pending=[old])
    new_state = refresh(_client_with_thread([msg]), state)
    assert len(new_state.pending) == 1
    row = new_state.pending[0]
    assert row.preview_url == "https://cdn.example/new.jpg"
    assert row.author == "someone"
    assert row.title == "Kept title"


def test_gallery_html_shows_numbered_covers():
    from ytk.reels import ReelItem, gallery_html

    items = [
        ReelItem(
            url="https://www.instagram.com/reel/aaa/",
            author="hancept_japan",
            shared_at="2026-07-04",
            preview_url="https://cdn.example/cover.jpg",
        ),
        ReelItem(url="https://www.instagram.com/p/bbb/"),
    ]
    html = gallery_html(items)
    assert "https://cdn.example/cover.jpg" in html
    assert "hancept_japan" in html
    assert ">1<" in html and ">2<" in html  # picker numbers
    assert "https://www.instagram.com/p/bbb/" in html


# --- incremental paging (stop at the cursor, don't refetch the whole thread) ----


class CountingClient(FakeClient):
    def __init__(self, threads, messages_by_thread=None, user_id="42"):
        super().__init__(threads, messages_by_thread, user_id)
        self.requested_amounts = []

    def direct_messages(self, thread_id, amount=0):
        self.requested_amounts.append(amount)
        msgs = self._messages[thread_id]
        return list(msgs) if amount == 0 else list(msgs[:amount])


def test_cursor_hit_in_first_page_avoids_full_fetch():
    from ytk.reels import fetch_new_items

    # 100 messages newest-first; cursor is the 3rd newest
    msgs = [_clip(str(100 - i), f"c{100 - i}") for i in range(100)]
    client = CountingClient([_thread("ts", [])], {"ts": msgs})
    state = ReelsState(thread_id="ts", last_seen_message_id="98")

    items, new_state = fetch_new_items(client, state)

    assert [i.url for i in items] == [
        "https://www.instagram.com/reel/c99/",
        "https://www.instagram.com/reel/c100/",
    ]
    assert new_state.last_seen_message_id == "100"
    assert client.requested_amounts == [20]  # single small page, no full fetch


def test_cursor_deep_in_thread_grows_pages_until_found():
    from ytk.reels import fetch_new_items

    msgs = [_clip(str(100 - i), f"c{100 - i}") for i in range(100)]
    client = CountingClient([_thread("ts", [])], {"ts": msgs})
    state = ReelsState(thread_id="ts", last_seen_message_id="50")

    items, new_state = fetch_new_items(client, state)

    assert len(items) == 50
    assert all(a != 0 for a in client.requested_amounts)  # never the full-thread fetch


def test_first_run_still_fetches_everything():
    from ytk.reels import fetch_new_items

    msgs = [_clip("2", "bbb"), _clip("1", "aaa")]
    client = CountingClient([_thread("ts", [])], {"ts": msgs})

    items, _ = fetch_new_items(client, ReelsState())

    assert len(items) == 2
    assert client.requested_amounts == [0]


# --- gallery v2: newest-first, click-to-select ----------------------------------


def test_gallery_orders_newest_first_keeping_picker_numbers():
    from ytk.reels import ReelItem, gallery_html

    items = [
        ReelItem(url="https://www.instagram.com/reel/old/", shared_at="2025-04-01"),
        ReelItem(url="https://www.instagram.com/reel/new/", shared_at="2026-03-20"),
    ]
    html = gallery_html(items)
    # newest card renders first, but badges keep the pending-list numbering
    assert html.index('data-index="2"') < html.index('data-index="1"')


def test_gallery_cards_select_and_link_separately():
    from ytk.reels import ReelItem, gallery_html

    html = gallery_html([ReelItem(url="https://www.instagram.com/reel/aaa/")])
    assert 'data-index="1"' in html
    assert 'class="open"' in html  # explicit open-reel link per card
    assert "navigator.clipboard" in html  # copy-selection support
    assert 'id="selbar"' in html  # sticky selection bar


# --- source-agnostic queue (ingest hub) -----------------------------------------


def test_classify_url_sources():
    from ytk.reels import classify_url

    assert classify_url("https://www.instagram.com/reel/abc/") == "instagram"
    assert classify_url("https://www.instagram.com/p/abc/") == "instagram"
    assert classify_url("https://www.tiktok.com/@user/video/123") == "tiktok"
    assert classify_url("https://vm.tiktok.com/ZMabc/") == "tiktok"
    assert classify_url("https://www.youtube.com/watch?v=abc") == "youtube"
    assert classify_url("https://youtu.be/abc") == "youtube"
    assert classify_url("https://www.youtube.com/shorts/abc") == "youtube"
    assert classify_url("https://example.com/article") == "web"


def test_add_urls_appends_classified_items_with_dedupe():
    from ytk.reels import ReelItem, add_urls

    state = ReelsState(pending=[ReelItem(url="https://youtu.be/abc", source="youtube")])
    added = add_urls(
        state,
        [
            "https://youtu.be/abc",  # dup vs pending
            "https://www.tiktok.com/@u/video/1",
            "https://www.tiktok.com/@u/video/1",  # dup within input
            "https://example.com/post",
        ],
    )
    assert [i.url for i in added] == [
        "https://www.tiktok.com/@u/video/1",
        "https://example.com/post",
    ]
    assert [i.source for i in added] == ["tiktok", "web"]
    assert len(state.pending) == 3


def test_item_source_round_trip_and_legacy_classification(tmp_path):
    from ytk.reels import ReelItem

    path = tmp_path / "reels_state.json"
    save_state(
        ReelsState(
            pending=[
                ReelItem(url="https://youtu.be/abc", source="youtube"),
                "https://www.tiktok.com/@u/video/1",  # legacy bare string
            ]
        ),
        path,
    )
    loaded = load_state(path)
    assert loaded.pending[0].source == "youtube"
    assert loaded.pending[1].source == "tiktok"  # classified on migration


# --- new fields: title, attachments, hydration stamps ---------------------------


def test_as_item_parses_new_fields():
    item = reels._as_item(
        {
            "url": "https://example.com/a",
            "title": "A title",
            "attachments": [{"url": "https://example.com/i.jpg", "kind": "image"}],
            "hydrated_at": "2026-08-04",
            "hydrate_error": None,
        }
    )
    assert item.title == "A title"
    assert item.attachments == [{"url": "https://example.com/i.jpg", "kind": "image"}]
    assert item.hydrated_at == "2026-08-04"
    assert item.hydrate_error is None


def test_as_item_defaults_new_fields_for_legacy_rows():
    item = reels._as_item({"url": "https://example.com/a"})
    assert item.title is None
    assert item.attachments is None
    assert item.hydrated_at is None
    assert item.hydrate_error is None


def test_state_roundtrip_preserves_new_fields(tmp_path):
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/a", title="T"))
    path = tmp_path / "state.json"
    reels.save_state(state, path)
    loaded = reels.load_state(path)
    assert loaded.pending[0].title == "T"
