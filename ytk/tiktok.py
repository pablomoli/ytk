# pyright: basic
# Not strict-clean yet (#122). Delete these two lines once the module
# passes strict — the list of files carrying them only shrinks.
"""TikTok ingestion via yt-dlp (metadata + video) and faster-whisper (audio)."""

from __future__ import annotations

import json
import re
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Any

import yt_dlp


@dataclass
class TikTokPost:
    url: str
    video_id: str
    username: str
    timestamp: str  # YYYY-MM-DD
    title: str
    description: str
    duration: int  # seconds
    thumbnail_url: str | None = None
    view_count: int | None = None
    like_count: int | None = None
    music: str | None = None
    tags: list[str] = field(default_factory=list)


_VIDEO_URL_RE = re.compile(r"tiktok\.com/(?:@[^/]+/video|t|v)/(\d+|[A-Za-z0-9]+)")

_PHOTO_URL_RE = re.compile(r"tiktok\.com/@[^/]+/photo/\d+")
# Share links say nothing about what they point at until they are followed.
_SHARE_URL_RE = re.compile(r"(?:(?:vm|vt)\.tiktok\.com/|tiktok\.com/t/)")
_PAGE_DATA_RE = re.compile(
    r'<script[^>]*id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.DOTALL
)
# The desktop page of a photo post leaves the slides out of its data; the phone page has them.
_PHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def _page(url: str) -> tuple[str, str]:
    """The address a link lands on and that page's HTML, as a phone sees it."""
    req = urllib.request.Request(url, headers={"User-Agent": _PHONE_UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.geturl(), resp.read().decode("utf-8", "replace")


def _post_data(node: Any) -> dict[str, Any] | None:
    """The post's own record inside the page data: the one holding imagePost."""
    if isinstance(node, dict):
        if isinstance(node.get("imagePost"), dict):
            return node
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _post_data(child)
            if found is not None:
                return found
    return None


def parse_photo_post(html: str) -> dict[str, Any] | None:
    """A photo post's page as the playlist yt-dlp reports for an Instagram
    carousel: one entry per slide, each with its image as the only thumbnail."""
    m = _PAGE_DATA_RE.search(html)
    if m is None:
        return None
    try:
        post = _post_data(json.loads(m.group(1)))
    except json.JSONDecodeError:
        return None
    if post is None:
        return None
    entries: list[dict[str, Any]] = []
    for i, image in enumerate(post["imagePost"].get("images") or []):
        links = (image.get("imageURL") or {}).get("urlList") or []
        if links:
            thumb = {
                "url": links[0],
                "width": image.get("imageWidth"),
                "height": image.get("imageHeight"),
            }
            entries.append({"id": f"{post.get('id')}-{i + 1}", "thumbnails": [thumb]})
    if not entries:
        return None
    author = post.get("author") or {}
    created = int(post.get("createTime") or 0)
    text = "\n\n".join(
        t.strip() for t in (post["imagePost"].get("title"), post.get("desc")) if t and t.strip()
    )
    return {
        "_type": "playlist",
        "id": str(post.get("id") or ""),
        "title": None,
        "uploader": author.get("uniqueId"),
        "description": text or None,
        "upload_date": time.strftime("%Y%m%d", time.gmtime(created)) if created else None,
        "timestamp": created or None,
        "track": (post.get("music") or {}).get("title"),
        "entries": entries,
    }


def photo_post(url: str) -> dict[str, Any] | None:
    """The slides of a TikTok photo post, or None for anything else.

    yt-dlp calls a /photo/ address unsupported, and through the matching
    /video/ address it returns only the post's sound. A video's own address
    is answered without asking the network; a share link has to be followed
    to learn which kind it is."""
    if not (_PHOTO_URL_RE.search(url) or _SHARE_URL_RE.search(url)):
        return None
    try:
        landed, html = _page(url)
    except OSError:
        return None
    if not _PHOTO_URL_RE.search(landed):
        return None
    info = parse_photo_post(html)
    if info is not None:
        info["webpage_url"] = landed.split("?")[0]
    return info


def fetch_tiktok(url: str) -> TikTokPost:
    """Fetch TikTok metadata via yt-dlp (no download).

    Resolves shortlinks (vm.tiktok.com / tiktok.com/t/...) to the canonical
    video automatically. Raises ValueError on extraction failure.
    """
    try:
        # type: ignore on the options dict: the stub package declares a
        # _Params TypedDict that no plain options dict satisfies, while
        # YoutubeDL.__init__ is itself untyped at runtime.
        opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}
        with yt_dlp.YoutubeDL(opts) as ydl:  # type: ignore[reportArgumentType]
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise ValueError(f"yt-dlp failed to extract TikTok URL {url!r}: {exc}") from exc

    entries = info.get("entries")
    if info.get("_type") == "playlist" and entries:
        info = next(iter(entries))

    upload_date = info.get("upload_date", "") or ""
    timestamp = (
        f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}" if len(upload_date) == 8 else ""
    )

    artists = info.get("artists") or []
    track = info.get("track") or info.get("album") or ""
    music = None
    if track and artists:
        music = f"{track} — {', '.join(artists)}"
    elif track:
        music = track

    return TikTokPost(
        url=info.get("webpage_url") or url,
        video_id=str(info.get("id", "")),
        username=info.get("uploader") or info.get("channel") or "",
        timestamp=timestamp,
        title=info.get("title") or "",
        description=info.get("description") or "",
        duration=int(info.get("duration") or 0),
        thumbnail_url=info.get("thumbnail"),
        view_count=info.get("view_count"),
        like_count=info.get("like_count"),
        music=music,
        tags=info.get("tags") or [],
    )


def transcribe_tiktok(url: str, whisper_model: str = "base") -> list[dict]:
    """Download audio and transcribe with faster-whisper. Returns timestamped segments.

    Returns [] if transcription fails or audio is too short.
    """
    from . import transcript as transcript_mod

    try:
        audio_path = transcript_mod._download_audio(url)
    except Exception:
        return []
    return transcript_mod.transcribe_file(audio_path, whisper_model=whisper_model).segments
