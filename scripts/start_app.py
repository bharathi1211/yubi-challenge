"""Single-command application launcher for the Yubi Bond Pricing Engine.

Starts both the FastAPI backend (http://127.0.0.1:8000) and the Next.js frontend
(http://localhost:3000) concurrently, keeps both running, prevents duplicate
instances, terminates the sibling process if either fails, and stops both cleanly
on Ctrl+C.
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8000
FRONTEND_HOST = "localhost"
FRONTEND_PORT = 3000

LOCK_FILE = Path(tempfile.gettempdir()) / "yubi_bond_pricing_engine.lock"


def _resolve_python() -> str:
    venv_win = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    venv_posix = BACKEND_DIR / ".venv" / "bin" / "python"
    if venv_win.exists():
        return str(venv_win)
    if venv_posix.exists():
        return str(venv_posix)
    raise RuntimeError(
        "Backend Python virtual environment was not found at backend/.venv. "
        "Create it and install backend/requirements.txt first."
    )


def _resolve_npm() -> str:
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise RuntimeError("npm was not found on PATH. Install Node.js and npm first.")
    return npm_cmd


def _is_port_in_use(host: str, port: int) -> bool:
    for candidate in {host, "127.0.0.1"}:
        try:
            with socket.create_connection((candidate, port), timeout=0.6):
                return True
        except OSError:
            continue
    return False


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in result.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _acquire_lock() -> None:
    if LOCK_FILE.exists():
        try:
            existing_pid = int(LOCK_FILE.read_text(encoding="utf-8").strip())
        except ValueError:
            existing_pid = -1
        if existing_pid != os.getpid() and _is_pid_running(existing_pid):
            raise RuntimeError(
                f"Application launcher is already running (PID {existing_pid}). "
                "Stop the existing instance before starting another."
            )
        LOCK_FILE.unlink(missing_ok=True)

    if _is_port_in_use(BACKEND_HOST, BACKEND_PORT):
        raise RuntimeError(
            f"Port {BACKEND_PORT} is already in use (FastAPI backend may already be running at "
            f"http://{BACKEND_HOST}:{BACKEND_PORT})."
        )
    if _is_port_in_use(FRONTEND_HOST, FRONTEND_PORT):
        raise RuntimeError(
            f"Port {FRONTEND_PORT} is already in use (Next.js frontend may already be running at "
            f"http://{FRONTEND_HOST}:{FRONTEND_PORT})."
        )

    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")


def _release_lock() -> None:
    try:
        if LOCK_FILE.exists() and LOCK_FILE.read_text(encoding="utf-8").strip() == str(os.getpid()):
            LOCK_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _wait_for_http(
    url: str,
    proc: subprocess.Popen[bytes],
    service_name: str,
    timeout_s: float = 45.0,
) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"{service_name} failed during startup and exited with code {proc.returncode}."
            )
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if 200 <= resp.status < 400:
                    return
        except Exception as exc:
            last_err = exc
        time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {service_name} at {url}: {last_err}")


def _stop_process_tree(proc: subprocess.Popen[bytes] | None, name: str) -> None:
    if proc is None:
        return
    if proc.poll() is not None:
        return

    print(f"Stopping {name} (PID {proc.pid})...")
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)


def main() -> int:
    backend_proc: subprocess.Popen[bytes] | None = None
    frontend_proc: subprocess.Popen[bytes] | None = None
    stop_requested = False

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle_signal)

    try:
        _acquire_lock()
        python_exe = _resolve_python()
        npm_exe = _resolve_npm()

        if not (FRONTEND_DIR / "node_modules").exists():
            raise RuntimeError(
                "frontend/node_modules is missing. Run `npm --prefix frontend install` first."
            )

        backend_url = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
        frontend_url = f"http://{FRONTEND_HOST}:{FRONTEND_PORT}"

        print("Starting FastAPI backend...")
        backend_kwargs: dict[str, object] = {"cwd": str(ROOT)}
        if os.name != "nt":
            backend_kwargs["start_new_session"] = True
        backend_proc = subprocess.Popen(
            [
                python_exe,
                "-m",
                "uvicorn",
                "app.main:app",
                "--app-dir",
                "backend",
                "--host",
                BACKEND_HOST,
                "--port",
                str(BACKEND_PORT),
            ],
            **backend_kwargs,  # type: ignore[arg-type]
        )
        _wait_for_http(f"{backend_url}/api/v1/health", backend_proc, "FastAPI backend", timeout_s=30.0)
        print(f"  [OK] FastAPI backend listening at {backend_url}")

        print("Starting Next.js frontend...")
        frontend_env = os.environ.copy()
        frontend_env.setdefault("NEXT_PUBLIC_API_BASE_URL", backend_url)
        frontend_kwargs: dict[str, object] = {"cwd": str(ROOT), "env": frontend_env}
        if os.name != "nt":
            frontend_kwargs["start_new_session"] = True
        frontend_proc = subprocess.Popen(
            [
                npm_exe,
                "--prefix",
                "frontend",
                "run",
                "dev",
                "--",
                "-H",
                FRONTEND_HOST,
                "-p",
                str(FRONTEND_PORT),
            ],
            **frontend_kwargs,  # type: ignore[arg-type]
        )
        _wait_for_http(frontend_url, frontend_proc, "Next.js frontend", timeout_s=45.0)
        print(f"  [OK] Next.js frontend listening at {frontend_url}")

        print("\n=== Yubi Bond Pricing Engine is running ===")
        print(f"  Frontend UI : {frontend_url}")
        print(f"  Backend API : {backend_url}")
        print(f"  API Docs    : {backend_url}/docs")
        print("  Press Ctrl+C to stop both services.\n")

        while not stop_requested:
            if backend_proc.poll() is not None:
                print(
                    f"\n[ERROR] FastAPI backend exited unexpectedly (code {backend_proc.returncode}).",
                    file=sys.stderr,
                )
                return 1
            if frontend_proc.poll() is not None:
                print(
                    f"\n[ERROR] Next.js frontend exited unexpectedly (code {frontend_proc.returncode}).",
                    file=sys.stderr,
                )
                return 1
            time.sleep(0.5)

        return 0
    except KeyboardInterrupt:
        print("\nShutdown requested (Ctrl+C). Stopping services...")
        return 0
    except Exception as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        return 1
    finally:
        _stop_process_tree(frontend_proc, "Next.js frontend")
        _stop_process_tree(backend_proc, "FastAPI backend")
        _release_lock()


if __name__ == "__main__":
    raise SystemExit(main())
