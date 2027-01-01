# Daily Report and Excel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show what each worker was given and made on a day, export it to Excel, and let the owner import workers, materials and products from Excel.

**Architecture:** One server service builds the figures for both the page and the Excel file, and leaves amounts out for people who may not see wages. Import reads the file twice, once to preview and once to save, and keeps nothing between the two. The page is at `#/report`, the import at `#/setup/import`.

**Tech Stack:** FastAPI, SQLAlchemy, pydantic, openpyxl 3.1.5 (new); React 19, TypeScript, Vitest.

**Spec:** `docs/superpowers/specs/2027-01-01-daily-report-excel-design.md`

## Global Constraints

- The only new package is `openpyxl==3.1.5`, in `requirements.txt`. No new frontend package. No database migration.
- Never add pieces from different types of work, or quantities in different units.
- Amounts only for the owner and supervisors with `can_pay`; for others the server sends `null` and leaves the Excel columns out.
- Import adds only. It saves everything or nothing, and is owner-only.
- Limits: file 2 MB, 50 MB unpacked, 1000 filled rows per sheet; export at most 366 days.
- Excel headings are in English. App wording goes in `frontend/src/texts.ts` in both languages; every new server error gets a rule in `frontend/src/serverErrors.ts`.
- Backend tests: `DATABASE_URL=sqlite:///:memory: .venv/bin/pytest`, never the database in `.env`. Component tests use `renderToStaticMarkup`.
- The menu keeps its five tabs (`TAB_IDS` is unchanged, because each tab needs a guide PDF made outside this repository).

## Review Focus

1. A name such as `=1+1` is exported: the cell must hold that text, not a formula (Task 2).
2. A phone number typed in Excel as a number: it must be saved as `9876543210`, not `9876543210.0` (Task 3).
3. The same file is imported twice: the second time adds nothing (Task 3).
4. Two workers share a name: they stay separate on the page by code, and import tells them apart by phone (Tasks 1, 3).
5. The signal drops after the preview: the chosen file stays and can be saved again without duplicates (Task 5).

## Main words

| English | Hinglish |
|---|---|
| Daily report | Roz ka hisaab |
| Material given | Maal diya |
| Work done | Kaam kiya |
| Used / Returned / Scrap | Laga / Wapas / Kharab |
| With the worker now | Abhi karigar ke paas |
| Nothing was recorded on this day. | Is din kuch nahi likha gaya. |
| Download Excel | Excel download karo |
| From / To | Kab se / Kab tak |
| Add from Excel | Excel se jodo |
| Download the template | Khaali Excel file lo |
| Check the file | File check karo |
| Save all | Sab save karo |
| Already in the app, left out | Pehle se hai, chhod diya |
| Correct these in Excel, then choose the file again | Excel mein yeh theek karo, phir file dobara chuno |

---

### Task 1: The day's figures per worker

**Files:**
- Create: `app/schemas/daily_report.py`, `app/services/daily_report_service.py`
- Modify: `app/api/v1/endpoints/reports.py`, `app/core/dependencies.py`
- Test: `tests/api/test_daily_report.py`

**Interfaces:**
- Produces, in `app/core/dependencies.py`: `may_pay(user: User) -> bool`; `require_payer` now uses it.
- Produces, in `app/schemas/daily_report.py`:

```python
class MaterialLine(BaseModel):
    product_name: str
    size_name: str
    component_name: str
    quantity: Decimal
    unit: str

class MovedLine(MaterialLine):
    movement_type: MaterialMovementType  # CONSUMPTION, RETURN, SCRAP

class WorkLine(BaseModel):
    product_name: str
    size_name: str
    work_type_name: str
    quantity: Decimal
    unit: str
    amount: Optional[Decimal]  # null for someone who may not see wages

class WorkerReport(BaseModel):
    worker_id: uuid.UUID
    worker_code: str
    worker_name: str
    given: List[MaterialLine]
    moved: List[MovedLine]
    work: List[WorkLine]
    held_now: List[MaterialLine]  # as of now, whichever day is chosen
    work_amount: Optional[Decimal]
```

- Produces: `DailyReportService(db).workers(start: date, end: date, with_amounts: bool) -> List[WorkerReport]`, sorted by name then code. Lines are summed in SQL by everything shown except quantity and amount, and sorted by product, size, then name.
- Produces: `GET /api/v1/reports/daily-workers?day=YYYY-MM-DD` for any signed-in user.

