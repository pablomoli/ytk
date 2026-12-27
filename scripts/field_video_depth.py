"""Depth for every frame of the saved videos, so a playing post on /field stands out as it moves.

Runs on a GPU machine with ffmpeg, torch and a checkout of Video-Depth-Anything:

    python field_video_depth.py <videos dir> <out dir> [encoder] [input size] [part/parts]

Several copies can share one GPU, each taking its own part of the list (0/3, 1/3, 2/3): reading
and writing the video costs more than the model does, and that work runs side by side.

<videos dir> holds <post>.mp4 or <post>/video.mp4; <out dir> gets <post>.mp4 at the same pace and sound, twice as
wide: the picture on the left, its depth (near is bright) on the right. One file keeps the two
in step. Finished posts are skipped, so a stopped run picks up where it left off.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

LONG = 512  # long side of the picture half
PACE = 30  # frames a second kept, at most
EVERY = 3  # depth is read on every third frame and blended across the two between
FLAT = (0.25, 0.8)  # spread of near over far: below the first is flat, above the second is full
LONGEST = 180  # seconds; a longer video is left to the page's stand-in relief
SPAN = 1800  # frames read at a time: bounds memory on long videos
CONFIGS = {
    "vits": {"encoder": "vits", "features": 64, "out_channels": [48, 96, 192, 384]},
    "vitl": {"encoder": "vitl", "features": 256, "out_channels": [256, 512, 1024, 1024]},
}


def probe(src: Path) -> tuple[int, int, float, bool, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(src)],
        capture_output=True,
        check=True,
    ).stdout
    streams = json.loads(out)["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    seconds = float(v.get("duration") or 0)
    num, den = v["avg_frame_rate"].split("/")
    w, h = int(v["width"]), int(v["height"])
    # phones store upright video sideways with a turn recorded beside it
    turn = next((abs(int(d.get("rotation", 0))) for d in v.get("side_data_list", [])), 0)
    if turn in (90, 270):
        w, h = h, w
    pace = float(num) / float(den) if float(den) else 30.0
    return w, h, pace, any(s["codec_type"] == "audio" for s in streams), seconds


def one(model, src: Path, dst: Path, size: int, spreads: list[float]) -> int:
    w0, h0, pace0, sound, seconds = probe(src)
    if seconds > LONGEST:
        return 0
    k = LONG / max(w0, h0)
    w, h = max(2, round(w0 * k / 2) * 2), max(2, round(h0 * k / 2) * 2)
    pace = min(PACE, pace0 if pace0 > 1 else 30.0)
    read = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"scale={w}:{h},fps={pace}"]
        + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    tmp = dst.with_suffix(".part.mp4")
    write = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24"]
        + ["-s", f"{2 * w}x{h}", "-r", str(pace), "-i", "-"]
        + (
            ["-i", str(src), "-map", "0:v", "-map", "1:a", "-af", "apad"]
            + ["-c:a", "aac", "-b:a", "96k"]
            if sound
            else []
        )
        + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
        + ["-shortest", "-movflags", "+faststart", str(tmp)],
        stdin=subprocess.PIPE,
    )
    assert read.stdout and write.stdin
    total = 0
    span: list[float] | None = None
    while True:
        raw = read.stdout.read(SPAN * w * h * 3)
        n = len(raw) // (w * h * 3)
        if n == 0:
            break
        frames = np.frombuffer(raw[: n * w * h * 3], np.uint8).reshape(n, h, w, 3)
        depth, _ = model.infer_video_depth(
            frames[::EVERY], pace / EVERY, input_size=size, device="cuda"
        )
        # each frame is stretched to its own near and far, which are eased over time so the
        # relief does not pump, and let go at once when the shot changes
        flat = depth.reshape(len(depth), -1)[:, ::5]
        near_far = np.percentile(flat, [2, 98], axis=1).T
        gray = np.empty(depth.shape, np.uint8)
        for j, (a, b) in enumerate(near_far):
            if span is None or abs(a - span[0]) + abs(b - span[1]) > 0.5 * (span[1] - span[0]):
                span = [a, b]
            else:
                span = [span[0] + 0.15 * (a - span[0]), span[1] + 0.15 * (b - span[1])]
            # a flat thing (a slide, a screen recording) has almost no spread between near and
            # far: stretched in full it would bulge, so it keeps only as much relief as it has
            spread = (span[1] - span[0]) / max(0.5 * (span[1] + span[0]), 1e-6)
            keep = float(np.clip((spread - FLAT[0]) / (FLAT[1] - FLAT[0]), 0, 1))
            spreads.append(spread)
            unit = np.clip((depth[j] - span[0]) / max(span[1] - span[0], 1e-6), 0, 1)
            gray[j] = (0.5 + (unit - 0.5) * keep) * 255
        at = np.arange(n) / EVERY
        first = np.floor(at).astype(int)
        after = np.minimum(first + 1, len(gray) - 1)
        mix = (at - first).astype(np.float32)[:, None, None]
        gray = (gray[first] * (1 - mix) + gray[after] * mix).astype(np.uint8)
        both = np.concatenate([frames, np.repeat(gray[..., None], 3, axis=3)], axis=2)
        write.stdin.write(both.tobytes())
        total += n
    write.stdin.close()
    # a decoder that died partway would otherwise publish a short video that a rerun skips
    if read.wait() != 0 or write.wait() != 0 or total == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("decode or encode failed")
    tmp.rename(dst)
    return total


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    encoder = sys.argv[3] if len(sys.argv) > 3 else "vitl"
    size = int(sys.argv[4]) if len(sys.argv) > 4 else 196
    part, parts = (int(x) for x in (sys.argv[5] if len(sys.argv) > 5 else "0/1").split("/"))
    repo = Path("Video-Depth-Anything").resolve()
    sys.path.insert(0, str(repo))
    import torch
    from video_depth_anything.video_depth import (
        VideoDepthAnything,  # type: ignore[import-not-found]
    )

    model = VideoDepthAnything(**CONFIGS[encoder])
    weights = repo / "checkpoints" / f"video_depth_anything_{encoder}.pth"
    model.load_state_dict(torch.load(weights, map_location="cpu"), strict=True)
    model = model.to("cuda").eval()
    out.mkdir(parents=True, exist_ok=True)
    # either <post>.mp4, or the content folder's own <post>/video.mp4
    videos = sorted((v.stem, v) for v in src.glob("*.mp4")) or sorted(
        (v.parent.name, v) for v in src.glob("*/video.mp4")
    )
    todo = [(k, v) for k, v in videos[part::parts] if not (out / f"{k}.mp4").exists()]
    size_left = sum(v.stat().st_size for _, v in todo)
    print(
        f"{len(videos) - len(todo)} done already, {len(todo)} to go, {size_left / 1e9:.1f} GB",
        flush=True,
    )
    t, done, frames, failed = time.perf_counter(), 0, 0, 0
    for i, (k, v) in enumerate(todo):
        try:
            spreads: list[float] = []
            frames += one(model, v, out / f"{k}.mp4", size, spreads)
            print(f"  spread {np.median(spreads) if spreads else 0:.2f}", flush=True)
        except Exception as exc:
            failed += 1
            print(f"  {k}: {exc!r}", flush=True)
        done += v.stat().st_size
        took = time.perf_counter() - t
        left = took / done * (size_left - done)
        print(
            f"{i + 1}/{len(todo)} {k}  {frames / took:.0f} frames/s  "
            f"{took / 60:.0f} min in, {left / 60:.0f} min left, {failed} failed",
            flush=True,
        )


if __name__ == "__main__":
    main()
