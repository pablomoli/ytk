"""Tests for the ingest-hub backend (ytk/ui/hub.py) — no network, no SDK."""

from __future__ import annotations

import threading
import time

import pytest

from ytk import hydrate, reels

_REAL_HYDRATE_ITEM = hydrate.hydrate_item

NOTE_TEMPLATE = """---
url: {url}
title: A note
tags:
  - existing
type: instagram
image_paths:
  - sources/instagram/cover.jpg
---

Body.
"""


@pytest.fixture
def hub(tmp_path, monkeypatch, stub_pullers):
    import ytk.ui.hub as hub_mod

    brain = tmp_path / "brain"
    (brain / "sources" / "instagram").mkdir(parents=True)
    (brain / "sources" / "instagram" / "cover.jpg").write_bytes(b"jpg")
    monkeypatch.setattr("ytk.vault._get_brain_path", lambda: brain)
    monkeypatch.setattr(hub_mod, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(hub_mod, "JOB_PATH", tmp_path / "ingest-job.json")
    monkeypatch.setattr(hub_mod, "PROFILE_RANK_PATH", tmp_path / "profile-rank.json")
    monkeypatch.setattr(hub_mod, "PACING_SECONDS", 0.0)
    monkeypatch.setattr(hub_mod, "REINDEX", lambda: 0)
    # library cards cache is module-global and keyed on pool size, which can
    # collide across tmp brains of equal size; never let it cross tests
    monkeypatch.setattr(hub_mod, "_LIB_CACHE", None)
    # reset job state between tests
    hub_mod._JOB.update(
        running=False,
        total=0,
        done=0,
        current=None,
        current_started=None,
        queued=[],
        failures=[],
        annotated=0,
        linked=[],
    )
    hub_mod._QUEUE.clear()
    hub_mod._ATTEMPTS.clear()
    hub_mod._profile_rank_job.update(
        state="idle", detail="", started_at=None, generated_at=None, candidates=0, picks=[]
    )
    hub_mod.brain = brain
    return hub_mod


@pytest.fixture(autouse=True)
def _stub_hydrate(hub, monkeypatch):
    """Default no-op hydrate: no test in this file may reach real network.

    queue_add and refresh_sources both call hydrate.hydrate_item; tests that
    care about hydration behavior monkeypatch it themselves inside the test
    body, which wins over this default since it runs later.
    """

    def _noop(item, **kwargs):
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", _noop)


def _simulate_restart(hub_mod):
    """Drop every scrap of in-memory job state, as a killed hub process would.

    The queue file on disk is all a fresh process inherits.
    """
    hub_mod._QUEUE.clear()
    hub_mod._ATTEMPTS.clear()
    hub_mod._JOB.update(
        running=False,
        total=0,
        done=0,
        current=None,
        current_started=None,
        queued=[],
        failures=[],
        annotated=0,
        linked=[],
    )


def _wait_done(hub_mod, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not hub_mod.job_status()["running"]:
            return hub_mod.job_status()
        time.sleep(0.02)
    raise TimeoutError("ingest job never finished")


def _wait_current(hub_mod, url, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if hub_mod.job_status()["current"] == url:
            return hub_mod.job_status()
        time.sleep(0.02)
    raise TimeoutError(f"{url} never went in flight")


def _wait_profile_rank(hub_mod, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = hub_mod.profile_rank_status()
        if status["state"] != "running":
            return status
        time.sleep(0.02)
    raise TimeoutError("profile rank job never finished")


def test_queue_add_classifies_dedupes_persists(hub):
    n = hub.queue_add(["https://youtu.be/abc", "https://youtu.be/abc", ""])
    assert n == 1
    items = hub.queue_items()
    assert [i.source for i in items] == ["youtube"]
    # persisted
    assert reels.load_state(hub.STATE_PATH).pending[0].url == "https://youtu.be/abc"


def test_queue_add_hydrates_new_items(hub, monkeypatch):
    def fake_hydrate(item, **kwargs):
        item.title = "Hydrated"
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    added = hub.queue_add(["https://www.youtube.com/watch?v=abc123DEF45"])
    assert added == 1
    items = hub.queue_items()
    assert items[0].title == "Hydrated"
    assert items[0].hydrated_at == "2026-08-04"
    # persisted, not just held in memory
    assert reels.load_state(hub.STATE_PATH).pending[0].title == "Hydrated"


def test_queue_add_leaves_unsupported_sources_unhydrated(hub, monkeypatch):
    fetched = []

    def refuse_fetch(url):
        fetched.append(url)
        raise AssertionError("unsupported sources must not be fetched")

    def real_hydrate(item, **kwargs):
        return _REAL_HYDRATE_ITEM(
            item,
            fetch_json=refuse_fetch,
            fetch_html=refuse_fetch,
            fetch_video_meta=refuse_fetch,
        )

    monkeypatch.setattr(hub.hydrate, "hydrate_item", real_hydrate)
    urls = [
        "https://www.instagram.com/reel/abc123/",
        "https://www.instagram.com/p/def456/",
    ]

    assert hub.queue_add(urls) == 2

    items = {item.url: item for item in hub.queue_items()}
    assert fetched == []
    assert set(items) == set(urls)
    assert all(item.hydrated_at is None for item in items.values())
    assert all(item.hydrate_error is None for item in items.values())


def test_queue_add_invalidates_cover_when_hydration_changes_preview(hub, monkeypatch, tmp_path):
    import hashlib

    covers = tmp_path / "covers"
    covers.mkdir()
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    url = "https://www.youtube.com/watch?v=abc123DEF45"
    key = hashlib.sha1(url.encode(), usedforsecurity=False).hexdigest()[:20] + ".jpg"
    (covers / key).write_bytes(b"stale")

    def fake_hydrate(item, **kwargs):
        item.preview_url = "https://i.ytimg.com/vi/abc123DEF45/hqdefault.jpg"
        item.hydrated_at = "2026-08-04"
        return True

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    hub.queue_add([url])
    assert not (covers / key).exists()


def test_ingest_dequeues_without_touching_the_vault(hub):
    """P2 (#197): the drain hands each item to INGEST (capture + read) and
    dequeues; the annotate/digest chain died with direct vault writes."""
    url = "https://www.instagram.com/reel/abc/"
    hub.queue_add([url])

    calls = []
    hub.INGEST = lambda u, note="": calls.append((u, note))
    started = hub.start_ingest([url], tags=["build-idea"], thought="I want one.")
    assert started == 1
    status = _wait_done(hub)

    assert status["done"] == 1
    assert status["failures"] == []
    assert hub.queue_items() == []
    assert calls == [(url, "I want one.")]
    assert list((hub.brain / "sources" / "instagram").glob("*.md")) == []
    assert list((hub.brain / "inbox").glob("review-*.md")) == []  # digest writer gone


def test_ingest_failure_keeps_item_queued(hub):
    url = "https://www.instagram.com/reel/bad/"
    hub.queue_add([url])

    def exploding(u, note=""):
        raise RuntimeError("fetch failed")

    hub.INGEST = exploding
    hub.start_ingest([url], tags=[], thought="")
    status = _wait_done(hub)

    assert status["failures"][0]["url"] == url
    assert [i.url for i in hub.queue_items()] == [url]


def test_ingest_rejects_bad_urls_and_appends_while_running(hub):
    hub.queue_add(["https://youtu.be/abc", "https://youtu.be/def"])
    with pytest.raises(ValueError):
        hub.start_ingest(["https://youtu.be/nope"], tags=[], thought="")
    with pytest.raises(ValueError):
        hub.start_ingest([], tags=[], thought="")

    import threading

    gate = threading.Event()

    def slow(u, note=""):
        gate.wait(timeout=5)

    hub.INGEST = slow
    hub.start_ingest(["https://youtu.be/abc"], tags=[], thought="")
    # re-queuing the in-flight url is a no-op; a new url appends to the job
    assert hub.start_ingest(["https://youtu.be/abc"], tags=[], thought="") == 0
    assert hub.start_ingest(["https://youtu.be/def"], tags=[], thought="") == 1
    status = hub.job_status()
    assert status["total"] == 2
    # abc is either in-flight or still queued depending on worker timing,
    # but def is queued exactly once and abc was not duplicated
    assert status["queued"].count("https://youtu.be/def") == 1
    assert status["queued"].count("https://youtu.be/abc") <= 1
    gate.set()
    status = _wait_done(hub)
    assert status["done"] == 2


def test_inflight_item_stays_on_the_persisted_queue(hub):
    """The item being worked stays on disk for the whole ~2 minutes it takes, so
    a hub killed mid-video (uv reinstall, launchd restart) can resume it."""
    import threading

    urls = ["https://youtu.be/one", "https://youtu.be/two"]
    hub.queue_add(urls)
    gate = threading.Event()

    def slow(u, note=""):
        gate.wait(timeout=5)

    hub.INGEST = slow
    hub.start_ingest(urls, tags=["learning"], thought="watch later")
    _wait_current(hub, urls[0])

    entries = hub._load_persisted()
    assert [e["url"] for e in entries] == urls, "in-flight item is still on disk"
    assert entries[0]["tags"] == ["learning"]
    assert entries[0]["thought"] == "watch later"
    assert entries[0]["attempts"] == 1

    gate.set()
    _wait_done(hub)
    assert hub._load_persisted() == [], "a drained queue leaves nothing behind"


def test_restart_mid_batch_resumes_the_unfinished_items(hub):
    """A hub killed mid-batch must not silently drop the rest of the queue."""
    urls = [f"https://youtu.be/{k}" for k in ("one", "two", "three")]
    hub.queue_add(urls)
    hub.INGEST = lambda u, note="": None
    hub.start_ingest(urls[:1], tags=[], thought="")  # the first one got through
    _wait_done(hub)

    # the file the killed process left behind: two videos still owed
    hub._write_persisted(
        [
            {"url": u, "tags": ["learning"], "thought": "watch later", "attempts": 1}
            for u in urls[1:]
        ]
    )
    _simulate_restart(hub)
    assert hub.job_status()["running"] is False

    ingested: list[str] = []
    hub.INGEST = lambda u, note="": ingested.append(u)

    assert hub.resume_ingest() == 2, "the two unfinished videos come back"
    status = _wait_done(hub)
    assert status["done"] == 2
    assert ingested == urls[1:], "each resumed video ingests exactly once"
    assert hub.queue_items() == []
    assert hub._load_persisted() == []


def test_resume_skips_items_that_already_landed(hub):
    """An item removed from pending made it into the vault before the restart."""
    urls = ["https://youtu.be/a", "https://youtu.be/b"]
    hub.queue_add(urls)
    hub.INGEST = lambda u, note="": None
    hub.start_ingest(urls, tags=[], thought="")
    _wait_done(hub)

    _simulate_restart(hub)
    assert hub.resume_ingest() == 0


def test_resume_abandons_an_item_that_keeps_killing_the_hub(hub):
    """A poison-pill video must not crash-loop forever against launchd KeepAlive."""
    url = "https://youtu.be/poison"
    hub.queue_add([url])
    hub.INGEST = lambda u, note="": None

    hub.start_ingest([url], tags=[], thought="")
    _wait_done(hub)
    # rewrite the file as if the hub had died on this item MAX_ATTEMPTS times
    hub._write_persisted([{"url": url, "tags": [], "thought": "", "attempts": hub.MAX_ATTEMPTS}])
    _simulate_restart(hub)
    hub.queue_add([url])

    assert hub.resume_ingest() == 0
    assert hub._load_persisted() == []


def test_library_notes_lists_recent_with_thumbnails(hub):
    note = hub.brain / "sources" / "instagram" / "someone-abc.md"
    note.write_text(
        NOTE_TEMPLATE.format(url="https://www.instagram.com/reel/abc/"),
        encoding="utf-8",
    )
    older = hub.brain / "sources" / "instagram" / "older.md"
    older.write_text("---\nurl: https://x/\ntitle: Old\ntype: instagram\n---\n")
    import os

    os.utime(older, (1, 1))

    notes = hub.library_notes(n=10)["items"]
    assert notes[0]["stem"] == "someone-abc"
    assert notes[0]["source"] == "instagram"
    assert notes[0]["thumbnail"] == "sources/instagram/cover.jpg"
    assert notes[0]["tags"] == ["existing"]
    assert notes[0]["has_take"] is False
    assert notes[-1]["stem"] == "older"
    # 'added' reflects ingestion time (mtime) — the ordering key shown on cards
    import datetime

    assert notes[0]["added"] == datetime.date.today().isoformat()
    assert notes[-1]["added"] == datetime.date.fromtimestamp(1).isoformat()


# --- API endpoints ---------------------------------------------------------------


@pytest.fixture
def client(hub):
    from fastapi.testclient import TestClient

    from ytk.ui.server import app

    return TestClient(app)


def test_imessage_warm_returns_only_open_sessions(hub, monkeypatch):
    from datetime import datetime, timedelta

    from ytk.imessage import MessageEntry, MessageThread

    now = datetime.now()

    def ts(mins):
        return (now - timedelta(minutes=mins)).strftime("%b %d, %Y %I:%M:%S %p")

    thread = MessageThread(
        contact="+1555",
        date="",
        messages=[
            MessageEntry("Me", ts(120), "old closed note"),  # 2h ago -> closed session
            MessageEntry("Me", ts(5), "fresh warm note"),  # 5 min ago -> still warm
        ],
    )
    monkeypatch.setattr("ytk.imessage.read_recent", lambda **k: thread)
    # pin the silence window: imessage_warm reads the user's real config,
    # and a gap of 0 there closes every session instantly
    from ytk.config import Config

    monkeypatch.setattr("ytk.ui.hub.load_config", lambda: Config())

    warm = hub.imessage_warm()
    assert len(warm) == 1
    assert "fresh warm note" in warm[0]["text"]
    assert "old closed note" not in warm[0]["text"]
    assert warm[0]["minutes_left"] > 0


def test_imessage_warm_endpoint(client, hub, monkeypatch):
    monkeypatch.setattr(
        "ytk.imessage.read_recent",
        lambda **k: __import__("ytk.imessage", fromlist=["MessageThread"]).MessageThread(
            "+1", "", []
        ),
    )
    assert client.get("/api/imessage-warm").json() == {"warm": []}


def test_ready_endpoint_reflects_search_flag(client, hub):
    import ytk.ui.hub as hm

    prev = hm._READY["search"]
    try:
        hm._READY["search"] = False
        body = client.get("/api/ready").json()
        assert body["search"] is False
        assert isinstance(body["capture_problems"], list)
        hm._READY["search"] = True
        assert client.get("/api/ready").json()["search"] is True
    finally:
        hm._READY["search"] = prev


def test_warm_search_noop_when_already_ready(hub):
    import ytk.ui.hub as hm

    prev = hm._READY["search"]
    try:
        hm._READY["search"] = True
        assert hm.warm_search() is False  # already warm -> no thread spawned
    finally:
        hm._READY["search"] = prev


def test_api_queue_add_and_list(client, hub):
    r = client.post("/api/queue/add", json={"urls": ["https://youtu.be/abc"]})
    assert r.status_code == 200
    assert r.json()["added"] == 1
    r = client.get("/api/queue")
    items = r.json()["items"]
    assert items[0]["url"] == "https://youtu.be/abc"
    assert items[0]["source"] == "youtube"
    assert items[0]["n"] == 1


def test_profile_rank_runs_once_and_caches_result(client, hub, monkeypatch):
    calls = []

    def fake_rank(count):
        calls.append(count)
        return {
            "candidates": 87,
            "selected": [{"url": "https://x/top", "theme": "Creative coding", "score": 0.731}],
        }

    monkeypatch.setattr(hub, "RUN_PROFILE_RANK", fake_rank)
    response = client.post("/api/queue/profile-rank")
    assert response.status_code == 200
    assert response.json()["started"] is True

    status = _wait_profile_rank(hub)
    assert calls == [30]
    assert status["state"] == "done"
    assert status["candidates"] == 87
    assert status["picks"][0]["url"] == "https://x/top"
    assert status["generated_at"]
    assert hub.PROFILE_RANK_PATH.exists()

    # A fresh hub process can serve the completed ranking without re-embedding.
    hub._profile_rank_job.update(state="idle", detail="", generated_at=None, candidates=0, picks=[])
    cached = client.get("/api/queue/profile-rank/status").json()
    assert cached["state"] == "done"
    assert cached["picks"] == status["picks"]
    assert calls == [30]


def test_profile_rank_reports_scorer_error(client, hub, monkeypatch):
    monkeypatch.setattr(
        hub,
        "RUN_PROFILE_RANK",
        lambda count: {"error": "no interest profile", "selected": [], "candidates": 0},
    )
    assert client.post("/api/queue/profile-rank").json()["started"] is True
    status = _wait_profile_rank(hub)
    assert status["state"] == "error"
    assert status["detail"] == "no interest profile"


def test_profile_rank_hydrates_cached_picks_before_failed_rerank(hub, monkeypatch):
    cached_pick = {"url": "https://x/cached", "theme": "Design", "score": 0.82}
    hub._write_profile_rank(
        {
            "state": "done",
            "detail": "",
            "generated_at": "2026-07-20T12:00:00+00:00",
            "candidates": 40,
            "picks": [cached_pick],
        }
    )
    monkeypatch.setattr(
        hub,
        "RUN_PROFILE_RANK",
        lambda count: {"error": "encoder unavailable", "selected": []},
    )

    assert hub.start_profile_rank() is True
    status = _wait_profile_rank(hub)

    assert status["state"] == "error"
    assert status["picks"] == [cached_pick]
    assert status["generated_at"] == "2026-07-20T12:00:00+00:00"


def test_profile_rank_reports_stale_running_job_as_timed_out(hub, monkeypatch):
    monkeypatch.setattr(hub, "PROFILE_RANK_TIMEOUT_SECONDS", 600)
    hub._profile_rank_job.update(
        state="running",
        detail="",
        started_at=time.time() - 601,
        generated_at=None,
        candidates=0,
        picks=[],
    )

    status = hub.profile_rank_status()

    assert status["state"] == "error"
    assert status["detail"] == "profile ranking timed out"


def test_profile_rank_ignores_result_from_timed_out_run(hub, monkeypatch):
    first_started = threading.Event()
    release_first = threading.Event()
    first_finished = threading.Event()
    calls = 0

    def rank(count):
        nonlocal calls
        calls += 1
        if calls == 1:
            first_started.set()
            release_first.wait(timeout=2)
            first_finished.set()
            return {"candidates": 1, "selected": [{"url": "https://x/stale"}]}
        return {"candidates": 1, "selected": [{"url": "https://x/current"}]}

    monkeypatch.setattr(hub, "RUN_PROFILE_RANK", rank)
    monkeypatch.setattr(hub, "PROFILE_RANK_TIMEOUT_SECONDS", 0.01)
    assert hub.start_profile_rank() is True
    assert first_started.wait(timeout=1)
    time.sleep(0.02)
    assert hub.profile_rank_status()["state"] == "error"

    monkeypatch.setattr(hub, "PROFILE_RANK_TIMEOUT_SECONDS", 600)
    assert hub.start_profile_rank() is True
    current = _wait_profile_rank(hub)
    assert current["picks"] == [{"url": "https://x/current"}]

    release_first.set()
    assert first_finished.wait(timeout=1)
    time.sleep(0.05)
    assert hub.profile_rank_status()["picks"] == [{"url": "https://x/current"}]


def test_api_ingest_flow_and_status(client, hub):
    url = "https://www.instagram.com/reel/abc/"
    hub.queue_add([url])

    def fake_ingest(u, note=""):
        p = hub.brain / "sources" / "instagram" / "someone-abc.md"
        p.write_text(NOTE_TEMPLATE.format(url=u), encoding="utf-8")

    hub.INGEST = fake_ingest
    r = client.post("/api/ingest", json={"urls": [url], "tags": ["design"], "thought": "nice"})
    assert r.status_code == 200
    assert r.json()["started"] == 1
    _wait_done(hub)
    status = client.get("/api/ingest/status").json()
    assert status["done"] == 1 and status["running"] is False


def test_api_ingest_bad_urls_400(client, hub):
    r = client.post("/api/ingest", json={"urls": ["https://x/nope"], "tags": [], "thought": ""})
    assert r.status_code == 400


def test_drop_removes_the_item_and_remembers_it(hub):
    a, b = "https://www.youtube.com/watch?v=aaa", "https://www.youtube.com/watch?v=bbb"
    hub.queue_add([a, b])

    assert hub.queue_drop(a) == 1
    state = reels.load_state(hub.STATE_PATH)
    assert [i.url for i in state.pending] == [b]
    assert state.dropped == [a]
    with pytest.raises(ValueError):
        hub.queue_drop(a)


def test_drop_refuses_an_item_the_job_is_holding(hub):
    url = "https://www.youtube.com/watch?v=aaa"
    hub.queue_add([url])
    gate = threading.Event()
    hub.INGEST = lambda u, note="": gate.wait(5)
    hub.start_ingest([url], [], "")
    try:
        with pytest.raises(ValueError):
            hub.queue_drop(url)
    finally:
        gate.set()
    _wait_done(hub)
    assert reels.load_state(hub.STATE_PATH).dropped == []


def test_api_queue_drop(client, hub):
    url = "https://www.instagram.com/reel/abc/"
    hub.queue_add([url])

    r = client.post("/api/queue/drop", json={"url": url})
    assert r.status_code == 200 and r.json() == {"pending": 0}
    assert client.get("/api/queue").json()["items"] == []
    assert client.post("/api/queue/drop", json={"url": url}).status_code == 400


def test_api_fresh_is_retired(client, hub):
    # P3 (#197): the fresh feed merged into /api/library; the endpoint is gone.
    (hub.brain / "sources" / "instagram" / "someone-abc.md").write_text(
        NOTE_TEMPLATE.format(url="https://x/"), encoding="utf-8"
    )
    assert client.get("/api/fresh").status_code == 404
    r = client.get("/api/library")
    assert r.status_code == 200
    assert r.json()["items"][0]["stem"] == "someone-abc"


def test_vault_media_serves_images_and_blocks_traversal(client, hub):
    r = client.get("/vault-media/sources/instagram/cover.jpg")
    assert r.status_code == 200
    r = client.get("/vault-media/../../etc/passwd")
    assert r.status_code in (400, 404)


def test_library_notes_flags_my_take(hub):
    note = hub.brain / "sources" / "instagram" / "taken.md"
    note.write_text(
        NOTE_TEMPLATE.format(url="https://x/") + "\n## My take\n\nmine\n",
        encoding="utf-8",
    )
    assert hub.library_notes(n=5)["items"][0]["has_take"] is True


# --- source pulls + buckets -------------------------------------------------------


def test_refresh_sources_pulls_instagram_and_youtube(hub, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_SESSIONID", "sess")
    ig_item = reels.ReelItem(url="https://www.instagram.com/reel/x/", source="instagram")

    def fake_ig_pull(state):
        state.pending.append(ig_item)
        return 1

    monkeypatch.setattr(hub, "IG_PULL", fake_ig_pull)
    monkeypatch.setattr(
        hub,
        "YT_FETCH",
        lambda: [
            {"video_id": "new1", "title": "A new video", "added_at": "2026-07-04T01:00:00Z"},
            {"video_id": "old1", "title": "Old", "added_at": "2026-07-01T01:00:00Z"},
        ],
    )
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: vid == "old1")
    monkeypatch.setattr(hub, "PIN_FETCH", list)

    result = hub.refresh_sources()

    assert result["instagram"] == 1
    assert result["youtube"] == 1
    urls = [i.url for i in hub.queue_items()]
    assert "https://www.youtube.com/watch?v=new1" in urls
    yt = [i for i in hub.queue_items() if i.source == "youtube"][0]
    assert yt.title == "A new video"
    assert yt.author is None
    assert yt.preview_url == "https://i.ytimg.com/vi/new1/hqdefault.jpg"
    assert yt.shared_at == "2026-07-04"


def test_refresh_sources_only_pulls_selected(hub, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_SESSIONID", "sess")
    called = {"ig": 0, "yt": 0}

    def fake_ig_pull(state):
        called["ig"] += 1
        return 0

    def fake_yt():
        called["yt"] += 1
        return []

    monkeypatch.setattr(hub, "IG_PULL", fake_ig_pull)
    monkeypatch.setattr(hub, "YT_FETCH", fake_yt)
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(hub, "PIN_FETCH", list)

    result = hub.refresh_sources(only={"instagram"})

    # Only the selected source is dispatched; the rest are reported as skipped.
    assert called == {"ig": 1, "yt": 0}
    assert result["skipped"] is False
    assert set(result["skipped_sources"]) == hub.PULL_SOURCES - {"instagram"}


def test_refresh_sources_empty_only_pulls_nothing(hub, monkeypatch):
    # An `only` that survives validation as the empty set (all names were
    # unknown) must pull nothing — never fall back to pulling everything.
    called = {"ig": 0}
    monkeypatch.setattr(hub, "IG_PULL", lambda state: called.__setitem__("ig", called["ig"] + 1))
    monkeypatch.setattr(hub, "YT_FETCH", list)
    monkeypatch.setattr(hub, "PIN_FETCH", list)

    result = hub.refresh_sources(only=set())

    assert called["ig"] == 0
    assert result["skipped"] is True


def test_refresh_folds_saved_reads_even_when_throttled(hub, monkeypatch):
    from ytk import reads, reels

    url = "https://www.instagram.com/reel/FOLD1/"
    hub.reels.save_state(reels.ReelsState(pending=[reels.ReelItem(url=url)]), hub.STATE_PATH)
    reads.save_read(url, {"caption": "the caption", "author": "maker"})

    result = hub.refresh_sources(only=set())

    assert result["skipped"] is True
    assert result["folded"] == 1
    item = hub.queue_items()[0]
    assert (item.text, item.author) == ("the caption", "maker")


def _quiet_other_sources(hub, monkeypatch):
    monkeypatch.setattr(hub, "IG_PULL", lambda state: 0)
    monkeypatch.setattr(hub, "YT_FETCH", list)
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(hub, "PIN_FETCH", list)


def test_refresh_sources_queues_imessage_sessions(hub, monkeypatch):
    from datetime import datetime

    from ytk.imessage import MessageEntry, MessageThread, sessionize

    _quiet_other_sources(hub, monkeypatch)
    thread = MessageThread(
        contact="+1555",
        date="Apr 19, 2026",
        messages=[MessageEntry("Me", "Apr 19, 2026 7:00:00 PM", "a walk thought")],
    )
    sessions = sessionize(thread, gap_minutes=20, now=datetime(2030, 1, 1))
    monkeypatch.setattr(hub, "IM_FETCH", lambda: sessions)

    result = hub.refresh_sources()
    assert result["imessage"] == 1
    item = [i for i in hub.queue_items() if i.source == "imessage"][0]
    assert item.text == "a walk thought"
    assert item.url.startswith("imessage:session:")

    # A second pull must not re-queue the same session (imessage_seen persists).
    monkeypatch.setattr(hub, "IM_FETCH", lambda: sessions)
    result2 = hub.refresh_sources(force=True)
    assert result2["imessage"] == 0


def _im_session(hub, monkeypatch, text, now=None):
    from datetime import datetime

    from ytk.imessage import MessageEntry, MessageThread, sessionize

    _quiet_other_sources(hub, monkeypatch)
    thread = MessageThread(
        contact="+1555",
        date="Apr 19, 2026",
        messages=[MessageEntry("Me", "Apr 19, 2026 7:00:00 PM", text)],
    )
    sessions = sessionize(thread, gap_minutes=20, now=now or datetime(2030, 1, 1))
    monkeypatch.setattr(hub, "IM_FETCH", lambda: sessions)
    return sessions


def test_link_with_prose_stays_one_note_with_link_embedded(hub, monkeypatch):
    _im_session(hub, monkeypatch, "loved this https://youtu.be/abc watch later")
    hub.refresh_sources()
    items = hub.queue_items()
    # no standalone fetch item — the pairing is kept together
    assert not [i for i in items if i.url == "https://youtu.be/abc"]
    im = [i for i in items if i.source == "imessage"]
    assert len(im) == 1
    assert "https://youtu.be/abc" in im[0].text and "watch later" in im[0].text


def test_imessage_ingest_pairs_link_via_add(hub, monkeypatch):
    called = {}

    def fake_ingest(url, note=""):
        called["url"] = url
        called["note"] = note
        p = hub.brain / "sources" / "youtube" / "vid.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"---\nurl: {url}\n---\nbody", encoding="utf-8")

    monkeypatch.setattr(hub, "INGEST", fake_ingest)

    item = reels.ReelItem(
        url="imessage:session:x",
        source="imessage",
        author="Apr 19, 2026",
        text="must watch https://youtu.be/abc great point",
    )
    note = hub.ingest_imessage_item(item, "inbox thought")

    # reused the add pipeline; prose + inbox thought both steer enrichment
    assert called["url"] == "https://youtu.be/abc"
    assert "great point" in called["note"] and "inbox thought" in called["note"]
    # returns the fetched source note (the pairing), not a separate journal note
    assert note and note.name == "vid.md"


def test_imessage_ingest_routes_like_a_memo(hub, monkeypatch):
    calls = {}

    def fake_write(transcript, audio, source="voice"):
        calls["write"] = (transcript, audio, source)
        p = hub.brain / "inbox" / "memos" / "note.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\nroute: pending\n---\nbody", encoding="utf-8")
        return p

    class R:  # minimal MemoResult stand-in
        kind = "thought"

    monkeypatch.setattr(hub, "memo_write_note", fake_write)
    monkeypatch.setattr(
        hub, "memo_route", lambda t, repos=None: (calls.setdefault("route", t) and R) or R
    )
    monkeypatch.setattr(hub, "memo_execute", lambda r, t, repos: [])
    monkeypatch.setattr(hub, "memo_finalize", lambda p, k, lines: calls.setdefault("finalize", k))
    monkeypatch.setattr(hub, "memo_index", lambda p, t, k: calls.setdefault("index", k))

    item = reels.ReelItem(
        url="imessage:session:x", source="imessage", text="just a thought\n\nsecond note"
    )
    path = hub.ingest_imessage_item(item, "picked note")

    assert path and path.name == "note.md"
    transcript, audio, source = calls["write"]
    assert audio is None and source == "imessage"
    assert "second note" in transcript and "[inbox note] picked note" in transcript
    assert calls["finalize"] == "thought" and calls["index"] == "thought"


def test_library_notes_includes_memos(hub):
    memo_dir = hub.brain / "inbox" / "memos"
    memo_dir.mkdir(parents=True, exist_ok=True)
    (memo_dir / "2026-07-05-1512-test.md").write_text(
        "---\ncaptured: 2026-07-05T15:12:01\nsource: voice\n"
        "audio: /Users/x/.ytk/audio/memos/rec.wav\nroute: thought\n---\n\n"
        "And it starts listening to me.\n",
        encoding="utf-8",
    )
    notes = hub.library_notes()["items"]
    memos = [n for n in notes if n["source"] == "memo"]
    assert len(memos) == 1
    m = memos[0]
    assert m["audio"] == "rec.wav"
    assert m["kind"] == "thought"
    assert m["channel"] == "voice"
    assert "listening" in m["preview"]
    assert m["title"].startswith("And it starts")

    (memo_dir / "2026-07-05-2318-texted.md").write_text(
        "---\ncaptured: 2026-07-05T23:18:00\nsource: imessage\nroute: action\n---\n\n"
        "make rae an emulator game\n",
        encoding="utf-8",
    )
    texted = [
        n
        for n in hub.library_notes()["items"]
        if n["source"] == "memo" and n["channel"] == "imessage"
    ]
    assert len(texted) == 1
    assert texted[0]["audio"] is None


def test_memo_audio_endpoint_serves_and_guards(client, hub, monkeypatch, tmp_path):
    audio_root = tmp_path / "memo-audio"
    audio_root.mkdir()
    (audio_root / "rec.wav").write_bytes(b"RIFFxxxx")
    monkeypatch.setattr("ytk.memo.AUDIO_DIR", audio_root)
    assert client.get("/api/memo-audio/rec.wav").status_code == 200
    assert client.get("/api/memo-audio/nope.wav").status_code == 404
    assert client.get("/api/memo-audio/..%2Frec.wav").status_code in (404, 422)


def test_bare_link_becomes_fetch_item(hub, monkeypatch):
    _im_session(hub, monkeypatch, "https://youtu.be/abc")
    hub.refresh_sources()
    items = hub.queue_items()
    yt = [i for i in items if i.url == "https://youtu.be/abc"]
    assert yt and yt[0].source == "youtube"
    assert not [i for i in items if i.source == "imessage"]


def test_refresh_sources_autoingests_marked_session(hub, monkeypatch):
    from datetime import datetime

    from ytk.imessage import MARKER, MessageEntry, MessageThread, sessionize

    _quiet_other_sources(hub, monkeypatch)
    thread = MessageThread(
        contact="+1555",
        date="Apr 19, 2026",
        messages=[MessageEntry("Me", "Apr 19, 2026 7:00:00 PM", f"ship it {MARKER}")],
    )
    # Warm (now == last message) but MARKER forces the session through.
    sessions = sessionize(thread, gap_minutes=20, now=datetime(2026, 4, 19, 19, 0, 0))
    assert sessions and sessions[0].override
    monkeypatch.setattr(hub, "IM_FETCH", lambda: sessions)

    ingested = []

    def fake_text_ingest(item, note=""):
        p = hub.brain / "sources" / "journal" / "note.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\ntype: journal\n---\nbody", encoding="utf-8")
        ingested.append(item.url)
        return p

    monkeypatch.setattr(hub, "INGEST_TEXT", fake_text_ingest)

    hub.refresh_sources()
    _wait_done(hub)
    assert ingested and ingested[0].startswith("imessage:session:")
    # auto-ingested item is removed from the queue after success
    assert not [i for i in hub.queue_items() if i.source == "imessage"]


def test_refresh_sources_only_filter_pulls_single_source(hub, monkeypatch):
    from datetime import datetime

    from ytk.imessage import MessageEntry, MessageThread, sessionize

    ig_called = []
    monkeypatch.setattr(hub, "IG_PULL", lambda state: ig_called.append(1) or 0)
    monkeypatch.setattr(hub, "YT_FETCH", lambda: (_ for _ in ()).throw(AssertionError("yt pulled")))
    monkeypatch.setattr(hub, "PIN_FETCH", list)
    thread = MessageThread(
        contact="+1555",
        date="Apr 19, 2026",
        messages=[MessageEntry("Me", "Apr 19, 2026 7:00:00 PM", "note")],
    )
    monkeypatch.setattr(
        hub, "IM_FETCH", lambda: sessionize(thread, gap_minutes=20, now=datetime(2030, 1, 1))
    )

    result = hub.refresh_sources(force=True, only={"imessage"})
    assert result["imessage"] == 1
    assert not ig_called  # other sources skipped entirely
    # Derived from the source list rather than spelled out: an `only` filter
    # must skip every source it did not name, including ones added later.
    assert set(result["skipped_sources"]) == set(hub.PULL_SOURCES) - {"imessage"}


def test_refresh_prunes_already_ingested_urls(hub, monkeypatch):
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    hub.queue_add(["https://youtu.be/done", "https://youtu.be/fresh"])
    monkeypatch.setattr(hub, "INGESTED_URLS", lambda: {"https://youtu.be/done"})

    result = hub.refresh_sources(force=True)
    assert result["dropped_ingested"] == 1
    assert [i.url for i in hub.queue_items()] == ["https://youtu.be/fresh"]


def test_refresh_sources_survives_one_source_failing(hub, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_SESSIONID", "sess")
    youtube_called = []

    def broken(state):
        raise RuntimeError("login dead")

    monkeypatch.setattr(hub, "IG_PULL", broken)
    monkeypatch.setattr(hub, "YT_FETCH", lambda: youtube_called.append(True) or [])
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(hub, "PIN_FETCH", list)

    result = hub.refresh_sources()
    assert result["youtube"] == 0
    assert "instagram" in result["errors"][0].lower() or "login" in result["errors"][0]
    assert youtube_called == [True]
    state = reels.load_state(hub.STATE_PATH)
    assert "instagram" not in state.last_pulls
    assert "youtube" in state.last_pulls


def test_refresh_autoingest_starts_after_refresh_lock_is_released(hub, monkeypatch):
    from ytk.imessage import MARKER

    sessions = _im_session(hub, monkeypatch, f"ship this {MARKER}")
    started: list[list[str]] = []

    def fake_start(ids, tags, thought):
        acquired = hub._LOCK.acquire(blocking=False)
        assert acquired
        hub._LOCK.release()
        started.append(ids)

    monkeypatch.setattr(hub, "IM_FETCH", lambda: sessions)
    monkeypatch.setattr(hub, "start_ingest", fake_start)

    hub.refresh_sources(force=True, only={"imessage"})

    assert started == [[sessions[0].note_id]]


def test_api_refresh_and_buckets(client, hub, monkeypatch):
    monkeypatch.setattr(hub, "IG_PULL", lambda state: 0)
    monkeypatch.setattr(hub, "YT_FETCH", list)
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(hub, "PIN_FETCH", list)
    monkeypatch.delenv("INSTAGRAM_SESSIONID", raising=False)

    r = client.post("/api/queue/refresh")
    assert r.status_code == 200

    r = client.get("/api/tags")
    assert r.status_code == 200
    assert "design" in r.json()["tags"]


# --- auto-pull throttle + custom buckets ------------------------------------------


def test_refresh_sources_throttled_by_ttl(hub, monkeypatch):
    import time as _time

    monkeypatch.setattr(hub, "IG_PULL", lambda state: 1)
    monkeypatch.setattr(hub, "YT_FETCH", list)
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(hub, "PIN_FETCH", list)

    first = hub.refresh_sources()
    assert first.get("skipped") is not True

    second = hub.refresh_sources()  # immediately after: throttled
    assert second["skipped"] is True
    assert second["instagram"] == 0

    third = hub.refresh_sources(force=True)  # force bypasses the TTL
    assert third.get("skipped") is not True

    st = reels.load_state(hub.STATE_PATH)
    assert st.last_pull_at is not None
    assert _time.time() - st.last_pull_at < 10


def test_custom_tags_persist_and_merge(client, hub):
    r = client.post("/api/tags", json={"name": "Anime Recs"})
    assert r.status_code == 200
    st = reels.load_state(hub.STATE_PATH)
    assert "anime-recs" in st.custom_tags

    r = client.get("/api/tags")
    tags = r.json()["tags"]
    assert "design" in tags  # config-defined
    assert "anime-recs" in tags  # UI-created
    # re-adding is a no-op, not a duplicate
    client.post("/api/tags", json={"name": "anime-recs"})
    assert reels.load_state(hub.STATE_PATH).custom_tags.count("anime-recs") == 1


def test_refresh_sources_pulls_pinterest_feeds(hub, monkeypatch):
    monkeypatch.setattr(hub, "IG_PULL", lambda state: 0)
    monkeypatch.setattr(hub, "YT_FETCH", list)
    monkeypatch.setattr(hub, "YT_IS_PROCESSED", lambda vid: False)
    monkeypatch.setattr(
        hub,
        "PIN_FETCH",
        lambda: [
            {
                "url": "https://www.pinterest.com/pin/12345/",
                "title": "A cool pin",
                "image": "https://i.pinimg.com/x.jpg",
                "date": "2026-07-04",
            }
        ],
    )
    result = hub.refresh_sources(force=True)
    assert result["pinterest"] == 1
    pin = [i for i in hub.queue_items() if i.source == "pinterest"][0]
    assert pin.title == "A cool pin"
    assert pin.author is None
    assert pin.preview_url == "https://i.pinimg.com/x.jpg"


# --- hydration backfill -----------------------------------------------------


def test_hydrate_pending_newest_first_and_limited(hub, monkeypatch):
    state = reels.ReelsState()
    for i in range(5):
        state.pending.append(reels.ReelItem(url=f"https://example.com/{i}", source="web"))
    seen = []

    def fake_hydrate(item, **kwargs):
        seen.append(item.url)
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    n = hub.hydrate_pending(state, limit=3)
    assert n == 3
    assert seen == [
        "https://example.com/4",
        "https://example.com/3",
        "https://example.com/2",
    ]


def test_hydrate_pending_skips_already_stamped(hub, monkeypatch):
    state = reels.ReelsState()
    state.pending.append(
        reels.ReelItem(url="https://example.com/a", source="web", hydrated_at="2026-08-01")
    )
    monkeypatch.setattr(
        hub.hydrate, "hydrate_item", lambda item, **k: (_ for _ in ()).throw(AssertionError)
    )
    assert hub.hydrate_pending(state, limit=10) == 0


def test_hydrate_pending_refused_sources_do_not_eat_budget(hub, monkeypatch):
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    state.pending.append(reels.ReelItem(url="https://www.tiktok.com/@u/video/1", source="tiktok"))
    for i in range(3):
        state.pending.append(
            reels.ReelItem(url=f"https://www.instagram.com/reel/{i}/", source="instagram")
        )
    seen = []

    def fake_hydrate(item, **kwargs):
        seen.append(item.url)
        item.hydrated_at = "2026-08-17"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    assert hub.hydrate_pending(state, limit=2) == 2
    assert seen == ["https://www.tiktok.com/@u/video/1", "https://example.com/old"]
    # refused rows stay unstamped so a future authenticated fetcher still finds them
    assert all(i.hydrated_at is None for i in state.pending[2:])


def test_refresh_sources_hydrates_pending_backfill(hub, monkeypatch):
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    reels.save_state(state, hub.STATE_PATH)

    calls = []

    def fake_hydrate(item, **kwargs):
        calls.append(item.url)
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)

    hub.refresh_sources()

    assert calls == ["https://example.com/old"]
    st = reels.load_state(hub.STATE_PATH)
    assert st.pending[0].hydrated_at == "2026-08-04"
    assert "hydrate" in st.last_pulls


def test_refresh_sources_hydrate_backfill_throttled(hub, monkeypatch):
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    reels.save_state(state, hub.STATE_PATH)

    calls = []

    def fake_hydrate(item, **kwargs):
        calls.append(item.url)
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)

    first = hub.refresh_sources()
    assert first.get("skipped") is not True
    assert calls == ["https://example.com/old"]

    second = hub.refresh_sources()  # immediately after: throttled like the source pulls
    assert second["skipped"] is True
    assert calls == ["https://example.com/old"]  # not called again


def test_refresh_sources_hydrate_backfill_invalidates_cover_on_preview_change(
    hub, monkeypatch, tmp_path
):
    import hashlib

    covers = tmp_path / "covers"
    covers.mkdir()
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)

    url = "https://example.com/old"
    key = hashlib.sha1(url.encode(), usedforsecurity=False).hexdigest()[:20] + ".jpg"
    (covers / key).write_bytes(b"stale")

    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url=url, source="web"))
    reels.save_state(state, hub.STATE_PATH)

    def fake_hydrate(item, **kwargs):
        item.preview_url = "https://cdn.example/new.jpg"
        item.hydrated_at = "2026-08-04"
        return True

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    hub.refresh_sources()

    assert not (covers / key).exists()
    st = reels.load_state(hub.STATE_PATH)
    assert st.pending[0].preview_url == "https://cdn.example/new.jpg"


