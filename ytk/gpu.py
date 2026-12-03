"""One lock for every model that touches the GPU in this process.

2026-09-06: the hub restarted with three items waiting at answered, the
loop thread's first duplicate-check embedding (Qwen3 on MPS) ran while the
warm-up thread was loading SigLIP on the same device, and Metal aborted the
process three times in forty seconds ("failed assertion _status <
MTLCommandBufferStatusCommitted"). Encodes are short; serializing them
costs milliseconds and removes the race.
"""

from __future__ import annotations

import os
import threading

# Read once, at the first MPS allocation: this module must be imported before
# any model moves to the GPU. Without a cap a long re-embed grew to 10 GB and
# swapped the 16 GB Mac; with it, Metal raises out-of-memory instead.
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.5")
# torch rejects a low ratio above the high one, and the default low is 1.4.
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.4")

GPU_LOCK = threading.Lock()
