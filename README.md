# CurricuLens

> **AI-Powered Curriculum Intelligence & Syllabus Evaluation System**
> MCA Final-Year Capstone Project (Stages 1–10 Complete & Verified)

---

## 1. Project Introduction

**CurricuLens** is a modular full-stack academic analytics platform that automates the extraction, structuring, semantic cross-version comparison, structural readiness assessment, rule-based risk evaluation, Revised Bloom's Taxonomy learning outcome classification, integrated executive analytics, and PDF report export for university syllabus documents.

Designed to assist departmental faculty and Boards of Studies as an **advisory decision-support system**, CurricuLens preserves PDF source-page traceability across all stages and distinguishes measured structural counts from project-defined heuristic indicators.

---

## 2. Key Features (Stages 1–10)

- **Multi-PDF Ingestion & Validation (Stages 1–3)**: Batch upload (`.pdf`, max 15 MB/file), `%PDF-` magic-header validation, encryption/corruption checks, and page-level text extraction via PyMuPDF (`pymupdf`), with scanned-PDF detection.
- **Academic Syllabus Structuring (Stage 4)**: Multi-pass parser extracting 8 institutional metadata fields, subjects, credits, CIE/SEE marks, units, topics (preserving technical terms like `B-Trees`), and Course Outcomes (`COs`) with PDF page references.
- **Semantic Syllabus Comparison Engine (Stage 5)**: Canonical subject alignment (preventing coincidental code collisions like `MMC102` vs `1MMC102` while mapping `MMC103 → 1MMC102` and `MMC104 → 1MMC105`) + dense `all-MiniLM-L6-v2` cosine similarity topic matching (`unchanged`, `modified`, `added`, `removed`, `needs_review`) and manual review workflow.
- **Curriculum Readiness Index — CRI (Stage 6)**: Proposed project-specific 6-dimension weighted readiness index (`0–100`) with dynamic weight renormalization, custom weight sliders, Recharts Radar/Bar charts, and version comparison.
- **Predictive Curriculum Risk Assessment — PCRA (Stage 7)**: Deterministic rule-based vulnerability prototype (`Risk Score = Likelihood × Impact × 4`) across 6 risk categories with reconciled multi-version lifecycle accounting and separation of confirmed risks vs. unconfirmed boilerplate flags.
- **Bloom's Taxonomy Outcome Evaluation (Stage 8)**: Contextual verb-object classification across Revised Bloom's Levels (`L1 Remember` to `L6 Create`), LOTS vs. HOTS proportions, outcome quality rubrics, ambiguity detection, and faculty review overrides.
- **Integrated Analytics Dashboard (Stage 9)**: Consolidated executive view uniting Stage 5–8 results into 8 KPI cards, interactive charts, curriculum evolution synthesis, and direct navigation to/from all detailed dashboards—never fabricating missing metrics.
- **Comprehensive PDF Report Generation (Stage 10)**: ReportLab multi-chapter academic PDF export featuring Cover Page, Table of Contents, Executive Summary, Document Inventory, Stage 5–9 sections with vector charts, Methodology & Limitations, and Source Page Appendix—supporting complete or selective-module downloads (`application/pdf`).

---

## 3. UI & Dashboard Views (Screenshots Overview)

Run the application locally (`http://localhost:5174`) to capture live demonstration screenshots of:
1. **Syllabus Upload & Academic Structure Inspector**: Multi-PDF dropzone, structured subject cards, unit/topic/CO breakdown, and raw page viewer.
2. **Integrated Analytics Dashboard (Stage 9)**: 8 cross-stage KPI cards, Stage 5–8 visual previews, and module availability matrix.
3. **Semantic Comparison Workspace (Stage 5)**: Canonical subject crosswalk, topic diffs with similarity scores, and manual review actions.
4. **Curriculum Readiness Index (Stage 6)**: Circular score gauge, 6-dimension radar overlay, and weight tuner modal.
5. **Predictive Curriculum Risk Assessment (Stage 7)**: Risk severity breakdown, lifecycle reconciliation (`576 → 132` confirmed pts, `-77.1%`), and evidence-cited register.
6. **Bloom's Taxonomy Dashboard (Stage 8)**: 6-level distribution bar chart, LOTS/HOTS split (`76.0% → 87.5%`), and CO faculty review modal.
7. **PDF Report Generator (Stage 10)**: Custom cover metadata form, selective module checkboxes, and binary PDF download summary.

