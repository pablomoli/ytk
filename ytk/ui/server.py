# pyright: basic
# Not strict-clean yet (#122). Delete these two lines once the module
# passes strict — the list of files carrying them only shrinks.
"""Local UI server for the ytk ingest hub.

Serves the digest (/), the inbox queue picker (/inbox), the hub API
(queue, ingest job, outbox, library), vault media, plus vault search and
note reader endpoints.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from ytk.mapdomains import user_path

_STATIC_DIR = Path(__file__).parent / "static"

from contextlib import asynccontextmanager


@asynccontextmanager
async def _lifespan(app: FastAPI):
    from ytk.ui import hub

    # Pick a batch back up before anything else: the hub is killed and restarted
    # whenever its uv-installed package is reinstalled under it, and the queue
    # lives in memory, so an interrupted ingest would otherwise vanish silently.
    revived = hub.resume_ingest()
    if revived:
        print(f"resumed {revived} interrupted ingest item(s)")

    # Watch chat.db so self-notes land within seconds, and preload the search
    # model so the first real search doesn't eat the cold-start lag.
    hub.probe_capture_health()
    hub.start_imessage_watcher()
    hub.warm_search()
    # the field's first word and first reading otherwise wait 10 to 25 s after a restart
    from ytk.ui import words

    words.warm()
    # The curator loop (#197 P5): single writer, hosted here behind the
    # hub singleton lock (#38).
    hub.start_loop()
    # A mounted route never runs its own lifespan; without this every /mcp
    # request fails with "Task group is not initialized".
    async with _mcp_sessions.run():
        yield
    hub.stop_loop()


app = FastAPI(title="ytk ingest hub", docs_url=None, redoc_url=None, lifespan=_lifespan)

from datetime import UTC, datetime

from fastapi.staticfiles import StaticFiles

app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

# The MCP tools, served from this process so every Claude session shares its
# one embedding model (#224). Registered before the page fallback, which
# would otherwise swallow /mcp. No idle timeout: a session sits for hours.
from ytk.mcp_server import app as _mcp

app.router.routes.extend(_mcp.streamable_http_app(session_idle_timeout=None).routes)
# Each streamable_http_app() call makes a new manager; hold the one these
# routes use.
_mcp_sessions = _mcp.session_manager

from ytk.ui.listen_drain import ListenDrain

app.add_middleware(ListenDrain)


# ---------------------------------------------------------------------------
# Vault search + note reader
# ---------------------------------------------------------------------------


@app.get("/api/search")
async def search(q: str, n: int = 8):
    try:
        from ytk.store import search_videos
        from ytk.ui.hub import log_search_query

        log_search_query("/api/search", q)
        results = search_videos(q, n=n, actor="user")
        return [
            {
                "title": r.title,
                "url": r.url,
                "distance": r.distance,
                "video_id": r.video_id,
            }
            for r in results
        ]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/note")
async def read_note_api(path: str):
    try:
        from ytk.vault import read_note

        content = read_note(path)
        if content is None:
            raise HTTPException(status_code=404, detail="Note not found")
        return {"path": path, "content": content}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class NoteDeleteRequest(BaseModel):
    path: str


@app.post("/api/note/delete")
def delete_note_api(req: NoteDeleteRequest):
    from ytk.ui import hub

    try:
        summary = hub.delete_note(req.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Note not found")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return {"deleted": True, "removed": summary}


# ---------------------------------------------------------------------------
# Ingest hub: queue, ingest job, fresh feed, vault media
# ---------------------------------------------------------------------------


class EnrichPreviewRequest(BaseModel):
    tone: str = ""


@app.post("/api/enrich-preview")
def enrich_preview_api(req: EnrichPreviewRequest):
    from ytk.enrich_eval import run_eval

    try:
        return run_eval(req.tone)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class QueueAddRequest(BaseModel):
    urls: list[str]


class IngestRequest(BaseModel):
    urls: list[str]
    tags: list[str] = []
    thought: str = ""
    reflections: dict[str, str] = {}


class ReflectRequest(BaseModel):
    path: str
    question: str
    answer: str


class ReflectAnswerRequest(BaseModel):
    url: str
    answer: str


@app.post("/api/queue/add")
async def queue_add_api(req: QueueAddRequest):
    from ytk.ui import hub

    added = hub.queue_add(req.urls)
    return {"added": added, "pending": len(hub.queue_items())}


class QueueDropRequest(BaseModel):
    url: str


@app.post("/api/queue/drop")
async def queue_drop_api(req: QueueDropRequest):
    from ytk.ui import hub

    try:
        return {"pending": hub.queue_drop(req.url)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/queue/refresh")
def queue_refresh_api(force: bool = False, only: str | None = None):
    # sync def on purpose: FastAPI runs it in a threadpool, and the source
    # pulls (Instagram private API + YouTube Data API) block for seconds
    from ytk.ui import hub

    # `only` is a comma-separated allow-list from the source-pull menu. Intersect
    # with the real pull sources so an unknown name can never reach the pull
    # dispatch; an empty result means "nothing valid asked for", not "pull all",
    # so we keep it as an empty set rather than collapsing to None.
    selected: set[str] | None = None
    if only is not None:
        selected = {s.strip() for s in only.split(",") if s.strip()} & hub.PULL_SOURCES
    return hub.refresh_sources(force=force, only=selected)


class TagRequest(BaseModel):
    name: str


@app.get("/api/tags")
async def tags_api():
    from ytk.ui import hub

    return {"tags": hub.tag_list()}


@app.post("/api/tags")
async def tag_add_api(req: TagRequest):
    from ytk.ui import hub

    try:
        return {"tags": hub.add_tag(req.name)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/tags/merge/propose")
async def tag_merge_propose_api():
    from ytk.ui import hub

    return {"started": hub.start_tag_proposals()}


@app.get("/api/tags/merge/status")
async def tag_merge_status_api():
    from ytk.ui import hub

    return hub.tags_merge_status()


class TagMergeRequest(BaseModel):
    mapping: dict[str, str]


@app.post("/api/tags/merge/apply")
def tag_merge_apply_api(req: TagMergeRequest):
    # sync def on purpose: frontmatter + Chroma rewrites run in the threadpool
    from ytk.ui import hub

    return hub.apply_tag_merges(req.mapping)


@app.get("/api/hubs")
def hubs_api():
    from ytk import hubs, ledger

    conn = ledger.connect()
    try:
        cands = hubs.candidates(conn)
    finally:
        conn.close()
    return {
        "threshold": hubs.THRESHOLD,
        "summary": hubs.summary(cands),
        "candidates": [c.as_dict() for c in cands],
    }


class HubVerdict(BaseModel):
    kind: Literal["creator", "concept"]
    key: str
    verdict: Literal["approve", "strike"]


class HubApplyRequest(BaseModel):
    verdicts: list[HubVerdict]


@app.post("/api/hubs/apply")
def hubs_apply_api(req: HubApplyRequest):
    # sync def on purpose: the vault scan and note rewrites run in the threadpool
    from ytk import hubs, ledger

    conn = ledger.connect()
    try:
        recorded = hubs.record_verdicts(
            conn, [(v.kind, v.key, v.verdict) for v in req.verdicts], surface="hub"
        )
        report = hubs.apply(conn)
    finally:
        conn.close()
    return {"recorded": recorded, **report.as_dict()}


@app.get("/api/queue")
async def queue_api():
    from dataclasses import asdict

    from ytk.ui import hub

    # reflection fields live on the API payload, not ReelItem (#163: the
    # queue schema stays lean; derived/system fields attach at the edge)
    answers = hub.reflection_answers()
    items = [
        dict(
            asdict(item),
            n=i,
            reflection_question=hub.reflection_question(item.url),
            reflection_answered=item.url in answers,
        )
        for i, item in enumerate(hub.queue_items(), 1)
    ]
    return {"items": items}


@app.post("/api/queue/profile-rank")
async def queue_profile_rank_api():
    """Start the expensive, on-demand profile ranking for pending items."""
    from ytk.ui import hub

    return {"started": hub.start_profile_rank()}


@app.get("/api/queue/profile-rank/status")
async def queue_profile_rank_status_api():
    """Return the active rank job or the last result cached on disk."""
    from ytk.ui import hub

    return hub.profile_rank_status()


@app.post("/api/recap")
def recap_api(n: int = 12):
    # sync def on purpose: gather_recent hits the embedder and synthesize makes
    # a Claude call, both blocking for seconds; FastAPI runs it in a threadpool.
    from ytk import digest

    ctx = digest.gather_recent(n=n)
    return {"markdown": digest.synthesize(ctx), "count": len(ctx.ingests)}


@app.post("/api/ingest")
async def ingest_api(req: IngestRequest):
    from ytk.ui import hub

    # answers persist before the drain starts, so they survive a hub restart
    # exactly like the queue itself does
    for url, answer in req.reflections.items():
        hub.store_reflection_answer(url, answer)
    try:
        started = hub.start_ingest(req.urls, req.tags, req.thought)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"started": started}


@app.get("/api/ingest/status")
async def ingest_status_api():
    from ytk.ui import hub

    return hub.job_status()


@app.post("/api/memo")
async def memo_api(
    file: UploadFile | None = File(default=None),
    text: str = Form(default=""),
):
    from ytk.ui import hub

    if file is None and not text:
        raise HTTPException(status_code=422, detail="file or text required")
    audio = await file.read() if file is not None else b""
    filename = file.filename if file is not None else ""
    if not hub.start_memo(audio, filename or "memo.m4a", text):
        raise HTTPException(status_code=409, detail="memo job already running")
    return {"status": "accepted"}


@app.get("/api/memo/status")
async def memo_status_api():
    from ytk.ui import hub

    return hub.memo_status()


@app.post("/api/reflect")
async def reflect_api(req: ReflectRequest):
    from ytk.ui import hub

    if not req.answer.strip():
        raise HTTPException(status_code=422, detail="answer required")
    if not hub.start_reflect(req.path, req.question, req.answer):
        raise HTTPException(status_code=409, detail="a reflection is already running")
    return {"status": "accepted"}


@app.get("/api/reflect/status")
async def reflect_status_api():
    from ytk.ui import hub

    return hub.reflect_status()


@app.post("/api/reflect-answer")
async def reflect_answer_api(req: ReflectAnswerRequest):
    """Store (or clear, with an empty answer) a pending item's reflection."""
    from ytk.ui import hub

    hub.store_reflection_answer(req.url, req.answer)
    return {"stored": bool(req.answer.strip())}


