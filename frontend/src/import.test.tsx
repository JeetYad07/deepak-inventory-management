import { renderToStaticMarkup as html } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isSaving, upload } from "./api";
import { setLanguage } from "./language";
import { allowedPage, parsePage } from "./pages";
import { canSave, ImportPreview } from "./screens/setup/Import";
import { SetupHome } from "./screens/setup/Setup";
import type { ImportResult } from "./types";

beforeEach(() => setLanguage("hinglish"));
afterEach(() => vi.unstubAllGlobals());

const good: ImportResult = { workers: 2, materials: 1, products: 1, sizes: 3, skipped: [], mistakes: [], saved: false };
const nothingNew = { ...good, workers: 0, materials: 0, products: 0, sizes: 0 };
const skipped = [{ sheet: "Workers", row: 2, message: "Already in the app." }];
const mistakes = [{ sheet: "Workers", row: 4, message: "Name is missing." }];
const preview = (more: Partial<ImportResult>) => html(<ImportPreview result={{ ...good, ...more }} />);

describe("the import page", () => {
  it("has its own address, for the owner only", () => {
    expect(parsePage("#/setup/import")).toEqual({ page: "setup", section: "import" });
    expect(allowedPage("setup", "SUPERVISOR")).toBe("account");
  });
  it("is linked from the factory setup", () => {
    const summary = { workers: 0, materials: 0, products: 0, work_types: 0, sizes_without_materials: [], work_types_without_rate: [] };
    expect(html(<SetupHome summary={summary as Parameters<typeof SetupHome>[0]["summary"]} />)).toContain('href="#/setup/import"');
  });
});

describe("what a file would add", () => {
  it("counts what is new", () => {
    expect(preview({})).toMatch(/Karigar.*2.*Maal.*1.*Product.*1.*Size.*3/);
  });
  it("says where a mistake is, in the person's language", () => {
    const page = preview({ mistakes });
    expect(page).toContain("Workers, line 4");
    expect(page).toContain("Naam nahi likha.");
  });
  it("lists what is left out", () => {
    expect(preview({ skipped })).toContain("Workers, line 2");
  });
  it("says when there is nothing new", () => {
    expect(html(<ImportPreview result={{ ...nothingNew, skipped }} />)).toContain("File mein kuch naya nahi hai.");
    expect(preview({})).not.toContain("File mein kuch naya nahi hai.");
  });
  it("can be saved only without mistakes and with something new", () => {
    expect(canSave(good)).toBe(true);
    expect(canSave({ ...good, mistakes })).toBe(false);
    expect(canSave(nothingNew)).toBe(false);
    expect(canSave({ ...nothingNew, sizes: 1 })).toBe(true);
  });
});

it("uploads the file itself, and counts as saving until it ends", async () => {
  vi.stubGlobal("localStorage", { getItem: () => "token" });
  let sent: RequestInit = {};
  vi.stubGlobal("fetch", async (_: string, init: RequestInit) => {
    sent = init;
    expect(isSaving()).toBe(true);
    return new Response(JSON.stringify(good));
  });
  const file = new File(["x"], "factory.xlsx");
  expect(await upload("/setup/import", file)).toEqual(good);
  expect(isSaving()).toBe(false);
  expect(((sent.body as FormData).get("file") as File).name).toBe("factory.xlsx");
  // The browser adds the type itself, with the boundary between the parts
  expect(sent.headers).toEqual({ Authorization: "Bearer token" });
});
