import { describe, expect, it } from "vitest";
import type { ThemeBucket, ThemePiece } from "../api/themes";
import { addBucket, bucketOf, place, removeBucket, renameBucket } from "./themeBuckets";

const piece = (id: string, keys: string[]): ThemePiece => ({
  id,
  name: id,
  terms: [],
  size: keys.length,
  disputed: 0,
  leans: [],
  keys,
});
const pieces = new Map([
  ["5.1", piece("5.1", ["a", "b"])],
  ["5.3", piece("5.3", ["c"])],
]);
const empty: ThemeBucket[] = [
  { name: "Recipes", pieces: [], keys: [] },
  { name: "Drinks", pieces: [], keys: [] },
];

describe("place", () => {
  it("puts a piece in a bucket with its posts", () => {
    const b = place(empty, "5.1", "Recipes", pieces);
    expect(b[0]).toEqual({ name: "Recipes", pieces: ["5.1"], keys: ["a", "b"] });
  });

  it("moves a piece out of its old bucket", () => {
    let b = place(empty, "5.1", "Recipes", pieces);
    b = place(b, "5.1", "Drinks", pieces);
    expect(bucketOf(b, "5.1")?.name).toBe("Drinks");
    expect(b[0]).toEqual({ name: "Recipes", pieces: [], keys: [] });
  });

  it("placing a piece where it already is takes it out", () => {
    let b = place(empty, "5.3", "Recipes", pieces);
    b = place(b, "5.3", "Recipes", pieces);
    expect(bucketOf(b, "5.3")).toBeUndefined();
  });

  it("merges two pieces into one bucket", () => {
    let b = place(empty, "5.1", "Recipes", pieces);
    b = place(b, "5.3", "Recipes", pieces);
    expect(b[0]?.keys.sort()).toEqual(["a", "b", "c"]);
  });
});

describe("bucket list", () => {
  it("refuses blank and duplicate names", () => {
    expect(addBucket(empty, "  ")).toBe(empty);
    expect(addBucket(empty, "Drinks")).toBe(empty);
    expect(renameBucket(empty, "Recipes", "Drinks")).toBe(empty);
  });

  it("adds, renames and removes", () => {
    let b = addBucket(empty, " Local ");
    expect(b.at(-1)?.name).toBe("Local");
    b = renameBucket(b, "Local", "Florida");
    expect(b.at(-1)?.name).toBe("Florida");
    expect(removeBucket(b, "Florida")).toHaveLength(2);
  });
});
