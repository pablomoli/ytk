import { useEffect, useMemo, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { ArrowLeftIcon, PlusIcon, TrashIcon } from "@phosphor-icons/react";
import type { ThemeBucket, ThemePiece, ThemePost } from "../api/themes";
import { mediaUrl, useSaveBuckets, useThemes } from "../api/themes";
import {
  BUCKET_KEYS,
  addBucket,
  bucketOf,
  place,
  removeBucket,
  renameBucket,
} from "../lib/themeBuckets";
import { HubControls } from "../components/HubControls";
import { Button } from "../components/ui/button";
import { IconButton } from "../components/ui/icon-button";
import "../styles.css";

export const Route = createFileRoute("/themes")({ component: ThemesPage });

const pct = (x: number) => `${Math.round(x * 100)}%`;

function poster(key: string, post: ThemePost): string | undefined {
  if (post.frames) return mediaUrl(key, "f-0.jpg");
  if (post.slides) return mediaUrl(key, "slide-1.webp");
  return undefined;
}

/** One post: muted loop on hover; `live` plays it with sound and controls. */
function PostMedia({
  id,
  post,
  live = false,
  className = "",
}: {
  id: string;
  post: ThemePost;
  live?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const [broken, setBroken] = useState(false);
  const [slide, setSlide] = useState(1);
  const [hover, setHover] = useState(false);
  const still = poster(id, post);

  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    v.muted = !live;
    if (live || hover) void v.play().catch(() => undefined);
    else v.pause();
  }, [live, hover]);

  // Photo posts, and videos the browser cannot decode, step through their stills instead.
  const steps = post.video && !broken ? 0 : post.slides || post.frames;
  useEffect(() => {
    if (!(hover || live) || steps < 2) return;
    const t = window.setInterval(() => setSlide((s) => (s % steps) + 1), 900);
    return () => window.clearInterval(t);
  }, [hover, live, steps]);

  const box = `block h-full w-full bg-bg2 object-cover ${className}`;
  const events = { onMouseEnter: () => setHover(true), onMouseLeave: () => setHover(false) };
  if (post.video && !broken) {
    return (
      <video
        ref={ref}
        className={box}
        src={mediaUrl(id, post.video)}
        poster={still}
        muted
        loop
        playsInline
        preload="none"
        controls={live}
        onError={() => setBroken(true)}
        {...events}
      />
    );
  }
  const src = post.slides
    ? mediaUrl(id, `slide-${slide}.webp`)
    : post.frames
      ? mediaUrl(id, `f-${(slide - 1) % post.frames}.jpg`)
      : undefined;
  return src ? (
    <img className={box} src={src} alt="" loading="lazy" {...events} />
  ) : (
    <div className={`${box} grid place-items-center text-xs text-mute`} {...events}>
      no media
    </div>
  );
}

function PieceTile({
  piece,
  posts,
  bucket,
  bucketIndex,
  onPlace,
  onOpen,
}: {
  piece: ThemePiece;
  posts: Record<string, ThemePost>;
  bucket: ThemeBucket | undefined;
  bucketIndex: number;
  onPlace: () => void;
  onOpen: () => void;
}) {
  const [lead, ...rest] = piece.keys.filter((k) => posts[k]);
  const leadPost = lead ? posts[lead] : undefined;
  return (
    <article
      className={`flex flex-col overflow-hidden rounded-card border bg-bg1 ${bucket ? "border-live" : "border-line"}`}
      aria-label={piece.name}
    >
      <button
        type="button"
        className="group relative block aspect-[9/16] w-full cursor-pointer border-0 bg-transparent p-0"
        onClick={onPlace}
        aria-label={`Place ${piece.name} in the picked bucket`}
      >
        {lead && leadPost ? <PostMedia id={lead} post={leadPost} /> : null}
        <span className="pointer-events-none absolute inset-x-0 bottom-0 flex gap-0.5 p-1">
          {rest.slice(0, 4).map((k) => {
            const p = posts[k];
            const src = p ? poster(k, p) : undefined;
            return src ? (
              <img
                key={k}
                src={src}
                alt=""
                loading="lazy"
                className="aspect-[9/16] w-1/4 rounded-sm object-cover opacity-90"
              />
            ) : null;
          })}
        </span>
        {bucket ? (
          <span className="absolute top-1 left-1 rounded-sm bg-bg0/85 px-1.5 py-0.5 text-xs text-live">
            {bucketIndex < BUCKET_KEYS.length ? `${BUCKET_KEYS[bucketIndex]} ` : ""}
            {bucket.name}
          </span>
        ) : null}
      </button>
      <div className="flex flex-1 flex-col gap-1 p-2">
        <h3 className="m-0 font-serif text-sm leading-5 font-normal text-ink">{piece.name}</h3>
        <p className="m-0 text-xs text-mute">
          {piece.size} posts · {pct(piece.disputed)} disputed
        </p>
        {piece.leans.length ? (
          <p className="m-0 text-xs text-ink2">
            leans {piece.leans.map((l) => `${l.shelf} (${l.posts})`).join(", ")}
          </p>
        ) : null}
        <Button type="button" size="sm" variant="secondary" className="mt-auto" onClick={onOpen}>
          Watch all {piece.size}
        </Button>
      </div>
    </article>
  );
}

