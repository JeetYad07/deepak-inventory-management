import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { Shell } from "./App";
import { formatShort, formatWholeRupees, moveDay } from "./helpers";
import { setLanguage } from "./language";
import { allowedPage, parsePage } from "./pages";
import { weekBars } from "./screens/Charts";
import { DaySwitch, Figures, Shown } from "./screens/Today";
import type { Dashboard } from "./types";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

const quiet: Dashboard = {
  day: "2026-12-25", made: "120.000", accepted: "95.000", rejected: "5.000", to_check: "20.000", made_day_before: "105.000",
  work_amount: "2450.00", workers_worked: 0, owed: "18300.00", corrections_waiting: 0,
  sizes_without_materials: 0, work_types_without_rate: 0, low_materials: [], more_low: 0, setup_unfinished: false,
  week: [
    ["19", 90, 0], ["20", 110, 4], ["21", 80, 0], ["22", 0, 0], ["23", 105, 0], ["24", 105, 0], ["25", 120, 5],
  ].map(([d, made, rejected]) => ({ day: `2026-12-${d}`, made: `${made}.000`, rejected: `${rejected}.000` })),
  products: [
    { product_id: "k", product_name: "Kurta", made: "420.000" },
    { product_id: "s", product_name: "Shirt", made: "105.000" },
  ],
  other_products_made: "0.000", workers: [], materials: [],
};
const low = {
  product_size_id: "m", product_name: "Kurta", size_name: "M", component_name: "Kapda", pieces_left: 40, days_left: "2.0", low: true,
};
const figures = (more: Partial<Dashboard> = {}, today = "2026-12-25") => html(<Figures data={{ ...quiet, ...more }} onDay={nothing} today={today} />);
const CARDS = ["#/production", "#/production", "#/work", "#/wages"];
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
    const shell = (isOwner: boolean) => html(<Shell page="stock" userName="D" isOwner={isOwner} mayPay>page</Shell>);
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
    expect(links(figures())).toEqual(CARDS);
  });
  it("lists only what applies, each leading to its screen", () => {
    const page = figures({ corrections_waiting: 2, low_materials: [low], more_low: 2 });
    expect(page).not.toContain("Sab theek hai");
    expect(links(page)).toEqual(["#/stock/corrections", ...CARDS]);
    expect(page).toContain("2 ginti ka jawab baaki");
    expect(page).toContain("3 size ka maal kam hai");
    expect(links(figures({ sizes_without_materials: 1, work_types_without_rate: 1 }))).toEqual([
      "#/setup/products", "#/setup/rates", ...CARDS,
    ]);
  });
});

it("counts the lines that need attention", () => {
  const count = (page: string) => page.match(/class="tag waiting">.*?<\/svg>(\d+)</)?.[1];
  expect(count(figures())).toBeUndefined();
  expect(count(figures({ corrections_waiting: 2, low_materials: [low], more_low: 2 }))).toBe("2");
});

it("shows the day's production, work and what is owed", () => {
  const page = figures({ workers_worked: 6 });
  for (const figure of [">120<", "95 pass, 5 fail", ">20<", "105", "₹2,450<", "₹18,300<", "6 karigar"]) expect(page).toContain(figure);
});

it("sends a new factory to its setup instead of saying all is well", () => {
  const page = figures({ setup_unfinished: true });
  expect(page).not.toContain("Sab theek hai");
  expect(links(page)[0]).toBe("#/setup");
});

it("says so when the figures belong to another day than the one asked for", () => {
  const shown = (day: string) => html(<Shown data={quiet} day={day} onDay={nothing} today={day} />);
  expect(shown("2026-12-25")).not.toContain("hisaab dikh raha hai");
  expect(shown("2026-12-26")).toContain("25 Dec 2026 ka hisaab dikh raha hai");
  expect(shown("2026-12-26")).toContain(">120<");
});

it("opens Work only for today, because that screen starts on today", () => {
  expect(links(figures({}, "2026-12-26"))).toEqual(["#/production", "#/production", "#/wages"]);
});