def test_refresh_sources_scoped_refresh_never_hydrates(hub, monkeypatch):
    # The imessage chat.db watcher calls refresh_sources(force=True,
    # only={"imessage"}) on an ~8s poll; force must not leak into hydration
    # for a scoped call, or hydration would fire on nearly every tick.
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    reels.save_state(state, hub.STATE_PATH)
    monkeypatch.setattr(
        hub.hydrate, "hydrate_item", lambda item, **k: (_ for _ in ()).throw(AssertionError)
    )

    hub.refresh_sources(force=True, only={"imessage"})

    st = reels.load_state(hub.STATE_PATH)
    assert st.pending[0].hydrated_at is None
    assert "hydrate" not in st.last_pulls


def test_refresh_sources_unscoped_hydrates_even_when_all_sources_throttled(hub, monkeypatch):
    # Hydration is intentionally left out of PULL_SOURCES/`due`, so its own
    # due-ness must still be able to carry an otherwise-fully-throttled cycle.
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    now = time.time()
    for s in hub.PULL_SOURCES:
        state.last_pulls[s] = now
    reels.save_state(state, hub.STATE_PATH)

    calls = []

    def fake_hydrate(item, **kwargs):
        calls.append(item.url)
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)

    result = hub.refresh_sources()

    assert result["skipped"] is False
    assert calls == ["https://example.com/old"]
    st = reels.load_state(hub.STATE_PATH)
    assert st.pending[0].hydrated_at == "2026-08-04"


