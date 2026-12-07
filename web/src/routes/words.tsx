import { useEffect, useRef, useState } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { PlusIcon, SpeakerHighIcon, XIcon } from "@phosphor-icons/react";
import type { ThemePost } from "../api/themes";
import { useThemes } from "../api/themes";
import type { Labels, Readback, WordStats } from "../api/words";
import { createWord, readback, useWord, useWords, wordStep } from "../api/words";
import { PostMedia } from "../components/PostMedia";
import { HubControls } from "../components/HubControls";
import { Button } from "../components/ui/button";
import { IconButton } from "../components/ui/icon-button";
import { fitLine, flag, pct, refill, statsLine, topUp, turn } from "../lib/wordStack";
import "../styles.css";

export const Route = createFileRoute("/words")({
  component: WordsPage,
  validateSearch: (s: Record<string, unknown>): { w?: string } =>
    typeof s.w === "string" ? { w: s.w } : {},
});

const PAGE = 14;
const WAIT = "~"; // a flagged post's slot, waiting for the next pick

type Snapshot = { labels: Labels; page: string[] };

function WordsPage() {
  const { w } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const list = useWords();
  const themes = useThemes();
  const qc = useQueryClient();
  const [draft, setDraft] = useState("");
  const words = list.data?.words ?? [];
  const slug = w ?? words[0]?.slug;
  const current = words.find((x) => x.slug === slug);

  const add = async () => {
    const name = draft.trim();
    if (!name) return;
    const r = await createWord(name);
    setDraft("");
    await qc.invalidateQueries({ queryKey: ["words"] });
    void navigate({ search: { w: r.slug } });
  };

  const error = list.error ?? themes.error;
  if (error) {
    return (
      <p role="alert" className="p-8 text-live">
        {String(error)}
      </p>
    );
  }
  return (
    <div className="min-h-full bg-bg0 text-ink">
      <div className="mx-auto flex max-w-[1600px] flex-col gap-4 px-4 py-6">
        <div>
          <h1 className="m-0 bg-transparent! font-serif text-3xl! font-normal text-ink! normal-case!">
            Words
          </h1>
          <p className="mt-2 max-w-3xl text-base leading-7 text-ink2 normal-case!">
            Teach a word by showing it. Click posts the word fits and they leave the stack; press
            Space when nothing else on the page fits. After 30 it learns what you mean and picks
            part of each page. Read it back to see what it thinks the word means.
          </p>
        </div>
        <nav aria-label="Words" className="flex flex-wrap items-center gap-1.5">
          {words.map((x) => (
            <button
              key={x.slug}
              type="button"
              onClick={() => void navigate({ search: { w: x.slug } })}
              aria-pressed={x.slug === slug}
              className={`cursor-pointer rounded-md border px-2 py-1 text-sm ${x.slug === slug ? "border-live bg-bg2 text-ink" : "border-line bg-transparent text-ink2"}`}
            >
              {x.name} <span className="text-xs text-mute">{x.yes}</span>
            </button>
          ))}
          <form
            className="flex gap-1"
            onSubmit={(e) => {
              e.preventDefault();
              void add();
              (document.activeElement as HTMLElement | null)?.blur();
            }}
          >
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Teach a new word"
              aria-label="New word"
              className="w-44 rounded-md border border-line bg-bg1 px-2 py-1 text-sm text-ink"
            />
            <IconButton label="Add word" type="submit">
              <PlusIcon />
            </IconButton>
          </form>
        </nav>
        {current && themes.data ? (
          <WordStack key={current.slug} slug={current.slug} name={current.name} posts={themes.data.posts} />
        ) : (
          <p className="text-mute">{list.isLoading ? "Loading words…" : "Teach your first word."}</p>
        )}
      </div>
    </div>
  );
}

