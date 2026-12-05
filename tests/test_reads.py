from __future__ import annotations

import pytest

from ytk import reads, reels

URL = "https://www.instagram.com/reel/ABC123/"


@pytest.fixture(autouse=True)
def _evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("YTK_EVIDENCE", str(tmp_path / "evidence"))


def test_summarize_keeps_caption_author_date_and_cover():
    info = {
        "id": "ABC123",
        "description": "  comment CODE for the repo  ",
        "uploader": "Maker Name",
        "uploader_id": "2815873",
        "channel": "maker",
        "upload_date": "20261201",
        "duration": 31.5,
        "formats": [{"url": "x"}],
        "thumbnail": "https://cdn/thumb.jpg",
    }
    rec = reads.summarize(URL, info)
    assert rec["caption"] == "comment CODE for the repo"
    assert rec["author"] == "maker"
    assert rec["display_name"] == "Maker Name"
    assert rec["upload_date"] == "20261201"
    assert rec["thumbnail"] == "https://cdn/thumb.jpg"
    assert rec["slides"] == 0


def test_summarize_reads_a_carousel_from_its_first_slide():
    info = {
        "_type": "playlist",
        "entries": [
            {"thumbnail": "https://cdn/1.jpg", "description": "cap", "channel": "a"},
            None,
            {"thumbnail": "https://cdn/2.jpg"},
        ],
    }
    rec = reads.summarize(URL, info)
    assert rec["slides"] == 2
    assert rec["thumbnail"] == "https://cdn/1.jpg"
    assert rec["caption"] == "cap"
    assert rec["author"] == "a"


def test_tiktok_handle_is_the_uploader():
    info = {"uploader": "maker", "channel": "Maker Name", "formats": [{}]}
    assert reads.summarize("https://www.tiktok.com/@maker/video/1", info)["author"] == "maker"


def test_save_and_load_round_trip():
    reads.save_read(URL, {"url": URL, "caption": "hi"})
    assert reads.load_read(URL) == {"url": URL, "caption": "hi"}
    assert reads.load_read("https://www.instagram.com/reel/OTHER/") is None


def test_fold_fills_missing_fields_and_never_overwrites():
    reads.save_read(URL, {"caption": "from the read", "author": "maker"})
    empty = reels.ReelItem(url=URL)
    kept = reels.ReelItem(url=URL, text="from the DM", author="someone")
    assert reads.fold_reads([empty, kept]) == 1
    assert (empty.text, empty.author) == ("from the read", "maker")
    assert (kept.text, kept.author) == ("from the DM", "someone")


def test_fold_skips_failed_reads():
    reads.save_error(URL, "post unavailable")
    item = reels.ReelItem(url=URL)
    assert reads.fold_reads([item]) == 0
    assert item.text is None
