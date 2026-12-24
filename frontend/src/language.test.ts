import { beforeEach, describe, expect, it, vi } from "vitest";
import { getLanguage, setLanguage, text } from "./language";
import { RULES, translateServerError } from "./serverErrors";

const serverCode = Object.values(
  import.meta.glob<string>("../../app/**/*.py", { query: "?raw", import: "default", eager: true }),
).join("\n");

describe("language", () => {
  beforeEach(() => setLanguage("hinglish"));

  it("starts in Hinglish when nothing, or something unknown, is stored", async () => {
    for (const stored of [null, "fr"]) {
      vi.resetModules();
      vi.stubGlobal("localStorage", { getItem: () => stored, setItem: () => {} });
      expect((await import("./language")).getLanguage()).toBe("hinglish");
    }
    vi.unstubAllGlobals();
  });
  it("remembers the choice on the phone", async () => {
    const kept: Record<string, string> = {};
    vi.stubGlobal("localStorage", {
      getItem: (key: string) => kept[key] ?? null,
      setItem: (key: string, value: string) => void (kept[key] = value),
    });
    setLanguage("en");
    vi.resetModules();
    expect((await import("./language")).getLanguage()).toBe("en");
    vi.unstubAllGlobals();
  });
  it("still switches when the phone refuses to store anything", () => {
    const refuse = () => {
      throw new Error("blocked");
    };
    vi.stubGlobal("localStorage", { getItem: refuse, setItem: refuse });
    setLanguage("en");
    expect(getLanguage()).toBe("en");
    vi.unstubAllGlobals();
  });
  it("gives the texts of the chosen language", () => {
    setLanguage("en");
    expect(text().tabs.work).toBe("Work");
    setLanguage("hinglish");
    expect(text().tabs.work).toBe("Kaam");
  });
});

describe("server errors", () => {
  const stock = "Insufficient warehouse stock for component 'Cap'. Available: 5.000, Requested: 40";

  it("keeps the details when translating", () => {
    expect(translateServerError(stock, "hinglish")).toBe("Stock mein Cap kam hai. Stock mein 5 hai, aapne 40 maanga.");
    expect(
      translateServerError(
        "Quality quantities total (110.000, including 60.000 accepted or rejected in earlier checks) exceeds total produced quantity (100.000).",
        "hinglish",
      ),
    ).toBe("Zyada pieces likhe hain. Total 110 ho raha hai, lekin bane sirf 100 the.");
  });
  it("says which day has no rate", () => {
    expect(translateServerError("No active work rate for operation 'Fitting' in effect on 2026-12-24.", "hinglish")).toBe(
      "24 Dec 2026 ke liye Fitting ka rate set nahi hai. Malik se bolo.",
    );
  });
  it("covers a refused email and a database failure", () => {
    expect(translateServerError("email: value is not a valid email address: The part after the @-sign is not valid.", "hinglish")).toBe("Email sahi nahi hai.");
    expect(translateServerError("A database error occurred while processing the request.", "hinglish")).toBe("Kaam nahi hua. Thodi der baad phir se karo.");
  });
  it("leaves English alone", () => {
    expect(translateServerError(stock, "en")).toBe(stock);
  });
  it("shows an unknown error as it came", () => {
    expect(translateServerError("Something new.", "hinglish")).toBe("Something new.");
  });
  it.each(RULES.filter((r) => r.source))("still matches the server's wording: $source", ({ source }) => {
    expect(serverCode).toContain(source);
  });
});
