# Yubi Engineering Campus Challenge
## Problem 1 – High-Precision Bond Pricing Engine

A deterministic, high-precision fixed-income analytics application built with **Next.js (TypeScript / Tailwind CSS)**, **FastAPI (Python)**, pure **Python `Decimal`** arithmetic, and **Supabase PostgreSQL (SQLAlchemy + psycopg + Alembic)**.

---

### 1. Run the Application (One Command)

To **start the live Yubi Bond Pricing Engine application** (FastAPI backend + Next.js frontend simultaneously) on **Windows (PowerShell)**:

```powershell
.\backend\.venv\Scripts\python.exe scripts\start_app.py
```

This command launches the **actual interactive web application** (not just tests):
- **Frontend UI**: `http://localhost:3000`
- **Backend API**: `http://127.0.0.1:8000` (OpenAPI docs at `http://127.0.0.1:8000/docs`)
- Press **Ctrl+C** to gracefully stop both services.

---

### 2. End-to-End Evaluation & Benchmarks (Submission Routine)

To run the automated end-to-end evaluation suite on sample data (tests, production build, live API verification, and benchmarks within 3 minutes):

On **Windows (PowerShell)**:

```powershell
.\backend\.venv\Scripts\python.exe scripts\run_e2e.py
```

On **macOS / Linux** (with `make` and activated environment):

```bash
make run
```

`scripts/run_e2e.py` runs the Pytest + Hypothesis suite, lints and builds the Next.js production bundle, boots temporary evaluation servers, evaluates all sample & adversarial bond cases in [data/sample_evaluation_dataset.json](data/sample_evaluation_dataset.json) over live HTTP requests, verifies financial invariants, and executes the empirical throughput benchmark.

---

### 3. Architecture & Financial Conventions

`Next.js Frontend -> FastAPI REST API -> Pure Decimal Financial Engine -> Supabase PostgreSQL`

- **Pure Decimal Engine (`backend/app/engine/`)**: Zero database, HTTP, or binary `float` dependencies. Uses 34-digit internal `Decimal` precision (`localcontext`) and pure-`Decimal` `exp`/`ln` power evaluation, with separate 10-dp storage quantization (`NUMERIC(24,10)`) and exact decimal-string API serialization.
- **Day-Count Conventions**: `ACT/ACT_ICMA`, `ACT/ACT_ISDA`, `ACT/360`, `ACT/365`, `US_30/360` (with February EOM rules), and `30E/360`.
- **Schedules & Stubs**: Generated backward from `maturity_date` preserving EOM and leap-year boundaries, supporting regular periods, automatic short front stubs, explicit long front stubs (`first_coupon_date`), zero-coupon bonds, and unadjusted payment dates (documented baseline limitation).
- **Pricing, YTM & Risk**: Accrued interest, clean/dirty price, safeguarded Newton-Raphson + bisection YTM solver, Macaulay/Modified duration, convexity, DV01, and parallel yield-shift sensitivity (`-200` to `+200` bps) with configurable compounding (`PERIODIC`, `ANNUAL`, `SEMI_ANNUAL`, `QUARTERLY`, `MONTHLY`, `CONTINUOUS`).
- **Price Elasticity of Demand (`elasticity.py`)**: Separate microeconomic module implementing `ISOELASTIC` and `LINEAR` demand curves with explicit `SYNTHETIC` provenance tags.

---

### 4. Setup & Local Development

#### A. Backend Setup

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\pip.exe install -r backend\requirements-dev.txt
Copy-Item backend\.env.example backend\.env
```

Start FastAPI:

```powershell
.\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

#### B. Supabase PostgreSQL Setup (Optional for Stateless Pricing, Required for Persistence)

1. Copy your Supabase PostgreSQL connection URI into `backend/.env`:
   ```env
   DATABASE_URL="postgresql+psycopg://postgres:<password>@<host>:5432/postgres"
   ```
2. Apply Alembic migrations:
   ```powershell
   .\backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   ```
3. Run PostgreSQL integration tests (never substitutes SQLite):
   ```powershell
   $env:TEST_DATABASE_URL="postgresql+psycopg://postgres:<password>@<host>:5432/postgres"
   .\backend\.venv\Scripts\python.exe -m pytest tests\integration\test_database_postgres.py
   ```

*(If `DATABASE_URL` is unset, `/api/v1/health` and `/api/v1/dashboard/summary` honestly report `not_configured`, persistence endpoints return HTTP `503`, and stateless pricing/elasticity endpoints remain fully operational.)*

#### C. Frontend Setup

```powershell
Copy-Item frontend\.env.example frontend\.env.local
npm --prefix frontend install
npm --prefix frontend run dev
```

Open `http://localhost:3000`.

---

### 5. Testing & Benchmarks

- **Full test suite**: `.\backend\.venv\Scripts\python.exe -m pytest`
- **Benchmarks**: `.\backend\.venv\Scripts\python.exe -m pytest tests\benchmarks -s`
- **Backend lint**: `.\backend\.venv\Scripts\ruff.exe check backend tests scripts`
- **Frontend lint & build**: `npm --prefix frontend run lint` and `npm --prefix frontend run build`

All project dependencies are strictly pinned in `backend/requirements.txt`, `backend/requirements-dev.txt`, and `frontend/package-lock.json`.
