import type { Labels, WordStats, WordSummary } from "../api/words";

/** Say yes to one post; its slot waits for the next pick. */
export function flag(labels: Labels, key: string): Labels {
  return { ...labels, yes: [...labels.yes, key] };
}

/** A verdict said outright replaces whatever the post had: yes, or a firm no. */
export function judge(labels: Labels, key: string, yes: boolean): Labels {
  const without = (keys: string[]) => keys.filter((k) => k !== key);
  return {
    yes: yes ? [...without(labels.yes), key] : without(labels.yes),
    seen: without(labels.seen),
    no: yes ? without(labels.no) : [...without(labels.no), key],
  };
}

/** Put a post back among the skipped, undoing a verdict said outright. */
export function unjudge(labels: Labels, key: string): Labels {
  const without = (keys: string[]) => keys.filter((k) => k !== key);
  return { yes: without(labels.yes), seen: [...without(labels.seen), key], no: without(labels.no) };
}

/** Move past the page: what is left on it is skipped, a light no. */
export function turn(labels: Labels, page: string[]): Labels {
  return { ...labels, seen: [...labels.seen, ...page] };
}

/** Put the server's pick in the slot `key` held; no pick left shrinks the page. */
export function refill(page: string[], key: string, pick: string | undefined): string[] {
  return pick && !page.includes(pick)
    ? page.map((k) => (k === key ? pick : k))
    : page.filter((k) => k !== key);
}

/** Keep the real posts on a page and fill it to `size` with new picks, in order. */
export function topUp(page: string[], picks: string[], size: number, wait = "~"): string[] {
  const kept = page.filter((k) => !k.startsWith(wait));
  return [...kept, ...picks.filter((k) => !kept.includes(k))].slice(0, size);
}

export const pct = (x: number) => `${Math.round(x * 100)}%`;

/** How well the stack predicts him, in his words. */
export function statsLine(s: WordStats, word: string): string {
  if (s.loading) return "loading vectors, pages are random until then";
  if (s.warmup > 0) return `learning starts after ${s.warmup} more ${word} posts`;
  if (s.score === null) return `learning; testing itself on random posts, ${s.tested} so far`;
  const best = s.spaces[0];
  return (
    `picks your ${word} one over a passed one ${pct(s.score)} of the time (chance 50%), ` +
    `on ${s.tested} posts it had not learned from` +
    (best ? ` · sharpest eye: ${best.name} ${pct(best.score)}` : "")
  );
}

/** What the last retrain learned from, or nothing before the first one. */
export function fitLine(s: WordStats, word: string): string {
  if (!s.fit) return "";
  const f = s.fit;
  const firm = f.no ? `, ${f.no} no` : "";
  return `retrain ${f.round}: learned from ${f.yes} ${word}${firm} and ${f.seen} skipped in ${f.seconds} s`;
}

/** Words in runs of one field, in the order the server sends them (already grouped). */
export function byField(words: WordSummary[]): { field: string; words: WordSummary[] }[] {
  const out: { field: string; words: WordSummary[] }[] = [];
  for (const w of words) {
    const last = out.at(-1);
    if (last?.field === w.field) last.words.push(w);
    else out.push({ field: w.field, words: [w] });
  }
  return out;
}
