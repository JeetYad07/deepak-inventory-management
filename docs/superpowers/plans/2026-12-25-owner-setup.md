# Factory Setup Screen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An owner can set up workers, materials, products, sizes, recipes and pay rates in the app, on a phone.

**Architecture:** The server already stores everything. It gains safe names, automatic codes, a rule against changing units, a way to end own rates, and one summary for the setup page. The app gains an owner-only page at `#/setup` with four sections, each in its own file. Setup saves reload the shared lists.

**Tech Stack:** FastAPI, SQLAlchemy, pydantic; React 19, TypeScript, Vitest (existing).

**Spec:** `docs/superpowers/specs/2026-12-25-owner-setup-design.md`

## Global Constraints

- No new packages and no database migration.
- All wording goes in `frontend/src/texts.ts`, in both languages. New server errors get a rule in `serverErrors.ts`.
- Codes: `W-001` workers, `M-001` materials, `P-001` products, `K-001` types of work.
- Nothing is deleted. Setup writes are owner-only.
- Requests that already send a code keep working.
- Backend tests run with `DATABASE_URL=sqlite:///:memory:`, never the one in `.env`.
- Component tests use `renderToStaticMarkup`; there is no DOM test package.

## Review Focus

1. A supervisor's phone stays open for days: a new worker must appear without signing in again, and typed numbers must survive the reload (Task 4).
2. The reload fails because the signal is lost: the open screen must stay, not turn into an error page (Task 4).
3. An own rate is ended but an older own rate exists: the normal rate must apply, not the older one (Task 2).
4. A recipe contains a material that is now switched off: saving the recipe must not silently drop it (Task 6).
5. A rate is saved just after midnight in India: "today" must be the phone's date, not the server's (Task 7).

## Main words

| English | Hinglish |
|---|---|
| Factory setup | Factory setup |
| Workers / Materials | Karigar / Maal |
| Products and sizes / Work and rates | Product aur size / Kaam aur rate |
| Add | Naya jodo |
| Left / Came back | Kaam chhod diya / Wapas aa gaya |
| Switch off / Switch on | Band karo / Chalu karo |
| Unit | Naap |
| Materials for one piece | Ek piece mein kitna maal |
| Copy from another size | Doosre size se copy karo |
| Normal rate / Own rate | Normal rate / Alag rate |
| Starts on | Kab se |
| Use the normal rate again | Wapas normal rate lagao |
| No materials / No normal rate | Maal nahi likha / Normal rate nahi hai |

---

### Task 1: Safe names, automatic codes, fixed units

**Files:**
- Modify: `app/schemas/master_data.py`, `app/services/master_data_service.py`, `frontend/src/serverErrors.ts`
- Test: `tests/api/test_setup.py`, `frontend/src/language.test.ts`

**Interfaces:**
- Produces: `POST /workers|/components|/products|/work-types` accept a body without `worker_code`/`code`. Errors: `"A material's unit cannot be changed. Switch it off and add a new one."` (400) and `"This name is already used."` (400).

- [ ] **Step 1: Write failing tests**
  - `test_blank_names_are_refused`: for each of the four paths, `{"name": "  "}` gives 422 on POST and PUT, and the list still gives 200. Same for a blank size name.
  - `test_codes_are_made_for_the_owner`: two workers without codes get `W-001` and `W-002`; with `W-003` already typed by hand, the next free code is used. Other prefixes: `M-001`, `P-001`, `K-001`.
  - `test_names_are_unique_except_for_workers`: a second `" cap "` after `"Cap"` gives 400 for components, products and work types, on POST and on renaming; saving an item under its own name works; two workers called `Ram` are both saved.
  - `test_a_unit_cannot_be_changed`: PUT `{"default_unit": "KG"}` on a `PCS` material gives 400; PUT `{"default_unit": "pcs"}` gives 200.
- [ ] **Step 2: Run** `DATABASE_URL=sqlite:///:memory: .venv/bin/python -m pytest -q tests/api/test_setup.py`. Expected: all fail.
- [ ] **Step 3: Implement.** Schema type `Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]`, used for names in Create and Update schemas; size names likewise with `max_length=50`. Response schemas keep plain `str`, so an old bad row can never break a list. Codes become optional on Create. `next_code(repo, prefix: str) -> str` starts at the row count plus one and moves on until `repo.get_by_code` finds nothing.
- [ ] **Step 4: Run** the same command, then the whole backend suite in parallel parts. Expected: pass. Existing tests that create two items with the same name are changed to use different names.
- [ ] **Step 5:** Add the two error rules with a failing `language.test.ts` case first. Run `npm test`. Commit `fix: refuse blank names and create codes automatically`.

