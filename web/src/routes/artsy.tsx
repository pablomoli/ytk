import { useEffect, useMemo, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { SpeakerHighIcon } from "@phosphor-icons/react";
import type { ArtsyData } from "../api/themes";
import { useArtsy, useSaveArtsy, useThemes } from "../api/themes";
import { PostMedia } from "../components/PostMedia";
import { HubControls } from "../components/HubControls";
import { Button } from "../components/ui/button";
import { firstPage, flag, stackOrder, turn } from "../lib/artsyStack";
import "../styles.css";

export const Route = createFileRoute("/artsy")({ component: ArtsyPage });

const PAGE = 14;

type Snapshot = { data: ArtsyData; page: string[] };

function ArtsyPage() {
  const themes = useThemes();
  const artsy = useArtsy();
  const save = useSaveArtsy();
  const [state, setState] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<Snapshot[]>([]);
  const [live, setLive] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const dirty = useRef(false);

  const posts = themes.data?.posts;
  const order = useMemo(() => stackOrder(Object.keys(posts ?? {})), [posts]);

  useEffect(() => {
    if (state || !artsy.data || !order.length) return;
    setState({ data: artsy.data, page: firstPage(order, artsy.data, PAGE) });
  }, [artsy.data, order, state]);

  const go = (next: Snapshot) => {
    if (!state) return;
    dirty.current = true;
    setHistory((h) => [...h, state]);
    setState(next);
    setLive(null);
  };
  const undo = () => {
    const prev = history.at(-1);
    if (!prev) return;
    dirty.current = true;
    setHistory((h) => h.slice(0, -1));
    setState(prev);
  };

  useEffect(() => {
    if (!state || !dirty.current) return;
    const t = window.setTimeout(() => {
      save.mutate(state.data, {
        onSuccess: () => setNotice("saved"),
        onError: (e) => setNotice(`not saved: ${String(e)}`),
      });
    }, 400);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- save identity changes every render
  }, [state?.data]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === " " && state) {
        e.preventDefault();
        go(turn(order, state.data, state.page, PAGE));
      } else if (e.key === "z") undo();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const error = themes.error ?? artsy.error;
  if (error) {
    return (
      <p role="alert" className="p-8 text-live">
        {String(error)}
      </p>
    );
  }
  if (!state || !posts) return <p className="p-8 text-mute">Loading the stack…</p>;

  const left = order.length - state.data.artsy.length - state.data.seen.length;

  return (
    <div className="min-h-full bg-bg0 text-ink">
      <HubControls>
        <span className="text-sm text-mute">
          {state.data.artsy.length} artsy · {state.data.seen.length} seen · {left} left
          {notice ? ` · ${notice}` : ""}
        </span>
      </HubControls>
      <div className="mx-auto flex max-w-[1600px] flex-col gap-4 px-4 py-6">
        <div>
          <h1 className="m-0 bg-transparent! font-serif text-3xl! font-normal text-ink! normal-case!">
            Artsy
          </h1>
          <p className="mt-2 max-w-3xl text-base leading-7 text-ink2 normal-case!">
            Click anything you find artsy and it leaves the stack. Hover to play, the speaker to
            hear it. When nothing else on the page is, press Space: the rest are marked seen and a
            new page comes up. Z undoes.
          </p>
        </div>
        {state.page.length ? (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-3">
            {state.page.map((k) => {
              const p = posts[k];
              if (!p) return null;
              return (
                <figure key={k} className="relative m-0 flex flex-col gap-1">
                  <button
                    type="button"
                    className="block aspect-[9/16] w-full cursor-pointer overflow-hidden rounded-card border-0 p-0 hover:outline-2 hover:outline-live"
                    onClick={() => go(flag(order, state.data, state.page, k))}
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
            onClick={() => go(turn(order, state.data, state.page, PAGE))}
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
