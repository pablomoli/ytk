import { describe, expect, it } from "vitest";
import { firstPage, flag, stackOrder, turn } from "./artsyStack";

const order = ["a", "b", "c", "d", "e", "f"];
const empty = { artsy: [], seen: [] };

describe("artsy stack", () => {
  it("orders the same way every time, whatever the input order", () => {
    expect(stackOrder(["x1", "x2", "x3"])).toEqual(stackOrder(["x3", "x1", "x2"]));
  });

  it("skips flagged and seen posts", () => {
    expect(firstPage(order, { artsy: ["a"], seen: ["b"] }, 2)).toEqual(["c", "d"]);
  });

  it("a flagged post leaves and the next fills its slot", () => {
    const r = flag(order, empty, ["a", "b", "c"], "b");
    expect(r.data.artsy).toEqual(["b"]);
    expect(r.page).toEqual(["a", "d", "c"]);
  });

  it("an empty stack shrinks the page instead of repeating a post", () => {
    const r = flag(["a", "b"], empty, ["a", "b"], "a");
    expect(r.page).toEqual(["b"]);
  });

  it("turning the page marks the rest seen", () => {
    const r = turn(order, { artsy: ["b"], seen: [] }, ["a", "c"], 2);
    expect(r.data.seen).toEqual(["a", "c"]);
    expect(r.page).toEqual(["d", "e"]);
  });
});
