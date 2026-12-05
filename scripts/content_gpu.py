"""The content pass, GPU side. Runs on a rented card over items/<key>/video.*.

    python content_gpu.py [--root /workspace/content] [--vlm Qwen/Qwen3-VL-8B-Instruct]

Stage-major, one model in memory at a time: Whisper on every item, then frames,
then the vision model over all items in one batch, then embeddings, then AV1.
Writes per item: transcript.json, frames.json, vectors.npz, video.av1.mp4,
timings.json; and summary.json at the root. Standalone: no ytk imports, so it
needs only the packages content_gpu_setup.sh installs.

The vision prompt never sees the caption: content decides, captions only join
the embedding input, last and short.
"""

from __future__ import annotations

import argparse
import base64
import gc
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

WHISPER = "large-v3"
EMBEDDER = "Qwen/Qwen3-Embedding-0.6B"
FRAMES_MAX = 6
FRAME_HEIGHT = 1280
# On-screen code needs resolution: ~1,200 vision tokens per frame at this cap.
MAX_PIXELS = 1280 * 28 * 28
CAPTION_CHARS = 300

PROMPT = (
    "These are {n} frames, in order, from one short video. For each frame, describe "
    "what is shown in one or two sentences, and transcribe every piece of on-screen "
    "text exactly: code, commands, repository names, URLs, tool and product names, "
    "titles, subtitles. Then summarize what the video is about in two sentences, "
    "naming concrete things. Answer only with JSON: "
    '{{"frames": [{{"i": 0, "description": "...", "text": "..."}}], "summary": "..."}}'
)


def _video(d: Path) -> Path | None:
    vids = [p for p in sorted(d.glob("video.*")) if p.name != "video.av1.mp4"]
    return vids[0] if vids else None


def _duration(video: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(video),
        ],
        capture_output=True,
        text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def _timing(d: Path, step: str, seconds: float, **extra: Any) -> None:
    path = d / "timings.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data[step] = {"seconds": round(seconds, 2), **extra}
    path.write_text(json.dumps(data, indent=1))


def _free() -> None:
    gc.collect()
    try:
        import torch

        torch.cuda.empty_cache()
    except Exception:
        pass


def _audio(video: Path) -> Any:
    """16 kHz mono float32 via ffmpeg: faster-whisper's own decoder breaks on current PyAV."""
    import numpy as np

    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True,
    ).stdout
    # A video with no audio track yields nothing: an empty transcript, not a failure.
    return np.frombuffer(raw, dtype=np.float32)


def step_whisper(items: list[Path]) -> float:
    from faster_whisper import WhisperModel

    t0 = time.monotonic()
    model = WhisperModel(WHISPER, device="cuda", compute_type="float16")
    load = time.monotonic() - t0
    for d in items:
        if (d / "transcript.json").exists():
            continue
        video = _video(d)
        assert video is not None
        t = time.monotonic()
        audio = _audio(video)
        segs: list[dict[str, Any]] = []
        language = None
        if audio.size:
            segments, info = model.transcribe(audio, vad_filter=True, beam_size=5)
            segs = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
            language = info.language
        (d / "transcript.json").write_text(
            json.dumps(
                {"model": WHISPER, "language": language, "segments": segs},
                ensure_ascii=False,
                indent=1,
            )
        )
        _timing(d, "whisper", time.monotonic() - t, audio_s=round(audio.size / 16000, 1))
    del model
    _free()
    return load


def step_frames(items: list[Path]) -> None:
    for d in items:
        fdir = d / "frames"
        if fdir.exists() and any(fdir.iterdir()):
            continue
        video = _video(d)
        assert video is not None
        dur = _duration(video)
        n = max(3, min(FRAMES_MAX, int(dur // 6) or 3))
        fdir.mkdir(exist_ok=True)
        t = time.monotonic()
        for k in range(n):
            ts = dur * (k + 0.5) / n
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-ss",
                    f"{ts:.2f}",
                    "-i",
                    str(video),
                    "-frames:v",
                    "1",
                    "-vf",
                    f"scale=-2:'min({FRAME_HEIGHT},ih)'",
                    "-q:v",
                    "3",
                    str(fdir / f"f-{k}.jpg"),
                ],
                check=True,
            )
        _timing(d, "frames", time.monotonic() - t, n=n, duration_s=round(dur, 1))


def _parse_json(text: str) -> dict[str, Any]:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return {"raw": text}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"raw": text}


def step_vision(items: list[Path], vlm: str) -> dict[str, float]:
    # Whisper already initialized CUDA here; a forked engine process cannot.
    os.environ["VLLM_WORKER_MULTIPROC_METHOD"] = "spawn"
    from vllm import LLM, SamplingParams

    todo = [d for d in items if not (d / "frames.json").exists()]
    if not todo:
        return {}
    t0 = time.monotonic()
    llm = LLM(
        model=vlm,
        max_model_len=16384,
        gpu_memory_utilization=0.92,
        limit_mm_per_prompt={"image": FRAMES_MAX},
        mm_processor_kwargs={"max_pixels": MAX_PIXELS},
    )
    load = time.monotonic() - t0
    convs = []
    for d in todo:
        frames = sorted((d / "frames").glob("f-*.jpg"), key=lambda p: int(p.stem[2:]))
        content: list[dict[str, Any]] = [{"type": "text", "text": PROMPT.format(n=len(frames))}]
        for f in frames:
            b64 = base64.b64encode(f.read_bytes()).decode()
            content.append(
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
            )
        convs.append([{"role": "user", "content": content}])
    t = time.monotonic()
    outs = llm.chat(convs, SamplingParams(temperature=0.0, max_tokens=2048))
    run = time.monotonic() - t
    for d, out in zip(todo, outs, strict=True):
        parsed = _parse_json(out.outputs[0].text)
        parsed["model"] = vlm
        (d / "frames.json").write_text(json.dumps(parsed, ensure_ascii=False, indent=1))
        _timing(
            d, "vision", run / len(todo), batched=len(todo), tokens=len(out.outputs[0].token_ids)
        )
    del llm
    _free()
    return {"vision_load_s": round(load, 1), "vision_batch_s": round(run, 1)}


