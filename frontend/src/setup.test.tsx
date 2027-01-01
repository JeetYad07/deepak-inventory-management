import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { MastersContext, type Masters } from "./hooks";
import { setLanguage } from "./language";
import { inUseOrTyped, labelSameNames, withLeavers } from "./lists";
import { allowedPage, parsePage } from "./pages";
import { Account } from "./screens/Account";
import { MaterialForm } from "./screens/setup/Materials";
import { recipeItems } from "./screens/setup/Products";
import { currentRate } from "./screens/setup/Rates";
import { SetupHome } from "./screens/setup/Setup";
import { SetupList } from "./screens/setup/SetupList";
import { WorkerForm } from "./screens/setup/Workers";
import type { SetupSummary, WorkRate } from "./types";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

describe("addresses", () => {
  it("open a tab, the account page or a setup section", () => {
    expect(parsePage("#/stock")).toEqual({ page: "stock" });
    expect(parsePage("#/account")).toEqual({ page: "account" });
    expect(parsePage("#/setup")).toEqual({ page: "setup" });
    expect(parsePage("#/setup/workers")).toEqual({ page: "setup", section: "workers" });
  });
  it("fall back when unknown", () => {
    expect(parsePage("#/setup/constructor")).toEqual({ page: "setup" });
    expect(parsePage("#/toString")).toEqual({});
    expect(parsePage("")).toEqual({});
  });
  it("keep supervisors out of the setup", () => {
    expect(allowedPage("setup", "SUPERVISOR")).toBe("account");
    expect(allowedPage("setup", "OWNER")).toBe("setup");
    expect(allowedPage("stock", "SUPERVISOR")).toBe("stock");
    expect(allowedPage("wages", "SUPERVISOR")).toBe("work");
    expect(allowedPage("wages", "SUPERVISOR", true)).toBe("wages");
    expect(allowedPage("wages", "OWNER")).toBe("wages");
  });
});

it("tells workers with the same name apart by their codes", () => {
  const worker = (id: string, name: string) => ({ id, name, worker_code: `W-${id}` });
  const names = labelSameNames([worker("001", "Ram"), worker("002", "Shyam"), worker("007", "ram")]).map((w) => w.name);
  expect(names).toEqual(["Ram (W-001)", "Shyam", "ram (W-007)"]);
});

it("still offers workers who left with material, once each", () => {
  const ram = { id: "1", name: "Ram" };
  const held = [
    { worker_id: "1", worker_name: "Ram", outstanding_quantity: "5" },
    { worker_id: "2", worker_name: "Mohan", outstanding_quantity: "3" },
    { worker_id: "2", worker_name: "Mohan", outstanding_quantity: "1" },
    { worker_id: "3", worker_name: "Done", outstanding_quantity: "0" },
  ];
  expect(withLeavers([ram], held, (name) => `${name} (gone)`)).toEqual([ram, { id: "2", name: "Mohan (gone)" }]);
});

describe("the way in", () => {
  const account = (role: "OWNER" | "SUPERVISOR") => {
    const user = { full_name: "Ram", username: "ram", email: null, can_pay: false, role };
    const masters: Masters = { user, products: [], components: [], workers: [], workTypes: [] };
    return html(<MastersContext.Provider value={masters}><Account onSignOut={nothing} /></MastersContext.Provider>);
  };
  it("is on the owner's account page only", () => {
    expect(account("OWNER")).toContain('href="#/setup"');
    expect(account("SUPERVISOR")).not.toContain('href="#/setup"');
  });
});

describe("the setup page", () => {
  const summary: SetupSummary = {
    workers: 12, materials: 8, products: 3, work_types: 5, sizes_without_materials: [], work_types_without_rate: [],
  };
  it("shows four sections with their counts, and the Excel import", () => {
    const home = html(<SetupHome summary={summary} />);
    expect(home.match(/href="#\/setup\/\w+"/g)).toEqual([
      'href="#/setup/workers"', 'href="#/setup/materials"', 'href="#/setup/products"', 'href="#/setup/rates"', 'href="#/setup/import"',
    ]);
    expect(home).toContain(">12<");
    expect(home).not.toContain("short");
  });
  it("tags missing materials as wrong and a missing rate as waiting", () => {
    const home = html(<SetupHome summary={{ ...summary, sizes_without_materials: ["a"], work_types_without_rate: ["b"] }} />);
    expect(home).toMatch(/class="tag bad">.*?1 size mein maal nahi likha</);
    expect(home).toMatch(/class="tag waiting">.*?rate nahi hai</);
  });
  it("points out only what is missing", () => {
    const home = html(<SetupHome summary={{ ...summary, sizes_without_materials: ["a", "b"] }} />);
    expect(home).toContain("2 size mein maal nahi likha");
    expect(home).not.toContain("rate nahi hai");
  });
});

