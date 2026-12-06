import { describe, expect, it } from "vitest";
import type { ArtsyStats } from "../api/themes";
import { fitLine, flag, refill, statsLine, turn } from "./artsyStack";

const empty = { artsy: [], seen: [] };
const stats = (over: Partial<ArtsyStats>): ArtsyStats => ({
  flags: 0,
  seen: 0,
  warmup: 0,
  loading: false,
  fit: null,
  tested: 0,
  tested_flags: 0,
  score: null,
  spaces: [],
  ...over,
});

describe("artsy stack", () => {
  it("a flag adds to artsy and turning the page marks the rest seen", () => {
    expect(flag(empty, "a").artsy).toEqual(["a"]);
    expect(turn({ artsy: ["b"], seen: [] }, ["a", "c"]).seen).toEqual(["a", "c"]);
  });

  it("a pick fills the flagged post's slot", () => {
    expect(refill(["a", "b", "c"], "b", "d")).toEqual(["a", "d", "c"]);
  });

  it("no pick, or one already on the page, shrinks the page", () => {
    expect(refill(["a", "b"], "a", undefined)).toEqual(["b"]);
    expect(refill(["a", "b"], "a", "b")).toEqual(["b"]);
  });

  it("says where learning stands", () => {
    expect(statsLine(stats({ warmup: 12 }))).toContain("12 more artsy flags");
    expect(statsLine(stats({ tested: 7 }))).toContain("7 so far");
    expect(
      statsLine(stats({ score: 0.71, tested: 140, spaces: [{ name: "DINOv3", score: 0.74 }] })),
    ).toBe(
      "picks your artsy one over a passed one 71% of the time (chance 50%), on 140 posts it had not learned from · sharpest eye: DINOv3 74%",
    );
  });

  it("names the last retrain, and nothing before the first", () => {
    expect(fitLine(stats({}))).toBe("");
    expect(
      fitLine(stats({ fit: { round: 12, artsy: 34, seen: 210, seconds: 0.15, at: "" } })),
    ).toBe("retrain 12: learned from 34 artsy and 210 seen in 0.15 s");
  });
});
