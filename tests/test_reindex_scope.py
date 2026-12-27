"""reindex_vault scans the whole vault, minus named exclusions (#147).

The bug this pins: scan_dirs was an allowlist, so notes/, me/, study/, and
vision-board/ were never indexed and `ytk reindex` still reported success. An
allowlist fails silently every time a tree is added; these tests assert the
inverse policy -- everything is in scope unless it has a stated reason not to be.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ytk.vault import ReindexReport, is_legacy, scan_exclusion


@pytest.mark.parametrize(
    "rel",
    [
        "notes/ai/AI Hub.md",
        "notes/sound/Visualizing-Sound.md",
        "me/profile.md",
        "study/mastery.md",
        "study/sessions/2026-07-27-the-bitter-lesson.md",
        "vision-board/7 - Discovery.md",
        "projects/ytk/session-047-brief.md",
        "sources/web/the-bitter-lesson.md",
        "sources/instagram/whatever.md",
        "inbox/ideas.md",
        "inbox/memories/2026-05-30-mandalart.md",
        "wiki/hot.md",
        "hub/Hub.md",
        "tools/something.md",
    ],
)
def test_in_scope(rel: str) -> None:
    assert scan_exclusion(Path(rel)) is None, f"{rel} should be indexed"


@pytest.mark.parametrize(
    ("rel", "reason"),
    [
        # Another writer owns the id. Scanning duplicates or fights it.
        ("sources/youtube/some-video.md", "owned-elsewhere"),
        ("sources/screenshots/20260705-112225.md", "owned-elsewhere"),
        ("inbox/memos/2026-07-05-0335-remember-to.md", "owned-elsewhere"),
        # Deliberately unsearchable (#93).
        ("inbox/archived/old-thing.md", "not-searchable"),
        ("inbox/memories/index.md", "not-searchable"),
        ("inbox/memories/ytk/archived/stale-atom.md", "not-searchable"),
        # Indexing an index makes it the answer to everything.
        ("wiki/index.md", "generated"),
        ("links/concepts/manim.md", "generated"),
        ("links/creators/3Blue1Brown.md", "generated"),
    ],
)
def test_excluded_with_reason(rel: str, reason: str) -> None:
    assert scan_exclusion(Path(rel)) == reason


def test_memos_are_excluded_because_memo_py_owns_them() -> None:
    """The regression that recursion would have introduced.

    memo.py upserts each memo as ``memo_<stem>``; a path-derived scan would add
    a *second* vector for the same text as ``note_inbox_memos_<stem>``. The old
    directory allowlist excluded memos only by omission -- nothing recorded why,
    so a recursive rewrite would have silently double-indexed them.
    """
    assert scan_exclusion(Path("inbox/memos/anything.md")) == "owned-elsewhere"


def test_prefix_match_does_not_leak_to_sibling_dirs() -> None:
    """`inbox/memos` must not swallow `inbox/memos-archive` or `notes/memos`."""
    assert scan_exclusion(Path("inbox/memos-archive/x.md")) is None
    assert scan_exclusion(Path("notes/memos/x.md")) is None
    assert scan_exclusion(Path("links-notes/x.md")) is None


def test_report_accounts_for_every_file() -> None:
    """considered + excluded == total_md, so "0 indexed" can never hide a gap."""
    report = ReindexReport(
        indexed=3,
        unchanged=10,
        empty=1,
        excluded={"owned-elsewhere": 5, "generated": 1},
        total_md=20,
    )
    assert report.considered + sum(report.excluded.values()) == report.total_md
    summary = report.summary()
    assert "20 notes under the vault" in summary
    assert "3 indexed" in summary
    assert "5 owned-elsewhere" in summary


def test_one_unreadable_note_is_skipped_and_named(tmp_path, monkeypatch) -> None:
    """iCloud refused one file with errno 11 and the pass indexed nothing."""
    from ytk import cache, vault

    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path))
    notes = tmp_path / "second-brain" / "notes"
    notes.mkdir(parents=True)
    for name in ("a.md", "b.md", "c.md"):
        (notes / name).write_text("body", encoding="utf-8")

    real_hash = cache.file_hash

    def hash_or_stall(path: Path) -> str:
        if path.name == "b.md":
            raise OSError(11, "Resource deadlock avoided")
        return real_hash(path)

    indexed: list[str] = []
    monkeypatch.setattr(cache, "file_hash", hash_or_stall)
    monkeypatch.setattr(cache, "load_index_cache", dict)
    monkeypatch.setattr(cache, "save_index_cache", lambda _cache: None)
    monkeypatch.setattr(vault, "index_vault_note", lambda f, _b: indexed.append(f.name) or True)

    report = vault.reindex_vault_report()

    assert indexed == ["a.md", "c.md"]
    assert report.unreadable == ["second-brain/notes/b.md"]
    assert "second-brain/notes/b.md" in report.summary()


def test_spring_imports_are_indexed_but_flagged_legacy() -> None:
    old = Path("inbox/memories/claude-mem/summaries/summary-2026-04-01-epicmap-2322.md")
    assert scan_exclusion(old) is None
    assert is_legacy(old)
    assert is_legacy(Path("inbox/memories/recovered-2026-04/2026-04-18-some-blurb.md"))
    assert is_legacy(Path("inbox/memories/users-melocoton-developer-epicmap/purpose.md"))


def test_handwritten_and_current_notes_stay_searchable() -> None:
    kept = "2026-04-17-epicmap-nas-file-storage-architecture-synology-na.md"
    assert not is_legacy(Path("inbox/memories/recovered-2026-04") / kept)
    assert not is_legacy(Path("inbox/memories/2026-12-16-current-note.md"))
