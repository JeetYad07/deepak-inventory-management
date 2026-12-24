import { text as texts } from "./language";
import type { HeldItem } from "./types";

/** Rows with a quantity above zero, exactly as typed. There may be none. */
export function typedRows(values: Record<string, string>): [string, string][] {
  const rows: [string, string][] = [];
  for (const [id, raw] of Object.entries(values)) {
    const text = raw.trim();
    if (!text) continue;
    if (!/^\d*\.?\d+$/.test(text)) throw new Error(texts().notANumber(text));
    if (Number(text) > 0) rows.push([id, text]);
  }
  return rows;
}

/** Like typedRows, but at least one is needed. */
export function filledRows(values: Record<string, string>): [string, string][] {
  const rows = typedRows(values);
  if (rows.length === 0) throw new Error(texts().enterQuantity);
  return rows;
}

export function errorText(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0] as { loc?: (string | number)[]; msg: string };
    const field = loc?.at(-1);
    return field === undefined ? msg : `${field}: ${msg}`;
  }
  // The proxy answers with these when nothing is listening behind it
  if ([502, 503, 504].includes(status)) return texts().serverDown;
  return texts().serverFailed(status);
}

export function localDate(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function moveDay(iso: string, days: number): string {
  const [year, month, day] = iso.split("-").map(Number);
  return localDate(new Date(year, month - 1, day + days));
}

export function formatNumber(value: string | number): string {
  return Number(value).toLocaleString("en-IN", { maximumFractionDigits: 3 });
}

export function formatRupees(value: string | number): string {
  return Number(value).toLocaleString("en-IN", { style: "currency", currency: "INR" });
}

/** Paise only when there are any. For amounts someone may pay from. */
export function formatBalance(value: number): string {
  return Number.isInteger(value) ? formatWholeRupees(value) : formatRupees(value);
}

export function formatWholeRupees(value: string | number): string {
  return Number(value).toLocaleString("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
}

/** For chart labels: 12.5K, 1.3L. Below 10,000 the number is shown in full. */
export function formatShort(value: string | number): string {
  const number = Number(value);
  if (number < 10_000) return formatNumber(Math.round(number));
  const tenths = (unit: number) => Math.round((number / unit) * 10) / 10;
  if (tenths(1e3) < 100) return `${tenths(1e3)}K`;
  if (tenths(1e5) < 100) return `${tenths(1e5)}L`;
  return `${tenths(1e7)}Cr`;
}

export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function weekday(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", { weekday: "short" });
}

/** Pieces neither accepted nor rejected yet. Rework counts as still open. */
export function piecesToCheck(
  produced: string,
  checks: { accepted_quantity: string; rejected_quantity: string }[],
): number {
  const settled = checks.reduce((sum, c) => sum + Number(c.accepted_quantity) + Number(c.rejected_quantity), 0);
  return round3(Number(produced) - settled);
}

export function round3(value: number): number {
  return Math.round(value * 1000) / 1000;
}

/** Like Map.groupBy, which older phones do not have. */
export function groupBy<T>(rows: T[], key: (row: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const row of rows) {
    const group = groups.get(key(row));
    if (group) group.push(row);
    else groups.set(key(row), [row]);
  }
  return [...groups];
}

type Held = Pick<HeldItem, "material_issue_item_id" | "outstanding">;

const typedNumber = (values: Record<string, string>, item: Held, type: string) =>
  Number(values[`${item.material_issue_item_id}|${type}`]) || 0;

/** Fills Used with whatever is left after the returned and scrap amounts already typed. */
export function allUsed(items: Held[], typed: Record<string, string>): Record<string, string> {
  const filled = Object.fromEntries(Object.entries(typed).filter(([key]) => !key.endsWith("|CONSUMPTION")));
  for (const item of items) {
    const left = round3(Number(item.outstanding) - typedNumber(typed, item, "RETURN") - typedNumber(typed, item, "SCRAP"));
    if (left > 0) filled[`${item.material_issue_item_id}|CONSUMPTION`] = String(left);
  }
  return filled;
}

/** Refuses more than the worker holds, naming the component. */
export function checkHeld(items: (Held & Pick<HeldItem, "component_name">)[], typed: Record<string, string>) {
  for (const item of items) {
    const total = round3(["CONSUMPTION", "RETURN", "SCRAP"].reduce((sum, type) => sum + typedNumber(typed, item, type), 0));
    if (total > Number(item.outstanding))
      throw new Error(texts().material.tooMuch(item.component_name, formatNumber(total), formatNumber(item.outstanding)));
  }
}
