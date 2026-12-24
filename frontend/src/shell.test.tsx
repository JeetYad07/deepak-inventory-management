import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { Shell } from "./App";
import { setLanguage } from "./language";
import { Login } from "./screens/Login";
import { MaterialResult } from "./screens/Production";
import { LanguageSwitch, SavedPanel } from "./ui";

const nothing = () => {};
beforeEach(() => setLanguage("hinglish"));

describe("the frame around every screen", () => {
  const shell = () => html(<Shell tab="work" userName="Ram" onSignOut={nothing}>page</Shell>);

  it("has an icon and a word on each of the five tabs", () => {
    const links = shell().match(/<a .*?<\/a>/g)!;
    expect(links).toHaveLength(5);
    ["Kaam", "Maal", "Production", "Stock", "Paisa"].forEach((word, i) => {
      expect(links[i]).toMatch(/<svg [^>]*aria-hidden="true"/);
      expect(links[i]).toContain(word);
    });
  });
  it("marks the open tab", () => {
    expect(shell().match(/aria-current="page"/g)).toHaveLength(1);
  });
  it("follows the language", () => {
    setLanguage("en");
    expect(shell()).toContain("Wages");
    expect(shell()).toContain("Sign out");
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