- [ ] **Step 1: Write the failing tests.** A helper `factory(client, owner_headers, supervisor_headers)` in the test file creates, through the API as `tests/api/test_reports.py` does: product "Pen" size "10ml"; materials "Body" (PCS) and "Ink" (KG); work types "Fitting" and "Packing" at rates 2 and 1; worker "Ramesh" (`W-1`); stock of 1000 each. It returns the ids. Tests:
  - `test_day_shows_given_work_and_moved`: two issues of Body 300 and 200 on 2026-11-20, work Fitting 450 and Packing 200, then a return of 20 and scrap of 5 dated that day. Assert `given` has one Body line of 500; `work` is Fitting 450 and Packing 200 as two lines; `moved` is RETURN 20 and SCRAP 5; `held_now` is Body 475; the response has no combined piece total.
  - `test_units_stay_apart`: Body 10 PCS and Ink 2 KG give two `given` lines.
  - `test_only_that_day`: an issue and work on 2026-11-19 are missing from 2026-11-20, and a worker with no activity that day is not listed even if they hold material.
  - `test_return_alone_lists_the_worker`: material given on the 19th and returned on the 20th lists the worker on the 20th with `given == []`.
  - `test_same_names_stay_apart`: two workers called Ramesh, with codes `W-1` and `W-2`, both working, give two entries.
  - `test_amounts_need_permission`: the owner sees `work_amount == 1100`; a supervisor sees `null` for it and every line's `amount`; with `can_pay = True` the supervisor sees 1100.
- [ ] **Step 2: Run them.** `DATABASE_URL=sqlite:///:memory: .venv/bin/pytest tests/api/test_daily_report.py -v`. Expected: FAIL with 404.
- [ ] **Step 3: Implement** the schema, service and endpoint. Use one query each for issues (`issue_date`), returns (`return_date`) and work (`work_date`), and `ReportsService.get_worker_held_stock()` for `held_now`.
- [ ] **Step 4: Run** the same command, then the whole backend suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: report what each worker was given and made on a day`

### Task 2: Export to Excel

**Files:**
- Create: `app/services/excel.py` (shared writing), `app/services/export_service.py`
- Modify: `requirements.txt`, `app/api/v1/endpoints/reports.py`, `frontend/src/serverErrors.ts`
- Test: `tests/api/test_export.py`

**Interfaces:**
- Consumes: `DailyReportService.workers`, `may_pay`.
- Produces, in `app/services/excel.py`: `XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"`; `add_sheet(book: Workbook, title: str, headings: list[str], rows: Iterable[Sequence]) -> None`, with a bold frozen heading row, `dd-mm-yyyy` dates, numeric `Decimal`s, and every `str` written with `cell.data_type = "s"` so it can never be a formula; `to_bytes(book: Workbook) -> bytes`.
- Produces: `GET /api/v1/reports/daily-workers.xlsx?start=&end=`, with `Content-Disposition: attachment; filename="factory-report-<start>-to-<end>.xlsx"`.

Sheets, in this order:

| Sheet | Columns |
|---|---|
| Material given | Date, Issue number, Worker code, Worker, Product, Size, Material, Quantity, Unit |
| Work done | Date, Worker code, Worker, Product, Size, Type of work, Pieces, Unit, Rate*, Amount* |
| Worker summary | Worker code, Worker, What, Product, Size, Material or work, Quantity, Unit, Amount* |

\* only when `may_pay(user)`. `What` is `Given`, `Work`, `Used`, `Returned` or `Scrap`. The first two sheets have one row per saved record, oldest first. The summary comes from `workers(start, end, ...)`.

Errors, both 422: `The last day is before the first day.` and `Choose 366 days or fewer.`

- [ ] **Step 1: Write the failing tests**, opening the response with `openpyxl.load_workbook(BytesIO(response.content))`:
  - `test_sheets_and_values`: the sheet names and headings equal the table; quantity cells are numbers and date cells are dates.
  - `test_range_includes_both_ends`: records on the first and last day are included, those a day outside are not.
  - `test_no_amounts_without_permission`: for a supervisor no sheet has the heading `Rate` or `Amount`.
  - `test_formula_name_stays_text`: a worker named `=1+1` gives a cell with value `=1+1` and `data_type == "s"`.
  - `test_empty_range_still_opens`: three sheets with only headings.
  - `test_bad_ranges`: reversed days and 367 days give 422 with the messages above; 366 days gives 200.
- [ ] **Step 2: Run them.** `.venv/bin/pip install openpyxl==3.1.5`, then `DATABASE_URL=sqlite:///:memory: .venv/bin/pytest tests/api/test_export.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the files above and the two error rules.
- [ ] **Step 4: Run** the backend suite and `cd frontend && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: export material given and work done to Excel`

### Task 3: Import from Excel on the server

**Files:**
- Create: `app/schemas/excel_import.py`, `app/services/import_service.py`
- Modify: `app/api/v1/endpoints/setup.py`, `frontend/src/serverErrors.ts`
- Test: `tests/api/test_import.py`

**Interfaces:**
- Consumes: `add_sheet`, `to_bytes`, `XLSX`; `next_code(repo, prefix)` from `master_data_service`.
- Produces:

```python
class ImportNote(BaseModel):
    sheet: str
    row: int  # as numbered in Excel
    message: str

