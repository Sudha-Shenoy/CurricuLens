# CurricuLens — Final Backend Consistency Audit & Report Readiness

**Audit Date:** 2026-12-04  
**Project Directory:** `C:\Users\sudha\OneDrive\Documents\CurricuLens`  
**Ground-Truth Source Documents:** `test_data/1st sem mca 2024.pdf` (`doc_2024_test`), `test_data/1st sem mca 2026.pdf` (`doc_2026_test`)  
**Generated Final Official PDF Report:** `backend/data/reports/CurricuLens_Report_20261204_060548_9ee67b.pdf` (15 pages, 48,031 bytes, Report ID `rep_20261204_060548_9ee67b`)  
**Previous Official PDF Report (Preserved):** `backend/data/reports/CurricuLens_Report_20261204_053047_d25b9b.pdf` (16 pages, 47,983 bytes, Report ID `rep_20261204_053047_d25b9b`)

---

## 1. Issues Discovered & Root Causes

| # | Area | Issue Discovered | Root Cause |
|---|---|---|---|
| 1 | Syllabus Extraction (`syllabus_parser.py`) | `Log-Based Recovery` (`MMC103` Unit 5) split into `"Log"` and `"Based Recovery"`. | Raw 2024 PDF emitted two spaces (`Log  Based Recovery`, omitting hyphen); `\s{2,}` column-gap splitter fractured compound adjective across spaces. |
| 2 | Syllabus Extraction (`syllabus_parser.py`) | `"and Decrease and Conquer"` (`1MMC104` Unit 3) retained leading coordinating conjunction `"and "`. | Comma-list splitting on `, and Decrease and Conquer` preserved `"and "` at the start of the extracted topic token. |
| 3 | Syllabus Extraction (`syllabus_parser.py`) | Balanced parenthetical enumerations split mid-parenthesis (`Built-in functions (string functions` / `math functions)`, `Normalization (1NF` / `BCNF) Transactions Processing Concepts`, `Types of Machine Learning (Supervised` / `Unsupervised and Reinforcement Learning)`). | `re.split` split on internal commas inside `(...)` and merged closing `)` across PDF line breaks without punctuation before Title-Case headings. |
| 4 | Curriculum Readiness Index (`cri_service.py`) | Dimension `"gaps"` returned positive fallback text (`"Course outcomes show strong..."`, `"Topic coverage is comprehensive..."`, `"Clear assessment scheme..."`) even when zero deficiencies existed, surfacing positive statements under UI dimension "Gaps" cards; CRI return payload lacked an explicit heuristic disclaimer field. | Each of the 6 dimension evaluators used `gaps if gaps else [<positive reassurance string>]` instead of `[]` when zero gaps were present, and `_build_dimension_gaps` only filtered 3 of the 6 phrases. |
| 5 | Predictive Curriculum Risk Assessment (`pcra_service.py`) | Retained severity change (`0.0%` for `60 -> 60 pts`) was labeled simply `"Matched: 0.0%"` / `matched_risk_reduction_pct`, creating ambiguity beside `2` persistent risks. | Missing explicit API separation of Persistent Risk Retention Rate (`16.7%` base / `50.0%` target), Matched Assessable-Scope Risk Reduction (`-73.7%`, `228 -> 60 pts`), Retained Severity Change (`0.0%`), and Overall Confirmed Reduction (`-71.3%`); single/comparison PCRA payloads also lacked an explicit `academic_disclaimer` field. |
| 6 | Analytics Cache Invalidation (`structure.py`, `analytics_service.py`, `*_store.py`) | Re-structuring an existing `doc_id` via `POST /api/structure/{doc_id}` or `/multiple` left stale CRI, PCRA, Bloom's, and comparison entries cached on disk and in memory; `force_refresh=True` did not purge superseded pair comparison JSONs. | Store modules had no document-level invalidation helpers, and `structure.py` only saved `structured_data` without invalidating dependent stores. |
| 7 | Report Path Resolution (`report_service.py`) | `get_report_file_path` checked basename construction without enforcing `.resolve().is_relative_to(REPORTS_DIR.resolve())`. | Missing explicit canonical containment assertion on resolved file path. |

