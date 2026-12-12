import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { apiGet } from "../api/client";
import { useCreators, useField } from "../api/field";
import { mediaUrl, useThemes } from "../api/themes";
import type { WordLabels } from "../api/words";
import { useWords } from "../api/words";
import { poster } from "../components/PostMedia";
import { ErrorState } from "../components/StateViews";
import type { Atlas, Target } from "../lib/cloud/assign";
import { gridFor, rng, sampleImage } from "../lib/cloud/assign";
import { createGestures, stepGestures } from "../lib/cloud/gestures";
import type { CloudHandle } from "../lib/cloud/scene";
import { CARD, FINGERS, mountCloud, ROOM } from "../lib/cloud/scene";
import type { Tracker } from "../lib/cloud/track";
import type { Frame } from "../lib/cloud/types";
import besley from "../fonts/Besley-normal.woff2";
import besleyItalic from "../fonts/Besley-italic.woff2";

export const Route = createFileRoute("/cloud")({ component: CloudPage });

const FACE = '"Besley", Georgia, serif';
const TILE: [number, number] = [204, 362]; // a tile's cover half; its depth is the half beside it
const FIRST = "point clouds"; // the word the page opens on, when it has been taught
const SWEEP = 2.4; // seconds a key press takes to gather or let go
const NAME_WIDE = 1.25; // a name is one line: it may run wider than a cover stands tall
type Into = "cover" | "name";

function useFace() {
  useEffect(() => {
    for (const [src, style] of [[besley, "normal"], [besleyItalic, "italic"]] as const) {
      const f = new FontFace("Besley", `url(${src}) format("woff2")`, { style, weight: "400 900" });
      void f.load().then((face) => document.fonts.add(face)).catch(() => undefined);
    }
  }, []);
}

/** The atlas as a picture for the shader and as pixels for matching colors. */
function useAtlas(cols: number | undefined, cell: [number, number] | undefined) {
  const [atlas, setAtlas] = useState<{ image: HTMLImageElement; pixels: Atlas } | null>(null);
  useEffect(() => {
    if (!cols || !cell) return;
    const image = new Image();
    image.onload = () => {
      const c = new OffscreenCanvas(image.naturalWidth, image.naturalHeight);
      const g = c.getContext("2d", { willReadFrequently: true })!;
      g.drawImage(image, 0, 0);
      const { data } = g.getImageData(0, 0, c.width, c.height);
      setAtlas({ image, pixels: { data, width: c.width, cols, cell } });
    };
    image.src = "/api/field/atlas.jpg";
  }, [cols, cell]);
  return atlas;
}

/** One post's cover with its depth, as places for `n` points. */
async function coverTarget(key: string, aspect: number, n: number): Promise<Target> {
  const blob = await fetch(`/api/field/tile/${key}.jpg`).then((r) => (r.ok ? r.blob() : Promise.reject(new Error("no tile"))));
  const bmp = await createImageBitmap(blob);
  const [w, h] = TILE;
  const c = new OffscreenCanvas(w * 2, h);
  const g = c.getContext("2d", { willReadFrequently: true })!;
  g.drawImage(bmp, 0, 0, w * 2, h);
  bmp.close();
  return sampleImage(g.getImageData(0, 0, w, h).data, w, h, n, { aspect, depth: g.getImageData(w, 0, w, h).data });
}

/** A word set in the page's face, as places for `n` points. */
function nameTarget(name: string, n: number): Target {
  const w = 1200, h = 360;
  const c = new OffscreenCanvas(w, h);
  const g = c.getContext("2d", { willReadFrequently: true })!;
  g.textAlign = "center";
  g.textBaseline = "middle";
  let size = 300;
  do { size -= 8; g.font = `italic 700 ${size}px ${FACE}`; } while (g.measureText(name).width > w * 0.96 && size > 40);
  g.fillStyle = "#fff";
  g.fillText(name, w / 2, h / 2);
  const t = sampleImage(g.getImageData(0, 0, w, h).data, w, h, n, { aspect: w / h, floor: 0 });
  // dark points do not show on the dark ground: any brightness may land anywhere in a letter, the bright in front
  const next = rng(n);
  for (let k = 0; k < n; k++) {
    const v = next();
    t.color.fill(v * 255, k * 3, k * 3 + 3);
    t.pos[k * 3] *= NAME_WIDE;
    t.pos[k * 3 + 1] *= NAME_WIDE;
    t.pos[k * 3 + 2] = (v - 0.5) * 0.05;
  }
  return t;
}

