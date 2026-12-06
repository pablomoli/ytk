import { useEffect, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { SpeakerHighIcon } from "@phosphor-icons/react";
import type { ArtsyData, ArtsyStats } from "../api/themes";
import { artsyStep, useArtsy, useThemes } from "../api/themes";
import { PostMedia } from "../components/PostMedia";
import { HubControls } from "../components/HubControls";
import { Button } from "../components/ui/button";
import { fitLine, flag, refill, statsLine, turn } from "../lib/artsyStack";
import "../styles.css";

export const Route = createFileRoute("/artsy")({ component: ArtsyPage });

const PAGE = 14;
const WAIT = "~"; // a flagged post's slot, waiting for the next pick

type Snapshot = { data: ArtsyData; page: string[] };

function ArtsyPage() {
  const themes = useThemes();
  const artsy = useArtsy();
  const [state, setState] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<Snapshot[]>([]);
  const [stats, setStats] = useState<ArtsyStats | null>(null);
  const [live, setLive] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [flash, setFlash] = useState(false);
  const round = stats?.fit?.round ?? 0;
  // The server is asked one step at a time, each with the labels as they stand then.
  const current = useRef<Snapshot | null>(null);
  const chain = useRef<Promise<void>>(Promise.resolve());
  const started = useRef(false);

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
        const r = await artsyStep(now.data, shown, n);
        const after = current.current ?? now;
        commit({ ...after, page: fill(r.picks, after) });
        setStats(r.stats);
        setNotice("saved");
      })
      .catch((e: unknown) => setNotice(`not saved: ${String(e)}`));
  };

  useEffect(() => {
    if (started.current || !artsy.data) return;
    started.current = true;
    commit({ data: artsy.data, page: [] });
    ask(PAGE, (picks) => picks);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once, when the labels arrive
  }, [artsy.data]);

  const remember = () => {
    const now = current.current;
    if (now) setHistory((h) => [...h, now]);
    setLive(null);
  };
  const onFlag = (key: string) => {
    const now = current.current;
    if (!now) return;
    remember();
    commit({ data: flag(now.data, key), page: now.page.map((k) => (k === key ? WAIT + key : k)) });
    ask(1, (picks, after) => refill(after.page, WAIT + key, picks[0]));
  };
  const onTurn = () => {
    const now = current.current;
    if (!now) return;
    remember();
    const shown = now.page.filter((k) => !k.startsWith(WAIT));
    commit({ data: turn(now.data, shown), page: [] });
    ask(PAGE, (picks) => picks);
  };
  const undo = () => {
    const prev = history.at(-1);
    if (!prev) return;
    setHistory((h) => h.slice(0, -1));
    commit(prev);
    ask(0, (_, after) => after.page);
  };

  // A new model landed: light the line for a moment.
  useEffect(() => {
    if (!round) return;
    setFlash(true);
    const t = window.setTimeout(() => setFlash(false), 1500);
    return () => window.clearTimeout(t);
  }, [round]);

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

  const posts = themes.data?.posts;
  const error = themes.error ?? artsy.error;
  if (error) {
    return (
      <p role="alert" className="p-8 text-live">
        {String(error)}
      </p>
    );
  }
  if (!state || !posts) return <p className="p-8 text-mute">Loading the stack…</p>;

  const left = Object.keys(posts).length - state.data.artsy.length - state.data.seen.length;

  return (
    <div className="min-h-full bg-bg0 text-ink">
      <HubControls>
        <span className="text-sm text-mute">
          {state.data.artsy.length} artsy · {state.data.seen.length} seen · {left} left
          {notice ? ` · ${notice}` : ""}
        </span>
        {stats ? <span className="text-sm text-ink2">{statsLine(stats)}</span> : null}
        {stats?.fit ? (
          <span
            aria-live="polite"
            className={`flex items-center gap-1.5 text-sm transition-colors duration-700 ${flash ? "text-live" : "text-mute"}`}
          >
            <span
              aria-hidden="true"
              className={`inline-block size-2 rounded-full transition-all duration-700 ${flash ? "scale-150 bg-live" : "bg-line"}`}
            />
            {fitLine(stats)}
          </span>
        ) : null}
      </HubControls>
      <div className="mx-auto flex max-w-[1600px] flex-col gap-4 px-4 py-6">
        <div>
          <h1 className="m-0 bg-transparent! font-serif text-3xl! font-normal text-ink! normal-case!">
            Artsy
          </h1>
          <p className="mt-2 max-w-3xl text-base leading-7 text-ink2 normal-case!">
            Click anything you find artsy and it leaves the stack. Hover to play, the speaker to
            hear it. When nothing else on the page is, press Space: the rest are marked seen and a
            new page comes up. Z undoes. After your first 30 flags the stack learns from them and
            picks part of each page; the line above says how well it guesses posts it has not
            learned from.
          </p>
        </div>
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
                    onClick={() => onFlag(k)}
                    aria-label={`Artsy: ${p.label}`}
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
          <Button
            type="button"
            variant="secondary"
            onClick={onTurn}
          >
            Next page (Space)
          </Button>
          <Button type="button" variant="secondary" disabled={!history.length} onClick={undo}>
            Undo (Z)
          </Button>
        </div>
      </div>
    </div>
  );
}
