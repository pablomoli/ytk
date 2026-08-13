"""Fill a queue item's missing metadata from its URL.

oEmbed for YouTube, Open Graph tags for the general web, the authenticated
instagrapi session for Instagram. Fetchers are injectable so tests never touch
the network.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import date
from html.parser import HTMLParser
from typing import Any

from ytk import reels

_YT_ID_RE = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/)|youtu\.be/)([\w-]{11})")
_UA = {"User-Agent": "Mozilla/5.0"}
_READ_CAP = 512 * 1024
# Instagram's private API flags bursts; this paces a backfill sweep to roughly
# the rate a person scrolling would produce. Matches scripts/backfill_ig_thumbs.
INSTAGRAM_PACING_SECONDS = 4.0


def youtube_video_id(url: str) -> str | None:
    m = _YT_ID_RE.search(url)
    return m.group(1) if m else None


def default_fetch_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read(_READ_CAP).decode("utf-8", "replace"))


def default_fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read(_READ_CAP).decode("utf-8", "replace")


class _HeadParser(HTMLParser):
    """og:/twitter: meta tags plus <title>, first value wins."""

    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._in_title = True
        if tag != "meta":
            return
        a = dict(attrs)
        key = a.get("property") or a.get("name") or ""
        content = a.get("content") or ""
        if key and content and key not in self.meta:
            self.meta[key] = content

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title and not self.title:
            self.title = data.strip()


def _web_fields(html: str) -> dict[str, str | None]:
    p = _HeadParser()
    p.feed(html)
    m = p.meta
    return {
        "title": m.get("og:title") or m.get("twitter:title") or p.title or None,
        "preview_url": m.get("og:image") or m.get("twitter:image") or None,
        "text": m.get("og:description") or m.get("twitter:description") or None,
    }


def instagram_auth_available() -> bool:
    return bool(os.environ.get("INSTAGRAM_SESSIONID", ""))


def fetch_plan(url: str) -> str:
    """What hydrating this url actually costs: 'auth', 'net' or 'none'.

    Callers budget on this. An 'auth' fetch is a paced private-API call on the
    user's own Instagram account and cannot be spent as freely as an oEmbed hit.
    """
    kind = reels.classify_url(url)
    if kind == "instagram":
        return "auth" if instagram_auth_available() else "none"
    if kind == "tiktok":
        return "none"
    if kind == "youtube" or url.startswith("http"):
        return "net"
    return "none"


def default_fetch_instagram(url: str) -> dict[str, str | None]:
    """Caption, handle and cover through the logged-in instagrapi client.

    Deliberately not ytk.instagram.fetch_instagram_auth: that downloads the
    reel's video to a temp file, which is megabytes and seconds per row for
    metadata the media object already carries.
    """
    if not instagram_auth_available():
        return {}
    # instagrapi is untyped; keep its Unknowns from leaking into this module,
    # which is otherwise pyright-strict clean.
    client: Any = reels.get_client(os.environ["INSTAGRAM_SESSIONID"])
    media: Any = client.media_info(client.media_pk_from_url(url))
    time.sleep(INSTAGRAM_PACING_SECONDS)
    thumb = getattr(media, "thumbnail_url", None)
    return {
        "caption": getattr(media, "caption_text", None) or None,
        "author": getattr(getattr(media, "user", None), "username", None),
        "preview_url": str(thumb) if thumb else None,
    }


def _instagram_fields(
    url: str, fetch_instagram: Callable[[str], dict[str, str | None]]
) -> dict[str, str | None]:
    raw = fetch_instagram(url)
    if not raw:
        return {}
    fields: dict[str, str | None] = dict(reels.caption_fields(raw.get("caption")))
    for name in ("author", "preview_url"):
        if raw.get(name):
            fields[name] = raw[name]
    return fields


def _youtube_fields(url: str, fetch_json: Callable[[str], dict[str, Any]]) -> dict[str, str | None]:
    oembed = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": url, "format": "json"}
    )
    data = fetch_json(oembed)
    return {
        "title": data.get("title") or None,
        "author": data.get("author_name") or None,
        "preview_url": data.get("thumbnail_url") or None,
    }


def hydrate_item(
    item: reels.ReelItem,
    *,
    fetch_json: Callable[[str], dict[str, Any]] = default_fetch_json,
    fetch_html: Callable[[str], str] = default_fetch_html,
    fetch_instagram: Callable[[str], dict[str, str | None]] | None = None,
) -> bool:
    """Mutate item in place; return True when preview_url changed."""
    old_preview = item.preview_url
    item.hydrated_at = date.today().isoformat()
    item.hydrate_error = None
    kind = reels.classify_url(item.url)
    # No fetcher exists for tiktok: an unauthenticated GET returns login-page
    # junk and would clobber a signed CDN preview_url. Still stamp hydrated_at
    # so these rows don't eat the backfill budget every cycle. Instagram is not
    # in this branch — it has an authenticated door (see default_fetch_instagram),
    # which returns {} and leaves the row untouched when no session is set.
    if kind == "tiktok":
        return item.preview_url != old_preview
    fields: dict[str, str | None] = {}
    try:
        if kind == "instagram":
            # Resolved here, not as a default argument: a default would bind the
            # function object at import and a monkeypatched stub would be
            # bypassed, sending a test's fetch to the user's real account.
            fields = _instagram_fields(item.url, fetch_instagram or default_fetch_instagram)
        elif kind == "youtube":
            fields = _youtube_fields(item.url, fetch_json)
        elif item.url.startswith("http"):
            fields = _web_fields(fetch_html(item.url))
    except Exception as exc:
        item.hydrate_error = f"{type(exc).__name__}: {exc}"

    vid = youtube_video_id(item.url)
    if vid and not fields.get("preview_url"):
        fields["preview_url"] = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

    for name in ("title", "author", "text"):
        if fields.get(name) and not getattr(item, name):
            setattr(item, name, fields[name])
    if fields.get("preview_url"):
        item.preview_url = fields["preview_url"]
    return item.preview_url != old_preview