@app.post("/api/loop/wake")
def loop_wake_api():
    """Out-of-process nudge (#197 P5): CLI, MCP and launchd jobs insert their
    event row, then POST here; a lost nudge is caught by the 60s poll."""
    from ytk.ui import hub

    hub.wake_loop()
    return {"woken": True}


@app.get("/api/outbox")
def outbox_api():
    """The digest, in delivery order (#197 P3). Rendering IS delivery:
    returned ask rows get presented_at stamped, once."""
    from ytk import asks, ledger
    from ytk import loop as loop_mod

    conn = ledger.connect()
    try:
        rows = asks.open_outbox(conn)
        asks.mark_presented(conn, [r["id"] for r in rows])
        ask_rows = [
            {
                **r,
                "proposal": json.loads(r["payload"]) if r["payload"] else {},
                **asks.ask_context(conn, r["item_id"], r["subkind"]),
            }
            for r in rows
            if r["kind"] == "ask"
        ]
        return {
            "asks": ask_rows,
            "speaks": [],  # no triggers until P5/P8
            "parked": asks.parked_summary(conn),
            "loop": loop_mod.health_line(),
        }
    finally:
        conn.close()


class OutboxAnswerRequest(BaseModel):
    ask_id: int
    choice: str
    text: str | None = None


@app.post("/api/outbox/answer")
def outbox_answer_api(req: OutboxAnswerRequest):
    from ytk import asks, ledger

    conn = ledger.connect()
    try:
        known = conn.execute("SELECT item_id FROM asks WHERE id = ?", (req.ask_id,)).fetchone()
        if known is None:
            raise HTTPException(status_code=404, detail="no such ask")
        try:
            answer_id = asks.answer_ask(
                conn, req.ask_id, choice=req.choice, text=req.text, surface="hub"
            )
        except asks.AnswerRefused as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        state = ledger.item_state(conn, known["item_id"])
        advancing = answer_id is not None and req.choice != "drop"
        if answer_id is not None:
            # P5: the answer is the event; the loop writes the transition and
            # runs the verbs. The POST stays instant either way.
            from ytk.ui import hub

            hub.wake_loop()
        return {"answer_id": answer_id, "state": state, "advancing": advancing}
    finally:
        conn.close()


@app.get("/api/evidence/thumb/{item_id}")
def evidence_thumb_api(item_id: int):
    """Serve an item's locally-stored evidence thumbnail. Only files that
    actually live under the evidence dir are served — the path comes from
    the item's own bundle, never from the request."""
    from fastapi.responses import FileResponse

    from ytk import evidence, ledger

    conn = ledger.connect()
    try:
        row = conn.execute("SELECT payload_ref FROM items WHERE id = ?", (item_id,)).fetchone()
    finally:
        conn.close()
    if row is None or not row["payload_ref"]:
        raise HTTPException(status_code=404, detail="no such item")
    try:
        bundle = json.loads(Path(row["payload_ref"]).read_text())
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail="no evidence bundle")
    thumb = bundle.get("thumbnail") if isinstance(bundle, dict) else None
    if not isinstance(thumb, str) or thumb.startswith(("http://", "https://")):
        raise HTTPException(status_code=404, detail="no local thumbnail")
    path = Path(thumb).resolve()
    if not path.is_relative_to(evidence.evidence_dir().resolve()) or not path.is_file():
        raise HTTPException(status_code=404, detail="no local thumbnail")
    return FileResponse(path)


def _instant(t: str | None) -> datetime | None:
    """`t` is an ISO instant for a replay; absent means now, live files."""
    if t is None:
        return None
    try:
        parsed = datetime.fromisoformat(t)
    except ValueError:
        raise HTTPException(status_code=422, detail="t must be an ISO 8601 instant")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@app.get("/api/packet")
def packet_track_api(t: str | None = None):
    """The track (#213): every packet in flight at `t`, which station, since
    when, how many rounds and calls, whether a model holds it."""
    from ytk import headless, ledger

    conn = ledger.connect()
    try:
        return headless.track(conn, _instant(t))
    finally:
        conn.close()


@app.get("/api/packet/{item_id}")
def packet_page_api(item_id: int, t: str | None = None):
    """The packet page (#213): one item's packet, rounds, asks and trail."""
    from ytk import headless, ledger

    conn = ledger.connect()
    try:
        return headless.packet(conn, item_id, _instant(t))
    except LookupError:
        raise HTTPException(status_code=404, detail="no such item")
    finally:
        conn.close()


@app.get("/api/evidence/frame/{item_id}/{n}")
def evidence_frame_api(item_id: int, n: int):
    """One frame of an item's packet, by its unit number. The path comes from
    the view on disk and must live under the evidence dir."""
    from fastapi.responses import FileResponse

    from ytk import evidence, headless

    path = headless.frame_path(item_id, n)
    if path is None:
        raise HTTPException(status_code=404, detail="no such frame")
    path = path.resolve()
    if not path.is_relative_to(evidence.evidence_dir().resolve()) or not path.is_file():
        raise HTTPException(status_code=404, detail="no such frame")
    return FileResponse(path)


