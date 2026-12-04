"""
CurricuLens Stage 8: Bloom's Taxonomy-Based Learning Outcome Evaluation Test Suite
Validates the complete Learning Outcome Evaluation Engine across:
- Revised Bloom's Taxonomy 6-level classification (Remember to Create)
- Polysemous verb contextual disambiguation (avoiding naive verb dictionaries)
- Ambiguity and compound multi-intent outcome detection
- Quality evaluation rubrics (Clarity, Measurability, Specificity, Vague OBE verbs)
- LOTS vs HOTS mathematical aggregation and cognitive profile heuristics
- 2024 and 2026 real-syllabus evaluation (25 and 32 COs)
- Canonical subject crosswalk version comparison without cross-subject contamination
- Faculty review workflow and persistence
- FastAPI route validation and error handling
"""

import sys
import unittest
from pathlib import Path
from fastapi import HTTPException
from fastapi.testclient import TestClient

# Ensure backend modules are on path
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app
from app.services.blooms_service import (
    classify_single_course_outcome,
    analyze_blooms_taxonomy,
    compare_blooms_taxonomy,
    BLOOMS_LEVELS,
    LEVEL_ORDER,
    QUALITY_BANDS,
)
from app.services.blooms_store import (
    save_blooms_analysis,
    get_blooms_analysis,
    save_blooms_comparison,
    get_blooms_comparison,
    update_co_review_status,
)
from app.routes.blooms import (
    get_blooms_framework,
    analyze_blooms_endpoint,
    compare_blooms_endpoint,
    get_blooms_analysis_endpoint,
    BloomsAnalyzeRequest,
    BloomsCompareRequest,
    BloomsReviewUpdateRequest,
)
from app.services.document_store import get_document, save_document


class TestBloomsTaxonomyEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        # Mock standard structured syllabi for testing
        cls.mock_2024_data = {
            "institution": "Visvesvaraya Technological University",
            "program": "Master of Computer Applications (MCA)",
            "scheme": "2024 Scheme",
            "subjects": [
                {
                    "subject_code": "MMC101",
                    "subject_title": "Programming and Problem Solving in C",
                    "source_page": 1,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Demonstrate knowledge on C Programming constructs", "source_page": 4},
                        {"outcome_id": "CO2", "description": "Develop simple applications in C using basic constructs", "source_page": 4},
                        {"outcome_id": "CO3", "description": "Design and implement applications using arrays and strings", "source_page": 4},
                        {"outcome_id": "CO4", "description": "Develop and implement modular applications in C using functions", "source_page": 4},
                        {"outcome_id": "CO5", "description": "Develop applications in C using structures and pointers", "source_page": 4},
                    ],
                },
                {
                    "subject_code": "MMC102",
                    "subject_title": "Discrete Mathematics and Graph Theory",
                    "source_page": 7,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Understand basic concepts of mathematical logic for analyzing propositions and proving theorems and Use sets and its operations algebraically for solving real world problems.", "source_page": 9},
                        {"outcome_id": "CO2", "description": "Understand the basics of graph theory and their various properties", "source_page": 9},
                        {"outcome_id": "CO3", "description": "Model problems using graphs and to solve these problems algorithmically", "source_page": 9},
                        {"outcome_id": "CO4", "description": "Apply graph theory concepts to solve real world problems in Computer Networking, Telecommunication Infrastructure, Transportation etc", "source_page": 9},
                    ],
                },
                {
                    "subject_code": "MMC103",
                    "subject_title": "Database Management Systems",
                    "source_page": 10,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Demonstrate the basic elements of a relational database management system", "source_page": 12},
                        {"outcome_id": "CO2", "description": "Ability to identify the data models for relevant problems", "source_page": 12},
                        {"outcome_id": "CO3", "description": "Design entity relationship and convert entity relationship diagrams into RDBMS and formulate SQL queries on the respect data", "source_page": 12},
                    ],
                },
                {
                    "subject_code": "MMC104",
                    "subject_title": "Operating Systems",
                    "source_page": 13,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Describe the elements and various functionalities of the operating system", "source_page": 15},
                        {"outcome_id": "CO2", "description": "Apply the techniques of process management and demonstrate process synchronization deadlock handling.", "source_page": 15},
                        {"outcome_id": "CO3", "description": "Analyze various memory management strategies and file handling.", "source_page": 15},
                    ],
                },
                {
                    "subject_code": "MMC105",
                    "subject_title": "Web Technologies",
                    "source_page": 16,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Explain the fundamental concepts of web technologies", "source_page": 17},
                        {"outcome_id": "CO2", "description": "Create the web pages using HTML and CSS", "source_page": 17},
                        {"outcome_id": "CO3", "description": "Implement user interactive web pages", "source_page": 17},
                        {"outcome_id": "CO4", "description": "Demonstrate the single window applications using AngularJS", "source_page": 17},
                    ],
                },
                {
                    "subject_code": "MMCL106",
                    "subject_title": "DBMS and Web Technologies Laboratory",
                    "source_page": 18,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Create database objects.", "source_page": 21},
                        {"outcome_id": "CO2", "description": "Design entity-relationship diagrams to solve given database applications.", "source_page": 21},
                        {"outcome_id": "CO3", "description": "Implement a database schema for a given problem.", "source_page": 21},
                        {"outcome_id": "CO4", "description": "Formulate SQL queries in Oracle for the given problem.", "source_page": 21},
                        {"outcome_id": "CO5", "description": "Apply normalization techniques to improve the database design for the given problem.", "source_page": 21},
                        {"outcome_id": "CO6", "description": "Build database and verify for its appropriate normalization for any given problem", "source_page": 21},
                    ],
                },
            ],
        }

        cls.mock_2026_data = {
            "institution": "Visvesvaraya Technological University",
            "program": "Master of Computer Applications (MCA)",
            "scheme": "2026 Scheme",
            "subjects": [
                {
                    "subject_code": "1MMC102",
                    "subject_title": "DATABASE MANAGEMENT SYSTEM",
                    "source_page": 1,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Apply the basic concepts of Database Management", "source_page": 1},
                        {"outcome_id": "CO2", "description": "Write SQL, PL/SQL queries for a given problem scenario", "source_page": 1},
                        {"outcome_id": "CO3", "description": "Apply NoSQL data modeling concepts", "source_page": 1},
                        {"outcome_id": "CO4", "description": "Perform CRUD operations using MongoDB.", "source_page": 1},
                        {"outcome_id": "CO5", "description": "Build a database for any given use-case.", "source_page": 1},
                    ],
                },
                {
                    "subject_code": "1MMC103",
                    "subject_title": "Introduction to AI and Applications",
                    "source_page": 3,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Explain the fundamental concepts of artificial intelligence, intelligent agents, agent architectures, and the characteristics of problem-solving environments.", "source_page": 3},
                        {"outcome_id": "CO2", "description": "Apply search strategies, optimization techniques, and knowledge representation methods to solve artificial intelligence problems.", "source_page": 3},
                        {"outcome_id": "CO3", "description": "Analyse adversarial search, logical inference, and machine learning approaches for intelligent decision-making in diverse application domains.", "source_page": 3},
                        {"outcome_id": "CO4", "description": "Apply explainability, bias mitigation, fairness, ethics, responsible AI principles, and performance measures in the development and assessment of artificial intelligence solutions.", "source_page": 3},
                        {"outcome_id": "CO5", "description": "Analyse and explain the use of Artificial Intelligence techniques in solving real-world problems.", "source_page": 3},
                    ],
                },
                {
                    "subject_code": "1MMC104",
                    "subject_title": "Data Structures and Algorithms",
                    "source_page": 6,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Demonstrate fundamental concepts of different data structures and basic algorithmic analysis.", "source_page": 6},
                        {"outcome_id": "CO2", "description": "Use linear structures like arrays, linked lists, stacks, and queues to manage sequential data.", "source_page": 6},
                        {"outcome_id": "CO3", "description": "Develop functions using non-linear structures like trees and graphs alongside their searching and traversal protocols.", "source_page": 6},
                        {"outcome_id": "CO4", "description": "Apply suitable data structures and algorithm techniques to effectively solve real- world computational or engineering problems.", "source_page": 6},
                    ],
                },
                {
                    "subject_code": "1MMC105",
                    "subject_title": "Operating System and Shell Scripting",
                    "source_page": 9,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Explain the basic concepts of operating systems, including processes, memory, file systems, and resource management", "source_page": 9},
                        {"outcome_id": "CO2", "description": "Analyze CPU scheduling, deadlock handling, memory allocation, and page replacement techniques for solving operating system problems.", "source_page": 9},
                        {"outcome_id": "CO3", "description": "Use Linux commands for file management, process management, file permissions, filters, pipes, and input/output redirection.", "source_page": 9},
                        {"outcome_id": "CO4", "description": "Develop shell scripts using variables, operators, decision-making statements, loops, functions, arrays, and command-line arguments.", "source_page": 9},
                        {"outcome_id": "CO5", "description": "Apply shell scripting to automate file management, backups, log analysis, and basic system monitoring tasks.", "source_page": 9},
                    ],
                },
                {
                    "subject_code": "1MMC106",
                    "subject_title": "JAVA PROGRAMMING",
                    "source_page": 15,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Demonstrate object-oriented programming concepts.", "source_page": 15},
                        {"outcome_id": "CO2", "description": "Apply Java constructs to obtain solutions.", "source_page": 15},
                        {"outcome_id": "CO3", "description": "Develop reusable and efficient Java code.", "source_page": 15},
                        {"outcome_id": "CO4", "description": "Build a Java based client-server application.", "source_page": 15},
                        {"outcome_id": "CO5", "description": "Implement Java application using Spring framework.", "source_page": 15},
                    ],
                },
                {
                    "subject_code": "1MMCL107",
                    "subject_title": "Data Structures and Algorithms Laboratory",
                    "source_page": 19,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Make use of appropriate data structures and algorithmic techniques to solve complex, real-world computational problems.", "source_page": 19},
                        {"outcome_id": "CO2", "description": "Develop code to perform required operations and validate results.", "source_page": 19},
                        {"outcome_id": "CO3", "description": "Make use of appropriate programming tools and development environments for implementing, testing, and debugging data structure and algorithm applications.", "source_page": 19},
                        {"outcome_id": "CO4", "description": "Build a technical document consisting of experiment setup, design, implementation, and results with inferences.", "source_page": 19},
                    ],
                },
                {
                    "subject_code": "1MMCL108",
                    "subject_title": "WEB PROGRAMMING LAB",
                    "source_page": 25,
                    "course_outcomes": [
                        {"outcome_id": "CO1", "description": "Design responsive web pages using HTML5, CSS3, Bootstrap, and JavaScript.", "source_page": 25},
                        {"outcome_id": "CO2", "description": "Implement client-side and server-side scripting techniques for form processing.", "source_page": 25},
                        {"outcome_id": "CO3", "description": "Develop database-driven web applications by performing CRUD operations using SQL.", "source_page": 25},
                        {"outcome_id": "CO4", "description": "Build web applications that interact with NoSQL databases such as MongoDB.", "source_page": 25},
                    ],
                },
            ],
        }

        save_document("doc_2024_blooms_test", {"doc_id": "doc_2024_blooms_test", "structured_data": cls.mock_2024_data})
        save_document("doc_2026_blooms_test", {"doc_id": "doc_2026_blooms_test", "structured_data": cls.mock_2026_data})

    def test_01_framework_metadata_and_bands(self):
        """1. Framework route returns all 6 Bloom's levels, cognitive tiers, colors, and quality bands."""
        res = get_blooms_framework()
        self.assertTrue(res["success"])
        self.assertEqual(len(res["levels"]), 6)
        self.assertEqual(res["level_order"], ["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"])

        # Check tiers
        tiers = {lvl["name"]: lvl["tier"] for lvl in res["levels"]}
        self.assertEqual(tiers["Remember"], "LOTS")
        self.assertEqual(tiers["Understand"], "LOTS")
        self.assertEqual(tiers["Apply"], "HOTS")
        self.assertEqual(tiers["Analyze"], "HOTS")
        self.assertEqual(tiers["Evaluate"], "HOTS")
        self.assertEqual(tiers["Create"], "HOTS")

        # Check academic advisory disclaimer exists
        self.assertIn("academic_disclaimer", res)

    def test_02_classification_all_six_levels(self):
        """2. Correctly classifies benchmark outcomes representing each of the 6 cognitive levels."""
        benchmarks = [
            ("CO1", "Define the core components and list the standard protocols in computer networks", "Remember", 1),
            ("CO2", "Explain the principles of relational databases and describe transactional ACID properties", "Understand", 2),
            ("CO3", "Implement search algorithms and write SQL queries for complex join operations", "Apply", 3),
            ("CO4", "Analyze CPU scheduling algorithms, examine trade-offs, and compare memory management strategies", "Analyze", 4),
            ("CO5", "Critique system security architectures, evaluate performance metrics, and verify normalization standards", "Evaluate", 5),
            ("CO6", "Design a responsive client-server web application architecture and construct modern REST APIs", "Create", 6),
        ]

        for cid, text, expected_level, expected_num in benchmarks:
            res = classify_single_course_outcome(
                outcome_id=cid,
                co_description=text,
                subject_code="TEST101",
                subject_title="Benchmark Course",
                source_page=1,
            )
            self.assertEqual(res["primary_level"], expected_level, f"Failed for '{text}' -> expected {expected_level}, got {res['primary_level']}")
            self.assertEqual(res["level_number"], expected_num)
            self.assertGreater(res["confidence_score"], 0.60)
            self.assertIn("classification_rationale", res)

    def test_03_polysemous_verb_contextual_handling(self):
        """3. Polysemous verbs ('Demonstrate', 'Design', 'Build') change level based on contextual object (not naive dictionary)."""
        # Demonstrate + knowledge -> Understand (L2)
        r1 = classify_single_course_outcome("CO1", "Demonstrate knowledge on C Programming constructs", "MMC101", "C Prog")
        self.assertEqual(r1["primary_level"], "Understand")
        self.assertEqual(r1["level_number"], 2)

        # Demonstrate + process sync deadlock handling -> Apply (L3)
        r2 = classify_single_course_outcome("CO2", "Apply the techniques of process management and demonstrate process synchronization deadlock handling", "MMC104", "OS")
        self.assertIn(r2["primary_level"], ["Apply", "Analyze"])

        # Design + entity relationship -> Create (L6)
        r3 = classify_single_course_outcome("CO3", "Design entity relationship and convert entity relationship diagrams into RDBMS", "MMC103", "DBMS")
        self.assertEqual(r3["primary_level"], "Create")
        self.assertEqual(r3["level_number"], 6)

    def test_04_ambiguous_and_compound_outcomes(self):
        """4. Compound outcomes spanning multiple cognitive tiers are flagged as ambiguous for faculty review."""
        compound_text = "Understand basic concepts of mathematical logic for analyzing propositions and proving theorems and Use sets and its operations algebraically for solving real world problems."
        res = classify_single_course_outcome("CO1", compound_text, "MMC102", "Discrete Math")
        self.assertTrue(res["is_ambiguous"])
        self.assertEqual(res["review_status"], "Needs Faculty Review")
        self.assertLessEqual(res["confidence_score"], 0.68)
        self.assertIn("Multi-intent", res["classification_rationale"])

    def test_05_missing_and_insufficient_outcomes(self):
        """5. Blank, missing, or trivial outcome descriptions are caught with insufficient evidence flag."""
        res = classify_single_course_outcome("CO_EMPTY", "", "TEST100", "Empty Course")
        self.assertTrue(res["is_insufficient_evidence"])
        self.assertEqual(res["review_status"], "Under Review")
        self.assertEqual(res["quality_evaluation"]["quality_band"], "Needs Revision")

    def test_06_confidence_scoring_bounds(self):
        """6. Confidence scores are strictly bounded and reflect margin between primary and runner-up levels."""
        r_clear = classify_single_course_outcome("CO1", "Explain the fundamental concepts of web technologies", "MMC105", "Web")
        self.assertGreaterEqual(r_clear["confidence_score"], 0.70)
        self.assertLessEqual(r_clear["confidence_score"], 0.98)

        r_ambig = classify_single_course_outcome("CO2", "Analyse and explain the use of Artificial Intelligence techniques in solving real-world", "1MMC103", "AI")
        self.assertLessEqual(r_ambig["confidence_score"], 0.68)
        self.assertEqual(r_ambig["review_status"], "Needs Faculty Review")

    def test_07_quality_evaluation_rubrics(self):
        """7. Quality evaluation identifies vague non-measurable verbs ('understand', 'know') and checks specificity."""
        # Vague verb
        r_vague = classify_single_course_outcome("CO1", "Understand the basics of graph theory and their various properties", "MMC102", "Discrete Math")
        self.assertFalse(r_vague["quality_evaluation"]["is_action_oriented"])
        self.assertTrue(any("non-observable" in obs for obs in r_vague["quality_evaluation"]["observations"]))

        # Specific actionable outcome
        r_good = classify_single_course_outcome("CO2", "Implement Java application using Spring framework.", "1MMC106", "Java")
        self.assertTrue(r_good["quality_evaluation"]["is_action_oriented"])
        self.assertTrue(r_good["quality_evaluation"]["is_measurable"])
        self.assertGreaterEqual(r_good["quality_evaluation"]["overall_quality_score"], 80.0)

    def test_08_lots_vs_hots_aggregation(self):
        """8. Mathematical invariant: LOTS% + HOTS% == 100.0% and counts match total outcomes."""
        res = analyze_blooms_taxonomy(self.mock_2024_data, doc_id="doc_2024_blooms_test")
        total = res["total_outcomes"]
        self.assertEqual(total, 25)
        self.assertEqual(res["lots_count"] + res["hots_count"], total)
        self.assertAlmostEqual(res["lots_percentage"] + res["hots_percentage"], 100.0, places=1)

    def test_09_full_syllabus_analysis_2024(self):
        """9. Analyzes complete 2024 syllabus: 25 COs, 6 subjects, 76.0% HOTS (19/25), ~3.40 average cognitive level."""
        res = analyze_blooms_taxonomy(self.mock_2024_data, doc_id="doc_2024_blooms_test")
        self.assertEqual(res["total_subjects"], 6)
        self.assertEqual(res["total_outcomes"], 25)
        self.assertEqual(res["hots_count"], 19)
        self.assertEqual(res["lots_count"], 6)
        self.assertEqual(res["hots_percentage"], 76.0)
        self.assertEqual(res["lots_percentage"], 24.0)
        self.assertAlmostEqual(res["average_cognitive_level"], 3.40, places=1)
        self.assertIn("cognitive_profile_heuristics", res)

        # Audit check: MMC103 (DBMS) has 2 HOTS outcomes out of 3 -> 66.7%
        s103 = next(s for s in res["subject_summaries"] if s["subject_code"] == "MMC103")
        self.assertEqual(s103["total_outcomes"], 3)
        self.assertEqual(s103["hots_count"], 2)
        self.assertEqual(s103["lots_count"], 1)
        self.assertEqual(s103["hots_percentage"], 66.7)

        # Subject-wise totals must strictly reconcile with 2024 overall totals (25 COs, 0/6/12/2/1/4)
        self.assertEqual(sum(s["total_outcomes"] for s in res["subject_summaries"]), 25)
        self.assertEqual(sum(s["lots_count"] for s in res["subject_summaries"]), 6)
        self.assertEqual(sum(s["hots_count"] for s in res["subject_summaries"]), 19)
        for lvl, expected_cnt in [("Remember", 0), ("Understand", 6), ("Apply", 12), ("Analyze", 2), ("Evaluate", 1), ("Create", 4)]:
            self.assertEqual(res["distribution"][lvl]["count"], expected_cnt)
            self.assertEqual(sum(s["level_distribution"][lvl] for s in res["subject_summaries"]), expected_cnt)

    def test_10_full_syllabus_analysis_2026(self):
        """10. Analyzes complete 2026 syllabus: 32 COs, 7 subjects, 87.5% HOTS (28/32), ~3.62 average cognitive level."""
        res = analyze_blooms_taxonomy(self.mock_2026_data, doc_id="doc_2026_blooms_test")
        self.assertEqual(res["total_subjects"], 7)
        self.assertEqual(res["total_outcomes"], 32)
        self.assertEqual(res["hots_count"], 28)
        self.assertEqual(res["lots_count"], 4)
        self.assertEqual(res["hots_percentage"], 87.5)
        self.assertEqual(res["lots_percentage"], 12.5)
        self.assertAlmostEqual(res["average_cognitive_level"], 3.62, places=1)

        # Audit check: 1MMC102 (DBMS) has 5 HOTS outcomes out of 5 -> 100.0%
        s102 = next(s for s in res["subject_summaries"] if s["subject_code"] == "1MMC102")
        self.assertEqual(s102["total_outcomes"], 5)
        self.assertEqual(s102["hots_count"], 5)
        self.assertEqual(s102["lots_count"], 0)
        self.assertEqual(s102["hots_percentage"], 100.0)

        # Subject-wise totals must strictly reconcile with 2026 overall totals (32 COs, 0/4/18/3/0/7)
        self.assertEqual(sum(s["total_outcomes"] for s in res["subject_summaries"]), 32)
        self.assertEqual(sum(s["lots_count"] for s in res["subject_summaries"]), 4)
        self.assertEqual(sum(s["hots_count"] for s in res["subject_summaries"]), 28)
        for lvl, expected_cnt in [("Remember", 0), ("Understand", 4), ("Apply", 18), ("Analyze", 3), ("Evaluate", 0), ("Create", 7)]:
            self.assertEqual(res["distribution"][lvl]["count"], expected_cnt)
            self.assertEqual(sum(s["level_distribution"][lvl] for s in res["subject_summaries"]), expected_cnt)

    def test_11_version_comparison_and_trends(self):
        """11. Version comparison correctly computes HOTS shift (+11.5% points) and outcome expansion (+7 COs)."""
        b24 = analyze_blooms_taxonomy(self.mock_2024_data, doc_id="doc_2024_blooms_test")
        b26 = analyze_blooms_taxonomy(self.mock_2026_data, doc_id="doc_2026_blooms_test")

        comp = compare_blooms_taxonomy(b24, b26, "2024 Scheme", "2026 Scheme")
        self.assertEqual(comp["baseline_total_outcomes"], 25)
        self.assertEqual(comp["target_total_outcomes"], 32)
        self.assertAlmostEqual(comp["hots_shift_percentage"], 11.5, places=1)
        self.assertAlmostEqual(comp["avg_level_shift"], 0.22, places=1)
        self.assertIn("trend_summary", comp)

    def test_12_canonical_subject_alignment_traceability(self):
        """12. Preserves Stage 5 canonical subject alignment (DBMS and OS) with audited HOTS percentages."""
        b24 = analyze_blooms_taxonomy(self.mock_2024_data, doc_id="doc_2024_blooms_test")
        b26 = analyze_blooms_taxonomy(self.mock_2026_data, doc_id="doc_2026_blooms_test")

        comp = compare_blooms_taxonomy(b24, b26, "2024 Scheme", "2026 Scheme")
        aligned = comp["aligned_subjects_comparison"]
        self.assertEqual(len(aligned), 2)

        # MMC103 -> 1MMC102 (DBMS): 66.7% -> 100.0% (Delta: +33.3%)
        dbms = next(a for a in aligned if a["baseline_subject_code"] == "MMC103")
        self.assertEqual(dbms["target_subject_code"], "1MMC102")
        self.assertEqual(dbms["baseline_outcomes_count"], 3)
        self.assertEqual(dbms["target_outcomes_count"], 5)
        self.assertEqual(dbms["baseline_hots_pct"], 66.7)
        self.assertEqual(dbms["target_hots_pct"], 100.0)
        self.assertEqual(dbms["hots_delta_pct"], 33.3)
        self.assertIn("transitioned from 66.7% HOTS (MMC103) to 100.0% HOTS (1MMC102)", dbms["evolution_summary"])

        # MMC104 -> 1MMC105 (OS): 66.7% -> 80.0% (Delta: +13.3%)
        os_pair = next(a for a in aligned if a["baseline_subject_code"] == "MMC104")
        self.assertEqual(os_pair["target_subject_code"], "1MMC105")
        self.assertNotEqual(os_pair["target_subject_code"], "1MMC104")  # 1MMC104 is DSA, not OS!
        self.assertEqual(os_pair["baseline_hots_pct"], 66.7)
        self.assertEqual(os_pair["target_hots_pct"], 80.0)
        self.assertEqual(os_pair["hots_delta_pct"], 13.3)

        # MMC104 -> 1MMC105 (OS)
        os_pair = next(a for a in aligned if a["baseline_subject_code"] == "MMC104")
        self.assertEqual(os_pair["target_subject_code"], "1MMC105")
        self.assertNotEqual(os_pair["target_subject_code"], "1MMC104")  # 1MMC104 is DSA, not OS!

    def test_13_faculty_review_status_updates(self):
        """13. Faculty review workflow persists review statuses ('Verified', 'Disputed') and overridden levels."""
        analysis = analyze_blooms_taxonomy(self.mock_2024_data, doc_id="doc_review_test")
        save_blooms_analysis("doc_review_test", analysis)

        updated = update_co_review_status(
            id_or_doc_id="doc_review_test",
            outcome_id="CO1",
            subject_code="MMC101",
            status="Verified",
            notes="Ratified by MCA Curriculum Committee",
            overridden_level="Understand",
        )
        self.assertIsNotNone(updated)
        co1 = next(c for c in updated["evaluated_outcomes"] if c["outcome_id"] == "CO1" and c["subject_code"] == "MMC101")
        self.assertEqual(co1["review_status"], "Verified")
        self.assertEqual(co1["review_notes"], "Ratified by MCA Curriculum Committee")
        self.assertEqual(co1["faculty_overridden_level"], "Understand")

    def test_14_nonexistent_document_error_handling(self):
        """14. Requesting analysis for non-existent document ID raises 404 HTTPException."""
        with self.assertRaises(HTTPException) as ctx:
            analyze_blooms_endpoint(BloomsAnalyzeRequest(doc_id="non_existent_doc_id_9999"))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_15_api_endpoints_integration(self):
        """15. API route handlers validate requests and return standardized JSON schemas."""
        # 1. Framework
        fw = get_blooms_framework()
        self.assertTrue(fw["success"])

        # 2. Analyze
        an = analyze_blooms_endpoint(BloomsAnalyzeRequest(doc_id="doc_2024_blooms_test"))
        self.assertTrue(an["success"])
        self.assertIn("analysis", an)

        # 3. Compare
        cp = compare_blooms_endpoint(
            BloomsCompareRequest(base_doc_id="doc_2024_blooms_test", target_doc_id="doc_2026_blooms_test")
        )
        self.assertTrue(cp["success"])
        self.assertIn("comparison", cp)

        # 4. Get by ID
        get_res = get_blooms_analysis_endpoint("doc_2024_blooms_test")
        self.assertTrue(get_res["success"])

        # 5. Real parsed 2024 syllabus preserves source-declared Bloom's levels (e.g. MMC101 L5,L4,L5,L4,L4)
        real_24 = get_document("doc_2024_test")
        self.assertIsNotNone(real_24)
        an_real_24 = analyze_blooms_taxonomy(real_24["structured_data"], doc_id="doc_2024_test")
        mmc101_src = [o["source_blooms_level"] for o in an_real_24["evaluated_outcomes"] if o["subject_code"] == "MMC101"]
        self.assertEqual(mmc101_src, ["L5", "L4", "L5", "L4", "L4"])
        self.assertEqual(an_real_24["source_comparison_summary"]["declared_count"], 19)
        self.assertEqual(an_real_24["source_comparison_summary"]["matched_count"], 8)
        self.assertEqual(an_real_24["source_comparison_summary"]["differing_count"], 11)

    def test_16_store_persistence_and_caching(self):
        """16. Bloom's analysis and comparative reports persist to disk and load from cache."""
        sample_data = {
            "analysis_id": "test_store_b01",
            "doc_id": "sample_doc",
            "total_outcomes": 1,
            "distribution": {"Apply": {"count": 1, "percentage": 100.0}},
            "evaluated_outcomes": [],
        }
        save_blooms_analysis("test_store_b01", sample_data)
        loaded = get_blooms_analysis("test_store_b01")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["total_outcomes"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
