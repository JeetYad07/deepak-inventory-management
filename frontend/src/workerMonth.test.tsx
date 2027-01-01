import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, expect, it } from "vitest";
import { setLanguage } from "./language";
import { WorkerMonthForm } from "./screens/Report";
import { WorkDownload } from "./screens/Wages";
import type { Slip } from "./slip";

const slip: Slip = { worker_name: "Ramesh", phone: null, month: "2026-11", before: "0", earned: "340.00", paid: "0", balance: "340.00" };
beforeEach(() => setLanguage("hinglish"));

it("offers a worker's month as Excel", () => {
  expect(html(<WorkDownload workerId="r" slip={slip} />)).toContain("Kaam ki Excel download karo");
  setLanguage("en");
  expect(html(<WorkDownload workerId="r" slip={slip} />)).toContain("Download work as Excel");
});
it("is not there for a month without work", () => {
  expect(html(<WorkDownload workerId="r" slip={{ ...slip, earned: "0.00", paid: "50.00" }} />)).toBe("");
});
it("is on the daily report too, where every supervisor can choose a worker and month", () => {
  const workers = [
    { id: "r", name: "Ramesh", worker_code: "W-1", phone: null, status: "ACTIVE" as const },
    { id: "s", name: "Suresh", worker_code: "W-2", phone: null, status: "INACTIVE" as const },
  ];
  const page = html(<WorkerMonthForm workers={workers} today="2027-01-02" />);
  expect(page).toContain("Ramesh");
  // Someone who left in the middle of a month still worked in it
  expect(page).toMatch(/Suresh[^<]+</);
  expect(page).toContain("December 2026");
  expect(page).not.toContain("₹");
});