def test_refresh_sources_hydration_does_not_hold_the_lock(hub, monkeypatch):
    # Regression guard for the network-under-_LOCK bug: hydrate_item must be
    # able to acquire _LOCK itself (as queue_add would concurrently) while
    # a hydration is in flight.
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://example.com/old", source="web"))
    reels.save_state(state, hub.STATE_PATH)

    lock_free_during_hydrate = []

    def fake_hydrate(item, **kwargs):
        lock_free_during_hydrate.append(hub._LOCK.acquire(blocking=False))
        if lock_free_during_hydrate[-1]:
            hub._LOCK.release()
        item.hydrated_at = "2026-08-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)

    hub.refresh_sources()

    assert lock_free_during_hydrate == [True]


def test_ingest_forwards_thought_to_pipeline(hub):
    url = "https://www.instagram.com/reel/steer/"
    hub.queue_add([url])
    received = {}

    def fake_ingest(u, note=""):
        received["note"] = note
        (hub.brain / "sources" / "instagram" / "steer.md").write_text(
            NOTE_TEMPLATE.format(url=u), encoding="utf-8"
        )

    hub.INGEST = fake_ingest
    hub.start_ingest([url], tags=[], thought="make this about touchdesigner")
    _wait_done(hub)
    assert received["note"] == "make this about touchdesigner"


