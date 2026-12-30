import { expect, it } from "vitest";
import styles from "./styles.css?raw";

it("keeps the bars of the week from being painted over the tabs", () => {
  const week = styles.match(/^\.week \{[^}]*\}/m)?.[0];
  expect(week).toContain("isolation: isolate;");
});

const colour = (name: string) => styles.match(new RegExp(`--${name}: (#[0-9a-f]{6});`))?.[1] ?? `no --${name}`;

function brightness(hex: string) {
  const [r, g, b] = [1, 3, 5]
    .map((at) => parseInt(hex.slice(at, at + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(one: string, other: string) {
  const [dark, light] = [brightness(one), brightness(other)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
}

it.each([
  ["ink", "desk"],
  ["ink-soft", "desk"],
  ["ink-soft", "tile"],
  ["cloth", "page"],
  ["cloth", "cloth-soft"],
  ["page", "cloth"],
  ["page", "navy"],
  ["page", "leaf"],
  ["amber", "page"],
  ["haldi-ink", "haldi"],
  ["leaf-ink", "leaf-soft"],
  ["leaf", "tile"],
  ["bad", "tile"],
  ["bad-ink", "bad-soft"],
])("keeps %s readable on %s", (text, behind) => {
  expect(contrast(colour(text), colour(behind))).toBeGreaterThanOrEqual(4.5);
});

it("shows names typed in Hindi in Mukta, which the other fonts cannot write", () => {
  expect(styles).toContain('"Instrument Sans", "Mukta", system-ui, sans-serif');
  expect(styles).toContain('"Wix Madefor Display", "Mukta", system-ui, sans-serif');
});

it("loads nothing from the internet", () => {
  expect(styles).not.toMatch(/https?:/);
});
