#!/usr/bin/env bash
# Prepares a fresh GPU pod for content_gpu.py. Then: source env.sh && python content_gpu.py
set -euo pipefail
cd "$(dirname "$0")"

python -m venv .venv
. .venv/bin/activate
pip install -q -U pip
# vllm pins its own torch; the others ride on it.
pip install -q vllm faster-whisper sentence-transformers numpy

# Distro ffmpeg predates av1_nvenc. The 7.1 static build, not master: master
# requires NVENC API 13.1, newer than rented hosts' drivers (595.x has 13.0).
if [ ! -x bin/ffmpeg ]; then
  mkdir -p bin
  curl -sL https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n7.1-latest-linux64-gpl-7.1.tar.xz \
    | tar -xJ --strip-components=2 -C bin --wildcards '*/bin/ffmpeg' '*/bin/ffprobe'
fi

# ctranslate2 (faster-whisper) finds cuDNN and cuBLAS only on the loader path.
NV=$(python -c 'import nvidia, os; print(os.path.dirname(nvidia.__file__))' 2>/dev/null || true)
cat > env.sh <<EOF
. $(pwd)/.venv/bin/activate
export PATH=$(pwd)/bin:\$PATH
export LD_LIBRARY_PATH=${NV:+$NV/cudnn/lib:$NV/cublas/lib:}\${LD_LIBRARY_PATH:-}
export HF_HUB_ENABLE_HF_TRANSFER=0
EOF
. ./env.sh
ffmpeg -hide_banner -encoders 2>/dev/null | grep -E 'av1_nvenc|libsvtav1' || echo "no AV1 encoder found"
python -c 'import torch; print("cuda", torch.cuda.is_available(), torch.cuda.get_device_name(0))'
echo "setup done"
