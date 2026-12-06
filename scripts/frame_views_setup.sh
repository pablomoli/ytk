#!/usr/bin/env bash
# Prepares a fresh GPU pod for frame_views_gpu.py. Then: . env.sh && python frame_views_gpu.py
set -euo pipefail
cd "$(dirname "$0")"

python -m venv --system-site-packages .venv
. .venv/bin/activate
pip install -q -U pip
# The image's torch stays; DINOv3 needs a recent transformers, C-RADIOv4 open_clip, CSD OpenAI's clip.
pip install -q -U "transformers>=4.56" huggingface_hub accelerate timm einops open_clip_torch pillow numpy ftfy regex
pip install -q --no-deps git+https://github.com/openai/CLIP.git

cat > env.sh <<EOF
. $(pwd)/.venv/bin/activate
export HF_HUB_ENABLE_HF_TRANSFER=0
EOF
. ./env.sh
python -c 'import torch, transformers; print("cuda", torch.cuda.is_available(), torch.cuda.get_device_name(0), "transformers", transformers.__version__)'
echo "setup done"
