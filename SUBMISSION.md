# Problem 1 – High-Precision Bond Pricing Engine

**Candidate Name:** Thivya Bharathi S S

**Institution & Roll Identifier:** CEG Anna University | 2022239020

**GitHub Repository Link:** https://github.com/bharathi1211/yubi-challenge

**Target Commit Hash:** e88e01789768ed58943e895f40ed0ef6cc9b794f

## 1. Problem Definition

Construct a deterministic, high-throughput bond pricing engine handling market data provenance, multi-convention day-count fractions, backward-generated cash-flow schedules with stubs, clean/dirty valuation, Yield-to-Maturity (YTM), duration/convexity risk metrics, and price elasticity of demand.

## 2. Solution Approach with Use Case

- Institutional analysts select or register bond term sheets via the Next.js workspace (`/bonds`, `/pricing`).
- Requests pass over REST JSON to FastAPI, which validates inputs as strict decimal strings (rejecting binary floats).
- An isolated pure-Python `Decimal` calculation engine computes schedules, accrued interest, discount factors, YTM, risk sensitivities, and demand scenarios.
- Optional persistence stores requests, results, schedules, market snapshots, and elasticity runs in Supabase PostgreSQL via SQLAlchemy + Alembic.

## 3. User Interface Design

Five responsive Next.js App Router modules share a sidebar shell and live backend health banner:
- **Dashboard (`/`)**: Live FastAPI/DB readiness, registry counts, and market overview.
- **Bond Registry (`/bonds`)**: Searchable term-sheet table, inspector drawer, and validated CRUD modal.
- **Pricing Workspace (`/pricing`)**: Yield-to-Price and Price-to-YTM modes, configurable compounding, full cash-flow schedule, and yield-shift sensitivity grid.
- **Market Data (`/market-data`)**: Provenance-filtered snapshots (`ACTUAL`, `SAMPLE`, `SYNTHETIC`).
- **Demand Elasticity (`/elasticity`)**: Isoelastic and Linear demand curves with SVG chart and synthetic disclaimers.

## 4. System Architecture & Technical Approach

- **Stack**: Next.js 16 (React 19, TypeScript, Tailwind CSS v4), FastAPI, Python 3.13 `Decimal`, SQLAlchemy 2.1, `psycopg` 3, Alembic, Pytest, Hypothesis.
- **Pure Decimal Math**: Internal calculations use `localcontext(prec=34)` and `exp(exponent * ln(base))` without `float` conversion. Storage uses `NUMERIC(24,10)` / `NUMERIC(18,12)` and API payloads emit fixed-point decimal strings.
- **Conventions**: `ACT/ACT_ICMA` (notional period decomposition), `ACT/ACT_ISDA` (365/366 calendar-year split), `ACT/360`, `ACT/365`, `US_30/360` (with Feb EOM), and `30E/360`. Schedules step backward from maturity preserving EOM/leap dates with automatic short front stubs, explicit `first_coupon_date` long stubs, and documented unadjusted payment dates.
- **YTM & Risk**: Safeguarded Newton-Raphson with bisection fallback (`1e-12` tolerance) using analytical derivatives; Macaulay/Modified duration, convexity, central-difference DV01, and `-200..+200` bp repricing grid.
- **Demand Elasticity**: Separate microeconomic module implementing `Q(P) = Q0*(P/P0)^e_d` (Isoelastic) and `max(0, Q0 + e_d*(Q0/P0)*(P - P0))` (Linear), explicitly decoupled from yield duration.

## 5. Invariants, Concurrency & Edge Conditions

Verified by 32 Pytest + Hypothesis property tests:
- Exact identity `dirty_price == clean_price + accrued_interest` at internal 34-digit and quantized 10-dp precision.
- Zero-coupon bonds emit 1 cash flow, zero coupons, and zero accrued interest; settlement on coupon dates yields zero accrued interest.
- Strictly increasing cash-flow dates after settlement; strict negative yield monotonicity (`y2 > y1 => P(y2) < P(y1)`).
- YTM round-trip recovery within `< 1e-8`; deterministic outputs across repeated calls.
- Edge cases: leap-year EOM (`2024-02-29` to `2028-02-29`), short/long front stubs, negative yields above `-m`, binary float rejection (`422`), and honest `503` when `DATABASE_URL` is unconfigured. Engine state is immutable and stateless for concurrent FastAPI workers; PgBouncer compatibility sets `prepare_threshold=None`.

## 6. Empirical Benchmarks & Performance Metrics

Measured on Windows 11, Python 3.13.5, `prec=34` Decimal context (`tests/benchmarks/test_throughput_benchmark.py`, `n=300` mixed 5–14y annual/semi-annual/quarterly/monthly bonds across all 6 day-count conventions):
- **Throughput**: `97.6 bonds/sec`
- **Single-bond full valuation + 10-point sensitivity latency**: `p50 = 5.80 ms`, `p95 = 36.20 ms`, `p99 = 43.79 ms`
- **YTM solver latency**: `p50 = 2.91 ms`
- **Peak traced engine memory**: `173.8 KB`
- **End-to-end execution (`scripts/run_e2e.py`)**: `23.51 s` (well below the 180 s limit).

## 7. Trade-Off Analysis & Scalability Limits

Pure 34-digit `Decimal` trades ~10–30× raw speed versus IEEE-754 `float64`/NumPy for exact decimal reproducibility free of binary rounding drift. Caching `schedule_rows` and `ln(1+y/m)` across DV01 and sensitivity shocks improved throughput ~7.4× (`13.2` to `97.6 bonds/s`). At 10× scale, single-process Python CPU becomes the bottleneck; remediation includes multiprocessing/worker pools, pre-caching immutable bond schedules in Redis, and PostgreSQL read replicas with batch `COPY`/bulk inserts.

## 8. AI Assistance Audit Log (Mandatory)

**AI tools utilised:**
- ChatGPT
- Google Antigravity

**AI-generated issue, technical diagnosis and correction:**
1. **34-digit vs. 28-digit Decimal context mismatch**: Initial engine calculations ran inside `localcontext(prec=34)`, while callers checking `dirty == clean + accrued` used Python's default 28-digit context, triggering `4.05e-25` precision drift in Pytest/Hypothesis. Corrected by enforcing `INTERNAL_PRECISION` context in exact assertions and computing quantized API clean price as `quantize(dirty) - quantize(accrued)`.
2. **`pydantic-settings` v2 `CORS_ORIGINS` crash**: Typing `cors_origins: list[str]` caused `EnvSettingsSource` to run `json.loads()` on comma-separated env strings before the custom validator, crashing `uvicorn` startup during E2E testing. Fixed using `Annotated[list[str], NoDecode]` and added a regression test.
3. **React 19 effect lint violation**: Synchronous `setState` inside an `useEffect` helper in `BackendHealthContext.tsx` failed ESLint (`react-hooks/set-state-in-effect`); refactored to async promise callbacks with abort guards.
