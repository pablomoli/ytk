import { useQueries, useQuery } from "@tanstack/react-query";
import { apiGet, apiSend, queryClient } from "./client";

export type Space = "siglip2" | "dinov3" | "radio" | "csd" | "text";
export type KinGroup = "subject" | "structure" | "style" | "words";
export type Kin = {
  keys: string[];
  /** Per model, each post's nearest posts as indices into `keys`, nearest first. */
  near: Record<KinGroup, number[][]>;
  /** Share of nearest posts the three image models have in common, per post. */
  agree: number[];
};
export type Arrange = "subject" | "structure" | "style";
export type FieldData = {
  keys: string[];
  aspect: number[];
  day: (number | null)[];
  cols: number;
  rows: number;
  cell: [number, number];
  layouts: Record<Arrange, [number, number, number][]>;
};

export type WordScores = {
  name: string;
  yes: string[];
  seen: string[];
  no: string[];
  /** Every post's probability of a yes; empty until the model has learned. */
  p: Record<string, number>;
  /** The posts `by` runs over, in order. */
  order: string[];
  /** The same probability as each model alone reads it. */
  by: Partial<Record<Space, number[]>>;
  /** How well each model tells this word's yes from its no, 0.5 chance to 1. */
  skill: Partial<Record<Space, number>>;
  more_yes: number;
  more_not: number;
};

export type Verdict = "yes" | "no" | "seen" | "clear";

export function useField() {
  return useQuery({
    queryKey: ["field"],
    queryFn: () => apiGet<FieldData>("/api/field"),
    staleTime: Infinity,
  });
}

export function useKin() {
  return useQuery({ queryKey: ["field-kin"], queryFn: () => apiGet<Kin>("/api/field/kin"), staleTime: Infinity });
}

// one function, so the set is the same object from render to render
const asSet = (d: { keys: string[] }) => new Set(d.keys);

/** The posts whose video carries its own depth, frame by frame. */
export function useMoving() {
  return useQuery({
    queryKey: ["field-moving"],
    queryFn: () => apiGet<{ keys: string[] }>("/api/field/moving"),
    staleTime: Infinity,
    select: asSet,
  });
}

export const scoresKey = (slug: string) => ["word-scores", slug];

const scoresOf = (slug: string) => ({
  queryKey: scoresKey(slug),
  queryFn: () => apiGet<WordScores>(`/api/words/${slug}/scores`),
  staleTime: Infinity,
});

export function useScores(slug: string | null) {
  return useQuery({ ...scoresOf(slug ?? ""), enabled: slug !== null });
}

/** Every word's reading at once; a word still loading is left out. */
export function useAllScores(slugs: string[]) {
  return useQueries({
    queries: slugs.map(scoresOf),
    combine: (rs) => rs.flatMap((r) => (r.data ? [r.data] : [])),
  });
}

/** Ask for every word's reading ahead of time, one after another, so lighting one does not wait. */
export async function fetchScoresAhead(slugs: string[]) {
  for (const slug of slugs) await queryClient.prefetchQuery(scoresOf(slug));
}

export const judge = (slug: string, key: string, verdict: Verdict) =>
  apiSend<WordScores>(`/api/words/${slug}/judge`, "POST", { key, verdict });

export type Shared = {
  n: number;
  ready: boolean;
  /** Look phrases the handful matches more than the rest does. */
  phrases: string[];
  traits: string[];
  traits_less: string[];
  captions: string[];
  /** Which model keeps the handful together, best first; 0.5 is no better than chance. */
  held: { by: KinGroup; auc: number }[];
};

export function useShared(keys: string[] | null) {
  return useQuery({
    queryKey: ["field-shared", keys],
    queryFn: () => apiSend<Shared>("/api/field/shared", "POST", { keys }),
    enabled: keys !== null && keys.length > 0,
    staleTime: Infinity,
  });
}

export const keep = (name: string, keys: string[]) =>
  apiSend<{ slug: string }>("/api/field/keep", "POST", { name, keys });

/** Each post's creator handle. */
export function useCreators() {
  return useQuery({
    queryKey: ["field-creators"],
    queryFn: () => apiGet<{ by: Record<string, string> }>("/api/field/creators"),
    staleTime: Infinity,
  });
}
