import { useCallback, useEffect, useRef, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import type { ThemePost } from "../api/themes";
import { mediaUrl, useThemes } from "../api/themes";
import type { Ask, AskAnswer, Choice, PairsState, Readout, Seen, Shown, Tally, WordPair } from "../api/pairs";
import { askAnswer, askState, pairsAnswer, pairsReadout, pairsState, wordPair, wordPairAnswer } from "../api/pairs";
import { useWords } from "../api/words";
import "../styles.css";

export const Route = createFileRoute("/pairs")({
  component: PairsRoute,
  validateSearch: (s: Record<string, unknown>): { w?: string; readout?: boolean } => ({
    ...(typeof s.w === "string" ? { w: s.w } : {}),
    ...(s.readout ? { readout: true } : {}),
  }),
});

function PairsRoute() {
  const { w, readout } = Route.useSearch();
  return w ? <WordPairs key={w} slug={w} /> : <PairsPage readout={Boolean(readout)} />;
}

const fresh = (key: string): Seen => ({ key, loaded: false, played: false, at: 0 });

/** Two posts a word cannot place yet, and one question: which is more of it. */
function WordPairs({ slug }: { slug: string }) {
  const themes = useThemes();
  const [pair, setPair] = useState<WordPair | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Choice | null>(null);
  const [reason, setReason] = useState("");
  const [, redraw] = useState(0);
  const [late, setLate] = useState(false);
  const shown = useRef<Shown | null>(null);
  const since = useRef(performance.now());
  const busy = useRef(false);
  const [sending, setSending] = useState(false);

  const take = useCallback((next: WordPair) => {
    shown.current = next.left && next.right ? { left: fresh(next.left), right: fresh(next.right) } : null;
    since.current = performance.now();
    setLate(false);
    setPending(null);
    setReason("");
    setPair(next);
  }, []);
  useEffect(() => {
    wordPair(slug).then(take, (e) => setError(String(e)));
  }, [slug, take]);
  useEffect(() => {
    const t = window.setTimeout(() => setLate(true), 8000);
    return () => window.clearTimeout(t);
  }, [pair]);
  const ready = Boolean((shown.current?.left.loaded && shown.current.right.loaded) || late);

  const send = useCallback(
    async (choice: Choice, why = "") => {
      if (busy.current || !pair?.left || !pair.right || !shown.current) return;
      busy.current = true;
      setSending(true);
      try {
        take(
          await wordPairAnswer(slug, {
            left: pair.left,
            right: pair.right,
            choice,
            ms: Math.round(performance.now() - since.current),
            reason: why,
            shown: shown.current,
            session: SESSION,
          }),
        );
      } catch (e) {
        setError(String(e));
      } finally {
        busy.current = false;
        setSending(false);
      }
    },
    [pair, slug, take],
  );
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (pending) return;
      const choice = (
        { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "both", ArrowDown: "neither", " ": "cant" } as const
      )[e.key];
      if (!choice) return;
      e.preventDefault();
      // a verdict counts only once both pictures are up; a skip is free
      if (choice !== "cant" && !ready) return;
      if (e.shiftKey) setPending(choice);
      else void send(choice);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pending, ready, send]);

  if (error || themes.error) {
    return (
      <p role="alert" className="p-8 text-live">
        {error ?? String(themes.error)}
      </p>
    );
  }
  if (!pair || !themes.data) return <p className="p-8 text-mute">Finding two posts…</p>;
  if (!pair.left || !pair.right || !shown.current) {
    return (
      <p className="mx-auto max-w-2xl px-6 py-24 font-serif text-xl leading-9 text-ink normal-case!">
        Nothing left to compare for {pair.name}: the word has not learned yet, or it is sure of
        every post.
      </p>
    );
  }
  const posts = themes.data.posts;
  const sides = { left: pair.left, right: pair.right };
  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col bg-bg0 text-ink">
      <h1 className="m-0 bg-transparent! py-3 text-center font-serif text-2xl! font-normal text-ink! normal-case!">
        Which is more {pair.name}?
      </h1>
      <div className={`grid min-h-0 flex-1 grid-cols-2 gap-6 px-6 transition-opacity ${sending ? "opacity-40" : ""}`}>
        {(["left", "right"] as const).map((side) => (
          <div
            key={`${sides.left}-${sides.right}-${side}`}
            className={`min-h-0 transition-opacity ${pending && pending !== side && pending !== "both" ? "opacity-30" : ""}`}
          >
            <Side
              id={sides[side]}
              post={posts[sides[side]]}
              seen={shown.current![side]}
              onReady={() => redraw((n) => n + 1)}
            />
          </div>
        ))}
      </div>
      <div className="flex h-16 items-center justify-center gap-6 px-6 text-sm text-ink2 normal-case!">
        {pending ? (
          <form
            className="flex w-full max-w-xl items-center gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void send(pending, reason);
            }}
          >
            <input
              autoFocus
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              onKeyDown={(e) => e.key === "Escape" && setPending(null)}
              placeholder="In a few words, what decided it? Enter to go on"
              aria-label="What decided it"
              className="w-full border-0 border-b border-line bg-transparent px-1 py-1 font-serif text-lg text-ink outline-none"
            />
          </form>
        ) : (
          <>
            <span className={ready ? "" : "text-mute"}>{ready ? "← → that one is more" : "loading both…"}</span>
            <span>↑ both are</span>
            <span>↓ neither is</span>
            <span>Space skip</span>
            <span>Shift with a key to say why</span>
            <span className="text-mute">{pair.answered} compared</span>
          </>
        )}
      </div>
    </div>
  );
}