def content_text(d: Path) -> str:
    """Transcript, frame descriptions, on-screen text, then the caption, last and short."""
    parts: list[str] = []
    tr = json.loads((d / "transcript.json").read_text())
    speech = " ".join(s["text"] for s in tr["segments"]).strip()
    if speech:
        parts.append(f"Speech: {speech}")
    fr = json.loads((d / "frames.json").read_text())
    if fr.get("summary"):
        parts.append(f"Video: {fr['summary']}")
    for f in fr.get("frames") or []:
        line = " ".join(x for x in (f.get("description"), f.get("text")) if x)
        if line:
            parts.append(line)
    if fr.get("raw"):
        parts.append(str(fr["raw"])[:2000])
    read = d / "read.json"
    if read.exists():
        cap = (json.loads(read.read_text()).get("caption") or "")[:CAPTION_CHARS]
        if cap:
            parts.append(f"Caption: {cap}")
    return "\n".join(parts)


def step_embed(items: list[Path]) -> float:
    import numpy as np
    from huggingface_hub import model_info
    from sentence_transformers import SentenceTransformer

    t0 = time.monotonic()
    model = SentenceTransformer(EMBEDDER, device="cuda")
    revision = model_info(EMBEDDER).sha
    load = time.monotonic() - t0
    texts = [content_text(d) for d in items]
    t = time.monotonic()
    vecs = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False)
    run = time.monotonic() - t
    for d, text, vec in zip(items, texts, vecs, strict=True):
        np.savez(
            d / "vectors.npz",
            content=vec.astype("float32"),
            model=EMBEDDER,
            revision=revision or "",
            input_sha1=hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest(),
        )
        (d / "content.txt").write_text(text)
        _timing(d, "embed", run / len(items), chars=len(text))
    del model
    _free()
    return load


def step_av1(items: list[Path], encoder: str = "av1_nvenc", limit: int | None = None) -> str:
    items = items[:limit]
    for d in items:
        out = d / "video.av1.mp4"
        if out.exists():
            continue
        video = _video(d)
        assert video is not None
        t = time.monotonic()
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c:v", encoder]
        # Constant quality, no resize: the source resolution is kept as served.
        cmd += (
            ["-preset", "p7", "-cq", "32"]
            if encoder == "av1_nvenc"
            else ["-preset", "6", "-crf", "34"]
        )
        cmd += ["-c:a", "copy", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 and encoder == "av1_nvenc":
            print(f"av1_nvenc failed ({r.stderr.strip()[:200]}); using libsvtav1", flush=True)
            out.unlink(missing_ok=True)
            return step_av1(items, "libsvtav1", limit)
        r.check_returncode()
        _timing(
            d,
            "av1",
            time.monotonic() - t,
            encoder=encoder,
            bytes_in=video.stat().st_size,
            bytes_out=out.stat().st_size,
        )
    return encoder


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/content")
    ap.add_argument("--vlm", default="Qwen/Qwen3-VL-8B-Instruct")
    # Some rented hosts block NVENC entirely; a CPU sample still measures the saving.
    ap.add_argument("--av1-encoder", default="av1_nvenc", choices=["av1_nvenc", "libsvtav1"])
    ap.add_argument("--av1-limit", type=int, default=None)
    a = ap.parse_args()
    root = Path(a.root)
    items = [d for d in sorted((root / "items").iterdir()) if _video(d)]
    print(f"{len(items)} items; ffmpeg at {shutil.which('ffmpeg')}", flush=True)
    summary: dict[str, Any] = {"items": len(items), "vlm": a.vlm, "embedder": EMBEDDER}
    wall = time.monotonic()
    for name, fn in (
        ("whisper", lambda: {"whisper_load_s": round(step_whisper(items), 1)}),
        ("frames", lambda: step_frames(items) or {}),
        ("vision", lambda: step_vision(items, a.vlm)),
        ("embed", lambda: {"embed_load_s": round(step_embed(items), 1)}),
        ("av1", lambda: {"av1_encoder": step_av1(items, a.av1_encoder, a.av1_limit)}),
    ):
        t = time.monotonic()
        print(f"step {name} ...", flush=True)
        summary.update(fn())
        summary[f"{name}_s"] = round(time.monotonic() - t, 1)
        print(f"step {name} done in {summary[f'{name}_s']} s", flush=True)
        (root / "summary.json").write_text(json.dumps(summary, indent=1))
    summary["wall_s"] = round(time.monotonic() - wall, 1)
    (root / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1), flush=True)


if __name__ == "__main__":
    main()
