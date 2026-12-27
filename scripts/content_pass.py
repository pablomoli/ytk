"""The content pass, Mac side: pick items, download them whole, ship to a GPU box, bring results back.

    uv run python scripts/content_pass.py pick [--tiktok 25] [--instagram 25] [--seed 0] [--extend]
    uv run python scripts/content_pass.py download [--source tiktok|instagram] [--all] [--retry]
    uv run python scripts/content_pass.py prepare [--workers 2]
    uv run python scripts/content_pass.py push  <ssh-host> <ssh-port> [--all | --new]
    uv run python scripts/content_pass.py pull  <ssh-host> <ssh-port>
    uv run python scripts/content_pass.py report
    uv run python scripts/content_pass.py run   <ssh-host> <ssh-port>

`run` takes new TikTok saves all the way to /words: sync favorites, download,
prepare, push only what has no vectors or views, run both GPU halves on the box,
pull, check, restart the hub. The box is a pod with public SSH as root (RunPod
secure cloud; community pods may have none) and about 100 GB of disk.

Items stage under ~/.ytk/content/<key>/ (key = the fetch layer's cache key):
video.*, read.json mirror, and after pull the GPU outputs. The download is the
item's read too, so it also saves read.json for the hub to fold. The GPU half
is scripts/content_gpu.py; it never sees cookies, only files.

--all walks the whole pending queue newest-first instead of the manifest. That
one request per post is also its read: caption, author, date, cover, the video
as served, and carousel or photo slides as WebP. ~/.ytk/content may be a link
to an external drive.
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, cast

import frame_views  # the sibling script; run as a script, its folder is on the path

from ytk import reads, reels
from ytk.fetch import cache_key, zen_profile
from ytk.ui import hub

CONTENT = Path.home() / ".ytk" / "content"
MANIFEST = CONTENT / "manifest.json"
REMOTE = "/workspace/content"
# Never below 1080p where the source has it: best video + best audio, merged.
FORMAT = "bv*+ba/b"


def _is_any_post(url: str) -> bool:
    kind = reels.classify_url(url)
    if kind == "instagram":
        return any(p in url for p in ("/reel/", "/reels/", "/p/", "/tv/"))
    return kind == "tiktok" and "/video/" in url


def _queue_posts() -> list[dict[str, Any]]:
    # The queue is oldest-first; the sweep runs newest-first.
    return [
        {"url": i.url, "source": reels.classify_url(i.url), "key": cache_key(i.url)}
        for i in reversed(hub.queue_items())
        if _is_any_post(i.url)
    ]


def _done(d: Path) -> bool:
    return (d / "download.json").exists() or any(d.glob("video*")) or any(d.glob("audio.*"))


def _is_video_post(url: str) -> bool:
    kind = reels.classify_url(url)
    if kind == "tiktok":
        return "/video/" in url
    if kind == "instagram":
        return "/reel/" in url or "/reels/" in url
    return False


def pick(n_tiktok: int, n_instagram: int, seed: int, extend: bool) -> int:
    """Sample video posts; --extend appends that many more videos per source to the manifest."""
    rng = random.Random(seed)
    pool = [i for i in hub.queue_items() if _is_video_post(i.url)]
    chosen: list[dict[str, Any]] = _manifest() if extend and MANIFEST.exists() else []
    taken = {c["url"] for c in chosen}
    for kind, n in (("tiktok", n_tiktok), ("instagram", n_instagram)):
        urls = [i.url for i in pool if reels.classify_url(i.url) == kind and i.url not in taken]
        for url in rng.sample(urls, min(n, len(urls))):
            chosen.append({"url": url, "source": kind, "key": cache_key(url)})
    CONTENT.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(chosen, indent=1))
    print(f"manifest holds {len(chosen)} items: {MANIFEST}", flush=True)
    return 0


def _manifest() -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], json.loads(MANIFEST.read_text()))


def _has_video_stream(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_name"]
        + ["-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    ).stdout
    return bool(out.strip())


def _save_slides(d: Path, info: dict[str, Any]) -> int:
    """Picture slides of a carousel or photo post, as WebP; video slides came down with yt-dlp."""
    entries = [e for e in cast(list[dict[str, Any]], info.get("entries") or []) if e]
    if not entries and not info.get("formats"):
        entries = [info]
    n = 0
    for k, e in enumerate(entries, 1):
        if e.get("formats") or not e.get("thumbnail"):
            continue
        try:
            hub.DOWNLOAD_COVER(e["thumbnail"], d / f"slide-{k}.webp")
            n += 1
        except Exception as exc:
            print(f"  slide {k} failed: {type(exc).__name__}", flush=True)
    return n


def _tiktok_slides(ydl: Any, url: str, d: Path) -> int:
    """A TikTok photo post's pictures, from its page data: yt-dlp keeps only the soundtrack."""
    vid = url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    data = cast(
        dict[str, Any], ydl.get_info_extractor("TikTok")._extract_web_data_and_status(url, vid)[0]
    )
    post = cast(dict[str, Any], data.get("imagePost") or {})
    images = cast(list[dict[str, Any]], post.get("images") or [])
    n = 0
    for k, im in enumerate(images, 1):
        # urlList holds CDN mirrors of the same picture.
        mirrors = cast(dict[str, Any], im.get("imageURL") or {})
        for src in cast(list[str], mirrors.get("urlList") or []):
            try:
                hub.DOWNLOAD_COVER(src, d / f"slide-{k}.webp")
                n += 1
                break
            except Exception as exc:
                print(f"  slide {k} mirror failed: {type(exc).__name__}", flush=True)
    return n


