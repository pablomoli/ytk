import { apiGet, apiSend } from "./client";

export type Choice = "left" | "right" | "both" | "neither" | "same" | "cant";
export type Trial = { id: string; left: string; right: string; ask: boolean };
export type PairsState = {
  queue: string;
  total: number;
  done: number;
  next: Trial | null;
  first: number;
  first_cant: number;
  complete: boolean;
};
/** Whether each side's picture loaded and, for a video, played, when the answer was given. */
export type Seen = { key: string; loaded: boolean; played: boolean; at: number };
export type Shown = Record<"left" | "right", Seen>;

export type Tally = { more: number; of: number; p: number; subjects_more: number; subjects_less: number };
export type Described = {
  swatches: { hex: string; share: number }[];
  neutral: number;
  colors: number;
  vivid: number;
  light: number;
  quiet: number;
  cuts: number | null;
  motion: number | null;
};
export type Readout = {
  answered: number;
  choices: Partial<Record<Choice, number>>;
  left_share: number;
  repeats: { same: number; of: number };
  subjects: number;
  measures: {
    measure: string;
    more_label: string;
    less_label: string;
    all: Tally;
    apart: Tally;
    control: Tally;
  }[];
  model: { ready: boolean; trained_on?: number; held?: number; wins?: number; of?: number; p?: number };
  reasons: { trial: string; left: string; right: string; choice: Choice; reason: string }[];
  pairs: { trial: string; left: string; right: string; choice: Choice; repeat: boolean }[];
  described: Record<string, Described>;
};

export const pairsState = () => apiGet<PairsState>("/api/pairs");

export const pairsAnswer = (body: {
  trial?: string;
  choice: Choice | "undone";
  ms?: number;
  reason?: string;
  shown?: Shown;
  session: string;
  queue: string;
}) => apiSend<PairsState>("/api/pairs/answer", "POST", body);

export const pairsReadout = () => apiGet<Readout>("/api/pairs/readout");

export type WordPair = { name: string; answered: number; left: string | null; right: string | null };

export const wordPair = (slug: string) => apiGet<WordPair>(`/api/pairs/word/${slug}`);

export const wordPairAnswer = (
  slug: string,
  body: { left: string; right: string; choice: Choice; ms: number; reason: string; shown: Shown; session: string },
) => apiSend<WordPair>(`/api/pairs/word/${slug}`, "POST", body);
