# Easier Supervisor App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Supervisors can use the app in Hinglish, with icons, shorter lists, an "All used" button, a clear saved message and a slim header.

**Architecture:** All screen wording moves into one typed file with a Hinglish and an English set, so a missing text fails the build. A small language store serves both React screens and plain functions. The saved message is shown once, by `App`, so it survives when the form that saved disappears.

**Tech Stack:** React 19, TypeScript, Vite, Vitest (existing).

**Spec:** `docs/superpowers/specs/2026-12-25-hinglish-supervisor-app-design.md`

## Global Constraints

- Hinglish by default; English switch on the sign-in page and in the header; the phone remembers the choice.
- Names from the database and units stay as entered.
- An error with no translation is shown in English, never hidden.
- Switching language must not clear what has been typed.
- No server changes and no new packages.
- "Long" means more than 8 rows.
- Component behaviour is tested with `renderToStaticMarkup` or as plain functions, because there is no DOM test package.

## Main words

| English | Hinglish |
|---|---|
| Work / Material / Production / Stock / Wages (tabs) | Kaam / Maal / Production / Stock / Paisa |
| Worker / Operation | Karigar / Kaam ka type |
| Product and size | Product aur size |
| Date / Choose | Tareekh / Chuno |
| Give to worker / Take back / Add to stock | Karigar ko do / Wapas lo / Stock mein daalo |
| Used / Returned / Scrap | Laga / Wapas / Kharab |
| All used | Sab lag gaya |
| Accepted / Rejected / Needs rework / To check | Pass / Fail / Dobara karna hai / Check baaki |
| Save work / Work saved | Kaam save karo / Kaam save ho gaya |
| To pay / Paid in advance | Dena baaki / Advance diya |
| Sign in / Sign out | Login karo / Bahar |
| Search name | Naam khojo |
| Try again | Phir se karo |

## Review Focus

1. A server error with changing details (component, quantities) must keep those details in Hinglish (Task 1).
2. A failed material check must not appear as a green tick (Task 4).
3. A quantity typed before searching must stay visible and be saved (Task 3).
4. Saving the last quality check removes its form; the saved message must still appear (Task 4).
5. "All used" after typing in "Returned" must not add up to more than the worker holds (Task 5).

---

### Task 1: Language store, texts and server errors

**Files:**
- Create: `frontend/src/texts.ts`, `frontend/src/language.ts`, `frontend/src/serverErrors.ts`
- Modify: `frontend/src/helpers.ts`, `frontend/src/api.ts`
- Test: `frontend/src/language.test.ts`, `frontend/src/helpers.test.ts`

**Interfaces:**
- Produces:
  - `texts.ts`: `en`, `type Texts = typeof en` (string leaves widened to `string`), `hinglish: Texts`. Texts with values are functions, e.g. `workSaved(amount: string): string`.
  - `language.ts`: `type Language = "hinglish" | "en"`, `getLanguage(): Language`, `setLanguage(l: Language): void`, `text(): Texts`, `useText(): Texts`, `useLanguage(): Language`
  - `serverErrors.ts`: `translateServerError(message: string, language: Language): string`

- [ ] **Step 1: Write failing tests**

```ts
expect(getLanguage()).toBe("hinglish");            // nothing stored
setLanguage("en"); expect(text().tabs.work).toBe("Work");
setLanguage("hinglish"); expect(text().tabs.work).toBe("Kaam");
const stock = "Insufficient warehouse stock for component 'Cap'. Available: 5.000, Requested: 40";
expect(translateServerError(stock, "hinglish")).toBe("Stock mein Cap kam hai. Stock mein 5 hai, aapne 40 maanga.");
expect(translateServerError(stock, "en")).toBe(stock);
expect(translateServerError("Something new.", "hinglish")).toBe("Something new.");
```

Also: every rule in `serverErrors.ts` has a `source` fragment, and a test checks that each fragment still appears in `app/**/*.py`, so a reworded server error fails the tests.

- [ ] **Step 2:** Run `npm test` in `frontend`. Expected: FAIL, modules not found.
- [ ] **Step 3: Implement.** Store key `factory-register-language`; any other stored value means Hinglish; storage failures are ignored. React follows changes through `useSyncExternalStore`. Set `document.documentElement.lang` to `hi-Latn` or `en`. Translate the errors a supervisor can meet: sign-in, inactive user, permissions, stock, outstanding balance, duplicate work entry, missing rate, inactive worker or operation, wrong unit, missing recipe, already confirmed batch, quality and packing limits, negative stock. `helpers.ts` and `api.ts` take their wording from `text()`.
- [ ] **Step 4:** Set existing helper tests to English in `beforeEach`. Run `npm test`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: add Hinglish and English texts`.

### Task 2: Translate every screen, slim header, menu icons

**Files:**
- Create: `frontend/src/icons.tsx`
- Modify: `frontend/src/App.tsx`, `frontend/src/ui.tsx`, `frontend/src/hooks.ts`, `frontend/src/styles.css`, all of `frontend/src/screens/`
- Test: `frontend/src/shell.test.tsx`

**Interfaces:**
- Consumes: `useText`, `useLanguage`, `setLanguage`
- Produces: `TabIcon({ tab }: { tab: Tab })`, `LanguageSwitch()` in `ui.tsx`, `Shell({ tab, onSignOut, children })` exported from `App.tsx`

- [ ] **Step 1: Write failing tests** on the static markup: `Shell` has five links, each with an `aria-hidden="true"` SVG and its word; `Login` shows `Login karo` in Hinglish and `Sign in` in English; `LanguageSwitch` reads `English` in Hinglish and `Hinglish` in English.
- [ ] **Step 2:** Run `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement.** Inline SVG icons, no emoji. The header is one line at 320 px: title `1rem` without wrapping, then the switch and the sign-out button, each at least 44 px high. The user's name is cut with an ellipsis and hidden under 400 px. No `key` depends on the language, so typed values survive a switch.
- [ ] **Step 4:** Run `npm test && npm run build`. Expected: PASS. Search `frontend/src/screens` for leftover English wording in JSX and messages. Expected: none.
- [ ] **Step 5:** Commit `feat: show the supervisor app in Hinglish with menu icons`.

