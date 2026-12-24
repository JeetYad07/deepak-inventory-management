# Owner Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The owner opens the app and sees the day's production and wages, and what needs an answer.

**Architecture:** `GET /dashboard` returns every figure in one response. A new screen at `#/today` shows it, and is the owner's first page. Setup gaps come from the existing `SetupService`.

**Tech Stack:** FastAPI, SQLAlchemy, pydantic; React 19, TypeScript, Vitest (existing).

**Spec:** `docs/superpowers/specs/2026-12-25-owner-dashboard-design.md`

## Global Constraints

- No new packages and no database migration.
- All wording goes in `frontend/src/texts.ts`, in both languages.
- Running low: less than 3 days; pace from the 7 days before today; at most 5 lines.
- Backend tests run with `DATABASE_URL=sqlite:///:memory:`, never the one in `.env`.
- Totals are added up by the database, never by loading all rows.

## Review Focus

1. A batch with several quality checks must not be counted twice (Task 1).
2. A worker paid in advance must not hide what others are owed (Task 1).
3. The phone stays open past midnight: on return, "today" must be the new day, unless the owner chose an earlier one (Task 3).
4. The signal is lost on return: the old figures stay, with a note (Task 3).
5. An empty new factory: zeros and setup hints, no error and no division by zero (Tasks 1 and 2).

## Main words

| English | Hinglish |
|---|---|
| Today / Yesterday | Aaj / Kal |
| Needs attention / All is well | Dhyan do / Sab theek hai |
| N corrections waiting for you | N ginti ka jawab baaki |
| material for only N pieces | maal sirf N pieces ka |
| Made / Passed / Failed / To check | Bane / Pass / Fail / Baaki |
| Work today / Total to pay | Aaj ka kaam / Total dena baaki |

---

### Task 1: Figures of the day and money owed

**Files:**
- Create: `app/schemas/dashboard.py`, `app/services/dashboard_service.py`, `app/api/v1/endpoints/dashboard.py`
- Modify: `app/api/v1/api.py`
- Test: `tests/api/test_dashboard.py`

**Interfaces:**
- Produces: `GET /dashboard?day=<date>&today=<date>`, owner only: `{day, made, accepted, rejected, to_check, made_day_before, work_amount, workers_worked, owed, corrections_waiting, sizes_without_materials: int, work_types_without_rate: int, low_materials: [], more_low: int}`.

- [ ] **Step 1: Write failing tests**
  - `test_an_empty_factory_shows_zeros`: every figure is 0 and both lists are empty.
  - `test_production_belongs_to_the_day_it_was_made`: 100 made on the day and checked twice (50 passed + 5 failed, then 20 passed) gives made 100, passed 70, failed 5, to check 25. 40 made the day before appears only in `made_day_before`.
  - `test_work_of_the_day`: two entries by one worker and one by another give the total amount and 2 workers; work of another day is not counted.
  - `test_an_advance_does_not_hide_what_others_are_owed`: balances of +100 and −40 give `owed` 100. A worker who has left still counts.
  - `test_waiting_corrections_are_counted`: one pending, one approved, one rejected gives 1.
  - `test_only_the_owner_sees_it`: a supervisor gets 403. A `day` after `today` gives 422.
- [ ] **Step 2: Run** `DATABASE_URL=sqlite:///:memory: .venv/bin/python -m pytest -q tests/api/test_dashboard.py`. Expected: all fail with 404.
- [ ] **Step 3: Implement** `DashboardService(db).summary(day: date, today: date) -> Dashboard`. Quality is summed per batch before joining, as in `ReportsService._quality_per_batch`. Setup counts come from `SetupService(db).summary(today)`.
- [ ] **Step 4: Run** the file and the whole suite in parallel parts. Expected: pass. Commit `feat: summarise the owner's day`.

### Task 2: Material running low

**Files:**
- Modify: `app/services/dashboard_service.py`, `app/schemas/dashboard.py`, `app/services/recipe_service.py`
- Test: `tests/api/test_dashboard.py`

