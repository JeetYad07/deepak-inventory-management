import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { addRecent, matching, readRecent, recentFirst } from "./lists";

const rows = (...ids: string[]) => ids.map((id) => ({ id }));
const ids = (list: { id: string }[]) => list.map((r) => r.id);
const ram = { id: "1", name: "Ram" };
const shyam = { id: "2", name: "Shyam" };

it("puts recently used rows first and keeps the rest in order", () => {
  expect(ids(recentFirst(rows("a", "b", "c"), ["c", "gone"]))).toEqual(["c", "a", "b"]);
  expect(ids(recentFirst(rows("a", "b", "c"), ["b", "a"]))).toEqual(["b", "a", "c"]);
});

describe("search", () => {
  it("ignores capitals and extra spaces", () => {
    expect(ids(matching([ram, shyam], " RAM ", {}))).toEqual(["1"]);
  });
  it("never hides a row with something typed in it", () => {
    expect(ids(matching([ram, shyam], "ram", { 2: "40" }))).toEqual(["1", "2"]);
  });
  it("keeps a row whose number was just erased, so it can be corrected", () => {
    expect(ids(matching([ram, shyam], "ram", { 2: "" }))).toEqual(["1", "2"]);
  });
  it("shows everyone when empty", () => {
    expect(ids(matching([ram, shyam], "", {}))).toEqual(["1", "2"]);
  });
});

describe("recent names on the phone", () => {
  let kept: Record<string, string>;
  beforeEach(() => {
    kept = {};
    vi.stubGlobal("localStorage", {
      getItem: (key: string) => kept[key] ?? null,
      setItem: (key: string, value: string) => void (kept[key] = value),
    });
  });
  afterEach(() => void vi.unstubAllGlobals());

  it("are newest first, without repeats, at most eight", () => {
    addRecent("workers", ["a", "b"]);
    expect(addRecent("workers", ["c", "a"])).toEqual(["c", "a", "b"]);
    expect(addRecent("workers", ["1", "2", "3", "4", "5", "6", "7"])).toEqual(["1", "2", "3", "4", "5", "6", "7", "c"]);
    expect(readRecent("workers")).toHaveLength(8);
    expect(readRecent("operations")).toEqual([]);
  });
  it("are ignored when damaged", () => {
    for (const damaged of ["{", '{"a":1}', "null"]) {
      vi.stubGlobal("localStorage", { getItem: () => damaged, setItem: () => {} });
      expect(readRecent("workers")).toEqual([]);
    }
  });
});