# --- local cover cache (Instagram CDN is hostile to hotlinking) -------------------


def test_cover_for_downloads_once_then_serves_cache(hub, monkeypatch, tmp_path):
    covers = tmp_path / "covers"
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    downloads = []

    def fake_download(url, dest):
        downloads.append(url)
        dest.write_bytes(b"jpegbytes")

    monkeypatch.setattr(hub, "DOWNLOAD_COVER", fake_download)
    hub.queue_add(["https://www.instagram.com/reel/abc/"])
    state = reels.load_state(hub.STATE_PATH)
    state.pending[0].preview_url = "https://scontent.cdninstagram.com/x.jpg"
    reels.save_state(state, hub.STATE_PATH)

    p1 = hub.cover_for("https://www.instagram.com/reel/abc/")
    p2 = hub.cover_for("https://www.instagram.com/reel/abc/")
    assert p1 is not None and p1 == p2
    assert p1.read_bytes() == b"jpegbytes"
    assert downloads == ["https://scontent.cdninstagram.com/x.jpg"]


def test_cover_for_unknown_url_returns_none(hub, monkeypatch, tmp_path):
    monkeypatch.setattr(hub, "COVERS_DIR", tmp_path / "covers")
    assert hub.cover_for("https://www.instagram.com/reel/nope/") is None