**Interfaces:**
- Produces: `low_materials: [{product_size_id, product_name, size_name, component_name, pieces_left: int, days_left: Decimal}]`, where `component_name` is the scarcest material; `more_low` is how many beyond five.
- `RecipeService.on_hand(size_ids) -> dict[(size_id, component_id), tuple[Decimal, Decimal]]` gives stock and what workers hold. `get_material_requirement` uses it too, so both screens agree.

- [ ] **Step 1: Write failing tests**
  - `test_low_material_names_the_scarcest`: pace 20 on two of the last 7 days; cloth for 100 pieces, thread for 40; warns with thread, 40 pieces, 2 days.
  - `test_exactly_three_days_is_enough`: material for 60 pieces at a pace of 20 gives no warning; for 59 it does.
  - `test_material_with_workers_counts`: 30 in stock and 30 held gives no warning at a pace of 20.
  - `test_no_warning_without_recent_work`: made only 8 days ago, or only today, gives none. Neither does a switched-off size or product, or a size without materials.
  - `test_material_never_stocked_counts_as_none`: 0 pieces, 0 days.
  - `test_only_the_five_scarcest_are_listed`: seven low sizes give five, scarcest first, and `more_low` 2.
- [ ] **Step 2: Run.** Expected: fail. **Step 3: Implement** with a fixed number of queries, however many sizes there are. `pieces_left` is rounded down.
- [ ] **Step 4: Run** the file and the whole suite. Expected: pass. Commit `feat: warn when material covers less than three days`.

### Task 3: The page

**Files:**
- Create: `frontend/src/screens/Today.tsx`
- Modify: `frontend/src/App.tsx`, `pages.ts`, `helpers.ts`, `hooks.ts`, `icons.tsx`, `types.ts`, `texts.ts`, `styles.css`, `screens/Stock.tsx`
- Test: `frontend/src/today.test.tsx`

**Interfaces:**
- Produces: page `"today"`; `parsePage("#/stock/corrections")` gives section `"corrections"`; `firstPage(role)` is `today` for owners and `work` for supervisors; `moveDay(iso: string, days: number): string`; `Figures({ data, today })`.

- [ ] **Step 1: Write failing tests**
  - `parsePage("")` gives no page, and the first page then depends on the role. A supervisor at `#/today` gets Work.
  - The header has the home link for an owner only. The five tabs stay.
  - `moveDay` crosses months, years and 29 February.
  - `Figures` shows "Sab theek hai" when nothing is waiting, and otherwise only the lines that apply, linking to `#/stock/corrections`, `#/stock`, `#/setup/products` and `#/setup/rates`. "Aur 2" appears when `more_low` is 2.
  - The "next day" button is disabled on today.
- [ ] **Step 2: Run** `npm test`. Expected: fail.
- [ ] **Step 3: Implement.** The chosen day is kept as `null` for "today", so it follows the date. The figures load again on `visibilitychange`, through a shared `useOnReturn(callback)` in `hooks.ts` that `App` uses too.
- [ ] **Step 4: Run** `npx tsc --noEmit && npm test && npm run build`. Expected: pass. Commit `feat: open the owner's app on today's figures`.

### Task 4: Check it as an owner would

**Files:** Modify `README.md`.

- [ ] **Step 1:** Add the dashboard to the README's app section and API table.
- [ ] **Step 2:** On a temporary database at 320 px, in headless Chrome and both languages: the owner lands on Aaj; a supervisor's work, batch and correction then change the figures on return; each attention line opens the right screen; going back a day works; the figures stay when the signal is lost; a supervisor sees no home icon. Expected: no page errors, nothing wider than the screen.
- [ ] **Step 3:** Run in parallel: the backend suite, PostgreSQL 18 tests including `GET /dashboard` on PostgreSQL, `scripts/check_image.sh`, and the frontend checks. Expected: all pass. Commit `docs: describe the owner's dashboard`.
