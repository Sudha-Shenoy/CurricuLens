"""
CurricuLens Stage 6 CRI Comprehensive Test Suite
Tests Curriculum Readiness Index (CRI) calculation, weight renormalization,
edge cases, comparisons, store persistence, and route handlers across 14 scenarios.
"""

import sys
import unittest
from pathlib import Path

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from fastapi import HTTPException
from app.services.cri_service import (
    calculate_cri,
    compare_cri,
    get_interpretation_band,
    DEFAULT_CRI_WEIGHTS,
    DIMENSION_METADATA,
    INTERPRETATION_BANDS,
)
from app.services.cri_store import (
    save_cri_analysis,
    get_cri_analysis,
    save_cri_comparison,
    get_cri_comparison,
)
from app.services.document_store import get_document
from app.routes.cri import (
    get_cri_framework,
    analyze_cri_endpoint,
    compare_cri_endpoint,
    get_cri_analysis_endpoint,
    CRIAnalyzeRequest,
    CRICompareRequest,
)


class TestCurriculumReadinessIndex(unittest.TestCase):

    def test_01_complete_syllabus_evaluation(self):
        """1. Full evaluation on actual complete 2024 syllabus."""
        doc = get_document("doc_2024_test")
        self.assertIsNotNone(doc, "doc_2024_test should exist in session store")
        cri = calculate_cri(doc["structured_data"], doc_id="doc_2024_test")
        self.assertEqual(cri["status"], "completed")
        self.assertIsNotNone(cri["cri_score"])
        self.assertGreaterEqual(cri["cri_score"], 85.0)
        self.assertEqual(cri["band"], "High Readiness")
        self.assertEqual(cri["evidence_coverage"], 100.0)
        self.assertEqual(len(cri["dimensions"]), 6)
        for dim_id, dim in cri["dimensions"].items():
            self.assertEqual(dim["status"], "assessable")
            self.assertIsNotNone(dim["score"])

    def test_02_missing_course_outcomes_handling(self):
        """2. Syllabus with missing COs gets score 0 for Dimension 2 and OBE gap."""
        mock_data = {
            "filename": "missing_cos.pdf",
            "subjects": [
                {
                    "subject_code": "CS101",
                    "subject_title": "Core Programming",
                    "credits": "4",
                    "teaching_hours": "3:0:2",
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                    "examination_type": "Integrated (Theory + Practical)",
                    "units": [{"unit_number": 1, "topics": ["Basics"]}],
                    "course_outcomes": [],  # Empty COs
                }
            ],
        }
        cri = calculate_cri(mock_data)
        self.assertEqual(cri["status"], "completed")
        lo_dim = cri["dimensions"]["learning_outcome_coverage"]
        self.assertEqual(lo_dim["score"], 0.0)
        self.assertTrue(any("Course Outcomes" in g for g in lo_dim["gaps"]))

    def test_03_missing_assessment_renormalization(self):
        """3. Missing assessments: Dimension 6 marked not_assessable and remaining weights renormalized."""
        mock_data = {
            "filename": "no_assessment.pdf",
            "subjects": [
                {
                    "subject_code": "CS101",
                    "subject_title": "Algorithms",
                    "credits": "4",
                    "teaching_hours": "4:0:0",
                    "cie_marks": None,  # No marks
                    "see_marks": None,
                    "total_marks": None,
                    "examination_type": None,
                    "units": [
                        {"unit_number": i, "topics": [f"Topic {i}.1", f"Topic {i}.2", f"Topic {i}.3"]}
                        for i in range(1, 6)
                    ],
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Apply algorithmic problem solving methodologies"}
                    ],
                }
            ],
        }
        cri = calculate_cri(mock_data)
        self.assertEqual(cri["status"], "completed")
        assess_dim = cri["dimensions"]["assessment_alignment"]
        self.assertEqual(assess_dim["status"], "not_assessable")
        self.assertIsNone(assess_dim["score"])
        # Nominal weight is 0.10, so assessable sum is 0.90 -> evidence coverage is 90.0%
        self.assertEqual(cri["evidence_coverage"], 90.0)
        # Sum of effective weights of assessable dimensions must equal 1.00
        eff_sum = sum(d["effective_weight"] for d in cri["dimensions"].values() if d["status"] == "assessable")
        self.assertAlmostEqual(eff_sum, 1.00, places=2)

    def test_04_incomplete_modular_units(self):
        """4. Detects subjects with fewer than standard 5 modules."""
        mock_data = {
            "filename": "incomplete_units.pdf",
            "subjects": [
                {
                    "subject_code": "CS102",
                    "subject_title": "Database Systems",
                    "credits": "3",
                    "teaching_hours": "3:0:0",
                    "units": [{"unit_number": 1, "topics": ["SQL"]}],  # Only 1 unit instead of 5
                    "course_outcomes": [],
                }
            ],
        }
        cri = calculate_cri(mock_data)
        struct_dim = cri["dimensions"]["structural_completeness"]
        self.assertLess(struct_dim["score"], 80.0)
        self.assertLess(struct_dim["indicators"]["modular_breakdown_fidelity"], 0.5)

    def test_05_theory_only_syllabus_penalization(self):
        """5. Syllabus with 0 practical components is flagged."""
        mock_data = {
            "filename": "pure_theory.pdf",
            "subjects": [
                {
                    "subject_code": f"TH10{i}",
                    "subject_title": f"Pure Theory Subject {i}",
                    "credits": "3",
                    "teaching_hours": "3:0:0",
                    "examination_type": "Theory",
                    "units": [{"unit_number": j, "topics": ["Concept"]} for j in range(1, 6)],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Understand core concepts"}],
                }
                for i in range(1, 5)
            ],
        }
        cri = calculate_cri(mock_data)
        tp_dim = cri["dimensions"]["theory_practical_balance"]
        self.assertEqual(tp_dim["indicators"]["practical_course_ratio"], 0.0)
        self.assertEqual(tp_dim["score"], 0.0)
        self.assertTrue(any("zero dedicated or integrated" in g for g in tp_dim["gaps"]))

    def test_06_balanced_theory_practical_syllabus(self):
        """6. Syllabus with dedicated lab and integrated courses achieves high score."""
        mock_data = {
            "filename": "balanced_scheme.pdf",
            "subjects": [
                {"subject_code": "CS101", "subject_title": "Theory Course", "credits": "3", "examination_type": "Theory", "units": [{"unit_number": 1, "topics": ["T"]}], "course_outcomes": []},
                {"subject_code": "CS102", "subject_title": "Integrated Tech", "credits": "4", "examination_type": "Integrated (Theory + Practical)", "units": [{"unit_number": 1, "topics": ["T"]}], "course_outcomes": []},
                {"subject_code": "CSL103", "subject_title": "Programming Lab", "credits": "2", "examination_type": "Practical", "units": [{"unit_number": 1, "topics": ["T"]}], "course_outcomes": []},
            ],
        }
        cri = calculate_cri(mock_data)
        tp_dim = cri["dimensions"]["theory_practical_balance"]
        self.assertGreaterEqual(tp_dim["score"], 85.0)

    def test_07_insufficient_data_handling(self):
        """7. Empty subjects document triggers insufficient_data status."""
        empty_data = {"filename": "blank.pdf", "subjects": []}
        cri = calculate_cri(empty_data)
        self.assertEqual(cri["status"], "insufficient_data")
        self.assertIsNone(cri["cri_score"])
        self.assertEqual(cri["band"], "Insufficient Data")
        self.assertEqual(cri["evidence_coverage"], 0.0)

    def test_08_custom_weights_application(self):
        """8. Custom weights are accepted and normalized."""
        doc = get_document("doc_2024_test")
        custom_w = {
            "structural_completeness": 0.50,
            "learning_outcome_coverage": 0.50,
            "topic_coverage_distribution": 0.0,
            "theory_practical_balance": 0.0,
            "curriculum_progression": 0.0,
            "assessment_alignment": 0.0,
        }
        cri = calculate_cri(doc["structured_data"], custom_weights=custom_w)
        self.assertEqual(cri["status"], "completed")
        self.assertAlmostEqual(cri["dimensions"]["structural_completeness"]["nominal_weight"], 0.50, places=2)
        self.assertAlmostEqual(cri["dimensions"]["learning_outcome_coverage"]["nominal_weight"], 0.50, places=2)

    def test_09_weight_renormalization_mathematical_integrity(self):
        """9. Mathematical invariant: sum of effective weights for assessable dimensions == 1.0."""
        doc = get_document("doc_2026_test")
        cri = calculate_cri(doc["structured_data"])
        eff_weights = [d["effective_weight"] for d in cri["dimensions"].values() if d["status"] == "assessable"]
        self.assertAlmostEqual(sum(eff_weights), 1.000, places=3)

    def test_10_interpretation_bands(self):
        """10. Verify interpretation bands mapping."""
        self.assertEqual(get_interpretation_band(95.0)["band"], "High Readiness")
        self.assertEqual(get_interpretation_band(78.5)["band"], "Good Readiness")
        self.assertEqual(get_interpretation_band(62.0)["band"], "Moderate Readiness")
        self.assertEqual(get_interpretation_band(48.0)["band"], "Low Readiness")
        self.assertEqual(get_interpretation_band(25.0)["band"], "Critical Readiness")
        self.assertEqual(get_interpretation_band(None)["band"], "Insufficient Data")

    def test_11_curriculum_comparison(self):
        """11. Compare 2024 and 2026 syllabi."""
        d24 = get_document("doc_2024_test")
        d26 = get_document("doc_2026_test")
        c24 = calculate_cri(d24["structured_data"], doc_id="doc_2024_test")
        c26 = calculate_cri(d26["structured_data"], doc_id="doc_2026_test")

        comp = compare_cri(c24, c26, "2024 Scheme", "2026 Scheme")
        self.assertIsNotNone(comp["overall_delta"])
        self.assertEqual(comp["overall_trend"], "improved")
        self.assertIn("topic_coverage_distribution", comp["dimensions"])
        self.assertGreater(comp["dimensions"]["topic_coverage_distribution"]["delta"], 0)

    def test_12_store_persistence(self):
        """12. Store persistence and caching."""
        sample_analysis = {
            "analysis_id": "test_analysis_123",
            "cri_score": 88.5,
            "band": "High Readiness",
            "status": "completed",
        }
        save_cri_analysis("test_analysis_123", sample_analysis)
        loaded = get_cri_analysis("test_analysis_123")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["cri_score"], 88.5)

    def test_13_api_endpoints_validation(self):
        """13. API route logic: framework, analyze, compare, get."""
        # 1. Framework
        fw = get_cri_framework()
        self.assertTrue(fw["success"])
        self.assertEqual(len(fw["dimensions"]), 6)
        self.assertEqual(len(fw["interpretation_bands"]), 5)

        # 2. Analyze
        an = analyze_cri_endpoint(CRIAnalyzeRequest(doc_id="doc_2024_test"))
        self.assertTrue(an["success"])
        self.assertIn("analysis", an)
        self.assertGreaterEqual(an["analysis"]["cri_score"], 85.0)

        # 3. Compare
        cp = compare_cri_endpoint(
            CRICompareRequest(base_doc_id="doc_2024_test", target_doc_id="doc_2026_test")
        )
        self.assertTrue(cp["success"])
        self.assertIn("comparison", cp)
        self.assertEqual(cp["comparison"]["overall_trend"], "improved")

        # 4. Get by doc_id
        fetched = get_cri_analysis_endpoint("doc_2024_test")
        self.assertTrue(fetched["success"])
        self.assertEqual(fetched["analysis"]["doc_id"], "doc_2024_test")

    def test_14_error_handling_nonexistent_doc(self):
        """14. Error handling: HTTPException 404 for nonexistent document ID."""
        with self.assertRaises(HTTPException) as ctx:
            analyze_cri_endpoint(CRIAnalyzeRequest(doc_id="doc_does_not_exist_999"))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_15_no_positive_reassurance_in_gaps_and_disclaimer_present(self):
        """15. Dimension and summary gaps contain only genuine weaknesses and CRI includes heuristic disclaimer."""
        for did in ("doc_2024_test", "doc_2026_test"):
            doc = get_document(did)
            cri = calculate_cri(doc["structured_data"], doc_id=did)
            positive_markers = (
                "all major structural",
                "strong bloom",
                "comprehensive, well-balanced",
                "balanced balance",
                "strong curricular",
                "clear assessment scheme",
            )
            for dim in cri["dimensions"].values():
                for g in dim.get("gaps", []):
                    self.assertFalse(
                        any(pm in g.lower() for pm in positive_markers),
                        f"Unexpected positive reassurance inside gaps: {g}",
                    )
            for g in cri["summary"].get("gaps", []):
                self.assertFalse(
                    any(pm in g.lower() for pm in positive_markers),
                    f"Unexpected positive reassurance inside summary gaps: {g}",
                )
            self.assertIn("not represent an official vtu, nba, or naac", cri["academic_disclaimer"].lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