describe("a setup list", () => {
  const list = (rows: { id: string; name: string; off?: boolean }[]) =>
    html(
      <SetupList rows={rows} addLabel="Naya jodo" empty="Khaali" isOff={(r) => !!r.off} addForm={() => null} editForm={() => null} />,
    );
  it("keeps switched-off rows in a closed group", () => {
    const [on, off] = list([{ id: "1", name: "Old", off: true }, { id: "2", name: "New" }]).split("<details");
    expect(on).toContain("New");
    expect(on).not.toContain("Old");
    expect(off).toContain("Old");
    expect(off).not.toMatch(/^[^>]*open/);
  });
  it("offers a search only when long", () => {
    const rows = (n: number) => Array.from({ length: n }, (_, i) => ({ id: String(i), name: `N${i}` }));
    expect(list(rows(8))).not.toContain('type="search"');
    expect(list(rows(9))).toContain('type="search"');
  });
  it("says when it is empty", () => expect(list([])).toContain("Khaali"));
});

it("asks for no code when adding a worker", () => {
  const form = html(<WorkerForm onSaved={nothing} />);
  expect(form.match(/<input/g)).toHaveLength(2);
  expect(form).toContain('type="tel"');
});

it("lets a unit be chosen only when the material is new", () => {
  expect(html(<MaterialForm onSaved={nothing} />).match(/<option/g)!.length).toBeGreaterThanOrEqual(5);
  const edit = html(<MaterialForm item={{ id: "1", name: "Cloth", default_unit: "KG", is_active: true }} onSaved={nothing} />);
  expect(edit).not.toContain("<select");
  expect(edit).toContain("kg");
});

describe("materials for one piece", () => {
  const cloth = { id: "c", name: "Cloth", default_unit: "KG", is_active: true };
  const old = { id: "o", name: "Old", default_unit: "PCS", is_active: false };
  const unused = { ...old, id: "u" };
  it("offers materials in use, plus switched-off ones already in the recipe", () => {
    expect(inUseOrTyped([cloth, old, unused], { o: "1" }).map((c) => c.id)).toEqual(["c", "o"]);
    // Emptied while editing: the line must not vanish under the finger
    expect(inUseOrTyped([cloth, old, unused], { o: "" }).map((c) => c.id)).toEqual(["c", "o"]);
  });
  it("skips empty and zero lines, and may be empty", () => {
    expect(recipeItems({ c: " 0.25 ", o: "", u: "0" })).toEqual([{ component_id: "c", quantity_per_piece: "0.25" }]);
    expect(recipeItems({})).toEqual([]);
  });
  it("refuses what is not a number", () => expect(() => recipeItems({ c: "abc" })).toThrow("abc"));
});

describe("the rate used today", () => {
  const rate = (id: string, from: string, more: Partial<WorkRate> = {}): WorkRate => ({
    id, work_type_id: "k", product_id: null, product_size_id: null, rate: "2", effective_from: from,
    is_active: true, created_at: "2026-01-01T10:00:00", ...more,
  });
  const normal = { product_id: null, product_size_id: null };
  const used = (...rates: WorkRate[]) => currentRate(rates, normal, "2026-12-25")?.id;
  it("is the latest one that has started", () => {
    expect(used(rate("old", "2026-01-01"), rate("now", "2026-12-25"), rate("coming", "2026-12-26"))).toBe("now");
  });
  it("is the one saved last when two start together", () => {
    const later = rate("fixed", "2026-12-01", { created_at: "2026-12-01T10:05:00" });
    expect(used(later, rate("typo", "2026-12-01"))).toBe("fixed");
  });
  it("ignores switched-off rates and other products", () => {
    expect(used(rate("off", "2026-01-01", { is_active: false }), rate("own", "2026-01-01", { product_id: "p" }))).toBeUndefined();
  });
});
