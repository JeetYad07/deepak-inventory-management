import { beforeEach, describe, expect, it } from "vitest";
import { allUsed, errorText, filledRows, formatNumber, groupBy, localDate, piecesToCheck } from "./helpers";
import { setLanguage } from "./language";

beforeEach(() => setLanguage("en"));

describe("filledRows", () => {
  it("keeps only the rows with a quantity, as typed", () => {
    expect(filledRows({ a: "12.5", b: "", c: " 3 ", d: "0" })).toEqual([["a", "12.5"], ["c", "3"]]);
  });
  it("refuses text and negative numbers", () => {
    expect(() => filledRows({ a: "12x" })).toThrow("12x");
    expect(() => filledRows({ a: "-1" })).toThrow("-1");
  });
  it("asks for at least one quantity", () => {
    expect(() => filledRows({ a: "" })).toThrow("at least one");
  });
});

describe("errorText", () => {
  it("shows the server's own message", () => {
    expect(errorText({ detail: "Not enough stock." }, 400)).toBe("Not enough stock.");
  });
  it("names the field in a validation error", () => {
    const body = { detail: [{ loc: ["body", "items", 0, "quantity"], msg: "Input should be greater than 0" }] };
    expect(errorText(body, 422)).toBe("quantity: Input should be greater than 0");
  });
  it("says when the backend cannot be reached", () => {
    expect(errorText(null, 502)).toContain("backend is running");
  });
  it("falls back when there is no message", () => {
    expect(errorText(null, 500)).toContain("500");
  });
});

it("uses the local calendar day, not UTC", () => {
  expect(localDate(new Date(2026, 0, 5, 0, 30))).toBe("2026-01-05");
});

it("formats quantities the Indian way without trailing zeros", () => {
  expect(formatNumber("123456.500")).toBe("1,23,456.5");
});

it("leaves rework and pending pieces open for the next check", () => {
  const checks = [
    { accepted_quantity: "60.000", rejected_quantity: "5.000" },
    { accepted_quantity: "10.000", rejected_quantity: "0.000" },
  ];
  expect(piecesToCheck("100.000", checks)).toBe(25);
});

it("groups rows in the order they first appear", () => {
  const rows = [{ k: "b", n: 1 }, { k: "a", n: 2 }, { k: "b", n: 3 }];
  expect(groupBy(rows, (r) => r.k)).toEqual([["b", [rows[0], rows[2]]], ["a", [rows[1]]]]);
});

it("marks everything a worker still holds as used, and nothing else", () => {
  const items = [
    { material_issue_item_id: "a", outstanding: "40.000" },
    { material_issue_item_id: "b", outstanding: "0.000" },
    { material_issue_item_id: "c", outstanding: "2.500" },
  ];
  expect(allUsed(items)).toEqual({ "a|CONSUMPTION": "40", "c|CONSUMPTION": "2.5" });
});
