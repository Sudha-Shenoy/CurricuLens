"""
CurricuLens Stage 7 PCRA Comprehensive Test Suite
Validates Predictive Curriculum Risk Assessment (PCRA) across all 18 scenarios:
1. Missing learning outcomes
2. Incomplete topic coverage
3. Uneven unit distribution
4. Theory-only syllabus
5. Missing assessment information (Evidence Gap)
6. Potential duplicate topics
7. Potential curriculum progression gaps
8. Insufficient evidence handling
9. Correct risk score calculation (Likelihood * Impact * 4)
10. Severity classification (Critical, High, Medium, Low)
11. Evidence confidence scoring
12. Multiple detected risks aggregation
13. No-risk / low-risk scenario
14. Version-wise risk comparison (2024 vs 2026)
15. Risk review status updates
16. Invalid document IDs error handling (404)
17. API endpoint response validation
18. Store persistence and retrieval
"""

import sys
import unittest
from pathlib import Path

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from fastapi import HTTPException
from app.services.pcra_service import (
    analyze_curriculum_risks,
    compare_curriculum_risks,
    calculate_risk_score,
    get_severity_for_score,
    RISK_CATEGORIES,
    SEVERITY_BANDS,
    REVIEW_STATUSES,
)
from app.services.pcra_store import (
    save_pcra_analysis,
    get_pcra_analysis,
    save_pcra_comparison,
    get_pcra_comparison,
    update_risk_status,
)
from app.services.document_store import get_document
from app.routes.pcra import (
    get_pcra_framework,
    analyze_pcra_endpoint,
    compare_pcra_endpoint,
    get_pcra_analysis_endpoint,
    update_risk_status_endpoint,
    PCRAAnalyzeRequest,
    PCRACompareRequest,
    RiskStatusUpdateRequest,
)


