import type { User } from "./types";

export const TAB_IDS = ["work", "material", "production", "stock", "wages"] as const;
export const SECTIONS = ["workers", "materials", "products", "rates"] as const;

export type Page = (typeof TAB_IDS)[number] | "today" | "report" | "account" | "setup";
export type Section = (typeof SECTIONS)[number] | "corrections" | "import";

const PAGES: readonly Page[] = ["today", "report", ...TAB_IDS, "account", "setup"];
const PARTS: Partial<Record<Page, readonly Section[]>> = { setup: [...SECTIONS, "import"], stock: ["corrections"] };

/** Reads an address such as #/setup/workers. An unknown one gives no page. */
export function parsePage(hash: string): { page?: Page; section?: Section } {
  const [name, part] = hash.replace("#/", "").split("/");
  const page = PAGES.find((p) => p === name);
  if (!page) return {};
  const section = PARTS[page]?.find((s) => s === part);
  return section ? { page, section } : { page };
}

/** Who may see wages and record payments. The server checks this too. */
export const mayPay = (user: Pick<User, "role" | "can_pay">) => user.role === "OWNER" || user.can_pay;

/** The page to show: the one asked for, if this person may see it. */
export function allowedPage(page: Page | undefined, role: User["role"], pays = false): Page {
  if (role === "OWNER") return page ?? "today";
  if (page === "setup") return "account";
  if (page === "wages" && !pays) return "work";
  return page === undefined || page === "today" ? "work" : page;
}
