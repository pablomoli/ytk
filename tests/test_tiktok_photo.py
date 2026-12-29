"""TikTok photo posts: yt-dlp cannot read them, so the slides come from the page.
The network is faked at _page (the page) and F._get (the images)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from PIL import Image

from ytk import fetch as F
from ytk import gatherers, tiktok

SHARE = "https://www.tiktok.com/t/ZPabc123/"
LANDED = "https://www.tiktok.com/@maker/photo/7712?_r=1&_t=x"


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("YTK_EVIDENCE", str(tmp_path / "evidence"))
    monkeypatch.setenv("YTK_LEDGER", str(tmp_path / "ledger.db"))
    monkeypatch.setenv("YTK_CAPTURE_LOG", "off")
    return tmp_path


def _html(slides: int = 3, *, desc: str = "what I learned", title: str = "") -> str:
    images = [
        {
            "imageURL": {"urlList": [f"img://{i}/first", f"img://{i}/second"]},
            "imageWidth": 1080,
            "imageHeight": 1350,
        }
        for i in range(1, slides + 1)
    ]
    post = {
        "id": "7712",
        "desc": desc,
        "createTime": 1795629163,
        "author": {"uniqueId": "maker"},
        "music": {"title": "original sound"},
        "imagePost": {"images": images, "title": title},
    }
    data = {"__DEFAULT_SCOPE__": {"webapp.reflow.video.detail": {"itemInfo": {"itemStruct": post}}}}
    return (
        '<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
        + json.dumps(data)
        + "</script></html>"
    )


def _jpeg(url: str) -> bytes:
    assert url.endswith("/first"), url
    buf = io.BytesIO()
    Image.new("RGB", (108, 135), (40 * int(url.split("/")[2]), 80, 120)).save(buf, format="JPEG")
    return buf.getvalue()


def test_the_page_becomes_one_entry_per_slide():
    info = tiktok.parse_photo_post(_html(3, title="Five rules"))
    assert info is not None
    assert (info["_type"], info["id"], info["uploader"]) == ("playlist", "7712", "maker")
    assert info["upload_date"] == "20261125"
    assert info["description"] == "Five rules\n\nwhat I learned"
    assert [e["thumbnails"][0]["url"] for e in info["entries"]] == [
        "img://1/first",
        "img://2/first",
        "img://3/first",
    ]


def test_a_page_without_slides_is_not_a_photo_post():
    assert tiktok.parse_photo_post("<html>nothing here</html>") is None
    assert tiktok.parse_photo_post(_html(0)) is None


def test_a_video_address_never_asks_the_network():
    with patch.object(tiktok, "_page", side_effect=AssertionError("asked")):
        assert tiktok.photo_post("https://www.tiktok.com/@u/video/123") is None


def test_a_share_link_that_lands_on_a_video_is_left_to_yt_dlp():
    landed = "https://www.tiktok.com/@u/video/123?_r=1"
    with patch.object(tiktok, "_page", return_value=(landed, _html(3))):
        assert tiktok.photo_post(SHARE) is None


def test_a_page_that_cannot_be_reached_is_left_to_yt_dlp():
    with patch.object(tiktok, "_page", side_effect=OSError("offline")):
        assert tiktok.photo_post(SHARE) is None


def test_a_photo_post_is_fetched_as_its_slides():
    def no_ydl(opts: dict[str, Any]) -> Any:
        raise AssertionError("yt-dlp cannot read a photo post")

    with (
        patch.object(tiktok, "_page", return_value=(LANDED, _html(3))),
        patch.object(F, "_get", _jpeg),
        patch.object(F, "_ydl", no_ydl),
    ):
        f = F.fetch(SHARE)
        b = f.bundle
        assert [Path(p).name for p in b.frames] == ["slide-01.jpg", "slide-02.jpg", "slide-03.jpg"]
        assert (b.source, b.description, b.caption) == ("tiktok", "what I learned", None)
        assert (b.uploader, b.upload_date, b.media_id) == ("maker", "20261125", "7712")
        assert (b.transcript, b.gaps) == ([], [])
        assert b.sheet and Path(b.sheet).is_file()
        assert f.meta["slides_complete"] is True
        assert F.adoptable_bundle(SHARE) is not None
        assert "Slides: 3" in F.render(f).split("\n\n")[0]


def test_the_loop_reads_a_photo_post_through_the_fetch_layer():
    with (
        patch.object(tiktok, "_page", return_value=(LANDED, _html(2))),
        patch.object(F, "_get", _jpeg),
        patch.object(gatherers, "fetch_tiktok", side_effect=AssertionError("yt-dlp path")),
    ):
        b = gatherers.gather_tiktok(SHARE, None)
    assert (b.source, len(b.frames)) == ("tiktok", 2)
