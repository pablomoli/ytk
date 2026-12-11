"""Name accuracy and speed of the fetch layer's two Whisper passes, on cached
TikToks whose spoken product names were checked against their frames.

    uv run python scripts/whisper_bench.py base    # the CPU first pass
    uv run python scripts/whisper_bench.py turbo   # the GPU second pass
    uv run python scripts/whisper_bench.py base overlap   # a label keeps runs apart

Each engine runs in its own process so peak memory is its own. Results land
in ~/.ytk/whisper-bench/<engine>-<date>.json; the table prints to stdout.
"""

from __future__ import annotations

import json
import re
import resource
import sys
import time
from datetime import date
from pathlib import Path

from ytk.fetch import fetch_dir

# Cache key -> names said aloud and spelled on screen (verified 2026-12-11).
CLIPS = {
    "7d65d6939d44": ["img-auto-parallax", "MIT", "WebGPU"],
    "0eeac02a6b9c": ["Polyfork", "three.js", "Sketchfab", "MCP"],
    "81cecca47258": ["Neuron Persona Library", "Qwen"],
    "f7d6ce6a8d7a": ["Arc", "ardia", "Crest", "Flecha"],
}
OUT = Path.home() / ".ytk" / "whisper-bench"


def hits(text: str, names: list[str]) -> list[str]:
    return [
        n
        for n in names
        if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", text, re.IGNORECASE)
    ]


def engine_fn(engine: str):
    from ytk.config import load_config
    from ytk.transcript import WhisperModel, transcribe_file, transcribe_mlx

    cfg = load_config()
    if engine == "base":
        model = WhisperModel(cfg.whisper_model, device="cpu", compute_type="int8")
        return lambda v: transcribe_file(v, model=model), cfg.whisper_model
    repo = cfg.whisper_refine_model or "mlx-community/whisper-large-v3-turbo"
    return lambda v: transcribe_mlx(v, repo), repo


def main(engine: str, label: str = "") -> None:
    videos = {k: fetch_dir() / k / "video.mp4" for k in CLIPS}
    missing = [k for k, v in videos.items() if not v.is_file()]
    if missing:
        sys.exit(f"not in the fetch cache: {missing}")
    t0 = time.perf_counter()
    tx, model = engine_fn(engine)
    tx(videos["7d65d6939d44"])  # warm-up: load and first compile, kept out of per-clip times
    out: dict = {"engine": engine, "model": model, "load_and_warmup_s": 0.0, "clips": {}}
    out["load_and_warmup_s"] = round(time.perf_counter() - t0, 2)
    for key, names in CLIPS.items():
        bundle = json.loads((fetch_dir() / key / "bundle.json").read_text())
        t = time.perf_counter()
        r = tx(videos[key])
        text = " ".join(s["text"] for s in r.segments)
        s = round(time.perf_counter() - t, 2)
        out["clips"][key] = {
            "s": s,
            "audio_s": bundle.get("duration"),
            "status": r.status,
            "hit": hits(text, names),
            "total": len(names),
            "text": text,
        }
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20)
    if engine == "turbo":
        import mlx.core as mx

        out["peak_gpu_mb"] = round(mx.get_peak_memory() / 2**20)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{engine}{label and '-' + label}-{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1))
    got = sum(len(c["hit"]) for c in out["clips"].values())
    total = sum(c["total"] for c in out["clips"].values())
    print(
        f"{engine} ({model}): {got}/{total} names, load+warm-up {out['load_and_warmup_s']} s, "
        f"peak RSS {out['peak_rss_mb']} MB, peak GPU {out.get('peak_gpu_mb', '-')} MB"
    )
    for key, c in out["clips"].items():
        print(
            f"  {key}  {c['s']:>5} s for {c['audio_s']} s audio  "
            f"{len(c['hit'])}/{c['total']}  {c['hit']}"
        )
    print(f"-> {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "base", sys.argv[2] if len(sys.argv) > 2 else "")