function WordStack({
  slug,
  name,
  posts,
}: {
  slug: string;
  name: string;
  posts: Record<string, ThemePost>;
}) {
  const word = useWord(slug);
  const qc = useQueryClient();
  const [state, setState] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<Snapshot[]>([]);
  const [stats, setStats] = useState<WordStats | null>(null);
  const [live, setLive] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [flash, setFlash] = useState(false);
  const [reading, setReading] = useState(false);
  // The server is asked one step at a time, each with the labels as they stand then.
  const current = useRef<Snapshot | null>(null);
  const chain = useRef<Promise<void>>(Promise.resolve());
  const started = useRef(false);
  const round = stats?.fit?.round ?? 0;

  const commit = (next: Snapshot) => {
    current.current = next;
    setState(next);
  };
  const ask = (n: number, fill: (picks: string[], now: Snapshot) => string[]) => {
    chain.current = chain.current
      .then(async () => {
        const now = current.current;
        if (!now) return;
        const shown = now.page.filter((k) => !k.startsWith(WAIT));
        const r = await wordStep(slug, now.labels, shown, n);
        const after = current.current ?? now;
        commit({ ...after, page: fill(r.picks, after) });
        setStats(r.stats);
        setNotice("saved");
        void qc.invalidateQueries({ queryKey: ["words"] });
      })
      .catch((e: unknown) => setNotice(`not saved: ${String(e)}`));
  };

  useEffect(() => {
    if (started.current || !word.data) return;
    started.current = true;
    commit({ labels: { yes: word.data.yes, seen: word.data.seen }, page: [] });
    ask(PAGE, (picks) => picks);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once, when the labels arrive
  }, [word.data]);

  // A new model landed: light the line for a moment.
  useEffect(() => {
    if (!round) return;
    setFlash(true);
    const t = window.setTimeout(() => setFlash(false), 1500);
    return () => window.clearTimeout(t);
  }, [round]);

  const remember = () => {
    const now = current.current;
    if (now) setHistory((h) => [...h, now]);
    setLive(null);
  };
  const onYes = (key: string) => {
    const now = current.current;
    if (!now) return;
    remember();
    commit({ labels: flag(now.labels, key), page: now.page.map((k) => (k === key ? WAIT + key : k)) });
    ask(1, (picks, after) => refill(after.page, WAIT + key, picks[0]));
  };
  const onTurn = () => {
    const now = current.current;
    if (!now) return;
    remember();
    const shown = now.page.filter((k) => !k.startsWith(WAIT));
    commit({ labels: turn(now.labels, shown), page: [] });
    ask(PAGE, (picks) => picks);
  };
  // A verdict given from the readback: saved at once, no new page asked for.
  const onJudge = (key: string, yes: boolean) => {
    const now = current.current;
    if (!now) return;
    remember();
    commit({
      labels: yes ? flag(now.labels, key) : turn(now.labels, [key]),
      page: now.page.filter((k) => k !== key),
    });
    ask(0, (_, after) => after.page);
  };
  const undo = () => {
    const prev = history.at(-1);
    if (!prev) return;
    setHistory((h) => h.slice(0, -1));
    commit(prev);
    // The snapshot may hold a page that was still loading: fill what it lacks.
    const missing = PAGE - prev.page.filter((k) => !k.startsWith(WAIT)).length;
    ask(missing, (picks, after) => topUp(after.page, picks, PAGE, WAIT));
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === " ") {
        e.preventDefault();
        onTurn();
      } else if (e.key === "z") undo();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (word.error) return <p className="text-live">{String(word.error)}</p>;
  if (!state) return <p className="text-mute">Loading the stack…</p>;
  const left = Object.keys(posts).length - state.labels.yes.length - state.labels.seen.length;

  return (
    <section aria-label={`Teach ${name}`} className="flex flex-col gap-3">
      <HubControls className="px-0 pt-0">
        <span className="text-sm text-mute">
          {state.labels.yes.length} {name} · {state.labels.seen.length} seen · {left} left
          {notice ? ` · ${notice}` : ""}
        </span>
        {stats ? <span className="text-sm text-ink2">{statsLine(stats, name)}</span> : null}
        {stats?.fit ? (
          <span
            aria-live="polite"
            className={`flex items-center gap-1.5 text-sm transition-colors duration-700 ${flash ? "text-live" : "text-mute"}`}
          >
            <span
              aria-hidden="true"
              className={`inline-block size-2 rounded-full transition-all duration-700 ${flash ? "scale-150 bg-live" : "bg-line"}`}
            />
            {fitLine(stats, name)}
          </span>
        ) : null}
      </HubControls>
      {state.page.length ? (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-3">
          {state.page.map((k) => {
            if (k.startsWith(WAIT))
              return <div key={k} className="aspect-[9/16] w-full rounded-card bg-bg1" />;
            const p = posts[k];
            if (!p) return null;
            return (
              <figure key={k} className="relative m-0 flex flex-col gap-1">
                <button
                  type="button"
                  className="block aspect-[9/16] w-full cursor-pointer overflow-hidden rounded-card border-0 p-0 hover:outline-2 hover:outline-live"
                  onClick={() => onYes(k)}
                  aria-label={`${name}: ${p.label}`}
                >
                  <PostMedia id={k} post={p} live={live === k} />
                </button>
                <button
                  type="button"
                  className="absolute top-1.5 right-1.5 grid size-8 cursor-pointer place-items-center rounded-full border-0 bg-bg0/80 text-ink"
                  onClick={() => setLive(live === k ? null : k)}
                  aria-label={`Play ${p.label} with sound`}
                  aria-pressed={live === k}
                >
                  <SpeakerHighIcon />
                </button>
                <figcaption className="truncate text-xs leading-4 text-mute">{p.label}</figcaption>
              </figure>
            );
          })}
        </div>
      ) : (
        <p className="text-mute">The stack is empty.</p>
      )}
      <div className="flex gap-2">
        <Button type="button" variant="secondary" onClick={onTurn}>
          Next page (Space)
        </Button>
        <Button type="button" variant="secondary" disabled={!history.length} onClick={undo}>
          Undo (Z)
        </Button>
        <Button type="button" variant="secondary" onClick={() => setReading(!reading)}>
          {reading ? "Hide the readback" : `Read back “${name}”`}
        </Button>
      </div>
      {reading ? (
        <ReadbackPanel
          slug={slug}
          name={name}
          posts={posts}
          round={round}
          labels={state.labels}
          onJudge={onJudge}
        />
      ) : null}
    </section>
  );
}

