# CurricuLens — Testing & Quality Assurance Report

## 1. Test Environment
- **Operating System**: Windows 11
- **Python Environment**: `backend\.venv\Scripts\python.exe` (Python 3.14)
- **Node.js / Build Tooling**: Node.js v24.13.0, Vite v5.4.21
- **Live Servers Verified**: FastAPI (`http://127.0.0.1:8001`) + Vite React Dev Server (`http://localhost:5174`)
- **Primary Test Dataset**: `test_data/1st sem mca 2024.pdf` and `test_data/1st sem mca 2026.pdf`

---

## 2. Automated Backend & Integration Test Suites

All six backend regression and integration test suites were executed after the final Stage 11 edits:

| Stage | Test File | Scope | Passed | Failed | Status |
|---|---|---|---|---|---|
| Stage 5 | `test_stage5_comprehensive.py` | Subject alignment, semantic matching, manual review, MCA 2024 vs 2026 (489 topics) | 19 | 0 | **PASS** |
| Stage 6 | `test_stage6_cri.py` | 6 CRI dimensions, weight renormalization, comparison, persistence, 404 errors | 14 | 0 | **PASS** |
| Stage 7 | `test_stage7_pcra.py` | Risk rules, `L*I*4` scoring, lifecycle reconciliation (576 → 132 confirmed pts), API routes | 18 | 0 | **PASS** |
| Stage 8 | `test_stage8_blooms.py` | Contextual L1–L6 classification, ambiguity flags, 76.0% → 87.5% HOTS, review updates | 16 | 0 | **PASS** |
| Stage 9 | `test_stage9_integrated_analytics.py` | Missing/partial availability (no 0 coercion), validation, full MCA 2024 vs 2026 overview | 4 | 0 | **PASS** |
| Stage 10 | `test_stage10_reports.py` | ReportLab PDF generation, `%PDF-` download, selective module exclusion, unique filenames | 5 | 0 | **PASS** |
| **Total** | **6 Test Suites** | **End-to-End Backend & Integration** | **76** | **0** | **PASS** |

---

## 3. Frontend Production Build Verification
- **Command**: `npm --prefix frontend run build`
- **Result**: **PASS** (`2114 modules transformed`, built cleanly in `13.72s`).
- **Bundle Output**: `dist/index.html` (`0.85 kB`), `dist/assets/index-hmZG6aYg.css` (`80.85 kB`), `dist/assets/index-C-XYC_9H.js` / `dist/assets/index-Bf99ypIB.js` (`828.52 kB`).
- **Note**: Standard Vite chunk-size advisory (>500 kB due to Recharts); zero syntax or bundling errors.

---

## 4. End-to-End Live Browser Verification (12-Step Workflow)

Executed via headless Google Chrome (`puppeteer-core`) against the live running FastAPI backend (`127.0.0.1:8001`) and Vite frontend (`localhost:5174`):

1. **Upload & Extraction**: Uploaded `1st sem mca 2024.pdf` and `1st sem mca 2026.pdf`; verified `2` document cards and raw text extraction.
2. **Academic Structuring**: Triggered `Structure All`; verified structured subject/unit/topic/CO parsing and main workspace tabs.
3. **Stage 5 Semantic Comparison**: Triggered `Compare Syllabuses`; verified `Subjects Compared` and `489` topic records rendered.
4. **Stage 6 CRI Dashboard**: Verified `92.1` (Baseline) vs `95.0` (Target), dynamic `Readiness Band`, and **Project-Specific Heuristic Readiness Index** notice.
5. **Stage 7 PCRA Dashboard**: Verified `-77.1%` confirmed risk reduction and **Rule-Based Prototype Advisory Notice**.
6. **Stage 8 Bloom's Taxonomy Dashboard**: Verified Version Comparison (`76.0%` → `87.5%` HOTS) and switched to **Syllabus Evaluation** tab confirming `Course Outcomes Evaluation Register`.
7. **Stage 9 Integrated Analytics Dashboard**: Verified reuse of all stored Stage 5–8 records for the active `doc_id` pair with zero missing-analysis prompts (`92.1`, `95.0`, `87.5%`, `77.1%`).
8. **Stage 10 Complete PDF Export**: Generated and downloaded `CurricuLens_Report_20261203_084407_56d8b1.pdf` (`43,321` bytes); PyMuPDF inspection confirmed `15` pages, `689` vector drawings, `0` blank pages, and actual metrics.
9. **Stage 10 Selective-Module PDF Export**: Generated and downloaded `CurricuLens_Report_20261203_084410_24bbe0.pdf` (`23,942` bytes, Stages 6 & 8 only); PyMuPDF inspection confirmed `8` pages, `0` blank pages, presence of Stages 6 & 8, and exclusion of Stage 5, 7, and 9 analytical chapters.
10. **Console & Network Audit**: Observed `37` `/api/` calls with **0 console errors** and **0 failed HTTP (`>=400`) requests**.

---

## 5. Issues Discovered & Fixed During Final QA
1. **Academic Accuracy & Hardcoded Badge in `CurriculumReadinessDashboard.jsx`**:
   - Found a hardcoded `"NBA/OBE Compliance: High"` metric chip and `"NBA / NAAC & OBE Aligned"` badge.
   - Replaced with dynamic `{singleAnalysis.band}` (`Readiness Band`) and added explicit project-specific heuristic advisory banners to both `CurriculumReadinessDashboard.jsx` and `CurriculumRiskDashboard.jsx`, plus refined phrasing in `cri_service.py` without changing any scoring formulas.
2. **ReportLab Empty-String Formatting in `report_service.py` (Fixed during Stage 10 testing)**:
   - `_safe_text("")` previously substituted `"Not Available"` on empty optional strings; updated `_safe_text` to substitute default text only when `val is None`.
3. **Browser E2E Selector Case Sensitivity**:
   - Chromium's `innerText` reflects CSS `text-transform: uppercase` on `.stat-label`; updated browser assertions to inspect `textContent`.

---

## 6. Known Limitations
- **Local Persistence Scope**: All uploaded sessions, Stage 5–8 analyses, and Stage 10 PDFs are stored on the local filesystem under `backend/data/`. Cloud multi-instance hosting requires external shared storage or a database adapter.
- **No Built-In OCR**: Scanned image-only PDFs are flagged with `ocr_required: true` rather than OCR-processed automatically.
- **Bundle Size Advisory**: Frontend JS bundle is ~828 kB minified (primarily Recharts) and could be code-split via `React.lazy` in future optimization.
