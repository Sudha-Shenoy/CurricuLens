# CurricuLens — MCA Project Viva Preparation (30 Q&A)

## Architecture & Technology Choices

### 1. What is CurricuLens and what real-world problem does it solve?
**Answer:** CurricuLens is an AI-powered curriculum intelligence and syllabus evaluation system built to automate syllabus PDF parsing, semantic version comparison across regulation schemes (e.g., 2024 vs 2026 MCA), structural readiness assessment (CRI), rule-based risk detection (PCRA), Revised Bloom's Taxonomy CO evaluation, integrated analytics, and PDF report export. It eliminates slow, error-prone manual syllabus auditing by faculty committees.

### 2. Why did you choose React + Vite for the frontend and FastAPI for the backend?
**Answer:** React 18 + Vite provides fast Hot Module Replacement (HMR), modular component isolation across 6 analytical dashboards, and seamless integration with Recharts for interactive SVG visualizations. FastAPI provides high-performance Python REST APIs with automatic Pydantic request/response validation, clean OpenAPI/Swagger documentation (`/docs`), and native access to Python's NLP and PDF ecosystems (`pymupdf`, `sentence-transformers`, `reportlab`).

### 3. Why did you use local JSON file persistence instead of MongoDB or PostgreSQL for this MVP?
**Answer:** File-backed JSON stores (`backend/data/sessions/`, `comparisons/`, `cri/`, `pcra/`, `blooms/`, `reports/`) paired with in-memory caching provide zero-configuration portability on Windows 11, deterministic offline testing, and human-readable inspection during academic demos. The `*_store.py` service abstraction allows swapping to MongoDB or PostgreSQL later without changing route or analysis logic.

### 4. How does the frontend communicate with the backend across all 10 stages?
**Answer:** All HTTP communication is centralized in `frontend/src/services/api.js` using the Fetch API configured via `VITE_API_URL` (`http://127.0.0.1:8001`). It handles `multipart/form-data` for PDF uploads, JSON payloads for structuring/comparison/analytics, `PATCH` calls for faculty reviews, and `application/pdf` binary Blobs for Stage 10 report downloads.

### 5. How are uploaded documents shared across Stages 4–10 without re-uploading?
**Answer:** Each uploaded PDF receives a unique `doc_id` (`doc_<8hex>`) stored in `backend/data/sessions/{doc_id}.json`. `SyllabusUpload.jsx` holds `documents`, `baseDocId`, and `targetDocId` in shared parent state and passes them as props to `ComparisonWorkspace`, `CurriculumReadinessDashboard`, `CurriculumRiskDashboard`, `BloomsTaxonomyDashboard`, `IntegratedAnalyticsDashboard`, and `ReportGenerator`.

---

## PDF Extraction & Academic Structuring (Stages 1–4)

### 6. How are multiple PDF files uploaded and processed independently?
**Answer:** `POST /api/upload/multiple` accepts up to 10 PDFs (`15 MB` per file, `50 MB` batch limit) via `List[UploadFile]`. Each file is validated independently (`.pdf` extension, non-empty bytes, `%PDF-` magic header, non-encrypted) and extracted with PyMuPDF (`pymupdf`). If one file fails validation, its error record is preserved without aborting valid files in the batch.

### 7. How does CurricuLens handle scanned or image-only PDFs?
**Answer:** `pdf_service.py` checks extracted character density across pages. If text extraction yields near-zero characters, it sets `is_scanned_pdf: true` and `ocr_required: true`. Downstream comparison (`compare_syllabuses`) explicitly rejects scanned PDFs with HTTP `422 Unprocessable Entity` instead of producing empty or misleading diffs.

### 8. How does `syllabus_parser.py` structure raw syllabus text into academic entities?
**Answer:** It runs multi-pass regex and structural heuristics over page-indexed lines to extract 8 institutional metadata fields, detect subject boundaries (course code, title, credits, hours, CIE/SEE marks, exam type), segment units/modules, parse topic bullets while preserving hyphenated terms (like `B-Trees`), and collect Course Outcomes (`CO1–COn`) with exact PDF `source_page` numbers.

### 9. How does the system preserve source traceability?
**Answer:** Every extracted page is stored with its 1-based `page_number`. During structuring (`syllabus_parser.py`), each subject, unit, topic, and Course Outcome inherits its originating `source_page`. Stages 5, 7, 8, and 10 retain these page citations in diffs, risk evidence cards, CO tables, and the PDF Appendix.

---

## Stage 5: Semantic Syllabus Comparison

### 10. Why is semantic similarity needed instead of exact text matching?
**Answer:** Across regulation revisions, equivalent topics are often rephrased (e.g., *"Normalization up to BCNF"* vs *"Normal forms: 1NF, 2NF, 3NF and BCNF"*) or shifted across units. Exact string matching marks these as deleted + added, whereas dense vector embeddings capture semantic equivalence.

