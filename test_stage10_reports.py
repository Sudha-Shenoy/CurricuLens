"""
CurricuLens Stage 10: Comprehensive PDF Report Generation Test Suite
Validates:
  - PDF generation and genuine %PDF binary structure via PyMuPDF
  - Correct baseline & target document data accuracy (MCA 2024 vs 2026)
  - Selective module inclusion & exclusion (Stages 5-9)
  - Missing analysis and missing/identical document error handling
  - Vector charts & tables rendered cleanly with zero blank pages
  - Unique report filenames across consecutive runs
  - Download endpoint (application/pdf) and list endpoint
"""

import sys
import time
import unittest
from pathlib import Path
import pymupdf
from fastapi.testclient import TestClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app
from app.services.document_store import save_document, delete_document
from app.services.analytics_service import run_missing_integrated_analytics
from app.services.report_service import REPORTS_DIR, _load_report_index, REPORT_META_INDEX
from app.services.auth_service import register_user, USERS_FILE, SESSIONS_FILE
import json
import uuid


class TestStage10ReportGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.test_email = f"s10_test_{uuid.uuid4().hex[:8]}@curriculens.local"
        auth_res = register_user("Stage 10 QA", cls.test_email, "Stage10Pass#2026", "Stage10Pass#2026")
        cls.test_token = auth_res["token"]
        cls.client.headers.update({"Authorization": f"Bearer {cls.test_token}"})
        cls.created_files = []
        cls.cleanup_doc_ids = ["s10_unanalyzed_base", "s10_unanalyzed_target"]

        # Ensure MCA 2024 vs 2026 Stage 5-8 analyses are populated in stores
        run_missing_integrated_analytics("doc_2024_test", "doc_2026_test")

        # Create clean unanalyzed structured docs for missing-analysis PDF test
        save_document(
            "s10_unanalyzed_base",
            {
                "doc_id": "s10_unanalyzed_base",
                "filename": "unanalyzed_base_2023.pdf",
                "total_pages": 4,
                "structured_data": {
                    "filename": "unanalyzed_base_2023.pdf",
                    "metadata": {"regulation_year": "2023"},
                    "subjects": [
                        {
                            "subject_code": "MC101",
                            "subject_title": "Foundations",
                            "credits": "4",
                            "source_page": 1,
                            "units": [{"unit_number": 1, "topics": ["Intro"], "source_page": 1}],
                            "course_outcomes": [{"outcome_id": "CO1", "description": "Explain basics", "source_page": 2}],
                        }
                    ],
                },
            },
        )
        save_document(
            "s10_unanalyzed_target",
            {
                "doc_id": "s10_unanalyzed_target",
                "filename": "unanalyzed_target_2025.pdf",
                "total_pages": 4,
                "structured_data": {
                    "filename": "unanalyzed_target_2025.pdf",
                    "metadata": {"regulation_year": "2025"},
                    "subjects": [
                        {
                            "subject_code": "MC101",
                            "subject_title": "Foundations Revised",
                            "credits": "4",
                            "source_page": 1,
                            "units": [{"unit_number": 1, "topics": ["Intro", "Logic"], "source_page": 1}],
                            "course_outcomes": [{"outcome_id": "CO1", "description": "Analyze basics", "source_page": 2}],
                        }
                    ],
                },
            },
        )

    @classmethod
    def tearDownClass(cls):
        for did in cls.cleanup_doc_ids:
            delete_document(did)
        # Remove test-generated PDFs and strip from index
        created_names = set()
        for fpath in cls.created_files:
            if fpath.exists():
                created_names.add(fpath.name)
                fpath.unlink(missing_ok=True)
        if REPORT_META_INDEX.exists() and created_names:
            try:
                items = _load_report_index()
                filtered = [it for it in items if it.get("filename") not in created_names]
                with open(REPORT_META_INDEX, "w", encoding="utf-8") as f:
                    json.dump(filtered, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
        for fpath, key_match in ((USERS_FILE, lambda k, v: k != cls.test_email), (SESSIONS_FILE, lambda k, v: k != cls.test_token)):
            if fpath.exists():
                try:
                    data = json.loads(fpath.read_text(encoding="utf-8"))
                    fpath.write_text(json.dumps({k: v for k, v in data.items() if key_match(k, v)}, indent=2), encoding="utf-8")
                except Exception:
                    pass

    def test_01_error_handling_validation(self):
        """1. Handles nonexistent docs (404), identical docs (400), zero modules (400), missing download (404)."""
        r404 = self.client.post(
            "/api/reports/generate",
            json={"base_doc_id": "missing_doc_abc", "target_doc_id": "doc_2026_test"},
        )
        self.assertEqual(r404.status_code, 404)

        r_same = self.client.post(
            "/api/reports/generate",
            json={"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2024_test"},
        )
        self.assertEqual(r_same.status_code, 400)

        r_none = self.client.post(
            "/api/reports/generate",
            json={
                "base_doc_id": "doc_2024_test",
                "target_doc_id": "doc_2026_test",
                "include_stage5": False,
                "include_stage6": False,
                "include_stage7": False,
                "include_stage8": False,
                "include_stage9": False,
            },
        )
        self.assertEqual(r_none.status_code, 400)

        r_dl404 = self.client.get("/api/reports/download/does_not_exist_999.pdf")
        self.assertEqual(r_dl404.status_code, 404)

    def test_02_complete_pdf_generation_real_mca_and_download(self):
        """2. Generates complete MCA 2024 vs 2026 PDF, validates vector charts, actual metrics, and binary download."""
        resp = self.client.post(
            "/api/reports/generate",
            json={
                "base_doc_id": "doc_2024_test",
                "target_doc_id": "doc_2026_test",
                "include_stage5": True,
                "include_stage6": True,
                "include_stage7": True,
                "include_stage8": True,
                "include_stage9": True,
                "report_title": "VTU MCA Curriculum Audit Report (2024 vs 2026)",
                "institution_name": "Visvesvaraya Technological University",
                "department_name": "Department of Computer Applications",
                "prepared_by": "CurricuLens QA Suite",
            },
        )
        self.assertEqual(resp.status_code, 200)
        meta = resp.json()
        self.assertTrue(meta["success"])
        self.assertGreater(meta["page_count"], 5)
        self.assertGreater(meta["file_size_bytes"], 5000)

        pdf_path = REPORTS_DIR / meta["filename"]
        self.assertTrue(pdf_path.exists())
        self.created_files.append(pdf_path)

        # Download endpoint returns genuine PDF binary
        dl = self.client.get(meta["download_url"])
        self.assertEqual(dl.status_code, 200)
        self.assertIn("application/pdf", dl.headers.get("content-type", ""))
        self.assertTrue(dl.content.startswith(b"%PDF-"))
        self.assertEqual(len(dl.content), meta["file_size_bytes"])

        # Inspect PDF pages & content using PyMuPDF
        with pymupdf.open(stream=dl.content, filetype="pdf") as pdf_doc:
            self.assertEqual(pdf_doc.page_count, meta["page_count"])
            full_text = []
            total_drawings = 0
            for idx in range(pdf_doc.page_count):
                txt = pdf_doc[idx].get_text()
                self.assertGreater(len(txt.strip()), 30, f"Page {idx+1} should not be blank")
                full_text.append(txt)
                total_drawings += len(pdf_doc[idx].get_drawings())

            joined = "\n".join(full_text)
            # Cover & Institution details
            self.assertIn("VTU MCA Curriculum Audit Report (2024 vs 2026)", joined)
            self.assertIn("Visvesvaraya Technological University", joined)
            self.assertIn("1st sem mca 2024.pdf", joined)
            self.assertIn("1st sem mca 2026.pdf", joined)

            # Actual Semantic-Integrated metrics verified in PDF text (without internal "Stage X" labels)
            self.assertIn("Semantic Syllabus Comparison", joined)
            self.assertIn("MMC103", joined)
            self.assertIn("1MMC102", joined)
            self.assertIn("266", joined)
            self.assertIn("338", joined)
            self.assertIn("555", joined)

            self.assertIn("Curriculum Readiness Index (CRI)", joined)
            self.assertIn("92.03", joined)
            self.assertIn("94.94", joined)

            self.assertIn("Predictive Curriculum Risk Assessment (PCRA)", joined)
            self.assertIn("460", joined)
            self.assertIn("132", joined)
            self.assertIn("71.3%", joined)

            self.assertIn("Bloom's Taxonomy Outcome Evaluation", joined)
            self.assertIn("Subject-Wise Bloom", joined)
            self.assertIn("76.0%", joined)
            self.assertIn("87.5%", joined)

            self.assertIn("Integrated Curriculum Analytics Synthesis", joined)
            self.assertIn("Conclusion and Recommendations", joined)
            self.assertIn("Methodology and Limitations", joined)
            self.assertIn("Appendix", joined)
            self.assertIn("does not automatically prove superior educational quality", joined)
            self.assertIn("do not constitute official VTU, NBA, or NAAC", joined)

            # Verify no internal Stage X labels remain in user-facing PDF text
            import re
            self.assertIsNone(re.search(r"\bStage\s+(?:5|6|7|8|9|10)\b", joined))

            # Path traversal outside REPORTS_DIR must resolve to None / 404
            from app.services.report_service import get_report_file_path
            self.assertIsNone(get_report_file_path("..\\app\\main.py"))
            dl_trav = self.client.get("/api/reports/download/..%2Fmain.py")
            self.assertEqual(dl_trav.status_code, 404)

            # Verify Table of Contents page (Page 2) lists sequential sections and matching real page numbers
            toc_text = pdf_doc[1].get_text()
            self.assertIn("Table of Contents", toc_text)
            for heading in [
                "1. Executive Summary",
                "2. Document Inventory & Structural Comparison",
                "3. Semantic Syllabus Comparison",
                "4. Curriculum Readiness Index (CRI)",
                "5. Predictive Curriculum Risk Assessment (PCRA)",
                "6. Bloom's Taxonomy Outcome Evaluation",
                "7. Integrated Curriculum Analytics Synthesis",
                "8. Conclusion and Recommendations",
                "9. Methodology and Limitations",
                "10. Appendix — Metadata, Formulas & Source Traceability",
            ]:
                self.assertIn(heading, toc_text)
                self.assertIn(heading, joined)

            # Vector drawings (charts, logo, lines, borders)
            self.assertGreater(total_drawings, 30)

    def test_03_selective_module_exclusion_and_unique_filenames(self):
        """3. Selected-modules report excludes unchecked stages and uses unique filenames."""
        resp1 = self.client.post(
            "/api/reports/generate",
            json={
                "base_doc_id": "doc_2024_test",
                "target_doc_id": "doc_2026_test",
                "include_stage5": False,
                "include_stage6": True,
                "include_stage7": False,
                "include_stage8": True,
                "include_stage9": False,
                "report_title": "Selective CRI and Blooms Report",
            },
        )
        self.assertEqual(resp1.status_code, 200)
        m1 = resp1.json()
        p1 = REPORTS_DIR / m1["filename"]
        self.created_files.append(p1)

        with pymupdf.open(str(p1)) as pdf_doc:
            joined = "\n".join(pdf_doc[i].get_text() for i in range(pdf_doc.page_count))
            self.assertIn("3. Curriculum Readiness Index (CRI)", joined)
            self.assertIn("4. Bloom's Taxonomy Outcome Evaluation", joined)
            # Cover page explicitly documents excluded modules
            self.assertIn("Semantic Syllabus Comparison\nExcluded", joined)
            self.assertIn("Predictive Curriculum Risk Assessment (PCRA)\nExcluded", joined)
            self.assertIn("Integrated Curriculum Analytics\nExcluded", joined)
            # Excluded chapter headings & bodies must NOT appear
            self.assertNotIn("Canonical Subject Alignment Summary", joined)
            self.assertNotIn("Multi-Version Risk Lifecycle Reconciliation", joined)
            self.assertNotIn("Cross-Module Curriculum Evolution Findings", joined)

        # Consecutive generation yields a distinct filename
        time.sleep(0.05)
        resp2 = self.client.post(
            "/api/reports/generate",
            json={
                "base_doc_id": "doc_2024_test",
                "target_doc_id": "doc_2026_test",
                "include_stage5": False,
                "include_stage6": True,
                "include_stage7": False,
                "include_stage8": True,
                "include_stage9": False,
            },
        )
        self.assertEqual(resp2.status_code, 200)
        m2 = resp2.json()
        self.created_files.append(REPORTS_DIR / m2["filename"])
        self.assertNotEqual(m1["filename"], m2["filename"])

    def test_04_missing_analyses_handled_without_fabrication(self):
        """4. Unanalyzed documents produce a valid PDF flagging missing analyses without inventing metrics."""
        resp = self.client.post(
            "/api/reports/generate",
            json={
                "base_doc_id": "s10_unanalyzed_base",
                "target_doc_id": "s10_unanalyzed_target",
                "include_stage5": True,
                "include_stage6": True,
                "include_stage7": True,
                "include_stage8": True,
                "include_stage9": True,
                "auto_analyze_missing": False,
            },
        )
        self.assertEqual(resp.status_code, 200)
        meta = resp.json()
        p = REPORTS_DIR / meta["filename"]
        self.created_files.append(p)
        self.assertEqual(len(meta["missing_analyses"]), 4)

        with pymupdf.open(str(p)) as pdf_doc:
            joined = "\n".join(pdf_doc[i].get_text() for i in range(pdf_doc.page_count))
            self.assertIn("Semantic Comparison Not Generated", joined)
            self.assertIn("Curriculum Readiness Index Not Generated", joined)
            self.assertIn("Predictive Curriculum Risk Assessment Not Generated", joined)
            self.assertIn("Bloom's Taxonomy Evaluation Not Generated", joined)
            self.assertIn("Not Analyzed", joined)

    def test_05_list_reports_endpoint(self):
        """5. Reports list endpoint returns generated reports metadata."""
        resp = self.client.get("/api/reports/list")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertGreaterEqual(data["total"], 1)

    def test_06_production_fallback_alignment_and_methodology_disclosure(self):
        """6. Under ENABLE_NEURAL_EMBEDDINGS=false, aligns DBMS+OS (2/5/4) and discloses fallback truthfully."""
        import os
        from app.services.analytics_service import run_missing_integrated_analytics

        prev = os.environ.get("ENABLE_NEURAL_EMBEDDINGS")
        try:
            os.environ["ENABLE_NEURAL_EMBEDDINGS"] = "false"
            ov = run_missing_integrated_analytics("doc_vtu_mca_2024", "doc_vtu_mca_2026", force_refresh=True)
            st5 = ov["stage5_semantic_comparison"]["statistics"]
            self.assertEqual(st5["aligned_subjects_count"], 2)
            self.assertEqual(st5["added_subjects_count"], 5)
            self.assertEqual(st5["removed_subjects_count"], 4)
            aligned_pairs = {
                (p["base_subject_code"], p["target_subject_code"])
                for p in ov["stage5_semantic_comparison"]["aligned_subjects"]
            }
            self.assertEqual(aligned_pairs, {("MMC103", "1MMC102"), ("MMC104", "1MMC105")})

            resp = self.client.post(
                "/api/reports/generate",
                json={
                    "base_doc_id": "doc_vtu_mca_2024",
                    "target_doc_id": "doc_vtu_mca_2026",
                    "auto_analyze_missing": False,
                },
            )
            self.assertEqual(resp.status_code, 200)
            meta = resp.json()
            p = REPORTS_DIR / meta["filename"]
            self.created_files.append(p)

            with pymupdf.open(str(p)) as pdf_doc:
                joined = "\n".join(pdf_doc[i].get_text() for i in range(pdf_doc.page_count))
                self.assertEqual(pdf_doc.page_count, 15)
                self.assertNotIn("all-MiniLM-L6-v2", joined)
                self.assertNotIn("&amp;", joined)
                self.assertIn("lexical-semantic fallback", joined.lower())
                self.assertIn("No Longer Assessable", joined)
                self.assertIn("Resolved with Evidence", joined)
        finally:
            if prev is None:
                os.environ.pop("ENABLE_NEURAL_EMBEDDINGS", None)
            else:
                os.environ["ENABLE_NEURAL_EMBEDDINGS"] = prev


if __name__ == "__main__":
    unittest.main(verbosity=2)