class TestPredictiveCurriculumRiskAssessment(unittest.TestCase):

    def test_01_missing_learning_outcomes(self):
        """1. Detects subjects with missing course outcomes as Critical/High risk."""
        mock_data = {
            "filename": "missing_cos.pdf",
            "subjects": [
                {
                    "subject_code": "CS101",
                    "subject_title": "Advanced Operating Systems",
                    "credits": "4",
                    "examination_type": "Theory",
                    "units": [{"unit_number": i, "topics": [f"Topic {i}.1", f"Topic {i}.2", f"Topic {i}.3"]} for i in range(1, 6)],
                    "course_outcomes": [],  # Zero COs
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        lo_risks = [r for r in res["risks"] if r["category"] == "learning_outcome_risk" and r["rule_id"] == "RULE_LO_MISSING_COS"]
        self.assertGreaterEqual(len(lo_risks), 1)
        r = lo_risks[0]
        self.assertEqual(r["severity"], "Critical")
        self.assertEqual(r["risk_score"], 80)
        self.assertIn("CS101", r["affected_entity"])

    def test_02_incomplete_topic_coverage(self):
        """2. Detects subjects with shallow topic depth."""
        mock_data = {
            "filename": "shallow_topics.pdf",
            "subjects": [
                {
                    "subject_code": "CS102",
                    "subject_title": "Distributed Database Systems",
                    "credits": "3",
                    "examination_type": "Theory",
                    "units": [{"unit_number": i, "topics": [f"Topic {i}"]} for i in range(1, 6)],  # Only 5 topics total
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Demonstrate understanding of distributed transactions"}],
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        tc_risks = [r for r in res["risks"] if r["rule_id"] == "RULE_TC_LOW_TOTAL_DEPTH"]
        self.assertGreaterEqual(len(tc_risks), 1)
        self.assertEqual(tc_risks[0]["severity"], "Medium")

    def test_03_uneven_unit_distribution(self):
        """3. Detects sparse unit and severe unit pacing imbalance."""
        mock_data = {
            "filename": "skewed_units.pdf",
            "subjects": [
                {
                    "subject_code": "CS103",
                    "subject_title": "Compiler Design",
                    "credits": "4",
                    "examination_type": "Theory",
                    "units": [
                        {"unit_number": 1, "topics": [f"Lex {j}" for j in range(25)]},  # 25 topics
                        {"unit_number": 2, "topics": ["Syntax"]},  # 1 topic
                        {"unit_number": 3, "topics": ["Semantics"]},  # 1 topic
                        {"unit_number": 4, "topics": []},  # 0 topics
                        {"unit_number": 5, "topics": ["Code Gen"]},  # 1 topic
                    ],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Apply parsing algorithms"}],
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        sparse_risks = [r for r in res["risks"] if r["rule_id"] == "RULE_TC_SPARSE_UNIT"]
        self.assertGreaterEqual(len(sparse_risks), 1)
        self.assertEqual(sparse_risks[0]["severity"], "High")

    def test_04_theory_only_syllabus_practical_deficit(self):
        """4. Detects absence of dedicated laboratory courses."""
        mock_data = {
            "filename": "all_theory.pdf",
            "subjects": [
                {
                    "subject_code": f"TH10{i}",
                    "subject_title": f"Theory Subject {i}",
                    "credits": "3",
                    "examination_type": "Theory",
                    "units": [{"unit_number": j, "topics": [f"Topic {j}"]} for j in range(1, 6)],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Understand theory"}],
                }
                for i in range(1, 6)
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        tp_risks = [r for r in res["risks"] if r["rule_id"] == "RULE_TP_ZERO_LABS"]
        self.assertGreaterEqual(len(tp_risks), 1)
        self.assertEqual(tp_risks[0]["severity"], "Critical")

    def test_05_missing_assessment_information_evidence_gap(self):
        """5. Missing assessment schemes are flagged as Evidence Gaps, not automatic Critical failure."""
        mock_data = {
            "filename": "no_assessment.pdf",
            "subjects": [
                {
                    "subject_code": "CS105",
                    "subject_title": "Computer Networks",
                    "credits": "4",
                    "units": [{"unit_number": 1, "topics": ["OSI Layer"]}],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Analyze protocol layers"}],
                    "cie_marks": None,  # Missing
                    "see_marks": None,
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        aa_risks = [r for r in res["risks"] if r["rule_id"] == "RULE_AA_MISSING_SCHEME"]
        self.assertGreaterEqual(len(aa_risks), 1)
        self.assertTrue(aa_risks[0]["is_insufficient_evidence"])
        self.assertEqual(aa_risks[0]["severity"], "Medium")

    def test_06_potential_duplicate_topics(self):
        """6. Identifies redundant topic pairs with preserved source citations."""
        mock_data = {
            "filename": "duplicate_topics.pdf",
            "subjects": [
                {
                    "subject_code": "CS101",
                    "subject_title": "Programming in C",
                    "source_page": 2,
                    "units": [{"unit_number": 1, "topics": [{"topic": "Relational Data Types and Operators", "source_page": 3}]}],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Apply data types"}],
                },
                {
                    "subject_code": "CS103",
                    "subject_title": "Database Management Systems",
                    "source_page": 10,
                    "units": [{"unit_number": 2, "topics": [{"topic": "Relational Data Types and Operators", "source_page": 12}]}],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Apply data types"}],
                },
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        dup_risks = [r for r in res["risks"] if r["category"] == "curriculum_redundancy_risk"]
        self.assertGreaterEqual(len(dup_risks), 1)
        self.assertIn("Potential Redundant Topic", dup_risks[0]["title"])
        self.assertGreaterEqual(len(dup_risks[0]["source_pages"]), 1)

    def test_07_curriculum_progression_pillar_gap(self):
        """7. Detects omission of fundamental computer science pillars in semester."""
        mock_data = {
            "filename": "omitted_pillars.pdf",
            "subjects": [
                {
                    "subject_code": "CS101",
                    "subject_title": "Database Management Systems",
                    "units": [{"unit_number": 1, "topics": ["SQL"]}],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Query tables"}],
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        prog_risks = [r for r in res["risks"] if r["rule_id"] == "RULE_CP_CORE_PILLAR_OMISSION"]
        self.assertGreaterEqual(len(prog_risks), 1)

    def test_08_insufficient_evidence_handling(self):
        """8. Empty syllabus handles insufficient data gracefully without crashing."""
        empty_data = {"filename": "blank.pdf", "subjects": []}
        res = analyze_curriculum_risks(empty_data)
        self.assertEqual(res["status"], "insufficient_data")
        self.assertEqual(res["total_risks"], 0)

    def test_09_correct_risk_score_calculation(self):
        """9. Verifies formula: Risk Score = Likelihood * Impact * 4."""
        self.assertEqual(calculate_risk_score(1, 1), 4)
        self.assertEqual(calculate_risk_score(3, 3), 36)
        self.assertEqual(calculate_risk_score(4, 3), 48)
        self.assertEqual(calculate_risk_score(4, 4), 64)
        self.assertEqual(calculate_risk_score(5, 4), 80)
        self.assertEqual(calculate_risk_score(5, 5), 100)

    def test_10_severity_classification(self):
        """10. Verifies severity thresholds: Critical (80-100), High (60-79), Medium (35-59), Low (4-34)."""
        self.assertEqual(get_severity_for_score(90)[0], "Critical")
        self.assertEqual(get_severity_for_score(80)[0], "Critical")
        self.assertEqual(get_severity_for_score(72)[0], "High")
        self.assertEqual(get_severity_for_score(60)[0], "High")
        self.assertEqual(get_severity_for_score(48)[0], "Medium")
        self.assertEqual(get_severity_for_score(35)[0], "Medium")
        self.assertEqual(get_severity_for_score(24)[0], "Low")
        self.assertEqual(get_severity_for_score(4)[0], "Low")

    def test_11_evidence_confidence_scoring(self):
        """11. Evidence confidence is between 0 and 100% and distinct from risk score."""
        doc = get_document("doc_2024_test")
        res = analyze_curriculum_risks(doc["structured_data"], doc_id="doc_2024_test")
        for r in res["risks"]:
            self.assertGreaterEqual(r["evidence_confidence"], 0.0)
            self.assertLessEqual(r["evidence_confidence"], 100.0)

    def test_12_multiple_detected_risks_aggregation(self):
        """12. Real 2024 MCA syllabus produces ranked list of risks across multiple categories."""
        doc = get_document("doc_2024_test")
        res = analyze_curriculum_risks(doc["structured_data"], doc_id="doc_2024_test")
        self.assertGreater(res["total_risks"], 5)
        # Check sorting: highest risk score first
        scores = [r["risk_score"] for r in res["risks"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_13_no_risk_scenario(self):
        """13. Highly balanced complete mock syllabus reports low/zero severe risks."""
        mock_data = {
            "filename": "ideal_syllabus.pdf",
            "subjects": [
                {
                    "subject_code": f"CS10{i}",
                    "subject_title": title,
                    "credits": "4",
                    "teaching_hours": "3:0:2",
                    "examination_type": "Integrated (Theory + Practical)",
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                    "units": [{"unit_number": j, "topics": [f"Unit {j} Concept {k}" for k in range(6)]} for j in range(1, 6)],
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Apply algorithmic problem solving"},
                        {"outcome_id": "CO2", "description": "Analyze system architectures"},
                        {"outcome_id": "CO3", "description": "Evaluate concurrent algorithms"},
                        {"outcome_id": "CO4", "description": "Create scalable data storage solutions"},
                    ],
                }
                for i, title in enumerate([
                    "Discrete Mathematics & Algorithms",
                    "Operating Systems & Architecture",
                    "Database Management Systems",
                    "Web Technologies & Cloud Programming",
                ], start=1)
            ] + [
                {
                    "subject_code": "CSL105",
                    "subject_title": "Systems Programming Laboratory",
                    "credits": "2",
                    "examination_type": "Practical",
                    "cie_marks": "50",
                    "see_marks": "50",
                    "total_marks": "100",
                    "units": [{"unit_number": 1, "topics": [f"Lab {k}" for k in range(10)]}],
                    "course_outcomes": [{"outcome_id": "CO1", "description": "Implement systems software in C/Linux"}],
                }
            ],
        }
        res = analyze_curriculum_risks(mock_data)
        self.assertEqual(res["severity_counts"]["critical"], 0)
        self.assertEqual(res["severity_counts"]["high"], 0)

    def test_14_version_wise_risk_comparison(self):
        """14. Compares 2024 and 2026 MCA syllabi, detecting resolved risks and risk reduction with mathematical reconciliation."""
        d24 = get_document("doc_2024_test")
        d26 = get_document("doc_2026_test")
        p24 = analyze_curriculum_risks(d24["structured_data"], doc_id="doc_2024_test")
        p26 = analyze_curriculum_risks(d26["structured_data"], doc_id="doc_2026_test")

        comp = compare_curriculum_risks(p24, p26, "2024 Scheme", "2026 Scheme")
        self.assertGreater(comp["risk_reduction_pct"], 0.0)
        self.assertEqual(comp["overall_trend"], "significantly_improved")
        self.assertGreaterEqual(comp["resolved_risks_count"], 1)
        self.assertIn("resolved_risks", comp)
        self.assertIn("persistent_risks", comp)
        self.assertIn("no_longer_assessable_risks", comp)
        self.assertTrue(comp["is_mathematically_reconciled"])
        self.assertEqual(comp["reconciliation_summary"]["baseline"]["accounted_total"], p24["total_risks"])
        self.assertEqual(comp["reconciliation_summary"]["target"]["accounted_total"], p26["total_risks"])
        self.assertTrue(comp["reconciliation_summary"]["baseline"]["reconciled"])
        self.assertTrue(comp["reconciliation_summary"]["target"]["reconciled"])
        self.assertGreater(comp["persistent_match_pct_baseline"], 0.0)
        self.assertGreater(comp["persistent_match_pct_target"], 0.0)
        self.assertGreater(comp["matched_assessable_reduction_pct"], 0.0)
        self.assertEqual(comp["retained_severity_change_pct"], comp["matched_risk_reduction_pct"])
        self.assertEqual(comp["persistent_match_pct_baseline"], 16.7)
        self.assertEqual(comp["persistent_match_pct_target"], 50.0)
        self.assertEqual(comp["matched_assessable_reduction_pct"], 73.7)
        self.assertIn("not a scientifically validated predictive model", p24["academic_disclaimer"].lower())
        self.assertIn("not a scientifically validated predictive model", comp["academic_disclaimer"].lower())

    def test_15_risk_review_status_updates(self):
        """15. Review status updates ('Open' -> 'Under Review' -> 'Resolved') are persisted."""
        doc = get_document("doc_2024_test")
        analysis = analyze_curriculum_risks(doc["structured_data"], doc_id="doc_2024_test")
        save_pcra_analysis("test_pcra_review", analysis)

        target_risk_id = analysis["risks"][0]["risk_id"]

        # Update to Under Review
        updated = update_risk_status("test_pcra_review", target_risk_id, "Under Review", "Faculty reviewing topic density")
        self.assertIsNotNone(updated)
        r_updated = next(r for r in updated["risks"] if r["risk_id"] == target_risk_id)
        self.assertEqual(r_updated["review_status"], "Under Review")
        self.assertEqual(r_updated["review_notes"], "Faculty reviewing topic density")

        # Update to Resolved
        updated2 = update_risk_status("test_pcra_review", target_risk_id, "Resolved", "Remediated in syllabus revision")
        r_updated2 = next(r for r in updated2["risks"] if r["risk_id"] == target_risk_id)
        self.assertEqual(r_updated2["review_status"], "Resolved")

    def test_16_invalid_document_error_handling(self):
        """16. Non-existent document ID returns 404 HTTPException."""
        with self.assertRaises(HTTPException) as ctx:
            analyze_pcra_endpoint(PCRAAnalyzeRequest(doc_id="non_existent_doc_id_999"))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_17_api_response_validation(self):
        """17. API route handlers validate requests and return standardized JSON schemas."""
        # 1. Framework
        fw = get_pcra_framework()
        self.assertTrue(fw["success"])
        self.assertEqual(len(fw["categories"]), 6)
        self.assertEqual(len(fw["severity_bands"]), 4)

        # 2. Analyze
        an = analyze_pcra_endpoint(PCRAAnalyzeRequest(doc_id="doc_2024_test"))
        self.assertTrue(an["success"])
        self.assertIn("analysis", an)
        self.assertGreater(an["analysis"]["total_risks"], 0)

        # 3. Compare
        cp = compare_pcra_endpoint(
            PCRACompareRequest(base_doc_id="doc_2024_test", target_doc_id="doc_2026_test")
        )
        self.assertTrue(cp["success"])
        self.assertIn("comparison", cp)
        self.assertGreater(cp["comparison"]["risk_reduction_pct"], 0.0)

        # 4. Status update endpoint
        target_risk_id = an["analysis"]["risks"][0]["risk_id"]
        up = update_risk_status_endpoint(
            id_or_doc_id="doc_2024_test",
            risk_id=target_risk_id,
            payload=RiskStatusUpdateRequest(status="Accepted Risk", notes="Reviewed by academic committee"),
        )
        self.assertTrue(up["success"])
        self.assertEqual(up["status"], "Accepted Risk")

    def test_18_store_persistence_and_retrieval(self):
        """18. PCRA analysis and comparisons persist to disk and load from cache."""
        sample_analysis = {
            "analysis_id": "test_pcra_store_01",
            "doc_id": "doc_sample",
            "total_risks": 2,
            "risks": [
                {"risk_id": "r1", "title": "Sample Risk", "severity": "Low", "risk_score": 12, "review_status": "Open"}
            ],
            "summary": {"status_counts": {"open": 1, "under_review": 0, "resolved": 0, "accepted_risk": 0}},
        }
        save_pcra_analysis("test_pcra_store_01", sample_analysis)
        loaded = get_pcra_analysis("test_pcra_store_01")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["total_risks"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