@app.get("/api/path")
def path_api(a: str, b: str, stops: int = 9, k: int = 3):
    from ytk.ui import hub

    stops = max(3, min(stops, 21))
    k = max(1, min(k, 5))
    try:
        return hub.compute_path(a, b, stops=stops, k=k)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/library")
async def library_api(n: int = 60, offset: int = 0, source: str = "", q: str = ""):
    """The whole ingested store as cards — the fresh feed without the window."""
    from ytk.ui import hub

    return hub.library_notes(n=n, offset=offset, source=source, match=q)


@app.get("/api/channels")
async def channels_api():
    """Creators you consume, grouped and loved-first, for the /channels page."""
    from ytk.ui import hub

    return {"channels": hub.channels_list()}


class ChannelStatusRequest(BaseModel):
    status: str | None = None


@app.post("/api/channels/{key:path}/status")
async def channel_status_api(key: str, req: ChannelStatusRequest):
    """Set a creator's loved/muted flag (null clears it)."""
    from ytk.ui import hub

    try:
        return {"affinity": hub.set_channel_status(key, req.status)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/recs")
async def recs_api(kind: str = ""):
    """Resolved movie/show/anime/book/manga recommendations for the /recs page."""
    from ytk.ui import hub

    return {"recs": hub.recs_list(kind or None)}


class RecStatusRequest(BaseModel):
    status: str | None = None


@app.post("/api/recs/{key:path}/status")
async def rec_status_api(key: str, req: RecStatusRequest):
    """Set a rec's want/seen/skip flag (null clears it)."""
    from ytk.ui import hub

    try:
        hub.set_rec_status(key, req.status)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _exemplar_thumbs(titles: list[str]) -> dict[str, str]:
    """title -> /vault-media rel path for exemplars whose thumbnail exists.

    Snapshots persist exemplar titles, not note ids, so ids are recovered from
    the videos collection (metadata only — never embeddings) and checked
    against the vault's thumbnails directory. Unresolvable titles (content
    memories, deleted files) are simply absent; the page falls back to icons.
    """
    from ytk.store import _videos_collection, chroma_field, meta_str
    from ytk.vault import _get_brain_path

    wanted = {t for t in titles if t.strip()}
    if not wanted:
        return {}
    try:
        col = _videos_collection()
        if col.count() == 0:
            return {}
        res = col.get(include=["metadatas"])
    except Exception:
        return {}  # thumbnails are a bonus; the profile must render without the store
    brain = _get_brain_path()
    out: dict[str, str] = {}
    for vid, meta in zip(res["ids"], chroma_field(res["metadatas"], "metadatas")):
        if "#" in vid:
            continue
        title = meta_str(meta, "title")
        if title in wanted and title not in out:
            rel = f"sources/youtube/thumbnails/{vid}-thumb.jpg"
            if (brain / rel).is_file():
                out[title] = rel
    return out


@app.get("/api/profile")
async def profile_api():
    """The latest interest snapshot, shaped for the /profile page."""
    from ytk import interest

    snap = interest.load_latest()
    if snap is None:
        raise HTTPException(status_code=404, detail="no interest snapshot yet — run ytk profile")
    thumbs = _exemplar_thumbs([t for th in snap.themes for t in th.exemplar_titles[:3]])
    return {
        "generated_at": snap.generated_at,
        "note_count": snap.note_count,
        "embedding_model": snap.embedding_model,
        "reanchored_from": snap.reanchored_from,
        "alpha": snap.alpha,
        "decay_half_life_days": snap.decay_half_life_days,
        "profile_markdown": snap.profile_markdown,
        "profile_score": snap.profile_score.model_dump() if snap.profile_score else None,
        "claims": [{"text": c.text, "evidence_ids": c.evidence_ids} for c in snap.portrait_claims],
        "themes": [
            {
                "id": t.id,
                "label": t.label,
                "summary": t.summary,
                "weight": t.weight,
                "n_notes": len(t.note_ids),
                "fresh_notes": t.fresh_note_count,
                "exemplars": [
                    {"title": title, "source": source, "thumb": thumbs.get(title)}
                    for title, source in zip(
                        t.exemplar_titles[:3],
                        (t.exemplar_sources + [""] * 3)[:3],
                    )
                ],
                "evidence_ids": t.evidence_ids,
                "note_ids": t.note_ids,
            }
            for t in snap.themes
        ],
    }


@app.post("/api/profile/run")
def profile_run_api():
    # sync def: run_profile blocks on one Haiku call (~15-60 s) in the threadpool
    from ytk.synthesis import SynthesisTooSparse, run_profile

    try:
        snap, _ = run_profile()
    except SynthesisTooSparse as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"generated_at": snap.generated_at, "themes": len(snap.themes)}


@app.get("/api/themes")
def themes_get():
    from ytk.ui import themes

    try:
        return themes.load()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/api/themes/buckets")
