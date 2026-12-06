import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "./client";

export type ThemeLean = { shelf: string; posts: number };

export type ThemePiece = {
  id: string;
  name: string;
  terms: string[];
  size: number;
  disputed: number;
  leans: ThemeLean[];
  keys: string[];
};

export type ThemeShelf = { name: string; size: number; disputed: number; pieces: ThemePiece[] };

export type ThemePost = {
  label: string;
  source: "instagram" | "tiktok";
  url: string;
  video: string | null;
  slides: number;
  frames: number;
};

export type ThemeBucket = { name: string; pieces: string[]; keys: string[] };

export type ThemesData = {
  target: number;
  shelves: ThemeShelf[];
  posts: Record<string, ThemePost>;
  buckets: ThemeBucket[];
};

export const mediaUrl = (key: string, name: string) =>
  `/api/themes/media/${key}/${encodeURIComponent(name)}`;

export function useThemes() {
  return useQuery({
    queryKey: ["themes"],
    queryFn: () => apiGet<ThemesData>("/api/themes"),
    staleTime: Infinity,
  });
}

export function useSaveBuckets() {
  return useMutation({
    mutationFn: (buckets: ThemeBucket[]) =>
      apiSend<{ buckets: number }>("/api/themes/buckets", "PUT", { buckets }),
  });
}

export type ArtsyData = { artsy: string[]; seen: string[] };

export function useArtsy() {
  return useQuery({
    queryKey: ["artsy"],
    queryFn: () => apiGet<ArtsyData>("/api/artsy"),
    staleTime: Infinity,
  });
}

export type ArtsyStats = {
  flags: number;
  seen: number;
  warmup: number;
  loading: boolean;
  fit: { round: number; artsy: number; seen: number; seconds: number; at: string } | null;
  tested: number;
  tested_flags: number;
  score: number | null;
  spaces: { name: string; score: number }[];
};

export type ArtsyStep = { picks: string[]; stats: ArtsyStats };

export const artsyStep = (data: ArtsyData, exclude: string[], n: number) =>
  apiSend<ArtsyStep>("/api/artsy/step", "POST", { ...data, exclude, n });
