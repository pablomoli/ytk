import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./client";

/** field: the group the page shows a word under, from words/_fields.yaml; "Other" if unfiled. */
export type WordSummary = { slug: string; name: string; yes: number; seen: number; field: string };
/** yes: fits the word. seen: skipped with the page, a light no. no: said outright. */
export type Labels = { yes: string[]; seen: string[]; no: string[] };
export type WordLabels = Labels & { name: string; rev: number };

export type WordStats = {
  yes: number;
  seen: number;
  no: number;
  warmup: number;
  loading: boolean;
  fit: {
    round: number;
    yes: number;
    seen: number;
    no?: number;
    seconds: number;
    at: string;
  } | null;
  tested: number;
  tested_yes: number;
  score: number | null;
  spaces: { name: string; score: number }[];
};

/** A save made from an older revision is refused; `stale` carries what is saved instead. */
export type WordStep =
  | { picks: string[]; stats: WordStats; rev: number; stale?: undefined }
  | { stale: Labels & { rev: number } };

export type Readback = {
  ready: boolean;
  loading?: boolean;
  need: number;
  /** Posts still missing before the model learns: ones that fit, ones that do not. */
  more_yes?: number;
  more_not?: number;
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

export const createWord = (name: string) =>
  apiSend<{ slug: string }>("/api/words", "POST", { name });

export const wordStep = (slug: string, labels: Labels, rev: number, exclude: string[], n: number) =>
  apiSend<WordStep>(`/api/words/${slug}/step`, "POST", { ...labels, rev, exclude, n });

export const readback = (slug: string, top: number) =>
  apiGet<Readback>(`/api/words/${slug}/readback?top=${top}`);

export type Look = {
  name: string;
  /** Posts said to fit the word, closest to this look first. */
  fits: string[];
  /** Skipped posts with the same look. */
  skipped: string[];
  note: { agree?: boolean | null; note?: string };
};
export type Looks = { question: string; looks: Look[] };

export function useLooks(slug: string) {
  return useQuery({
    queryKey: ["word-looks", slug],
    queryFn: () => apiGet<Looks>(`/api/words/${slug}/looks`),
    staleTime: Infinity,
  });
}

export const saveLookNote = (slug: string, look: string, agree: boolean | null, note: string) =>
  apiSend<{ ok: boolean }>(`/api/words/${slug}/looks/note`, "POST", { look, agree, note });

export const setLookMember = (slug: string, look: string, key: string, member: boolean) =>
  apiSend<{ ok: boolean }>(`/api/words/${slug}/looks/member`, "POST", { look, key, member });
