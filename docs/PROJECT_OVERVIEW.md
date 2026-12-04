# CurricuLens — Project Overview

## 1. Project Title
**CurricuLens — AI-Powered Curriculum Intelligence & Syllabus Evaluation System**

## 2. Abstract
**CurricuLens** is a modular full-stack academic decision-support platform built as a Master of Computer Applications (MCA) capstone project. Academic institutions revising curriculum regulations (such as transitioning from a 2024 scheme to a 2026 scheme) face slow, manual document audits across multi-page syllabus PDFs. CurricuLens automates syllabus PDF text extraction, hierarchical academic structuring (subjects, units, topics, and Course Outcomes), dense semantic comparison using transformer embeddings, multi-dimensional readiness scoring, rule-based curriculum risk discovery, Revised Bloom's Taxonomy outcome evaluation, integrated cross-stage analytics, and publication-grade PDF reporting.

All outputs preserve page-level source traceability and explicitly separate measured structural counts from heuristic/AI-assisted indicators, serving as advisory decision support for departmental faculty and Boards of Studies rather than official accreditation rulings.

---

## 3. Problem Statement
University curriculum committees and faculty reviewers face recurring operational challenges when evaluating or updating syllabus regulations:
1. **Manual Multi-PDF Auditing:** Syllabus schemes are distributed as dense, multi-page PDF documents without machine-readable schemas, making cross-scheme comparison error-prone and time-consuming.
2. **Course Renaming & Code Shifts:** Equivalent courses frequently change course codes or titles across schemes (e.g., `MMC103` → `1MMC102`, `MMC104` → `1MMC105`), causing naive line-by-line text diffs to fail or create cross-subject contamination.
3. **Unstructured Outcome Appraisal:** Verifying whether Course Outcomes (COs) emphasize Higher-Order Thinking Skills (HOTS) over Lower-Order Thinking Skills (LOTS) typically relies on subjective manual inspection or fragile verb-only lookup tables.
4. **Hidden Structural Risks:** Sparse units, missing CO declarations, theory-heavy core subjects lacking practical exposure, and cross-course topic redundancies often remain undetected until late in academic delivery.
5. **Fragmented Reporting:** Insights from syllabus diffs, readiness checks, risk registers, and Bloom's evaluations are rarely consolidated into a single traceable executive report.

---

## 4. Project Objectives
1. Validate and extract page-indexed text from single or multiple academic syllabus PDFs using PyMuPDF (`pymupdf`).
2. Parse unstructured text into structured academic hierarchies containing university/programme metadata, subjects, credits, marks, units, topics, and Course Outcomes with source page numbers.
3. Align subjects canonically across regulation versions and classify topic evolution (`unchanged`, `modified`, `added`, `removed`, `needs_review`) using `all-MiniLM-L6-v2` embeddings and cosine similarity.
4. Compute a proposed, transparent 6-dimension **Curriculum Readiness Index (CRI)** with dynamic weight renormalization when assessment metadata is unavailable.
5. Detect and track structural/pedagogical curriculum risks using a deterministic rule-based **Predictive Curriculum Risk Assessment (PCRA)** prototype (`Likelihood × Impact × 4`) with reconciled multi-version lifecycle accounting.
6. Evaluate Course Outcomes against **Revised Bloom's Taxonomy (L1–L6)** using contextual action-verb and object-phrase disambiguation, quality rubrics, and faculty review workflows.
7. Integrate Stage 5–8 insights into a unified **Integrated Analytics Dashboard (Stage 9)** and export traceable **ReportLab PDF Reports (Stage 10)**.

---

## 5. Existing System vs. Proposed System

| Aspect | Existing Manual / Naive Process | Proposed CurricuLens System |
|---|---|---|
| **Document Parsing** | Manual reading of 20–50+ page PDFs | Automated PyMuPDF extraction + multi-subject academic structuring with page traceability |
| **Version Comparison** | Side-by-side manual checking or exact text diff | Canonical subject crosswalk + dense semantic embeddings (`all-MiniLM-L6-v2`) with manual review queue |
| **Readiness Check** | Subjective checklist review | Proposed 6-dimension weighted CRI heuristic (`0–100`) with weight tuning and renormalization |
| **Risk Discovery** | Ad-hoc identification during delivery | Deterministic rule-based PCRA engine across 6 vulnerability categories and reconciled lifecycles |
| **Outcome Audit** | Manual verb matching | Contextual Bloom's classification (L1–L6), quality rubric scoring, ambiguity flagging, and faculty override |
| **Reporting** | Manually assembled spreadsheets/Word summaries | Consolidated Stage 9 dashboard + automated multi-chapter ReportLab PDF generator with vector charts |

---

## 6. Scope and Limitations

### Scope
- Designed for semester/regulation syllabus PDFs (demonstrated and tested on VTU 1st-Semester MCA 2024 and 2026 schemes).
- Runs locally on Windows 11 with a React + Vite frontend and FastAPI + Python backend using file-backed JSON persistence.

### Honest Limitations
1. **Text-Based PDF Dependency:** Scanned image-only PDFs are detected and flagged as requiring external OCR preprocessing; CurricuLens does not include built-in OCR.
2. **Heuristic Nature of Scores:** CRI, PCRA severity scores, and Bloom's cognitive classifications are advisory decision-support heuristics—not universally standardized metrics, scientifically validated predictors of student grades, or official VTU/NBA/NAAC accreditation certifications.
3. **Numerical Score Caveat:** Increases in topic counts, CO counts, CRI scores, or HOTS proportions summarize documented syllabus text and do not automatically prove superior teaching quality or student learning attainment.
4. **Canonical Crosswalk Scope:** Multi-version risk/cognitive subject alignment relies on Stage 5 subject matching and verified canonical subject rules; radically restructured courses may require manual committee mapping.
5. **Local JSON Persistence:** Session documents, analyses, and PDFs are persisted locally under `backend/data/` rather than a multi-tenant cloud database.
