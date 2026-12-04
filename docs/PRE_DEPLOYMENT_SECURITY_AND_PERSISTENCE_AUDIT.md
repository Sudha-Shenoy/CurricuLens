# CurricuLens — Pre-Deployment Backup, Security & Persistent Storage Audit

**Audit Date:** 2026-12-04  
**Project Directory:** `C:\Users\sudha\OneDrive\Documents\CurricuLens`  
**Status:** Pre-Deployment Hardened & Verified Locally (Not Deployed)

---

## 1. Backup Location and Contents

Two timestamped archives and SHA-256 manifests were created inside `backups/` (and prior reports/data files remain untouched):

1. **Pre-Modification Full Project Backup:**
   - **Archive:** `backups/CurricuLens_Project_Backup_20261204_071957.zip` (`10,241,832` bytes)
   - **Manifest:** `backups/CurricuLens_Project_Backup_20261204_071957_manifest.json` (`182,008` bytes; `952` included files, `24` excluded entries)
   - **Included:** Frontend source & config, backend source & services, test suites (`test_stage*.py`), documentation (`docs/`), `.env.example` templates, sample syllabus PDFs (`test_data/`), persisted JSON stores (`sessions/`, `comparisons/`, `cri/`, `pcra/`, `blooms/`), and generated PDF reports (`reports/`).
   - **Excluded:** `node_modules/`, `.venv/`, `__pycache__/`, `.git/`, `dist/`, `.vite/`, `backups/`, `scratch/`, `scratch_*.py`, `_stage*` temp dirs, `*.pyc`, `*.tmp`, `*.log`, actual `.env` files, `backend/data/auth/sessions.json`, and `backend/data/auth/users.json` (never exporting secrets, passwords, or Bearer tokens).

2. **Post-Hardening Persistent Data Backup (`backend/backup_cli.py backup`):**
   - **Archive:** `backups/CurricuLens_Data_Backup_20261204_075935_a70235.zip` (`10,180,498` bytes)
   - **Manifest:** `backups/CurricuLens_Data_Backup_20261204_075935_a70235_manifest.json` (`184,367` bytes; `878` included files across persistent stores)

---

## 2. Restoration Procedure

1. **Verify Manifest Checksums & Restore Persistent Data (`backend/backup_cli.py restore`):**
   ```bash
   backend\.venv\Scripts\python.exe backend\backup_cli.py restore backups\CurricuLens_Data_Backup_20261204_075935_a70235.zip
   ```
   To restore to a mounted deployment volume:
   ```bash
   python backend/backup_cli.py restore backups/<archive>.zip --target-dir /var/data/curriculens
   ```
2. **How Safety Validation Works:**
   - Rejects absolute paths or `..` Zip-Slip entries in the archive.
   - Stages extracted files in a temporary directory first, checks SHA-256 checksums against `*_manifest.json`, validates every `.json` via `json.load(...)`, and validates every `.pdf` header (`%PDF-`) and page structure via PyMuPDF before atomically committing files (`atomic_write_bytes`) and clearing in-memory caches.
   - Older backup archives are never automatically deleted.
3. **Full Project Recovery:** Extract `CurricuLens_Project_Backup_20261204_071957.zip` to a clean directory, recreate `backend/.venv` (`pip install -r backend/requirements.txt`), install frontend packages (`npm --prefix frontend install`), and copy `.env.example` templates into local `.env` files.

---

## 3. API Endpoints Protected

All operational API routers enforce Bearer token authentication via FastAPI router-level dependency `Depends(require_authenticated_user)` in [auth_guard.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/auth_guard.py):

| Route Prefix | Endpoints Protected | Protection Applied |
|---|---|---|
| `/api/upload`, `/api/upload/multiple` | `POST /api/upload`, `POST /api/upload/multiple` | `401` if unauthenticated; stamps `owner_user_id`; validates `.pdf`, `%PDF-`, encryption, size limits |
| `/api/documents` | `GET /api/documents`, `GET /api/documents/{doc_id}` | `401` unauthenticated; `400` traversal ID; `403` non-owner; scoped list |
| `/api/structure` | `POST /api/structure/multiple`, `POST /api/structure/{doc_id}` | `401` unauthenticated; `400` traversal ID; `403` non-owner |
| `/api/compare` | `POST /api/compare`, `GET /api/compare`, `GET /api/compare/{id}`, `POST /api/compare/{id}/review` | `401` unauthenticated; `400` invalid ID; `403` non-owner via `assert_pair_record_access` |
| `/api/cri` | `GET /framework`, `POST /analyze`, `POST /compare`, `GET /list`, `GET /{id}` | `401` unauthenticated; `400` invalid ID; `403` non-owner |
| `/api/pcra` | `GET /framework`, `POST /analyze`, `POST /compare`, `PATCH /{id}/risks/{rid}/status`, `GET /list`, `GET /{id}` | `401` unauthenticated; `400` invalid ID; `403` non-owner |
| `/api/blooms` | `GET /framework`, `POST /analyze`, `POST /compare`, `GET /analysis/{id}`, `GET /comparison/{cid}`, `GET /list`, `PATCH /review/{id}/{oid}` | `401` unauthenticated; `400` invalid ID; `403` non-owner |
| `/api/analytics` | `GET /api/analytics/overview`, `POST /api/analytics/analyze` | `401` unauthenticated; `400` invalid ID; `403` non-owner; propagates owner onto derived caches |
| `/api/reports` | `POST /generate`, `GET /download/{id}`, `GET /list` | `401` unauthenticated; `404` traversal; `403` non-owner on download; scoped list |

