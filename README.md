# Manufacturing Production & Worker Management System (Backend)

A production-ready, highly normalized, audit-compliant backend built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, and **Alembic**. It manages component segregation, inventory ledger, worker allocation, daily work tracking (worker-wise and operation-wise), final production, quality inspection, finished goods packing, and worker earnings & payments.

---

## 1. Architecture & Technology Stack

- **Python**: 3.12+ (tested on Python 3.13)
- **Framework**: FastAPI (RESTful API architecture with OpenAPI / Swagger)
- **ORM**: SQLAlchemy 2.0 (Mapped type annotations, UUID primary keys)
- **Database**: PostgreSQL (with SQLite compatibility for fast automated testing)
- **Migrations**: Alembic
- **Validation**: Pydantic v2 & Pydantic Settings
- **Authentication**: JWT (JSON Web Tokens) with standard bcrypt password hashing
- **Testing**: pytest, httpx, TestClient
- **Containerization**: Docker & Docker Compose

### Layered Architecture

```
app/
├── core/                   # Configuration, security utilities, and dependencies
│   ├── config.py           # Pydantic BaseSettings loading from .env
│   ├── security.py         # Bcrypt hashing & JWT encode/decode
│   └── dependencies.py     # OAuth2, user extraction & RBAC role checks
├── db/                     # Database engine, session, and initialization
│   ├── session.py          # SessionLocal and get_db dependency
│   ├── base.py             # Declarative Base and model registration
│   └── init_db.py          # Database seeding logic
├── models/                 # SQLAlchemy 2.0 ORM models
│   ├── base.py             # TimestampMixin (UUID, created_at, updated_at)
│   ├── user.py             # User & UserRole (OWNER, SUPERVISOR)
│   ├── master_data.py      # Product, ProductSize, Component, Worker, WorkType
│   ├── inventory.py        # MachineProcessing, Segregation, Stock, Ledger, Issues, Returns, Adjustments
│   ├── daily_work.py       # DailyWorkEntry, WorkRate, WorkerPayment
│   ├── numbering.py        # NumberSequence (automatic document numbers)
│   └── production.py       # ProductionBatch, QualityRecord, PackingRecord
├── schemas/                # Pydantic v2 schemas for request and response validation
├── repositories/           # Repository pattern for isolated database queries
├── services/               # Business logic, state transitions, and ledger transactions
├── api/                    # Versioned API routes (/api/v1)
│   └── v1/endpoints/       # Modular routers per domain
└── main.py                 # FastAPI application factory and error handlers
```

---

