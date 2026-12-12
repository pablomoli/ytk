import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { apiGet, queryClient } from "../api/client";
import type { Verdict as Said } from "../api/field";
import { judge, scoresKey, useAllScores, useCreators, useField, useKin, useShared } from "../api/field";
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
import type { Verdict } from "../lib/cloud/reach";
import type { Frame, Mode } from "../lib/cloud/types";
import besley from "../fonts/Besley-normal.woff2";
import besleyItalic from "../fonts/Besley-italic.woff2";

export const Route = createFileRoute("/cloud")({ component: CloudPage });

const FACE = '"Besley", Georgia, serif';
const TILE: [number, number] = [204, 362]; // a tile's cover half; its depth is the half beside it
const FIRST = "point clouds"; // the word the page opens on, when it has been taught
const SWEEP = 2.4; // seconds a key press takes to gather or let go
const NAME_WIDE = 1.25; // a name is one line: it may run wider than a cover stands tall
const PINCH_AT = 0.3; // shown in the camera overlay: the gap under which a pinch starts, as in reach.ts
const FIST_AT = 0.2; // and the openness under which a hand is a fist
const STEADY = 0.45; // seconds raised fingers must hold still before they change the word
const MOST = 400; // posts a pair of raised words gathers at most: the surest ones
const FINGERS_NAMED = ["index", "middle", "ring", "little"];
const MODES: { id: Mode; label: string; key: string }[] = [
  { id: "gather", label: "gather", key: "g" },
  { id: "reach", label: "reach in", key: "r" },
  { id: "fingers", label: "count words", key: "f" },
  { id: "slice", label: "slice", key: "s" },
  { id: "mirror", label: "mirror", key: "m" },
];
type Into = "cover" | "name";

