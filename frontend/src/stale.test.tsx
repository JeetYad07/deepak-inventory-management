/** Lists can change under an open screen. What is saved must stay what is shown. */
import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { afterLoad, MastersContext, type Masters } from "./hooks";
import { setLanguage } from "./language";
import { inUseOrTyped, keepTyped } from "./lists";
import { RateForm, rateBehind, scopeInUse } from "./screens/setup/Rates";
import type { Product, WorkRate } from "./types";
import { Loaded, Picker, SizePicker } from "./ui";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

const size = (id: string, is_active = true) => ({ id, size_name: id, is_active, piece_weight_grams: null });
const cap: Product = { id: "cap", name: "Cap", is_active: true, sizes: [size("M"), size("L", false)] };
const old: Product = { id: "old", name: "Old", is_active: false, sizes: [size("S")] };
const masters: Masters = {
  user: { full_name: "D", username: "d", email: null, role: "OWNER", can_pay: false },
  products: [cap, old], components: [], workers: [], workTypes: [],
};
const inApp = (screen: React.ReactNode) => html(<MastersContext.Provider value={masters}>{screen}</MastersContext.Provider>);
const NOTHING_CHOSEN = /<option value="" disabled="" selected="">/;

describe("a choice that is no longer offered", () => {
  it("empties a picker, so the form cannot be sent", () => {
    const picker = (value: string) => html(<Picker label="Karigar" value={value} onChange={nothing} options={[{ id: "1", name: "Ram" }]} />);
    expect(picker("1")).not.toMatch(NOTHING_CHOSEN);
    expect(picker("gone")).toMatch(NOTHING_CHOSEN);
  });
  it("empties the size picker too", () => {
    expect(inApp(<SizePicker value="M" onChange={nothing} />)).not.toMatch(NOTHING_CHOSEN);
    expect(inApp(<SizePicker value="L" onChange={nothing} />)).toMatch(NOTHING_CHOSEN);
    expect(inApp(<SizePicker value="S" onChange={nothing} />)).toMatch(NOTHING_CHOSEN);
  });
});

it("keeps a typed row on screen when its worker is gone", () => {
  const names = new Map([["1", "Ram"], ["2", "Anil"], ["3", "Geeta"]]);
  const rows = keepTyped([{ id: "2", name: "Anil" }], names, { 1: "9", 2: "4" }, (n) => `${n} (off)`);
  expect(rows).toEqual([{ id: "2", name: "Anil" }, { id: "1", name: "Ram (off)" }]);
});

it("shows a switched-off material whenever it has a quantity", () => {
  const material = (id: string, is_active: boolean) => ({ id, name: id, default_unit: "PCS", is_active });
  const all = [material("on", true), material("off", false), material("unused", false)];
  expect(inUseOrTyped(all, { off: "20" }).map((c) => c.id)).toEqual(["on", "off"]);
});

describe("a failed refresh", () => {
  it("keeps what was loaded, for the same address only", () => {
    const before = { path: "/a", data: [1] };
    expect(afterLoad(before, "/a", { error: "No signal" })).toEqual({ path: "/a", data: [1], error: "No signal" });
    expect(afterLoad(before, "/b", { error: "No signal" })).toEqual({ path: "/b", error: "No signal" });
    expect(afterLoad({ ...before, error: "No signal" }, "/a", { data: [2] })).toEqual({ path: "/a", data: [2] });
  });
  it("is shown above the content, not instead of it", () => {
    const view = (data?: number[]) => html(<Loaded from={{ data, error: "No signal", reload: nothing }} empty="">{() => <b>form</b>}</Loaded>);
    expect(view([1])).toMatch(/No signal.*<b>form<\/b>/);
    expect(view()).not.toContain("form");
  });
});

describe("rates", () => {
  const rate = (product_id: string | null, product_size_id: string | null, amount: string): WorkRate => ({
    id: amount, work_type_id: "k", product_id, product_size_id, rate: amount,
    effective_from: "2026-01-01", is_active: true, created_at: "2026-01-01T10:00:00",
  });
  it("offers only products and sizes in use", () => {
    expect(scopeInUse(masters.products, { product_id: null, product_size_id: null })).toBe(true);
    expect(scopeInUse(masters.products, { product_id: "cap", product_size_id: "M" })).toBe(true);
    expect(scopeInUse(masters.products, { product_id: "cap", product_size_id: "L" })).toBe(false);
    expect(scopeInUse(masters.products, { product_id: "old", product_size_id: null })).toBe(false);
  });
  it("does not list the own rate of a switched-off product", () => {
    const work = { id: "k", name: "Silai", is_active: true };
    const form = (...rates: WorkRate[]) => inApp(<RateForm work={work} rates={rates} onSaved={nothing} />);
    expect(form(rate("cap", null, "3"))).toContain("Jinka alag rate hai");
    expect(form(rate("old", null, "3"))).not.toContain("Jinka alag rate hai");
  });
  it("knows a size returns to its product's rate before the normal one", () => {
    const sizeM = { product_id: "cap", product_size_id: "M" };
    expect(rateBehind([rate(null, null, "2"), rate("cap", null, "3")], sizeM, "2026-12-25")?.rate).toBe("3");
    expect(rateBehind([rate(null, null, "2")], sizeM, "2026-12-25")).toBeUndefined();
    expect(rateBehind([rate("cap", null, "3")], { product_id: "cap", product_size_id: null }, "2026-12-25")).toBeUndefined();
  });
});