### Task 2: Rates that behave

**Files:**
- Modify: `app/services/daily_work_service.py`, `app/repositories/daily_work.py`, `app/schemas/daily_work.py`, `app/api/v1/endpoints/rates_and_payments.py`
- Test: `tests/api/test_setup.py`

**Interfaces:**
- Produces: `POST /work-rates/end-own` with `{work_type_id, product_id, product_size_id?}`, owner only, returns the number switched off as `{"ended": int}`. `GET /work-rates` ordered by `effective_from` then `created_at`, newest first.

- [ ] **Step 1: Write failing tests**
  - `test_a_rate_needs_a_size_of_its_product`: another product's size gives 404 `"Product size not found."`; a size without a product gives the same.
  - `test_ending_own_rates_brings_back_the_normal_rate`: normal rate 2, own rates 3 (last month) and 4 (today) for a size; after `end-own`, new work is saved at 2, work saved earlier keeps 4, and `ended` is 2.
  - `test_ending_a_products_rates_leaves_its_sizes_alone`: a size's own rate stays active when only `product_id` is sent.
  - `test_only_owners_end_rates`: a supervisor gets 403.
- [ ] **Step 2: Run** the file. Expected: the new tests fail.
- [ ] **Step 3: Implement** `end_own_rates(data: OwnRateScope) -> int` as one UPDATE matching the exact scope, and the size check in `create_work_rate`.
- [ ] **Step 4: Run** the file and the whole backend suite. Expected: pass. Commit `feat: end own rates and check a rate's size`.

### Task 3: Setup summary

**Files:**
- Create: `app/api/v1/endpoints/setup.py`, `app/services/setup_service.py`, `app/schemas/setup.py`
- Modify: `app/api/v1/api.py`
- Test: `tests/api/test_setup.py`

**Interfaces:**
- Produces: `GET /setup/summary`, owner only: `{workers: int, materials: int, products: int, work_types: int, sizes_without_materials: [uuid], work_types_without_rate: [uuid]}`. Counts cover active items only.

- [ ] **Step 1: Write failing test** `test_summary_counts_and_points_out_what_is_missing`: one complete and one incomplete size and type of work; only the incomplete ones are listed. A switched-off size, any size of a switched-off product, and a switched-off type of work are not listed. A normal rate that starts tomorrow still counts as missing today. A type of work with only an own rate is listed. A supervisor gets 403.
- [ ] **Step 2: Run.** Expected: 404 from the missing route.
- [ ] **Step 3: Implement** `SetupService(db).summary(today: date)`. The endpoint takes `today` as a required query value from the phone.
- [ ] **Step 4: Run** the file and the whole suite. Expected: pass. Commit `feat: summarise what the factory setup is missing`.

### Task 4: The page, and lists that stay fresh

**Files:**
- Create: `frontend/src/screens/setup/Setup.tsx`
- Modify: `frontend/src/App.tsx`, `hooks.ts`, `lists.ts`, `types.ts`, `texts.ts`, `styles.css`, `screens/Account.tsx`, `screens/Material.tsx`, `screens/Stock.tsx`
- Test: `frontend/src/setup.test.tsx`, `frontend/src/lists.test.ts`

**Interfaces:**
- Produces: `parsePage(hash: string): { page: Page; section?: Section }` with `Section = "workers" | "materials" | "products" | "rates"`; `useMasters().reload(): Promise<void>`; `labelSameNames(workers: Worker[]): Worker[]`; `SetupHome({ summary })`.

- [ ] **Step 1: Write failing tests**
  - `parsePage("#/setup/workers")` gives the section; an unknown section gives the setup page; an unknown page gives `work`.
  - `labelSameNames`: two workers called `Ram`/`ram` become `Ram (W-001)` and `ram (W-007)`; `Shyam` is unchanged.
  - The account page shows "Factory setup" to an owner and not to a supervisor. `#/setup` opened by a supervisor shows the account page.
  - `SetupHome` shows four links with counts, and "Maal nahi likha" only when a size is listed as missing materials.
- [ ] **Step 2: Run** `npm test`. Expected: the new tests fail.
- [ ] **Step 3: Implement.** Masters load all materials; pickers use the active ones, while `componentName` knows them all. `reload` replaces the lists without unmounting the screen. It also runs on `visibilitychange` when the app becomes visible. If lists are already loaded, a failed reload is ignored, except that being signed out still signs out.
- [ ] **Step 4: Run** `npx tsc --noEmit && npm test && npm run build`. Expected: pass. Commit `feat: add the factory setup page and keep lists fresh`.

