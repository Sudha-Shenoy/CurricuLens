# CurricuLens — System Architecture

## 1. High-Level Architectural Overview
CurricuLens follows a clean, decoupled **Client–Server REST Architecture**:

```
+-------------------------------------------------------------------------+
|                    FRONTEND (React 18 + Vite 5 + Recharts)              |
|  - SyllabusUpload (Ingestion, Structure Viewer, Tab Router)             |
|  - ComparisonWorkspace (Stage 5)                                        |
|  - CurriculumReadinessDashboard (Stage 6 CRI)                           |
|  - CurriculumRiskDashboard (Stage 7 PCRA)                               |
|  - BloomsTaxonomyDashboard (Stage 8 Bloom's)                            |
|  - IntegratedAnalyticsDashboard (Stage 9 Unified Overview)              |
|  - ReportGenerator (Stage 10 PDF Export UI)                             |
+------------------------------------+------------------------------------+
                                     | HTTP / JSON + Multipart + PDF Binary
                                     | (`frontend/src/services/api.js`)
                                     v
+-------------------------------------------------------------------------+
|                BACKEND (FastAPI + Uvicorn + Python 3.14)                |
|  Routes (`backend/app/routes/`):                                        |
|   - health.py (/health, /)          - upload.py (/api/upload*)          |
|   - structure.py (/api/structure*)  - comparison.py (/api/compare*)     |
|   - cri.py (/api/cri*)              - pcra.py (/api/pcra*)              |
|   - blooms.py (/api/blooms*)        - analytics.py (/api/analytics*)    |
|   - reports.py (/api/reports*)                                          |
+------------------------------------+------------------------------------+
                                     |
          +--------------------------+--------------------------+
          v                          v                          v
+--------------------+   +-----------------------+   +--------------------+
| Document & NLP     |   | Evaluation Engines    |   | Export & Stores    |
| - pdf_service.py   |   | - cri_service.py      |   | - report_service.py|
| - syllabus_parser  |   | - pcra_service.py     |   |   (ReportLab PDF)  |
| - semantic_matcher |   | - blooms_service.py   |   | - document_store   |
|   (all-MiniLM-     |   | - analytics_service   |   | - comparison_store |
|    L6-v2 + fallback|   |                       |   | - cri/pcra/blooms  |
+--------------------+   +-----------------------+   +--------------------+
                                     |
                                     v
             Local JSON & PDF File Persistence (`backend/data/`)
             - sessions/  - comparisons/  - cri/  - pcra/
             - blooms/    - reports/
```

---

## 2. Technology Stack

| Layer | Technology | Role in CurricuLens |
|---|---|---|
| **Frontend UI** | React 18.3, Vite 5.3, JavaScript (ES6+) | Single-page interactive workspace and state routing |
| **Charts & Icons** | Recharts 2.12, Lucide React 0.395 | Radar charts, grouped/stacked bar charts, academic iconography |
| **Backend API** | FastAPI, Pydantic, Uvicorn | Typed REST endpoints, schema validation, CORS, OpenAPI docs |
| **PDF Ingestion** | PyMuPDF (`pymupdf`) | Page-by-page PDF validation, encryption detection, and text extraction |
| **Semantic NLP** | `sentence-transformers` (`all-MiniLM-L6-v2`), `scikit-learn`, `numpy` | Dense sentence embeddings and cosine similarity matrix computation |
| **PDF Generation** | ReportLab (`reportlab` 5.1.3) | Multi-page publication PDFs with vector bar charts, wrapped tables, two-pass page numbering |
| **Persistence** | Local JSON stores + filesystem (`backend/data/`) | Zero-setup session, analysis, comparison, and report persistence |

---

## 3. Frontend Architecture (`frontend/src/`)
- **`App.jsx` & `pages/Home.jsx`**: Polls `/health` every 5s to display live API connectivity in `Navbar.jsx` and `Footer.jsx`, and renders `Hero.jsx`, `SyllabusUpload.jsx`, and `DashboardPlaceholder.jsx`.
- **`components/SyllabusUpload.jsx`**: Acts as the primary stateful workspace shell:
  - Holds `documents[]`, `activeDocId`, `baseDocId`, `targetDocId`, `comparisonResult`, and `activeMainTab` (`documents`, `integrated`, `comparison`, `cri`, `pcra`, `blooms`, `reports`).
  - Synchronizes `baseDocId` and `targetDocId` across all downstream analytical dashboards so uploaded documents never need re-uploading.
