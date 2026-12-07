"""One path form across the vault tools: relative to the vault root."""

import pytest


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path))
    note = tmp_path / "second-brain" / "inbox" / "memories" / "a.md"
    note.parent.mkdir(parents=True)
    note.write_text("---\nid: memory_a\n---\n\nbody\n", encoding="utf-8")
    return tmp_path


def test_every_reader_and_writer_takes_the_vault_root_form(vault):
    from ytk.vault import append_to_note, read_note, write_raw

    rel = "second-brain/inbox/memories/a.md"
    assert "body" in read_note(rel)
    assert append_to_note(rel, "more") == (vault / rel).resolve()
    assert (
        write_raw("second-brain/wiki/new.md", "x") == (vault / "second-brain/wiki/new.md").resolve()
    )


def test_a_printed_path_goes_back_in_unchanged(vault):
    from ytk.vault import append_to_note, read_note, vault_rel

    absolute = str(vault / "second-brain" / "inbox" / "memories" / "a.md")
    printed = vault_rel(absolute)
    assert printed == "second-brain/inbox/memories/a.md"
    assert "body" in read_note(printed)
    # Index rows written before this change carry the absolute form.
    assert "body" in read_note(absolute)
    assert append_to_note(absolute, "more").name == "a.md"


def test_vault_rel_leaves_what_is_not_a_vault_file_alone(vault):
    from ytk.vault import vault_rel

    assert vault_rel("https://example.com/v") == "https://example.com/v"
    assert vault_rel("") == ""
    assert vault_rel("/etc/hosts") == "/etc/hosts"


def test_append_still_takes_the_bare_form(vault):
    from ytk.vault import append_to_note

    assert append_to_note("inbox/memories/a.md", "more").name == "a.md"


def test_a_missing_prefix_is_named_not_guessed(vault):
    from ytk.vault import read_note

    with pytest.raises(FileNotFoundError, match="did you mean second-brain/inbox/memories/a.md"):
        read_note("inbox/memories/a.md")


def test_paths_outside_the_vault_are_refused(vault):
    from ytk.vault import read_note, write_raw

    with pytest.raises(ValueError):
        read_note("../outside.md")
    with pytest.raises(ValueError):
        write_raw("/etc/ytk-test.md", "x")


def test_writes_stay_inside_second_brain(vault):
    from ytk.vault import write_raw

    # The 2026-12 read log found two briefs written to the vault root this way.
    with pytest.raises(ValueError, match="outside second-brain/"):
        write_raw("projects/ytk/session-051-brief.md", "x")
    assert not (vault / "projects").exists()