### Task 5: Workers and materials

**Files:**
- Create: `frontend/src/screens/setup/Workers.tsx`, `frontend/src/screens/setup/Materials.tsx`
- Modify: `Setup.tsx`, `texts.ts`
- Test: `frontend/src/setup.test.tsx`

**Interfaces:**
- Consumes: `useMasters().reload` (Task 4), automatic codes (Task 1).
- Produces: `SetupList<T>({ rows, title, note, isOff, addForm, editForm })`, exported from `Setup.tsx` and used by Tasks 6 and 7. Active rows come first; switched-off rows sit under a closed "Band" group. More than 8 rows get the existing name search.

- [ ] **Step 1: Write failing tests:** `SetupList` puts a switched-off row in the closed group; the worker form asks for no code and sends an emptied phone as `""`; the material form offers PCS, KG, GRAM, METER and LITRE when adding, and shows the unit as plain text when editing.
- [ ] **Step 2: Run.** Expected: fail. **Step 3: Implement**, with every save calling the list's `reload` and the shared `reload`. "Left" and "Switch off" are separate buttons, not part of the form.
- [ ] **Step 4: Run** the Task 4 checks. Expected: pass. Commit `feat: set up workers and materials in the app`.

### Task 6: Products, sizes and materials for one piece

**Files:**
- Create: `frontend/src/screens/setup/Products.tsx`
- Modify: `Setup.tsx`, `texts.ts`
- Test: `frontend/src/setup.test.tsx`

**Interfaces:**
- Consumes: `SetupList` (Task 5); `GET`/`PUT /products/{id}/sizes/{size_id}/recipe`.
- Produces: `recipeRows(components, recipe)` and `recipeItems(values: Record<string, string>)`.

- [ ] **Step 1: Write failing tests:** `recipeRows` lists active materials plus any switched-off one already in the recipe, marked "Band"; `recipeItems` skips empty and zero lines and refuses text such as `abc`; copying replaces the typed values but saves nothing; a size without materials shows "Maal nahi likha".
- [ ] **Step 2: Run.** Expected: fail. **Step 3: Implement.** A new product takes its name and sizes separated by commas. Weight is in grams and optional, with the note that it limits how much can be packed. Clearing it sends `null`.
- [ ] **Step 4: Run** the Task 4 checks. Expected: pass. Commit `feat: set up products, sizes and their materials in the app`.

### Task 7: Types of work and rates

**Files:**
- Create: `frontend/src/screens/setup/Rates.tsx`
- Modify: `Setup.tsx`, `types.ts`, `texts.ts`
- Test: `frontend/src/setup.test.tsx`

**Interfaces:**
- Consumes: `POST /work-rates/end-own` (Task 2), `SetupList` (Task 5).
- Produces: `currentRate(rates: WorkRate[], scope: { product_id: string | null; product_size_id: string | null }, today: string): WorkRate | undefined`.

- [ ] **Step 1: Write failing tests:** `currentRate` ignores rates that have not started or are switched off, takes the latest start, and on the same day the one saved last. A coming rate is shown as "5 January se". The date starts as `localDate()` and is always sent.
- [ ] **Step 2: Run.** Expected: fail. **Step 3: Implement.** Adding a type of work asks for its normal rate and makes two requests. If the second fails, the type of work stays listed with "Normal rate nahi hai" and the error is shown. Older rates are listed under the current one.
- [ ] **Step 4: Run** the Task 4 checks. Expected: pass. Commit `feat: set up types of work and pay rates in the app`.

### Task 8: Check it as an owner would

**Files:** Modify `README.md`.

- [ ] **Step 1:** Replace the README's `/docs` instructions for master data with the setup screen.
- [ ] **Step 2:** On an empty temporary database at 320 px, in headless Chrome: the owner adds a worker, a material, a product with two sizes, materials for one piece, and a type of work with a rate, then opening stock. A supervisor who was already signed in then gives material and saves work without signing in again. Expected: wages match quantity times rate, no page errors, nothing wider than the screen, in both languages.
- [ ] **Step 3:** Run in parallel: the backend suite, PostgreSQL 18 tests, `scripts/check_image.sh`, and the frontend checks. Expected: all pass. Commit `docs: describe the factory setup screen`.
