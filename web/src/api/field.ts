import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./client";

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

export const scoresKey = (slug: string) => ["word-scores", slug];

export function useScores(slug: string | null) {
  return useQuery({
    queryKey: scoresKey(slug ?? ""),
    queryFn: () => apiGet<WordScores>(`/api/words/${slug}/scores`),
    enabled: slug !== null,
    staleTime: Infinity,
  });
}

export const judge = (slug: string, key: string, verdict: Verdict) =>
  apiSend<WordScores>(`/api/words/${slug}/judge`, "POST", { key, verdict });