def test_cover_for_logs_failures(hub, monkeypatch, tmp_path, caplog):
    covers = tmp_path / "covers"
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    hub.queue_add(["https://www.instagram.com/reel/abc/"])
    state = reels.load_state(hub.STATE_PATH)
    state.pending[0].preview_url = "https://dead.host/i.jpg"
    reels.save_state(state, hub.STATE_PATH)

    def boom(url, dest):
        raise OSError("dns failure")

    monkeypatch.setattr(hub, "DOWNLOAD_COVER", boom)
    with caplog.at_level("WARNING", logger="ytk.hub"):
        assert hub.cover_for("https://www.instagram.com/reel/abc/") is None
    record = caplog.records[0].getMessage()
    assert "https://www.instagram.com/reel/abc/" in record
    assert "dead.host" in record
    assert "OSError" in record


def test_cover_invalidate_unlinks(hub, monkeypatch, tmp_path):
    import hashlib

    covers = tmp_path / "covers"
    covers.mkdir()
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    key = hashlib.sha1(b"https://x/1", usedforsecurity=False).hexdigest()[:20] + ".jpg"
    (covers / key).write_bytes(b"old")
    hub.cover_invalidate("https://x/1")
    assert not (covers / key).exists()


def test_api_cover_serves_and_404s(client, hub, monkeypatch, tmp_path):
    covers = tmp_path / "covers"
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    monkeypatch.setattr(hub, "DOWNLOAD_COVER", lambda url, dest: dest.write_bytes(b"img"))
    hub.queue_add(["https://www.instagram.com/reel/abc/"])
    state = reels.load_state(hub.STATE_PATH)
    state.pending[0].preview_url = "https://scontent.cdninstagram.com/x.jpg"
    reels.save_state(state, hub.STATE_PATH)

    r = client.get("/api/cover", params={"u": "https://www.instagram.com/reel/abc/"})
    assert r.status_code == 200
    assert r.content == b"img"
    assert "max-age" in r.headers.get("cache-control", "")

    r = client.get("/api/cover", params={"u": "https://x/unknown"})
    assert r.status_code == 404


