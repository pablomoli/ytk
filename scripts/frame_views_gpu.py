"""Image views of every saved post, GPU side: each frame and slide through several encoders.

    python frame_views_gpu.py [--root /workspace/content] [--models siglip2,csd,radio,dinov3]
    python frame_views_gpu.py --texts prompts.json     # SigLIP 2 text vectors, for naming frames

Inputs per item, pushed by frame_views.py: frames/f-*.jpg and slide-*.webp. Writes
items/<key>/views/<model>.npz with one row per image (float16) and the image names,
in the order of views/images.json. One model in memory at a time; an item whose file
exists is skipped, so a rerun resumes. A gated model the token cannot open is
reported and skipped. Standalone: no ytk imports.

Fixed-size models (SigLIP 2, CSD) get the whole image squashed to their square, never
cropped: a center crop drops 44% of a vertical frame. Models that take any size
(C-RADIOv4, DINOv3) get the native aspect at about 512 x 512 pixels of area.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image

SIGLIP = "google/siglip2-giant-opt-patch16-384"
CSD_CODE = "yuxi-liu-wired/CSD"  # the authors' code; its weights match CSD_WEIGHTS bit for bit
CSD_WEIGHTS = "tomg-group-umd/CSD-ViT-L"  # the authors' own release
RADIO = "nvidia/C-RADIOv4-H"
DINO = "facebook/dinov3-vit7b16-pretrain-lvd1689m"
AREA = 512 * 512
BATCH = 32


def images(d: Path) -> list[Path]:
    num = lambda p: int(re.findall(r"\d+", p.stem)[-1])
    return sorted((d / "frames").glob("f-*.jpg"), key=num) + sorted(d.glob("slide-*.webp"), key=num)


def native(im: Image.Image) -> Image.Image:
    """Native aspect, about AREA pixels, both sides a multiple of 16 (the patch size)."""
    s = (AREA / (im.width * im.height)) ** 0.5
    w, h = (max(16, round(v * s / 16) * 16) for v in (im.width, im.height))
    return im.resize((w, h), Image.Resampling.BICUBIC)


def siglip() -> tuple[Callable[[list[Image.Image]], dict[str, np.ndarray]], int]:
    from transformers import AutoModel, AutoProcessor

    proc = AutoProcessor.from_pretrained(SIGLIP)
    model = AutoModel.from_pretrained(SIGLIP, dtype=torch.float16).to("cuda").eval()

    def run(ims: list[Image.Image]) -> dict[str, np.ndarray]:
        px = proc(images=ims, return_tensors="pt")["pixel_values"].to("cuda", torch.float16)
        f = model.get_image_features(pixel_values=px)
        f = getattr(f, "pooler_output", f)
        return {"pooled": torch.nn.functional.normalize(f.float(), dim=-1).cpu().numpy()}

    return run, BATCH


def csd() -> tuple[Callable[[list[Image.Image]], dict[str, np.ndarray]], int]:
    import argparse

    from huggingface_hub import hf_hub_download, snapshot_download
    from numpy._core.multiarray import scalar

    root = snapshot_download(CSD_CODE, allow_patterns=["CSD/**"])
    sys.path.insert(0, f"{root}/CSD")
    from CSD.model import CSD_CLIP  # pyright: ignore[reportMissingImports]
    from CSD.utils import convert_state_dict  # pyright: ignore[reportMissingImports]

    model = CSD_CLIP("vit_large", "default")
    # The checkpoint pickles its training args and a few numbers beside the weights: allow just those.
    safe = [(scalar, "numpy.core.multiarray.scalar"), np.dtype, np.dtypes.Float64DType]
    with torch.serialization.safe_globals([*safe, np.dtypes.Int64DType, argparse.Namespace]):
        ckpt = torch.load(hf_hub_download(CSD_WEIGHTS, "pytorch_model.bin"), map_location="cpu")
    state = convert_state_dict(ckpt["model_state_dict"])
    msg = model.load_state_dict(state, strict=False)
    # strict=False would load a half-empty model without a word.
    if msg.missing_keys:
        raise RuntimeError(
            f"CSD checkpoint is missing {len(msg.missing_keys)} keys: {msg.missing_keys[:5]}"
        )
    model = model.to("cuda").eval()
    mean = torch.tensor([0.48145466, 0.4578275, 0.40821073]).view(3, 1, 1)
    std = torch.tensor([0.26862954, 0.26130258, 0.27577711]).view(3, 1, 1)

    def run(ims: list[Image.Image]) -> dict[str, np.ndarray]:
        t = [
            (
                torch.from_numpy(
                    np.asarray(im.resize((224, 224), Image.Resampling.BICUBIC))
                ).permute(2, 0, 1)
                / 255
                - mean
            )
            / std
            for im in ims
        ]
        _, content, style = model(torch.stack(t).to("cuda"))
        return {"style": style.float().cpu().numpy(), "content": content.float().cpu().numpy()}

    return run, BATCH


def radio() -> tuple[Callable[[list[Image.Image]], dict[str, np.ndarray]], int]:
    from transformers import AutoModel, CLIPImageProcessor

    proc = CLIPImageProcessor.from_pretrained(RADIO)
    model = AutoModel.from_pretrained(RADIO, trust_remote_code=True).to("cuda").eval()

    def run(ims: list[Image.Image]) -> dict[str, np.ndarray]:
        px = proc(
            images=[native(im) for im in ims],
            return_tensors="pt",
            do_resize=False,
            do_center_crop=False,
        )
        with torch.autocast("cuda", dtype=torch.bfloat16):
            summary, spatial = model(px.pixel_values.to("cuda"))
        return {
            "summary": summary.float().cpu().numpy(),
            "patch_mean": spatial.float().mean(1).cpu().numpy(),
        }

    return run, 0  # 0: one batch per same-sized group


def dinov3() -> tuple[Callable[[list[Image.Image]], dict[str, np.ndarray]], int]:
    from transformers import AutoImageProcessor, AutoModel

    proc = AutoImageProcessor.from_pretrained(DINO)
    model = AutoModel.from_pretrained(DINO, dtype=torch.bfloat16).to("cuda").eval()
    skip = 1 + int(getattr(model.config, "num_register_tokens", 0))

    def run(ims: list[Image.Image]) -> dict[str, np.ndarray]:
        px = proc(
            images=[native(im) for im in ims],
            return_tensors="pt",
            do_resize=False,
            do_center_crop=False,
        )
        h = model(pixel_values=px.pixel_values.to("cuda", torch.bfloat16)).last_hidden_state.float()
        # Registers sit between the class token and the patches; they carry no place in the image.
        return {"cls": h[:, 0].cpu().numpy(), "patch_mean": h[:, skip:].mean(1).cpu().numpy()}

    return run, 0


MODELS = {"siglip2": siglip, "csd": csd, "radio": radio, "dinov3": dinov3}


def load(p: Path) -> Image.Image:
    with Image.open(p) as im:
        return im.convert("RGB")


def encode(name: str, items: list[Path]) -> None:
    todo = [d for d in items if not (d / "views" / f"{name}.npz").exists()]
    print(f"{name}: {len(todo)} of {len(items)} items to do", flush=True)
    if not todo:
        return
    try:
        run, batch = MODELS[name]()
    except Exception as exc:  # a gated repo answers 403 until access is granted
        print(
            f"{name}: skipped, {type(exc).__name__}: {str(exc).splitlines()[0][:200]}", flush=True
        )
        return
    t0, pool = time.monotonic(), ThreadPoolExecutor(8)
    for n, d in enumerate(todo, 1):
        paths = images(d)
        ims = list(pool.map(load, paths))
        out: dict[str, list[np.ndarray]] = {}
        groups: dict[tuple[int, int], list[int]] = {}
        for i, im in enumerate(ims):
            groups.setdefault(native(im).size if batch == 0 else (0, 0), []).append(i)
        order: list[int] = []
        with torch.inference_mode():
            for idx in groups.values():
                step = batch or len(idx)
                for s in range(0, len(idx), step):
                    chunk = idx[s : s + step]
                    for k, v in run([ims[i] for i in chunk]).items():
                        out.setdefault(k, []).append(v)
                    order += chunk
        back = np.argsort(order)  # rows back into image order
        (d / "views").mkdir(exist_ok=True)
        (d / "views" / "images.json").write_text(json.dumps([p.name for p in paths]))
        np.savez(
            d / "views" / f"{name}.npz",
            **{k: np.concatenate(v)[back].astype(np.float16) for k, v in out.items()},
        )
        if n % 200 == 0 or n == len(todo):
            rate = n / (time.monotonic() - t0)
            print(
                f"{name}: {n}/{len(todo)}  {rate:.1f} items/s  ({(len(todo) - n) / rate / 60:.0f} min left)",
                flush=True,
            )
    del run
    torch.cuda.empty_cache()


def texts(root: Path, prompts: Path, out: str = "siglip2_texts.npz") -> None:
    """SigLIP 2 text vectors for the prompts, plus the scale and bias that turn a cosine into a probability."""
    from transformers import AutoModel, AutoProcessor

    words = json.loads(prompts.read_text())
    proc = AutoProcessor.from_pretrained(SIGLIP)
    model = AutoModel.from_pretrained(SIGLIP, dtype=torch.float16).to("cuda").eval()
    # SigLIP was trained on padded 64-token text; anything else shifts the vectors.
    tok = proc(text=words, padding="max_length", max_length=64, return_tensors="pt").to("cuda")
    with torch.inference_mode():
        f = model.get_text_features(**tok)
        f = getattr(f, "pooler_output", f)
    np.savez(
        root / out,
        prompts=np.array(words),
        text=torch.nn.functional.normalize(f.float(), dim=-1).cpu().numpy(),
        scale=model.logit_scale.exp().float().item(),
        bias=model.logit_bias.float().item(),
    )
    print(f"texts: {len(words)} prompts", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/content")
    ap.add_argument("--models", default="siglip2,csd,radio,dinov3")
    ap.add_argument("--texts", help="a JSON list of prompts: write their SigLIP 2 vectors and stop")
    ap.add_argument(
        "--out", default="siglip2_texts.npz", help="file name for --texts, under --root"
    )
    a = ap.parse_args()
    if a.texts:
        texts(Path(a.root), Path(a.texts), a.out)
        return 0
    items = sorted(d for d in Path(a.root, "items").iterdir() if d.is_dir() and images(d))
    print(f"{len(items)} items, {sum(len(images(d)) for d in items)} images", flush=True)
    for name in a.models.split(","):
        encode(name, items)
    print("views done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