function Thumbs({ keys, posts }: { keys: string[]; posts: Record<string, ThemePost> }) {
  return (
    <div className="grid grid-cols-6 gap-2">
      {keys.map((k) => {
        const p = posts[k];
        return p ? (
          <figure key={k} className="m-0 flex flex-col gap-1">
            <div className="aspect-[9/16] w-full overflow-hidden rounded-card">
              <PostMedia id={k} post={p} />
            </div>
            <figcaption className="truncate text-xs text-mute">{p.label}</figcaption>
          </figure>
        ) : null;
      })}
    </div>
  );
}

const GALLERY = 48;

function ReadbackPanel({
  slug,
  name,
  posts,
  round,
  labels,
  onJudge,
}: {
  slug: string;
  name: string;
  posts: Record<string, ThemePost>;
  round: number;
  labels: Labels;
  onJudge: (key: string, yes: boolean) => void;
}) {
  const [data, setData] = useState<Readback | null>(null);
  const [error, setError] = useState("");
  const [top, setTop] = useState(GALLERY);
  const [again, setAgain] = useState(0);
  const [busy, setBusy] = useState(false);
  // Read again after each retrain, so the panel follows the labels.
  useEffect(() => {
    let gone = false;
    setBusy(true);
    readback(slug, top)
      .then((r) => !gone && setData(r))
      .catch((e: unknown) => !gone && setError(String(e)))
      .finally(() => !gone && setBusy(false));
    return () => {
      gone = true;
    };
  }, [slug, round, top, again]);

  if (error) return <p className="text-live">{error}</p>;
  if (!data) return <p className="text-mute">Reading “{name}” back…</p>;
  if (data.loading) return <p className="text-mute">The vectors are still loading.</p>;
  if (!data.ready)
    return <p className="text-mute">The readback needs {data.need} more “{name}” posts.</p>;

  const h = "m-0 font-serif text-lg! font-normal text-ink! normal-case!";
  const judged = new Set([...labels.yes, ...labels.seen]);
  const gallery = data.next.flatMap((key, i) => {
    const post = posts[key];
    return post && !judged.has(key) ? [{ key, post, score: data.next_scores[i] ?? 0 }] : [];
  });
  return (
    <section
      aria-label={`What ${name} means so far`}
      className="flex flex-col gap-5 rounded-card border border-line bg-bg1 p-4"
    >
      {gallery.length ? (
        <div className="flex flex-col gap-2">
          <h2 className={h}>What it thinks is “{name}”</h2>
          <p className="m-0 text-sm text-ink2">
            About {data.likely} of the {data.unjudged} posts you have not judged lean “{name}”.
            These are the ones it is surest of, surest first. Click one that fits; the × says
            it does not, which teaches it the most.
          </p>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-2">
            {gallery.map(({ key, score, post }) => (
              <figure key={key} className="relative m-0 flex flex-col gap-1">
                <button
                  type="button"
                  className="block aspect-[9/16] w-full cursor-pointer overflow-hidden rounded-card border-0 p-0 hover:outline-2 hover:outline-live"
                  onClick={() => onJudge(key, true)}
                  aria-label={`${name}: ${post.label}`}
                >
                  <PostMedia id={key} post={post} />
                </button>
                <button
                  type="button"
                  className="absolute top-1.5 right-1.5 grid size-7 cursor-pointer place-items-center rounded-full border-0 bg-bg0/80 text-ink"
                  onClick={() => onJudge(key, false)}
                  aria-label={`Not ${name}: ${post.label}`}
                >
                  <XIcon />
                </button>
                <figcaption className="truncate text-xs text-mute">
                  {pct(score)} · {post.label}
                </figcaption>
              </figure>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <Button type="button" variant="secondary" onClick={() => setTop(top + GALLERY)}>
              Show more
            </Button>
            <Button type="button" variant="secondary" onClick={() => setAgain(again + 1)}>
              Rank again with what I just said
            </Button>
            {busy ? <span className="text-sm text-mute">reading…</span> : null}
          </div>
        </div>
      ) : null}
      <p className="m-0 text-sm text-ink2">
        Bright lines beat what shuffled labels reach by chance; dim ones do not yet.
      </p>
      {data.spaces.length ? (
        <div className="flex flex-col gap-1">
          <h2 className={h}>Who sees it</h2>
          {data.spaces.map((s) => (
            <div key={s.name} className="flex items-center gap-2 text-sm">
              <span className="w-72 text-ink2">{s.name}</span>
              <span className="h-2 rounded-full bg-live" style={{ width: `${Math.max(0, s.skill - 0.5) * 400}px` }} />
              <span className="text-mute">{pct(s.skill)}</span>
            </div>
          ))}
          <p className="m-0 text-xs text-mute">
            How well each space alone tells your “{name}” posts from passed ones, on posts held
            out of training (chance 50%).
          </p>
        </div>
      ) : null}
      <div className="flex flex-col gap-1">
        <h2 className={h}>How it looks</h2>
        {data.traits.map((t) => (
          <p key={t.trait} className={`m-0 text-sm ${t.clear ? "text-ink" : "text-mute"}`}>
            {t.auc >= 0.5 ? t.more : `less: ${t.more}`}{" "}
            <span className="text-mute">
              (yours {t.yes}, passed {t.seen}; {pct(t.auc)})
            </span>
          </p>
        ))}
      </div>
      {data.phrases.length ? (
        <div className="flex flex-col gap-1">
          <h2 className={h}>Described as</h2>
          {data.phrases.map((p) => (
            <p key={p.phrase} className={`m-0 text-sm ${p.clear ? "text-ink" : "text-mute"}`}>
              {p.phrase} <span className="text-mute">{pct(p.auc)}</span>
            </p>
          ))}
          {data.unlike.some((p) => p.clear) ? (
            <p className="m-0 text-sm text-ink2">
              Unlike:{" "}
              {data.unlike
                .filter((p) => p.clear)
                .map((p) => p.phrase)
                .join(" · ")}
            </p>
          ) : null}
          {data.null ? (
            <p className="m-0 text-xs text-mute">
              Each phrase is scored against the post's fit to every phrase; shuffled labels
              reach {pct(data.null)} on their best one.
            </p>
          ) : null}
        </div>
      ) : null}
      {data.captions.length ? (
        <div className="flex flex-col gap-1">
          <h2 className={h}>Caption words that lean “{name}”</h2>
          <p className="m-0 text-sm text-ink2">
            {data.captions
              .filter((c) => c.z > 0)
              .map((c) => `${c.word} (${c.yes}/${c.seen})`)
              .join(" · ")}
          </p>
        </div>
      ) : null}
      {data.near_misses.length ? (
        <div className="flex flex-col gap-2">
          <h2 className={h}>Near misses: it was sure, you passed</h2>
          <Thumbs keys={data.near_misses} posts={posts} />
        </div>
      ) : null}
    </section>
  );
}
