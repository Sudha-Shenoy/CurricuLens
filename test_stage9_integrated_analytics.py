"""
CurricuLens Stage 9: Integrated Curriculum Analytics Dashboard Test Suite
Validates:
  - Validation and error handling (404 missing docs, 400 identical/unstructured docs)
  - Missing and partially available module handling (zero fabrication, no silent 0 coercion)
  - Full integration across Stages 5-8 using actual MCA 2024 & 2026 syllabi
  - Canonical subject mapping preservation and mathematical consistency
  - Persistence reuse (avoiding duplicate calculations)
  - Academic integrity disclaimers and evolution caveats
"""

import sys
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app
from app.services.document_store import get_document, save_document, delete_document
from app.services.cri_store import save_cri_analysis, CRI_DIR
from app.services.cri_service import calculate_cri
from app.services.blooms_service import analyze_blooms_taxonomy
from app.services.blooms_store import save_blooms_analysis, BLOOMS_DIR
from app.services.auth_service import register_user, USERS_FILE, SESSIONS_FILE
import json
import uuid


class TestStage9IntegratedAnalytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.test_email = f"s9_test_{uuid.uuid4().hex[:8]}@curriculens.local"
        auth_res = register_user("Stage 9 QA", cls.test_email, "Stage9Pass#2026", "Stage9Pass#2026")
        cls.test_token = auth_res["token"]
        cls.client.headers.update({"Authorization": f"Bearer {cls.test_token}"})
        cls.cleanup_doc_ids = ["s9_mock_base", "s9_mock_target", "s9_unstructured_a", "s9_unstructured_b"]

        # Create clean isolated structured mock docs for missing/partial tests
        mock_struct_base = {
            "filename": "mock_base_2023.pdf",
            "metadata": {"regulation_year": "2023"},
            "subjects": [
                {
                    "subject_code": "CS201",
                    "subject_title": "Data Structures",
                    "credits": "4",
                    "teaching_hours": "3:0:2",
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                    "examination_type": "IPCC",
                    "source_page": 1,
                    "units": [
                        {"unit_number": i, "unit_title": f"Unit {i}", "topics": [f"Topic {i}.1", f"Topic {i}.2", f"Topic {i}.3"], "source_page": i}
                        for i in range(1, 6)
                    ],
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Explain linear data structures and arrays", "source_page": 5},
                        {"outcome_id": "CO2", "description": "Implement linked lists and stacks", "source_page": 5},
                    ],
                }
            ],
        }
        mock_struct_target = {
            "filename": "mock_target_2025.pdf",
            "metadata": {"regulation_year": "2025"},
            "subjects": [
                {
                    "subject_code": "CS201",
                    "subject_title": "Data Structures and Algorithms",
                    "credits": "4",
                    "teaching_hours": "3:0:2",
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                    "examination_type": "IPCC",
                    "source_page": 1,
                    "units": [
                        {"unit_number": i, "unit_title": f"Unit {i}", "topics": [f"Topic {i}.1", f"Topic {i}.2", f"Topic {i}.3", f"Topic {i}.4"], "source_page": i}
                        for i in range(1, 6)
                    ],
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Analyze time and space complexity of algorithms", "source_page": 5},
                        {"outcome_id": "CO2", "description": "Design balanced trees and graph algorithms", "source_page": 5},
                    ],
                }
            ],
        }

        save_document("s9_mock_base", {"doc_id": "s9_mock_base", "filename": "mock_base_2023.pdf", "total_pages": 5, "structured_data": mock_struct_base})
        save_document("s9_mock_target", {"doc_id": "s9_mock_target", "filename": "mock_target_2025.pdf", "total_pages": 5, "structured_data": mock_struct_target})
        save_document("s9_unstructured_a", {"doc_id": "s9_unstructured_a", "filename": "raw_a.pdf", "total_pages": 2})
        save_document("s9_unstructured_b", {"doc_id": "s9_unstructured_b", "filename": "raw_b.pdf", "total_pages": 2})

    @classmethod
    def tearDownClass(cls):
        for did in cls.cleanup_doc_ids:
            delete_document(did)
            for folder in (CRI_DIR, BLOOMS_DIR):
                p = folder / f"{did}.json"
                if p.exists():
                    p.unlink(missing_ok=True)
            comp_b = BLOOMS_DIR / "comp_s9_mock_base_s9_mock_target.json"
            if comp_b.exists():
                comp_b.unlink(missing_ok=True)
        for fpath, key_match in ((USERS_FILE, lambda k, v: k != cls.test_email), (SESSIONS_FILE, lambda k, v: k != cls.test_token)):
            if fpath.exists():
                try:
                    data = json.loads(fpath.read_text(encoding="utf-8"))
                    fpath.write_text(json.dumps({k: v for k, v in data.items() if key_match(k, v)}, indent=2), encoding="utf-8")
                except Exception:
                    pass

    def test_01_validation_missing_and_identical_docs(self):
        """1. Returns 404 for nonexistent document IDs and 400 for identical IDs."""
        r_missing = self.client.get("/api/analytics/overview", params={"base_doc_id": "nonexistent_x", "target_doc_id": "doc_2026_test"})
        self.assertEqual(r_missing.status_code, 404)

        r_same = self.client.get("/api/analytics/overview", params={"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2024_test"})
        self.assertEqual(r_same.status_code, 400)

    def test_02_unstructured_documents_handling(self):
        """2. Unstructured docs report not_analyzed without fabricating numbers, and POST analyze rejects 400."""
        r_get = self.client.get("/api/analytics/overview", params={"base_doc_id": "s9_unstructured_a", "target_doc_id": "s9_unstructured_b"})
        self.assertEqual(r_get.status_code, 200)
        data = r_get.json()
        self.assertFalse(data["documents"]["baseline"]["is_structured"])
        self.assertFalse(data["kpis"]["total_subjects"]["available"])
        self.assertIsNone(data["kpis"]["total_subjects"]["base"])
        self.assertEqual(data["overall_status"], "not_analyzed")

        r_post = self.client.post("/api/analytics/analyze", json={"base_doc_id": "s9_unstructured_a", "target_doc_id": "s9_unstructured_b"})
        self.assertEqual(r_post.status_code, 400)

    def test_03_unanalyzed_and_partial_module_availability(self):
        """3. Verifies missing modules stay unavailable (None, not 0) and partial states are accurately surfaced."""
        # Step A: Neither document has any Stage 5-8 analyses stored
        r_empty = self.client.get("/api/analytics/overview", params={"base_doc_id": "s9_mock_base", "target_doc_id": "s9_mock_target"})
        self.assertEqual(r_empty.status_code, 200)
        d0 = r_empty.json()
        self.assertEqual(d0["overall_status"], "not_analyzed")
        self.assertEqual(d0["data_availability"]["stage5_semantic_comparison"], "not_analyzed")
        self.assertEqual(d0["data_availability"]["stage6_cri"], "not_analyzed")
        self.assertEqual(d0["data_availability"]["stage7_pcra"], "not_analyzed")
        self.assertEqual(d0["data_availability"]["stage8_blooms"], "not_analyzed")
        self.assertFalse(d0["kpis"]["curriculum_readiness_index"]["available"])
        self.assertIsNone(d0["kpis"]["curriculum_readiness_index"]["base_score"])
        self.assertFalse(d0["kpis"]["total_identified_risks"]["available"])
        self.assertFalse(d0["kpis"]["hots_percentage"]["available"])
        # Structural KPIs ARE available because docs are structured
        self.assertTrue(d0["kpis"]["total_subjects"]["available"])
        self.assertEqual(d0["kpis"]["total_subjects"]["base"], 1)
        self.assertEqual(d0["kpis"]["total_subjects"]["target"], 1)

        # Step B: Analyze ONLY baseline CRI and both Bloom's -> partial state
        base_doc = get_document("s9_mock_base")
        target_doc = get_document("s9_mock_target")
        cri_base = calculate_cri(base_doc["structured_data"], doc_id="s9_mock_base")
        save_cri_analysis("s9_mock_base", cri_base)

        bl_base = analyze_blooms_taxonomy(base_doc["structured_data"], doc_id="s9_mock_base")
        bl_target = analyze_blooms_taxonomy(target_doc["structured_data"], doc_id="s9_mock_target")
        save_blooms_analysis("s9_mock_base", bl_base)
        save_blooms_analysis("s9_mock_target", bl_target)

        r_partial = self.client.get("/api/analytics/overview", params={"base_doc_id": "s9_mock_base", "target_doc_id": "s9_mock_target"})
        self.assertEqual(r_partial.status_code, 200)
        dp = r_partial.json()
        self.assertEqual(dp["overall_status"], "partial")
        self.assertEqual(dp["data_availability"]["stage5_semantic_comparison"], "not_analyzed")
        self.assertEqual(dp["data_availability"]["stage6_cri"], "partial")
        self.assertEqual(dp["data_availability"]["stage7_pcra"], "not_analyzed")
        self.assertEqual(dp["data_availability"]["stage8_blooms"], "complete")

        # Partial CRI has base_score, no target_score, no delta
        self.assertIsNotNone(dp["kpis"]["curriculum_readiness_index"]["base_score"])
        self.assertIsNone(dp["kpis"]["curriculum_readiness_index"]["target_score"])
        self.assertIsNone(dp["kpis"]["curriculum_readiness_index"]["delta"])

        # Bloom's is complete
        self.assertTrue(dp["stage8_blooms"]["available"])
        self.assertIsNotNone(dp["kpis"]["hots_percentage"]["target_pct"])
        self.assertTrue(
            any("Semantic Syllabus Comparison" in m for m in dp["curriculum_evolution"]["missing_modules"])
        )

    def test_04_real_mca_2024_vs_2026_full_integration(self):
        """4. Full integration over actual 2024 & 2026 MCA syllabi across all 4 stages."""
        base_doc = get_document("doc_2024_test")
        target_doc = get_document("doc_2026_test")
        self.assertIsNotNone(base_doc, "doc_2024_test must exist in document store")
        self.assertIsNotNone(target_doc, "doc_2026_test must exist in document store")

        # Execute POST /api/analytics/analyze to ensure all 4 modules are populated & persisted
        resp = self.client.post(
            "/api/analytics/analyze",
            json={"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2026_test", "force_refresh": False},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertTrue(data["success"])
        self.assertEqual(data["overall_status"], "complete")
        for mod_key in ("stage5_semantic_comparison", "stage6_cri", "stage7_pcra", "stage8_blooms"):
            self.assertEqual(data["data_availability"][mod_key], "complete")

        # Verify 8 KPI cards match audited ground truth
        kpis = data["kpis"]
        self.assertEqual(kpis["total_subjects"]["base"], 6)
        self.assertEqual(kpis["total_subjects"]["target"], 7)
        self.assertEqual(kpis["total_subjects"]["delta"], 1)

        self.assertEqual(kpis["total_course_outcomes"]["base"], 25)
        self.assertEqual(kpis["total_course_outcomes"]["target"], 32)
        self.assertEqual(kpis["total_course_outcomes"]["delta"], 7)

        self.assertEqual(kpis["total_topics"]["base"], 266)
        self.assertEqual(kpis["total_topics"]["target"], 338)
        self.assertEqual(kpis["total_topics"]["delta"], 72)

        # Stage 5 KPIs & canonical alignments
        s5 = data["stage5_semantic_comparison"]
        self.assertTrue(s5["available"])
        self.assertEqual(s5["statistics"]["aligned_subjects_count"], 2)
        self.assertEqual(s5["statistics"]["added_subjects_count"], 5)
        self.assertEqual(s5["statistics"]["removed_subjects_count"], 4)
        self.assertEqual(s5["statistics"]["total_topics_analyzed"], 555)
        self.assertEqual(s5["statistics"]["unchanged_topics"], 14)
        self.assertEqual(s5["statistics"]["modified_topics"], 22)
        self.assertEqual(s5["statistics"]["added_topics"], 289)
        self.assertEqual(s5["statistics"]["removed_topics"], 217)
        self.assertEqual(s5["statistics"]["needs_review_topics"], 13)
        aligned_pairs = {(a["base_subject_code"], a["target_subject_code"]) for a in s5["aligned_subjects"]}
        self.assertIn(("MMC103", "1MMC102"), aligned_pairs)
        self.assertIn(("MMC104", "1MMC105"), aligned_pairs)

        # Stage 6 CRI KPIs & 6 dimensions
        s6 = data["stage6_cri"]
        self.assertEqual(kpis["curriculum_readiness_index"]["base_score"], 92.03)
        self.assertEqual(kpis["curriculum_readiness_index"]["target_score"], 94.94)
        self.assertEqual(kpis["curriculum_readiness_index"]["delta"], 2.91)
        self.assertEqual(len(s6["dimensions_comparison"]), 6)

        # Stage 7 PCRA KPIs & reconciled lifecycle
        s7 = data["stage7_pcra"]
        self.assertEqual(kpis["total_identified_risks"]["base_count"], 12)
        self.assertEqual(kpis["total_identified_risks"]["base_points"], 460)
        self.assertEqual(kpis["total_identified_risks"]["target_confirmed_count"], 4)
        self.assertEqual(kpis["total_identified_risks"]["target_observed_count"], 4)
        self.assertEqual(kpis["total_identified_risks"]["target_confirmed_points"], 132)
        self.assertEqual(kpis["total_identified_risks"]["target_observed_points"], 132)
        self.assertEqual(kpis["total_identified_risks"]["reduction_pct"], 71.3)
        self.assertEqual(kpis["high_and_critical_risks"]["base_total"], 1)
        self.assertEqual(kpis["high_and_critical_risks"]["target_total"], 0)
        self.assertTrue(s7["comparison"]["is_mathematically_reconciled"])
        self.assertEqual(s7["comparison"]["resolved_risks_count"], 4)
        self.assertEqual(s7["comparison"]["persistent_risks_count"], 2)
        self.assertEqual(s7["comparison"]["newly_detected_risks_count"], 2)
        self.assertEqual(s7["comparison"]["no_longer_assessable_count"], 6)
        self.assertEqual(s7["comparison"]["unconfirmed_findings_count"], 0)

        # Stage 8 Bloom's KPIs & 6 cognitive levels
        s8 = data["stage8_blooms"]
        self.assertEqual(kpis["hots_percentage"]["base_pct"], 76.0)
        self.assertEqual(kpis["hots_percentage"]["target_pct"], 87.5)
        self.assertEqual(kpis["hots_percentage"]["delta_pct"], 11.5)
        self.assertEqual(len(s8["level_comparisons"]), 6)
        self.assertEqual(s8["baseline"]["average_cognitive_level"], 3.4)
        self.assertEqual(s8["target"]["average_cognitive_level"], 3.62)

        # Academic integrity disclaimers
        self.assertIn("academic_disclaimer", s6)
        self.assertIn("academic_disclaimer", s7)
        self.assertIn("academic_disclaimer", s8)
        self.assertIn("does not automatically prove", data["curriculum_evolution"]["interpretation_caveat"].lower())

        # GET /api/analytics/overview reuses stored comparison IDs without re-computing
        resp_get = self.client.get("/api/analytics/overview", params={"base_doc_id": "doc_2024_test", "target_doc_id": "doc_2026_test"})
        self.assertEqual(resp_get.status_code, 200)
        data_get = resp_get.json()
        self.assertEqual(
            data_get["stage5_semantic_comparison"]["comparison_id"],
            data["stage5_semantic_comparison"]["comparison_id"],
        )
        self.assertEqual(
            data_get["stage7_pcra"]["comparison"]["comparison_id"],
            data["stage7_pcra"]["comparison"]["comparison_id"],
        )

    def test_05_cache_invalidation_on_restructure(self):
        """5. Re-structuring a document invalidates stale CRI, PCRA, and Bloom's caches."""
        from app.services.cri_store import get_cri_analysis
        from app.services.pcra_store import get_pcra_analysis
        from app.services.blooms_store import get_blooms_analysis

        temp_id = "s9_cache_inv_temp"
        save_document(
            temp_id,
            {
                "doc_id": temp_id,
                "filename": "cache_inv_test.pdf",
                "total_pages": 2,
                "pages": [
                    {
                        "page_number": 1,
                        "text": "Master of Computer Applications\nCourse Code: CS101\nTitle: Systems\nCredits: 4\nModule-1\nIntro: Kernel, Threads, IPC.\nCourse outcomes:\nCO1: Analyze process scheduling.\n",
                    }
                ],
                "full_text": "Master of Computer Applications\nCourse Code: CS101\nTitle: Systems\nCredits: 4\nModule-1\nIntro: Kernel, Threads, IPC.\nCourse outcomes:\nCO1: Analyze process scheduling.\n",
            },
        )
        try:
            r1 = self.client.post(f"/api/structure/{temp_id}")
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(self.client.get(f"/api/cri/{temp_id}").status_code, 200)
            self.assertEqual(self.client.get(f"/api/pcra/{temp_id}").status_code, 200)
            self.assertEqual(self.client.get(f"/api/blooms/analysis/{temp_id}").status_code, 200)
            self.assertIsNotNone(get_cri_analysis(temp_id))
            self.assertIsNotNone(get_pcra_analysis(temp_id))
            self.assertIsNotNone(get_blooms_analysis(temp_id))

            # Re-structuring must clear stale caches so stale evaluations are never served
            r2 = self.client.post(f"/api/structure/{temp_id}")
            self.assertEqual(r2.status_code, 200)
            self.assertIsNone(get_cri_analysis(temp_id))
            self.assertIsNone(get_pcra_analysis(temp_id))
            self.assertIsNone(get_blooms_analysis(temp_id))
        finally:
            from app.services.analytics_service import invalidate_document_caches
            invalidate_document_caches(temp_id)
            delete_document(temp_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
