"""Fetch what the /cloud page runs MediaPipe from: two models and the wasm loader pair.

    uv run python scripts/fetch_mediapipe.py

Writes ~/.ytk/mediapipe/, which the hub serves at /api/cloud/mp/<name>. The models are
downloaded once; the loader pair is copied from web/node_modules so it matches the
installed @mediapipe/tasks-vision, and is copied again whenever that package changes.
"""

from __future__ import annotations

import json
import shutil
import urllib.request
from pathlib import Path

DEST = Path.home() / ".ytk" / "mediapipe"
WEB = Path(__file__).resolve().parent.parent / "web"
PACKAGE = "@mediapipe/tasks-vision"
MODELS = "https://storage.googleapis.com/mediapipe-models"
MODEL_URLS = {
    "hand_landmarker.task": f"{MODELS}/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
    "face_landmarker.task": f"{MODELS}/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
}
WASM = ("vision_wasm_internal.js", "vision_wasm_internal.wasm")


def download(url: str, dest: Path) -> None:
    """Fetch url to dest through a temp name, so a cut download never looks complete."""
    tmp = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "fetch-mediapipe"})
    with urllib.request.urlopen(request, timeout=60) as response, tmp.open("wb") as out:
        shutil.copyfileobj(response, out)
    if tmp.stat().st_size == 0:
        tmp.unlink()
        raise RuntimeError(f"empty download: {url}")
    tmp.replace(dest)


def present(f: Path) -> bool:
    return f.is_file() and f.stat().st_size > 0


def package_version() -> str:
    spec = json.loads((WEB / "package.json").read_text())["dependencies"][PACKAGE]
    return spec.lstrip("^~")


def fetch_wasm(name: str) -> str:
    dest = DEST / name
    source = WEB / "node_modules" / PACKAGE / "wasm" / name
    if source.is_file():
        # the pair must match the installed package: a different size means a new version
        if present(dest) and dest.stat().st_size == source.stat().st_size:
            return "already there"
        tmp = dest.with_name(dest.name + ".part")
        shutil.copyfile(source, tmp)
        tmp.replace(dest)
        return "copied"
    if present(dest):
        return "already there"
    download(f"https://cdn.jsdelivr.net/npm/{PACKAGE}@{package_version()}/wasm/{name}", dest)
    return "fetched"


def fetch_model(name: str) -> str:
    dest = DEST / name
    if present(dest):
        return "already there"
    download(MODEL_URLS[name], dest)
    return "fetched"


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for name in MODEL_URLS:
        how = fetch_model(name)
        print(f"{name:28s} {(DEST / name).stat().st_size:>10,d} bytes  {how}")
    for name in WASM:
        how = fetch_wasm(name)
        print(f"{name:28s} {(DEST / name).stat().st_size:>10,d} bytes  {how}")


if __name__ == "__main__":
    main()
