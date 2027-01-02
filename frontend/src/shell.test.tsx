import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Shell } from "./App";
import { setLanguage } from "./language";
import { MastersContext, type Masters } from "./hooks";
import { Account } from "./screens/Account";
import { Login } from "./screens/Login";
import { Material } from "./screens/Material";
import { Batch, MaterialResult, Production } from "./screens/Production";
import { SizeStock, Stock } from "./screens/Stock";
import { Wages } from "./screens/Wages";
import { Work } from "./screens/Work";
import { en, hinglish } from "./texts";
import { LanguageSwitch, PasswordField, SavedPanel } from "./ui";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

describe("the frame around every screen", () => {
  const shell = (mayPay = true) => html(<Shell page="work" userName="Ram" mayPay={mayPay}>page</Shell>);

  it("has an icon and a word on each of the five tabs", () => {
    const links = shell().match(/<nav.*<\/nav>/)![0].match(/<a .*?<\/a>/g)!;
    expect(links).toHaveLength(5);
    ["Kaam", "Maal", "Production", "Stock", "Paisa"].forEach((word, i) => {
      expect(links[i]).toMatch(/<svg [^>]*aria-hidden="true"/);
      expect(links[i]).toContain(word);
    });
  });
  it("leaves out Paisa for those who may not pay", () => {
    const nav = shell(false).match(/<nav.*<\/nav>/)![0];
    expect(nav.match(/<a /g)).toHaveLength(4);
    expect(nav).not.toContain("#/wages");
  });
  it("marks the open tab", () => {
    expect(shell().match(/aria-current="page"/g)).toHaveLength(1);
  });
  it("follows the language", () => {
    setLanguage("en");
    expect(shell()).toContain("Wages");
    expect(shell()).toContain('aria-label="Account"');
  });
});

describe("signing in", () => {
  it("is in the chosen language and offers the other one", () => {
    const login = () => html(<Login onSignedIn={nothing} />);
    expect(login()).toContain("Login karo");
    expect(login()).toContain("English");
    setLanguage("en");
    expect(login()).toContain("Sign in");
    expect(login()).toContain("Hinglish");
  });
});

describe("the keyboard for signing in", () => {
  const login = () => html(<Login onSignedIn={nothing} />);
  it("is the number keypad, with a way to get letters", () => {
    expect(login()).toMatch(/type="password"[^>]*inputMode="numeric"/i);
    expect(login()).toContain("ABC keyboard");
  });
  it("is the one used last time", () => {
    vi.stubGlobal("localStorage", { getItem: (key: string) => (key.endsWith("keyboard") ? "letters" : null) });
    expect(login()).not.toMatch(/inputMode="numeric"/i);
    expect(login()).toContain("123 keyboard");
    vi.unstubAllGlobals();
  });
  it("accepts a short name, without capitals", () => {
    expect(login()).toMatch(/<input type="text"[^>]*autoCapitalize="none"/i);
  });
});

it("names the language it switches to", () => {
  expect(html(<LanguageSwitch />)).toContain(">English<");
  setLanguage("en");
  expect(html(<LanguageSwitch />)).toContain(">Hinglish<");
});

describe("the saved message", () => {
  it("shows a tick and the text", () => {
    const panel = html(<SavedPanel message="Kaam save ho gaya." onClose={nothing} />);
    expect(panel).toContain('role="status"');
    expect(panel).toContain("<svg");
    expect(panel).toContain("Kaam save ho gaya.");
  });
  it("is empty when there is nothing to say", () => {
    expect(html(<SavedPanel message={null} onClose={nothing} />)).not.toContain("<svg");
  });
});

describe("the material check answer", () => {
  const item = {
    component_id: "1", component_name: "Cap", unit: "PCS",
    required: "50", in_warehouse: "20", with_workers: "0", shortage: "30",
  };
  it("is a warning, never a tick, when material is short", () => {
    const answer = html(<MaterialResult result={{ can_produce: false, items: [item] }} pieces="50" />);
    expect(answer).toContain("notice error");
    expect(answer).toContain("50 pieces ke liye maal kam hai");
    expect(answer).toContain("30 kam");
    expect(answer).not.toContain("<svg");
  });
  it("is good news when there is enough", () => {
    const answer = html(<MaterialResult result={{ can_produce: true, items: [{ ...item, shortage: "0" }] }} pieces="10" />);
    expect(answer).toContain("notice ok");
    expect(answer).toContain("Poora hai");
  });
});

