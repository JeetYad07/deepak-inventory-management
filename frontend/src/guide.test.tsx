import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it } from "vitest";
import { FILES, GUIDES, guideUrl } from "./guide";
import { setLanguage } from "./language";
import { TAB_IDS } from "./pages";
import { Login } from "./screens/Login";
import { DaySwitch } from "./screens/Today";
import { en, hinglish } from "./texts";
import { GuideLink, TabTitle } from "./ui";

afterEach(() => setLanguage("hinglish"));

it("has every guide in both languages, and no others", () => {
  const wanted = ["en", "hinglish"].flatMap((language) => GUIDES.map((guide) => `./guide/${language}/${guide}.pdf`));
  expect(Object.keys(FILES).sort()).toEqual(wanted.sort());
});

describe("the link to a guide", () => {
  it("follows the language and opens beside the app", () => {
    const page = renderToStaticMarkup(<GuideLink to="wages" />);
    expect(page).toContain(`href="${guideUrl("wages", "hinglish")}"`);
    expect(page).toContain('target="_blank"');
    expect(page).toContain(hinglish.guide.link);
    setLanguage("en");
    expect(renderToStaticMarkup(<GuideLink to="wages" />)).toContain(`href="${guideUrl("wages", "en")}"`);
    expect(renderToStaticMarkup(<GuideLink to="wages" />)).toContain(en.guide.link);
  });
  it.each(TAB_IDS)("is on the %s tab", (tab) => {
    expect(renderToStaticMarkup(<TabTitle tab={tab} />)).toContain(guideUrl(tab, "hinglish"));
  });
  it("is on the owner's page and the login", () => {
    expect(renderToStaticMarkup(<DaySwitch day="2026-03-10" today="2026-03-10" onMove={() => {}} />)).toContain(guideUrl("today", "hinglish"));
    expect(renderToStaticMarkup(<Login onSignedIn={() => {}} />)).toContain(guideUrl("login", "hinglish"));
  });
});
