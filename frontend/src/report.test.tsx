import { renderToStaticMarkup as html } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { download, setSignedOutHandler } from "./api";
import { Shell } from "./App";
import { setLanguage } from "./language";
import { allowedPage, parsePage } from "./pages";
import { WorkerCard } from "./screens/Report";
import type { WorkerReport } from "./types";

beforeEach(() => setLanguage("hinglish"));
afterEach(() => vi.unstubAllGlobals());

const pen = { product_name: "Pen", size_name: "10ml", unit: "PCS" };
const ramesh: WorkerReport = {
  worker_id: "r", worker_code: "W-1", worker_name: "Ramesh",
  given: [{ ...pen, component_name: "Body", quantity: "500.000" }],
  moved: [],
  work: [
    { ...pen, work_type_name: "Fitting", quantity: "450.000", amount: "900.00" },
    { ...pen, work_type_name: "Packing", quantity: "200.000", amount: "200.00" },
  ],
  held_now: [{ ...pen, component_name: "Body", quantity: "475.000" }],
  work_amount: "1100.00",
};
const card = (more: Partial<WorkerReport> = {}) => html(<WorkerCard worker={{ ...ramesh, ...more }} />);

describe("the daily report", () => {
  it("has its own address, for everyone", () => {
    expect(parsePage("#/report")).toEqual({ page: "report" });
    expect(allowedPage("report", "SUPERVISOR")).toBe("report");
    expect(allowedPage("report", "OWNER")).toBe("report");
  });
  it("leaves the menu at five tabs", () => {
    const shell = html(<Shell page="report" userName="D" isOwner mayPay>page</Shell>);
    expect(shell.match(/<nav.*<\/nav>/)![0].match(/<a /g)).toHaveLength(5);
  });
});

describe("a worker's card", () => {
  it("keeps types of work apart", () => {
    expect(card()).toContain("450");
    expect(card()).toContain("200");
    expect(card()).not.toContain("650");
  });
  it("shows the code beside the name", () => {
    expect(card()).toMatch(/Ramesh.*W-1/);
  });
  it("shows rupees only when the server sent them", () => {
    expect(card()).toContain("₹1,100");
    const work = ramesh.work.map((w) => ({ ...w, amount: null }));
    expect(card({ work, work_amount: null })).not.toContain("₹");
  });
  it("has no rupees for someone who only got material", () => {
    expect(card({ work: [], work_amount: "0.00" })).not.toContain("₹");
  });
  it("leaves empty parts out", () => {
    expect(card()).not.toContain("Wapas");
    expect(card({ moved: [{ ...pen, component_name: "Body", quantity: "20.000", movement_type: "RETURN" }] })).toContain("Wapas");
    expect(card({ held_now: [] })).not.toContain("Abhi karigar ke paas");
  });
  it("says that what the worker holds is as of now", () => {
    expect(card()).toContain("Abhi karigar ke paas");
    setLanguage("en");
    expect(card()).toContain("With the worker now");
  });
});

describe("a download that fails", () => {
  const answer = (status: number, detail: string) => {
    const kept: Record<string, string> = { "factory-register-token": "old" };
    vi.stubGlobal("localStorage", {
      getItem: (key: string) => kept[key] ?? null,
      removeItem: (key: string) => void delete kept[key],
    });
    vi.stubGlobal("fetch", async () => new Response(JSON.stringify({ detail }), { status }));
    return kept;
  };
  it("signs out when the login has ended", async () => {
    const kept = answer(401, "Could not validate credentials");
    const signedOut = vi.fn();
    setSignedOutHandler(signedOut);
    await expect(download("/x", "x.xlsx")).rejects.toThrow("Phir se login karo.");
    expect(signedOut).toHaveBeenCalledOnce();
    expect(kept).toEqual({});
  });
  it("says why", async () => {
    answer(422, "Choose 366 days or fewer.");
    await expect(download("/x", "x.xlsx")).rejects.toThrow("366 din ya usse kam chuno.");
  });
});