const SESSION = Math.random().toString(36).slice(2, 12);

/** One post, large: a video plays muted on a loop, photos step through on their own. */
function Side({
  id,
  post,
  seen,
  onReady,
}: {
  id: string;
  post: ThemePost | undefined;
  seen: Seen;
  onReady: () => void;
}) {
  const loaded = () => {
    seen.loaded = true;
    onReady();
  };
  const ref = useRef<HTMLVideoElement>(null);
  const [broken, setBroken] = useState(false);
  const [slide, setSlide] = useState(1);
  const video = post?.video && !broken ? post.video : null;
  const steps = video ? 0 : post?.slides || post?.frames || 0;
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    void v.play().catch(() => undefined);
    // a paused video keeps its download open; let go of it when the pair changes
    return () => {
      v.pause();
      v.removeAttribute("src");
      v.load();
    };
  }, [video]);
  useEffect(() => {
    if (steps < 2) return;
    const t = window.setInterval(() => setSlide((s) => (s % steps) + 1), 1400);
    return () => window.clearInterval(t);
  }, [steps]);
  const box = "block h-full w-full object-contain";
  const still = post?.slides
    ? mediaUrl(id, `slide-${slide}.webp`)
    : post?.frames
      ? mediaUrl(id, `f-${(slide - 1) % post.frames}.jpg`)
      : undefined;
  if (video) {
    return (
      <video
        ref={ref}
        className={box}
        src={mediaUrl(id, video)}
        muted
        loop
        playsInline
        onLoadedData={loaded}
        onPlaying={() => (seen.played = true)}
        onTimeUpdate={(e) => (seen.at = Math.round(e.currentTarget.currentTime * 10) / 10)}
        onError={() => setBroken(true)}
      />
    );
  }
  return still ? (
    <img className={box} src={still} alt="" onLoad={loaded} />
  ) : (
    <div className="grid h-full place-items-center text-mute">no picture</div>
  );
}

