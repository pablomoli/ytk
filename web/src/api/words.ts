import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./client";

export type WordSummary = { slug: string; name: string; yes: number; seen: number };
export type WordLabels = { name: string; yes: string[]; seen: string[] };
export type Labels = { yes: string[]; seen: string[] };

export type WordStats = {
  yes: number;
  seen: number;
  warmup: number;
  loading: boolean;
  fit: { round: number; yes: number; seen: number; seconds: number; at: string } | null;
  tested: number;
  tested_yes: number;
  score: number | null;
  spaces: { name: string; score: number }[];
};

export type WordStep = { picks: string[]; stats: WordStats };

export type Readback = {
  ready: boolean;
  loading?: boolean;
  need: number;
  spaces: { name: string; skill: number }[];
  traits: { trait: string; more: string; auc: number; yes: number; seen: number; clear: boolean }[];
  phrases: { phrase: string; auc: number; clear: boolean }[];
  unlike: { phrase: string; auc: number; clear: boolean }[];
  null: number | null;
  captions: { word: string; z: number; yes: number; seen: number }[];
  near_misses: string[];
  next: string[];
  next_scores: number[];
  likely: number;
  unjudged: number;
};

export function useWords() {
  return useQuery({
    queryKey: ["words"],
    queryFn: () => apiGet<{ words: WordSummary[] }>("/api/words"),
  });
}

export function useWord(slug: string) {
  return useQuery({
    queryKey: ["word", slug],
    queryFn: () => apiGet<WordLabels>(`/api/words/${slug}`),
    staleTime: Infinity,
  });
}

export const createWord = (name: string) => apiSend<{ slug: string }>("/api/words", "POST", { name });

export const wordStep = (slug: string, labels: Labels, exclude: string[], n: number) =>
  apiSend<WordStep>(`/api/words/${slug}/step`, "POST", { ...labels, exclude, n });

export const readback = (slug: string, top: number) =>
  apiGet<Readback>(`/api/words/${slug}/readback?top=${top}`);
