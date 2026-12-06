import type { ArtsyData } from "../api/themes";

/** A fixed shuffle: the same key always lands in the same place, so the stack survives reloads. */
export function stackOrder(keys: string[]): string[] {
  const h = (s: string) => {
    let x = 2166136261;
    for (let i = 0; i < s.length; i++) x = Math.imul(x ^ s.charCodeAt(i), 16777619);
    return x >>> 0;
  };
  return [...keys].sort((a, b) => h(a) - h(b) || (a < b ? -1 : 1));
}

function next(order: string[], data: ArtsyData, skip: Set<string>, n: number): string[] {
  const done = new Set([...data.artsy, ...data.seen, ...skip]);
  const out: string[] = [];
  for (const k of order) {
    if (out.length >= n) break;
    if (!done.has(k)) out.push(k);
  }
  return out;
}

/** The first page: `size` posts not yet flagged or seen. */
export function firstPage(order: string[], data: ArtsyData, size: number): string[] {
  return next(order, data, new Set(), size);
}

/** Flag one post artsy; the next post in the stack takes its slot. */
export function flag(order: string[], data: ArtsyData, page: string[], key: string) {
  const nextData = { ...data, artsy: [...data.artsy, key] };
  const [fill] = next(order, nextData, new Set(page), 1);
  const nextPage = fill ? page.map((k) => (k === key ? fill : k)) : page.filter((k) => k !== key);
  return { data: nextData, page: nextPage };
}

/** Move past the page: what is left on it is marked seen and a fresh page comes up. */
export function turn(order: string[], data: ArtsyData, page: string[], size: number) {
  const nextData = { ...data, seen: [...data.seen, ...page] };
  return { data: nextData, page: next(order, nextData, new Set(), size) };
}
