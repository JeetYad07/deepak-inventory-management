# New Look From Stitch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The app looks like the designs in `design/` and works exactly as before.

**Architecture:** Nearly all of the change is in `frontend/src/styles.css`, where colours are variables. Markup changes only where a card, tag or icon needs an element. No server file changes.

**Tech Stack:** React 19, TypeScript, plain CSS, Recharts, Vitest (existing); `@fontsource/wix-madefor-display` 6.0.2 and `@fontsource/instrument-sans` 6.0.1 (new, fonts only).

**Spec:** `docs/superpowers/specs/2026-12-31-stitch-redesign-design.md`

## Global Constraints

- Colours, corners and gaps come from `design/README.md`. Body text 1.0625rem, nothing under 0.9375rem except chart labels (0.8125rem, as today).
- No change to `texts.ts`, `api.ts`, `helpers.ts`, `lists.ts`, or anything in `app/`.
- Every target at least 2.75rem high. Works at 320px wide without sideways scrolling.
- Nothing is loaded from the internet.
- Existing tests keep passing unchanged. `app/models/user.py` has an edit by the owner of the repository: leave it alone.
- Checks after every task, in `frontend/`: `npx tsc --noEmit`, `npx vitest run`, `npx vite build`. They do not depend on each other, so run them together.

## Review Focus

1. A name typed in Hindi must show in Mukta, not as empty boxes (Task 1).
2. The longest balance, such as ₹12,34,567.50, at 320px must not push the page sideways (Task 3).
3. The saved message must sit above the tab bar, not under it (Task 1).
4. A supervisor who may not pay has four tabs; they must fill the bar (Task 1).
5. Text on every new background must reach 4.5:1 contrast (Task 1).

---

### Task 1: Colours, fonts, frame and sign-in

**Files:** Modify `frontend/package.json`, `main.tsx`, `styles.css`, `icons.tsx`, `App.tsx`, `ui.tsx`, `screens/Login.tsx`, `index.html`. Test `styles.test.ts`.

**Interfaces:** Produces CSS variables `--cloth --cloth-dark --cloth-soft --navy --ink --ink-soft --page --desk --tile --rule --haldi --haldi-ink --amber --leaf --leaf-soft --leaf-ink --bad --bad-soft --bad-ink --bar`; icons `FactoryIcon`, `ArrowIcon({ to: "left" | "right" | "down" })`, `WarningIcon`; classes `panel` (a white card) and `tag` with `waiting | bad | good`.

- [x] **Step 1: Failing tests** in `styles.test.ts`: every text and background pair above reaches 4.5:1; the font stack is `"Instrument Sans", "Mukta", system-ui, sans-serif`; the styles contain no `http`.
- [x] **Step 2:** Run; expect the colour and font tests to fail.
- [x] **Step 3:** Implement. Phone: white tab bar, chosen tab `--cloth-soft`. From 60rem: crimson menu card, chosen tab navy, page in one white card.
- [x] **Step 4:** Run the checks.

### Task 2: Dashboard

**Files:** Modify `screens/Today.tsx`, `screens/Charts.tsx`, `styles.css`. Test `today.test.tsx`.

- [x] **Step 1: Failing test:** the "needs attention" heading carries a `tag waiting` with the number of lines shown, and none when all is well.
- [x] **Step 2:** Run; expect it to fail.
- [x] **Step 3:** Implement. Sections become panels, "to check" is amber, money to pay is crimson, product bars get a pale track, the chosen day a grey background.
- [x] **Step 4:** Run the checks. View at 320, 390 and 1280px in both languages.
- [x] **Step 5:** Show the owner of the repository Tasks 1 and 2 before going on.

### Task 3: Work, material, production, stock and wages

**Files:** Modify the five files in `screens/`, `styles.css`. Test `shell.test.tsx`, `payments.test.tsx`.

- [x] **Step 1: Failing tests:** a batch with failed pieces marks that count `bad` and passed pieces `good`, and zero counts are plain; a stock line at 0 has the class `short`; a balance to pay has the class `owed`, an advance and a zero balance do not.
- [x] **Step 2:** Run; expect them to fail.
- [x] **Step 3:** Implement. Forms and entries become panels; used, returned and scrap stay as lines, since three boxes in a row do not fit long numbers at our text size; from 60rem batches, stock and corrections sit side by side.
- [x] **Step 4:** Run the checks and view as in Task 2.

### Task 4: Account and factory setup

**Files:** Modify `screens/Account.tsx`, `screens/setup/*.tsx`, `styles.css`. Test `setup.test.tsx`.

- [x] **Step 1: Failing test:** a section with something missing shows it in a `tag`: `bad` for materials, `waiting` for rates.
- [x] **Step 2:** Run; expect it to fail.
- [x] **Step 3:** Implement. Account panels side by side from 60rem; the setup button is navy.
- [x] **Step 4:** Run the checks, and the backend tests with `DATABASE_URL=sqlite:///:memory:`. View every screen as in Task 2.