### Task 3: Shorter Work lists

**Files:**
- Create: `frontend/src/lists.ts`
- Modify: `frontend/src/screens/Work.tsx`, `frontend/src/styles.css`
- Test: `frontend/src/lists.test.ts`

**Interfaces:**
- Produces: `recentFirst<T extends { id: string }>(rows: T[], recent: string[]): T[]`, `matching<T extends { id: string; name: string }>(rows: T[], search: string, typed: Record<string, string>): T[]`, `readRecent(kind: "workers" | "operations"): string[]`, `addRecent(kind, ids: string[]): string[]` (newest first, no repeats, at most 8)

- [ ] **Step 1: Write failing tests**

```ts
expect(ids(recentFirst(rows("a","b","c"), ["c","gone"]))).toEqual(["c","a","b"]);
expect(ids(matching([ram, shyam], " RAM ", {}))).toEqual([ram.id]);
expect(ids(matching([ram, shyam], "ram", { [shyam.id]: "40" }))).toEqual([ram.id, shyam.id]);
expect(ids(matching([ram, shyam], "", {}))).toEqual([ram.id, shyam.id]);
```

- [ ] **Step 2:** Run `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement.** The search box appears above lists of more than 8 rows. Enter in it must not submit the form. No match shows a short message. The worker or operation picker also lists recent names first. Order changes only after a save or a mode change; both also clear the search.
- [ ] **Step 4:** Run `npm test`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: add search and recent names to daily work`.

### Task 4: Clear saved message

**Files:**
- Modify: `frontend/src/hooks.ts`, `frontend/src/ui.tsx`, `frontend/src/App.tsx`, `frontend/src/styles.css`, `frontend/src/screens/Material.tsx`, `frontend/src/screens/Production.tsx`
- Test: `frontend/src/shell.test.tsx`

**Interfaces:**
- Produces: `SavedContext: Context<(message: string | null) => void>` in `hooks.ts`; `SavedPanel({ message, onClose })` in `ui.tsx`; `useSave().save(action: () => Promise<string | null>)`, where `null` means finished with nothing to announce

- [ ] **Step 1: Write failing tests** on the static markup: `SavedPanel` has `role="status"`, a tick SVG and the message; `MaterialResult` with `can_produce: false` has no tick and uses the `error` notice style.
- [ ] **Step 2:** Run `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement.** One panel, held by `App`, fixed just above the bottom menu. It closes on tap, after 8 seconds, or when the next save starts. `useSave` sends successes to it and keeps errors beside the form. Remove the separate saved messages in Take back and Add to stock. The material check returns `null` and shows its answer above its list through a new exported `MaterialResult({ result, pieces })`.
- [ ] **Step 4:** Run `npm test && npm run build`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: show a large saved message`.

### Task 5: "All used" in Take back

**Files:**
- Modify: `frontend/src/helpers.ts`, `frontend/src/screens/Material.tsx`
- Test: `frontend/src/helpers.test.ts`

**Interfaces:**
- Produces: `allUsed(items: Pick<HeldItem, "material_issue_item_id" | "outstanding">[]): Record<string, string>`

- [ ] **Step 1: Write failing test**

```ts
expect(allUsed([{ material_issue_item_id: "a", outstanding: "40.000" }, { material_issue_item_id: "b", outstanding: "0.000" }]))
  .toEqual({ "a|CONSUMPTION": "40" });
```

- [ ] **Step 2:** Run `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement.** The button sits at the top of each issue and replaces everything typed in that issue, so the total never exceeds what the worker holds. It does not save.
- [ ] **Step 4:** Run `npm test`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: add an All used button to Take back`.

### Task 6: Check it as a supervisor would

**Files:**
- Modify: `README.md` (one line on the language switch)

- [ ] **Step 1:** Start the backend on a new temporary SQLite database with demo data, never the database in `.env`, and open the app in a browser.
- [ ] **Step 2:** At 320 px and 390 px wide, in both languages: sign in, save work, search with a typed row hidden by the search, switch language with a quantity typed, give material beyond the stock, use All used and save, finish a quality check, run a material check that fails. Expected: the behaviour above, one header line, no sideways scrolling.
- [ ] **Step 3:** Run all frontend and backend tests, `npm run build` and `scripts/check_image.sh`. Expected: all pass.
- [ ] **Step 4:** Commit `docs: mention the language switch`.
