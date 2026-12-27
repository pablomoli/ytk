"""Session-start brief for the ytk repo, printed by the SessionStart hook (E6, #149).

Computed on every start from git and the newest session brief, so nothing has
to be refreshed. Hard-capped at BUDGET chars, no LLM. Prints nothing on any
failure: a broken brief must never block a session start.
"""

from __future__ import annotations

import re
import subprocess
from datetime import date, timedelta
from pathlib import Path

BUDGET = 1600
GIT_SHARE = 900
COMMITS = 5
BRANCHES = 6
STALE_DAYS = 14

_BRIEF_NAME = re.compile(r"session-(\d+)([a-z]?)-(?:.*-)?brief\.md$")
_NEXT = re.compile(
    r"^##\s+(?:what(?:'s| is) next|next|open ends)\b.*$", re.IGNORECASE | re.MULTILINE
)


def newest_brief(folder: Path) -> Path | None:
    """The highest-numbered brief; iCloud rewrites modified times."""
    found = [(int(m[1]), m[2], p) for p in folder.glob("*.md") if (m := _BRIEF_NAME.match(p.name))]
    return max(found)[2] if found else None


def _field(text: str, name: str) -> str:
    m = re.search(rf"^{name}:\s*(.+)$", text, re.MULTILINE)
    return m[1].strip().strip("\"'") if m else ""


def brief_slice(text: str) -> str:
    """Title, date and the what-is-next section of a session brief."""
    heading = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = _field(text, "title") or (heading[1] if heading else "untitled")
    out = f"{title} ({_field(text, 'date') or 'no date'})"
    if m := _NEXT.search(text):
        body = re.split(r"^#{1,2}\s", text[m.end() :], maxsplit=1, flags=re.MULTILINE)[0]
        out += "\n" + body.strip()
    return out


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=5
    )
    return done.stdout.strip() if done.returncode == 0 else ""


def git_slice(root: Path) -> str:
    """Recent commits on master, what is unpushed, and unmerged branches."""
    lines = []
    log = _git(root, "log", "master", f"-{COMMITS}", "--format=- %cs %s")
    if log:
        ahead = _git(root, "rev-list", "--count", "origin/master..master")
        note = f" ({ahead} commits not pushed)" if ahead not in ("", "0") else ""
        lines.append(f"Latest on master{note}:\n{log}")
    unmerged = _git(
        root,
        "for-each-ref",
        "refs/heads",
        "--no-merged=master",
        "--sort=-committerdate",
        "--format=%(refname:short) %(committerdate:short)",
    ).splitlines()
    if unmerged:
        lines.append(
            f"Unmerged branches ({len(unmerged)}, newest first): " + ", ".join(unmerged[:BRANCHES])
        )
        cutoff = (date.today() - timedelta(days=STALE_DAYS)).isoformat()
        stale = [b for b in unmerged if b.rsplit(" ", 1)[1] < cutoff]
        if stale:
            lines.append(
                f"{len(stale)} of them untouched for {STALE_DAYS}+ days, oldest {stale[-1]}: "
                "worth asking whether to finish or drop."
            )
    return "\n".join(lines)


def _clip(text: str, room: int) -> str:
    return text if len(text) <= room else text[: room - 4].rstrip() + " ..."


def distill(git: str, brief: str, source: str = "", budget: int = BUDGET) -> str:
    """Git state first, then the last brief with the path of the full note."""
    parts = []
    if git.strip():
        parts.append("## State from git\n" + _clip(git.strip(), GIT_SHARE))
    if brief.strip():
        title = "## Last session brief\n"
        tail = f"\nFull note: vault_read {source}" if source else ""
        used = sum(len(p) + 2 for p in parts) + len(title) + len(tail)
        parts.append(title + _clip(brief.strip(), budget - used) + tail)
    return "\n\n".join(parts)


def hub_notice(host: str, port: int, timeout: float = 0.5) -> str:
    """The vault tools are served by the hub (#224); with it down they are
    absent from the session, so the restart command has to arrive here."""
    import socket

    try:
        socket.create_connection((host, port), timeout=timeout).close()
    except OSError:
        return (
            f"# ytk hub is not answering at {host}:{port}: the vault, fetch and work "
            "tools are unavailable.\nCheck `ytk ui status`, restart with "
            "`launchctl kickstart -k gui/501/com.ytk.hub`, then reconnect with /mcp."
        )
    return ""


def main() -> None:
    try:
        from ytk.config import load_config

        hub = load_config().hub
        notice = hub_notice(hub.host, hub.port)
        if notice:
            print(notice)
    except Exception:
        pass
    git = brief = source = ""
    try:
        git = git_slice(Path(__file__).resolve().parents[1])
    except Exception:
        pass
    try:
        from ytk.vault import _get_brain_path

        if note := newest_brief(_get_brain_path() / "projects" / "ytk"):
            brief = brief_slice(note.read_text(encoding="utf-8", errors="replace"))
            source = f"second-brain/projects/ytk/{note.name}"
    except Exception:
        pass
    if text := distill(git, brief, source):
        print("# ytk brief (computed at session start)")
        print(text)


if __name__ == "__main__":
    main()
