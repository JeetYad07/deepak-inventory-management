import { renderToStaticMarkup as html } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { Shell } from "./App";
import { setLanguage } from "./language";
import { Login } from "./screens/Login";
import { LanguageSwitch } from "./ui";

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
