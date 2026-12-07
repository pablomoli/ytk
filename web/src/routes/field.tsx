import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { queryClient } from "../api/client";
import type { Arrange, Verdict, WordScores } from "../api/field";
import { judge, scoresKey, useField, useScores } from "../api/field";
import { mediaUrl, useThemes } from "../api/themes";
import { useWords } from "../api/words";
import { poster } from "../components/PostMedia";
import { ErrorState } from "../components/StateViews";
import type { FieldHandle } from "../lib/field/scene";
import { mountField } from "../lib/field/scene";
import { coilSeats, forms, nextUnsure, planeSeats, sphereSeats } from "../lib/field/seats";
import besley from "../fonts/Besley-normal.woff2";
import besleyItalic from "../fonts/Besley-italic.woff2";

export const Route = createFileRoute("/field")({ component: FieldPage });

type Form = Arrange | "date" | "against";
const FORMS: { id: Form; label: string }[] = [
  { id: "subject", label: "subject" },
  { id: "structure", label: "structure" },
  { id: "style", label: "style" },
  { id: "date", label: "date" },
  { id: "against", label: "against" },
];
const ROOM = 400;
const FACE = '"Besley", Georgia, serif';

function useFace() {
  useEffect(() => {
    for (const [src, style] of [[besley, "normal"], [besleyItalic, "italic"]] as const) {
      const f = new FontFace("Besley", `url(${src}) format("woff2")`, { style, weight: "400 900" });
      void f.load().then((face) => document.fonts.add(face)).catch(() => undefined);
    }
  }, []);
}

function useAtlas(): HTMLImageElement | null {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = "/api/field/atlas.jpg";
  }, []);
  return img;
}

/** A word in a row of words: brass with a rule under it when it is the one that is on. */
function Word({
  on, onClick, children, hint, size = "text-[19px]",
}: { on: boolean; onClick: () => void; children: React.ReactNode; hint?: string; size?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`group relative cursor-pointer border-0 bg-transparent p-0 text-left leading-tight tracking-[-0.015em] transition-colors duration-200 ${size} ${
        on ? "text-accent" : "text-ink2 hover:text-ink"
      }`}
      style={{ fontFamily: FACE, fontWeight: on ? 620 : 480 }}
    >
      {children}
      {hint ? <span className="ml-2 text-[11px] font-normal opacity-50">{hint}</span> : null}
      <span
        className={`absolute -bottom-0.5 left-0 h-px bg-accent transition-all duration-300 ${on ? "w-full" : "w-0"}`}
      />
    </button>
  );
}

/** How sure the model must be before a picture forms: a hairline with one brass mark. */
function Sure({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const at = (x: number) => {
    const r = ref.current!.getBoundingClientRect();
    onChange(Math.min(0.95, Math.max(0.05, (x - r.left) / r.width)));
  };
  return (
    <div
      ref={ref}
      role="slider"
      aria-label="how sure"
      aria-valuenow={Math.round(value * 100)}
      tabIndex={0}
      className="relative h-6 w-44 cursor-ew-resize touch-none"
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); at(e.clientX); }}
      onPointerMove={(e) => { if (e.buttons) at(e.clientX); }}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") onChange(Math.max(0.05, value - 0.05));
        if (e.key === "ArrowRight") onChange(Math.min(0.95, value + 0.05));
      }}
    >
      <div className="absolute left-0 right-0 top-1/2 h-px bg-ink2/40" />
      <div className="absolute top-1/2 h-px bg-accent" style={{ left: `${value * 100}%`, right: 0 }} />
      <div className="absolute top-1 h-4 w-0.5 -translate-x-1/2 bg-accent" style={{ left: `${value * 100}%` }} />
    </div>
  );
}

