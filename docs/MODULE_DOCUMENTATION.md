# CurricuLens — Module Documentation (Stages 1–10)

This document details every module implemented across Stages 1–10 of CurricuLens based directly on the verified source implementation.

---

## Stage 1–3: PDF Ingestion & Raw Text Extraction
- **Backend Files**: `backend/app/routes/upload.py`, `backend/app/services/pdf_service.py`, `backend/app/services/document_store.py`
- **Frontend Files**: `frontend/src/components/SyllabusUpload.jsx`
- **Purpose**: Accepts single or batch syllabus `.pdf` uploads, validates file integrity, and extracts page-indexed text.
- **Input**: Multipart PDF files (`max 15 MB` per file, up to `10` files / `50 MB` per batch).
- **Processing**:
  - Checks `.pdf` extension, non-zero byte length, `%PDF-` magic header, encryption (`doc.is_encrypted`), and corruption via PyMuPDF (`pymupdf`).
  - Extracts per-page text (`pages[]`), character counts, and `is_scanned_pdf` / `ocr_required` heuristic flags.
- **Output**: `{ doc_id, filename, total_pages, full_text, pages, extraction_mode, is_scanned_pdf, success }`, persisted to `backend/data/sessions/{doc_id}.json`.
- **Limitations**: Scanned image-only PDFs without an embedded text layer cannot be parsed semantically without external OCR preprocessing.

---

## Stage 4: Academic Syllabus Structuring Engine
- **Backend Files**: `backend/app/routes/structure.py`, `backend/app/services/syllabus_parser.py`
- **Purpose**: Converts raw multi-page syllabus text into a normalized academic schema.
- **Input**: Stored `full_text` and `pages[]` for a `doc_id`.
- **Processing**:
  - Extracts 8 institutional metadata fields (`university`, `institution`, `department`, `programme`, `degree_type`, `regulation_year`, `academic_year`, `semester`).
  - Detects subject boundaries (course codes, titles, credits, teaching hours, CIE/SEE/total marks, examination type).
  - Parses academic units/modules, subtopics (preserving hyphenated technical terms like `B-Trees`), and learning outcomes (`COs`, Objectives, `POs`, `PSOs`), recording `source_page` on every entity.
  - Computes a `parsing_quality` transparency score (`0–100`).
- **Output**: `structured_data` saved back into `document_store`.
- **Limitations**: Highly irregular table layouts or non-standard syllabus headers may lower parsing completeness and trigger `parsing_warnings`.

---

## Stage 5: Semantic Syllabus Comparison Engine
- **Backend Files**: `backend/app/routes/comparison.py`, `backend/app/services/syllabus_comparison.py`, `backend/app/services/semantic_matcher.py`, `backend/app/services/comparison_store.py`
- **Frontend Files**: `frontend/src/components/ComparisonWorkspace.jsx`
- **Purpose**: Compares a Baseline (v1) syllabus against a Target (v2) syllabus without false cross-subject matching.
- **Input**: `base_doc_id`, `target_doc_id`, model name (`all-MiniLM-L6-v2`), and configurable similarity thresholds (`unchanged >= 0.82`, `modified >= 0.60`, `needs_review >= 0.45`).
- **Processing**:
  1. **Canonical Subject Alignment (`align_subjects`)**: Normalizes course codes across schemes (e.g., `MMC103` → `1MMC102`), verifies semantic title similarity + topic content similarity to reject coincidental code collisions (such as `MMC102` Discrete Math vs `1MMC102` DBMS), and segregates `aligned`, `removed` (phased-out), `added` (newly introduced), and `ambiguous` subjects.
  2. **Topic Matching**: Encodes topic phrases with `all-MiniLM-L6-v2` (with deterministic lexical-semantic fallback when offline without cache) and computes cosine similarity, unit movement tracking (`unit_moved`), and manual review support (`POST /api/compare/{id}/review`).
- **Output**: `comparison_statistics`, `subject_comparisons`, `removed_subjects`, `added_subjects`, and `all_topic_comparisons`.
- **Limitations**: Cosine similarity thresholds are configurable heuristics; borderline matches (`0.45–0.60`) require faculty review.

---

## Stage 6: Curriculum Readiness Index (CRI)
- **Backend Files**: `backend/app/routes/cri.py`, `backend/app/services/cri_service.py`, `backend/app/services/cri_store.py`
- **Frontend Files**: `frontend/src/components/CurriculumReadinessDashboard.jsx`
- **Purpose**: Quantifies documented syllabus completeness across six project-defined pedagogical dimensions.
- **Dimensions & Nominal Weights**:
  1. Structural Completeness (`0.20`)
  2. Learning Outcome Coverage (`0.20`)
  3. Topic Coverage and Distribution (`0.20`)
  4. Theory-Practical Balance (`0.15`)
  5. Curriculum Progression and Coherence (`0.15`)
  6. Assessment Alignment (`0.10`)
