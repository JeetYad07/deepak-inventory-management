import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { hinglish as t } from "./texts";
import { Balance, PaymentLine } from "./screens/Wages";
import type { Payment } from "./types";

const payment: Payment = {
  id: "1",
  payment_number: "PAY-2026-0001",
  paid_by_name: "Sham",
  payment_date: "2026-03-10",
  amount: "5000.00",
  payment_mode: "CASH",
  cancelled_at: null,
  cancelled_by_name: null,
  cancel_reason: null,
};
const cancelled = { ...payment, cancelled_at: "2026-03-11T05:00:00Z", cancelled_by_name: "Malik", cancel_reason: "500 diya tha" };
const html = (p: Payment, isOwner: boolean) =>
  renderToStaticMarkup(<PaymentLine payment={p} isOwner={isOwner} onCancelled={() => {}} />);

describe("a payment in the list", () => {
  it("can be cancelled by the owner only", () => {
    expect(html(payment, true)).toContain(t.wages.wrong);
    expect(html(payment, false)).not.toContain(t.wages.wrong);
  });
  it("stays when cancelled, crossed out, with who and why", () => {
    const page = html(cancelled, true);
    expect(page).toContain("<s>₹5,000.00</s>");
    expect(page).toContain(t.wages.cancelled("Malik", "500 diya tha"));
    expect(page).toContain("Sham ne likha");
  });
  it("cannot be cancelled again", () => {
    expect(html(cancelled, true)).not.toContain("<button");
  });
});

it("colours only money still to pay", () => {
  const balance = (amount: number) => renderToStaticMarkup(<Balance amount={amount} />);
  expect(balance(500)).toContain('class="figure owed"');
  expect(balance(0)).toContain('class="figure"');
  expect(balance(-500)).toContain('class="figure"');
  expect(balance(-500)).toContain(t.wages.advance);
});
