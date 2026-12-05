import type { ThemeBucket, ThemePiece } from "../api/themes";

// Keys 1-9 then 0 pick the first ten buckets; the rest are picked by click.
export const BUCKET_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"] as const;

export function bucketOf(buckets: ThemeBucket[], pieceId: string): ThemeBucket | undefined {
  return buckets.find((b) => b.pieces.includes(pieceId));
}

function withKeys(bucket: ThemeBucket, pieces: Map<string, ThemePiece>): ThemeBucket {
  const keys = new Set<string>();
  for (const id of bucket.pieces) for (const k of pieces.get(id)?.keys ?? []) keys.add(k);
  return { ...bucket, keys: [...keys] };
}

/** Put a piece in `target`; placing it where it already is takes it out again. */
export function place(
  buckets: ThemeBucket[],
  pieceId: string,
  target: string,
  pieces: Map<string, ThemePiece>,
): ThemeBucket[] {
  const was = bucketOf(buckets, pieceId)?.name;
  return buckets.map((b) => {
    const has = b.pieces.includes(pieceId);
    if (b.name === target && was !== target) return withKeys({ ...b, pieces: [...b.pieces, pieceId] }, pieces);
    if (has) return withKeys({ ...b, pieces: b.pieces.filter((p) => p !== pieceId) }, pieces);
    return b;
  });
}

export function addBucket(buckets: ThemeBucket[], name: string): ThemeBucket[] {
  const clean = name.trim();
  if (!clean || buckets.some((b) => b.name === clean)) return buckets;
  return [...buckets, { name: clean, pieces: [], keys: [] }];
}

export function renameBucket(buckets: ThemeBucket[], from: string, to: string): ThemeBucket[] {
  const clean = to.trim();
  if (!clean || buckets.some((b) => b.name === clean)) return buckets;
  return buckets.map((b) => (b.name === from ? { ...b, name: clean } : b));
}

export function removeBucket(buckets: ThemeBucket[], name: string): ThemeBucket[] {
  return buckets.filter((b) => b.name !== name);
}
