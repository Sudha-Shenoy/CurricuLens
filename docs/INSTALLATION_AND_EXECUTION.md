# CurricuLens — Installation and Execution Guide (Windows 11)

## 1. Prerequisites
- **Operating System**: Windows 11 (compatible with Windows 10 / macOS / Linux)
- **Python**: Python 3.10+ (verified on Python 3.14 inside `backend\.venv`)
- **Node.js & npm**: Node.js 18+ (verified on Node v24.13.0)
- **Browser**: Google Chrome / Microsoft Edge (recommended for viewing Recharts dashboards and PDF downloads)

---

## 2. Dependency Installation

Open **Windows PowerShell** in the project root (`C:\Users\sudha\OneDrive\Documents\CurricuLens`):

### A. Backend Virtual Environment & Python Packages
```powershell
cd C:\Users\sudha\OneDrive\Documents\CurricuLens\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(Installed packages include `fastapi`, `uvicorn[standard]`, `python-dotenv`, `python-multipart`, `pymupdf`, `sentence-transformers`, `scikit-learn`, `numpy`, and `reportlab`.)*

### B. Frontend Node Packages
```powershell
cd C:\Users\sudha\OneDrive\Documents\CurricuLens\frontend
npm install
```

---

## 3. Environment Configuration

1. **Backend Environment (`backend\.env`)**:
   Copy `backend\.env.example` (or root `.env.example`) to `backend\.env`:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
   Ensure `PORT=8001` (or match `VITE_API_URL` in `frontend\.env`) and `CORS_ORIGINS` includes `http://localhost:5174,http://127.0.0.1:5174`.

2. **Frontend Environment (`frontend\.env`)**:
   Create `frontend\.env` containing:
   ```env
   VITE_API_URL=http://127.0.0.1:8001
   ```

---

## 4. Running the Application (Exact PowerShell Commands)

### Terminal 1 — Start the FastAPI Backend (Port 8001)
```powershell
cd C:\Users\sudha\OneDrive\Documents\CurricuLens
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
```

### Terminal 2 — Start the React + Vite Frontend (Port 5174)
```powershell
cd C:\Users\sudha\OneDrive\Documents\CurricuLens
npm --prefix frontend run dev -- --port 5174
```

### Verification URLs
- **Web Application**: `http://localhost:5174`
- **Backend Health Check**: `http://127.0.0.1:8001/health`
- **Swagger Interactive API Docs**: `http://127.0.0.1:8001/docs`

---

## 5. Running the Automated Test Suites & Production Build
From the project root (`C:\Users\sudha\OneDrive\Documents\CurricuLens`):
```powershell
backend\.venv\Scripts\python.exe test_stage5_comprehensive.py
backend\.venv\Scripts\python.exe test_stage6_cri.py
backend\.venv\Scripts\python.exe test_stage7_pcra.py
backend\.venv\Scripts\python.exe test_stage8_blooms.py
backend\.venv\Scripts\python.exe test_stage9_integrated_analytics.py
backend\.venv\Scripts\python.exe test_stage10_reports.py
npm --prefix frontend run build
```

---

## 6. Troubleshooting Common Errors

| Issue | Likely Cause | Resolution |
|---|---|---|
| **Frontend shows `API: Disconnected`** | Backend server not running or port mismatch | Verify uvicorn is running on `127.0.0.1:8001` and `frontend\.env` sets `VITE_API_URL=http://127.0.0.1:8001` |
| **CORS blocked in browser** | Frontend port missing from `CORS_ORIGINS` | Add `http://localhost:5174` (or active Vite port) to `backend\.env` `CORS_ORIGINS` and restart uvicorn |
| **`ModuleNotFoundError: No module named 'reportlab'`** | Global Python used instead of `.venv` | Always invoke `backend\.venv\Scripts\python.exe` or activate `.venv` before running |
| **PowerShell `Activate.ps1` execution policy error** | Windows script execution restricted | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `backend\.venv\Scripts\python.exe` directly |
| **Sentence-Transformers slow/offline warning** | HuggingFace hub unreachable offline | `semantic_matcher.py` automatically uses the locally cached `all-MiniLM-L6-v2` weights (`HF_HUB_OFFLINE=1`) or falls back to lexical-semantic similarity |
| **`WinError 10048` port already in use** | Previous uvicorn instance still bound to 8001 | Check `Get-NetTCPConnection -LocalPort 8001` and stop the stale Python process before restarting |