# --- note deletion ----------------------------------------------------------------


@pytest.fixture
def spy_store(monkeypatch):
    """Record store deletions without touching ChromaDB."""
    calls = {"docs": [], "videos": [], "visual": []}
    import ytk.store as store

    monkeypatch.setattr(store, "delete_doc", lambda d: calls["docs"].append(d))
    monkeypatch.setattr(store, "delete_video", lambda v: calls["videos"].append(v))
    monkeypatch.setattr(store, "delete_visual", lambda ids: calls["visual"].append(list(ids)))
    return calls


def _rel(hub, path):
    """Card `path` field: note path relative to the vault root (brain.parent)."""
    return str(path.relative_to(hub.brain.parent))


def test_delete_note_removes_memo_file_and_vector(hub, spy_store):
    memos = hub.brain / "inbox" / "memos"
    memos.mkdir(parents=True)
    note = memos / "2026-07-06-0106-a-memo-abc.md"
    note.write_text("---\nsource: imessage\nroute: action\n---\n\nhi there\n", encoding="utf-8")

    result = hub.delete_note(_rel(hub, note))

    assert not note.exists()
    assert "memo_2026-07-06-0106-a-memo-abc" in spy_store["docs"]
    assert result["file"].endswith("2026-07-06-0106-a-memo-abc.md")