function FieldPage() {
  useFace();
  const field = useField();
  const themes = useThemes();
  const words = useWords();
  const atlas = useAtlas();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handle = useRef<FieldHandle | null>(null);
  const [slug, setSlug] = useState<string | null>(null);
  const [other, setOther] = useState<string | null>(null);
  const [form, setForm] = useState<Form>("subject");
  const [sure, setSure] = useState(0.6);
  const [hovered, setHovered] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [sound, setSound] = useState(false);
  const [mounted, setMounted] = useState(false);
  const [fps, setFps] = useState<number | null>(null);
  const data = field.data;
  const posts = themes.data?.posts;
  const list = words.data?.words ?? [];
  const word = useScores(slug).data ?? null;
  const against = useScores(form === "against" ? other : null).data ?? null;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !data || !atlas) return;
    const h = mountField(
      canvas,
      { count: data.keys.length, aspect: data.aspect, atlas, atlasGrid: [data.cols, data.rows] },
      { onHover: setHovered, onPick: setSelected },
    );
    handle.current = h;
    setMounted(true);
    const t = window.setInterval(() => setFps(Math.round(h.fps())), 1000);
    return () => { window.clearInterval(t); handle.current = null; setMounted(false); h.dispose(); };
  }, [data, atlas]);

  const seats = useMemo(() => {
    if (!data) return null;
    if (form === "date") return coilSeats(data.day);
    if (form === "against") {
      if (!word || !against || !Object.keys(word.p).length || !Object.keys(against.p).length) return null;
      return planeSeats(data.keys.map((k) => word.p[k] ?? 0), data.keys.map((k) => against.p[k] ?? 0));
    }
    return sphereSeats(data.layouts[form]);
  }, [data, form, word, against]);
  // a form that cannot be drawn yet (a plane with one word) leaves the last one standing
  const live = useRef(seats);
  if (seats) live.current = seats;

  useEffect(() => {
    if (mounted && seats) handle.current?.setSeats(seats, form === "against" ? "front" : form === "date" ? "tall" : "orbit");
  }, [mounted, seats, form]);

  const shape = useMemo(() => {
    if (!data) return null;
    const one = forms(data.keys, slug ? word : null, sure);
    if (form !== "against" || !against) return one;
    // set against each other, a picture forms for either word: the corner holds what is both
    const two = forms(data.keys, against, sure);
    one.formed = 0;
    one.form.forEach((f, i) => {
      one.form[i] = Math.max(f, two.form[i]);
      if (one.form[i] > 0.5) one.formed++;
    });
    return one;
  }, [data, slug, word, sure, form, against]);
  useEffect(() => {
    if (mounted && shape && (!slug || word)) handle.current?.setForms(shape.form, shape.lift);
  }, [mounted, shape, slug, word]);

  useEffect(() => {
    const h = handle.current;
    if (!h || !mounted || !data) return;
    if (selected === null) return h.select(null);
    const key = data.keys[selected];
    const post = posts?.[key];
    h.setRoom(ROOM);
    h.select({
      i: selected,
      video: post?.video ? mediaUrl(key, post.video) : undefined,
      image: post ? poster(key, post) : mediaUrl(key, "f-0.jpg"),
    });
  }, [mounted, selected, data, posts]);
  useEffect(() => handle.current?.setSound(sound), [sound, selected]);

  const verdictOf = (w: WordScores | null, key: string): Verdict | null =>
    !w ? null : w.yes.includes(key) ? "yes" : w.no.includes(key) ? "no" : w.seen.includes(key) ? "seen" : null;

  const say = useCallback(
    (verdict: Verdict) => {
      if (!slug || !word || selected === null || !data) return;
      const key = data.keys[selected];
      // the post answers at once; the rest of the field follows when the model has refit
      const drop = (a: string[]) => a.filter((k) => k !== key);
      const now: WordScores = { ...word, yes: drop(word.yes), no: drop(word.no), seen: drop(word.seen) };
      if (verdict !== "clear") now[verdict] = [...now[verdict], key];
      queryClient.setQueryData(scoresKey(slug), now);
      void judge(slug, key, verdict).then((fresh) => {
        queryClient.setQueryData(scoresKey(slug), fresh);
        void queryClient.invalidateQueries({ queryKey: ["words"] });
      });
      if (verdict === "clear" || !live.current) return;
      const done = new Set([...now.yes, ...now.no, ...now.seen]);
      const next = nextUnsure(live.current, selected, (i) => done.has(data.keys[i]), (i) => word.p[data.keys[i]], sure);
      if (next !== null) setSelected(next);
    },
    [slug, word, selected, data, sure],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest?.("input, textarea")) return;
      if (e.key === "Escape") setSelected(null);
      else if (e.key === "0") setSlug(null);
      else if (/^[1-9]$/.test(e.key) && list[Number(e.key) - 1]) setSlug(list[Number(e.key) - 1].slug);
      else if (selected !== null && e.key.toLowerCase() === "y") say("yes");
      else if (selected !== null && e.key.toLowerCase() === "n") say("no");
      else if (selected !== null && e.key.toLowerCase() === "s") say("seen");
      else if (selected !== null && e.key.toLowerCase() === "m") setSound((v) => !v);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [list, selected, say]);

  if (field.isError) return <ErrorState error={field.error} onRetry={() => void field.refetch()} />;

  const name = (s: string | null) => list.find((w) => w.slug === s)?.name ?? "";
  const key = data && selected !== null ? data.keys[selected] : null;
  const post = key ? posts?.[key] : undefined;
  const said = key ? verdictOf(word, key) : null;
  const p = key && word ? word.p[key] : undefined;
  const learning = slug && word && !Object.keys(word.p).length;
  const others = list.filter((w) => w.slug !== slug);
  const cycleOther = () => {
    if (!others.length) return;
    const i = others.findIndex((w) => w.slug === other);
    setOther(others[(i + 1) % others.length].slug);
  };
  const caption = hovered !== null && data ? posts?.[data.keys[hovered]]?.label : undefined;
  const hoverP = hovered !== null && data && word ? word.p[data.keys[hovered]] : undefined;

  return (
    <div className="relative min-h-0 flex-1 overflow-hidden bg-[#0a0a0c]" style={{ fontFamily: FACE }}>
      <canvas
        ref={canvasRef}
        className={`absolute inset-0 h-full w-full touch-none ${hovered !== null ? "cursor-pointer" : "cursor-grab active:cursor-grabbing"}`}
      />
      {!mounted ? (
        <div className="absolute inset-0 grid place-items-center text-[15px] italic text-ink2">
          gathering {data ? data.keys.length.toLocaleString() : ""} covers
        </div>
      ) : null}

      <div className={`pointer-events-none absolute left-7 top-6 flex flex-col gap-2 transition-opacity duration-500 ${key ? "opacity-0 [&_*]:pointer-events-none!" : ""}`}>
        <div className="text-[12px] italic text-ink2/70">arranged by</div>
        <div className="pointer-events-auto flex items-baseline gap-5">
          {FORMS.map((f) => (
            <Word
              key={f.id}
              on={form === f.id}
              size="text-[16px]"
              onClick={() => {
                setForm(f.id);
                if (f.id === "against") {
                  if (!slug && list[0]) setSlug(list[0].slug);
                  if (!other || other === slug) setOther((others[0] ?? list[1])?.slug ?? null);
                }
              }}
            >
              {f.label}
            </Word>
          ))}
          {form === "against" ? (
            <Word on size="text-[16px]" onClick={cycleOther}>
              {name(other) || "a second word"}
            </Word>
          ) : null}
        </div>
        {form === "against" ? (
          <div className="text-[12px] italic text-ink2/70">
            {seats
              ? `right is more ${name(slug)}, up is more ${name(other)}; click the second word for another`
              : "both words must have learned before they can be set against each other"}
          </div>
        ) : null}
        {form === "date" ? (
          <div className="text-[12px] italic text-ink2/70">oldest post at the foot, by the day it was posted</div>
        ) : null}
      </div>

      <div className={`pointer-events-none absolute bottom-7 left-7 flex flex-col gap-1.5 transition-opacity duration-500 ${key ? "opacity-0 [&_*]:pointer-events-none!" : ""}`}>
        <div className="mb-1 text-[12px] italic text-ink2/70">light a word</div>
        <div className="pointer-events-auto flex flex-col items-start gap-1.5">
          {list.slice(0, 9).map((w, i) => (
            <Word key={w.slug} on={slug === w.slug} hint={String(i + 1)} onClick={() => setSlug(slug === w.slug ? null : w.slug)}>
              {w.name}
            </Word>
          ))}
          <Word on={slug === null} hint="0" onClick={() => setSlug(null)}>
            every cover
          </Word>
        </div>
        {slug ? (
          <div className="pointer-events-auto mt-4 flex flex-col gap-1">
            <div className="text-[12px] italic text-ink2/70">
              {learning
                ? `${name(slug)} has not learned yet: ${word?.more_yes ?? 0} more that fit, ${word?.more_not ?? 0} more that do not`
                : `how sure before a picture forms: ${Math.round(sure * 100)}%`}
            </div>
            {learning ? null : <Sure value={sure} onChange={setSure} />}
            {word && shape ? (
              <div className="text-[13px] text-ink2">
                {shape.formed.toLocaleString()} formed of {data?.keys.length.toLocaleString()} · {word.yes.length} taught
              </div>
            ) : null}
          </div>
        ) : null}
      </div>

      {caption && selected === null ? (
        <div className="pointer-events-none absolute bottom-7 left-1/2 max-w-[46ch] -translate-x-1/2 text-center text-[14px] leading-snug text-ink [text-shadow:0_1px_12px_#000,0_0_3px_#000]">
          <span className="line-clamp-2">{caption}</span>
          {hoverP !== undefined ? (
            <span className="text-[12px] italic text-accent">
              {name(slug)} {Math.round(hoverP * 100)}%
            </span>
          ) : null}
        </div>
      ) : null}

      {key ? (
        <div
          className="absolute bottom-0 right-0 top-0 flex flex-col justify-center gap-5 pl-16 pr-9"
          style={{ width: ROOM, background: "linear-gradient(to right, transparent, #0a0a0cdd 38%)" }}
        >
          <p className="m-0 line-clamp-[9] text-[15px] leading-relaxed text-ink">{post?.label || "no caption"}</p>
          {slug ? (
            <div className="flex flex-col gap-2">
              <div className="text-[13px] italic text-ink2">
                {p !== undefined ? `the model reads ${Math.round(p * 100)}% ` : ""}
                {said ? `· you said ${said === "seen" ? "skip" : said}` : ""}
              </div>
              <div className="text-[30px] leading-none tracking-[-0.02em] text-ink" style={{ fontWeight: 620 }}>
                {name(slug)}?
              </div>
              <div className="mt-1 flex items-baseline gap-6">
                <Word on={said === "yes"} hint="Y" size="text-[22px]" onClick={() => say("yes")}>yes</Word>
                <Word on={said === "no"} hint="N" size="text-[22px]" onClick={() => say("no")}>no</Word>
                <Word on={said === "seen"} hint="S" size="text-[22px]" onClick={() => say("seen")}>skip</Word>
              </div>
              {said ? (
                <Word on={false} size="text-[13px]" onClick={() => say("clear")}>take it back</Word>
              ) : null}
            </div>
          ) : (
            <div className="text-[13px] italic text-ink2">light a word on the left to teach it from here</div>
          )}
          <div className="flex items-baseline gap-5 text-[13px]">
            {post?.video ? (
              <Word on={sound} hint="M" size="text-[13px]" onClick={() => setSound(!sound)}>sound</Word>
            ) : null}
            {post?.url ? (
              <a href={post.url} target="_blank" rel="noreferrer" className="text-ink2 no-underline hover:text-ink">
                open the post
              </a>
            ) : null}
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
