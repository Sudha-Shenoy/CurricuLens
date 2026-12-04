# CurricuLens — Render Deployment & Persistent Storage Guide

This guide describes how to deploy **CurricuLens** (React + Vite frontend and FastAPI backend) to Render cleanly after completing pre-deployment backup and security hardening.

> **Important:** Set environment variables (`CORS_ORIGINS` and `VITE_API_BASE_URL`) in the Render Dashboard rather than committing deployment URLs or secrets to Git.

---

## 1. Prerequisites
1. Ensure a clean backup exists (`backups/CurricuLens_Project_Backup_*.zip`).
2. Verify all local backend test suites (`test_stage5`..`test_stage11` + `test_stage12_security_and_persistence.py`) and `npm --prefix frontend run build` pass.

---

## 2. Backend Service (Render Python Web Service)
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health` (returns HTTP `200` `{"application":"CurricuLens","status":"running"}`)

### Persistent Disk Configuration (Required)
CurricuLens stores uploaded documents, extracted structures, Stage 5–9 analysis stores, generated PDF reports, and user/session records under `CURRICULENS_DATA_DIR`. Without a persistent disk, Render's ephemeral container filesystem wipes data on restarts/redeploys.
1. Attach a **Render Persistent Disk** to the backend service:
   - **Mount Path:** `/var/data/curriculens`
   - **Recommended Size:** `2 GB` (or larger depending on PDF volume)
2. Set `CURRICULENS_DATA_DIR=/var/data/curriculens` in backend environment variables.

### Backend Environment Variables
| Variable | Value / Description |
|---|---|
| `APP_NAME` | `CurricuLens` |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `ENABLE_API_DOCS` | `false` (hides `/docs` and `/redoc` in production) |
| `ENABLE_NEURAL_EMBEDDINGS` | `false` on 512 MB instances (avoids PyTorch OOM/502; set `true` only with ≥2 GB RAM) |
| `SESSION_TTL_HOURS` | `24` (configurable Bearer token expiration window) |
| `CURRICULENS_DATA_DIR` | `/var/data/curriculens` |
| `CORS_ORIGINS` | Exact comma-separated frontend URL(s), e.g. `https://curriculens.onrender.com` (never `*`) |

---

## 3. Frontend Service (Render Static Site)
- **Root Directory:** `frontend`
- **Build Command:** `npm install && npm run build`
- **Publish Directory:** `dist`
- **Environment Variable:**
  - `VITE_API_BASE_URL`: Exact deployed backend URL (e.g. `https://curriculens-backend.onrender.com`, no trailing slash).

---

## 4. Data Backup & Recovery Procedure
Use [backup_cli.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/backup_cli.py) to create and restore persistent data backups safely without deleting prior archives:

```bash
# Create timestamped data backup + SHA-256 manifest (excludes live session tokens & .env)
python backend/backup_cli.py backup --output-dir backups

# Validate checksums, JSON syntax, and PDF headers and restore safely
python backend/backup_cli.py restore backups/<backup_file>.zip --target-dir /var/data/curriculens
```

Schedule periodic backups (e.g., daily cron or Render shell snapshot) before major scheme uploads or redeployments.