### 11. Which embedding model and similarity metric are used in Stage 5?
**Answer:** Stage 5 uses `sentence-transformers` (`all-MiniLM-L6-v2`) to map topic phrases into 384-dimensional dense vectors and computes **Cosine Similarity** (`dot(u, v) / (||u|| * ||v||)`). In offline/restricted environments without local model cache, `semantic_matcher.py` provides a deterministic token-Jaccard + bigram fallback.

### 12. What are the cosine similarity thresholds used to classify topic changes?
**Answer:** By default:
- `>= 0.82`: **Unchanged** (equivalent meaning / minor wording edit)
- `0.60 – 0.819`: **Modified** (related concept with meaningful scope or wording change)
- `0.45 – 0.599`: **Needs Review** (ambiguous similarity flagged for human confirmation)
- `< 0.45` (or unmatched): **Added** (target-only) or **Removed** (baseline-only).

### 13. How did you prevent false cross-subject matches when course codes collide across schemes?
**Answer:** In VTU MCA syllabi, `MMC102` (2024: *Discrete Mathematics and Graph Theory*) shares a normalized suffix with `1MMC102` (2026: *Database Management System*). In `align_subjects()`, candidate code matches are strictly gated by academic title similarity and topic content overlap—rejecting `MMC102 ↔ 1MMC102` while verifying `MMC103 ↔ 1MMC102` (DBMS) and `MMC104 ↔ 1MMC105` (OS).

### 14. How does Stage 5 handle human-in-the-loop manual reviews?
**Answer:** `POST /api/compare/{comparison_id}/review` invokes `comparison_store.apply_manual_review()`, allowing reviewers to `confirm_match`, `reject_match` (splitting into 1 removed + 1 added topic), or override classification (`mark_added`, `mark_removed`, `mark_unchanged`, `mark_modified`), dynamically recalculating `comparison_statistics`.

---

## Stage 6: Curriculum Readiness Index (CRI)

### 15. What is CRI and what are its 6 weighted dimensions?
**Answer:** CRI is a **proposed project-specific weighted heuristic index (0–100)** measuring syllabus structural completeness across:
1. Structural Completeness (`20%`)
2. Learning Outcome Coverage (`20%`)
3. Topic Coverage & Distribution (`20%`)
4. Theory-Practical Balance (`15%`)
5. Curriculum Progression & Coherence (`15%`)
6. Assessment Alignment (`10%`)

### 16. How does CRI handle missing assessment marks without unfairly penalizing a syllabus?
**Answer:** If CIE/SEE/total mark declarations are absent across subjects, Dimension 6 (`assessment_alignment`) is marked `not_assessable` (`score = None`), and `calculate_cri()` dynamically renormalizes the effective weights of the remaining assessable dimensions so their weights still sum to `1.0`.

### 17. Does a high CRI score prove NBA/NAAC accreditation or better teaching quality?
**Answer:** No. As explicitly disclosed in the UI and PDF reports, CRI is an advisory project heuristic assessing syllabus documentation completeness—not an official VTU, NBA, or NAAC certification or proof of classroom teaching effectiveness.

---

## Stage 7: Predictive Curriculum Risk Assessment (PCRA)

### 18. How is a PCRA risk score calculated and categorized into severity bands?
**Answer:** Each detected rule violation assigns `Likelihood (1–5)` and `Impact (1–5)` and computes `Risk Score = Likelihood × Impact × 4` (scale `4–100`). Severity bands are: **Critical** (`80–100`), **High** (`60–79`), **Medium** (`35–59`), and **Low** (`4–34`).

### 19. What are the 6 risk categories in PCRA?
**Answer:** Learning Outcome Risk, Topic Coverage Risk, Theory-Practical Balance Risk, Assessment Alignment Risk, Curriculum Redundancy Risk, and Curriculum Progression Risk.

### 20. How does PCRA handle insufficient-evidence or institutional boilerplate overlaps?
**Answer:** When a cross-course text overlap is actually shared examination boilerplate (e.g., standard lab conduction rules between `1MMCL107` and `1MMCL108`), it is flagged with `is_insufficient_evidence = True` and `review_status = "Under Review"`. Confirmed risk totals (`4` risks, `132` pts in 2026) exclude it, while observed totals (`5` risks, `168` pts) disclose it transparently.

### 21. What is Multi-Version Risk Lifecycle Reconciliation in Stage 7?
**Answer:** Using Stage 5's canonical subject alignment, `compare_curriculum_risks()` accounts for **100% of baseline and target risks** into mutually exclusive cohorts: Baseline (`14` risks / `576` pts) = `6` Resolved (`296` pts) + `2` Persistent (`60` pts) + `6` No Longer Assessable from phased-out courses (`220` pts); Target confirmed (`4` risks / `132` pts) = `2` Persistent (`60` pts) + `2` Newly Detected (`72` pts), yielding `-77.1%` confirmed gross risk-point reduction.

