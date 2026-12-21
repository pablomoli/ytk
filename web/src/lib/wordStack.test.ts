import { describe, expect, it } from "vitest";
import type { WordStats } from "../api/words";
import {
  byField,
  fitLine,
  flag,
  judge,
  unjudge,
  refill,
  statsLine,
  topUp,
  turn,
} from "./wordStack";

const empty = { yes: [], seen: [], no: [] };
const stats = (over: Partial<WordStats>): WordStats => ({
  yes: 0,
  seen: 0,
  no: 0,
  warmup: 0,
  loading: false,
  fit: null,
  tested: 0,
  tested_yes: 0,
  score: null,
  spaces: [],
  ...over,
});

describe("word stack", () => {
  it("a yes adds to the word and turning the page marks the rest seen", () => {
    expect(flag(empty, "a").yes).toEqual(["a"]);
    expect(turn({ yes: ["b"], seen: [], no: [] }, ["a", "c"]).seen).toEqual(["a", "c"]);
  });

  it("a pick fills the flagged post's slot; none, or a repeat, shrinks the page", () => {
    expect(refill(["a", "b", "c"], "b", "d")).toEqual(["a", "d", "c"]);
    expect(refill(["a", "b"], "a", undefined)).toEqual(["b"]);
    expect(refill(["a", "b"], "a", "b")).toEqual(["b"]);
  });

  it("an undo that lands on a half-loaded page fills it back up", () => {
    expect(topUp([], ["a", "b", "c"], 2)).toEqual(["a", "b"]);
    expect(topUp(["x", "~y"], ["x", "b", "c"], 3)).toEqual(["x", "b", "c"]);
  });

  it("a verdict said outright replaces a skip, and can be reversed", () => {
    const skipped = { yes: [], seen: ["a", "b"], no: [] };
    expect(judge(skipped, "a", true)).toEqual({ yes: ["a"], seen: ["b"], no: [] });
    expect(judge(skipped, "a", false)).toEqual({ yes: [], seen: ["b"], no: ["a"] });
    expect(judge({ yes: ["a"], seen: [], no: [] }, "a", false).no).toEqual(["a"]);
  });

  it("a verdict can be taken back to a skip", () => {
    expect(unjudge({ yes: ["a"], seen: ["b"], no: [] }, "a")).toEqual({
      yes: [],
      seen: ["b", "a"],
      no: [],
    });
  });

  it("says where learning stands, in the word's own name", () => {
    expect(statsLine(stats({ warmup: 12 }), "cozy")).toBe(
      "learning starts after 12 more cozy posts",
    );
    expect(statsLine(stats({ tested: 7 }), "cozy")).toContain("7 so far");
    expect(
      statsLine(
        stats({ score: 0.71, tested: 140, spaces: [{ name: "DINOv3", score: 0.74 }] }),
        "artsy",
      ),
    ).toBe(
      "picks your artsy one over a passed one 71% of the time (chance 50%), on 140 posts it had not learned from · sharpest eye: DINOv3 74%",
    );
  });

  it("names the last retrain, and nothing before the first", () => {
    expect(fitLine(stats({}), "artsy")).toBe("");
    expect(
      fitLine(stats({ fit: { round: 12, yes: 34, seen: 210, seconds: 0.15, at: "" } }), "artsy"),
    ).toBe("retrain 12: learned from 34 artsy and 210 skipped in 0.15 s");
  });
});

describe("byField", () => {
  it("keeps each field's words together, in the order sent", () => {
    const w = (slug: string, field: string) => ({ slug, name: slug, yes: 0, seen: 0, field });
    const got = byField([w("a", "Body"), w("b", "Body"), w("c", "Maps"), w("d", "Other")]);
    expect(got.map((g) => [g.field, g.words.map((x) => x.slug)])).toEqual([
      ["Body", ["a", "b"]],
      ["Maps", ["c"]],
      ["Other", ["d"]],
    ]);
  });
});
