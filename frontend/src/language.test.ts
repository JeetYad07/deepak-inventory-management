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
  it("explains factory setup problems", () => {
    const say = (message: string) => translateServerError(message, "hinglish");
    expect(say("This name is already used.")).toBe("Yeh naam pehle se hai. Doosra naam likho.");
    expect(say("A material's unit cannot be changed. Switch it off and add a new one.")).toBe(
      "Maal ka naap badal nahi sakta. Isse band karo aur naya jodo.",
    );
    expect(say("name: String should have at least 1 character")).toBe("Naam likho.");
  });
  it("covers a database failure", () => {
    expect(translateServerError("A database error occurred while processing the request.", "hinglish")).toBe("Kaam nahi hua. Thodi der baad phir se karo.");
  });
  it("explains password problems", () => {
    const say = (m: string) => translateServerError(m, "hinglish");
    expect(say("Too many wrong passwords. Try again in 12 minutes.")).toBe("Password bahut baar galat dala. 12 minute baad phir se karo.");
    expect(say("Current password is wrong.")).toBe("Purana password galat hai.");
    expect(say("The new password must be different from the current one.")).toBe("Naya password purane se alag rakho.");
    expect(say("A PIN needs exactly 6 digits.")).toBe("PIN poore 6 number ka rakho.");
    expect(say("This PIN is too easy to guess. Choose another.")).toBe("Yeh PIN bahut aasan hai. Doosra rakho.");
    expect(say("Use a 6-digit PIN, or a password of at least 8 characters.")).toBe("6 number ka PIN rakho, ya kam se kam 8 akshar ka password.");
    expect(say("An owner's password needs at least 8 characters and cannot be only digits.")).toBe("Malik ka password kam se kam 8 akshar ka rakho. Sirf number nahi chalega.");
    expect(say("username: Value error, A login name needs 2 to 30 letters or digits, without spaces.")).toBe("Login naam mein sirf English akshar ya number likho, bina space ke. Kam se kam 2.");
    expect(say("This login name is already taken.")).toBe("Yeh login naam kisi aur ka hai. Doosra rakho.");
    expect(say("Password cannot be longer than 72 bytes.")).toBe("Password bahut lamba hai.");
    expect(say("This password is a published example. Choose another.")).toBe("Yeh password sabko pata hai. Doosra rakho.");
  });
  it("explains a wrong choice of days", () => {
    const say = (m: string) => translateServerError(m, "hinglish");
    expect(say("The last day is before the first day.")).toBe("Aakhri din pehle din se pehle hai. Dobara chuno.");
    expect(say("Choose 366 days or fewer.")).toBe("366 din ya usse kam chuno.");
  });
  it("explains mistakes in an Excel file", () => {
    const say = (m: string) => translateServerError(m, "hinglish");
    expect(say("This file cannot be read. Save it as .xlsx and try again.")).toBe("Yeh file khul nahi rahi. .xlsx mein save karke phir se karo.");
    expect(say("This is not the app's Excel template. Download it and fill that in.")).toBe("Yeh app wali Excel file nahi hai. Khaali file download karke usi mein bharo.");
    expect(say("The file is too large. Use 2 MB or less.")).toBe("File bahut badi hai. 2 MB tak ki file do.");
    expect(say("Too many rows. Use 1000 or fewer in each sheet.")).toBe("Ek sheet mein 1000 line tak hi bharo.");
    expect(say("Name is missing.")).toBe("Naam nahi likha.");
    expect(say("Size is missing.")).toBe("Size nahi likha.");
    expect(say("Repeated in this file.")).toBe("Yeh file mein do baar hai.");
    expect(say("Date is not clear. Write it like 31/12/2026.")).toBe("Date samajh nahi aayi. Aise likho: 31/12/2026.");
    expect(say("Unit must be one of PCS, KG, GRAM, METER, LITRE.")).toBe("Naap inme se likho: PCS, KG, GRAM, METER, LITRE.");
    expect(say("Piece weight must be a number above 0.")).toBe("Ek piece ka wazan 0 se zyada number mein likho.");
    expect(say("This text is too long.")).toBe("Yeh bahut lamba likha hai. Chhota karo.");
    expect(say("This material is already saved with the unit KG.")).toBe("Yeh maal pehle se KG mein save hai.");
    expect(say("Excel changed this to a date. Make the cell text and type it again.")).toBe("Excel ne isse date bana diya. Cell ko Text karke dobara likho.");
    expect(say("A worker with this name is already in the app. Write the same phone number in both places.")).toBe("Is naam ka karigar pehle se app mein hai. Dono jagah ek hi phone number likho.");
    expect(say("Already in the app.")).toBe("Pehle se app mein hai.");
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
