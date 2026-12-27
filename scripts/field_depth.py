"""Depth for every cover the /field page draws, read by a depth model on a rented or borrowed GPU.

    uv run python scripts/field_depth.py pack covers.tar        # here: small copies of every cover
    python field_depth.py infer covers.tar depth.tar            # on the GPU machine (torch, transformers)
    uv run python scripts/field_depth.py unpack depth.tar       # here: into ~/.ytk/content/field/depth

Then scripts/field_bake.py folds the depth into what the page loads. Near is bright.
"""

from __future__ import annotations

import io
import sys
import tarfile
import time
from pathlib import Path

from PIL import Image

LONG = 518  # the model's own working size; a larger copy buys nothing
OUT = 384  # long side of a stored depth picture
MODEL = "depth-anything/Depth-Anything-V2-Large-hf"


def progress(i: int, n: int, t: float, what: str) -> None:
    if i % 200 == 199 or i == n - 1:
        rate = (i + 1) / (time.perf_counter() - t)
        print(f"{what} {i + 1}/{n}, {rate:.0f}/s, {(n - i - 1) / rate:.0f} s left", flush=True)


def pack(out: str) -> None:
    from field_bake import cover

    from ytk.ui import words

    root = words.CONTENT
    posts = sorted(d for d in root.iterdir() if d.is_dir() and d.name != "field")
    t, kept = time.perf_counter(), 0
    with tarfile.open(out, "w") as tar:
        for i, d in enumerate(posts):
            f = cover(d)
            if f is not None:
                with Image.open(f) as im:
                    im = im.convert("RGB")
                    im.thumbnail((LONG, LONG), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=88)
                info = tarfile.TarInfo(f"{d.name}.jpg")
                info.size = buf.tell()
                buf.seek(0)
                tar.addfile(info, buf)
                kept += 1
            progress(i, len(posts), t, "covers")
    print(f"packed {kept} covers into {out} ({Path(out).stat().st_size / 1e6:.0f} MB)")


def infer(src: str, out: str, batch: int = 16) -> None:
    import numpy as np
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    proc = AutoImageProcessor.from_pretrained(MODEL)
    model = AutoModelForDepthEstimation.from_pretrained(MODEL).to("cuda").half().eval()
    with tarfile.open(src) as tar:
        items = [
            (m.name, Image.open(io.BytesIO(tar.extractfile(m).read())).convert("RGB"))  # type: ignore[union-attr]
            for m in tar.getmembers()
        ]
    # covers of one size go through together
    items.sort(key=lambda it: it[1].size)
    t, done = time.perf_counter(), 0
    with tarfile.open(out, "w") as tar:
        while done < len(items):
            size = items[done][1].size
            group = [it for it in items[done : done + batch] if it[1].size == size]
            inputs = proc(images=[im for _, im in group], return_tensors="pt").to("cuda")
            with torch.no_grad():
                pred = model(pixel_values=inputs.pixel_values.half()).predicted_depth.float()
            for (name, im), d in zip(group, pred):
                a = d.cpu().numpy()
                lo, hi = np.percentile(a, [1, 99])
                a = np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1)
                pic = Image.fromarray((a * 255).astype("uint8"))
                scale = OUT / max(im.size)
                pic = pic.resize(
                    (max(1, round(im.width * scale)), max(1, round(im.height * scale))),
                    Image.Resampling.BICUBIC,
                )
                buf = io.BytesIO()
                pic.save(buf, "PNG")
                info = tarfile.TarInfo(name.replace(".jpg", ".png"))
                info.size = buf.tell()
                buf.seek(0)
                tar.addfile(info, buf)
                progress(done, len(items), t, "depth")
                done += 1
    print(f"wrote {done} depth pictures to {out}")


def unpack(src: str) -> None:
    from ytk.ui import words

    dest = words.CONTENT / "field" / "depth"
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(src) as tar:
        names = [m for m in tar.getmembers() if m.name.endswith(".png") and "/" not in m.name]
        for m in names:
            (dest / m.name).write_bytes(tar.extractfile(m).read())  # type: ignore[union-attr]
    print(f"{len(names)} depth pictures in {dest}")


if __name__ == "__main__":
    {"pack": pack, "infer": infer, "unpack": unpack}[sys.argv[1]](*sys.argv[2:])