**Public Endpoints:** `GET /`, `GET /health`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` (`GET /api/auth/me` requires Bearer token and returns `401` when missing/invalid/expired).

---

## 4. Authentication Implementation Details

- **Password Hashing ([auth_service.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/auth_service.py)):** `PBKDF2-HMAC-SHA256` with `200,000` iterations, random 16-byte salt per user (`secrets.token_bytes(16)`), verified with constant-time `hmac.compare_digest`. Enforces email regex, 8–128 character password bounds with letter + digit requirements.
- **Session Tokens:** Cryptographically random 32-byte URL-safe tokens (`secrets.token_urlsafe(32)`) persisted under `AUTH_DIR/sessions.json` with configurable expiration (`SESSION_TTL_HOURS`, default `24` hours) and immediate revocation via `/api/auth/logout`.
- **Frontend Token & 401 Handling ([api.js](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/frontend/src/services/api.js), [App.jsx](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/frontend/src/App.jsx)):** Centralized `authorizedFetch` attaches `Authorization: Bearer <token>` on all protected requests. Any HTTP `401` response clears `localStorage` (`curriculens_auth_token`) and dispatches `curriculens:unauthorized` to return cleanly to [AuthPage.jsx](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/frontend/src/components/AuthPage.jsx) with a session notice.

---

## 5. Storage Architecture

Persistent storage root is centralized in [config.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/config.py) and [storage_utils.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/storage_utils.py):

- **Root Resolution:** Reads `CURRICULENS_DATA_DIR` (defaults to `backend/data/` locally; configured to `/var/data/curriculens` in deployment), auto-creating all subdirectories without hardcoded Windows paths.
- **Subdirectories Under `CURRICULENS_DATA_DIR`:**
  - `uploads/` — raw uploaded syllabus PDF binaries (`{doc_id}.pdf`)
  - `sessions/` — extracted PDF text, metadata, and parsed syllabus structures (`{doc_id}.json`)
  - `comparisons/` — Stage 5 semantic comparison records (`{comp_id}.json`)
  - `cri/` — Stage 6 single and comparative CRI evaluations
  - `pcra/` — Stage 7 risk scans, review updates, and lifecycle comparisons
  - `blooms/` — Stage 8 CO classifications, faculty review overrides, and comparisons
  - `reports/` — Stage 10 generated ReportLab PDFs and `_reports_index.json`
  - `auth/` — `users.json` (salted PBKDF2 hashes) and `sessions.json` (active Bearer sessions)
- **Atomic Integrity:** All JSON and binary writes use thread-locked `RLock` synchronization + sibling temp file + `flush()` + `os.fsync()` + `os.replace()`. Corrupted JSON reads warn using filename only and return `None` without fabricating zero values.

---

## 6. Environment Variables Required

Configured via `.env.example`, `backend/.env.example`, and `frontend/.env.example`:

- **Backend:** `APP_NAME`, `APP_ENV` (`development` | `production`), `DEBUG` (`false` in production), `ENABLE_API_DOCS` (`false` in production), `HOST`, `PORT`, `SESSION_TTL_HOURS` (`24`), `CURRICULENS_DATA_DIR`, `CORS_ORIGINS` (comma-separated explicit URLs; wildcards `*` are stripped).
- **Frontend:** `VITE_API_URL` (backend base URL at build time).

---

## 7. Persistent Disk Configuration Instructions

For Render backend deployment ([render.yaml](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/render.yaml), [DEPLOYMENT_GUIDE.md](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/docs/DEPLOYMENT_GUIDE.md)):
1. Attach a Render **Persistent Disk** to the FastAPI web service at mount path `/var/data/curriculens` (minimum `2 GB` recommended).
2. Set `CURRICULENS_DATA_DIR=/var/data/curriculens`.
3. Keep Uvicorn on a single worker process unless backing stores are migrated to an external database so in-memory caches stay synchronized with disk writes.

---

## 8. Security Improvements Implemented

- Mandatory Bearer authentication (`401`) on all upload, structuring, comparison, CRI, PCRA, Bloom's, analytics, document, and report routes.
- Per-user ownership tagging (`owner_user_id`) on newly uploaded documents, derived analytics/comparisons, and generated PDF reports (`403` cross-user isolation + filtered listing endpoints).
- Strict identifier regex validation (`^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$`) + `.resolve().is_relative_to(...)` containment on every store & report download path to block traversal.
- Security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`) in [main.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/main.py).
- Environment-driven explicit CORS origins (no unrestricted wildcard `*` with credentials) and configurable disabling of `/docs` & `/redoc` in production (`ENABLE_API_DOCS=false`).

