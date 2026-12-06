import type { ArtsyData, ArtsyStats } from "../api/themes";

/** Flag one post artsy; its slot waits for the next pick. */
export function flag(data: ArtsyData, key: string): ArtsyData {
  return { ...data, artsy: [...data.artsy, key] };
}

/** Move past the page: what is left on it is marked seen. */
export function turn(data: ArtsyData, page: string[]): ArtsyData {
  return { ...data, seen: [...data.seen, ...page] };
}

/** Put the server's pick in the slot `key` held; no pick left shrinks the page. */
export function refill(page: string[], key: string, pick: string | undefined): string[] {
  return pick && !page.includes(pick)
    ? page.map((k) => (k === key ? pick : k))
    : page.filter((k) => k !== key);
}

const pct = (x: number) => `${Math.round(x * 100)}%`;

/** One line on how well the stack predicts him, in his words. */
export function statsLine(s: ArtsyStats): string {
  if (s.loading) return "loading image vectors, pages are random until then";
  if (s.warmup > 0) return `learning starts after ${s.warmup} more artsy flags`;
  if (s.score === null)
    return `learning; testing itself on random posts, ${s.tested} so far`;
  const best = s.spaces[0];
  return (
    `picks your artsy one over a passed one ${pct(s.score)} of the time (chance 50%), ` +
    `on ${s.tested} posts it had not learned from` +
    (best ? ` · sharpest eye: ${best.name} ${pct(best.score)}` : "")
  );
}

/** What the last retrain learned from, or nothing before the first one. */
export function fitLine(s: ArtsyStats): string {
  if (!s.fit) return "";
  const f = s.fit;
  return `retrain ${f.round}: learned from ${f.artsy} artsy and ${f.seen} seen in ${f.seconds} s`;
}