- **Processing**: Evaluates each dimension (`0–100`), marks unassessable dimensions (e.g., missing assessment marks) as `not_assessable`, dynamically renormalizes effective weights across assessable dimensions (`sum == 1.0`), and maps scores to interpretation bands (`High Readiness >= 85`, `Good Readiness 70–84.99`, `Moderate Readiness 55–69.99`, `Needs Improvement < 55`). Supports version comparison (`POST /api/cri/compare`).
- **Limitations**: CRI is a proposed project-specific heuristic index for structural readiness—not a standardized accreditation score or measure of classroom teaching quality.

---

## Stage 7: Predictive Curriculum Risk Assessment (PCRA)
- **Backend Files**: `backend/app/routes/pcra.py`, `backend/app/services/pcra_service.py`, `backend/app/services/pcra_store.py`
- **Frontend Files**: `frontend/src/components/CurriculumRiskDashboard.jsx`
- **Purpose**: Deterministic rule-based vulnerability scanner detecting structural and pedagogical risks with page citations.
- **Categories (6)**: Learning Outcome Risk, Topic Coverage Risk, Theory-Practical Balance Risk, Assessment Alignment Risk, Curriculum Redundancy Risk, Curriculum Progression Risk.
- **Scoring & Lifecycle**:
  - `Risk Score = Likelihood (1–5) × Impact (1–5) × 4` (`4–100`), classified into `Critical (80–100)`, `High (60–79)`, `Medium (35–59)`, `Low (4–34)`.
  - Separates confirmed academic risks from insufficient-evidence / institutional boilerplate observations (`is_insufficient_evidence=True`).
  - Multi-version comparison reconciles 100% of baseline and target risks into `resolved_with_evidence`, `persistent`, `reduced_in_severity`, `increased_in_severity`, `no_longer_assessable` (phased-out courses), `newly_detected`, and `unconfirmed_review_findings`.
- **Limitations**: PCRA is a rule-based syllabus inspection prototype, not a scientifically validated prediction of student academic performance.

---

## Stage 8: Bloom's Taxonomy Outcome Evaluation
- **Backend Files**: `backend/app/routes/blooms.py`, `backend/app/services/blooms_service.py`, `backend/app/services/blooms_store.py`
- **Frontend Files**: `frontend/src/components/BloomsTaxonomyDashboard.jsx`
- **Purpose**: Evaluates Course Outcomes (COs) across the 6 cognitive levels of Revised Bloom's Taxonomy (`L1 Remember` through `L6 Create`).
- **Processing**:
  - Uses contextual action-verb + object-phrase disambiguation (not a naive verb dictionary alone—polysemous verbs like *Demonstrate*, *Design*, *Build* adjust based on target object).
  - Flags compound/multi-tier or vague outcomes for faculty review (`Needs Faculty Review`) and scores outcome quality (`Clarity`, `Measurability`, `Specificity`).
  - Aggregates LOTS (`L1–L2`) vs HOTS (`L3–L6`), average cognitive level (`1.0–6.0`), and canonical aligned-subject comparisons (`MMC103 → 1MMC102`, `MMC104 → 1MMC105`).
  - Supports faculty review status & level overrides (`PATCH /api/blooms/review/{id}/{co_id}`).
- **Limitations**: Classifications are AI-assisted pedagogical recommendations requiring faculty confirmation.

---

## Stage 9: Integrated Curriculum Analytics Dashboard
- **Backend Files**: `backend/app/routes/analytics.py`, `backend/app/services/analytics_service.py`
- **Frontend Files**: `frontend/src/components/IntegratedAnalyticsDashboard.jsx`
- **Purpose**: Consolidates Stages 5–8 into a single executive overview without duplicating or altering module algorithms.
- **Endpoints**:
  - `GET /api/analytics/overview?base_doc_id=...&target_doc_id=...` (read-only aggregation of persisted results; missing modules stay unavailable/`null`, never coerced to `0`).
  - `POST /api/analytics/analyze` (evaluates only missing Stage 5–8 modules and persists them into their native stores).
- **Outputs**: 8 executive KPIs, Stage 5–8 visual summaries, navigation links to/from all 4 detailed dashboards, curriculum evolution synthesis, and academic integrity caveats.

---

## Stage 10: Comprehensive PDF Report Generation
- **Backend Files**: `backend/app/routes/reports.py`, `backend/app/services/report_service.py`
- **Frontend Files**: `frontend/src/components/ReportGenerator.jsx`
- **Purpose**: Generates publication-grade, uniquely named PDF reports on disk using ReportLab (`reportlab`) and streams genuine `application/pdf` binaries.
- **Endpoints**: `POST /api/reports/generate`, `GET /api/reports/download/{report_id_or_filename}`, `GET /api/reports/list`.
- **Report Features**: Supports both Complete Integrated Reports and Selective-Module Reports (`include_stage5..9`), Cover Page, Table of Contents, Executive Summary, Document Inventory, Stage 5–9 chapters with ReportLab vector bar charts, wrapped multi-page tables, Conclusion & Recommendations, Methodology & Limitations, and Appendix with source page indices.
