"""Set or clear the search-hiding flag on vectors already in the index.

Metadata only: text and embeddings are not rewritten. Dry run by default.

    uv run python scripts/flag_legacy_notes.py [--apply | --clear]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ytk import store
from ytk.vault import get_brain_path, is_legacy

BATCH = 500


def legacy_ids(brain: Path) -> tuple[list[str], list[str]]:
    """Vector ids (parts included) to flag, and flagged ids that should not be."""
    got = store._memories_collection().get(include=["metadatas"])
    flag: list[str] = []
    unflag: list[str] = []
    for vid, meta in zip(got["ids"], store.chroma_field(got["metadatas"], "metadatas")):
        source = Path(store.meta_str(meta, "source_path"))
        legacy = source.is_relative_to(brain) and is_legacy(source.relative_to(brain))
        flagged = meta.get("legacy") is True
        if legacy and not flagged:
            flag.append(vid)
        elif flagged and not legacy:
            unflag.append(vid)
    return flag, unflag


def write(ids: list[str], value: bool) -> None:
    col = store._memories_collection()
    for i in range(0, len(ids), BATCH):
        part = ids[i : i + BATCH]
        col.update(ids=part, metadatas=[{"legacy": value} for _ in part])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--clear", action="store_true", help="make every note searchable again")
    args = ap.parse_args()
    if args.clear:
        ids = store._memories_collection().get(where={"legacy": True}, include=[])["ids"]
        write(ids, False)
        print(f"cleared {len(ids)}")
        return
    flag, unflag = legacy_ids(get_brain_path())
    print(f"to flag: {len(flag)}, to unflag: {len(unflag)}")
    if args.apply:
        write(flag, True)
        write(unflag, False)
        left = legacy_ids(get_brain_path())
        print(f"applied; remaining: {len(left[0])} and {len(left[1])}")


if __name__ == "__main__":
    main()
