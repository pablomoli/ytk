# pyright: basic
# Not strict-clean yet (#122). Delete these two lines once the module
# passes strict — the list of files carrying them only shrinks.
"""ytk's MCP tools. The hub mounts `app` at /mcp (ytk/ui/server.py); there is
no entry point here, so no session can start a private copy of the model."""

from __future__ import annotations

import functools
import json
import logging
import os
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.mcpserver import Context, Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

load_dotenv(Path.home() / ".ytk" / ".env")
load_dotenv()

app = MCPServer("ytk")
_log = logging.getLogger("ytk.mcp")


def _tool(**options: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register a tool whose failure reaches the caller with its reason.

    mcp 2.x shows the model a bare "Error executing tool <name>" for anything
    but ToolError, which hides a stalled vault or a missing note."""

    def register(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def reported(*args: Any, **kwargs: Any) -> Any:
            try:
                return fn(*args, **kwargs)
            except ToolError:
                raise
            except Exception as exc:
                # The caller gets one line; where it failed goes to hub.log.
                _log.exception("tool %s failed", fn.__name__)
                raise ToolError(f"{type(exc).__name__}: {exc}") from exc

        app.tool(**options)(reported)
        return fn

    return register


# Session id for calls made outside an MCP request (tests, direct call_tool).
# A request's id comes from its connection; see _session.
_SESSION_ID = uuid.uuid4().hex[:12]

_READ_LOG = Path.home() / ".ytk" / "logs" / "vault_read.jsonl"


def _session(ctx: Context | None) -> str:
    """The calling Claude session (#96 actor split). Over HTTP every session
    shares this process, so the id is the connection's, not the process's."""
    try:
        headers = ctx.headers if ctx is not None else None
    except ValueError:  # called outside a request
        headers = None
    sid = headers.get("mcp-session-id") if headers else None
    return sid[:12] if sid else _SESSION_ID


def _log_read(path: str, session: str | None = None) -> None:
    """Append one vault_read event. The agent's dominant access path was
    entirely unlogged (#96 section 40: 153 notes visible only via claude-mem
    exhaust). Instrumentation only — a failure must never break a read."""
    target = os.environ.get("YTK_READ_LOG", str(_READ_LOG))
    if target.strip().lower() == "off":
        return
    try:
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
                        "path": path,
                        "actor": "agent",
                        "session": session or _SESSION_ID,
                    }
                )
                + "\n"
            )
    except OSError:
        pass


@_tool()
def vault_search(query: str, n: int = 5, ctx: Context | None = None) -> str:
    """Semantic search across all vault content (videos and memories). A
    `source:` that is a vault note is a path vault_read takes as printed."""
    from .store import search_all
    from .vault import vault_rel

    results = search_all(query, n=n, actor="agent", session=_session(ctx))
    if not results:
        return "No results found."

    lines: list[str] = []
    for r in results:
        match_pct = f"{(1 - r.distance):.0%}"
        lines.append(
            f"[{r.type}] {r.title}  ({match_pct} match)\n{r.excerpt}\nsource: {vault_rel(r.source)}"
        )
    return "\n\n".join(lines)


@_tool()
def vault_read(path: str, ctx: Context | None = None) -> str:
    """Read a vault note. Every vault tool takes and prints the same path
    form: relative to the vault root, so second-brain notes start with
    'second-brain/' (e.g. 'second-brain/projects/ytk/session-001-brief.md').
    The full vault index is 'second-brain/wiki/index.md'."""
    from .vault import read_note

    _log_read(path, _session(ctx))
    return read_note(path)


@_tool()
def vault_write(path: str, content: str) -> str:
    """Write or overwrite a note and index it in ChromaDB for search. `path`
    is relative to the vault root and starts with 'second-brain/'."""
    from .cache import load_index_cache, save_index_cache, update_cache_entry
    from .store import live_slice, strip_frontmatter, upsert_doc
    from .vault import vault_rel, write_raw

    note_path = write_raw(path, content)
    # The doc id and tags below are built from the path's text.
    path = vault_rel(note_path)
    _id_match = re.search(r"^id:\s*(.+)$", content, re.MULTILINE)
    doc_id = (
        _id_match.group(1).strip()
        if _id_match
        else "note_" + path.replace("/", "_").replace(".md", "").replace(" ", "_")
    )
    body = live_slice(strip_frontmatter(content))
    parts = path.split("/")
    tags = parts[:-1]
    upsert_doc(
        doc_id,
        body,
        {
            "doc_id": doc_id,
            "tags": ", ".join(tags),
            "source_path": str(note_path),
        },
    )
    cache = load_index_cache()
    update_cache_entry(note_path, cache)
    save_index_cache(cache)
    return f"Written and indexed: {path}"


@_tool()
def vault_remember(text: str, tags: list[str] | None = None, update_path: str | None = None) -> str:
    """Store arbitrary text as an atomic memory note and index it for semantic search.

    The result lists similar existing memories (R1/#150) — if one already covers
    this, pass its path exactly as printed ('second-brain/inbox/memories/...')
    as update_path to append there instead of creating a near-duplicate.
    Nothing is ever merged or deleted automatically.
    """
    from .store import live_slice, similar_memories, strip_frontmatter, upsert_doc, upsert_memory
    from .vault import BRAIN_DIR, append_to_note, remember, vault_rel

    if update_path:
        note_path = append_to_note(update_path, text)
        # Keeps the fallback doc id identical to what the bare form produced.
        update_path = vault_rel(note_path).removeprefix(BRAIN_DIR + "/")
        content = note_path.read_text(encoding="utf-8")
        _id_match = re.search(r"^id:\s*(.+)$", content, re.MULTILINE)
        doc_id = (
            _id_match.group(1).strip()
            if _id_match
            else "note_" + update_path.replace("/", "_").replace(".md", "").replace(" ", "_")
        )
        upsert_doc(
            doc_id,
            live_slice(strip_frontmatter(content)),
            {"doc_id": doc_id, "tags": ", ".join(tags or []), "source_path": str(note_path)},
        )
        return f"Appended to existing memory: {vault_rel(note_path)}"

    # neighbors are queried before the write so the new note can't shadow them
    neighbors = similar_memories(text, n=5)
    note_path, doc_id = remember(text, tags or [])
    upsert_memory(doc_id, text, tags or [], str(note_path))
    out = f"Memory stored: {vault_rel(note_path)}"
    close = [nb for nb in neighbors if nb.similarity >= 0.60]
    if close:
        out += "\n\nSimilar existing memories (pass update_path to append there instead):"
        for nb in close:
            out += f"\n  {nb.similarity:.0%}  {vault_rel(nb.source_path)}\n      {nb.excerpt[:120]}"
    return out


@_tool()
def vault_update_index() -> str:
    """Regenerate wiki/index.md by scanning the entire vault from scratch."""
    from .vault import rebuild_index

    rebuild_index()
    return "Index rebuilt."


@_tool()
def vault_reindex(force: bool = False) -> str:
    """Index changed vault notes into ChromaDB, at most 20 per call; the
    result says how many were deferred. Bulk re-embeds belong to the
    `ytk reindex` CLI. Set force=True to bypass the hash cache."""
    from .vault import reindex_vault_report

    # The embeds share the hub's one model with every other caller; 20 notes
    # is well under a minute.
    report = reindex_vault_report(force=force, limit=20)
    out = report.summary()
    if report.deferred:
        out += "\nRun `ytk reindex` in a terminal for the rest."
    return out


@_tool()
def vault_search_index(query: str, n: int = 10, ctx: Context | None = None) -> str:
    """Index-only semantic search: match%, type, doc id, capture date — no
    excerpts. Fetch full text for chosen ids with vault_fetch (E2/#149)."""
    from .store import memory_captured_at, search_all

    results = search_all(query, n=n, actor="agent", session=_session(ctx))
    if not results:
        return "No results found."
    return "\n".join(
        f"{(1 - r.distance):.0%}  [{r.type}] {r.doc_id}  "
        f"{memory_captured_at(None, r.doc_id) or '-'}"
        for r in results
    )


@_tool()
def vault_fetch(ids: list[str]) -> str:
    """Fetch stored document text for explicit doc ids (from vault_search_index).

    Returns the embedded text, not the raw file — video notes' transcripts
    stay out of context unless you vault_read the note deliberately."""
    from .store import fetch_docs

    docs = fetch_docs(ids)
    if not docs:
        return "No documents found for those ids."
    return "\n\n".join(f"=== {doc_id} ===\n{text}" for doc_id, text in docs)


@_tool()
def work_list() -> str:
    """List active ytk GitHub Project items in canonical order."""
    from .workboard import format_queue, get_snapshot

    return format_queue(get_snapshot())


@_tool()
def work_next() -> str:
    """Show ytk work already in progress and the next executable ticket."""
    from .workboard import format_snapshot, get_snapshot

    return format_snapshot(get_snapshot())


@_tool()
def work_set_stage(issue_number: int, stage: str) -> str:
    """Explicitly change a ytk issue's GitHub Project Stage."""
    from .workboard import set_issue_stage

    updated = set_issue_stage(issue_number, stage)
    return f"Updated #{updated.number} to {updated.stage}."


@_tool()
def work_audit(fix: bool = False) -> str:
    """Reconcile the ytk Project board against issue state in both directions:
    open issues missing from the board, rows with empty fields, and rows whose
    issue is closed. fix=True archives the closed-issue rows."""
    from .workboard import archive_board_ghosts, audit_board, format_audit

    missing, incomplete, ghosts = audit_board()
    prefix = ""
    if fix and ghosts:
        archived = archive_board_ghosts()
        numbers = ", ".join(f"#{item.number}" for item in archived)
        prefix = f"Archived {len(archived)} ghost rows: {numbers}\n"
        ghosts = ()
    return prefix + format_audit(missing, incomplete, ghosts)


@_tool()
def work_set_fields(
    issue_number: int,
    kind: str | None = None,
    priority: str | None = None,
    area: str | None = None,
    stage: str | None = None,
    order: float | None = None,
    create: bool = False,
) -> str:
    """Set any subset of a ytk issue's Project fields. Set create=True to add it to the board first.

    kind: bug, ux-debt, feature, investigation, maintenance, initiative.
    priority: p0-p3. area: hub-ui, capture-and-ingest, retrieval-and-eval,
    map-growth-and-grove, vault, platform, research.
    stage: triage, needs-evidence, ready, in-progress, verify, done.
    """
    from .workboard import set_issue_fields

    updated = set_issue_fields(
        issue_number,
        kind=kind,
        priority=priority,
        area=area,
        stage=stage,
        order=order,
        create=create,
    )
    return (
        f"#{updated.number}: kind={updated.kind or '-'} priority={updated.priority or '-'} "
        f"area={updated.area or '-'} stage={updated.stage or '-'} order={updated.order:g}"
    )


# --- headless verbs (#212): wrappers only, the logic is ytk/headless.py ----


@_tool()
def item_show(item_id: int) -> str:
    """One curator item: state, packet (view hash, budget, units), attempts,
    open ask, model calls spent, and the ledger trail."""
    from . import headless, ledger

    conn = ledger.connect()
    try:
        return headless.item(conn, item_id)
    finally:
        conn.close()


@_tool()
def ask_list() -> str:
    """Every unanswered curator ask, oldest first, with its options."""
    from . import headless, ledger

    conn = ledger.connect()
    try:
        return headless.ask_list(conn)
    finally:
        conn.close()


@_tool()
def ask_answer(ask_id: int, choice: str, text: str | None = None) -> str:
    """Answer one curator ask as the owner and wake the loop. `text` carries
    the owner's line for 'say what is wrong' and for intent takes; for
    'strike some' it is the links to KEEP as a JSON list of targets."""
    from . import headless, ledger

    conn = ledger.connect()
    try:
        return headless.ask_answer(conn, ask_id, choice, text, surface="mcp")
    finally:
        conn.close()


@_tool()
def view_show(item_id: int, attempt: int | None = None, full: bool = False) -> str:
    """The evidence packet an item's enricher and grader both read; `full`
    returns the rendered bytes."""
    from . import headless, ledger

    conn = ledger.connect()
    try:
        return headless.view_show(conn, item_id, attempt, full=full)
    finally:
        conn.close()


# --- the fetch layer: content now, no curator ---------------------------------

# Claude Code warns past 25k tokens of MCP output; 60k characters is about 15k,
# leaving room for the sheet. The rest of a long transcript stays on disk.
FETCH_TEXT_CAP = 60_000
MAX_SLIDES_SHOWN = 10


@_tool(structured_output=False)
def fetch_url(url: str, refresh: bool = False) -> list[str | Image]:
    """Get any URL's content into this chat now: transcript, description or
    caption, chapters, article body, and a contact sheet of the video (or the
    slides of an image post, at full size). Seconds, no model calls, nothing
    enters the vault or the curator. Cached per URL; `refresh` re-fetches. When captions are missing the transcript is made
    locally in the background: fetch again later to get it."""
    from . import fetch

    f = fetch.fetch(url, refresh=refresh)
    out: list[str | Image] = [fetch.render(f, cap_chars=FETCH_TEXT_CAP)]
    slides: list[str] = f.meta.get("slides") or []
    if slides and len(slides) <= MAX_SLIDES_SHOWN:
        # A slide's text is the post's content; the sheet would shrink it.
        out.extend(Image(path=p) for p in slides)
    elif f.bundle.sheet:
        out.append(Image(path=f.bundle.sheet))
    return out


@_tool(structured_output=False)
def fetch_frames(
    url: str,
    at: list[float] | None = None,
    start: float | None = None,
    end: float | None = None,
) -> list[str | Image]:
    """Look closer at a fetched video. `at` (seconds, up to 6): full-resolution
    frames, for code, slides and diagrams the sheet is too small to read.
    `start`/`end` (seconds): a denser sheet of that stretch. Read the times off
    the sheet's tile labels or the transcript."""
    from . import fetch

    f = fetch.fetch(url)
    if at:
        shots = fetch.closeups(f, at)
        got = [(t, p) for t, p in shots if not isinstance(p, str)]
        lines = [f"{t}s: {p}" for t, p in shots if isinstance(p, str)]
        head = f"{len(got)} of {len(shots)} frames: " + ", ".join(f"{t}s" for t, _ in got)
        return [
            "\n".join([head, *(f"failed at {line}" for line in lines)]),
            *(Image(path=str(p)) for _, p in got),
        ]
    lo = start or 0.0
    hi = end if end is not None else float(f.bundle.duration or 0)
    sheet = fetch.span_sheet(f, lo, hi)
    return [f"Frames from {lo:.0f}s to {hi:.0f}s ({sheet})", Image(path=str(sheet))]