async def themes_buckets_put(request: Request):
    from ytk.ui import themes

    try:
        saved = themes.save_buckets((await request.json()).get("buckets"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"buckets": saved}


@app.get("/api/words")
def words_list():
    from ytk.ui import words

    return {"words": words.list_words()}


@app.post("/api/words")
async def words_create(request: Request):
    from ytk.ui import words

    try:
        body = await request.json()
        seed = [str(k) for k in body.get("seed") or []]
        return {"slug": words.create_word(str(body.get("name") or ""), seed=seed)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/words/{slug}")
def words_get(slug: str):
    from ytk.ui import words

    try:
        return words.load_word(slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")


@app.post("/api/words/{slug}/step")
async def words_step(slug: str, request: Request):
    """Save the labels, then hand back the next posts and how well the word is learned."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import themes, words

    body = await request.json()
    try:
        labels = words.save_word(slug, body.get("yes"), body.get("seen"), no=body.get("no"))
        n = max(0, min(int(body.get("n") or 0), 30))
        exclude = [str(k) for k in body.get("exclude") or []]
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    def run() -> dict[str, Any]:
        order = words.stack_order(list(themes.load()["posts"]))
        yes, seen, no = labels["yes"], labels["seen"], labels["no"]
        w = words.load_word(slug)
        seed = w["seed"]
        if n and not seed and len(yes) < words.WARMUP:
            # Nothing taught yet: start from a search for the word instead of random pages.
            from ytk import store

            posts = themes.load()["posts"]
            captions = {k: str(p.get("label") or "") for k, p in posts.items()}
            seed = words.seed_by_search(slug, store._embed_query(w["name"]), captions)
        picks = words.step(slug, order, yes, seen, exclude, n, no=no, seed=seed)
        return {"picks": picks, "stats": words.stats(slug, yes, seen, no=no)}

    return await run_in_threadpool(run)


@app.get("/api/words/{slug}/looks")
async def words_looks(slug: str):
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import words

    try:
        return await run_in_threadpool(words.looks, slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")


@app.post("/api/words/{slug}/looks/member")
async def words_look_member(slug: str, request: Request):
    from ytk.ui import words

    body = await request.json()
    try:
        words.set_look_member(
            slug, str(body.get("look") or ""), str(body.get("key") or ""), bool(body.get("member"))
        )
    except (KeyError, FileNotFoundError):
        raise HTTPException(status_code=404, detail="no such look or post")
    return {"ok": True}


@app.post("/api/words/{slug}/looks/note")
async def words_look_note(slug: str, request: Request):
    from ytk.ui import words

    body = await request.json()
    try:
        words.save_look_note(slug, str(body.get("look") or ""), body.get("agree"), body.get("note"))
    except (KeyError, FileNotFoundError):
        raise HTTPException(status_code=404, detail="no such look")
    return {"ok": True}


@app.get("/api/words/{slug}/scores")
async def words_scores(slug: str):
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import words

    try:
        return await run_in_threadpool(words.scores, slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")


@app.post("/api/words/{slug}/judge")
async def words_judge(slug: str, request: Request):
    """One verdict from the field, then the scores as the model now reads them."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import words

    body = await request.json()
    try:
        words.judge(slug, str(body.get("key") or ""), str(body.get("verdict") or ""))
        return await run_in_threadpool(words.scores, slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/field")
def field_data():
    from fastapi.responses import FileResponse

    from ytk.ui import words

    f = words.CONTENT / "field" / "field.json"
    if not f.is_file():
        raise HTTPException(
            status_code=404, detail="not baked: uv run python scripts/field_bake.py"
        )
    return FileResponse(f, media_type="application/json")


@app.get("/api/field/kin")
async def field_kin():
    """Each post's nearest posts per model, and how far the image models agree about it."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import words

    out = await run_in_threadpool(words.kin)
    if out is None:
        raise HTTPException(status_code=503, detail="vectors still loading")
    return out


@app.post("/api/field/shared")
async def field_shared(request: Request):
    """What a brushed handful of posts have in common that the rest do not."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import themes, words

    keys = [str(k) for k in (await request.json()).get("keys") or []][:2000]

    def run() -> dict[str, Any]:
        posts = themes.load()["posts"]
        return words.shared(keys, {k: str(p.get("label") or "") for k, p in posts.items()})

    return await run_in_threadpool(run)


@app.post("/api/field/keep")
async def field_keep(request: Request):
    """Keep a brushed handful as a new word: they are its first posts that fit."""
    from ytk.ui import words

    body = await request.json()
    try:
        slug = words.create_word(str(body.get("name") or ""))
        # a name that is already a word gains the handful; its earlier answers stay
        w = words.load_word(slug)
        judged = {*w["yes"], *w["seen"], *w["no"]}
        fresh = [str(k) for k in body.get("keys") or [] if str(k) not in judged]
        words.save_word(slug, w["yes"] + fresh, w["seen"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"slug": slug}


@app.get("/api/field/creators")
async def field_creators():
    """Who made each post, so the page can gather a creator's posts."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import words

    return {"by": await run_in_threadpool(words.creators)}


@app.get("/api/field/atlas.jpg")
def field_atlas():
    from fastapi.responses import FileResponse

    from ytk.ui import words

    f = words.CONTENT / "field" / "atlas.jpg"
    if not f.is_file():
        raise HTTPException(status_code=404, detail="not baked")
    return FileResponse(f)


@app.get("/api/field/tile/{key}.jpg")
def field_tile(key: str):
    """One post up close: its cover on the left half, its depth on the right."""
    import re

    from fastapi.responses import FileResponse

    from ytk.ui import words

    f = words.CONTENT / "field" / "tiles" / f"{key}.jpg"
    if not re.fullmatch(r"[0-9a-f]{12}", key) or not f.is_file():
        raise HTTPException(status_code=404, detail="no tile")
    # a tile only changes with a bake: let the browser keep it for the day
    return FileResponse(f, headers={"Cache-Control": "max-age=86400"})


_MEDIAPIPE_DIR = Path.home() / ".ytk" / "mediapipe"
# the whole allowlist: a name outside it never reaches the filesystem
_MEDIAPIPE_FILES = {
    "hand_landmarker.task": "application/octet-stream",
    "face_landmarker.task": "application/octet-stream",
    "vision_wasm_internal.js": "text/javascript",
    # the browser's streaming compile refuses any other type
    "vision_wasm_internal.wasm": "application/wasm",
}


# HEAD is listed because FastAPI answers 405 to a HEAD on a GET-only route
@app.api_route("/api/cloud/mp/{name}", methods=["GET", "HEAD"])
def cloud_mediapipe(name: str):
    """One MediaPipe runtime file for /cloud: a model, or half of the wasm loader pair."""
    from fastapi.responses import FileResponse

    media_type = _MEDIAPIPE_FILES.get(name)
    if media_type is None:
        raise HTTPException(status_code=404, detail="no such file")
    f = _MEDIAPIPE_DIR / name
    if not f.is_file():
        raise HTTPException(status_code=404, detail="not fetched: run scripts/fetch_mediapipe.py")
    # checked on every load: a stale wasm pair against a newer page bundle does not start
    return FileResponse(f, media_type=media_type, headers={"Cache-Control": "no-cache"})


@app.get("/api/field/moving")
def field_moving():
    """The posts whose video has depth for every frame (scripts/field_video_depth.py)."""
    from ytk.ui import words

    d = words.CONTENT / "field" / "video"
    found = d.glob("[0-9a-f]*.mp4") if d.is_dir() else []
    return {"keys": sorted(f.stem for f in found if "." not in f.stem)}


@app.get("/api/field/video/{key}.mp4")
def field_video(key: str):
    """One post's video, twice as wide: the picture on the left, its depth on the right."""
    import re

    from fastapi.responses import FileResponse

    from ytk.ui import words

    f = words.CONTENT / "field" / "video" / f"{key}.mp4"
    if not re.fullmatch(r"[0-9a-f]{12}", key) or not f.is_file():
        raise HTTPException(status_code=404, detail="no video")
    return FileResponse(f, media_type="video/mp4")


@app.get("/api/pairs")
async def pairs_state():
    """Where the pairs sitting is, and the next pair to show."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import pairs

    return await run_in_threadpool(pairs.state)


@app.post("/api/pairs/answer")
async def pairs_answer(request: Request):
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import pairs

    body = await request.json()
    try:
        return await run_in_threadpool(pairs.answer, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/pairs/word/{slug}")
async def pairs_word(slug: str):
    """Two posts a word's model cannot place: which is more of the word."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import pairs

    try:
        return await run_in_threadpool(pairs.word_pair, slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")


@app.post("/api/pairs/word/{slug}")
async def pairs_word_answer(slug: str, request: Request):
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import pairs

    body = await request.json()
    try:
        return await run_in_threadpool(pairs.word_answer, slug, body)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/pairs/readout")
async def pairs_readout(early: bool = False):
    """What the answers say; closed while the sitting runs, so it cannot steer the answers."""
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import pairs

    if not early and not (await run_in_threadpool(pairs.state))["complete"]:
        raise HTTPException(status_code=409, detail="the sitting is not finished")
    return await run_in_threadpool(pairs.readout)


@app.get("/api/words/{slug}/readback")
async def words_readback(slug: str, top: int = 48):
    from starlette.concurrency import run_in_threadpool

    from ytk.ui import themes, words

    try:
        w = words.load_word(slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no word {slug!r}")

    def run() -> dict[str, Any]:
        posts = themes.load()["posts"]
        labels = {k: str(p.get("label") or "") for k, p in posts.items()}
        return words.readback(
            slug, w["yes"], w["seen"], labels, top=max(1, min(top, 600)), no=w["no"]
        )

    return await run_in_threadpool(run)


@app.get("/api/themes/media/{key}/{name}")
def themes_media(key: str, name: str):
    from fastapi.responses import FileResponse

    from ytk.ui import themes

    path = themes.media_path(key, name)
    if path is None:
        raise HTTPException(status_code=404, detail="no such media")
    return FileResponse(path)


_GARDEN_BUCKETS_PATH = user_path("garden_buckets.yaml", "grove_buckets.yaml")


@app.get("/api/garden-buckets")
async def garden_buckets_get():
    text = _GARDEN_BUCKETS_PATH.read_text(encoding="utf-8") if _GARDEN_BUCKETS_PATH.exists() else ""
    return {"text": text, "path": str(_GARDEN_BUCKETS_PATH)}


@app.put("/api/garden-buckets")
async def garden_buckets_put(request: Request):
    """Save the bucket file VERBATIM after validation — it is hand-authored
    yaml whose comments document the matching rules; round-tripping through a
    parser would destroy them."""
    import yaml

    raw = (await request.json()).get("text", "")
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=422, detail=f"invalid yaml: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("buckets"), list):
        raise HTTPException(status_code=422, detail="top level needs a 'buckets' list")
    names = []
    for i, b in enumerate(data["buckets"]):
        if not isinstance(b, dict) or not b.get("name"):
            raise HTTPException(status_code=422, detail=f"bucket {i} needs a name")
        names.append(str(b["name"]))
    if len(set(names)) != len(names):
        raise HTTPException(status_code=422, detail="duplicate bucket names")
    _GARDEN_BUCKETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    _GARDEN_BUCKETS_PATH.write_text(raw, encoding="utf-8")
    return {
        "saved": True,
        "buckets": names,
        "hint": "rebuild to apply: uv run --extra dev python -m scripts.garden_lab.dendro --rebuild",
    }


_GROWTH_PHILOSOPHY_PATH = Path.home() / ".ytk" / "growth_philosophy.md"

_GROWTH_PHILOSOPHY_DEFAULT = """---
glow_max: 0.35
asymmetry_min: 0.45
curvature_min: 0.3
saturation_max: 0.8
---

# Growth philosophy

Hard constraints live in the frontmatter above and are enforced by the
workbench. The prose below is for you (and a future LLM steering layer).

- Never reads as a graph: no hub-and-spoke, no straight radial spokes.
- Organic before geometric; asymmetric before balanced.
- Color belongs to the content: palettes come from the notes themselves.
"""


@app.get("/api/growth/philosophy")
async def growth_philosophy_get():
    if not _GROWTH_PHILOSOPHY_PATH.exists():
        _GROWTH_PHILOSOPHY_PATH.parent.mkdir(parents=True, exist_ok=True)
        _GROWTH_PHILOSOPHY_PATH.write_text(_GROWTH_PHILOSOPHY_DEFAULT, encoding="utf-8")
    return {
        "text": _GROWTH_PHILOSOPHY_PATH.read_text(encoding="utf-8"),
        "path": str(_GROWTH_PHILOSOPHY_PATH),
    }


@app.put("/api/growth/philosophy")
async def growth_philosophy_put(request: Request):
    """Save verbatim — hand-authored markdown, same contract as garden-buckets."""
    raw = (await request.json()).get("text", "")
    if not raw.strip():
        raise HTTPException(status_code=422, detail="empty philosophy")
    _GROWTH_PHILOSOPHY_PATH.parent.mkdir(parents=True, exist_ok=True)
    _GROWTH_PHILOSOPHY_PATH.write_text(raw, encoding="utf-8")
    return {"saved": True}


@app.get("/api/cover")
def cover_api(u: str):
    # sync def: first request per item downloads from the source CDN
    from fastapi.responses import FileResponse

    from ytk.ui import hub

    path = hub.cover_for(u)
    if path is None:
        raise HTTPException(status_code=404, detail="No cover")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000"})


def _item_id_for_note(note_path: str) -> str | None:
    """Map a vault note to its ytk_visual id via the url in its frontmatter."""
    import re

    p = Path(note_path).expanduser()
    if not p.is_file():
        return None
    head = p.read_text(errors="ignore")[:2000]
    if m := re.search(r"[?&]v=([\w-]{11})|youtu\.be/([\w-]{11})", head):
        return f"yt:{m.group(1) or m.group(2)}"
    if m := re.search(r"instagram\.com/(?:p|reel)/([\w-]+)", head):
        return f"ig:{m.group(1)}"
    return None


@app.get("/api/similar")
def similar_api(q: str = "", note: str = "", n: int = 8):
    # sync def: SigLIP inference runs in FastAPI's threadpool
    from ytk import visual as vis
    from ytk.store import get_visual_embedding, visual_similar

    item_id = None
    embedding = None
    if note:
        item_id = _item_id_for_note(note)
        if item_id is None or get_visual_embedding(item_id) is None:
            return []
    elif get_visual_embedding(q) is not None:
        item_id = q
    elif q:
        embedding = vis.embed_text(q)
    else:
        raise HTTPException(status_code=422, detail="q or note required")
    results = visual_similar(item_id=item_id, embedding=embedding, n=n)
    return [
        {
            "item_id": r.item_id,
            "source": r.source,
            "title": r.title,
            "url": r.url,
            "image_path": r.image_path,
            "note_path": r.note_path,
            "distance": r.distance,
        }
        for r in results
    ]


def _vault_note_path(rel_path: str) -> Path:
    """A viewer's note path (relative to the vault root) as the path the
    ledger and the store recorded: unresolved, but refused outside the brain."""
    from ytk import vault

    brain = vault.get_brain_path()
    note = brain.parent / rel_path
    if not note.resolve().is_relative_to(brain.resolve()) or note.suffix != ".md":
        raise HTTPException(status_code=400, detail="not a vault note")
    if not note.is_file():
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@app.get("/api/nearby")
def nearby_api(note: str):
    """Doc-to-doc neighbours of one note, computed per request (p50 41 ms
    on the live store), and whether a tap can link from it."""
    from ytk import connect, ledger, vault

    path = _vault_note_path(note)
    brain = vault.get_brain_path()
    conn = ledger.connect()
    try:
        linkable = ledger.item_for_note(conn, path, brain) is not None
    finally:
        conn.close()
    return {
        "linkable": linkable,
        "nearby": [
            {
                "target": c.target,
                "title": c.target_title,
                "cosine": round(c.cosine, 3),
                "path": str(Path(c.path).relative_to(brain.parent.resolve())) if c.path else None,
            }
            for c in connect.nearby(path)
        ],
    }


class NearbyLinkRequest(BaseModel):
    note: str
    target: str


@app.post("/api/nearby/link")
def nearby_link_api(req: NearbyLinkRequest):
    """The owner's tap: one argued clause, written through the connections
    apply path. 409 when the tap cannot apply; 502 when the argue call fails."""
    from ytk import connect, ledger

    path = _vault_note_path(req.note)
    conn = ledger.connect()
    try:
        linked = connect.link_nearby(conn, path, req.target, surface="hub")
    except connect.NearbyRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{type(exc).__name__}: {exc}") from exc
    finally:
        conn.close()
    return linked.model_dump()


_pending_sync_lock = __import__("threading").Lock()


def _kick_pending_sync() -> None:
    """Refresh the pending-covers index in the background, at most one at a time."""
    import threading

    def run():
        if not _pending_sync_lock.acquire(blocking=False):
            return
        try:
            from ytk import visual

            visual.sync_pending_visual()
        except Exception:
            pass
        finally:
            _pending_sync_lock.release()

    threading.Thread(target=run, daemon=True).start()


@app.get("/api/ready")
def ready_api():
    """Readiness of the search subsystem, for the UI's warming indicator.

    capture_problems surfaces dead capture sources (e.g. chat.db access lost
    to a TCC reset) so a broken pipeline is visible instead of silent."""
    from ytk.ui import hub

    return {"search": hub.search_ready(), "capture_problems": hub._CAPTURE_PROBLEMS}


@app.get("/api/imessage-warm")
def imessage_warm_api():
    """Still-warm self-note sessions, for the inbox 'brewing' card."""
    from ytk.ui import hub

    try:
        return {"warm": hub.imessage_warm()}
    except Exception:
        return {"warm": []}


@app.get("/api/inbox-search")
def inbox_search_api(q: str, n: int = 30, scope: str = "ingested"):
    """Visual+text search for the inbox picker.

    scope=ingested: note-backed covers (re-ingest candidates).
    scope=pending: covers of items waiting in the queue (find-to-drain)."""
    from ytk import visual
    from ytk.store import pending_visual_similar, visual_similar
    from ytk.vault import _get_brain_path

    if not q.strip():
        return {"results": []}
    from ytk.ui.hub import log_search_query

    log_search_query("/api/inbox-search", q)
    brain = _get_brain_path().resolve()
    try:
        embedding = visual.embed_text(q)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"embed failed: {exc}")

    if scope == "pending":
        _kick_pending_sync()  # pick up newly cached covers for next search
        hits = pending_visual_similar(embedding=embedding, n=n)
        return {
            "results": [
                {
                    "url": r.url,
                    "title": r.title,
                    "source": r.source,
                    "thumbnail": None,  # served via /api/cover?u= like grid cards
                    "pending": True,
                    "distance": r.distance,
                }
                for r in hits
            ]
        }

    # small over-fetch: a few indexed covers (old tiktok thumbs) lack urls
    hits = visual_similar(embedding=embedding, n=n + 10)

    out = []
    for r in hits:
        if not r.url:
            continue  # not re-ingestable without a url
        if len(out) >= n:
            break
        thumb = None
        try:
            p = Path(r.image_path).resolve()
            if p.is_relative_to(brain):
                thumb = str(p.relative_to(brain))
        except Exception:
            pass
        out.append(
            {
                "url": r.url,
                "title": r.title,
                "source": r.source,
                "thumbnail": thumb,
                "distance": r.distance,
            }
        )
    return {"results": out}


@app.post("/api/snap")
async def snap_api(request: Request, note: str = "", tags: str = ""):
    """Accept a raw image body (phone screenshot via Tailscale + iOS Shortcut).
    The note travels as a query param: POST /api/snap?note=...&tags=a,b"""
    from ytk.snap import save_snap

    body = await request.body()
    if len(body) < 100:
        raise HTTPException(status_code=422, detail="No image body")
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    note_path = save_snap(body, note.strip(), tag_list)
    return {"saved": note_path.name, "note": note.strip()}


@app.get("/api/visual-image")
def visual_image_api(id: str):
    from pathlib import Path as _P

    from fastapi.responses import FileResponse

    from ytk.store import get_visual_metadata, meta_str

    metadata = get_visual_metadata(id)
    if metadata is None:
        raise HTTPException(status_code=404, detail="Unknown item")
    p = _P(meta_str(metadata, "image_path"))
    allowed = (
        _P.home() / ".ytk" / "covers",
        _P(os.environ.get("OBSIDIAN_VAULT_PATH", "")).expanduser(),
    )
    rp = p.resolve()
    if not p.is_file() or not any(
        str(a) and rp.is_relative_to(a.resolve()) for a in allowed if str(a)
    ):
        raise HTTPException(status_code=404, detail="No image")
    return FileResponse(p, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/memo-audio/{name}")
async def memo_audio(name: str):
    """Serve a memo recording by basename from the memo audio dir only."""
    from fastapi.responses import FileResponse

    from ytk.memo import AUDIO_DIR

    root = AUDIO_DIR.resolve()
    target = (root / name).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target)


@app.get("/vault-media/{rel_path:path}")
async def vault_media(rel_path: str):
    from fastapi.responses import FileResponse

    from ytk.vault import _get_brain_path

    brain = _get_brain_path().resolve()
    target = (brain / rel_path).resolve()
    if not target.is_relative_to(brain) or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target)


# ---------------------------------------------------------------------------
# The experiment record (docs/assets), served for the /docs route
# ---------------------------------------------------------------------------


@app.get("/api/docs")
def docs_manifest_api():
    from ytk.ui.docs_record import assets_root, build_manifest

    root = assets_root()
    if root is None:
        return {"available": False, "sections": []}
    return {"available": True, "sections": build_manifest(root)}


@app.get("/api/docs/{section_id}")
def docs_section_api(section_id: str):
    from ytk.ui.docs_record import assets_root, read_section

    root = assets_root()
    section = read_section(root, section_id) if root else None
    if section is None:
        raise HTTPException(status_code=404, detail="Unknown section")
    return section


@app.get("/docs-media/{rel_path:path}")
async def docs_media(rel_path: str):
    from fastapi.responses import FileResponse

    from ytk.ui.docs_record import assets_root, resolve_media

    root = assets_root()
    target = resolve_media(root, rel_path) if root else None
    if target is None:
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@app.get("/favicon.svg")
async def favicon():
    from fastapi.responses import Response

    from ytk.config import load_config

    glyph = load_config().hub.favicon or "✦"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" rx="7" fill="#000"/>'
        '<text x="16" y="17" font-size="20" fill="#e2b04a" '
        'text-anchor="middle" dominant-baseline="central">'
        f"{glyph}</text></svg>"
    )
    return Response(svg, media_type="image/svg+xml")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@app.get("/api/settings")
async def settings_get():
    from ytk import reels
    from ytk.config import load_config
    from ytk.ui import hub

    cfg = load_config()
    state = reels.load_state(hub.STATE_PATH)
    return {
        "config": cfg.model_dump(mode="json"),
        "meta": {
            "restart_required_fields": ["hub.host", "hub.port"],
            "last_pulls": state.last_pulls,
            "last_pull_at": state.last_pull_at,
            "environment": _environment_info(),
        },
    }


def _environment_info() -> dict:
    """Read-only facts for the settings page: where data lives, which
    encoder epoch is serving, how the daemon is packaged."""
    from ytk import store, vault
    from ytk.chroma_runtime import active_store_info

    epoch = store.EMBEDDING_EPOCH
    return {
        "vault_path": str(vault._get_brain_path()),
        "chroma": active_store_info(),
        "embedding_epoch": epoch,
        "embedding_model": store._EPOCHS[epoch]["model"],
        "collections": store.epoch_collection_name("ytk_*"),
        "app_bundle": Path("/Applications/ytk.app").exists(),
        "garden_buckets_path": str(_GARDEN_BUCKETS_PATH),
    }


@app.put("/api/settings")
async def settings_put(request: Request):
    from pydantic import ValidationError

    from ytk.config import Config, load_config, save_config

    raw = await request.json()
    before = load_config()
    try:
        cfg = Config.model_validate(raw)
    except ValidationError as exc:
        # field-path -> message, so the page can render errors inline
        errors = [
            {"loc": ".".join(str(p) for p in e["loc"]), "msg": e["msg"]} for e in exc.errors()
        ]
        raise HTTPException(status_code=422, detail=errors)
    save_config(cfg)
    restart_required = cfg.hub.host != before.hub.host or cfg.hub.port != before.hub.port
    return {"saved": True, "restart_required": restart_required}


_GARDEN_DIR = user_path("garden", "grove")


@app.get("/api/garden")
async def garden_topology_api():
    """Per-bucket tree topology snapshots for the garden's data-native mode.

    Serves render data only: centroids and member maps are attach-time
    machinery (scripts/garden_lab/dendro.py) and stay server-side.
    """
    snaps = sorted(_GARDEN_DIR.glob("*.tree.json")) if _GARDEN_DIR.exists() else []
    if not snaps:
        raise HTTPException(
            status_code=404,
            detail="No garden topology built yet — run: "
            "uv run --extra dev python -m scripts.garden_lab.dendro",
        )
    buckets = []
    for p in snaps:
        snap = json.loads(p.read_text())
        bucket = {
            "bucket": snap["bucket"],
            "n_notes": snap["n_notes"],
            "built": snap.get("built"),
            "embedding_model": snap.get("embedding_model"),
            "params": snap.get("params"),
            "stability": snap.get("stability"),
            "nodes": [{k: v for k, v in n.items() if k != "centroid"} for n in snap["nodes"]],
        }
        if snap.get("palette"):
            bucket["palette"] = snap["palette"]
        buckets.append(bucket)
    return {"version": 1, "buckets": buckets}


class E7Response(BaseModel):
    trial: str
    choice: str
    confidence: int = Field(ge=1, le=5)
    rt_ms: int = Field(ge=0)


def _e7_manifest() -> dict:
    path = _GARDEN_DIR / "e7-manifest.json"
    if not path.exists():
        raise HTTPException(
            status_code=404, detail="no E7 manifest; run scripts.garden_lab.e7_manifest"
        )
    return json.loads(path.read_text())


def _e7_log(sha: str) -> list[dict]:
    path = _GARDEN_DIR / "e7-responses.jsonl"
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return [r for r in rows if r.get("manifest_sha") == sha]


@app.get("/api/garden/e7")
async def garden_e7_manifest():
    """The public E7 manifest (truth lives only in the private answer key,
    never in this file) plus completed trial ids for safe resume."""
    manifest = _e7_manifest()
    manifest["completed"] = [r["trial"] for r in _e7_log(manifest["sha256"])]
    return manifest


@app.post("/api/garden/e7/response")
async def garden_e7_response(resp: E7Response):
    """Validated, idempotent, append-only. Correctness is never computed
    here — the answer key is not readable by this process's code path."""
    from datetime import datetime

    manifest = _e7_manifest()
    trial = next((t for t in manifest["trials"] if t["trial"] == resp.trial), None)
    if trial is None:
        raise HTTPException(status_code=404, detail="unknown trial")
    allowed = trial["options"] if trial.get("options") else ["left", "right"]
    if resp.choice not in allowed:
        raise HTTPException(status_code=400, detail=f"choice must be one of {allowed}")
    prior = [r for r in _e7_log(manifest["sha256"]) if r["trial"] == resp.trial]
    if prior:
        same = prior[0]["choice"] == resp.choice and prior[0]["confidence"] == resp.confidence
        if same:
            return {"logged": True, "duplicate": True}
        raise HTTPException(status_code=409, detail="conflicting duplicate for this trial")
    row = {
        **resp.model_dump(),
        "manifest_sha": manifest["sha256"],
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with (_GARDEN_DIR / "e7-responses.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    return {"logged": True}


# module-level so tests monkeypatch the path; /api/map resolves its own copy
_ORB_MAP = Path.home() / ".ytk" / "map.json"
_ORB_BAKE = Path.home() / ".ytk" / "orb-spike"


@app.get("/api/orb")
async def orb_api():
    """The /orb sphere gallery: content points + precomputed sphere layouts.
    Thin by design — every coordinate comes from build_map.py --attach-sphere."""
    # the baked copy carries each tile's neighbors and the seats of newer notes
    baked = _ORB_BAKE / "map.json"
    source = baked if baked.exists() else _ORB_MAP
    if not source.exists():
        raise HTTPException(status_code=404, detail="No map built yet")
    data = json.loads(source.read_text())
    sphere = (data.get("content") or {}).get("sphere")
    if not sphere:
        raise HTTPException(
            status_code=404,
            detail="No sphere block — run: uv run python scripts/build_map.py --attach-sphere",
        )
    points = [
        {
            "p": p.get("p", ""),
            "t": p.get("t", ""),
            "c": p.get("c", ""),
            "u": p.get("u") or None,
            "d": p.get("d") or None,
            "th": p.get("th", -1),
            "thumb": p.get("thumb") or None,
            "ar": p.get("ar"),  # spike: thumbnail width/height when known
            "a": p.get("a") or None,  # spike: day the note was added, the order tiles arrive in
        }
        for p in data["points"]
        if "c3" in p
    ]
    themes = [g.get("label", "") for g in data["content"].get("groups", [])]
    return {"points": points, "themes": themes, "sphere": sphere}


def _orb_baked(name: str) -> Path:
    f = _ORB_BAKE / name
    if not f.is_file():
        raise HTTPException(
            status_code=404, detail="orb extras not baked: scripts/orb_spike/bake.sh"
        )
    return f


@app.get("/api/orb-ring")
def orb_ring():
    """The pending ring around the orb: one seat per queued item."""
    from fastapi.responses import FileResponse

    return FileResponse(_orb_baked("ring.json"), media_type="application/json")


@app.get("/api/orb-ring.jpg")
def orb_ring_atlas():
    from fastapi.responses import FileResponse

    return FileResponse(_orb_baked("ring.jpg"), media_type="image/jpeg")


@app.get("/api/orb-search")
def orb_search(q: str = "", n: int = 12):
    """A query scored against the orb's own tile vectors; writes no search log."""
    from ytk.ui import orb

    _orb_baked("orb_vecs.npy")
    return orb.search(q, max(1, min(n, 50)))


@app.get("/api/orb-pending")
def orb_pending(u: str, n: int = 6):
    from ytk.ui import orb

    _orb_baked("queue.json")
    return orb.pending(u, max(1, min(n, 20)))


@app.get("/api/orb-queue")
def orb_queue():
    from ytk.ui import orb

    _orb_baked("ring.json")
    return orb.queue()


@app.get("/api/galaxy")
async def galaxy_api():
    """The /galaxy view: precomputed orbits + theme planets from build_map.py."""
    if not _ORB_MAP.exists():
        raise HTTPException(status_code=404, detail="No map built yet")
    data = json.loads(_ORB_MAP.read_text())
    galaxy = (data.get("content") or {}).get("galaxy")
    if not galaxy:
        raise HTTPException(
            status_code=404,
            detail="No galaxy block — run: uv run python scripts/build_map.py",
        )
    return galaxy


# module-level so tests monkeypatch the path; same seam as _ORB_MAP
_GALAXY_TEX_DIR = Path.home() / ".ytk" / "galaxy_tex"


@app.get("/galaxy-tex/{name}")
async def galaxy_tex(name: str):
    """Serve a planet texture PNG by basename from the galaxy texture dir only."""
    from fastapi.responses import FileResponse

    if "/" in name or ".." in name:
        raise HTTPException(status_code=404, detail="Not found")
    target = _GALAXY_TEX_DIR / name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target)


@app.get("/api/map")
async def map_data_api():
    map_path = Path.home() / ".ytk" / "map.json"
    if not map_path.exists():
        map_path = _STATIC_DIR / "map.json"  # pre-runtime-dir builds
    if not map_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No map built yet — run: uv run python scripts/build_map.py",
        )
    from fastapi.responses import FileResponse

    return FileResponse(map_path, media_type="application/json")


@app.get("/docs/settings", response_class=HTMLResponse)
async def settings_docs():
    md = (_STATIC_DIR / "docs-settings.md").read_text(encoding="utf-8")
    # served as readable plain text in the hub theme; no markdown pipeline
    body = md.replace("&", "&amp;").replace("<", "&lt;")
    return HTMLResponse(
        '<!doctype html><html><head><meta charset="utf-8"><title>ytk settings docs</title>'
        '<link rel="stylesheet" href="/static/theme.css">'
        '<link rel="icon" href="/favicon.svg">'
        "<style>body{margin:0} header{display:flex;gap:1rem;padding:.8rem 1rem} "
        "header a{color:#e2b04a;text-decoration:none} "
        "pre{max-width:820px;margin:1.2rem auto;padding:0 1rem;white-space:pre-wrap;"
        "font-family:var(--serif);font-size:15px;line-height:1.55;letter-spacing:0}</style>"
        '</head><body><header><a href="/settings">&larr; settings</a></header>'
        f"<pre>{body}</pre></body></html>"
    )


# ---------------------------------------------------------------------------
# /atlas — the SAE head over the map (#183 rung 6). Annotation layer only:
# every endpoint reads ~/.ytk exports produced by experiments/sae_qwen;
# production search and the eval gate are never touched.
# ---------------------------------------------------------------------------

_ATLAS_JSON = Path.home() / ".ytk" / "atlas.json"
_ATLAS_FEATURES = Path.home() / ".ytk" / "atlas_features.json"
_ATLAS_SAE = Path.home() / ".ytk" / "atlas_sae.npz"
_ATLAS_DOCS = Path.home() / ".ytk" / "atlas_docs.json"
_atlas_rig: dict | None = None


def _get_atlas_rig() -> dict:
    """Numpy-only SAE rig, loaded once. Weights exported from the checkpoint
    so the hub never grows a torch dependency for one page."""
    global _atlas_rig
    if _atlas_rig is None:
        import numpy as np

        z = np.load(_ATLAS_SAE)
        _atlas_rig = {
            "W_enc": z["W_enc"],
            "b_enc": z["b_enc"],
            "b_pre": z["b_pre"],
            "W_dec": z["W_dec"],
            "maxa": z["maxa"],
            "docs": z["docs"],
            "k": int(z["k"]),
            "bg_std": float(z["bg_std"]) if "bg_std" in z.files else 0.0,
            "meta": json.loads(_ATLAS_DOCS.read_text()),
        }
    return _atlas_rig


@app.get("/api/atlas")
async def atlas_api():
    if not _ATLAS_JSON.exists():
        raise HTTPException(404, detail="No atlas built — run experiments/sae_qwen/atlas_bin.py")
    return json.loads(_ATLAS_JSON.read_text())


@app.get("/api/atlas/features")
async def atlas_features_api():
    if not _ATLAS_FEATURES.exists():
        raise HTTPException(
            404, detail="No feature cards — run experiments/sae_qwen/export_hub_features.py"
        )
    return json.loads(_ATLAS_FEATURES.read_text())


class AtlasKnobRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    latent: int = Field(ge=0, lt=2048)
    clamp: float = Field(ge=0.0, le=4.0)


@app.post("/api/atlas/knob")
async def atlas_knob(req: AtlasKnobRequest):
    """Section 35's intervention loop, live: encode the query, clamp one
    latent to a multiple of its corpus max, decode, retrieve over the cached
    doc bed. Both lists return so the top-10 never leaves the frame."""
    import numpy as np

    if not _ATLAS_SAE.exists() or not _ATLAS_DOCS.exists():
        raise HTTPException(
            404, detail="No SAE export — run experiments/sae_qwen/export_hub_assets.py"
        )
    rig = _get_atlas_rig()
    from ytk.store import _embed_query

    v = np.asarray(_embed_query(req.query), np.float32)
    pre = np.maximum((v - rig["b_pre"]) @ rig["W_enc"].T + rig["b_enc"], 0.0)
    top = np.argsort(-pre)[: rig["k"]]
    z = np.zeros_like(pre)
    z[top] = pre[top]

    def retrieve(code: np.ndarray) -> list[dict]:
        vv = code @ rig["W_dec"] + rig["b_pre"]
        vv = vv / (np.linalg.norm(vv) + 1e-12)
        sims = rig["docs"] @ vv
        order = np.argsort(-sims)
        seen: set[str] = set()
        out: list[dict] = []
        for i in order:
            m = rig["meta"][int(i)]
            if m["note_key"] in seen:
                continue
            seen.add(m["note_key"])
            out.append(
                {
                    "title": m["title"],
                    "kind": m["kind"],
                    "source": m["source"],
                    "sim": round(float(sims[i]), 4),
                }
            )
            if len(out) == 10:
                break
        # share: softmax over the list at the measured background-pair std —
        # raw cosines compress onto the corpus cone, shares restore contrast
        # (section 50); T is data from the export, never a typed constant
        t = float(rig.get("bg_std") or 0.0)
        if t > 0 and out:
            s = np.array([r["sim"] for r in out])
            e = np.exp((s - s.max()) / t)
            for r, sh in zip(out, e / e.sum()):
                r["share"] = round(float(sh), 4)
        return out

    zc = z.copy()
    zc[req.latent] = req.clamp * float(rig["maxa"][req.latent])
    active = [int(f) for f in top if pre[f] > 0]
    return {
        "base": retrieve(z),
        "clamped": retrieve(zc),
        "query_latents": [{"latent": f, "act": round(float(pre[f]), 4)} for f in active[:8]],
        "latent_max": round(float(rig["maxa"][req.latent]), 4),
    }


# ---------------------------------------------------------------------------
# React SPA (web/dist), served at the root
# ---------------------------------------------------------------------------

# When installed, the built SPA is bundled inside the package at ytk/ui/webdist
# (via the force-include in pyproject.toml). When running from a source checkout,
# it lives at the repo's web/dist. Prefer the bundled copy, fall back to source.
_PKG_DIST = Path(__file__).parent / "webdist"
_SRC_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
_WEB_DIST = _PKG_DIST if (_PKG_DIST / "index.html").exists() else _SRC_DIST

if (_WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_WEB_DIST / "assets"), name="app-assets")


@app.get("/app", response_class=HTMLResponse, include_in_schema=False)
@app.get("/app/{path:path}", response_class=HTMLResponse, include_in_schema=False)
def _spa_redirect(path: str = ""):
    # pre-cutover bookmarks: the SPA used to live under /app
    from fastapi.responses import RedirectResponse

    return RedirectResponse(f"/{path}", status_code=308)


# The SPA's client-side routes. Serving index.html only for these (rather
# than a blanket fallback) keeps real 404s for junk paths and traversal noise.
_SPA_ROUTES = {
    "",
    "atlas",
    "library",
    "inbox",
    "tags",
    "map",
    "garden",
    "growth",
    "profile",
    "settings",
    "channels",
    "orb",
    "galaxy",
    "recs",
    "docs",
    "transit",
    "packet",
    "themes",
    "artsy",
    "words",
    "pairs",
    "field",
}

# /docs/<NN-slug> section pages; /docs/settings never reaches the catch-all
# (registered earlier), and junk under /docs stays a real 404.
_DOCS_SECTION_RE = re.compile(r"^docs/\d{2}-[a-z0-9-]+$")
# /packet/<item id>: the packet page (#213), reachable from an ask card and
# from `ytk item`; junk under /packet stays a real 404.
_PACKET_RE = re.compile(r"^packet/\d+$")


# Registered last on purpose: FastAPI matches routes in registration order,
# so every API route, mount, and page above wins first.
@app.get("/", response_class=HTMLResponse)
@app.get("/{path:path}", response_class=HTMLResponse)
def _spa(path: str = "") -> HTMLResponse:
    clean = path.rstrip("/")
    if (
        clean not in _SPA_ROUTES
        and not _DOCS_SECTION_RE.match(clean)
        and not _PACKET_RE.match(clean)
    ):
        raise HTTPException(status_code=404)
    index = _WEB_DIST / "index.html"
    if not index.exists():
        return HTMLResponse("<h1>SPA not built - run: cd web && vp build</h1>", status_code=404)
    return HTMLResponse(index.read_text(encoding="utf-8"))