---

## 2. Files Modified & Fixes Implemented

- [syllabus_parser.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/syllabus_parser.py): Added general compound-adjective space rejoining (`\b([A-Za-z]{2,20})\s{2,}(Based|Driven|Oriented|Dimensional|Specific)\b -> \1-\2`), balanced parenthetical comma protection, `)` -> Title-Case boundary separation (`\)\s+(?=[A-Z][a-z]{2,}) -> ). `), and leading coordinating conjunction trimming (`^(?:and|or)\s+`) without hardcoded syllabus exceptions.
- [cri_service.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/cri_service.py): Returned `gaps: []` when a dimension has zero deficiencies across all 6 evaluators, preserved the evidence-backed missing Course Objectives weakness (`-8.33` / `-10.0` pts on Structural Completeness), and added `academic_disclaimer` identifying CRI as a non-statutory project heuristic.
- [pcra_service.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/pcra_service.py): Added explicit `retained_severity_change_pct` alongside `matched_assessable_reduction_pct`, `persistent_match_pct_baseline`, `persistent_match_pct_target`, and `academic_disclaimer` disclosing PCRA as a rule-based advisory prototype.
- [comparison_store.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/comparison_store.py), [cri_store.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/cri_store.py), [pcra_store.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/pcra_store.py), [blooms_store.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/blooms_store.py): Implemented `invalidate_*_for_doc` cleanup helpers across memory caches and disk JSONs.
- [analytics_service.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/analytics_service.py) & [structure.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/routes/structure.py): Added `invalidate_document_caches(doc_id)`, invoked it automatically on single and batch re-structuring, purged superseded pair comparisons on `force_refresh=True`, and forwarded `retained_severity_change_pct`.
- [report_service.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/backend/app/services/report_service.py): Added `is_relative_to(REPORTS_DIR.resolve())` boundary containment inside `get_report_file_path`; refined Executive Summary PCRA bullet (`4 confirmed target risks, 132 points, and 0 unconfirmed findings`), attributed CRI Page 6 Strengths/Attention lists explicitly to the `2026 Scheme Target Syllabus` with a `2024 Scheme` baseline reference, separated PCRA Page 8 lifecycle metrics (`Persistent Risk Retention Rate`, `Matched Assessable-Scope Risk Reduction`, `Retained Severity Change`, `Overall Confirmed Risk Reduction`), and tightened chart/spacer layout to eliminate orphan blank pages.
- Regression test updates: [test_stage5_comprehensive.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage5_comprehensive.py), [test_stage6_cri.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage6_cri.py), [test_stage7_pcra.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage7_pcra.py), [test_stage9_integrated_analytics.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage9_integrated_analytics.py), [test_stage10_reports.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage10_reports.py), [test_stage11_auth_and_persistence.py](file:///c:/Users/sudha/OneDrive/Documents/CurricuLens/test_stage11_auth_and_persistence.py).

---

## 3. Final Source Inventory (Reconciled From Original PDFs)

| Metric | 2024 Scheme (`1st sem mca 2024.pdf`) | 2026 Scheme (`1st sem mca 2026.pdf`) | Delta |
|---|---:|---:|---:|
| Pages | 23 | 30 | +7 |
| Subjects | 6 | 7 | +1 |
| Units | 27 | 29 | +2 |
| Topics (Pre-Fix -> Post-Fix) | 268 -> **266** | 340 -> **338** | **+72** |
| Course Outcomes (COs) | **25** | **32** | +7 |

*Explanation of clean topic refinement (`268 -> 266` and `340 -> 338`):*
- **2024 (`-2`):** Merging `Built-in functions (string functions` + `math functions)` into one intact phrase in `MMC101` Unit 3 (`57 -> 56`), and merging `Log` + `Based Recovery` into `Log-Based Recovery` in `MMC103` Unit 5 (`86 -> 85`).
- **2026 (`-2`):** Keeping balanced parenthetical enumerations intact in `1MMC102` Unit 2 (`Normalization (1NF, 2NF, 3NF, BCNF)` + `Transactions Processing Concepts`: `51 -> 49`) and preserving `(Supervised, Unsupervised and Reinforcement Learning)` intact in `1MMC103` Unit 4 (`14` unit topics; Unit 2 title separation recovered `+1` leaving net `47` for `1MMC103`), while removing leading `"and "` in `1MMC104` Unit 3 (`Decrease and Conquer`, count unchanged at `50`).
- **Subject-wise Topic Counts (Final):**
  - 2024 (`266`): `MMC101: 56`, `MMC102: 35`, `MMC103: 85`, `MMC104: 39`, `MMC105: 41`, `MMCL106: 10`
  - 2026 (`338`): `1MMC102: 49`, `1MMC103: 47`, `1MMC104: 50`, `1MMC105: 87`, `1MMC106: 81`, `1MMCL107: 12`, `1MMCL108: 12`

---

## 4. Final Reconciled Analytics (Stages 5–9)

- **Semantic Syllabus Comparison:** `555` total topic records analyzed (`211` aligned: `105` DBMS + `106` OS; `56` C Programming, `47` AI; `14` unchanged, `22` modified, `289` added, `217` removed, `13` needing manual review, `26` unit movements).
- **Curriculum Readiness Index (CRI — Project Heuristic):**
  - 2024: **92.03** (`High Readiness`) → 2026: **94.94** (`High Readiness`), **+2.91 pts** (recalculated legitimately due to `266`/`338` clean topic counts affecting Topic Coverage & Distribution: `78.84 -> 89.94`, `+11.10`).
  - Evidence coverage: `100.0%` across all 6 dimensions; zero positive fallback strings remain in `gaps`.
- **Predictive Curriculum Risk Assessment (PCRA — Advisory Prototype):**
  - 2024: **12 confirmed risks** (**460 pts**: 1 High, 9 Medium, 2 Low) → 2026: **4 confirmed risks** (**132 pts**: 0 High, 3 Medium, 1 Low, 0 unconfirmed).
  - Lifecycle Reconciliation: `4` Resolved (`168 pts`), `2` Persistent (`60 pts`), `6` No Longer Assessable (`232 pts`) — sum `168 + 60 + 232 = 460 pts`; Target `60 + 72 = 132 pts` (`2` Persistent + `2` Newly Detected).
  - Distinguished Metrics:
    - Persistent Risk Retention Rate: **16.7%** of baseline risks (`2/12`), **50.0%** of confirmed target risks (`2/4`)
    - Matched Assessable-Scope Risk Reduction: **-73.7%** (`228 -> 60 pts`)
    - Retained Severity Change: **0.0%** (`60 -> 60 pts`)
    - Confirmed Gross Risk Reduction: **-71.3%** (`460 -> 132 pts`)
- **Bloom's Taxonomy Evaluation:**
  - CurricuLens Independent Classification:
    - 2024 (`25` COs, subject sums exact): `L1=0, L2=6, L3=12, L4=2, L5=1, L6=4` (`24.0%` LOTS, `76.0%` HOTS, Avg `L3.40`, Avg Quality `86.2`, `10` Needs Faculty Review).
    - 2026 (`32` COs, subject sums exact): `L1=0, L2=4, L3=18, L4=3, L5=0, L6=7` (`12.5%` LOTS, `87.5%` HOTS, Avg `L3.62`, Avg Quality `90.7`, `3` Needs Faculty Review).
  - Source-Declared Reconciliation:
    - 2024: `19/25` COs declare explicit `L1–L6` tags (`8` match CurricuLens, `11` differ and are listed in the report for faculty review); `6` lab COs (`MMCL106`) are undeclared in source PDF.
    - 2026: `0/32` COs declare source Bloom's tags (`Not Declared in Source PDF`).

---

## 5. Verification Results (Post-Final-Edit)

- **Backend Automated Test Suites (`backend\.venv\Scripts\python.exe`):** All 7 suites passed (`0` failures, `0` skipped):
  - `test_stage5_comprehensive.py`: **19 / 19** scenarios passed
  - `test_stage6_cri.py`: **15 / 15** tests passed
  - `test_stage7_pcra.py`: **18 / 18** tests passed
  - `test_stage8_blooms.py`: **16 / 16** tests passed
  - `test_stage9_integrated_analytics.py`: **5 / 5** tests passed
  - `test_stage10_reports.py`: **5 / 5** tests passed
  - `test_stage11_auth_and_persistence.py`: **5 / 5** tests passed
  - **Total: 83 / 83 automated backend checks passed.**
- **Frontend Production Build (`npm --prefix frontend run build`):** Passed (`vite build`, 2,115 modules transformed in `20.23s`).
- **PDF Report Verification:** Extracted and inspected all 15 pages of `CurricuLens_Report_20261204_060548_9ee67b.pdf` via PyMuPDF — sequential TOC page numbers (`2–15`), consistent totals across executive summary, inventories, charts, Page 6 CRI (including disclaimer with zero spill), Pages 7–9 PCRA lifecycle/risk register, Pages 10–12 subject-wise Bloom's & 11-row source-discrepancy tables, integrated KPIs, methodology, and appendix (`0` orphan pages, `0` internal stage-number leaks).

---

## 6. Authentication, Storage & Remaining Limitations (Honest Disclosure)

- **What IS Enforced:**
  - PBKDF2-HMAC-SHA256 (`200,000` iterations, 16-byte salt, constant-time `hmac.compare_digest`), 32-byte URL-safe Bearer tokens with 24-hour TTL and server-side revocation on `/api/auth/logout`.
  - Frontend `App.jsx` blocks access to dashboards until `/api/auth/me` verifies a valid token; no hardcoded credentials or API secrets exist in `frontend/src/`.
  - PDF uploads enforce `.pdf` extension, `%PDF-` magic header, encryption rejection, `15 MB` single-file limit, `50 MB` / `10` file batch limit; document/report file paths sanitize IDs and enforce directory containment inside `SESSIONS_DIR` / `REPORTS_DIR`.
- **Remaining Limitations (Not Masked):**
  1. **Unauthenticated Analysis/Document API Routes:** Endpoints under `/api/upload`, `/api/structure`, `/api/compare`, `/api/cri`, `/api/pcra`, `/api/blooms`, `/api/analytics`, `/api/reports`, and `/api/documents` do not enforce Bearer token authentication dependencies or per-user ownership isolation on disk (`backend/data/sessions` & `backend/data/reports` are shared local workspace stores). Adding hard `401` enforcement without updating test/client fixtures would break backward compatibility in this academic prototype.
  2. **JSON-File Persistence & Local Transport:** Auth/sessions use local JSON files (`backend/data/auth/`) and `localStorage` Bearer tokens over local HTTP rather than HTTP-only Secure cookies or an external database with rate limiting.
  3. **Minor Residual Source PDF Typography Split:** In `MMC103` Unit 3 (`raw_2024.txt`), `"First, Second, and third normal forms"` splits across commas into `"First"`, `"Second"`, `"third normal forms"`; changing comma-list behavior globally was avoided to preserve atomic SQL/command keyword counts (`DML`, `DDL`, `cat`, `tee`, etc.).
  4. **Non-Statutory Heuristic Advisory Status:** CRI, PCRA, Bloom's NLP classifications, and cosine similarity scores are decision-support heuristics requiring Board of Studies / faculty committee review and do not represent official VTU, NBA, or NAAC accreditation rulings.

---

## 7. Exact Commands to Start Services & Regenerate Final Report

1. **Start Backend:**
   `backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001`
2. **Start Frontend:**
   `npm --prefix frontend run dev -- --port 5174`
3. **Verify Health:**
   `http://127.0.0.1:8001/health` -> `{"application":"CurricuLens","status":"running"}`
4. **Regenerate Official Complete PDF Report (API or UI `ReportGenerator`):**
   `POST http://127.0.0.1:8001/api/reports/generate` with `{"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2026_test", "include_stage5": true, "include_stage6": true, "include_stage7": true, "include_stage8": true, "include_stage9": true}`