function PieceView({
  piece,
  posts,
  onBack,
}: {
  piece: ThemePiece;
  posts: Record<string, ThemePost>;
  onBack: () => void;
}) {
  const [live, setLive] = useState<string | null>(null);
  return (
    <section aria-label={`Posts in ${piece.name}`} className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <Button type="button" variant="secondary" size="sm" onClick={onBack}>
          <ArrowLeftIcon aria-hidden="true" /> Back
        </Button>
        <h2 className="m-0 font-serif text-xl! font-normal text-ink! normal-case!">{piece.name}</h2>
        <span className="text-sm text-mute">
          hover to preview, click to watch with sound · Esc to go back
        </span>
      </div>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-3">
        {piece.keys.map((k) => {
          const p = posts[k];
          if (!p) return null;
          return (
            <figure key={k} className="m-0 flex flex-col gap-1">
              <button
                type="button"
                className="block aspect-[9/16] w-full cursor-pointer overflow-hidden rounded-card border-0 p-0"
                onClick={() => setLive(live === k ? null : k)}
                aria-label={`Watch ${p.label}`}
              >
                <PostMedia id={k} post={p} live={live === k} />
              </button>
              <figcaption className="text-xs leading-4 text-ink2">
                <span className="text-mute">{p.source === "instagram" ? "IG" : "TT"} </span>
                {p.label}
              </figcaption>
            </figure>
          );
        })}
      </div>
    </section>
  );
}

function BucketRail({
  buckets,
  active,
  setActive,
  setBuckets,
}: {
  buckets: ThemeBucket[];
  active: string | null;
  setActive: (name: string | null) => void;
  setBuckets: (b: ThemeBucket[]) => void;
}) {
  const [draft, setDraft] = useState("");
  const add = () => {
    const next = addBucket(buckets, draft);
    if (next !== buckets) {
      setBuckets(next);
      setActive(draft.trim());
    }
    setDraft("");
  };
  return (
    <aside className="flex w-64 shrink-0 flex-col gap-2 self-start lg:sticky lg:top-4">
      <h2 className="m-0 font-serif text-lg! font-normal text-ink! normal-case!">Buckets</h2>
      <p className="m-0 text-xs leading-5 text-mute">
        Press a number to pick a bucket, then click pieces to drop them in. Click a placed piece
        again to take it out.
      </p>
      <ol className="m-0 flex list-none flex-col gap-1 p-0">
        {buckets.map((b, i) => (
          <li
            key={b.name}
            className={`flex items-center gap-2 rounded-md border px-2 py-1 ${active === b.name ? "border-live bg-bg2" : "border-line"}`}
          >
            <button
              type="button"
              className="flex flex-1 cursor-pointer items-baseline gap-2 border-0 bg-transparent p-0 text-left text-ink"
              onClick={() => setActive(active === b.name ? null : b.name)}
              aria-pressed={active === b.name}
            >
              <span className="w-3 text-xs text-mute">{BUCKET_KEYS[i] ?? ""}</span>
              <span
                className="flex-1 text-sm"
                onDoubleClick={() => {
                  const to = window.prompt("Rename bucket", b.name);
                  if (to) setBuckets(renameBucket(buckets, b.name, to));
                }}
              >
                {b.name}
              </span>
              <span className="text-xs text-mute">{b.keys.length}</span>
            </button>
            <IconButton
              label={`Delete ${b.name}`}
              onClick={() => {
                if (!b.pieces.length || window.confirm(`Delete ${b.name}? Its pieces go back.`)) {
                  setBuckets(removeBucket(buckets, b.name));
                  if (active === b.name) setActive(null);
                }
              }}
            >
              <TrashIcon />
            </IconButton>
          </li>
        ))}
      </ol>
      <form
        className="flex gap-1"
        onSubmit={(e) => {
          e.preventDefault();
          add();
          // Leave the field so the next number key picks a bucket instead of typing.
          (document.activeElement as HTMLElement | null)?.blur();
        }}
      >
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="New bucket"
          aria-label="New bucket name"
          className="min-w-0 flex-1 rounded-md border border-line bg-bg1 px-2 py-1 text-sm text-ink"
        />
        <IconButton label="Add bucket" type="submit">
          <PlusIcon />
        </IconButton>
      </form>
    </aside>
  );
}

