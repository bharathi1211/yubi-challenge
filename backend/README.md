# Backend — Yubi Bond Pricing Engine

FastAPI backend hosting the REST API, validation layer, and (in subsequent stages) the pure-`Decimal` financial engine and Supabase PostgreSQL persistence.

## Python Virtual Environment Setup (Windows PowerShell)

```powershell
# From the repository root (F:\yubi\yubi-challenge-)
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt
```

## Environment Variables

Copy `backend\.env.example` to `backend\.env` if you need custom settings:

```powershell
Copy-Item backend\.env.example backend\.env
```

## Running the Backend Server

```powershell
# From backend/ or with PYTHONPATH=backend
.\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Verify health endpoint:
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

## Running Backend Tests

```powershell
.\backend\.venv\Scripts\python.exe -m pytest
```