/** A word in a row of words: brass with a rule under it when it is the one that is on. */
function Word({
  on, onClick, children, hint, size = "text-[19px]",
}: { on: boolean; onClick: () => void; children: React.ReactNode; hint?: string; size?: string }) {
  return (
    <button
      type="button"
      // a focused button would take the next space for itself
      onClick={(e) => { e.currentTarget.blur(); onClick(); }}
      className={`group relative cursor-pointer border-0 bg-transparent p-0 text-left leading-tight tracking-[-0.015em] transition-colors duration-200 ${size} ${
        on ? "text-accent" : "text-ink2 hover:text-ink"
      }`}
      style={{ fontFamily: FACE, fontWeight: on ? 620 : 480 }}
    >
      {children}
      {hint ? <span className="ml-2 text-[11px] font-normal opacity-50">{hint}</span> : null}
      <span className={`absolute -bottom-0.5 left-0 h-px bg-accent transition-all duration-300 ${on ? "w-full" : "w-0"}`} />
    </button>
  );
}

function CloudPage() {
  useFace();
  const field = useField();
  const data = field.data;
  const themes = useThemes();
  const words = useWords();
  const by = useCreators().data?.by;
  const atlas = useAtlas(data?.cols, data?.cell);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handsRef = useRef<HTMLCanvasElement>(null);
  const markRef = useRef<HTMLDivElement>(null);
  const fillRef = useRef<HTMLDivElement>(null);
  const sliderRef = useRef<HTMLDivElement>(null);
  const asked = useRef(0); // bumped by every start and stop of the hands; a start that finds it changed gives up
  const handle = useRef<CloudHandle | null>(null);
  const tracker = useRef<Tracker | null>(null);
  const gathered = useRef(0);
  const [mounted, setMounted] = useState(false);
  const [slug, setSlug] = useState<string | null>(null);
  const [into, setInto] = useState<Into>("cover");
  const [coverAt, setCoverAt] = useState(0);
  const [points, setPoints] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const [hands, setHands] = useState<"off" | "starting" | "on">("off");
  const [mirror, setMirror] = useState(false);
  const [trouble, setTrouble] = useState<string | null>(null);
  const [fps, setFps] = useState<number | null>(null);
  const [sharp, setSharp] = useState(false);

  const list = useMemo(() => words.data?.words ?? [], [words.data]);
  useEffect(() => {
    if (slug === null && list.length) setSlug((list.find((w) => w.name === FIRST) ?? list[0]).slug);
  }, [list, slug]);
  // the same cache entry /words reads, asked for only once a word is chosen
  const word = useQuery({
    queryKey: ["word", slug],
    queryFn: () => apiGet<WordLabels>(`/api/words/${slug}`),
    staleTime: Infinity,
    enabled: slug !== null,
  }).data;
  const name = list.find((w) => w.slug === slug)?.name ?? "";
  // the posts that were said yes to for this word, as places in the field's order
  const theme = useMemo(() => {
    if (!data || !word || !slug) return null;
    const at = new Map(data.keys.map((k, i) => [k, i]));
    return word.yes.map((k) => at.get(k)).filter((i): i is number => i !== undefined);
  }, [data, word, slug]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !data || !atlas) return;
    const h = mountCloud(
      canvas,
      {
        count: data.keys.length, aspect: data.aspect, seats: data.layouts.subject,
        image: atlas.image, atlas: atlas.pixels, atlasGrid: [data.cols, data.rows],
      },
      {
        onPick: setSelected,
        // the mark rides the gather each frame: placed here, never through React state
        onGather: (v) => {
          gathered.current = v;
          if (markRef.current) markRef.current.style.left = `${v * 100}%`;
          if (fillRef.current) fillRef.current.style.width = `${v * 100}%`;
          sliderRef.current?.setAttribute("aria-valuenow", String(Math.round(v * 100)));
        },
      },
    );
    handle.current = h;
    setMounted(true);
    const t = window.setInterval(() => setFps(Math.round(h.fps())), 1000);
    return () => { window.clearInterval(t); handle.current = null; setMounted(false); h.dispose(); };
  }, [data, atlas]);

  useEffect(() => {
    if (!mounted || !theme) return;
    setSelected(null);
    setCoverAt(0);
    setPoints(handle.current?.setTheme(theme, gridFor(theme.length)) ?? 0);
  }, [mounted, theme]);

  useEffect(() => {
    if (!mounted || !theme || !points || !data) return;
    let live = true;
    const land = (t: Target) => { if (live) handle.current?.setTarget(t); };
    if (into === "name") land(nameTarget(name, points));
    else {
      const post = theme[coverAt % theme.length];
      // a cover that cannot be read gives way to the name, so there is always something to gather into
      void coverTarget(data.keys[post], data.aspect[post], points).then(land, () => land(nameTarget(name, points)));
    }
    return () => { live = false; };
  }, [mounted, theme, points, into, coverAt, name, data]);

  useEffect(() => {
    if (mounted) handle.current?.show(selected);
    // the true picture comes in once its points have stood up as the coarse one
    setSharp(false);
    if (selected === null) return;
    const t = window.setTimeout(() => setSharp(true), 1000);
    return () => window.clearTimeout(t);
  }, [mounted, selected]);

  const sweep = useCallback(() => handle.current?.setGather(gathered.current > 0.5 ? 0 : 1, SWEEP), []);
  const step = useCallback((d: number) => {
    setInto("cover");
    setCoverAt((c) => (c + d + (theme?.length ?? 1)) % (theme?.length ?? 1));
  }, [theme]);

  const drawHands = useCallback((f: Frame | null) => {
    const c = handsRef.current, g = c?.getContext("2d");
    if (!c || !g) return;
    g.clearRect(0, 0, c.width, c.height);
    if (!f) return;
    const px = (p: Float32Array, j: number): [number, number] =>
      [(p[j * 3] / f.aspect / 2 + 0.5) * c.width, (0.5 - p[j * 3 + 1] / 2) * c.height];
    g.lineWidth = 1.5;
    for (const hand of f.hands) {
      g.strokeStyle = hand.pointing ? "#d9b46a" : `rgba(232, 226, 214, ${0.45 + 0.55 * (1 - hand.open)})`;
      g.beginPath();
      for (let e = 0; e < FINGERS.length; e += 2) {
        g.moveTo(...px(hand.points, FINGERS[e]));
        g.lineTo(...px(hand.points, FINGERS[e + 1]));
      }
      g.stroke();
    }
  }, []);

  const stopHands = useCallback(() => {
    asked.current++;
    tracker.current?.stop();
    tracker.current = null;
    handle.current?.setHands(null, null);
    drawHands(null);
    setHands("off");
  }, [drawHands]);

  const startHands = useCallback(async () => {
    const mine = ++asked.current;
    setTrouble(null);
    setHands("starting");
    try {
      // the tracker brings MediaPipe with it, so it loads only when asked for
      const { createTracker, faceEdges } = await import("../lib/cloud/track");
      if (mine !== asked.current) return;
      handle.current?.setFaceEdges(faceEdges());
      const state = createGestures();
      let last = 0;
      const t = createTracker((f) => {
        const dt = last ? Math.min(0.1, f.t - last) : 1 / 30;
        last = f.t;
        handle.current?.setHands(stepGestures(state, f, dt), f);
        drawHands(f);
      });
      tracker.current = t;
      await t.start();
      if (mine !== asked.current) return t.stop();
      setHands("on");
    } catch (e) {
      if (mine !== asked.current) return;
      tracker.current = null;
      setHands("off");
      setTrouble(e instanceof Error ? e.message : "the camera could not be opened");
    }
  }, [drawHands]);

  const toggleHands = useCallback(() => {
    if (hands === "off") void startHands();
    else stopHands();
  }, [hands, startHands, stopHands]);
  useEffect(() => () => { asked.current++; tracker.current?.stop(); tracker.current = null; }, []);
  useEffect(() => {
    handle.current?.setMirror(mirror && hands === "on");
    tracker.current?.setFace(mirror);
  }, [mirror, hands, mounted]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest?.("input, textarea")) return;
      const k = e.key.toLowerCase();
      if (e.key === "Escape") setSelected(null);
      else if (e.key === " ") { e.preventDefault(); sweep(); }
      else if (/^[1-9]$/.test(e.key) && list[Number(e.key) - 1]) setSlug(list[Number(e.key) - 1].slug);
      else if (e.key === "ArrowRight") step(1);
      else if (e.key === "ArrowLeft") step(-1);
      else if (k === "n") setInto((v) => (v === "name" ? "cover" : "name"));
      else if (k === "h") toggleHands();
      else if (k === "m") setMirror((v) => !v);
      else if (k === "r") handle.current?.resetHold();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [list, sweep, step, toggleHands]);

  if (field.isError) return <ErrorState error={field.error} onRetry={() => void field.refetch()} />;

  const key = data && selected !== null ? data.keys[selected] : null;
  const post = key ? themes.data?.posts[key] : undefined;
  const who = key ? by?.[key] : undefined;
  // the true picture, laid over its points where the scene stands them
  const ar = selected !== null && data ? Math.min(1.9, Math.max(0.5, data.aspect[selected])) : 1;
  const tall = `${(CARD * 100) / Math.max(1, ar)}%`;
  const slide = (e: React.PointerEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    handle.current?.setGather(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)));
  };
  const fold = key ? "opacity-0 [&_*]:pointer-events-none!" : "";

  return (
    <div className="relative min-h-0 flex-1 overflow-hidden bg-[#0a0a0c]" style={{ fontFamily: FACE }}>
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full cursor-grab touch-none active:cursor-grabbing" />
      {!mounted ? (
        <div className="absolute inset-0 grid place-items-center text-[15px] italic text-ink2">
          gathering {data ? data.keys.length.toLocaleString() : ""} covers
        </div>
      ) : null}

      <div className={`pointer-events-none absolute left-7 top-6 flex max-w-[46ch] flex-col gap-1.5 transition-opacity duration-500 ${fold}`}>
        {name && theme ? (
          <div className="text-[12px] italic text-ink2/70">
            {points.toLocaleString()} points from the {theme.length} posts you called {name}
          </div>
        ) : null}
        <div className="text-[12px] italic text-ink2/50">
          {hands === "on"
            ? "close a hand to gather them, open it to let them go; point to stir; two hands hold it, stretch it and turn it"
            : "drag to turn, scroll to come closer, hold shift and drag to stir, click a point for its post"}
        </div>
      </div>

      <div className={`pointer-events-none absolute bottom-7 left-7 flex flex-col gap-1.5 transition-opacity duration-500 ${fold}`}>
        <div className="mb-1 text-[12px] italic text-ink2/70">gather a word</div>
        <div className="pointer-events-auto flex flex-col items-start gap-1.5">
          {list.slice(0, 9).map((w, i) => (
            <Word key={w.slug} on={slug === w.slug} hint={String(i + 1)} onClick={() => setSlug(w.slug)}>
              {w.name}
            </Word>
          ))}
        </div>
        <div className="mt-4 text-[12px] italic text-ink2/70">into</div>
        <div className="pointer-events-auto flex items-baseline gap-5">
          <Word on={into === "cover"} size="text-[16px]" onClick={() => setInto("cover")}>one of its covers</Word>
          <Word on={false} hint="→" size="text-[14px]" onClick={() => step(1)}>another</Word>
          <Word on={into === "name"} hint="N" size="text-[16px]" onClick={() => setInto("name")}>its name</Word>
        </div>
        <div className="pointer-events-auto mt-3 flex items-center gap-3 text-[12px] italic text-ink2/70">
          <span>let go</span>
          <div
            role="slider"
            aria-label="how gathered"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={0}
            ref={sliderRef}
            tabIndex={0}
            onKeyDown={(e) => {
              const to = { ArrowLeft: gathered.current - 0.1, ArrowRight: gathered.current + 0.1, Home: 0, End: 1 }[e.key];
              if (to === undefined) return;
              e.stopPropagation();
              handle.current?.setGather(Math.min(1, Math.max(0, to)), 0.2);
            }}
            className="relative h-6 w-44 cursor-ew-resize touch-none"
            onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); slide(e); }}
            onPointerMove={(e) => { if (e.buttons) slide(e); }}
          >
            <div className="absolute left-0 right-0 top-1/2 h-px bg-ink2/40" />
            <div ref={fillRef} className="absolute left-0 top-1/2 h-px bg-accent" style={{ width: 0 }} />
            <div ref={markRef} className="absolute top-1 h-4 w-0.5 -translate-x-1/2 bg-accent" style={{ left: 0 }} />
          </div>
          <span>gathered</span>
          <span className="text-[11px] not-italic opacity-50">space</span>
        </div>
        <div className="pointer-events-auto mt-3 flex items-baseline gap-5">
          <Word on={hands !== "off"} hint="H" size="text-[16px]" onClick={toggleHands}>
            {hands === "starting" ? "opening the camera" : "use your hands"}
          </Word>
          {hands === "on" ? (
            <>
              <Word on={mirror} hint="M" size="text-[16px]" onClick={() => setMirror(!mirror)}>become it</Word>
              <Word on={false} hint="R" size="text-[14px]" onClick={() => handle.current?.resetHold()}>set it straight</Word>
            </>
          ) : null}
        </div>
        {trouble ? <div className="max-w-[40ch] text-[12px] italic text-accent">{trouble}</div> : null}
        {hands === "on" && mirror ? (
          <div className="max-w-[40ch] text-[12px] italic text-ink2/50">its points leave for your hands and your face while the camera sees them</div>
        ) : null}
      </div>

      <canvas
        ref={handsRef}
        width={200}
        height={150}
        className={`pointer-events-none absolute bottom-7 right-7 h-[150px] w-[200px] transition-opacity duration-500 ${hands === "on" && !key ? "opacity-100" : "opacity-0"}`}
      />

      {key ? (
        <div className="pointer-events-none absolute bottom-0 left-0 top-0 flex items-center justify-center" style={{ right: ROOM }}>
          <img
            key={key}
            src={(post && poster(key, post)) ?? mediaUrl(key, "f-0.jpg")}
            alt=""
            className={`object-cover transition-opacity duration-1000 ${sharp ? "opacity-100" : "opacity-0"}`}
            style={{ height: tall, aspectRatio: String(ar) }}
          />
        </div>
      ) : null}
      {key ? (
        <div
          className="absolute bottom-0 right-0 top-0 flex flex-col justify-center gap-5 pl-16 pr-9"
          style={{ width: ROOM, background: "linear-gradient(to right, transparent, #0a0a0cdd 38%)" }}
        >
          <p className="m-0 line-clamp-[9] text-[15px] leading-relaxed text-ink">{post?.label || "no caption"}</p>
          {who ? <div className="text-[13px] italic text-ink2">by {who}</div> : null}
          <div className="flex items-baseline gap-5 text-[13px]">
            {post?.url ? (
              <a href={post.url} target="_blank" rel="noreferrer" className="text-ink2 no-underline hover:text-ink">
                open the post
              </a>
            ) : null}
            <Word
              on={false}
              size="text-[13px]"
              onClick={() => {
                const at = theme?.indexOf(selected!) ?? -1;
                if (at >= 0) { setInto("cover"); setCoverAt(at); }
                setSelected(null);
                handle.current?.setGather(1, SWEEP);
              }}
            >
              gather into this one
            </Word>
            <Word on={false} hint="esc" size="text-[13px]" onClick={() => setSelected(null)}>back</Word>
          </div>
        </div>
      ) : null}

      {fps !== null && fps < 40 ? (
        <div className="pointer-events-none absolute right-4 top-3 text-[11px] italic text-ink2/50">{fps} frames a second</div>
      ) : null}
    </div>
  );
}