function ThemesPage() {
  const query = useThemes();
  const save = useSaveBuckets();
  const [buckets, setBuckets] = useState<ThemeBucket[] | null>(null);
  const [active, setActive] = useState<string | null>(null);
  const [shelfIndex, setShelfIndex] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const dirty = useRef(false);

  useEffect(() => {
    if (query.data && buckets === null) setBuckets(query.data.buckets);
  }, [query.data, buckets]);

  const pieces = useMemo(() => {
    const m = new Map<string, ThemePiece>();
    for (const s of query.data?.shelves ?? []) for (const p of s.pieces) m.set(p.id, p);
    return m;
  }, [query.data]);

  const update = (next: ThemeBucket[]) => {
    dirty.current = true;
    setBuckets(next);
  };

  useEffect(() => {
    if (!buckets || !dirty.current) return;
    const t = window.setTimeout(() => {
      save.mutate(buckets, {
        onSuccess: () => setNotice("saved"),
        onError: (e) => setNotice(`not saved: ${String(e)}`),
      });
    }, 400);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- save identity changes every render
  }, [buckets]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Escape") return setOpen(null);
      const i = BUCKET_KEYS.indexOf(e.key as (typeof BUCKET_KEYS)[number]);
      const b = i >= 0 ? buckets?.[i] : undefined;
      if (b) setActive(b.name);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [buckets]);

  if (query.isError) {
    return (
      <p role="alert" className="p-8 text-live">
        {String(query.error)}
      </p>
    );
  }
  const data = query.data;
  if (!data || !buckets) return <p className="p-8 text-mute">Loading pieces…</p>;

  const shelf = data.shelves[shelfIndex];
  const openPiece = open ? pieces.get(open) : undefined;
  const placed = new Set(buckets.flatMap((b) => b.pieces));
  const shelfPlaced = shelf?.pieces.filter((p) => placed.has(p.id)).length ?? 0;

  const placePiece = (id: string) => {
    if (!active) {
      setNotice("pick a bucket first: press its number or click it");
      return;
    }
    update(place(buckets, id, active, pieces));
  };

  return (
    <div className="min-h-full bg-bg0 text-ink">
      <HubControls>
        <span className="text-sm text-mute">
          {placed.size} of {pieces.size} pieces placed
          {notice ? ` · ${notice}` : ""}
        </span>
      </HubControls>
      <div className="mx-auto flex max-w-[1600px] flex-col gap-6 px-4 py-6 lg:flex-row">
        <div className="flex min-w-0 flex-1 flex-col gap-4">
          <div>
            <h1 className="m-0 bg-transparent! font-serif text-3xl! font-normal text-ink! normal-case!">
              Themes
            </h1>
            <p className="mt-2 max-w-3xl text-base leading-7 text-ink2 normal-case!">
              Your saves, cut into small pieces by what they show and say. Build buckets out of
              them. Shelves with the most disputed pieces come first: a disputed post sits closer
              to another shelf than to its own.
            </p>
          </div>
          <nav aria-label="Shelves" className="flex flex-wrap gap-1.5">
            {data.shelves.map((s, i) => {
              const done = s.pieces.filter((p) => placed.has(p.id)).length;
              return (
                <button
                  key={s.name}
                  type="button"
                  onClick={() => {
                    setShelfIndex(i);
                    setOpen(null);
                  }}
                  aria-pressed={i === shelfIndex}
                  className={`cursor-pointer rounded-md border px-2 py-1 text-sm ${i === shelfIndex ? "border-live bg-bg2 text-ink" : "border-line bg-transparent text-ink2"}`}
                >
                  {s.name}{" "}
                  <span className="text-xs text-mute">
                    {pct(s.disputed)} · {done}/{s.pieces.length}
                  </span>
                </button>
              );
            })}
          </nav>
          {openPiece ? (
            <PieceView piece={openPiece} posts={data.posts} onBack={() => setOpen(null)} />
          ) : shelf ? (
            <section aria-label={shelf.name} className="flex flex-col gap-3">
              <p className="m-0 text-sm text-mute">
                {shelf.name}: {shelf.size} posts in {shelf.pieces.length} pieces,{" "}
                {pct(shelf.disputed)} disputed, {shelfPlaced} placed
              </p>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-3">
                {shelf.pieces.map((p) => {
                  const b = bucketOf(buckets, p.id);
                  return (
                    <PieceTile
                      key={p.id}
                      piece={p}
                      posts={data.posts}
                      bucket={b}
                      bucketIndex={b ? buckets.indexOf(b) : -1}
                      onPlace={() => placePiece(p.id)}
                      onOpen={() => setOpen(p.id)}
                    />
                  );
                })}
              </div>
            </section>
          ) : null}
        </div>
        <BucketRail
          buckets={buckets}
          active={active}
          setActive={setActive}
          setBuckets={update}
        />
      </div>
    </div>
  );
}