---

## Stage 8: Bloom's Taxonomy Outcome Evaluation

### 22. Why is a simple action-verb dictionary insufficient for Bloom's classification?
**Answer:** Action verbs are polysemous (context-dependent). For example, *"Demonstrate knowledge of C constructs"* is L2 (**Understand**), whereas *"Demonstrate process synchronization techniques"* in an applied systems context elevates to L3 (**Apply**); similarly, *"Design an ER diagram"* vs *"Design a research hypothesis"* differ in cognitive depth.

### 23. How does Stage 8 classify Course Outcomes and handle ambiguous statements?
**Answer:** `blooms_service.py` analyzes both the leading/detected action verb and the surrounding object/contextual phrases across all 6 Revised Bloom's levels (`Remember` L1 to `Create` L6), computing confidence from the margin between primary and runner-up scores. Compound statements spanning multiple cognitive tiers or vague verbs (*"understand"*, *"know"*) are flagged `Needs Faculty Review`.

### 24. What is the difference between LOTS and HOTS in Stage 8, and what were the MCA 2024 vs 2026 results?
**Answer:** **LOTS** (Lower-Order Thinking Skills) comprises Levels 1–2 (`Remember`, `Understand`), while **HOTS** (Higher-Order Thinking Skills) comprises Levels 3–6 (`Apply`, `Analyze`, `Evaluate`, `Create`). On the MCA syllabi, HOTS increased from **76.0% (`19/25` COs)** in 2024 to **87.5% (`28/32` COs)** in 2026 (`+11.5% pts`), and average cognitive level shifted from **L3.40** to **L3.62**.

---

## Stages 9 & 10: Integrated Analytics & PDF Report Generation

### 25. How does Stage 9 avoid duplicating Stage 5–8 calculations or fabricating missing data?
**Answer:** `GET /api/analytics/overview` performs read-only lookups against `comparison_store`, `cri_store`, `pcra_store`, and `blooms_store`. If a module has not been evaluated yet, it sets `available: False` and leaves metrics as `None` (rendered as `"Analysis Required"`), never coercing missing scores to `0`. `POST /api/analytics/analyze` triggers evaluation only for unanalyzed modules.

### 26. How does Stage 10 generate PDF reports and charts?
**Answer:** `report_service.py` uses Python's **ReportLab** (`SimpleDocTemplate`, `Paragraph`, wrapped `Table`, and vector `VerticalBarChart` inside `Drawing` flowables) plus a two-pass `_NumberedReportCanvas` for running headers, footers, and `Page X of Y` numbering. PDFs are saved under unique filenames (`CurricuLens_Report_<timestamp>_<uid>.pdf`) in `backend/data/reports/`.

### 27. How do you ensure the frontend downloads a genuine PDF and not a JSON/HTML error page?
**Answer:** `POST /api/reports/generate` builds the binary `.pdf` on disk and returns metadata including `download_url`. When downloading, `downloadPdfReport()` fetches `/api/reports/download/{filename}` with `Accept: application/pdf`, verifies that the response `Content-Type` header includes `application/pdf`, converts the stream to a `Blob`, and triggers browser download. Tests also inspect magic bytes (`%PDF-`) and page structure using PyMuPDF.

### 28. Can users export only specific modules instead of the entire 15-page report?
**Answer:** Yes. `ReportGenerateRequest` accepts boolean flags (`include_stage5` through `include_stage9`). Unchecked modules are marked `"Excluded"` on the Cover Page matrix and omitted completely from the Table of Contents and report chapters (verified in tests: full report = 15 pages vs Stage 6+8 selective report = 8 pages).

---

## Testing, Limitations & Future Scope

### 29. How was CurricuLens validated end-to-end?
**Answer:** Across 6 automated backend/integration test suites totaling **76 passing tests** (`test_stage5_comprehensive.py`: 19, `test_stage6_cri.py`: 14, `test_stage7_pcra.py`: 18, `test_stage8_blooms.py`: 16, `test_stage9_integrated_analytics.py`: 4, `test_stage10_reports.py`: 5), frontend production build (`npm run build`), and live 12-step headless Chrome E2E browser testing with 0 console errors and 0 failed HTTP requests.

### 30. What are the main limitations and recommended future enhancements?
**Answer:** Key limitations include local JSON persistence (single-node), lack of built-in OCR for scanned PDFs, and dependency on Stage 5 canonical alignment rules for cross-version tracking. Future enhancements include Tesseract/PaddleOCR preprocessing for scanned syllabi, PostgreSQL/MongoDB persistence adapters for multi-user deployment, CO-PO-PSO attainment matrix mapping, and optional LLM-assisted syllabus modernization recommendations with strict citation grounding.