class ImportResult(BaseModel):
    workers: int    # new ones, found or saved
    materials: int
    products: int
    sizes: int
    skipped: List[ImportNote]
    mistakes: List[ImportNote]
    saved: bool
```

- Produces, owner only: `GET /api/v1/setup/import/template`, and `POST /api/v1/setup/import?save=false` taking a multipart `file` and returning `ImportResult`. With `save=true` it saves only when `mistakes` is empty.

Template sheets: **Workers** (Name, Phone, Joining date, Notes), **Materials** (Name, Unit), **Products** (Product, Size, Piece weight in grams; one row per size), and **How to fill** with the rules below. The phone column is formatted as text. No example rows, because they would be imported.

Rules:
- Read with `load_workbook(read_only=True, data_only=True)`. Blank rows are ignored. Text is trimmed and names compare without capitals. A missing sheet is allowed, but at least one known sheet must be there with its exact headings.
- A worker already exists when name and phone both match, a blank phone matching only a blank one. Materials and products match by name, switched off or not. Sizes match by name within their product. A new size of an existing product is added to it.
- Dates may be Excel dates, `DD/MM/YYYY`, `DD-MM-YYYY` or `YYYY-MM-DD`. Units are `PCS`, `KG`, `GRAM`, `METER`, `LITRE`; a blank unit is `PCS`. A whole-number phone loses its `.0`.
- Check lengths with the existing `*Create` schemas, and phones at 50 characters, which those do not check.
- The existing `create_*` methods commit each row, so do not call them. Add the models, `db.flush()` after each so that `next_code` works, and commit once at the end; roll back on any exception.

Whole-file errors, status 400:
- `This file cannot be read. Save it as .xlsx and try again.`
- `This is not the app's Excel template. Download it and fill that in.`
- `The file is too large. Use 2 MB or less.` (also for more than 50 MB unpacked, summed from the zip's file list before opening)
- `Too many rows. Use 1000 or fewer in each sheet.`

Row messages:
- Mistakes: `Name is missing.`, `Size is missing.`, `Repeated in this file.`, `Date is not clear. Write it like 31/12/2026.`, `Unit must be one of PCS, KG, GRAM, METER, LITRE.`, `Piece weight must be a number above 0.`, `This text is too long.`, `This material is already saved with the unit KG.` (with its real unit)
- Skipped: `Already in the app.`

- [ ] **Step 1: Write the failing tests.** A helper `book(**sheets) -> bytes` builds a file with the template's headings. Tests:
  - `test_template_is_accepted_empty`: posting the downloaded template back gives zero counts, no mistakes.
  - `test_preview_saves_nothing`: counts are right, `saved` is false, and the lists are unchanged.
  - `test_save_adds_everything`: two workers, one material and one product with two sizes are in the lists with codes such as `W-001`.
  - `test_second_import_adds_nothing`: every row is in `skipped`, and the lists are unchanged.
  - `test_one_mistake_saves_nothing`: one good row and one without a name, `save=true`, give `saved` false, the mistake's Excel row number, and no new worker.
  - `test_same_name_other_phone_is_another_worker`.
  - `test_number_phone_is_saved_as_text`: `9876543210` and `9876543210.0` both save as `"9876543210"`.
  - `test_dates`: all four forms save 2026-12-31; `31/02/2026` is a mistake.
  - `test_new_size_joins_existing_product`.
  - `test_row_mistakes`: parametrized, one case for each message above.
  - `test_file_errors`: a text file renamed to `.xlsx`, a workbook with other headings, 2 MB + 1 byte, and 1001 rows, each with its message and status 400.
  - `test_failure_while_saving_rolls_back`: make the last flush raise through monkeypatch; no rows remain.
  - `test_supervisor_is_refused`: both endpoints give 403.
- [ ] **Step 2: Run them.** `DATABASE_URL=sqlite:///:memory: .venv/bin/pytest tests/api/test_import.py -v`. Expected: FAIL with 404.
- [ ] **Step 3: Implement** the files above and a `serverErrors.ts` rule for every message.
- [ ] **Step 4: Run** the backend suite and `cd frontend && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: import workers, materials and products from Excel`

### Task 4: The Daily report page

**Files:**
- Create: `frontend/src/screens/Report.tsx`, `frontend/src/report.test.tsx`
- Modify: `frontend/src/api.ts`, `pages.ts`, `App.tsx`, `types.ts`, `texts.ts`, `styles.css`, `screens/Work.tsx`, `screens/Material.tsx`, `screens/Today.tsx`

**Interfaces:**
- Consumes: both `/reports/daily-workers` endpoints.
- Produces, in `api.ts`: `download(path: string, fileName: string): Promise<void>`, which fetches with the token and the same 401 and error handling as `api`, then saves the blob through a temporary link. Share that handling with `send`; do not copy it.
- Produces: page id `"report"`, allowed for everyone; type `WorkerReport` in `types.ts`, with decimals as strings; `WorkerCard({ worker }: { worker: WorkerReport })`; `Report()`.

The page, top to bottom: title with the `work` guide link, a date field (today at first, no later day), one card per worker, then **Download Excel** with From and To, both starting as the chosen day. Each card has the name with its code, then Material given, Work done, Used / Returned / Scrap, and With the worker now. Empty parts are left out. Rupees show only when the server sent an amount. Work, Material and the owner's Today each get a link to `#/report`.

- [ ] **Step 1: Write the failing tests:**
  - `parsePage("#/report")` gives `{ page: "report" }`, and `allowedPage("report", "SUPERVISOR")` is `"report"`.
  - A card with Fitting 450 and Packing 200 shows both, and not `650`.
  - A card with `amount: null` and `work_amount: null` has no `₹`; with `"1100.00"` it has `₹1,100`.
  - A card with no `moved` lines has no Returned heading.
  - In English and Hinglish the held heading contains "now" and "Abhi".
  - `Shell` still has five links in its menu.
  - `download` with a mocked `fetch` answering 401 clears the token and calls the signed-out handler; answering 422 throws the translated message.
- [ ] **Step 2: Run** `cd frontend && npm test`. Expected: FAIL.
- [ ] **Step 3: Implement**, using `Loaded`, `DateField`, `Line`, `SaveForm` and the existing `entry` and `ruled` styles.
- [ ] **Step 4: Run** `npm test && npm run build`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: show each worker's day and download it as Excel`

### Task 5: The import page

**Files:**
- Create: `frontend/src/screens/setup/Import.tsx`, `frontend/src/import.test.tsx`
- Modify: `frontend/src/api.ts`, `pages.ts`, `types.ts`, `texts.ts`, `screens/setup/Setup.tsx`

**Interfaces:**
- Consumes: `download`, the import endpoints, `useReloadMasters`.
- Produces, in `api.ts`: `upload<T>(path: string, file: File): Promise<T>`, sending `FormData` without setting `Content-Type`, and counted by `isSaving`. In `pages.ts`, section `"import"` under `setup`, outside `SECTIONS` because it has no count. Type `ImportResult`; `ImportPreview({ result }: { result: ImportResult })`.

Flow: download the template, choose a file, **Check the file**, see the counts, skipped rows and mistakes, then **Save all**. Save all shows only with no mistakes and at least one new record. Choosing another file clears the preview. After saving, reload the shared lists and clear the file. After an error, keep the file and the preview.

- [ ] **Step 1: Write the failing tests:**
  - `parsePage("#/setup/import")` gives `{ page: "setup", section: "import" }`; a supervisor is sent to `account`.
  - A preview with a mistake shows its sheet, row 4 and the Hinglish message.
  - A preview with only skipped rows says there is nothing new.
  - `upload` with a mocked `fetch` sends the file under `file`, sets no `Content-Type`, and makes `isSaving()` true until it ends.
  - The setup home links to `#/setup/import`.
- [ ] **Step 2: Run** `cd frontend && npm test`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npm test && npm run build`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: add workers, materials and products from an Excel file`

### Task 6: Hosting steps, and a check in the real app

**Files:**
- Modify: `README.md`, `frontend/README.md`

- [ ] **Step 1: Document** the page, export, import and new endpoints, and add **Keeping it always on** to section 8: in Render, move `factory-register` to the $7/month instance; in Neon, move to the Launch plan (usage-based, estimated at $8/month for 10 active hours a day at 0.25 CU) and set history to 7 days; turn on the nightly backup. State that prices were read on 1 January 2027, and that `plan: free` in `render.yaml` must be changed in the same step so a later Blueprint sync does not move the service back. Do not change `render.yaml` itself.
- [ ] **Step 2: Try it** on a temporary SQLite database with demo data, at phone width, in both languages: open a day, download the Excel file and open it, import a template with one mistake, correct it, save, and import it again. Expected: figures match the saved entries, and the second import adds nothing.
- [ ] **Step 3: Run** the backend suite, `npm test` and `npm run build`. Expected: PASS.
- [ ] **Step 4: Commit** `docs: describe the daily report, Excel and always-on hosting`