describe("the week", () => {
  const day = (made: string, rejected = "0") => ({ day: "2026-12-25", made, rejected });
  it("splits a day into good and failed pieces", () => {
    expect(weekBars([day("100", "25"), day("0")])).toEqual([
      { day: "2026-12-25", good: 75, failed: 25, label: "100" },
      { day: "2026-12-25", good: 0, failed: 0, label: "0" },
    ]);
  });
  it("does not draw a small day as all failed", () => {
    expect(weekBars([day("10000"), day("200", "1")])[1]).toMatchObject({ good: 200, failed: 0 });
  });
  const bars = (page: string) => [...page.matchAll(/<button[^>]*aria-label="([^"]*bane[^"]*)"[^>]*>/g)];
  it("has a button for every day that says its figures in words", () => {
    const week = bars(figures());
    expect(week).toHaveLength(7);
    expect(week[1][1]).toBe("20 Dec 2026: 110 bane, 4 fail");
    expect(week[6][0]).toContain('aria-current="date"');
    expect(week.filter(([b]) => b.includes("aria-current"))).toHaveLength(1);
  });
  it("shows every number even when the charts have not arrived", () => {
    const page = figures();
    for (const number of ["<b>90</b>", "<b>110</b>", "<b>0</b>", "<b>420</b>"]) expect(page).toContain(number);
  });
  it("says so when nothing was made, without empty charts", () => {
    const idle = quiet.week.map((d) => ({ ...d, made: "0.000", rejected: "0.000" }));
    const page = figures({ week: idle, products: [], made: "0" });
    expect(page).toContain("In 7 dinon mein kuch nahi bana");
    expect(page).not.toContain("NaN");
    expect(page).not.toContain('class="product"');
  });
  it("compares products and gathers the rest", () => {
    expect(figures()).not.toContain("Baaki sab");
    const page = figures({ other_products_made: "840.000" });
    expect(page).toContain("<b>840</b>");
    expect(page).toContain("Baaki sab");
  });
});

describe("the tables", () => {
  const worker = { worker_id: "r", worker_code: "W-1", name: "Ram", amount: "600.00", balance: "2100.00", name_is_shared: false };
  it("shows who worked, and an advance as an advance", () => {
    const page = figures({ workers: [worker, { ...worker, worker_id: "a", name: "Sita", balance: "-500.00" }], workers_worked: 7 });
    expect(page).toContain("₹2,100");
    expect(page).toMatch(/₹500<small>advance/i);
    expect(page).not.toContain("-₹");
    expect(links(page).at(-1)).toBe("#/wages");
  });
  it("tells workers with the same name apart, even when only one is listed", () => {
    expect(figures({ workers: [worker] })).not.toContain("W-1");
    expect(figures({ workers: [{ ...worker, name_is_shared: true }] })).toContain("Ram (W-1)");
  });
  it("names the day the earnings belong to", () => {
    expect(figures({ workers: [worker] })).toContain("25 Dec 2026 ke karigar");
  });
  it("shows the exact balance, because someone may pay from it", () => {
    const page = figures({ workers: [{ ...worker, balance: "99.50" }, { ...worker, worker_id: "a", balance: "-0.30" }] });
    expect(page).toContain("₹99.50");
    expect(page).toContain("₹0.30");
  });
  it("offers the rest when more than five sizes are low", () => {
    const many = Array.from({ length: 9 }, (_, n) => ({ ...low, product_size_id: `${n}` }));
    const page = figures({ materials: many, low_materials: many.slice(0, 5), more_low: 4 });
    expect(page.match(/kam hai<\/small>/g)).toHaveLength(5);
    expect(page).toContain("Aur 4 size dekho");
    expect(figures({ materials: [low] })).not.toContain("size dekho");
  });
  it("says the days are days of work", () => {
    expect(figures({ materials: [low] })).toContain("Kitne din ka kaam");
  });
  it("marks low material in words, not only in red", () => {
    const enough = { ...low, product_size_id: "l", size_name: "L", pieces_left: 300, days_left: "6.0", low: false };
    const rows = figures({ materials: [low, enough] }).split("<tr").slice(-2);
    expect(rows[0]).toMatch(/Kurta, size M.*Kapda.*kam hai.*40.*2/);
    expect(rows[1]).toMatch(/size L.*300.*6/);
    expect(rows[1]).not.toContain("kam hai");
  });
  it("are left out or explained when empty", () => {
    expect(figures()).toContain("Is din ka koi kaam save nahi hai");
    expect(figures()).not.toContain("Maal kitna chalega");
  });
});

it("shortens numbers only where space is tight", () => {
  expect(["950", "1234.567", "9999", "12500", "99990", "125000", "12345678"].map(formatShort)).toEqual(["950", "1,235", "9,999", "12.5K", "1L", "1.3L", "1.2Cr"]);
  expect(formatWholeRupees("1234567.50")).toBe("₹12,34,568");
});