function PairsPage({ readout }: { readout: boolean }) {
  const themes = useThemes();
  const [state, setState] = useState<PairsState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Choice | null>(null);
  const [reason, setReason] = useState("");
  const [passed, setPassed] = useState(false);
  // one record per pair, made when the pair is first drawn, so the pictures and the answer
  // write to the same one
  const records = useRef(new Map<string, Shown>());
  const [, redraw] = useState(0);
  const since = useRef(performance.now());
  const busy = useRef(false);

  useEffect(() => {
    pairsState().then(setState, (e) => setError(String(e)));
  }, []);
  const trial = state?.next ?? null;
  let shown: Shown | null = null;
  if (trial) {
    const fresh = (key: string) => ({ key, loaded: false, played: false, at: 0 });
    shown = records.current.get(trial.id) ?? { left: fresh(trial.left), right: fresh(trial.right) };
    records.current.set(trial.id, shown);
  }
  // a picture that never arrives must not hold the sitting: after a wait the keys open
  // anyway, and the log still says it did not load
  const [late, setLate] = useState<string | null>(null);
  useEffect(() => {
    if (!trial) return;
    const t = window.setTimeout(() => setLate(trial.id), 8000);
    return () => window.clearTimeout(t);
  }, [trial]);
  const ready = Boolean((shown?.left.loaded && shown.right.loaded) || (trial && late === trial.id));
  useEffect(() => {
    since.current = performance.now();
  }, [trial?.id, ready]);

  const send = useCallback(
    async (choice: Choice | "undone", why = "") => {
      if (busy.current) return;
      busy.current = true;
      try {
        const next = await pairsAnswer({
          ...(trial && choice !== "undone" ? { trial: trial.id } : {}),
          choice,
          ms: Math.round(performance.now() - since.current),
          reason: why,
          ...(shown ? { shown } : {}),
          session: SESSION,
          queue: state?.queue ?? "",
        });
        if (trial) records.current.delete(trial.id);
        setState(next);
        setPending(null);
        setReason("");
      } catch (e) {
        setError(String(e));
      } finally {
        busy.current = false;
      }
    },
    [trial, shown, state?.queue],
  );

  const pause = Boolean(state && !passed && state.done === state.first && !state.complete);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!state || state.complete || pending) return;
      if (pause) {
        if (e.key === "Enter") setPassed(true);
        return;
      }
      if (e.key === "Backspace") return void send("undone");
      const choice = (
        { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "both", ArrowDown: "neither", " ": "cant" } as const
      )[e.key];
      if (!choice || !trial) return;
      e.preventDefault();
      const picked = choice === "left" || choice === "right";
      // a preference counts only once both pictures are up
      if (picked && !ready) return;
      if (e.shiftKey || (trial.ask && picked)) setPending(choice);
      else void send(choice);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [state, pending, pause, trial, send, ready]);

  if (error || themes.error) {
    return (
      <p role="alert" className="p-8 text-live">
        {error ?? String(themes.error)}
      </p>
    );
  }
  if (!state || !themes.data) return <p className="p-8 text-mute">Drawing the pairs…</p>;
  if (state.complete) {
    return readout ? <ReadoutView posts={themes.data.posts} /> : <Questions posts={themes.data.posts} />;
  }
  if (pause) {
    const stop = state.first_cant * 3 >= state.first;
    return (
      <div className="mx-auto max-w-2xl px-6 py-24 font-serif text-xl leading-9 text-ink normal-case!">
        <p>
          The first {state.first} are in. You could not compare {state.first_cant} of them.
        </p>
        <p className="mt-4 text-ink2">
          {stop
            ? "That is too many: these pairs are not asking the question well. Stop here and tell Claude, so the pairs can be drawn again."
            : "Tell Claude you are here. It reads your reasons to check the pairs ask about looks and not about which post is more useful. Then press Enter to go on."}
        </p>
      </div>
    );
  }
  if (!trial) return null;
  const posts = themes.data.posts;
  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col bg-bg0 text-ink">
      <h1 className="m-0 bg-transparent! py-3 text-center font-serif text-2xl! font-normal text-ink! normal-case!">
        Which would you keep for how it looks?
      </h1>
      <div className="grid min-h-0 flex-1 grid-cols-2 gap-6 px-6">
        {(["left", "right"] as const).map((side) => (
          <div
            key={`${trial.id}-${side}`}
            className={`min-h-0 transition-opacity ${pending && pending !== side ? "opacity-30" : ""}`}
          >
            {shown && (
              <Side
                id={trial[side]}
                post={posts[trial[side]]}
                seen={shown[side]}
                onReady={() => redraw((n) => n + 1)}
              />
            )}
          </div>
        ))}
      </div>
      <div className="flex h-16 items-center justify-center gap-6 px-6 text-sm text-ink2 normal-case!">
        {pending ? (
          <form
            className="flex w-full max-w-xl items-center gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void send(pending, reason);
            }}
          >
            <input
              autoFocus
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              onKeyDown={(e) => e.key === "Escape" && setPending(null)}
              placeholder="In a few words, what decided it? Enter to go on"
              aria-label="What decided it"
              className="w-full border-0 border-b border-line bg-transparent px-1 py-1 font-serif text-lg text-ink outline-none"
            />
          </form>
        ) : (
          <>
            <span className={ready ? "" : "text-mute"}>
              {ready ? "← → keep that one" : "loading both…"}
            </span>
            <span>↑ both</span>
            <span>↓ neither</span>
            <span>Space can’t compare</span>
            <span>Shift with an arrow to say why</span>
            <span>Backspace takes the last one back</span>
            <span className="text-mute">
              {state.done + 1} of {state.total}
            </span>
          </>
        )}
      </div>
    </div>
  );
}