def test_delete_note_removes_youtube_video_and_visual(hub, spy_store):
    yt = hub.brain / "sources" / "youtube"
    yt.mkdir(parents=True)
    note = yt / "some-video.md"
    note.write_text(
        "---\nurl: https://www.youtube.com/watch?v=dQw4w9WgXcQ\ntitle: V\ntype: youtube\n---\n\nbody\n",
        encoding="utf-8",
    )

    hub.delete_note(_rel(hub, note))

    assert not note.exists()
    assert "dQw4w9WgXcQ" in spy_store["videos"]
    assert spy_store["visual"][0] == ["yt:dQw4w9WgXcQ"]


def test_delete_note_removes_instagram_doc_and_visual(hub, spy_store):
    note = hub.brain / "sources" / "instagram" / "someone-abc.md"
    note.write_text(
        NOTE_TEMPLATE.format(url="https://www.instagram.com/reel/abc123/"), encoding="utf-8"
    )

    hub.delete_note(_rel(hub, note))

    assert not note.exists()
    assert "note_sources_instagram_someone-abc" in spy_store["docs"]
    assert spy_store["visual"][0] == ["ig:abc123"]


def test_delete_note_prefers_frontmatter_id(hub, spy_store):
    mem = hub.brain / "inbox" / "memories" / "ytk"
    mem.mkdir(parents=True)
    note = mem / "state.md"
    note.write_text(
        "---\nid: memory_2026_ytk_state_ab12\ntype: memory\n---\n\nstate\n", encoding="utf-8"
    )

    hub.delete_note(_rel(hub, note))

    assert "memory_2026_ytk_state_ab12" in spy_store["docs"]


def test_delete_note_refuses_path_outside_vault(hub, spy_store):
    with pytest.raises(ValueError):
        hub.delete_note("../../../etc/passwd")
    with pytest.raises(ValueError):
        hub.delete_note("/etc/passwd")
    assert spy_store["docs"] == []


def test_delete_note_missing_file_raises(hub, spy_store):
    with pytest.raises(FileNotFoundError):
        hub.delete_note("brain/sources/instagram/ghost.md")


def test_api_delete_note(client, hub, spy_store):
    note = hub.brain / "sources" / "instagram" / "someone-abc.md"
    note.write_text(NOTE_TEMPLATE.format(url="https://x/"), encoding="utf-8")

    r = client.post("/api/note/delete", json={"path": _rel(hub, note)})
    assert r.status_code == 200
    assert r.json()["deleted"] is True
    assert not note.exists()


def test_api_delete_note_outside_vault_400(client, hub, spy_store):
    r = client.post("/api/note/delete", json={"path": "../../etc/passwd"})
    assert r.status_code == 400


def test_garden_api_aggregates_snapshots_without_attach_machinery(client, tmp_path, monkeypatch):
    import json

    import ytk.ui.server as server

    snap = {
        "version": 1,
        "bucket": "visual-craft",
        "embedding_model": "thenlper/gte-small",
        "built": "2026-07-12T20:45:00+00:00",
        "n_notes": 86,
        "params": {"kind": "linkage", "method": "average-cosine", "k_main": 3},
        "stability": {"kind": "temporal", "ari": 0.813, "span_days": 337},
        "nodes": [
            {
                "id": 0,
                "parent": -1,
                "mass": 86,
                "persistence": 0.1,
                "centroid": [0.0] * 384,
                "exemplars": ["a title"],
            },
        ],
        "members": {"some/note.md": 0},
    }
    garden = tmp_path / "garden"
    garden.mkdir()
    (garden / "visual-craft.tree.json").write_text(json.dumps(snap))
    monkeypatch.setattr(server, "_GARDEN_DIR", garden)

    r = client.get("/api/garden")
    assert r.status_code == 200
    data = r.json()
    assert len(data["buckets"]) == 1
    b = data["buckets"][0]
    assert b["bucket"] == "visual-craft"
    assert b["stability"]["ari"] == 0.813
    # attach-time machinery stays server-side
    assert "members" not in b
    assert "centroid" not in b["nodes"][0]
    assert b["nodes"][0]["exemplars"] == ["a title"]


def test_garden_api_404_when_no_snapshots(client, tmp_path, monkeypatch):
    import ytk.ui.server as server

    monkeypatch.setattr(server, "_GARDEN_DIR", tmp_path / "empty")
    assert client.get("/api/garden").status_code == 404