---

## 9. Tests Executed (Post-Final-Edit Results)

All 8 backend automated suites (`91 / 91` checks) passed with `0` failures and `0` skipped tests:

| Test Suite | Tests Run | Passed | Failed |
|---|---:|---:|---:|
| `test_stage5_comprehensive.py` | 19 scenarios | 19 | 0 |
| `test_stage6_cri.py` | 15 tests | 15 | 0 |
| `test_stage7_pcra.py` | 18 tests | 18 | 0 |
| `test_stage8_blooms.py` | 16 tests | 16 | 0 |
| `test_stage9_integrated_analytics.py` | 5 tests | 5 | 0 |
| `test_stage10_reports.py` | 5 tests | 5 | 0 |
| `test_stage11_auth_and_persistence.py` | 5 tests | 5 | 0 |
| `test_stage12_security_and_persistence.py` | 8 tests | 8 | 0 |
| **Total Backend Automated Checks** | **91 suites/cases (19 + 72)** | **91** | **0** |

**Additional Live & CLI Verifications:**
- **Browser E2E UI & Auth Verification (`e2e_verify_ui.cjs` in headless Chrome against live `localhost:5174` & `127.0.0.1:8001`):** Passed registration, Overview/Modules/Architecture separate page navigation, duplicate `.main-tab-bar` removal (`0`), 2-PDF upload, comparison, CRI, PCRA, Bloom's, Integrated Analytics, PDF report generation & download UI, mobile drawer, logout/re-login, and expired/tampered token HTTP `401` redirect to Login with zero app errors and zero `5xx` responses.
- **Persistent Data Backup CLI (`backend/backup_cli.py backup`):** Passed (`CurricuLens_Data_Backup_20261204_075935_a70235.zip`, `878` files, `10,180,498` bytes).

---

## 10. Frontend Production Build Result

Command: `npm --prefix frontend run build`
- **Status:** Passed (`vite build`)
- **Result:** `2,116` modules transformed in `22.93s` (`dist/index.html`, `dist/assets/index-du6hRzHB.css`, `dist/assets/index-DWTzTY2W.js`).

---

## 11. Remaining Limitations & Known Security Risks

1. **Legacy Fixture Documents Without Owner (`owner_user_id: None`):** Pre-existing shared documents in `backend/data/sessions/` (such as `doc_2024_test` and `doc_2026_test`) remain accessible to any authenticated user so backward compatibility and sample evaluation fixtures keep working. Newly uploaded documents and all generated PDF reports strictly enforce `owner_user_id` isolation.
2. **Local JSON Persistence & Single-Worker Assumption:** Stores (`users.json`, `sessions.json`, document/analytics JSONs) use file-backed locks + in-memory process caches suited to single-instance FastAPI deployment on a mounted disk; horizontal multi-worker scaling (`--workers > 1`) or multi-container replicas would require migrating stores to PostgreSQL/Redis.
3. **Browser Token Storage (`localStorage`) & No Auth Rate Limiting:** Bearer tokens are persisted in browser `localStorage` rather than `HttpOnly` `Secure` cookies (mitigated by strict CORS + zero raw HTML injection, though vulnerable if an XSS vector were ever introduced), and login/register endpoints do not include per-IP throttling/CAPTCHA.
4. **Offline Font Notice:** Google Fonts `<link>` tags in `frontend/index.html` fail DNS resolution cleanly in offline environments, falling back to OS system fonts.

---

## 12. Exact Commands to Run Locally

1. **Start Backend:**
   ```bash
   backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
   ```
2. **Start Frontend:**
   ```bash
   npm --prefix frontend run dev -- --port 5174
   ```
3. **Build Frontend Production Bundle:**
   ```bash
   npm --prefix frontend run build
   ```
4. **Run Data Backup / Restore:**
   ```bash
   backend\.venv\Scripts\python.exe backend\backup_cli.py backup --output-dir backups
   ```

---

## 13. Exact Next Steps for Render Deployment

1. Push the repository (`.env` files, `backups/`, `node_modules/`, and `backend/data/` runtime data remain excluded via `.gitignore`).
2. Import [render.yaml](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/render.yaml) (or create the Backend Web Service + Frontend Static Site manually) in the Render Dashboard.
3. Attach the **Render Persistent Disk** at `/var/data/curriculens` on `curriculens-backend` (`CURRICULENS_DATA_DIR=/var/data/curriculens`).
4. Deploy `curriculens-backend` first (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`), note its HTTPS URL, and set `VITE_API_URL` on `curriculens-frontend`.
5. Deploy `curriculens-frontend` (`npm install && npm run build`, publish `dist`), note its HTTPS URL, and set `CORS_ORIGINS` on `curriculens-backend` to that exact frontend origin.
6. Verify `/health` returns `200`, test registration/upload/analysis/PDF export, and run an initial backup on the Render persistent disk via `python backend/backup_cli.py backup`.