## 2. Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ PROCESSING_BATCHES : "creates"
    USERS ||--o{ SEGREGATION_BATCHES : "supervises"
    USERS ||--o{ MATERIAL_ISSUES : "supervises"
    USERS ||--o{ MATERIAL_RETURNS : "supervises"
    USERS ||--o{ STOCK_TRANSACTIONS : "records"
    USERS ||--o{ STOCK_ADJUSTMENTS : "requests/approves"
    USERS ||--o{ DAILY_WORK_ENTRIES : "creates"
    USERS ||--o{ WORKER_PAYMENTS : "pays"

    PRODUCTS ||--|{ PRODUCT_SIZES : "has"
    PRODUCTS ||--o{ PROCESSING_BATCHES : "processes"
    PRODUCTS ||--o{ SEGREGATION_ITEMS : "segregates"
    PRODUCTS ||--o{ COMPONENT_STOCK : "holds"
    PRODUCTS ||--o{ MATERIAL_ISSUES : "issues"
    PRODUCTS ||--o{ DAILY_WORK_ENTRIES : "tracked in"
    PRODUCTS ||--o{ PRODUCTION_BATCHES : "produces"
    PRODUCTS ||--o{ PACKING_RECORDS : "packs"

    COMPONENTS ||--o{ PROCESSING_OUTPUTS : "output in"
    COMPONENTS ||--o{ SEGREGATION_ITEMS : "segregated into"
    COMPONENTS ||--o{ COMPONENT_STOCK : "stocked"
    COMPONENTS ||--o{ STOCK_TRANSACTIONS : "ledger entry"
    COMPONENTS ||--o{ MATERIAL_ISSUE_ITEMS : "issued"
    COMPONENTS ||--o{ STOCK_ADJUSTMENTS : "adjusted"

    WORKERS ||--o{ MATERIAL_ISSUES : "receives"
    WORKERS ||--o{ DAILY_WORK_ENTRIES : "performs"
    WORKERS ||--o{ WORKER_PAYMENTS : "receives payment"

    WORK_TYPES ||--o{ DAILY_WORK_ENTRIES : "categorizes"
    WORK_TYPES ||--o{ WORK_RATES : "has rates"

    PROCESSING_BATCHES ||--o{ PROCESSING_OUTPUTS : "yields"
    PROCESSING_BATCHES ||--o{ SEGREGATION_BATCHES : "segregated by"

    SEGREGATION_BATCHES ||--|{ SEGREGATION_ITEMS : "contains"

    MATERIAL_ISSUES ||--|{ MATERIAL_ISSUE_ITEMS : "contains"
    MATERIAL_ISSUES ||--o{ MATERIAL_RETURNS : "has returns"
    MATERIAL_RETURNS ||--|{ MATERIAL_RETURN_ITEMS : "contains"
    MATERIAL_ISSUE_ITEMS ||--o{ MATERIAL_RETURN_ITEMS : "tracks"

    PRODUCTION_BATCHES ||--o{ QUALITY_RECORDS : "inspected by"
    PRODUCTION_BATCHES ||--o{ PACKING_RECORDS : "packed by"
```

---

## 3. Core Business Workflows & Invariants

### A. Machine Processing & Segregation
1. Machine processing records raw material input in KG and component output estimates.
2. Machine processing output **never increases warehouse component stock directly**.
3. Component stock is posted **only upon explicit confirmation of a segregation batch** (`POST /api/v1/segregation-batches/{id}/confirm`).
4. Re-confirming or editing a confirmed segregation batch is blocked to prevent duplicate inventory postings.

### B. Component Inventory Ledger
1. Warehouse stock is tracked by the triad `(product_id, product_size_id, component_id)`.
2. Every stock mutation is recorded as an immutable row in `stock_transactions` with `transaction_type`, signed `quantity`, `balance_after`, `reference_type`, and `reference_id`.
3. Warehouse stock is guaranteed non-negative via database constraints and row-level locks (`with_for_update`).
4. Quantities are never converted between units. A unit different from the stocked one is refused; when omitted, the component's own unit is used.

### C. Worker Material Balance (Issue, Return, Consumption, Scrap)
1. Materials issued to workers leave the warehouse immediately:
   $$\text{Warehouse Available Stock} \leftarrow \text{Warehouse Available Stock} - \text{Quantity Issued}$$
2. Worker-held material balance is governed by:
   $$\text{Outstanding Quantity} = \text{Issued} - \text{Returned} - \text{Consumed} - \text{Scrapped}$$
3. Returns add back to available warehouse stock.
4. Consumption and Scrap reduce worker outstanding balance without increasing warehouse stock.
5. Returning, consuming, or scrapping more than the outstanding quantity is strictly prohibited.

### D. Daily Work Tracking & Earnings
1. Supports two UI entry workflows saving into a single unified table `daily_work_entries`:
   - **Worker-wise**: 1 Worker $\to$ Product $\to$ Size $\to$ Multiple Operations & Quantities.
   - **Operation-wise**: 1 Operation $\to$ Product $\to$ Size $\to$ Multiple Workers & Quantities.
2. Prevents accidental duplicate submissions via unique constraint on `(worker_id, product_id, product_size_id, work_type_id, work_date)`.
3. Stores `applicable_rate` on the work entry snapshot. Updating global work rates in the future **never alters historical earnings**.
   - The rate used is the one in effect on the work date (`effective_from`). Work dated before any rate takes effect is refused, so set `effective_from` early enough when entering past work.
   - Rates keep up to 4 decimals (e.g. ₹0.125 per piece); amounts are stored to the paisa.
4. Net Worker Balance:
   $$\text{Outstanding Balance} = \sum \text{Daily Work Earnings} - \sum \text{Recorded Worker Payments}$$

### E. Quality Inspection & Packing
1. Production batch tracks piece output.
2. Quality inspection validates:
   $$\text{Accepted} + \text{Rejected} + \text{Pending Inspection} + \text{Rework} \le \text{Total Produced Quantity}$$
   A batch can be checked several times. Enter only the newly inspected pieces each time: accepted and rejected add up over all checks, while pending and rework are taken from the latest check.
3. Packing records weigh finished goods in bags:
   $$\text{Total Packed Weight (KG)} = \text{Number of Bags} \times \text{Weight Per Bag (KG)}$$
4. Weight and piece counts are strictly decoupled (stored as high-precision `Decimal`).

### F. Stock Adjustment Workflow
1. Supervisor requests a physical count adjustment (`POST /api/v1/stock-adjustments`).
2. Status is `PENDING`. No inventory changes occur yet.
3. Only the `OWNER` can approve or reject. Supervisors cannot approve their own or any adjustments.
4. Upon approval, an `ADJUSTMENT_INCREASE` or `ADJUSTMENT_DECREASE` ledger transaction is atomically recorded.

### G. Recipes & Piece Weight
1. Each product size can have a recipe: how many of each component go into one finished piece.
2. The material requirement check compares a planned quantity with the warehouse and what workers hold, and lists any shortage. It moves no stock; consumption is still recorded by hand.
3. When a size has a piece weight, bags packed against a production batch cannot weigh more than its accepted pieces, plus `PACKING_WEIGHT_TOLERANCE_PERCENT` (5 by default). The batch must therefore be quality checked before packing.

### H. Document Numbers
Leave a document's number out (or blank) and the next one is generated, such as `ISS-2026-0001`. The year comes from the document's date (adjustments use today) and counting restarts each year. A number typed by hand is kept if it is not already in use.

| Prefix | Document | Prefix | Document |
|---|---|---|---|
| `PRC` | Processing batch | `ADJ` | Stock adjustment |
| `SEG` | Segregation batch | `PRD` | Production batch |
| `ISS` | Material issue | `PAK` | Packing record |
| `RET` | Material return | `PAY` | Worker payment |

---

## 4. API Endpoints Reference

Base URL: `/api/v1`

| Category | Method | Endpoint | Role | Description |
|---|---|---|---|---|
| **Auth** | POST | `/auth/login` | Public | JSON login returning access token |
| | POST | `/auth/login-form` | Public | OAuth2 form login for Swagger UI Authorize |
| | GET | `/auth/me` | Authenticated | Get currently authenticated user profile |
| | POST | `/auth/register` | OWNER | Create new supervisor or owner accounts |
| **Products** | GET | `/products` | Authenticated | List products with sizes |
| | POST | `/products` | OWNER | Create new product |
| | GET | `/products/{id}` | Authenticated | Get product by ID |
| | PUT | `/products/{id}` | OWNER | Update product details |
| | GET | `/products/{id}/sizes` | Authenticated | List sizes for a product |
| | POST | `/products/{id}/sizes` | OWNER | Add new size to a product |
| | PUT | `/products/{id}/sizes/{size_id}` | OWNER | Update a size or its piece weight |
| | GET | `/products/{id}/sizes/{size_id}/recipe` | Authenticated | Components in one finished piece |
| | PUT | `/products/{id}/sizes/{size_id}/recipe` | OWNER | Replace the recipe of a size |
| | GET | `/products/{id}/sizes/{size_id}/material-requirement?quantity=` | Authenticated | Check material for a production run |
| **Components** | GET | `/components` | Authenticated | List all components |
| | POST | `/components` | OWNER | Create new component |
| | PUT | `/components/{id}` | OWNER | Update component |
| **Workers** | GET | `/workers` | Authenticated | List all workers |
| | POST | `/workers` | OWNER | Create new worker |
| | GET | `/workers/{id}` | Authenticated | Get worker by ID |
| | PUT | `/workers/{id}` | OWNER | Update worker details |
| | GET | `/workers/{id}/material-balance` | Authenticated | View worker outstanding component balances |
| | GET | `/workers/{id}/earnings` | OWNER, or a supervisor allowed to pay | Worker earnings, payments & balance summary |
| | GET | `/workers/{id}/payments` | OWNER, or a supervisor allowed to pay | Worker payment transaction history |
| | GET | `/workers/{id}/monthly-work.xlsx?month=` | Authenticated | One month of a worker's work, as an Excel file; amounts only for people who may pay |
| | GET | `/workers/{id}/wage-slip?month=` | OWNER, or a supervisor allowed to pay | One month in totals: left before, earned, paid, left at the end |
| **Work Types** | GET | `/work-types` | Authenticated | List configurable operations |
| | POST | `/work-types` | OWNER | Create new operation |
| | PUT | `/work-types/{id}` | OWNER | Update / deactivate operation |
| **Rates** | GET | `/work-rates` | Authenticated | List configured operation rates |
| | POST | `/work-rates` | OWNER | Configure rate for operation |
| | PUT | `/work-rates/{id}` | OWNER | Update work rate |
| | POST | `/work-rates/end-own` | OWNER | Return a product or size to the normal rate |
| | POST | `/worker-payments` | OWNER, or a supervisor allowed to pay | Record payment to worker |
| | POST | `/worker-payments/{id}/cancel` | OWNER | Cancel a wrong payment, keeping it in the list with the reason |
| **Factory Setup** | GET | `/setup/summary` | OWNER | Counts, and what is still missing |
| | GET | `/setup/import/template` | OWNER | Empty Excel file to fill in |
| | POST | `/setup/import?save=` | OWNER | Check an Excel file of workers, materials and products, or save what is new |
| **Dashboard** | GET | `/dashboard` | OWNER | The day's figures and what needs an answer |
| **Processing** | POST | `/processing-batches` | SUPERVISOR/OWNER | Record machine raw input & output |
| | GET | `/processing-batches` | Authenticated | List machine processing batches |
| | GET | `/processing-batches/{id}` | Authenticated | Get batch with component outputs |
| | POST | `/processing-batches/{id}/outputs` | SUPERVISOR/OWNER | Add component outputs |
| **Segregation**| POST | `/segregation-batches` | SUPERVISOR/OWNER | Create draft segregation batch |
| | GET | `/segregation-batches` | Authenticated | List segregation batches |
| | GET | `/segregation-batches/{id}` | Authenticated | Get segregation batch details |
| | POST | `/segregation-batches/{id}/confirm` | SUPERVISOR/OWNER | Confirm segregation & post stock |
| **Inventory** | GET | `/inventory/components` | Authenticated | Get component stock by product/size |
| | GET | `/inventory/components/{id}` | Authenticated | Get stock across products for component |
| | GET | `/inventory/summary` | Authenticated | High level inventory summary |
| | GET | `/inventory/transactions` | Authenticated | Audit ledger of stock movements |
| **Material** | POST | `/material-issues` | SUPERVISOR/OWNER | Issue components to worker |
| | GET | `/material-issues` | Authenticated | List material issues |
| | GET | `/material-issues/{id}` | Authenticated | Get material issue details |
| | POST | `/material-issues/{id}/returns`| SUPERVISOR/OWNER | Record return, consumption, or scrap |
| **Daily Work** | POST | `/daily-work/worker-wise` | SUPERVISOR/OWNER | Record work by worker |
| | POST | `/daily-work/operation-wise` | SUPERVISOR/OWNER | Record work by operation |
| | GET | `/daily-work` | Authenticated | List work entries with filters |
| | GET | `/daily-work/{id}` | Authenticated | Get daily work entry by ID |
| | PUT | `/daily-work/{id}` | SUPERVISOR/OWNER | Update work entry |
| **Production** | POST | `/production-batches` | SUPERVISOR/OWNER | Record production batch |
| | GET | `/production-batches` | Authenticated | List production batches |
| | GET | `/production-batches/{id}` | Authenticated | Get production batch details |
| | POST | `/production-batches/{id}/quality-check` | SUPERVISOR/OWNER | Record quality inspection results |
| **Packing** | POST | `/packing-records` | SUPERVISOR/OWNER | Record packed bags & KG weight |
| | GET | `/packing-records` | Authenticated | List packing records |
| **Adjustments**| POST | `/stock-adjustments` | SUPERVISOR/OWNER | Request physical stock adjustment |
| | GET | `/stock-adjustments` | Authenticated | List stock adjustment requests |
| | POST | `/stock-adjustments/{id}/approve` | OWNER | Approve adjustment & update ledger |
| | POST | `/stock-adjustments/{id}/reject` | OWNER | Reject adjustment request |
| **Reports** | GET | `/reports/daily-production` | Authenticated | Daily production summary report |
| | GET | `/reports/monthly-production`| Authenticated | Monthly production summary report |
| | GET | `/reports/size-wise-production` | Authenticated | Size-wise production report |
| | GET | `/reports/worker-wise-work` | OWNER, or a supervisor allowed to pay | Worker productivity report |
| | GET | `/reports/operation-wise-work`| Authenticated | Operation quantities & amounts report |
| | GET | `/reports/inventory` | Authenticated | Component warehouse inventory report |
| | GET | `/reports/worker-held-stock`| Authenticated | Worker-held material balance report |
| | GET | `/reports/packing` | Authenticated | Finished goods packing report |
| | GET | `/reports/daily-workers?day=` | Authenticated | What each worker was given and made on a day; amounts only for people who may pay |
| | GET | `/reports/daily-workers.xlsx?start=&end=` | Authenticated | The same for up to 366 days, as an Excel file |
| | GET | `/reports/monthly-salary.xlsx?month=` | OWNER, or a supervisor allowed to pay | Every worker's salary for a month, as an Excel file |
| | GET | `/reports/worker-earnings` | OWNER, or a supervisor allowed to pay | Worker earnings & payments summary |

---

## 5. Getting Started

### Prerequisites
- Python 3.12+ (or Docker & Docker Compose)
- PostgreSQL (if running locally without Docker)

### Option A: Running with Docker Compose (Recommended for Production)

1. Copy the environment variables:
   ```bash
   cp .env.example .env
   ```
   For production, set `ENVIRONMENT=production`, a private `SECRET_KEY`, your own seed passwords and your website in `CORS_ORIGINS`. The app refuses to start in production with the example values.
2. Start the database and API containers:
   ```bash
   docker-compose up --build -d
   ```
   The first start creates the tables, the two logins and the starting products and rates. Later starts leave your data alone.
3. Open the supervisor app at `http://localhost:8000`, or Swagger UI at `http://localhost:8000/docs`.

---

### Option B: Running Locally

1. Create and activate a Python virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```
3. Configure environment variables in `.env`:
   ```bash
   cp .env.example .env
   ```
4. Run database migrations:
   ```bash
   alembic upgrade head
   ```
5. Seed initial master data:
   ```bash
   python scripts/seed_db.py
   ```
6. Start the API server:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
7. Open interactive documentation:
   - Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
   - ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 6. Seed Credentials

`scripts/seed_db.py` creates one OWNER and one SUPERVISOR account from these `.env` values:

- `FIRST_SUPERUSER_EMAIL` and `FIRST_SUPERUSER_PASSWORD` (OWNER)
- `FIRST_SUPERVISOR_EMAIL` and `FIRST_SUPERVISOR_PASSWORD` (SUPERVISOR)

Set your own passwords before seeding; changing them later in `.env` does not change existing accounts.

### Demo data

To try the app with made-up sample data, run this after `seed_db.py`:
```bash
python scripts/seed_demo.py
```
Every code it adds starts with `DEMO-`. Use a separate test database: the records mix into stock, reports and document numbers, and there is no undo. It refuses to run in production.

### Supervisor app

The app opens in Hinglish. The **English** link at the top, and on the sign-in page, switches the language, and the phone remembers the choice. All wording is in `frontend/src/texts.ts`; translated server errors are in `frontend/src/serverErrors.ts`.

A phone-friendly web app for daily entry lives in `frontend/`. Its own guide is [frontend/README.md](frontend/README.md). It covers daily work, material, production, quality checks, packing, stock, corrections and wages.

Wages (**Paisa**) are for the owner only. In **Account**, under the supervisor's login, the owner can let a supervisor pay workers; that supervisor then sees every worker's wages and can record payments. Each payment shows who recorded it. Only the owner can cancel a wrong payment: it stays in the list, crossed out with the reason, and no longer counts.

Under each worker in **Paisa** there is a monthly slip in totals, which can be sent to the worker on WhatsApp. It opens on the worker's own number if one is saved. Beside it, an Excel file shows that worker's work in the month, in totals and day by day. At the bottom of **Paisa**, one Excel file gives every worker's salary for any of the last twelve months.

The owner's first page is **Aaj** (Today): what needs an answer, the day's production and wages, and the total still to pay. Below that are a chart of the last seven days, a chart of the products made in them, the workers of the day, and how long material will last. A size counts as low when its material covers less than three days, at the pace of the last thirty. The home icon leads back to it.

**Roz ka hisaab** (Daily report), linked from Kaam, Maal and the owner's Aaj, shows for a chosen day what each worker was given and made, what came back, and what they still hold now. Pieces from different types of work are never added up, because the same piece passes through several. Rupees show only to people who may see wages. **Excel download karo** saves one day, or up to 366, as an Excel file with three sheets: material given, work done and a worker summary. At the bottom, everyone can download one worker's work for a month.

Owners can add many workers, materials and products at once under **Factory setup > Excel se jodo**: download the template, fill it in, check it, then save. Import only adds. What is already in the app is left out, and one mistake means nothing is saved. Two workers with the same name are told apart by their phone number.

Owners set the factory up under **Factory setup** on the account page: workers, materials, products with their sizes and the materials for one piece, and types of work with their rates. The page shows what is still missing. Codes are made automatically, and nothing is deleted, only switched off. A new rate applies from its start date, and work already saved keeps its old rate. Enter opening stock under **Stock > Corrections**.

People sign in with a short login name, such as `ram`, or their email. Supervisors can use a 6-digit PIN; owners need at least 8 characters, not only digits. On the account page, behind the person icon at the top, an owner adds supervisors, changes their login names and sets new PINs. Everyone can change their own password there. A new password or PIN signs out that person's other phones.

Supervisors stay signed in for 30 days and owners for 8 hours. After five wrong passwords in a row, that person has to wait 15 minutes.

If an owner forgets their password, set a new one from a computer. The script shows which database it is about to change:
```bash
DATABASE_URL='<database connection string>' python scripts/reset_password.py
```

It needs Node 22.12 or newer, with the backend running on port 8000:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and sign in with a login from the seed credentials above. To open it on a phone on the same Wi-Fi, run `npm run dev -- --host` and use the network address it prints. This is for trying it out; for real use, serve the files from `npm run build` over HTTPS and send `/api` to the backend from the same address.

If the backend is somewhere else, set `API_URL`, for example `API_URL=http://127.0.0.1:9000 npm run dev`.

---

## 7. Running Automated Tests

Run the full pytest test suite:
```bash
pytest -v
```

Run the supervisor app's tests and type check:
```bash
cd frontend && npm test && npm run build
```

SQLite ignores row locks, so the simultaneous-request tests need PostgreSQL and are skipped without it. They use a temporary schema and drop it afterwards:
```bash
TEST_POSTGRES_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/manufacturing_db pytest tests/postgres
```

The test scenarios cover:
- Password hashing & JWT generation/expiration
- Role-based access control (Owner vs Supervisor)
- Product and size master data setup & uniqueness
- Machine processing and segregation workflow
- Single-point inventory posting upon segregation confirmation
- Material issue, stock deduction, and worker balance tracking
- Worker returns, consumption, and scrap accounting
- Worker-wise and Operation-wise daily work entries
- Duplicate work submission prevention
- Historical work rate immutability & worker payments
- Production batch quality inspection constraints
- Bag count and KG weight packing verification
- Stock adjustment request & Owner approval workflow
- Concurrency and negative warehouse stock prevention
- All analytical and operational report endpoints

---

## 8. Automatic Checks and Free Hosting

GitHub Actions (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`. It runs all backend tests including the PostgreSQL ones, checks the migrations, tests and builds the supervisor app, then builds the Docker image, starts it and signs in.

On `main`, that same image is then published to GitHub Container Registry as `ghcr.io/jeetyad07/deepak-inventory-management`, tagged `latest` and with the commit ID.

Render (`render.yaml`) runs the published image and builds nothing itself. GitHub Actions tells it to deploy once every check passes. One free service runs both the API and the supervisor app; the database is a free Neon PostgreSQL.

### First-time setup

1. Push to `main` and wait for the CI run to publish the first image. Then open the package from your GitHub profile's **Packages** tab and, if it is private, set its visibility to **Public** under **Package settings** so Render can download it. The image contains the application code but no passwords.
2. At [neon.com](https://neon.com), create a project in **AWS Asia Pacific (Singapore)**. Turn off connection pooling in the connection dialog and copy the connection string.
3. At [render.com](https://render.com), choose **New > Blueprint** and select the repository. Render asks for:
   - `DATABASE_URL`: the Neon connection string
   - `FIRST_SUPERUSER_EMAIL` and `FIRST_SUPERUSER_PASSWORD`: the owner's login
   - `FIRST_SUPERVISOR_EMAIL` and `FIRST_SUPERVISOR_PASSWORD`: the supervisor's login

   Use new, long passwords. The app refuses to start with the example ones, and changing these settings later does not change existing logins.
4. In the Render service's **Settings**, copy the **Deploy Hook** URL. In the GitHub repository, open **Settings > Secrets and variables > Actions** and save it as a secret named `RENDER_DEPLOY_HOOK_URL`. Until then, images are published but not deployed.
5. For a demo, load the sample data once from your computer. Never do this on the database for real use:
   ```bash
   DATABASE_URL='<Neon connection string>' python scripts/seed_demo.py
   ```

### Free plan limits

- The service sleeps after 15 minutes without visitors, and the next visit then takes about a minute.
- The database holds 1 GB, and stops until the next month if its monthly allowance runs out.
- This is enough for a demo. Before real use, move to a paid plan and set up database backups. Backups run from a separate private repository, which also holds the restore steps; [the design](docs/superpowers/specs/2026-12-25-daily-backup-design.md) explains how.

### Keeping it always on

For 4-5 people a day, stay on Render and Neon and move both to paid plans. Prices were read on 1 January 2027; check them before paying.

1. **Render, $7 a month:** in the `factory-register` service, change the instance type from Free to the cheapest paid one (512 MB). It no longer sleeps. In the same step, change `plan: free` in `render.yaml` to the plan you chose, or the next Blueprint sync can move the service back.
2. **Neon, pay as you go:** move the project to the Launch plan and set its history to 7 days. About $8 a month is an estimate, for 10 active hours a day at the smallest size (0.25 CU).
3. **Backups:** turn on the nightly backup from [the design](docs/superpowers/specs/2026-12-25-daily-backup-design.md) before real wages are entered. An Excel export is not a backup, because it cannot be loaded back.

On Render's free plan, an uptime monitor such as UptimeRobot can keep the app awake by opening `/health` every 5 minutes. That address does not use the database. It uses up to 744 of the 750 free hours a month, so keep only one free service in that Render account.

To start cheaper, do steps 1 and 3 first: the free Neon plan keeps only 6 hours of history, so the nightly backup matters more there. Render's own `onrender.com` address is enough; a domain name is optional.