@pytest.fixture
def e7_garden(client, tmp_path, monkeypatch):
    import json

    import ytk.ui.server as server

    garden = tmp_path / "garden"
    garden.mkdir()
    manifest = {
        "version": 2,
        "sha256": "abc",
        "analysis_version": "e7-prereg-2",
        "stimuli": [
            {"id": "s00", "nodes": [], "n_notes": 5, "geometry_seed": 7, "camera_azimuth": 1.2}
        ],
        "trials": [
            {
                "trial": "T1-x-0",
                "task": "semantic-readback",
                "bucket": "x",
                "left": "s00",
                "right": "s00",
                "prompt": "?",
            },
            {
                "trial": "T3-x-0",
                "task": "identification-exploratory",
                "bucket": "x",
                "single": "s00",
                "options": ["x", "y", "z"],
                "prompt": "?",
            },
        ],
    }
    (garden / "e7-manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(server, "_GARDEN_DIR", garden)
    return garden


def test_e7_get_serves_manifest_with_completed_list(client, e7_garden):
    r = client.get("/api/garden/e7")
    assert r.status_code == 200
    data = r.json()
    assert data["sha256"] == "abc"
    assert data["completed"] == []
    client.post(
        "/api/garden/e7/response",
        json={"trial": "T1-x-0", "choice": "left", "confidence": 4, "rt_ms": 2100},
    )
    assert client.get("/api/garden/e7").json()["completed"] == ["T1-x-0"]


def test_e7_post_validates_and_is_idempotent(client, e7_garden):
    import json

    ok = {"trial": "T1-x-0", "choice": "left", "confidence": 4, "rt_ms": 2100}
    assert client.post("/api/garden/e7/response", json=ok).status_code == 200
    # exact duplicate: acknowledged, not re-appended
    dup = client.post("/api/garden/e7/response", json=ok)
    assert dup.status_code == 200 and dup.json().get("duplicate") is True
    # conflicting duplicate: rejected
    conflict = client.post("/api/garden/e7/response", json={**ok, "choice": "right"})
    assert conflict.status_code == 409
    log = (e7_garden / "e7-responses.jsonl").read_text().strip().splitlines()
    assert len(log) == 1 and json.loads(log[0])["choice"] == "left"
    # correctness never echoed anywhere
    assert "answer" not in dup.json() and "correct" not in dup.json()


def test_e7_post_rejects_invalid_trials_choices_and_bounds(client, e7_garden):
    base = {"trial": "T1-x-0", "choice": "left", "confidence": 4, "rt_ms": 100}
    assert client.post("/api/garden/e7/response", json={**base, "trial": "NOPE"}).status_code == 404
    assert client.post("/api/garden/e7/response", json={**base, "choice": "up"}).status_code == 400
    # 3-AFC choices come from the trial's options
    assert (
        client.post(
            "/api/garden/e7/response", json={**base, "trial": "T3-x-0", "choice": "y"}
        ).status_code
        == 200
    )
    assert client.post(
        "/api/garden/e7/response", json={**base, "trial": "T3-x-0", "choice": "left"}
    ).status_code in (400, 409)
    assert client.post("/api/garden/e7/response", json={**base, "confidence": 9}).status_code == 422
    assert client.post("/api/garden/e7/response", json={**base, "rt_ms": -5}).status_code == 422


def test_recs_list_exposes_key_the_status_endpoint_expects(monkeypatch):
    """The store field is canonical_key but the surface contract is `key` —
    set_rec_status takes it back verbatim. When the alias was missing, every
    status click POSTed /api/recs/undefined/status and silently failed."""
    from ytk import recs
    from ytk.ui import hub as hub_mod

    entry = {
        "canonical_key": "tmdb:movie:348",
        "kind": "movie",
        "title": "Alien",
        "sources": [],
        "count": 0,
        "status": None,
    }
    monkeypatch.setattr(recs, "entries", lambda kind=None: [dict(entry)])
    rows = hub_mod.recs_list()
    assert rows[0]["key"] == "tmdb:movie:348"


# --- covers are kept the moment a fresh link arrives, as WebP --------------------


def _cover_key(url: str, ext: str) -> str:
    import hashlib

    return hashlib.sha1(url.encode(), usedforsecurity=False).hexdigest()[:20] + ext


def test_cover_download_encodes_webp(hub, tmp_path, monkeypatch):
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 112), (200, 30, 30)).save(buf, "JPEG")

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: Resp(buf.getvalue()))
    dest = tmp_path / "c.webp"
    hub._download_cover("https://cdn.example/c.jpg", dest)
    with Image.open(dest) as im:
        assert im.format == "WEBP"
        assert im.size == (64, 112)


def test_cover_for_serves_legacy_jpeg_before_downloading(hub, monkeypatch, tmp_path):
    covers = tmp_path / "covers"
    covers.mkdir()
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    url = "https://www.instagram.com/reel/old/"
    (covers / _cover_key(url, ".jpg")).write_bytes(b"legacy")
    monkeypatch.setattr(hub, "DOWNLOAD_COVER", lambda u, d: pytest.fail("downloaded"))
    path = hub.cover_for(url)
    assert path is not None and path.read_bytes() == b"legacy"


def test_cover_invalidate_drops_both_formats(hub, monkeypatch, tmp_path):
    covers = tmp_path / "covers"
    covers.mkdir()
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    for ext in (".jpg", ".webp"):
        (covers / _cover_key("https://x/1", ext)).write_bytes(b"old")
    hub.cover_invalidate("https://x/1")
    assert list(covers.iterdir()) == []


def test_refresh_keeps_covers_of_new_items_while_their_links_are_fresh(hub, monkeypatch, tmp_path):
    covers = tmp_path / "covers"
    monkeypatch.setattr(hub, "COVERS_DIR", covers)
    _quiet_other_sources(hub, monkeypatch)
    monkeypatch.setattr(hub, "IM_FETCH", list)
    monkeypatch.setattr(hub, "TT_PULL", lambda state: 0)
    monkeypatch.setattr(hub.hydrate, "hydrate_item", lambda item, **kw: False)

    state = reels.ReelsState()
    state.pending.append(
        reels.ReelItem(
            url="https://www.tiktok.com/@a/video/1",
            source="tiktok",
            preview_url="https://p16.tiktokcdn.com/fresh.image",
        )
    )
    state.pending.append(reels.ReelItem(url="https://www.tiktok.com/@a/video/2", source="tiktok"))
    reels.save_state(state, hub.STATE_PATH)
    downloads = []

    def fake_download(u, dest):
        downloads.append(u)
        dest.write_bytes(b"webp")

    monkeypatch.setattr(hub, "DOWNLOAD_COVER", fake_download)
    hub.refresh_sources(force=True)

    assert downloads == ["https://p16.tiktokcdn.com/fresh.image"]
    assert (covers / _cover_key("https://www.tiktok.com/@a/video/1", ".webp")).exists()


def test_hydrate_pending_includes_tiktok(hub, monkeypatch):
    seen = []

    def fake_hydrate(item, **kw):
        seen.append(item.url)
        item.hydrated_at = "2026-12-04"
        return False

    monkeypatch.setattr(hub.hydrate, "hydrate_item", fake_hydrate)
    state = reels.ReelsState()
    state.pending.append(reels.ReelItem(url="https://www.tiktok.com/@a/video/1", source="tiktok"))
    state.pending.append(
        reels.ReelItem(url="https://www.instagram.com/reel/x/", source="instagram")
    )
    assert hub.hydrate_pending(state) == 1
    assert seen == ["https://www.tiktok.com/@a/video/1"]


def test_link_expired_reads_instagram_and_tiktok_signatures(hub):
    now = 1_800_000_000
    assert hub.link_expired(f"https://scontent.cdninstagram.com/x.jpg?oe={now - 1:X}", now)
    assert not hub.link_expired(f"https://scontent.cdninstagram.com/x.jpg?oe={now + 60:X}", now)
    assert hub.link_expired(f"https://p16.tiktokcdn.com/c.image?x-expires={now - 1}", now)
    assert not hub.link_expired("https://i.ytimg.com/vi/abc/hqdefault.jpg", now)
    assert not hub.link_expired("https://cdn.example/c.jpg?oe=nothex", now)


@pytest.fixture
def mediapipe_dir(tmp_path, monkeypatch):
    import ytk.ui.server as server

    d = tmp_path / "mediapipe"
    d.mkdir()
    monkeypatch.setattr(server, "_MEDIAPIPE_DIR", d)
    return d


@pytest.mark.parametrize(
    ("name", "media_type"),
    [
        ("vision_wasm_internal.wasm", "application/wasm"),
        ("hand_landmarker.task", "application/octet-stream"),
        ("vision_wasm_internal.js", "text/javascript"),
    ],
)
def test_cloud_mediapipe_serves_allowed_file_with_its_type(client, mediapipe_dir, name, media_type):
    (mediapipe_dir / name).write_bytes(b"bytes")
    r = client.get(f"/api/cloud/mp/{name}")
    assert r.status_code == 200
    assert r.content == b"bytes"
    assert r.headers["content-type"].split(";")[0] == media_type
    assert r.headers["cache-control"] == "no-cache"


def test_cloud_mediapipe_answers_head(client, mediapipe_dir):
    (mediapipe_dir / "face_landmarker.task").write_bytes(b"bytes")
    r = client.head("/api/cloud/mp/face_landmarker.task")
    assert r.status_code == 200
    assert r.headers["content-length"] == "5"
    assert r.content == b""
    assert client.head("/api/cloud/mp/hand_landmarker.task").status_code == 404


def test_cloud_mediapipe_unknown_name_is_404(client, mediapipe_dir):
    (mediapipe_dir / "secret.txt").write_bytes(b"x")
    (mediapipe_dir.parent / "state.json").write_text("{}")
    assert client.get("/api/cloud/mp/secret.txt").status_code == 404
    assert client.get("/api/cloud/mp/..%2Fstate.json").status_code == 404
    assert client.get("/api/cloud/mp/vision_wasm_module_internal.wasm").status_code == 404


def test_cloud_mediapipe_missing_file_says_how_to_fetch(client, mediapipe_dir):
    r = client.get("/api/cloud/mp/hand_landmarker.task")
    assert r.status_code == 404
    assert r.json()["detail"] == "not fetched: run scripts/fetch_mediapipe.py"
