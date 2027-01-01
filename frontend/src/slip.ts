import { formatDate, formatRupees, localDate } from "./helpers";
import { text } from "./language";

/** One month of a worker's wages, in totals. A balance below zero is an advance. */
export type Slip = { worker_name: string; phone: string | null; month: string; before: string; earned: string; paid: string; balance: string };

// Wages for a month are paid in the first days of the next one
const PAYING_UNTIL = 10;

const parts = (iso: string) => iso.split("-").map(Number);

export function recentMonths(today: string, count = 6): string[] {
  const [year, month] = parts(today);
  return Array.from({ length: count }, (_, back) => localDate(new Date(year, month - 1 - back, 1)).slice(0, 7));
}

export const usualMonth = (today: string) => recentMonths(today)[parts(today)[2] <= PAYING_UNTIL ? 1 : 0];

export function monthName(iso: string): string {
  const [year, month] = parts(iso);
  return new Date(year, month - 1, 1).toLocaleDateString("en-IN", { month: "long", year: "numeric" });
}

export const isEmpty = (slip: Slip) => [slip.before, slip.earned, slip.paid].every((amount) => Number(amount) === 0);

/** Each line's words and amount. The last one is what is left. */
export function slipLines(slip: Slip, today: string): [string, string][] {
  const t = text().slip;
  const [year, month] = parts(slip.month);
  const monthEnd = localDate(new Date(year, month, 0));
  const until = formatDate(monthEnd < today ? monthEnd : today);
  const before = Number(slip.before);
  const balance = Number(slip.balance);
  const lines: [string, string][] = [
    [t.earned, formatRupees(slip.earned)],
    [t.paid, formatRupees(slip.paid)],
    [balance < 0 ? t.advance(until) : t.toPay(until), formatRupees(Math.abs(balance))],
  ];
  if (before !== 0) lines.unshift([before < 0 ? t.beforeAdvance : t.before, formatRupees(Math.abs(before))]);
  return lines;
}

/** WhatsApp shows words between stars in bold. */
export function slipText(slip: Slip, today: string): string {
  const lines = slipLines(slip, today).map(([label, amount]) => `${label}: ${amount}`);
  const last = lines.pop();
  return [`*${slip.worker_name}*, ${monthName(slip.month)}`, ...lines, `*${last}*`].join("\n");
}

/** Opens on the worker if the number is an Indian mobile. Otherwise WhatsApp asks whom to send to. */
export function whatsAppLink(phone: string | null, message: string): string {
  const mobile = (phone ?? "").replace(/[\s()+-]/g, "").match(/^(?:91|0)?([6-9]\d{9})$/)?.[1];
  return `https://wa.me/${mobile ? `91${mobile}` : ""}?text=${encodeURIComponent(message)}`;
}