*(Note: No pre-captured screenshot image files are committed in the repository.)*

---

## 4. Technology Stack

- **Frontend**: React 18.3, Vite 5.3, JavaScript (ES6+), Recharts 2.12, Lucide React 0.395, Modular CSS3 (`App.css`).
- **Backend**: Python 3.14 (3.10+ supported), FastAPI, Uvicorn ASGI, Pydantic, Python-dotenv.
- **Document & NLP Pipeline**: PyMuPDF (`pymupdf`), `sentence-transformers` (`all-MiniLM-L6-v2`), `scikit-learn`, `numpy`, ReportLab (`reportlab` 5.1.3).
- **Persistence**: File-backed JSON stores and local PDF storage under `backend/data/`.

---

## 5. Setup & Local Execution (Windows 11 PowerShell)

See [docs/INSTALLATION_AND_EXECUTION.md](docs/INSTALLATION_AND_EXECUTION.md) for detailed instructions.

### Quick Start
```powershell
# 1. Backend setup (once)
cd C:\Users\sudha\OneDrive\Documents\CurricuLens\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env

# 2. Frontend setup (once)
cd C:\Users\sudha\OneDrive\Documents\CurricuLens\frontend
npm install
Copy-Item .env.example .env

# 3. Start Backend (Terminal 1, from project root)
cd C:\Users\sudha\OneDrive\Documents\CurricuLens
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001

# 4. Start Frontend (Terminal 2, from project root)
cd C:\Users\sudha\OneDrive\Documents\CurricuLens
npm --prefix frontend run dev -- --port 5174
```

Open `http://localhost:5174` in Chrome/Edge (Swagger API docs: `http://127.0.0.1:8001/docs`).

---

## 6. Automated Verification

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

## 7. Separate Frontend & Backend Deployment Notes

If deploying CurricuLens beyond a single local machine:

### Backend (FastAPI + Uvicorn / Gunicorn)
- Deploy `backend/` to a Python 3.10+ container/VM (e.g., Docker, Render, Railway, Cloud Run).
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set `CORS_ORIGINS` in environment variables to the exact deployed frontend HTTPS origin(s).
- Pre-cache or bundle `sentence-transformers/all-MiniLM-L6-v2` in the container image (or ensure outbound HuggingFace download access on cold start).

### Frontend (React + Vite Static Bundle)
- Set `VITE_API_URL` at build time to the public HTTPS URL of the FastAPI backend.
- Build static assets via `npm --prefix frontend run build` and host `frontend/dist/` on Vercel, Netlify, Cloudflare Pages, or Nginx.

### Cloud Deployment Refactoring Prerequisite (Local Storage Caveat)
- CurricuLens currently persists uploaded sessions, Stage 5–8 JSON analyses, and Stage 10 generated PDFs to **local disk paths** (`backend/data/{sessions,comparisons,cri,pcra,blooms,reports}`) resolved relative to `BASE_DIR`.
- Ephemeral container filesystems (e.g., standard serverless containers) wipe local files on restart/scale-out. Before multi-user cloud production deployment, replace the `*_store.py` local JSON readers/writers with a persistent database (e.g., PostgreSQL/MongoDB) and object storage (e.g., S3/GCS) for generated PDFs.

---

## 8. Limitations & Academic Integrity
- **Advisory Decision Support Only**: CurricuLens does **not** issue official VTU, NBA, or NAAC accreditation rulings.
- **Heuristics vs. Ground Truth**: CRI, PCRA risk scores, and Bloom's cognitive levels are analytical heuristics over syllabus text; higher numerical scores do not automatically prove superior teaching quality or student attainment.
- **No Built-In OCR**: Scanned image-only PDFs are flagged (`ocr_required: true`) and rejected from semantic comparison until OCR is applied externally.

---

## 9. Documentation Index
- [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
- [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md)
- [docs/MODULE_DOCUMENTATION.md](docs/MODULE_DOCUMENTATION.md)
- [docs/INSTALLATION_AND_EXECUTION.md](docs/INSTALLATION_AND_EXECUTION.md)
- [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md)
- [docs/VIVA_PREPARATION.md](docs/VIVA_PREPARATION.md)
- [CURRICULENS_FINAL_PROJECT_AUDIT.md](CURRICULENS_FINAL_PROJECT_AUDIT.md)