describe("the colours that carry a meaning", () => {
  const batch = (accepted: string, rejected: string) =>
    html(
      <Batch
        batch={{
          id: "1", batch_number: "PRD-1", product_id: "1", product_size_id: "1", product_name: "A", size_name: "6",
          production_date: "2026-03-10", total_produced_quantity: "100",
          quality_records: [{ id: "1", accepted_quantity: accepted, rejected_quantity: rejected }],
        }}
        onChanged={nothing}
      />,
    );
  it("mark passed, failed and waiting pieces of a batch", () => {
    expect(batch("80", "5")).toMatch(/class="good"><dt>Pass<\/dt><dd>80</);
    expect(batch("80", "5")).toMatch(/class="bad"><dt>Fail<\/dt><dd>5</);
    expect(batch("80", "5")).toMatch(/class="waiting"><dt>Check baaki<\/dt><dd>15</);
  });
  it("leave a count of nothing plain", () => {
    expect(batch("0", "0")).not.toMatch(/class="(good|bad)"/);
    expect(batch("100", "0")).not.toMatch(/class="(waiting|bad)"/);
  });
  it("mark material that has run out", () => {
    const item = { id: "1", product_id: "1", product_size_id: "1", component_id: "1", product_name: "A", size_name: "6", component_name: "Cap", unit: "PCS" };
    expect(html(<SizeStock items={[{ ...item, quantity: "0.000" }]} />)).toContain('class="figure short"');
    expect(html(<SizeStock items={[{ ...item, quantity: "5" }]} />)).not.toContain("short");
  });
});

describe("what each tab is for", () => {
  const user = { full_name: "Ram", username: "ram", email: null, role: "OWNER" as const, can_pay: false };
  const masters: Masters = { user, products: [], components: [], workers: [], workTypes: [] };
  it.each([
    [<Work />, "work"], [<Material />, "material"], [<Production />, "production"], [<Stock />, "stock"], [<Wages />, "wages"],
  ] as const)("is said under the title, in both languages: %#", (screen, tab) => {
    const page = () => html(<MastersContext.Provider value={masters}>{screen}</MastersContext.Provider>);
    expect(page()).toContain(`<h1>${hinglish[tab].title}</h1>`);
    expect(page()).toContain(`</div><p class="hint">${hinglish[tab].about}</p>`);
    setLanguage("en");
    expect(page()).toContain(`<h1>${en[tab].title}</h1>`);
    expect(page()).toContain(`</div><p class="hint">${en[tab].about}</p>`);
    expect(en[tab].about).not.toBe(hinglish[tab].about);
  });
});

describe("the account page", () => {
  const page = (role: "OWNER" | "SUPERVISOR") => {
    const masters: Masters = {
      user: { full_name: "Ram Kumar", username: "ram", email: null, role, can_pay: false }, products: [], components: [], workers: [], workTypes: [],
    };
    return html(<MastersContext.Provider value={masters}><Account onSignOut={nothing} /></MastersContext.Provider>);
  };
  it("lets everyone change their password and sign out", () => {
    expect(page("SUPERVISOR")).toContain("Password badlo");
    expect(page("SUPERVISOR")).toContain("Bahar");
  });
  it("lets only owners manage logins", () => {
    for (const heading of ["Supervisor ka login", "Mera login naam"]) {
      expect(page("OWNER")).toContain(heading);
      expect(page("SUPERVISOR")).not.toContain(heading);
    }
  });
  it.each(["OWNER", "SUPERVISOR"] as const)("lets the %s watch the video and keep it", (role) => {
    // Fetched only on play, so opening the page costs no mobile data
    expect(page(role)).toMatch(/<video controls="" playsInline="" preload="none"[^>]*src="[^"]+\.mp4"/);
    expect(page(role)).toMatch(/href="[^"]+\.mp4" download="factory-register\.mp4"/);
  });
  it.each(["OWNER", "SUPERVISOR"] as const)("shows the %s which page to use when", (role) => {
    expect(page(role)).toMatch(/Kaunsa page kab kholna hai\?.*<video [^>]*preload="none".*download="kaunsa-page-kab\.mp4"/s);
    // Before signing in, one video is enough
    expect(html(<Login onSignedIn={nothing} />)).not.toContain("kaunsa-page-kab");
  });
  it("shows the same video above the login form", () => {
    const login = html(<Login onSignedIn={nothing} />);
    expect(login).toMatch(/App ka video dekho.*<video [^>]*preload="none".*download="factory-register\.mp4".*<form/s);
  });
  it("tells the phone whose password it is saving", () => {
    expect(page("SUPERVISOR")).toMatch(/autoComplete="username"[^>]*value="ram"/i);
  });
});

it("hides a password until asked, with a button that cannot send the form", () => {
  const field = html(<PasswordField label="Password" value="x" onChange={nothing} autoComplete="current-password" />);
  expect(field).toContain('type="password"');
  expect(field).toMatch(/<button type="button"[^>]*aria-label="Dikhao"[^>]*><svg/);
});