const coin = (t: Tally) =>
  t.of === 0 ? "" : t.p < 0.001 ? "a coin almost never does this" : `a coin does this ${Math.round(t.p * 100)} times in 100`;

function tallyLine(t: Tally, more: string, less: string) {
  if (t.of === 0) return "no pairs differed";
  const lead = t.more * 2 >= t.of;
  return `${lead ? more : less} in ${lead ? t.more : t.of - t.more} of ${t.of}`;
}

function ReadoutView({ posts }: { posts: Record<string, ThemePost> }) {
  const q = useQuery({ queryKey: ["pairs-readout"], queryFn: pairsReadout, staleTime: Infinity });
  const list = useWords();
  if (q.error) return <p className="p-8 text-live">{String(q.error)}</p>;
  if (!q.data) return <p className="p-8 text-mute">Reading your answers…</p>;
  const r: Readout = q.data;
  const words = list.data?.words ?? [];
  const picked = (r.choices.left ?? 0) + (r.choices.right ?? 0);
  const thumb = (k: string) => {
    const p = posts[k];
    return p?.frames ? mediaUrl(k, "f-0.jpg") : p?.slides ? mediaUrl(k, "slide-1.webp") : undefined;
  };
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-10 px-6 py-10 text-ink normal-case!">
      <nav aria-label="Compare for a word" className="flex flex-wrap items-baseline gap-x-5 gap-y-1 font-serif text-lg">
        <span className="text-sm text-mute">which is more…</span>
        {words.map((x) => (
          <Link key={x.slug} to="/pairs" search={{ w: x.slug }} className="text-ink2 no-underline hover:text-ink">
            {x.name}
          </Link>
        ))}
      </nav>
      <div className="font-serif text-xl leading-9">
        <h1 className="m-0 mb-4 bg-transparent! font-serif text-3xl! font-normal text-ink! normal-case!">
          What your choices say
        </h1>
        <p>
          You answered {r.answered} pairs across {r.subjects} subjects: chose one in {picked}, would keep
          both in {r.choices.both ?? 0}, neither in {r.choices.neither ?? 0}, had no preference in{" "}
          {r.choices.same ?? 0}, and could not compare {r.choices.cant ?? 0}. You
          picked the left one {Math.round(r.left_share * 100)}% of the time.
        </p>
        <p className="mt-3">
          Shown the same pair again with the sides swapped, you kept the same post {r.repeats.same}{" "}
          of {r.repeats.of} times.
        </p>
        {r.model.ready && (
          <p className="mt-3">
            Taught on {r.model.trained_on} of your choices, the picture models then guessed your
            choice in {r.model.wins} of {r.model.of} pairs from creators and subjects they had not
            seen ({r.model.held} were held back; the rest you did not choose between). Guessing gets{" "}
            {(r.model.of ?? 0) / 2}.
          </p>
        )}
      </div>
      <section>
        <h2 className="m-0 mb-3 bg-transparent! font-serif text-2xl! font-normal text-ink! normal-case!">
          What the kept one had more of
        </h2>
        <p className="mb-4 max-w-3xl text-ink2">
          Each line counts only pairs where the two posts clearly differed on that measure. Read
          these as leads, not findings: seven measures were tried on one sitting, and the last two
          (cuts and movement) were added after your first reasons named editing.
        </p>
        <table className="w-full border-collapse text-left text-base">
          <thead className="text-sm text-mute">
            <tr>
              <th className="py-1 font-normal">You kept the one with</th>
              <th className="py-1 font-normal">Against chance</th>
              <th className="py-1 font-normal">Pairs far apart in style</th>
              <th className="py-1 font-normal">Pairs closer in style</th>
            </tr>
          </thead>
          <tbody>
            {r.measures.map((m) => (
              <tr key={m.measure} className="border-t border-line">
                <td className="py-2 font-serif text-lg">{tallyLine(m.all, m.more_label, m.less_label)}</td>
                <td className="py-2 text-ink2">{coin(m.all)}</td>
                <td className="py-2 text-ink2">{tallyLine(m.apart, m.more_label, m.less_label)}</td>
                <td className="py-2 text-ink2">{tallyLine(m.control, m.more_label, m.less_label)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {r.reasons.length > 0 && (
        <section>
          <h2 className="m-0 mb-3 bg-transparent! font-serif text-2xl! font-normal text-ink! normal-case!">
            Your reasons
          </h2>
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {r.reasons.map((x) => (
              <li key={x.trial} className="flex items-center gap-3">
                {(["left", "right"] as const).map((s) => (
                  <img
                    key={s}
                    src={thumb(x[s])}
                    alt=""
                    className={`h-20 w-14 object-cover ${x.choice === s ? "" : "opacity-30"}`}
                  />
                ))}
                <span className="font-serif text-lg">{x.reason}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section>
        <h2 className="m-0 mb-3 bg-transparent! font-serif text-2xl! font-normal text-ink! normal-case!">
          Every pair, with its colors
        </h2>
        <p className="mb-4 max-w-3xl text-ink2">
          The one you kept is bright. Under each: its colors by the share of the picture they cover,
          and how much of it is flat. Bars at the edges are cut off before measuring, and a
          video’s colors are pooled over its frames.
        </p>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(230px,1fr))] gap-5">
          {r.pairs
            .filter((p) => !p.repeat)
            .map((p) => (
              <div key={p.trial} className="grid grid-cols-2 gap-1">
                {(["left", "right"] as const).map((s) => {
                  const d = r.described[p[s]];
                  const dim = p.choice === "left" || p.choice === "right" ? p.choice !== s : true;
                  return (
                    <div key={s} className={dim ? "opacity-35" : ""}>
                      <img src={thumb(p[s])} alt="" loading="lazy" className="aspect-[3/4] w-full object-cover" />
                      {d && (
                        <>
                          <div className="flex h-3 w-full">
                            {d.swatches.map((w) => (
                              <span key={w.hex} style={{ background: w.hex, width: `${w.share * 100}%` }} />
                            ))}
                          </div>
                          <div className="text-xs text-mute">{Math.round(d.quiet * 100)}% flat</div>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            ))}
        </div>
      </section>
    </div>
  );
}

const QUESTION: Record<NonNullable<Ask["kind"]>, (a: Ask) => string> = {
  group: () => "Do these go together?",
  belong: (a) => `Do these belong with ${a.name}?`,
  notice: () => "What do you notice?",
  odd: () => "Which one does not belong?",
};

/** One question a screen, in plain words: strike, name, describe, or pick the odd one. */
function Questions({ posts }: { posts: Record<string, ThemePost> }) {
  const [ask, setAsk] = useState<Ask | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [struck, setStruck] = useState<string[]>([]);
  const [odd, setOdd] = useState<string | null>(null);
  const [naming, setNaming] = useState(false);
  const [text, setText] = useState("");
  const since = useRef(performance.now());
  const busy = useRef(false);

  const take = useCallback((next: Ask) => {
    setAsk(next);
    setStruck([]);
    setOdd(null);
    setNaming(false);
    setText("");
    since.current = performance.now();
  }, []);
  useEffect(() => {
    askState().then(take, (e) => setError(String(e)));
  }, [take]);

  const send = useCallback(
    async (extra: Partial<AskAnswer>) => {
      if (busy.current || !ask?.id) return;
      busy.current = true;
      try {
        take(
          await askAnswer({
            id: ask.id,
            struck,
            ...extra,
            ms: Math.round(performance.now() - since.current),
            session: SESSION,
          }),
        );
      } catch (e) {
        setError(String(e));
      } finally {
        busy.current = false;
      }
    },
    [ask, struck, take],
  );
  const toggle = useCallback(
    (k: string) => setStruck((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k])),
    [],
  );

  const typing = naming || ask?.kind === "notice" || (ask?.kind === "odd" && odd !== null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!ask?.id || typing) return;
      const n = Number(e.key);
      if (n >= 1 && n <= ask.posts.length) {
        e.preventDefault();
        if (ask.kind === "odd") setOdd(ask.posts[n - 1]);
        else toggle(ask.posts[n - 1]);
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (ask.kind === "group") setNaming(true);
        else if (ask.kind === "belong") void send({});
      } else if (e.key === "n" && ask.kind === "group") {
        void send({ not_a_thing: true });
      } else if (e.key === " ") {
        e.preventDefault();
        void send({ skip: true });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [ask, typing, toggle, send]);

  if (error) {
    return (
      <p role="alert" className="p-8 text-live">
        {error}
      </p>
    );
  }
  if (!ask) return <p className="p-8 text-mute">Choosing a question…</p>;
  if (!ask.id || !ask.kind) {
    return (
      <p className="mx-auto max-w-2xl px-6 py-24 font-serif text-xl leading-9 text-ink normal-case!">
        No question to ask: every group the pictures form is already claimed by a word.
      </p>
    );
  }
  const strikes = ask.kind === "group" || ask.kind === "belong";
  const prompt =
    ask.kind === "group"
      ? "What would you call the ones left? Enter to go on, empty if they have no name"
      : ask.kind === "odd"
        ? "What sets it apart? Enter to go on"
        : "Anything: a color, a move, a feeling. Enter to go on, Escape to skip";
  const box = (onEnter: () => void) => (
    <form
      className="flex w-full max-w-2xl items-center gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        onEnter();
      }}
    >
      <input
        autoFocus
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key !== "Escape") return;
          if (ask.kind === "notice") void send({ skip: true });
          else {
            setNaming(false);
            setOdd(null);
          }
        }}
        placeholder={prompt}
        aria-label={QUESTION[ask.kind!](ask)}
        className="w-full border-0 border-b border-line bg-transparent px-1 py-1 font-serif text-lg text-ink outline-none"
      />
    </form>
  );
  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col bg-bg0 text-ink">
      <h1 className="m-0 bg-transparent! py-3 text-center font-serif text-2xl! font-normal text-ink! normal-case!">
        {QUESTION[ask.kind](ask)}
      </h1>
      <div
        className={`grid min-h-0 flex-1 gap-3 px-6 ${
          ask.kind === "notice" ? "grid-cols-1" : ask.kind === "odd" ? "grid-cols-3" : "grid-cols-3 grid-rows-3"
        }`}
      >
        {ask.posts.map((k, i) => (
          <Tile
            key={`${ask.id}-${k}`}
            id={k}
            n={ask.posts.length > 1 ? i + 1 : null}
            post={posts[k]}
            large={ask.kind === "notice"}
            off={(strikes && struck.includes(k)) || (odd !== null && odd !== k)}
            onPick={() => (ask.kind === "odd" ? setOdd(k) : strikes ? toggle(k) : undefined)}
          />
        ))}
      </div>
      <div className="flex h-16 items-center justify-center gap-6 px-6 text-sm text-ink2 normal-case!">
        {naming ? (
          box(() => void send({ name: text }))
        ) : ask.kind === "notice" ? (
          box(() => void send({ text }))
        ) : ask.kind === "odd" && odd ? (
          box(() => void send({ odd, text }))
        ) : (
          <>
            {strikes && <span>1 to {ask.posts.length} strike what does not belong</span>}
            {ask.kind === "odd" && <span>1 2 3 pick the odd one</span>}
            {ask.kind === "group" && <span>Enter name the rest</span>}
            {ask.kind === "group" && <span>N not a thing</span>}
            {ask.kind === "belong" && <span>Enter the rest belong</span>}
            <span>Space skip</span>
            <Link to="/pairs" search={{ readout: true }} className="text-mute no-underline hover:text-ink">
              the December sitting
            </Link>
          </>
        )}
      </div>
    </div>
  );
}

/** A post at rest is a still; a video plays only while the pointer is on it. */
function Tile({
  id,
  n,
  post,
  large,
  off,
  onPick,
}: {
  id: string;
  n: number | null;
  post: ThemePost | undefined;
  large: boolean;
  off: boolean;
  onPick: () => void;
}) {
  const [hover, setHover] = useState(false);
  const still = post?.frames
    ? mediaUrl(id, `f-${Math.floor(post.frames / 2)}.jpg`)
    : post?.slides
      ? mediaUrl(id, "slide-1.webp")
      : undefined;
  const play = (hover || large) && post?.video;
  return (
    <button
      type="button"
      onClick={onPick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      className={`relative min-h-0 cursor-pointer overflow-hidden border-0 bg-transparent p-0 transition-opacity ${off ? "opacity-20" : ""}`}
    >
      {play ? (
        <video className="block h-full w-full object-contain" src={mediaUrl(id, post.video!)} muted loop autoPlay playsInline />
      ) : still ? (
        <img className="block h-full w-full object-contain" src={still} alt="" />
      ) : (
        <span className="grid h-full place-items-center text-mute">no picture</span>
      )}
      {n !== null && (
        <span className="absolute top-1 left-1 bg-bg0/80 px-1.5 font-serif text-base text-ink">{n}</span>
      )}
    </button>
  );
}