- **`services/api.js`**: Centralized `fetch`-based API client pointing to `VITE_API_URL` (`http://127.0.0.1:8001` default). Handles JSON errors cleanly and validates `application/pdf` binary responses for PDF downloads.

---

## 4. Backend Architecture (`backend/app/`)
- **`main.py`**: Configures FastAPI app metadata, CORS middleware (`settings.CORS_ORIGINS`), and registers all 9 modular routers (`health`, `upload`, `structure`, `comparison`, `cri`, `pcra`, `blooms`, `analytics`, `reports`).
- **Separation of Concerns**:
  - `routes/` validate HTTP payloads via Pydantic and map domain exceptions to `400`, `404`, `413`, `422`, or `500` responses.
  - `services/` implement pure domain logic (`pdf_service`, `syllabus_parser`, `semantic_matcher`, `syllabus_comparison`, `cri_service`, `pcra_service`, `blooms_service`, `analytics_service`, `report_service`) and isolated JSON persistence (`*_store.py`).

---

## 5. Data Flow & API Communication Between Modules
1. **Upload (`POST /api/upload/multiple`)**: PDF bytes are validated (`%PDF-`, max 15 MB, non-encrypted) and extracted page-by-page; a unique `doc_id` (`doc_<hex>`) is saved to `backend/data/sessions/{doc_id}.json`.
2. **Structure (`POST /api/structure/multiple`)**: `syllabus_parser.parse_syllabus()` extracts university/programme metadata, subjects, units, topics, and Course Outcomes with `source_page` tags and attaches `structured_data` to the stored document.
3. **Compare (`POST /api/compare`)**: Reads `base_doc_id` and `target_doc_id` from `document_store`, executes canonical subject alignment (`align_subjects`) + Hungarian/bipartite topic matching (`all-MiniLM-L6-v2`), and persists `comp_<hex>.json` in `backend/data/comparisons/`.
4. **Evaluate (`POST /api/cri/*`, `POST /api/pcra/*`, `POST /api/blooms/*`)**: Each module reads `structured_data` from `document_store` (PCRA also optionally reads CRI and Stage 5 `align_subjects`), computes evaluations/comparisons, and caches them in `backend/data/{cri,pcra,blooms}/` under both `analysis_id` and `doc_id`.
5. **Integrate (`GET /api/analytics/overview`, `POST /api/analytics/analyze`)**: `analytics_service.py` collects existing persisted JSON records across Stages 5–8 without recalculating unless `/analyze` is explicitly triggered for missing modules.
6. **Export (`POST /api/reports/generate`, `GET /api/reports/download/{id}`)**: `report_service.py` consumes the Stage 9 consolidated payload + raw `pcra_store` / `document_store` records to render a binary PDF under `backend/data/reports/` and streams it with `Content-Type: application/pdf`.

---

## 6. Data Storage & Persistence
All runtime artifacts are persisted as human-readable JSON (and binary PDFs for reports) inside `backend/data/`:
- `backend/data/sessions/*.json` — Extracted text, page blocks, and `structured_data` keyed by `doc_id`.
- `backend/data/comparisons/*.json` — Stage 5 comparison matrices and manual topic review updates.
- `backend/data/cri/*.json` — Stage 6 CRI evaluations and `comp_*.json` comparisons.
- `backend/data/pcra/*.json` — Stage 7 PCRA risk registers, review statuses, and reconciled `comp_*.json` comparisons.
- `backend/data/blooms/*.json` — Stage 8 Bloom's CO classifications, faculty review overrides, and `comp_*.json` comparisons.
- `backend/data/reports/*.pdf` + `_reports_index.json` — Stage 10 generated PDF exports and metadata index.
