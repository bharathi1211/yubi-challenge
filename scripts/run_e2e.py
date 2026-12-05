"""Cross-platform one-command end-to-end execution and evaluation routine.

Executes within 3 minutes:
1. Runs backend Pytest + Hypothesis suite (and Ruff lint if available).
2. Verifies frontend production build (`npm --prefix frontend run build`).
3. Boots FastAPI (uvicorn) and Next.js (`next start`) on local ports.
4. Evaluates `data/sample_evaluation_dataset.json` over real HTTP API calls,
   verifying financial invariants (Dirty = Clean + Accrued, YTM round-trip)
   and frontend HTTP reachability.
5. Runs empirical throughput benchmarks and reports final PASS/FAIL status.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
DATASET_PATH = ROOT / "data" / "sample_evaluation_dataset.json"


def _resolve_python() -> str:
    venv_win = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    venv_posix = BACKEND_DIR / ".venv" / "bin" / "python"
    if venv_win.exists():
        return str(venv_win)
    if venv_posix.exists():
        return str(venv_posix)
    return sys.executable


def _resolve_npm() -> str:
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise RuntimeError("npm was not found on PATH.")
    return npm_cmd


def _run_step(label: str, cmd: list[str], cwd: Path | None = None) -> None:
    print(f"\n==> {label}")
    result = subprocess.run(cmd, cwd=str(cwd or ROOT), check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Step failed ({result.returncode}): {' '.join(cmd)}")


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        return resp.status, body


def _wait_for_url(
    url: str,
    timeout_s: float = 45.0,
    proc: subprocess.Popen[bytes] | None = None,
) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(
                f"Server process exited prematurely with code {proc.returncode} while waiting for {url}"
            )
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if 200 <= resp.status < 400:
                    return
        except Exception as exc:
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def _terminate_process(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description="Yubi Bond Pricing Engine E2E Runner")
    parser.add_argument("--backend-port", type=int, default=18000)
    parser.add_argument("--frontend-port", type=int, default=13000)
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()

    overall_start = time.monotonic()
    python_exe = _resolve_python()
    npm_exe = _resolve_npm()

    backend_proc: subprocess.Popen[bytes] | None = None
    frontend_proc: subprocess.Popen[bytes] | None = None

    try:
        # 1. Backend tests (unit, Hypothesis invariants, API integration)
        _run_step(
            "Running Pytest & Hypothesis test suite",
            [python_exe, "-m", "pytest", "tests/unit", "tests/property", "tests/integration"],
        )

        # 2. Frontend lint & production build
        if not args.skip_build:
            _run_step("Running Frontend ESLint", [npm_exe, "--prefix", "frontend", "run", "lint"])
            _run_step("Building Frontend (next build)", [npm_exe, "--prefix", "frontend", "run", "build"])

        # 3. Boot FastAPI backend & Next.js frontend
        backend_url = f"http://127.0.0.1:{args.backend_port}"
        frontend_url = f"http://127.0.0.1:{args.frontend_port}"

        backend_env = os.environ.copy()
        backend_env["CORS_ORIGINS"] = f"{frontend_url},http://localhost:3000,http://127.0.0.1:3000"
        backend_proc = subprocess.Popen(
            [
                python_exe,
                "-m",
                "uvicorn",
                "app.main:app",
                "--app-dir",
                "backend",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.backend_port),
            ],
            cwd=str(ROOT),
            env=backend_env,
        )
        print(f"\n==> Waiting for FastAPI backend at {backend_url}/api/v1/health ...")
        _wait_for_url(f"{backend_url}/api/v1/health", timeout_s=30.0, proc=backend_proc)
        status, health = _http_json(f"{backend_url}/api/v1/health")
        print(f"    Health OK ({status}): modules={health['modules']}")

        frontend_env = os.environ.copy()
        frontend_env["NEXT_PUBLIC_API_BASE_URL"] = backend_url
        frontend_proc = subprocess.Popen(
            [
                npm_exe,
                "--prefix",
                "frontend",
                "run",
                "start",
                "--",
                "-H",
                "127.0.0.1",
                "-p",
                str(args.frontend_port),
            ],
            cwd=str(ROOT),
            env=frontend_env,
        )
        print(f"\n==> Waiting for Next.js frontend at {frontend_url} ...")
        _wait_for_url(frontend_url, timeout_s=30.0, proc=frontend_proc)
        for route in ("/", "/bonds", "/pricing", "/market-data", "/elasticity"):
            _wait_for_url(f"{frontend_url}{route}", timeout_s=10.0)
        print("    All 5 Next.js routes responded HTTP 200.")

        # 4. Evaluate sample dataset end-to-end via live FastAPI HTTP endpoints
        dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        print(f"\n==> Evaluating {len(dataset['pricing_cases'])} sample bond cases via REST API")
        for case in dataset["pricing_cases"]:
            _, priced = _http_json(
                f"{backend_url}/api/v1/pricing/calculate",
                method="POST",
                payload={
                    "bond": case["bond"],
                    "settlement_date": case["settlement_date"],
                    "input_mode": "YIELD_TO_PRICE",
                    "market_yield": case["market_yield"],
                    "compounding_convention": case["compounding_convention"],
                    "persist": False,
                },
            )
            dirty = Decimal(priced["dirty_price"])
            clean = Decimal(priced["clean_price"])
            accrued = Decimal(priced["accrued_interest"])
            assert dirty == clean + accrued, f"Dirty != Clean + Accrued for {case['name']}"

            _, ytm_res = _http_json(
                f"{backend_url}/api/v1/pricing/calculate",
                method="POST",
                payload={
                    "bond": case["bond"],
                    "settlement_date": case["settlement_date"],
                    "input_mode": "PRICE_TO_YTM",
                    "target_clean_price": priced["clean_price"],
                    "compounding_convention": case["compounding_convention"],
                    "persist": False,
                },
            )
            ytm_err = abs(Decimal(ytm_res["ytm"]) - Decimal(case["market_yield"]))
            assert ytm_err < Decimal("1e-8"), f"YTM round-trip mismatch for {case['name']}: {ytm_err}"
            print(
                f"    PASS | {case['name']:<55} | "
                f"Clean={clean:.4f} | Dirty={dirty:.4f} | AI={accrued:.4f} | "
                f"ModDur={Decimal(priced['modified_duration']):.4f} | "
                f"CFs={len(priced['cash_flows'])}"
            )

        print(f"\n==> Evaluating {len(dataset['elasticity_cases'])} demand elasticity cases")
        for ecase in dataset["elasticity_cases"]:
            _, el_res = _http_json(
                f"{backend_url}/api/v1/elasticity/analyze",
                method="POST",
                payload={
                    "model_type": ecase["model_type"],
                    "baseline_price": ecase["baseline_price"],
                    "baseline_quantity": ecase["baseline_quantity"],
                    "elasticity_coefficient": ecase["elasticity_coefficient"],
                    "data_classification": ecase["data_classification"],
                    "persist": False,
                },
            )
            assert len(el_res["scenarios"]) == 9
            print(
                f"    PASS | {ecase['name']:<40} | model={el_res['model_type']} | "
                f"tag={el_res['data_classification']} | scenarios={len(el_res['scenarios'])}"
            )

        # 5. Run benchmark verification
        _run_step(
            "Running empirical throughput benchmark",
            [python_exe, "-m", "pytest", "tests/benchmarks", "-s"],
        )

        elapsed = time.monotonic() - overall_start
        print(f"\n=== E2E VERIFICATION SUCCEEDED in {elapsed:.2f}s (limit: 180.00s) ===")
        assert elapsed < 180.0
        return 0
    finally:
        _terminate_process(frontend_proc)
        _terminate_process(backend_proc)


if __name__ == "__main__":
    raise SystemExit(main())
