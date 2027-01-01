import { afterEach, describe, expect, it } from "vitest";
import { setLanguage } from "./language";
import { recentMonths, slipLines, slipText, usualMonth, whatsAppLink, type Slip } from "./slip";

const slip: Slip = { worker_name: "Ram", phone: null, month: "2026-11", before: "200.00", earned: "300.00", paid: "450.50", balance: "49.50" };
afterEach(() => setLanguage("hinglish"));

describe("the monthly slip", () => {
  it("shows totals only, in Hinglish", () => {
    expect(slipText(slip, "2026-12-26")).toBe(
      "*Ram*, November 2026\nPehle ka baaki: ₹200.00\nIs mahine kamaya: ₹300.00\nIs mahine mila: ₹450.50\n*30 Nov 2026 tak baaki: ₹49.50*",
    );
  });
  it("shows the same in English", () => {
    setLanguage("en");
    expect(slipText(slip, "2026-12-26")).toBe(
      "*Ram*, November 2026\nLeft from before: ₹200.00\nEarned this month: ₹300.00\nPaid this month: ₹450.50\n*To pay up to 30 Nov 2026: ₹49.50*",
    );
  });
  it("leaves out an empty past, and says when money was paid ahead", () => {
    const labels = slipLines({ ...slip, before: "0.00", balance: "-150.50" }, "2026-12-26");
    expect(labels).toHaveLength(3);
    expect(labels[2]).toEqual(["30 Nov 2026 tak advance", "₹150.50"]);
    expect(slipLines({ ...slip, before: "-20.00" }, "2026-12-26")[0]).toEqual(["Pehle ka advance", "₹20.00"]);
  });
  it("runs only to today in a month that is not over", () => {
    expect(slipLines({ ...slip, month: "2026-12" }, "2026-12-26")[3][0]).toBe("26 Dec 2026 tak baaki");
  });
});

describe("the month", () => {
  it("offers the last six, across a new year", () => {
    expect(recentMonths("2026-02-28")).toEqual(["2026-02", "2026-01", "2025-12", "2025-11", "2025-10", "2025-09"]);
  });
  it("starts on last month while wages for it are being paid", () => {
    expect(usualMonth("2027-01-10")).toBe("2026-12");
    expect(usualMonth("2027-01-11")).toBe("2027-01");
  });
});

describe("the WhatsApp link", () => {
  it.each(["98765 43210", "+91 98765-43210", "09876543210", "919876543210"])("opens on the worker for %s", (phone) => {
    expect(whatsAppLink(phone, "a & b")).toBe("https://wa.me/919876543210?text=a%20%26%20b");
  });
  it.each([null, "", "12345", "98765 43210 / 91234 56789", "0221234567"])("asks whom to send to for %s", (phone) => {
    expect(whatsAppLink(phone, "hi")).toBe("https://wa.me/?text=hi");
  });
});

it("offers a year of months when asked", () => {
  const months = recentMonths("2027-01-02", 12);
  expect(months).toHaveLength(12);
  expect([months[0], months[11]]).toEqual(["2027-01", "2026-02"]);
  expect(recentMonths("2027-01-02")).toHaveLength(6);
});
