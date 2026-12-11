"""A hub on another port whose taught-word labels are a copy, for trying /field and /pairs without risk.

    uv run python scripts/field_test_hub.py <dir for the label copy> [port]

Copies the live label files into the directory first; verdicts given on this hub land there.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import uvicorn

from ytk.ui import pairs, questions, words


def main() -> None:
    copy = Path(sys.argv[1])
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 6970
    copy.mkdir(parents=True, exist_ok=True)
    for f in (words.CONTENT / "words").iterdir():
        if f.is_file() and not f.name.startswith("."):
            shutil.copy2(f, copy / f.name)
    words._dir = lambda root: copy  # type: ignore[assignment]
    # the pairs queue and answers of this hub are its own too
    (copy / "pairs").mkdir(exist_ok=True)
    # a finished sitting stays finished here, so /pairs opens on the questions
    for f in (words.CONTENT / "pairs").glob("*.json*"):
        if not (copy / "pairs" / f.name).exists():
            shutil.copy2(f, copy / "pairs" / f.name)
    pairs._dir = lambda root: copy / "pairs"  # type: ignore[assignment]
    (copy / "questions").mkdir(exist_ok=True)
    questions._dir = lambda root: copy / "questions"  # type: ignore[assignment]
    from ytk.ui.server import app

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