/** Say one thing about each post for a word, one after another: each answer refits the word's model. */
let saying: Promise<unknown> = Promise.resolve(); // one answer at a time: the hub reads, changes and saves a word whole
function sayAll(slug: string, said: [string, Said][]): Promise<number> {
  const run = async () => {
    let done = 0;
    try {
      for (const [key, verdict] of said) {
        queryClient.setQueryData(scoresKey(slug), await judge(slug, key, verdict));
        done++;
      }
    } finally {
      await queryClient.invalidateQueries({ queryKey: ["word", slug] });
      await queryClient.invalidateQueries({ queryKey: ["words"] });
    }
    return done;
  };
  const next = saying.then(run, run);
  saying = next.catch(() => undefined);
  return next;
}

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
  const kin = useKin().data;
  const atlas = useAtlas(data?.cols, data?.cell);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handsRef = useRef<HTMLCanvasElement>(null);
  const feedRef = useRef<HTMLVideoElement>(null);
  const readRef = useRef<HTMLDivElement>(null); // what each hand reads as, written each camera frame without React
  const markRef = useRef<HTMLDivElement>(null);
  const fillRef = useRef<HTMLDivElement>(null);
  const sliderRef = useRef<HTMLDivElement>(null);
  const asked = useRef(0); // bumped by every start and stop of the hands; a start that finds it changed gives up
  const handle = useRef<CloudHandle | null>(null);
  const tracker = useRef<Tracker | null>(null);
  const gathered = useRef(0);
  const modeRef = useRef<Mode>("gather");
  const reads = useRef(0); // camera frames read since the last count
  const raised = useRef({ shown: "", since: 0 }); // the fingers last seen up, and since when
  const [mounted, setMounted] = useState(false);
  const [slug, setSlug] = useState<string | null>(null);
  const [into, setInto] = useState<Into>("cover");
  const [coverAt, setCoverAt] = useState(0);
  const [points, setPoints] = useState(0);
  // a post brought forward: out of the gathered thing as points, or off the sphere as its picture
  const [selected, setSelected] = useState<{ post: number; from: "thing" | "sphere" } | null>(null);
  const [hands, setHands] = useState<"off" | "starting" | "on">("off");
  const [mode, setMode] = useState<Mode>("gather");
  const [mirror, setMirror] = useState(false);
  const [combo, setCombo] = useState<number[]>([]);
  const [scoop, setScoop] = useState<number[] | null>(null);
  const [zone, setZone] = useState<Verdict | null>(null);
  const [tossed, setTossed] = useState<{ slug: string; name: string; was: [string, Said][]; verdict: Verdict } | null>(null);
  const [trouble, setTrouble] = useState<string | null>(null);
  const [fps, setFps] = useState<number | null>(null);
  const [readRate, setReadRate] = useState(0);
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
  const lit = list.find((w) => w.slug === slug)?.name ?? "";
  // a finger stands for one of the first four words; their readings are only asked for in that mode
  const fingerWords = useMemo(() => list.slice(0, FINGERS_NAMED.length), [list]);
  const readings = useAllScores(mode === "fingers" ? fingerWords.map((w) => w.slug) : []);
  const both = useMemo(() => {
    if (mode !== "fingers" || !combo.length || !data) return null;
    const sets = combo.map((k) => readings.find((r) => r.name === fingerWords[k]?.name));
    if (sets.some((s) => !s)) return null;
    // a post belongs when every raised word's model reads it as more likely yes than no
    const at = new Map(data.keys.map((k, i) => [k, i]));
    const least = (key: string) => Math.min(...sets.map((s) => s!.p[key] ?? 0));
    const posts = data.keys.filter((key) => least(key) >= 0.5).sort((a, b) => least(b) - least(a)).slice(0, MOST);
    return { posts: posts.map((k) => at.get(k)!), name: combo.map((k) => fingerWords[k].name).join(" + ") };
  }, [mode, combo, data, readings, fingerWords]);
  const name = both ? both.name : lit;
  // the posts the thing is made of, as places in the field's order
  const theme = useMemo(() => {
    if (both) return both.posts;
    if (!data || !word || !slug) return null;
    const at = new Map(data.keys.map((k, i) => [k, i]));
    return word.yes.map((k) => at.get(k)).filter((i): i is number => i !== undefined);
  }, [both, data, word, slug]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !data || !atlas) return;
    const h = mountCloud(
      canvas,
      {
        count: data.keys.length, aspect: data.aspect, seats: data.layouts.subject,
        image: atlas.image, atlas: atlas.pixels, atlasGrid: [data.cols, data.rows],
        tile: (i) => `/api/field/tile/${data.keys[i]}.jpg`,
      },
      {
        onPick: (post) => setSelected(post === null ? null : { post, from: "thing" }),
        onOpen: (post) => setSelected(post === null ? null : { post, from: "sphere" }),
        onScoop: (posts) => { setScoop(posts); if (posts) setTossed(null); },
        onZone: setZone,
        onToss: (posts, verdict) => tossRef.current(posts, verdict),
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
    // the stills script drives scripted hands through this; it is not in a built page
    if (import.meta.env.DEV) (window as unknown as { cloud?: CloudHandle }).cloud = h;
    setMounted(true);
    const t = window.setInterval(() => {
      setFps(Math.round(h.fps()));
      setReadRate(reads.current);
      reads.current = 0;
    }, 1000);
    return () => { window.clearInterval(t); handle.current = null; setMounted(false); h.dispose(); };
  }, [data, atlas]);

  // the nearest posts speak in their own order; bring them into the field's
  useEffect(() => {
    if (!mounted || !data || !kin) return;
    const at = new Map(data.keys.map((k, i) => [k, i]));
    const toField = kin.keys.map((k) => at.get(k) ?? -1);
    const fromField = new Map(toField.map((i, j) => [i, j]));
    handle.current?.setKin((post) => (kin.near.subject[fromField.get(post) ?? -1] ?? []).map((j) => toField[j]).filter((i) => i >= 0));
  }, [mounted, data, kin]);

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
    // raised fingers always spell what they stand for
    if (into === "name" || both || !theme.length) land(nameTarget(name || "nothing", points));
    else {
      const post = theme[coverAt % theme.length];
      // a cover that cannot be read gives way to the name, so there is always something to gather into
      void coverTarget(data.keys[post], data.aspect[post], points).then(land, () => land(nameTarget(name, points)));
    }
    return () => { live = false; };
  }, [mounted, theme, points, into, coverAt, name, data, both]);

  const posts = themes.data?.posts;
  useEffect(() => {
    const h = handle.current;
    if (!mounted || !h) return;
    h.show(selected?.from === "thing" ? selected.post : null);
    // the true picture comes in once its points have stood up as the coarse one
    setSharp(false);
    if (selected?.from !== "thing") return;
    const t = window.setTimeout(() => setSharp(true), 1000);
    return () => window.clearTimeout(t);
  }, [mounted, selected]);
  useEffect(() => {
    const h = handle.current;
    if (!mounted || !h) return;
    if (selected?.from === "sphere" && data) {
      const key = data.keys[selected.post], post = posts?.[key];
      h.open(selected.post, (post && poster(key, post)) ?? mediaUrl(key, "f-0.jpg"), post?.video ? mediaUrl(key, post.video) : undefined);
    } else h.open(null);
  }, [mounted, selected, data, posts]);

  // a tossed handful is said yes or no to, one post after another, for the lit word
  const toss = useCallback(
    (tossedPosts: number[], verdict: Verdict) => {
      if (!slug || !data) return;
      const keys = tossedPosts.map((i) => data.keys[i]);
      // what each post was called before, so taking the toss back puts that back
      const before = (k: string): Said => (word?.yes.includes(k) ? "yes" : word?.no.includes(k) ? "no" : word?.seen.includes(k) ? "seen" : "clear");
      setTossed({ slug, name: lit, was: keys.map((k) => [k, before(k)]), verdict });
      sayAll(slug, keys.map((k) => [k, verdict])).catch(() => {
        setTossed(null);
        setTrouble(`not every post was marked ${verdict}: the hub did not answer`);
      });
    },
    [slug, data, lit, word],
  );
  const tossRef = useRef(toss);
  tossRef.current = toss;

  const sweep = useCallback(() => handle.current?.setGather(gathered.current > 0.5 ? 0 : 1, SWEEP), []);
  const step = useCallback((d: number) => {
    setInto("cover");
    setCoverAt((c) => (c + d + (theme?.length ?? 1)) % (theme?.length ?? 1));
  }, [theme]);

  const drawHands = useCallback((f: Frame | null) => {
    const c = handsRef.current, g = c?.getContext("2d");
    if (!c || !g) return;
    if (c.width !== c.clientWidth || c.height !== c.clientHeight) { c.width = c.clientWidth; c.height = c.clientHeight; }
    g.clearRect(0, 0, c.width, c.height);
    if (readRef.current) readRef.current.textContent = f?.hands.length ? "" : "no hand in view";
    if (!f) return;
    reads.current++;
    // the camera's picture covers the page, so a hand's place is scaled the way the picture is
    const view = c.width / Math.max(1, c.height), cover = Math.max(1, view / f.aspect);
    const px = (p: Float32Array, k: number): [number, number] =>
      [((p[k * 3] * cover) / view / 2 + 0.5) * c.width, (0.5 - (p[k * 3 + 1] * cover) / 2) * c.height];
    const said: string[] = [];
    for (const hand of f.hands) {
      const out = hand.fingers.filter(Boolean).length;
      // the same rules the scene reads a hand by
      const reading =
        hand.pinch < PINCH_AT && hand.fingers.slice(1).filter(Boolean).length >= 2 ? "pinch"
        : out === 0 && hand.open < FIST_AT ? "fist"
        : hand.pointing ? "pointing"
        : "open";
      g.strokeStyle = reading === "open" ? "rgba(232, 226, 214, 0.55)" : "#d9b46a";
      g.lineWidth = 1.5;
      g.beginPath();
      for (let e = 0; e < FINGERS.length; e += 2) {
        g.moveTo(...px(hand.points, FINGERS[e]));
        g.lineTo(...px(hand.points, FINGERS[e + 1]));
      }
      g.stroke();
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (let k = 0; k < 21; k++) {
        const [x, y] = px(hand.points, k);
        x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
      }
      g.lineWidth = 1;
      g.strokeRect(x0 - 12, y0 - 12, x1 - x0 + 24, y1 - y0 + 24);
      const up = hand.fingers.map((on, k) => (on ? FINGERS_NAMED[k] : "")).filter(Boolean).join(", ") || "no finger";
      said.push(`${hand.side} hand: ${reading}\nopen ${hand.open.toFixed(2)}, pinch ${hand.pinch.toFixed(2)}, ${up} up`);
    }
    if (readRef.current && said.length) readRef.current.textContent = said.join("\n");
  }, []);

  // which fingers are up, once they have held still: a wave of the hand must not change the word
  const readFingers = useCallback((f: Frame) => {
    if (modeRef.current !== "fingers") return;
    const hand = f.hands[0];
    if (!hand) return;
    const up = hand.fingers.flatMap((on, k) => (on ? [k] : []));
    const shown = up.join("");
    const r = raised.current;
    if (shown !== r.shown) { r.shown = shown; r.since = f.t; return; }
    if (f.t - r.since < STEADY) return;
    setCombo((now) => (now.join("") === shown ? now : up));
  }, []);

  const stopHands = useCallback(() => {
    asked.current++;
    tracker.current?.stop();
    tracker.current = null;
    handle.current?.setHands(null, null);
    handle.current?.setCamera(null);
    if (feedRef.current) feedRef.current.srcObject = null;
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
        readFingers(f);
      });
      tracker.current = t;
      await t.start();
      if (mine !== asked.current) return t.stop();
      handle.current?.setCamera(t.video);
      // the same camera, shown behind the sphere
      if (feedRef.current) feedRef.current.srcObject = t.video?.srcObject ?? null;
      setHands("on");
    } catch (e) {
      if (mine !== asked.current) return;
      tracker.current = null;
      setHands("off");
      setTrouble(e instanceof Error ? e.message : "the camera could not be opened");
    }
  }, [drawHands, readFingers]);

  const toggleHands = useCallback(() => {
    if (hands === "off") void startHands();
    else stopHands();
  }, [hands, startHands, stopHands]);
  useEffect(() => () => { asked.current++; tracker.current?.stop(); tracker.current = null; }, []);
  useEffect(() => {
    handle.current?.setMirror(mirror && hands === "on");
    tracker.current?.setFace(mirror && mode === "gather");
  }, [mirror, hands, mounted, mode]);

  const choose = useCallback((m: Mode) => {
    modeRef.current = m;
    setMode(m);
    setCombo([]);
    raised.current.shown = "";
    // these two are nothing without the camera
    if ((m === "fingers" || m === "mirror") && hands === "off") void startHands();
  }, [hands, startHands]);
  useEffect(() => {
    if (!mounted) return;
    handle.current?.setMode(mode);
    // in the mirror the points stand as the camera's picture, so the thing is let go
    if (mode === "mirror" || mode === "reach" || mode === "slice") handle.current?.setGather(0, 1);
  }, [mounted, mode]);
  useEffect(() => {
    if (mounted && mode === "fingers") handle.current?.setGather(combo.length ? 1 : 0, combo.length ? SWEEP : 1.2);
  }, [mounted, mode, combo]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest?.("input, textarea")) return;
      const k = e.key.toLowerCase();
      const m = MODES.find((x) => x.key === k);
      if (e.key === "Escape") setSelected(null);
      else if (e.key === " ") { e.preventDefault(); sweep(); }
      else if (/^[1-9]$/.test(e.key) && list[Number(e.key) - 1]) setSlug(list[Number(e.key) - 1].slug);
      else if (e.key === "ArrowRight") step(1);
      else if (e.key === "ArrowLeft") step(-1);
      else if (m) choose(m.id);
      else if (k === "n") setInto((v) => (v === "name" ? "cover" : "name"));
      else if (k === "h") toggleHands();
      else if (k === "b") setMirror((v) => !v);
      else if (k === "t") handle.current?.resetHold();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [list, sweep, step, toggleHands, choose]);

  const scoopKeys = useMemo(() => (scoop && data ? scoop.map((i) => data.keys[i]) : null), [scoop, data]);
  const shared = useShared(scoopKeys);

  if (field.isError) return <ErrorState error={field.error} onRetry={() => void field.refetch()} />;

  const key = data && selected ? data.keys[selected.post] : null;
  const post = key ? posts?.[key] : undefined;
  const who = key ? by?.[key] : undefined;
  // the true picture, laid over its points where the scene stands them
  const ar = selected && data ? Math.min(1.9, Math.max(0.5, data.aspect[selected.post])) : 1;
  const tall = `${(CARD * 100) / Math.max(1, ar)}%`;
  const slide = (e: React.PointerEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    handle.current?.setGather(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)));
  };
  const fold = key ? "opacity-0 [&_*]:pointer-events-none!" : "";
  const live = hands === "on";
  const fingerList = fingerWords.map((w, k) => `${FINGERS_NAMED[k]} for ${w.name}`).join(", ");
  // what to do, in order, for the choice that is on
  const how: Record<Mode, string[]> = {
    gather: live
      ? ["Hold one open hand up.", "Close it into a fist: the points gather into the picture.", "Open it: they fly back to the sphere.", "Hold up two hands to stretch and turn the picture."]
      : ["Press space: the lit word's points gather into one picture.", "Press space again to let them go.", "Drag to turn the sphere, scroll to come closer.", "Click a point of the picture to see the post it came from."],
    reach: live
      ? ["Move your hand over the sphere: the post under it stands out.", "Touch thumb to index finger to take it; its nearest posts follow.", "Pull your hand toward the camera and let go: the post opens.", "Or close a fist to scoop a handful, then open it on the right for yes, the left for no."]
      : ["Move the pointer over the sphere: the post under it stands out.", "Click it to open it.", "Click again, or press esc, to send it back."],
    fingers: [`Raise one finger: ${fingerList}.`, "The sphere gathers into the posts read as that word.", "Raise two fingers for the posts read as both.", "Close a fist to let go."],
    slice: live
      ? ["Hold a flat hand up: it is a pane of glass through the sphere.", "Only the posts the pane cuts stand large.", "Turn your hand to turn the pane; move it nearer or farther to move the cut."]
      : ["Move the pointer across the sphere.", "A pane of glass follows it: only the posts it cuts stand large."],
    mirror: ["The points leave the sphere and redraw what the camera sees.", "Move a hand through the picture: the points scatter around it."],
  };

  return (
    <div className="relative min-h-0 flex-1 overflow-hidden bg-[#0a0a0c]" style={{ fontFamily: FACE }}>
      <video
        ref={feedRef}
        autoPlay
        muted
        playsInline
        className={`pointer-events-none absolute inset-0 h-full w-full -scale-x-100 object-cover transition-opacity duration-700 ${
          live ? (mode === "mirror" ? "opacity-15" : "opacity-45") : "opacity-0"
        }`}
      />
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full cursor-grab touch-none active:cursor-grabbing" />
      <canvas
        ref={handsRef}
        className={`pointer-events-none absolute inset-0 h-full w-full transition-opacity duration-500 ${live && !key ? "opacity-100" : "opacity-0"}`}
      />
      {!mounted ? (
        <div className="absolute inset-0 grid place-items-center text-[15px] italic text-ink2">
          gathering {data ? data.keys.length.toLocaleString() : ""} covers
        </div>
      ) : null}

      <div className={`pointer-events-none absolute left-7 top-6 flex max-w-[52ch] flex-col gap-1.5 transition-opacity duration-500 ${fold}`}>
        {name && theme ? (
          <div className="text-[12px] italic text-ink2/70">
            {points.toLocaleString()} points from the {theme.length} posts {both ? "the models read as" : "you called"} {name}
          </div>
        ) : null}
      </div>

      <div className={`pointer-events-none absolute bottom-7 left-7 flex flex-col gap-1.5 transition-opacity duration-500 ${fold}`}>
        <div className="mb-1 text-[12px] italic text-ink2/70">gather a word</div>
        <div className="pointer-events-auto flex flex-col items-start gap-1.5">
          {list.slice(0, 9).map((w, i) => (
            <Word
              key={w.slug}
              on={both ? combo.includes(i) : slug === w.slug}
              hint={mode === "fingers" && FINGERS_NAMED[i] ? FINGERS_NAMED[i] : String(i + 1)}
              onClick={() => setSlug(w.slug)}
            >
              {w.name}
            </Word>
          ))}
        </div>
        <div className="mt-4 text-[12px] italic text-ink2/70">into</div>
        <div className="pointer-events-auto flex items-baseline gap-5">
          <Word on={into === "cover" && !both} size="text-[16px]" onClick={() => setInto("cover")}>one of its covers</Word>
          <Word on={false} hint="→" size="text-[14px]" onClick={() => step(1)}>another</Word>
          <Word on={into === "name" || !!both} hint="N" size="text-[16px]" onClick={() => setInto("name")}>its name</Word>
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
        <div className="mt-4 text-[12px] italic text-ink2/70">a hand or the pointer can</div>
        <div className="pointer-events-auto flex items-baseline gap-5">
          {MODES.map((m) => (
            <Word key={m.id} on={mode === m.id} hint={m.key.toUpperCase()} size="text-[16px]" onClick={() => choose(m.id)}>
              {m.label}
            </Word>
          ))}
        </div>
        <div className="pointer-events-auto mt-2 flex items-baseline gap-5">
          <Word on={hands !== "off"} hint="H" size="text-[16px]" onClick={toggleHands}>
            {hands === "starting" ? "opening the camera" : "use your hands"}
          </Word>
          {live && mode === "gather" ? (
            <>
              <Word on={mirror} hint="B" size="text-[14px]" onClick={() => setMirror(!mirror)}>become it</Word>
              <Word on={false} hint="T" size="text-[14px]" onClick={() => handle.current?.resetHold()}>set it straight</Word>
            </>
          ) : null}
        </div>
        {trouble ? <div className="max-w-[40ch] text-[12px] italic text-accent">{trouble}</div> : null}
      </div>

      <div
        className={`pointer-events-none absolute bottom-7 right-7 flex w-[300px] flex-col gap-2 transition-opacity duration-500 [text-shadow:0_1px_10px_#000,0_0_3px_#000] ${key ? "opacity-0" : "opacity-100"}`}
      >
        <div className="text-[20px] leading-none tracking-[-0.01em] text-accent" style={{ fontWeight: 620 }}>
          {MODES.find((m) => m.id === mode)?.label}
        </div>
        <ol className="m-0 flex list-none flex-col gap-1.5 p-0 text-[14px] leading-snug text-ink">
          {how[mode].map((line, k) => (
            <li key={line} className="flex gap-2">
              <span className="text-ink2/70">{k + 1}</span>
              <span>{line}</span>
            </li>
          ))}
        </ol>
        {live ? (
          <div className="mt-2 flex flex-col gap-1 text-[12px] text-ink2">
            <div className="italic text-ink2/70">what the camera reads, {readRate} times a second</div>
            <div ref={readRef} className="whitespace-pre-line" />
          </div>
        ) : null}
      </div>

      {scoop ? (
        <>
          {(["no", "yes"] as const).map((v) => (
            <div
              key={v}
              className={`pointer-events-none absolute top-[16%] text-[44px] leading-none tracking-[-0.02em] transition-colors duration-200 ${
                v === "no" ? "left-[24%]" : "right-[24%]"
              } ${zone === v ? "text-accent" : "text-ink2/40"}`}
              style={{ fontWeight: 620 }}
            >
              {v}
            </div>
          ))}
          <div className="pointer-events-none absolute bottom-7 left-1/2 flex max-w-[58ch] -translate-x-1/2 flex-col items-center gap-1.5 text-center [text-shadow:0_1px_12px_#000,0_0_3px_#000]">
            <div className="text-[15px] text-ink">
              {scoop.length} in your hand: open it to the right to say yes to {lit}, to the left to say no, in the middle to let them go
            </div>
            <div className="text-[13px] italic text-ink2">
              {!shared.data
                ? "reading what they share"
                : !shared.data.ready
                  ? "too few for a reading of what they share"
                  : `they are more like ${shared.data.phrases.slice(0, 3).join(", ") || "nothing that stands clear of chance"}`}
            </div>
          </div>
        </>
      ) : null}
      {tossed && !scoop && !key ? (
        <div className="absolute bottom-7 left-1/2 flex -translate-x-1/2 items-baseline gap-4 text-[13px] italic text-ink2 [text-shadow:0_1px_12px_#000]">
          <span>
            you said {tossed.verdict} to {tossed.was.length} for {tossed.name}
          </span>
          <Word
            on={false}
            size="text-[13px]"
            onClick={() => {
              sayAll(tossed.slug, tossed.was).catch(() => setTrouble("the toss could not be taken back: the hub did not answer"));
              setTossed(null);
            }}
          >
            take it back
          </Word>
        </div>
      ) : null}

      {key && selected?.from === "thing" ? (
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
      {key && selected ? (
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
            {theme?.includes(selected.post) ? (
              <Word
                on={false}
                size="text-[13px]"
                onClick={() => {
                  setInto("cover");
                  setCoverAt(theme.indexOf(selected.post));
                  setSelected(null);
                  handle.current?.setGather(1, SWEEP);
                }}
              >
                gather into this one
              </Word>
            ) : null}
            <Word on={false} hint="esc" size="text-[13px]" onClick={() => setSelected(null)}>back</Word>
          </div>
          {live && selected.from === "sphere" ? (
            <div className="text-[12px] italic text-ink2/50">pinch anywhere to send it back</div>
          ) : null}
        </div>
      ) : null}

      {fps !== null ? (
        <div className="pointer-events-none absolute right-4 top-3 text-[11px] italic text-ink2/50">{fps} frames a second</div>
      ) : null}
    </div>
  );
}
