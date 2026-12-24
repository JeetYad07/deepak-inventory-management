import type { User } from "./types";

export const TAB_IDS = ["work", "material", "production", "stock", "wages"] as const;
export const SECTIONS = ["workers", "materials", "products", "rates"] as const;

export type Page = (typeof TAB_IDS)[number] | "account" | "setup";
export type Section = (typeof SECTIONS)[number];

const PAGES: readonly Page[] = [...TAB_IDS, "account", "setup"];

/** Reads an address such as #/setup/workers. */
export function parsePage(hash: string): { page: Page; section?: Section } {
  const [name, part] = hash.replace("#/", "").split("/");
  const page = PAGES.find((p) => p === name) ?? "work";
  const section = page === "setup" ? SECTIONS.find((s) => s === part) : undefined;
  return section ? { page, section } : { page };
}

export const allowedPage = (page: Page, role: User["role"]): Page =>
  page === "setup" && role !== "OWNER" ? "account" : page;