def _tiktok_cookiefile(dest: Path) -> Path:
    """The Zen session as a Netscape cookie file; read through the -wal, which yt-dlp skips."""
    from ytk.tiktok_fav import load_tiktok_cookies, zen_cookie_db

    lines = ["# Netscape HTTP Cookie File"]
    for c in cast(list[dict[str, Any]], load_tiktok_cookies(zen_cookie_db())):
        dom = c.get("domain", "")
        exp = int(c.get("expires", -1))
        lines.append(
            "\t".join(
                [
                    dom,
                    "TRUE" if dom.startswith(".") else "FALSE",
                    c.get("path", "/"),
                    "TRUE" if c.get("secure") else "FALSE",
                    str(max(exp, 0)),
                    c.get("name", ""),
                    c.get("value", ""),
                ]
            )
        )
    dest.write_text("\n".join(lines) + "\n")
    dest.chmod(0o600)
    return dest


def _download_one(item: dict[str, Any], opts: dict[str, Any]) -> dict[str, Any]:
    import yt_dlp

    d = CONTENT / item["key"]
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    with yt_dlp.YoutubeDL(
        cast(
            Any,
            {
                "quiet": True,
                "no_warnings": True,
                "noprogress": True,
                "format": FORMAT,
                "merge_output_format": "mp4",
                # A photo post or picture slide has no formats: keep its info, fetch its image.
                "ignore_no_formats_error": True,
                "outtmpl": str(d / "video%(playlist_index&-{}|)s.%(ext)s"),
            }
            | opts,
        )
    ) as ydl:
        # One page request; then only CDN fetches for the video slides it listed.
        info = cast(dict[str, Any], ydl.extract_info(item["url"], download=False))
        entries = cast(list[dict[str, Any]], info.get("entries") or [])
        for k, e in enumerate(entries, 1):
            if e and e.get("formats"):
                ydl.process_ie_result(cast(Any, e | {"playlist_index": k}), download=True)
        if not entries and info.get("formats"):
            ydl.process_ie_result(cast(Any, info), download=True)
        slides = _save_slides(d, info)
        videos = sorted(p for p in d.glob("video*") if p.suffix != ".json")
        photo = len(videos) == 1 and not slides and not _has_video_stream(videos[0])
        if photo:
            # A TikTok photo post downloads as its soundtrack; the pictures take one more request.
            videos = [videos[0].rename(d / f"audio{videos[0].suffix}")]
            slides = _tiktok_slides(ydl, item["url"], d)
    rec: dict[str, Any] = reads.summarize(item["url"], info)
    if photo:
        rec["slides"] = slides
    reads.save_read(item["url"], rec)
    (d / "read.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    if rec["thumbnail"] and not hub.has_cover(item["url"]):
        hub.fetch_cover(item["url"], rec["thumbnail"])
    media = [*videos, *d.glob("slide-*.webp")]
    return {
        "seconds": round(time.monotonic() - t0, 1),
        "bytes": sum(p.stat().st_size for p in media),
        "videos": 0 if photo else len(videos),
        "slides": slides,
        "height": info.get("height"),
        "vcodec": info.get("vcodec"),
        "photo": photo,
    }


def _photo_slides_only(item: dict[str, Any], opts: dict[str, Any]) -> dict[str, Any]:
    """A photo post set aside before the slides path: keep its read and soundtrack, add pictures."""
    import yt_dlp

    d = CONTENT / item["key"]
    t0 = time.monotonic()
    with yt_dlp.YoutubeDL(cast(Any, {"quiet": True, "no_warnings": True} | opts)) as ydl:
        slides = _tiktok_slides(ydl, item["url"], d)
    stats = _json(d / "download.json") | {
        "slides": slides,
        "seconds": round(time.monotonic() - t0, 1),
        "bytes": sum(p.stat().st_size for p in [*d.glob("audio.*"), *d.glob("slide-*.webp")]),
    }
    rec = _json(d / "read.json") | {"slides": slides}
    reads.save_read(item["url"], rec)
    (d / "read.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    return stats


def _needs_retry(d: Path) -> bool:
    """Failed downloads, and photo posts saved before their pictures could be."""
    rec = _json(d / "download.json")
    return bool(rec.get("error")) or (bool(rec.get("photo")) and not rec.get("slides"))


def download(source: str | None, everything: bool = False, retry: bool = False) -> int:
    if retry:
        return _retry(source)
    pool = _queue_posts() if everything else _manifest()
    items = [i for i in pool if (source is None or i["source"] == source)]
    items = [i for i in items if not _done(CONTENT / i["key"])]
    print(f"{len(items)} posts to fetch into {CONTENT.resolve()}", flush=True)
    profile = zen_profile()
    misses = 0
    t_start = time.monotonic()
    for n, item in enumerate(items, 1):
        d = CONTENT / item["key"]
        opts: dict[str, Any] = {}
        if item["source"] == "instagram":
            if profile is None:
                print("no Zen profile found", flush=True)
                return 1
            # Browser cookies, never an instagrapi login (the 2026-08-14 automation flag).
            opts["cookiesfrombrowser"] = ("firefox", str(profile), None, None)
        try:
            stats = _download_one(item, opts)
            (d / "download.json").write_text(json.dumps(stats))
            status = (
                f"ok {stats['bytes'] / 1e6:.1f} MB {stats['videos']}v {stats['slides']}s "
                f"{stats['height']}p {stats['seconds']} s"
            )
            if stats["photo"]:
                status = "photo post, set aside"
            misses = 0
        except Exception as exc:
            msg = f"{type(exc).__name__}: {str(exc)[:200]}"
            reads.save_error(item["url"], msg)
            d.mkdir(parents=True, exist_ok=True)
            (d / "download.json").write_text(json.dumps({"error": msg}))
            status = f"error {msg[:120]}"
            misses += 1
        left = (time.monotonic() - t_start) / n * (len(items) - n) / 60
        print(f"[{n}/{len(items)}] {status}  {item['url']}  ({left:.0f} min left)", flush=True)
        if item["source"] == "instagram":
            if misses >= 2:
                print("two misses in a row: stopping (Instagram rule)", flush=True)
                return 1
            time.sleep(random.uniform(12, 22))
        else:
            time.sleep(random.uniform(2, 5))
    return 0


def _retry(source: str | None) -> int:
    """Second try for failures and picture-less photo posts; TikTok now with the Zen login."""
    import tempfile

    items = [
        i
        for i in _queue_posts()
        if (source is None or i["source"] == source) and _needs_retry(CONTENT / i["key"])
    ]
    print(f"{len(items)} posts to retry", flush=True)
    profile = zen_profile()
    misses = 0
    with tempfile.TemporaryDirectory() as tmp:
        jar = _tiktok_cookiefile(Path(tmp) / "tiktok.txt")
        for n, item in enumerate(items, 1):
            d = CONTENT / item["key"]
            if item["source"] == "instagram":
                if profile is None:
                    print("no Zen profile found", flush=True)
                    return 1
                opts: dict[str, Any] = {"cookiesfrombrowser": ("firefox", str(profile), None, None)}
            else:
                opts = {"cookiefile": str(jar)}
            was = _json(d / "download.json")
            try:
                if was.get("photo"):
                    stats = _photo_slides_only(item, opts)
                else:
                    stats = _download_one(item, opts)
                (d / "download.json").write_text(json.dumps(stats))
                status = (
                    f"ok {stats['bytes'] / 1e6:.1f} MB {stats.get('videos', 0)}v {stats['slides']}s"
                )
                misses = 0
            except Exception as exc:
                msg = f"{type(exc).__name__}: {str(exc)[:200]}"
                (d / "download.json").write_text(json.dumps(was | {"error": msg, "retried": True}))
                if not was.get("photo"):
                    reads.save_error(item["url"], msg)
                status = f"error {msg[:120]}"
                misses += 1
            print(f"[{n}/{len(items)}] {status}  {item['url']}", flush=True)
            if item["source"] == "instagram":
                if misses >= 2:
                    print("two misses in a row: stopping (Instagram rule)", flush=True)
                    return 1
                time.sleep(random.uniform(12, 22))
            else:
                time.sleep(random.uniform(2, 5))
    return 0


FRAMES_MAX = 6
FRAME_HEIGHT = 1280


def _media(d: Path) -> tuple[list[Path], list[Path], Path | None]:
    """(videos, picture slides, soundtrack-only file) of one downloaded post."""
    videos = sorted(p for p in d.glob("video*") if p.suffix == ".mp4" or p.suffix == ".webm")
    slides = sorted(d.glob("slide-*.webp"), key=lambda p: int(p.stem.split("-")[1]))
    audio = next(iter(sorted(d.glob("audio.*"))), None)
    return videos, slides, audio


def _probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0"]
        + [str(path)],
        capture_output=True,
        text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def _keyframes(video: Path) -> list[float]:
    """Keyframe times from the packet index, with no decoding."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0"]
        + ["-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", str(video)],
        capture_output=True,
        text=True,
    ).stdout
    times: list[float] = []
    for line in out.splitlines():
        t, _, flags = line.partition(",")
        if "K" in flags and t not in ("", "N/A"):
            times.append(float(t))
    return sorted(times)


def _prepare_one(d: Path) -> dict[str, Any]:
    """Frames and 16 kHz speech audio, so the rented card only runs models and the video stays here."""
    from PIL import Image

    t0 = time.monotonic()
    videos, slides, audio = _media(d)
    fdir = d / "frames"
    fdir.mkdir(exist_ok=True)
    for old in fdir.glob("f-*.jpg"):
        old.unlink()
    n = 0
    for sp in slides[:FRAMES_MAX]:
        with Image.open(sp) as im:
            im = im.convert("RGB")
            if im.height > FRAME_HEIGHT:
                im = im.resize((round(im.width * FRAME_HEIGHT / im.height), FRAME_HEIGHT))
            im.save(fdir / f"f-{n}.jpg", "JPEG", quality=90)
        n += 1
    if videos and n < FRAMES_MAX:
        dur = _probe_duration(videos[0])
        want = min(FRAMES_MAX - n, max(3, min(FRAMES_MAX, int(dur // 6) or 3)))
        keys = _keyframes(videos[0])
        if len(keys) >= 3:
            # Keyframes decode alone: 0.26 s a grab against 1.7 s for a mid-GOP time in HEVC.
            stamps = [keys[int((k + 0.5) * len(keys) / want)] for k in range(min(want, len(keys)))]
            pre = ["-skip_frame", "nokey"]
        else:
            stamps = [dur * (k + 0.5) / want for k in range(want)]
            pre = []
        for k, ts in enumerate(stamps):

            def grab(at: float, flags: list[str]) -> bool:
                cmd = ["ffmpeg", "-v", "error", *flags, "-ss", f"{at:.3f}", "-i", str(videos[0])]
                cmd += ["-frames:v", "1", "-vf", f"scale=-2:'min({FRAME_HEIGHT},ih)'", "-q:v", "3"]
                out = fdir / f"f-{n}.jpg"
                r = subprocess.run([*cmd, "-y", str(out)], capture_output=True)
                return r.returncode == 0 and out.exists()

            # About 3% of keyframe-only grabs open no encoder: decode that spot in full. A last
            # keyframe within a frame of the end yields nothing: fall back to even spacing.
            if grab(ts, pre) or grab(ts, []) or grab(dur * (k + 0.5) / max(len(stamps), 1), []):
                n += 1
    src = videos[0] if videos else audio
    has_audio = False
    if src is not None:
        out = d / "audio16k.ogg"
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000"]
            # Photo posts carry whole songs; three minutes covers any spoken part.
            + ["-t", "180", "-c:a", "libopus", "-b:a", "24k", str(out)],
            capture_output=True,
        )
        # A post with no audio track is not a failure: it gets an empty transcript.
        has_audio = r.returncode == 0 and out.exists() and out.stat().st_size > 0
        if not has_audio:
            out.unlink(missing_ok=True)
    rec = {"frames": n, "audio": has_audio, "seconds": round(time.monotonic() - t0, 1)}
    (d / "prepared.json").write_text(json.dumps(rec))
    return rec


def _prepared(d: Path) -> bool:
    """Prepared, and no media arrived after it (a retry can add slides to a prepared post)."""
    rec = d / "prepared.json"
    if not rec.exists():
        return False
    videos, slides, audio = _media(d)
    newest = max(
        (p.stat().st_mtime for p in [*videos, *slides, *([audio] if audio else [])]), default=0
    )
    return newest <= rec.stat().st_mtime


def prepare(workers: int) -> int:
    from concurrent.futures import ThreadPoolExecutor

    todo = [
        d
        for d in sorted(CONTENT.iterdir())
        if d.is_dir()
        and not _prepared(d)
        and (d / "download.json").exists()
        and not _json(d / "download.json").get("error")
    ]
    print(f"{len(todo)} posts to prepare", flush=True)
    t_start = time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        futs = {pool.submit(_prepare_one, d): d for d in todo}
        for n, fut in enumerate(futs, 1):
            d = futs[fut]
            try:
                rec = fut.result()
                status = f"{rec['frames']} frames, audio {rec['audio']}"
            except Exception as exc:
                status = f"error {type(exc).__name__}: {str(exc)[:120]}"
            if n % 50 == 0 or status.startswith("error"):
                left = (time.monotonic() - t_start) / n * (len(todo) - n) / 60
                print(f"[{n}/{len(todo)}] {status}  {d.name}  ({left:.0f} min left)", flush=True)
    print("prepare done", flush=True)
    return 0


def _ssh(host: str, port: str) -> list[str]:
    return ["ssh", "-p", port, "-o", "StrictHostKeyChecking=accept-new", f"root@{host}"]


def push(host: str, port: str, everything: bool = False, new: bool = False) -> int:
    here = Path(__file__).parent
    ssh = " ".join(_ssh(host, port)[:-1])
    subprocess.run([*_ssh(host, port), f"mkdir -p {REMOTE}/items"], check=True)
    if everything or new:
        # A fresh box would redo every post and pull back new, different vectors for all of them.
        keys = [
            p.parent.name
            for p in CONTENT.glob("*/prepared.json")
            if not (new and (p.parent / "vectors.npz").exists())
        ]
        # Prepared inputs only: frames, speech audio and the read; videos stay on the drive.
        src = [f"{CONTENT}/"] if everything else [str(CONTENT / k) for k in keys]
        if not src:
            print("no posts without vectors", flush=True)
            return 0
        subprocess.run(
            ["rsync", "-a", "-m", "--exclude=._*", "--include=*/", "--include=frames/***"]
            + ["--include=audio16k.ogg", "--include=read.json", "--include=prepared.json"]
            + ["--exclude=*", "-e", ssh, *src, f"root@{host}:{REMOTE}/items/"],
            check=True,
        )
        n = len(keys)
    else:
        keys = [i["key"] for i in _manifest() if any((CONTENT / i["key"]).glob("video.*"))]
        srcs = [str(CONTENT / k) for k in keys]
        # exFAT drives grow macOS ._ sidecar files beside everything.
        subprocess.run(
            ["rsync", "-a", "--exclude=._*", "-e", ssh, *srcs, f"root@{host}:{REMOTE}/items/"],
            check=True,
        )
        n = len(keys)
    subprocess.run(
        ["rsync", "-a", "-e", ssh, str(here / "content_gpu.py"), str(here / "content_gpu_setup.sh")]
        + [f"root@{host}:{REMOTE}/"],
        check=True,
    )
    print(f"pushed {n} items to {host}:{REMOTE}", flush=True)
    return 0


def pull(host: str, port: str) -> int:
    ssh = " ".join(_ssh(host, port)[:-1])
    # Outputs only: the videos already live here, the AV1 copies come back for measuring.
    subprocess.run(
        [
            "rsync",
            "-a",
            "--exclude=video*",
            "--exclude=frames/",
            "--exclude=audio16k.ogg",
            "--exclude=._*",
            "-e",
            ssh,
            f"root@{host}:{REMOTE}/items/",
            f"{CONTENT}/",
        ],
        check=True,
    )
    subprocess.run(
        ["rsync", "-a", "-e", ssh, f"root@{host}:{REMOTE}/summary.json", f"{CONTENT}/"],
        check=True,
    )
    print(f"pulled results into {CONTENT}", flush=True)
    return 0


# Both halves skip finished posts, so a rerun after a failure redoes only what is missing.
# The model cache is cleared between them: Qwen3-VL plus DINOv3 (27 GB) overflowed a 70 GB disk.
GPU_RUN = (
    "cd /workspace/content && { [ -f env.sh ] || bash content_gpu_setup.sh; } && . ./env.sh"
    " && python content_gpu.py && rm -rf ~/.cache/huggingface/hub ~/.cache/huggingface/xet"
    " && cd /workspace/fv && { [ -f env.sh ] || bash frame_views_setup.sh; } && . ./env.sh"
    " && python frame_views_gpu.py --root /workspace/content"
)


def _usable() -> tuple[int, list[str]]:
    """Posts /words can read, and prepared posts still missing vectors or a view."""
    ok, missing = 0, list[str]()
    for p in CONTENT.glob("*/prepared.json"):
        d = p.parent
        if (d / "vectors.npz").exists() and all(
            (d / "views" / f"{m}.npz").exists() for m in frame_views.MODELS
        ):
            ok += 1
        elif any((d / "frames").glob("f-*.jpg")) or any(d.glob("slide-*.webp")):
            missing.append(d.name)
    return ok, missing


def run(host: str, port: str) -> int:
    before, _ = _usable()
    subprocess.run(["ytk", "tiktok-sync"], check=True)
    download("tiktok", everything=True)
    prepare(workers=2)
    if not _usable()[1]:
        print(f"nothing new: /words already reads all {before} posts", flush=True)
        return 0
    push(host, port, new=True)
    frame_views.push(host, port, new=True)
    subprocess.run(["ssh", "-t", *_ssh(host, port)[1:], GPU_RUN], check=True)
    pull(host, port)
    frame_views.pull(host, port)
    after, missing = _usable()
    print(f"/words can read {after} posts, {after - before} new", flush=True)
    if missing:
        print(f"{len(missing)} posts still lack vectors or a view, rerun to retry: {missing[:10]}")
    subprocess.run(["ytk", "ui", "restart"], check=True)
    return 1 if missing else 0


def _json(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text())) if path.exists() else {}


def report() -> int:
    rows: list[tuple[str, int, int]] = []
    for item in _manifest():
        d = CONTENT / item["key"]
        av1 = d / "video.av1.mp4"
        served = int(_json(d / "download.json").get("bytes", 0))
        rows.append((item["source"], served, av1.stat().st_size if av1.exists() else 0))
    for kind in ("tiktok", "instagram"):
        sub = [r for r in rows if r[0] == kind and r[1]]
        if not sub:
            continue
        served_mb = sum(r[1] for r in sub) / len(sub) / 1e6
        av1s = [r[2] for r in sub if r[2]]
        av1_mb = sum(av1s) / len(av1s) / 1e6 if av1s else float("nan")
        print(f"{kind}: n={len(sub)} served {served_mb:.1f} MB/item, AV1 {av1_mb:.1f} MB/item")
    summary = CONTENT / "summary.json"
    if summary.exists():
        print(summary.read_text())
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--tiktok", type=int, default=25)
    p.add_argument("--instagram", type=int, default=25)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--extend", action="store_true")
    p = sub.add_parser("download")
    p.add_argument("--source", choices=["tiktok", "instagram"])
    p.add_argument("--all", action="store_true", dest="everything")
    p.add_argument("--retry", action="store_true")
    for name in ("push", "pull"):
        p = sub.add_parser(name)
        p.add_argument("host")
        p.add_argument("port")
        if name == "push":
            p.add_argument("--all", action="store_true", dest="everything")
            p.add_argument("--new", action="store_true", help="only posts without vectors yet")
    p = sub.add_parser("prepare")
    p.add_argument("--workers", type=int, default=2)
    sub.add_parser("report")
    p = sub.add_parser("run")
    p.add_argument("host")
    p.add_argument("port")
    a = ap.parse_args(argv)
    if a.cmd == "pick":
        return pick(a.tiktok, a.instagram, a.seed, a.extend)
    if a.cmd == "download":
        return download(a.source, a.everything, a.retry)
    if a.cmd == "push":
        return push(a.host, a.port, a.everything, a.new)
    if a.cmd == "prepare":
        return prepare(a.workers)
    if a.cmd == "pull":
        return pull(a.host, a.port)
    if a.cmd == "run":
        return run(a.host, a.port)
    return report()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
