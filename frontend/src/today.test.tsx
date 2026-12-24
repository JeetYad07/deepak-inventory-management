import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { Shell } from "./App";
import { moveDay } from "./helpers";
import { setLanguage } from "./language";
import { allowedPage, parsePage } from "./pages";
import { DaySwitch, Figures, Shown } from "./screens/Today";
import type { Dashboard } from "./types";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

const quiet: Dashboard = {
  day: "2026-12-25", made: "120.000", accepted: "95.000", rejected: "5.000", to_check: "20.000", made_day_before: "105.000",
  work_amount: "2450.00", workers_worked: 6, owed: "18300.00", corrections_waiting: 0,
  sizes_without_materials: 0, work_types_without_rate: 0, low_materials: [], more_low: 0, setup_unfinished: false,
};
const low = {
  product_size_id: "m", product_name: "Kurta", size_name: "M", component_name: "Kapda", pieces_left: 40, days_left: "2.0",
};
const figures = (more: Partial<Dashboard> = {}) => html(<Figures data={{ ...quiet, ...more }} />);
const links = (page: string) => [...page.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);

describe("the first page", () => {
  it("is Aaj for the owner and Work for a supervisor", () => {
    expect(allowedPage(parsePage("").page, "OWNER")).toBe("today");
    expect(allowedPage(parsePage("").page, "SUPERVISOR")).toBe("work");
  });
  it("is never Aaj for a supervisor, even with its address", () => {
    expect(allowedPage(parsePage("#/today").page, "SUPERVISOR")).toBe("work");
  });
  it("can be reached from the header by the owner only", () => {
    const shell = (isOwner: boolean) => html(<Shell page="stock" userName="D" isOwner={isOwner}>page</Shell>);
    expect(links(shell(true))).toContain("#/today");
    expect(links(shell(false))).not.toContain("#/today");
    expect(shell(true).match(/<nav.*<\/nav>/)![0].match(/<a /g)).toHaveLength(5);
  });
});

it("opens the corrections part of Stock by address", () => {
  expect(parsePage("#/stock/corrections")).toEqual({ page: "stock", section: "corrections" });
  expect(parsePage("#/stock/workers")).toEqual({ page: "stock" });
});

it("moves between days across months, years and leap days", () => {
  expect(moveDay("2026-12-31", 1)).toBe("2027-01-01");
  expect(moveDay("2026-03-01", -1)).toBe("2026-02-28");
  expect(moveDay("2028-02-28", 1)).toBe("2028-02-29");
});

it("never offers a day after today", () => {
  const next = (day: string) => html(<DaySwitch day={day} today="2026-12-25" onMove={nothing} />).split("Agla din")[1];
  expect(next("2026-12-25")).toMatch(/^"[^>]*disabled/);
  expect(next("2026-12-24")).not.toMatch(/^"[^>]*disabled/);
});

describe("what needs attention", () => {
  it("is nothing when all is well", () => {
    expect(figures()).toContain("Sab theek hai");
    expect(links(figures())).toEqual(["#/wages"]);
  });
  it("lists only what applies, each leading to its screen", () => {
    const page = figures({ corrections_waiting: 2, low_materials: [low], more_low: 2 });
    expect(page).not.toContain("Sab theek hai");
    expect(links(page)).toEqual(["#/stock/corrections", "#/stock", "#/stock", "#/wages"]);
    expect(page).toContain("2 ginti ka jawab baaki");
    expect(page).toContain("Kapda sirf 40 pieces ka hai, kareeb 2 din");
    expect(page).toContain("Aur 2 size ka maal kam hai");
    expect(links(figures({ sizes_without_materials: 1, work_types_without_rate: 1 }))).toEqual([
      "#/setup/products", "#/setup/rates", "#/wages",
    ]);
  });
});

it("shows the day's production, work and what is owed", () => {
  const page = figures();
  for (const figure of [">120<", ">95<", ">5<", ">20<", "105", "₹2,450.00", "₹18,300.00", "6 karigar"]) expect(page).toContain(figure);
});

it("sends a new factory to its setup instead of saying all is well", () => {
  const page = figures({ setup_unfinished: true });
  expect(page).not.toContain("Sab theek hai");
  expect(links(page)[0]).toBe("#/setup");
});

it("says so when the figures belong to another day than the one asked for", () => {
  const shown = (day: string) => html(<Shown data={quiet} day={day} />);
  expect(shown("2026-12-25")).not.toContain("hisaab dikh raha hai");
  expect(shown("2026-12-26")).toContain("25 Dec 2026 ka hisaab dikh raha hai");
  expect(shown("2026-12-26")).toContain(">120<");
});
