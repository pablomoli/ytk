"""E6 (#149): the injected brief is live, fixed-shape and hard-capped."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from session_start_brief import BUDGET, brief_slice, distill, git_slice, newest_brief


def test_distill_caps_at_budget_and_keeps_the_note_path():
    text = distill("git " * 800, "brief " * 800, "second-brain/projects/ytk/session-094-brief.md")
    assert len(text) <= BUDGET
    assert text.startswith("## State from git")
    assert text.endswith("vault_read second-brain/projects/ytk/session-094-brief.md")


def test_distill_empty_inputs_yield_empty_brief():
    assert distill("", "") == ""


def test_newest_brief_goes_by_number_not_modified_time(tmp_path):
    for name in ("session-094-brief.md", "session-080b-brief.md", "session-hub-grid-brief.md"):
        (tmp_path / name).write_text("x")
    assert newest_brief(tmp_path).name == "session-094-brief.md"
    assert newest_brief(tmp_path / "missing") is None


def test_brief_slice_takes_only_the_next_section():
    note = (
        "---\ntitle: Session 9\ndate: 2026-12-12\n---\n# H\n\n## What was built\nold\n\n"
        "## What is next\n- merge it\n### detail\n- more\n\n## Commands\nrun\n"
    )
    out = brief_slice(note)
    assert out.startswith("Session 9 (2026-12-12)")
    assert "- merge it" in out and "- more" in out
    assert "old" not in out and "run" not in out


def test_git_slice_lists_unmerged_branches(tmp_path, monkeypatch):
    def git(*args):
        subprocess.run(
            ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args],
            check=True,
            capture_output=True,
        )

    git("init", "-b", "master")
    git("commit", "--allow-empty", "--no-verify", "-m", "first")
    git("branch", "merged")
    git("switch", "-c", "feat/open")
    git("commit", "--allow-empty", "--no-verify", "-m", "second")
    out = git_slice(tmp_path)
    assert "first" in out and "second" not in out
    assert "feat/open" in out and "merged 20" not in out
    assert "untouched" not in out
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-01-02T12:00:00")
    git("commit", "--amend", "--allow-empty", "--no-verify", "-m", "second")
    assert "1 of them untouched for 14+ days, oldest feat/open 2026-01-02" in git_slice(tmp_path)
