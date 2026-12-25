import { expect, it } from "vitest";
import styles from "./styles.css?raw";

it("keeps the bars of the week from being painted over the tabs", () => {
  const week = styles.match(/^\.week \{[^}]*\}/m)?.[0];
  expect(week).toContain("isolation: isolate;");
});
