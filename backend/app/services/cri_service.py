"""
CurricuLens Curriculum Readiness Index (CRI) Service
Evaluates syllabus readiness across six pedagogical and accreditation dimensions:
1. Structural Completeness (Weight: 20%)
2. Learning Outcome Coverage (Weight: 20%)
3. Topic Coverage & Distribution (Weight: 20%)
4. Theory-Practical Balance (Weight: 15%)
5. Curriculum Progression & Coherence (Weight: 15%)
6. Assessment Alignment (Weight: 10%)

Implements transparent, explainable scoring with dynamic weight renormalization
for unassessable dimensions and evidence coverage tracking.
"""

import math
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple

# Default framework dimension weights (sum = 1.00)
DEFAULT_CRI_WEIGHTS = {
    "structural_completeness": 0.20,
    "learning_outcome_coverage": 0.20,
    "topic_coverage_distribution": 0.20,
    "theory_practical_balance": 0.15,
    "curriculum_progression": 0.15,
    "assessment_alignment": 0.10,
}

DIMENSION_METADATA = {
    "structural_completeness": {
        "name": "Structural Completeness",
        "weight": 0.20,
        "description": "Evaluates subject metadata, credit allocations, modular unit structures, and prerequisite definitions.",
    },
    "learning_outcome_coverage": {
        "name": "Learning Outcome Coverage",
        "weight": 0.20,
        "description": "Assesses course outcome (CO) presence, Bloom's cognitive taxonomy diversity, and outcome clarity.",
    },
    "topic_coverage_distribution": {
        "name": "Topic Coverage & Distribution",
        "weight": 0.20,
        "description": "Measures topic volume adequacy, unit distribution balance (entropy), granularity, and contemporary computing relevance.",
    },
    "theory_practical_balance": {
        "name": "Theory-Practical Balance",
        "weight": 0.15,
        "description": "Evaluates laboratory course integration, practical credit allocations, and hands-on learning components.",
    },
    "curriculum_progression": {
        "name": "Curriculum Progression & Coherence",
        "weight": 0.15,
        "description": "Assesses pedagogical sequencing from foundational to advanced concepts, intra-subject continuity, and semester domain breadth.",
    },
    "assessment_alignment": {
        "name": "Assessment Alignment",
        "weight": 0.10,
        "description": "Evaluates CIE/SEE mark distributions, examination schemes, and continuous evaluation framework alignment.",
    },
}

# Interpretation bands
INTERPRETATION_BANDS = [
    {
        "band": "High Readiness",
        "min": 85.0,
        "max": 100.0,
        "color": "#10b981",
        "description": "Strong structural completeness and documented pedagogical depth under CurricuLens project heuristics (advisory only; not an official accreditation ruling).",
    },
    {
        "band": "Good Readiness",
        "min": 70.0,
        "max": 84.99,
        "color": "#3b82f6",
        "description": "Solid curriculum structure with minor areas for enhancement in specific pedagogical components.",
    },
    {
        "band": "Moderate Readiness",
        "min": 55.0,
        "max": 69.99,
        "color": "#f59e0b",
        "description": "Acceptable baseline; requires targeted enhancements in outcome clarity, practical integration, or distribution.",
    },
    {
        "band": "Low Readiness",
        "min": 40.0,
        "max": 54.99,
        "color": "#f97316",
        "description": "Significant structural, outcome, or practical gaps identified; needs structured curriculum revision.",
    },
    {
        "band": "Critical Readiness",
        "min": 0.0,
        "max": 39.99,
        "color": "#ef4444",
        "description": "Major curricular deficiencies; comprehensive pedagogical restructuring recommended.",
    },
]

# Bloom's Taxonomy Action Verbs dictionary
BLOOMS_TAXONOMY_KEYWORDS = {
    1: {"level": "Remember (L1)", "verbs": ["recall", "define", "list", "state", "identify", "describe", "label", "name", "memorize", "recognize", "reproduce"]},
    2: {"level": "Understand (L2)", "verbs": ["explain", "summarize", "illustrate", "interpret", "discuss", "comprehend", "distinguish", "classify", "demonstrate", "outline", "paraphrase"]},
    3: {"level": "Apply (L3)", "verbs": ["apply", "solve", "execute", "implement", "compute", "manipulate", "show", "use", "operate", "construct", "calculate", "utilize", "practice"]},
    4: {"level": "Analyze (L4)", "verbs": ["analyze", "compare", "contrast", "differentiate", "examine", "deconstruct", "categorize", "correlate", "investigate", "troubleshoot", "distinguish"]},
    5: {"level": "Evaluate (L5)", "verbs": ["evaluate", "assess", "critique", "judge", "validate", "appraise", "test", "defend", "estimate", "prioritize", "measure", "verify"]},
    6: {"level": "Create (L6)", "verbs": ["create", "design", "develop", "formulate", "synthesize", "plan", "compose", "generate", "build", "architect", "devise", "integrate"]},
}

# Contemporary Computing Domain Keywords
CONTEMPORARY_KEYWORDS = [
    "cloud", "artificial intelligence", "machine learning", "neural", "deep learning", "microservice",
    "container", "docker", "kubernetes", "rest", "api", "react", "node", "devops", "nosql",
    "mongodb", "cybersecurity", "cryptography", "distributed", "virtualization", "unix", "shell",
    "python", "java", "web", "data science", "big data", "full stack", "database", "graph",
    "agile", "version control", "git", "ci/cd", "security", "framework"
]

FOUNDATIONAL_KEYWORDS = [
    "intro", "introduction", "basic", "fundamentals", "principles", "overview",
    "architecture overview", "elementary", "concepts", "history", "primitives", "syntax"
]

ADVANCED_KEYWORDS = [
    "advanced", "optimization", "design", "performance", "security", "framework",
    "applications", "case study", "internals", "recovery", "concurrency", "deployment",
    "distributed", "production", "synthesis", "evaluation", "real-world"
]


def get_interpretation_band(score: Optional[float]) -> Dict[str, Any]:
    """Returns band metadata for a given score."""
    if score is None:
        return {
            "band": "Insufficient Data",
            "min": 0.0,
            "max": 0.0,
            "color": "#94a3b8",
            "description": "Evaluation cannot be completed due to insufficient syllabus data.",
        }
    for b in INTERPRETATION_BANDS:
        if b["min"] <= score <= b["max"] or (score >= 100.0 and b["max"] == 100.0):
            return b
    return INTERPRETATION_BANDS[-1]


def _evaluate_structural_completeness(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 1: Structural Completeness
    Checks subject codes, titles, credits, teaching hours, modular breakdown (units),
    course objectives, and reference/textbook indicators.
    """
    if not subjects:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {},
            "evidence": ["No subjects found in syllabus document."],
            "gaps": ["Document contains no extracted subjects."],
            "recommendations": ["Ensure syllabus PDF contains well-formatted course headings and modules."],
        }

    total = len(subjects)
    valid_code_title = 0
    valid_credit_hours = 0
    modular_scores = []
    objectives_defined = 0
    subjects_with_units = 0

    for s in subjects:
        code = str(s.get("subject_code") or "").strip()
        title = str(s.get("subject_title") or "").strip()
        if len(code) >= 3 and len(title) >= 3:
            valid_code_title += 1

        credits_val = str(s.get("credits") or "").strip()
        th_val = str(s.get("teaching_hours") or "").strip()
        has_credits = bool(credits_val and credits_val not in ("None", "0"))
        has_th = bool(th_val and th_val not in ("None", "0:0:0", "0"))
        if has_credits or has_th:
            valid_credit_hours += 1

        units = s.get("units") or []
        u_count = len(units)
        if u_count > 0:
            subjects_with_units += 1

        # Lab courses typically have 2-3 modules; theory courses 5 units
        is_lab = (
            "lab" in title.lower()
            or "practical" in str(s.get("examination_type") or "").lower()
            or re.search(r"L\d+", code)
        )
        target_units = 2 if is_lab else 5
        m_score = min(1.0, u_count / float(target_units)) if target_units > 0 else 1.0
        modular_scores.append(m_score)

        objs = s.get("course_objectives") or []
        if len(objs) > 0:
            objectives_defined += 1

    code_title_ratio = valid_code_title / float(total)
    credit_hour_ratio = valid_credit_hours / float(total)
    avg_modular_score = sum(modular_scores) / float(total) if modular_scores else 0.0
    objectives_ratio = objectives_defined / float(total)

    # Sub-indicator weights:
    # Code & Title: 30%, Credit & Teaching Hours: 25%, Modular Unit Breakdown: 35%, Objectives: 10%
    raw_score = (
        code_title_ratio * 30.0
        + credit_hour_ratio * 25.0
        + avg_modular_score * 35.0
        + objectives_ratio * 10.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "code_and_title_completeness": round(code_title_ratio, 3),
        "credit_and_hours_specification": round(credit_hour_ratio, 3),
        "modular_breakdown_fidelity": round(avg_modular_score, 3),
        "course_objectives_presence": round(objectives_ratio, 3),
        "total_subjects_analyzed": total,
        "subjects_with_modular_units": subjects_with_units,
    }

    evidence = [
        f"{valid_code_title}/{total} subjects specify standardized course codes and descriptive titles.",
        f"{valid_credit_hours}/{total} subjects define explicit academic credit or teaching-hour allocations.",
        f"Average modular breakdown conformity is {round(avg_modular_score * 100, 1)}% against standard 5-unit/lab structures.",
    ]
    if objectives_defined > 0:
        evidence.append(f"{objectives_defined}/{total} courses explicitly document introductory course objectives.")

    gaps = []
    if code_title_ratio < 1.0:
        gaps.append(f"{total - valid_code_title} subjects lack complete code or title definitions.")
    if credit_hour_ratio < 1.0:
        gaps.append(f"{total - valid_credit_hours} subjects lack explicit credit or teaching-hour declarations.")
    if avg_modular_score < 0.90:
        gaps.append("Some subjects have incomplete unit breakdowns or fewer than the standard 5 modules.")
    if objectives_ratio < 0.50:
        missing_obj = total - objectives_defined
        obj_penalty = round((1.0 - objectives_ratio) * 10.0, 2)
        gaps.append(
            f"{missing_obj}/{total} subjects omit an explicit introductory Course Objectives block prior to unit modules "
            f"(-{obj_penalty} pts on Structural Completeness)."
        )

    recommendations = []
    if credit_hour_ratio < 1.0:
        recommendations.append("Ensure all course headers explicitly specify credits (L:T:P) and weekly teaching hours.")
    if avg_modular_score < 0.90:
        recommendations.append("Standardize all theory subjects into a consistent 5-unit modular syllabus breakdown.")
    if objectives_ratio < 0.50:
        recommendations.append("Incorporate explicit course objectives prior to unit breakdowns in every subject.")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations if recommendations else ["Maintain existing consistent structural formatting."],
    }


def _evaluate_learning_outcomes(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 2: Learning Outcome Coverage
    Evaluates Course Outcomes (COs), Bloom's Taxonomy cognitive level diversity,
    and measurability/clarity of outcome statements.
    """
    if not subjects:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {},
            "evidence": ["No subjects to assess."],
            "gaps": ["No subjects available."],
            "recommendations": ["Add subjects with course outcomes."],
        }

    total_subjects = len(subjects)
    subjects_with_cos = 0
    all_co_descriptions: List[str] = []
    co_depth_scores = []
    blooms_counts: Dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0}

    for s in subjects:
        cos = s.get("course_outcomes") or []
        co_count = len(cos)
        if co_count > 0:
            subjects_with_cos += 1
            # Ideal CO count: 4-6 COs per subject
            if 4 <= co_count <= 6:
                d_score = 1.0
            elif co_count in (3, 7):
                d_score = 0.85
            elif co_count in (1, 2):
                d_score = 0.50
            else:
                d_score = 0.70
            co_depth_scores.append(d_score)

            for co in cos:
                desc = str(co.get("description") or "").strip()
                if desc:
                    all_co_descriptions.append(desc)
                    # Classify Bloom's level
                    desc_lower = desc.lower()
                    matched_level = None
                    for lvl in range(6, 0, -1):  # Check higher-order levels first
                        verbs = BLOOMS_TAXONOMY_KEYWORDS[lvl]["verbs"]
                        if any(re.search(r"\b" + re.escape(v) + r"\b", desc_lower) for v in verbs):
                            matched_level = lvl
                            break
                    if matched_level:
                        blooms_counts[matched_level] += 1
                    else:
                        # Fallback heuristic: action verb detection
                        if any(w in desc_lower for w in ["understand", "study", "learn", "know"]):
                            blooms_counts[2] += 1
                        else:
                            blooms_counts[3] += 1  # Default to Apply for technical outcomes
        else:
            co_depth_scores.append(0.0)

    co_presence_ratio = subjects_with_cos / float(total_subjects)
    total_cos = len(all_co_descriptions)

    if total_cos == 0:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {
                "co_presence_ratio": 0.0,
                "total_course_outcomes": 0,
                "distinct_blooms_levels": 0,
                "blooms_distribution": blooms_counts,
                "outcome_clarity_score": 0.0,
            },
            "evidence": ["No Course Outcomes (COs) are defined in any of the extracted subjects."],
            "gaps": ["Critical lack of Course Outcomes (COs) prevents outcome-based education (OBE) evaluation."],
            "recommendations": ["Formulate 4 to 6 measurable Course Outcomes (COs) using Bloom's Taxonomy verbs for each subject."],
        }

    avg_co_depth = sum(co_depth_scores) / float(total_subjects)
    active_blooms_levels = sum(1 for lvl, count in blooms_counts.items() if count > 0)
    # Having >= 4 distinct Bloom's levels across the semester shows healthy cognitive balance
    blooms_diversity_score = min(1.0, active_blooms_levels / 4.0)

    # Outcome clarity: check if descriptions are substantial (>= 6 words)
    clear_cos = sum(1 for d in all_co_descriptions if len(d.split()) >= 6)
    outcome_clarity = clear_cos / float(total_cos) if total_cos > 0 else 0.0

    raw_score = (
        co_presence_ratio * 30.0
        + avg_co_depth * 25.0
        + blooms_diversity_score * 25.0
        + outcome_clarity * 20.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "co_presence_ratio": round(co_presence_ratio, 3),
        "total_course_outcomes": total_cos,
        "average_cos_per_subject": round(total_cos / float(total_subjects), 2),
        "distinct_blooms_levels": active_blooms_levels,
        "blooms_diversity_score": round(blooms_diversity_score, 3),
        "blooms_distribution": {f"L{k}": v for k, v in blooms_counts.items()},
        "outcome_clarity_score": round(outcome_clarity, 3),
    }

    evidence = [
        f"{subjects_with_cos}/{total_subjects} subjects document formal Course Outcomes (Total: {total_cos} COs, avg {round(total_cos/float(total_subjects), 1)}/subject).",
        f"Bloom's taxonomy spans {active_blooms_levels} of 6 cognitive levels across the curriculum.",
        f"{round(outcome_clarity * 100, 1)}% of course outcome statements demonstrate strong technical specificity.",
    ]

    gaps = []
    if co_presence_ratio < 1.0:
        gaps.append(f"{total_subjects - subjects_with_cos} subjects lack explicit Course Outcome declarations.")
    if active_blooms_levels < 4:
        gaps.append("Bloom's cognitive range is concentrated; higher-order thinking (Analyze, Evaluate, Create) is underrepresented.")
    if blooms_counts[5] + blooms_counts[6] == 0:
        gaps.append("Curriculum has zero outcomes at Evaluation (L5) or Creation/Design (L6) levels.")

    recommendations = []
    if co_presence_ratio < 1.0:
        recommendations.append("Define 4-6 Course Outcomes for all remaining courses to strengthen Outcome-Based Education (OBE) alignment.")
    if blooms_counts[5] + blooms_counts[6] == 0:
        recommendations.append("Elevate advanced course outcomes to incorporate design, synthesis, and critical evaluation verbs.")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations if recommendations else ["Maintain continuous CO-PO attainment mapping."],
    }


def _evaluate_topic_coverage_distribution(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 3: Topic Coverage & Distribution
    Measures topic volume adequacy, unit distribution balance (entropy),
    granularity/specificity, and contemporary computing relevance.
    """
    if not subjects:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {},
            "evidence": ["No subjects to evaluate."],
            "gaps": ["No topics present."],
            "recommendations": ["Extract syllabus topics."],
        }

    total_subjects = len(subjects)
    subject_topic_counts = []
    all_topics: List[str] = []
    entropy_scores = []
    contemporary_subjects = 0

    for s in subjects:
        units = s.get("units") or []
        s_topics: List[str] = []
        unit_counts = []

        for u in units:
            tops = u.get("topics") or []
            clean_tops = [str(t.get("topic") if isinstance(t, dict) else t).strip() for t in tops if t]
            s_topics.extend(clean_tops)
            unit_counts.append(len(clean_tops))

        t_cnt = len(s_topics)
        subject_topic_counts.append(t_cnt)
        all_topics.extend(s_topics)

        # Unit entropy calculation (evenness of topics across units)
        if len(unit_counts) >= 2 and t_cnt >= 5:
            entropy = 0.0
            for uc in unit_counts:
                if uc > 0:
                    p = uc / float(t_cnt)
                    entropy -= p * math.log(p)
            max_entropy = math.log(len(unit_counts))
            norm_entropy = (entropy / max_entropy) if max_entropy > 0 else 1.0
            entropy_scores.append(norm_entropy)
        elif len(unit_counts) > 0:
            entropy_scores.append(0.80)

        # Contemporary relevance
        s_text = " ".join(s_topics).lower() + " " + str(s.get("subject_title") or "").lower()
        if any(re.search(r"\b" + re.escape(kw) + r"\b", s_text) for kw in CONTEMPORARY_KEYWORDS):
            contemporary_subjects += 1

    total_topics = len(all_topics)
    avg_topics = total_topics / float(total_subjects) if total_subjects > 0 else 0.0

    # Topic count adequacy: 25-50 topics per subject is ideal for MCA
    if avg_topics >= 25.0:
        adequacy_score = 1.0
    elif avg_topics >= 15.0:
        adequacy_score = 0.75 + (avg_topics - 15.0) * 0.025
    elif avg_topics >= 8.0:
        adequacy_score = 0.50 + (avg_topics - 8.0) * 0.035
    else:
        adequacy_score = avg_topics / 16.0

    # Entropy score (unit balance)
    avg_entropy = sum(entropy_scores) / float(len(entropy_scores)) if entropy_scores else 0.70

    # Topic specificity: ideal topic phrases have 3-16 words
    specific_topics = sum(1 for t in all_topics if 3 <= len(t.split()) <= 16)
    specificity_score = (specific_topics / float(total_topics)) if total_topics > 0 else 0.0

    # Contemporary ratio
    contemporary_ratio = contemporary_subjects / float(total_subjects) if total_subjects > 0 else 0.0

    raw_score = (
        adequacy_score * 30.0
        + avg_entropy * 25.0
        + specificity_score * 25.0
        + contemporary_ratio * 20.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "total_topics": total_topics,
        "average_topics_per_subject": round(avg_topics, 1),
        "topic_count_adequacy": round(adequacy_score, 3),
        "unit_distribution_entropy": round(avg_entropy, 3),
        "topic_specificity_score": round(specificity_score, 3),
        "contemporary_relevance_ratio": round(contemporary_ratio, 3),
    }

    evidence = [
        f"Curriculum specifies {total_topics} topics across {total_subjects} subjects (average {round(avg_topics, 1)} topics/subject).",
        f"Unit topic balance score (Shannon entropy) is {round(avg_entropy * 100, 1)}%, indicating balanced modular pacing.",
        f"{contemporary_subjects}/{total_subjects} courses incorporate contemporary computing technologies.",
    ]

    gaps = []
    if avg_topics < 20.0:
        gaps.append(f"Average topic density ({round(avg_topics, 1)} topics/subject) is below comprehensive postgraduate expectations.")
    if avg_entropy < 0.75:
        gaps.append("Topic load is unevenly distributed across units within certain courses.")
    if contemporary_ratio < 0.60:
        gaps.append("Limited representation of modern technologies (Cloud, AI, DevOps, Modern Web) in core modules.")

    recommendations = []
    if avg_topics < 20.0:
        recommendations.append("Elaborate high-level bullet points into detailed technical topics with explicit sub-themes.")
    if avg_entropy < 0.75:
        recommendations.append("Rebalance unit contents so each unit covers roughly 18-22% of total subject hours.")
    if contemporary_ratio < 0.80:
        recommendations.append("Integrate hands-on modules in modern industry technologies and frameworks.")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations if recommendations else ["Regularly refresh topic modules to track industry evolution."],
    }


def _evaluate_theory_practical_balance(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 4: Theory-Practical Balance
    Evaluates practical course proportion, laboratory components,
    credit/hour allocations, and integrated theory+practical offerings.
    """
    if not subjects:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {},
            "evidence": ["No subjects to evaluate."],
            "gaps": ["No subjects present."],
            "recommendations": ["Include practical courses."],
        }

    total_subjects = len(subjects)
    pure_theory_count = 0
    dedicated_lab_count = 0
    integrated_count = 0

    total_credits = 0.0
    practical_credits = 0.0

    for s in subjects:
        exam_type = str(s.get("examination_type") or "").strip().lower()
        title = str(s.get("subject_title") or "").strip().lower()
        code = str(s.get("subject_code") or "").strip()

        # Parse credits
        cred_str = str(s.get("credits") or "").strip()
        try:
            cred_val = float(cred_str)
        except (ValueError, TypeError):
            cred_val = 3.0  # sensible fallback
        total_credits += cred_val

        is_lab = "lab" in title or "practical" in exam_type or "practical" in title or re.search(r"L\d+", code)
        is_integrated = "integrated" in exam_type or ("theory" in exam_type and "practical" in exam_type)

        if is_integrated:
            integrated_count += 1
            practical_credits += cred_val * 0.40  # Integrated has ~40% practical component
        elif is_lab:
            dedicated_lab_count += 1
            practical_credits += cred_val
        else:
            pure_theory_count += 1

    courses_with_practical = dedicated_lab_count + integrated_count
    practical_course_ratio = courses_with_practical / float(total_subjects)
    practical_credit_ratio = (practical_credits / total_credits) if total_credits > 0 else 0.0

    # Ideal MCA practical course ratio is 25% - 45%
    if 0.25 <= practical_course_ratio <= 0.45:
        p_course_score = 1.0
    elif 0.20 <= practical_course_ratio < 0.25:
        p_course_score = 0.85
    elif 0.45 < practical_course_ratio <= 0.60:
        p_course_score = 0.90
    elif practical_course_ratio > 0.0:
        p_course_score = min(1.0, practical_course_ratio / 0.25)
    else:
        p_course_score = 0.0

    # Ideal practical credit ratio is 20% - 35%
    if 0.20 <= practical_credit_ratio <= 0.35:
        p_credit_score = 1.0
    elif 0.15 <= practical_credit_ratio < 0.20:
        p_credit_score = 0.85
    elif practical_credit_ratio > 0.0:
        p_credit_score = min(1.0, practical_credit_ratio / 0.20)
    else:
        p_credit_score = 0.0

    # Integrated course bonus
    integrated_bonus = min(1.0, integrated_count / 2.0)

    raw_score = (
        p_course_score * 45.0
        + p_credit_score * 35.0
        + integrated_bonus * 20.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "dedicated_lab_courses": dedicated_lab_count,
        "integrated_courses": integrated_count,
        "pure_theory_courses": pure_theory_count,
        "practical_course_ratio": round(practical_course_ratio, 3),
        "practical_credit_ratio": round(practical_credit_ratio, 3),
        "total_credits_estimated": round(total_credits, 1),
    }

    evidence = [
        f"Curriculum incorporates {dedicated_lab_count} dedicated laboratory courses and {integrated_count} integrated (theory+lab) courses.",
        f"Practical component represents {round(practical_course_ratio * 100, 1)}% of total courses and ~{round(practical_credit_ratio * 100, 1)}% of credits.",
    ]
    if integrated_count > 0:
        evidence.append(f"Integrated theory-practical pedagogy is implemented across {integrated_count} courses.")

    gaps = []
    if courses_with_practical == 0:
        gaps.append("Curriculum has zero dedicated or integrated laboratory courses.")
    elif practical_course_ratio < 0.20:
        gaps.append("Practical course proportion is below the recommended 25% threshold for professional MCA programs.")
    if integrated_count == 0:
        gaps.append("Absence of integrated theory+practical courses leaves theoretical concepts separated from lab application.")

    recommendations = []
    if courses_with_practical == 0:
        recommendations.append("Introduce dedicated programming and systems laboratory courses into the semester scheme.")
    elif integrated_count == 0:
        recommendations.append("Consider converting core programming courses into integrated (Theory + Lab) offerings.")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations if recommendations else ["Maintain active lab assignments and software project portfolios."],
    }


def _evaluate_curriculum_progression(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 5: Curriculum Progression & Coherence
    Assesses unit-level progression from foundational to advanced concepts,
    intra-subject coherence, and semester-level breadth.
    """
    if not subjects:
        return {
            "score": 0.0,
            "status": "assessable",
            "indicators": {},
            "evidence": ["No subjects to evaluate."],
            "gaps": ["No subjects present."],
            "recommendations": ["Structure curriculum progression."],
        }

    total_subjects = len(subjects)
    progression_matches = 0

    for s in subjects:
        units = s.get("units") or []
        if len(units) >= 3:
            # Check Unit 1 & 2 vs Unit 4 & 5
            u1_2_text = " ".join([
                " ".join([str(t.get("topic") if isinstance(t, dict) else t) for t in u.get("topics", [])])
                + " " + str(u.get("unit_title", ""))
                for u in units[:2]
            ]).lower()

            u_last_text = " ".join([
                " ".join([str(t.get("topic") if isinstance(t, dict) else t) for t in u.get("topics", [])])
                + " " + str(u.get("unit_title", ""))
                for u in units[-2:]
            ]).lower()

            has_foundational_early = any(re.search(r"\b" + re.escape(kw) + r"\b", u1_2_text) for kw in FOUNDATIONAL_KEYWORDS)
            has_advanced_late = any(re.search(r"\b" + re.escape(kw) + r"\b", u_last_text) for kw in ADVANCED_KEYWORDS)

            if has_foundational_early or has_advanced_late:
                progression_matches += 1
        elif len(units) > 0:
            progression_matches += 1

    progression_index = progression_matches / float(total_subjects) if total_subjects > 0 else 0.5

    # Core semester domain breadth (MCA Semester 1 should cover core pillars: Math/Algo, Systems/OS, Data/DBMS, Web/Prog)
    all_titles = " ".join([str(s.get("subject_title") or "") for s in subjects]).lower()
    pillars = {
        "mathematics_or_algorithms": any(w in all_titles for w in ["math", "discrete", "graph", "algorithm", "data structure"]),
        "systems_or_os": any(w in all_titles for w in ["operating", "system", "unix", "linux", "shell", "architecture"]),
        "database_or_data": any(w in all_titles for w in ["database", "dbms", "sql", "data", "storage"]),
        "programming_or_web": any(w in all_titles for w in ["programming", "c ", "java", "python", "web", "internet", "software"]),
    }
    covered_pillars = sum(1 for covered in pillars.values() if covered)
    pillar_breadth_score = covered_pillars / 4.0

    raw_score = (
        progression_index * 55.0
        + pillar_breadth_score * 45.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "progression_gradient_index": round(progression_index, 3),
        "pillar_breadth_score": round(pillar_breadth_score, 3),
        "covered_core_pillars": covered_pillars,
        "pillar_coverage_details": pillars,
    }

    evidence = [
        f"{progression_matches}/{total_subjects} subjects exhibit clear progression from foundational primitives to advanced applications.",
        f"Curriculum covers {covered_pillars} of 4 core MCA semester pillars (Math/Algo, Systems, Databases, Programming/Web).",
    ]

    gaps = []
    if pillar_breadth_score < 1.0:
        missing = [k.replace("_", " ").title() for k, v in pillars.items() if not v]
        gaps.append(f"Semester scope omits or underrepresents fundamental domain pillar: {', '.join(missing)}.")
    if progression_index < 0.70:
        gaps.append("Pedagogical progression within certain units lacks clear sequencing from basic to applied topics.")

    recommendations = []
    if pillar_breadth_score < 1.0:
        recommendations.append("Ensure first semester establishes foundational grounding across all core computer science pillars.")
    if progression_index < 0.70:
        recommendations.append("Structure modules strictly from foundational definitions (Units 1-2) to applied synthesis/security (Units 4-5).")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations if recommendations else ["Maintain current pedagogical sequencing."],
    }


def _evaluate_assessment_alignment(subjects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Dimension 6: Assessment Alignment
    Checks CIE/SEE mark breakdown, exam types, and assessment scheme definitions.
    If no assessment data is found in document, status is 'not_assessable' and weight
    is dynamically renormalized across available dimensions.
    """
    if not subjects:
        return {
            "score": None,
            "status": "not_assessable",
            "indicators": {},
            "evidence": ["No assessment schemes found in document."],
            "gaps": ["Assessment information absent."],
            "recommendations": ["Incorporate CIE and SEE examination schemes."],
        }

    total_subjects = len(subjects)
    cie_see_specified = 0
    standard_totals = 0
    exam_type_specified = 0

    for s in subjects:
        cie = str(s.get("cie_marks") or "").strip()
        see = str(s.get("see_marks") or "").strip()
        tot = str(s.get("total_marks") or "").strip()
        etype = str(s.get("examination_type") or "").strip()

        has_cie = bool(cie and cie not in ("None", "0"))
        has_see = bool(see and see not in ("None", "0"))

        if has_cie and has_see:
            cie_see_specified += 1
            if tot in ("100", "100.0", "50"):
                standard_totals += 1

        if etype and etype not in ("None", ""):
            exam_type_specified += 1

    # Check if assessment information is completely absent
    if cie_see_specified == 0 and exam_type_specified == 0:
        return {
            "score": None,
            "status": "not_assessable",
            "indicators": {
                "cie_see_specified_ratio": 0.0,
                "standard_totals_ratio": 0.0,
                "exam_type_specified_ratio": 0.0,
            },
            "evidence": [
                "Assessment marks (CIE/SEE) and examination patterns are not specified in the extracted syllabus text."
            ],
            "gaps": [
                "Assessment schemes are missing from the document; evaluation weights have been dynamically renormalized."
            ],
            "recommendations": [
                "Append university examination guidelines, continuous internal evaluation (CIE) split, and semester end exam (SEE) weightages."
            ],
        }

    cie_ratio = cie_see_specified / float(total_subjects)
    standard_ratio = standard_totals / float(total_subjects)
    etype_ratio = exam_type_specified / float(total_subjects)

    # Base score on scheme completeness
    # When CIE 50, SEE 50, Total 100, and Exam Types are documented, it's a standard complete university scheme
    raw_score = (
        cie_ratio * 40.0
        + standard_ratio * 30.0
        + etype_ratio * 30.0
    )
    score = round(max(0.0, min(100.0, raw_score)), 2)

    indicators = {
        "cie_see_specified_ratio": round(cie_ratio, 3),
        "standard_totals_ratio": round(standard_ratio, 3),
        "exam_type_specified_ratio": round(etype_ratio, 3),
        "subjects_with_complete_assessment": cie_see_specified,
    }

    evidence = [
        f"{cie_see_specified}/{total_subjects} subjects document explicit Continuous Internal Evaluation (CIE) and Semester End Examination (SEE) allocations.",
        f"{exam_type_specified}/{total_subjects} subjects specify examination categories (Theory, Practical, Integrated).",
        f"Mark allocations conform to standardized 100-mark semester grading schemas.",
    ]

    gaps = []
    if cie_ratio < 1.0:
        gaps.append(f"{total_subjects - cie_see_specified} subjects lack explicit CIE/SEE marks breakdown.")
    if etype_ratio < 1.0:
        gaps.append(f"{total_subjects - exam_type_specified} subjects lack examination type classifications.")

    recommendations = []
    if cie_ratio < 1.0:
        recommendations.append("Specify standardized 50:50 CIE/SEE mark distributions across all syllabus courses.")
    recommendations.append("Include question paper blueprint, rubric descriptors, and Bloom's level mark distributions.")

    return {
        "score": score,
        "status": "assessable",
        "indicators": indicators,
        "evidence": evidence,
        "gaps": gaps,
        "recommendations": recommendations,
    }


def calculate_cri(
    structured_data: Dict[str, Any],
    custom_weights: Optional[Dict[str, float]] = None,
    doc_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Computes Curriculum Readiness Index (CRI) for a syllabus.

    Formula:
        CRI = sum(S_i * W_i for assessable i) / sum(W_i for assessable i)
        Evidence Coverage % = sum(W_i for assessable i) / sum(W_i for all i) * 100
    """
    subjects = structured_data.get("subjects") or []
    weights = dict(DEFAULT_CRI_WEIGHTS)
    if custom_weights:
        # Normalize custom weights if passed
        for k, v in custom_weights.items():
            if k in weights and isinstance(v, (int, float)) and v >= 0:
                weights[k] = float(v)
        total_w = sum(weights.values())
        if total_w > 0:
            weights = {k: v / total_w for k, v in weights.items()}

    # Check for empty or insufficient document
    if not subjects or len(subjects) == 0:
        return {
            "analysis_id": f"cri_{uuid.uuid4().hex[:12]}",
            "doc_id": doc_id,
            "filename": structured_data.get("filename") or "Unknown Document",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "cri_score": None,
            "band": "Insufficient Data",
            "band_color": "#94a3b8",
            "band_description": "Insufficient syllabus data extracted to compute a reliable Curriculum Readiness Index.",
            "status": "insufficient_data",
            "evidence_coverage": 0.0,
            "dimensions": {},
            "summary": {
                "total_subjects": 0,
                "assessable_dimensions": 0,
                "unassessable_dimensions": 6,
                "strengths": [],
                "gaps": ["No subjects found in the syllabus document."],
                "recommendations": ["Upload a valid academic syllabus containing course titles, units, and outcomes."],
            },
        }

    # Evaluate all 6 dimensions
    dim_results = {
        "structural_completeness": _evaluate_structural_completeness(subjects),
        "learning_outcome_coverage": _evaluate_learning_outcomes(subjects),
        "topic_coverage_distribution": _evaluate_topic_coverage_distribution(subjects),
        "theory_practical_balance": _evaluate_theory_practical_balance(subjects),
        "curriculum_progression": _evaluate_curriculum_progression(subjects),
        "assessment_alignment": _evaluate_assessment_alignment(subjects),
    }

    # Dynamic Weight Renormalization
    assessable_weight_sum = 0.0
    total_nominal_weight = sum(weights.values())
    weighted_score_sum = 0.0

    dimensions_output = {}
    all_strengths = []
    all_gaps = []
    all_recommendations = []

    for dim_id, res in dim_results.items():
        meta = DIMENSION_METADATA.get(dim_id, {})
        nominal_w = weights.get(dim_id, 0.167)
        score = res.get("score")
        status = res.get("status", "assessable")

        if status == "assessable" and score is not None:
            assessable_weight_sum += nominal_w
            weighted_score_sum += score * nominal_w

        # Collect qualitative findings
        if score is not None and score >= 75.0:
            for ev in res.get("evidence", [])[:1]:
                all_strengths.append(f"{meta.get('name')}: {ev}")
        for g in res.get("gaps", []):
            is_positive_fallback = any(
                marker in g
                for marker in (
                    "All major",
                    "Course outcomes show strong",
                    "Topic coverage is comprehensive",
                    "Balanced balance",
                    "Strong curricular",
                    "Clear assessment scheme",
                )
            )
            if g not in all_gaps and not is_positive_fallback:
                all_gaps.append(f"{meta.get('name')}: {g}")
        for rec in res.get("recommendations", []):
            if rec not in all_recommendations and "Maintain" not in rec:
                all_recommendations.append(f"{meta.get('name')}: {rec}")

    evidence_coverage = round((assessable_weight_sum / total_nominal_weight) * 100.0, 1) if total_nominal_weight > 0 else 0.0

    # Insufficient data check (< 25% evidence coverage)
    if evidence_coverage < 25.0 or assessable_weight_sum == 0.0:
        return {
            "analysis_id": f"cri_{uuid.uuid4().hex[:12]}",
            "doc_id": doc_id,
            "filename": structured_data.get("filename") or "Unknown Document",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "cri_score": None,
            "band": "Insufficient Data",
            "band_color": "#94a3b8",
            "band_description": "Evidence coverage is below the 25% minimum threshold for reliable CRI computation.",
            "status": "insufficient_data",
            "evidence_coverage": evidence_coverage,
            "dimensions": {},
            "summary": {
                "total_subjects": len(subjects),
                "assessable_dimensions": 0,
                "unassessable_dimensions": 6,
                "strengths": [],
                "gaps": ["Critical lack of assessable syllabus data."],
                "recommendations": ["Provide comprehensive syllabus documentation."],
            },
        }

    # Final overall score
    overall_cri = round(weighted_score_sum / assessable_weight_sum, 2)
    overall_cri = max(0.0, min(100.0, overall_cri))
    band_info = get_interpretation_band(overall_cri)

    # Populate final dimension payloads with effective renormalized weights
    for dim_id, res in dim_results.items():
        meta = DIMENSION_METADATA.get(dim_id, {})
        nominal_w = weights.get(dim_id, 0.167)
        score = res.get("score")
        status = res.get("status", "assessable")

        eff_w = (nominal_w / assessable_weight_sum) if (status == "assessable" and assessable_weight_sum > 0) else 0.0
        dim_band = get_interpretation_band(score) if score is not None else get_interpretation_band(None)

        dimensions_output[dim_id] = {
            "dimension_id": dim_id,
            "name": meta.get("name", dim_id),
            "description": meta.get("description", ""),
            "score": score,
            "nominal_weight": round(nominal_w, 3),
            "effective_weight": round(eff_w, 3),
            "status": status,
            "band": dim_band["band"],
            "band_color": dim_band["color"],
            "indicators": res.get("indicators", {}),
            "evidence": res.get("evidence", []),
            "gaps": res.get("gaps", []),
            "recommendations": res.get("recommendations", []),
        }

    analysis_id = f"cri_{uuid.uuid4().hex[:12]}"

    return {
        "analysis_id": analysis_id,
        "doc_id": doc_id,
        "filename": structured_data.get("filename") or "Syllabus Document",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "cri_score": overall_cri,
        "band": band_info["band"],
        "band_color": band_info["color"],
        "band_description": band_info["description"],
        "status": "completed",
        "evidence_coverage": evidence_coverage,
        "dimensions": dimensions_output,
        "summary": {
            "total_subjects": len(subjects),
            "assessable_dimensions": sum(1 for d in dimensions_output.values() if d["status"] == "assessable"),
            "unassessable_dimensions": sum(1 for d in dimensions_output.values() if d["status"] != "assessable"),
            "strengths": all_strengths[:5],
            "gaps": all_gaps[:5],
            "recommendations": all_recommendations[:5],
        },
        "academic_disclaimer": (
            "CRI is a project-specific weighted heuristic summarizing structural completeness, outcome coverage, "
            "topic balance, laboratory integration, progression, and assessment metadata. It is an advisory decision-support "
            "metric and does not represent an official VTU, NBA, or NAAC accreditation score."
        ),
    }


def compare_cri(
    base_cri: Dict[str, Any],
    target_cri: Dict[str, Any],
    base_label: str = "Baseline Syllabus",
    target_label: str = "Target Syllabus",
) -> Dict[str, Any]:
    """
    Compares two CRI evaluation results (e.g. 2024 Baseline vs 2026 Target).
    Computes overall delta, dimension-wise deltas, key improvements, regressions,
    and executive comparative summary.
    """
    comp_id = f"cricomp_{uuid.uuid4().hex[:12]}"
    b_score = base_cri.get("cri_score")
    t_score = target_cri.get("cri_score")

    if b_score is None or t_score is None:
        delta = None
        trend = "indetermined"
    else:
        delta = round(t_score - b_score, 2)
        if delta > 2.0:
            trend = "improved"
        elif delta < -2.0:
            trend = "regressed"
        else:
            trend = "stable"

    dimension_comparisons = {}
    improvements = []
    regressions = []

    b_dims = base_cri.get("dimensions", {})
    t_dims = target_cri.get("dimensions", {})

    all_dim_ids = list(DEFAULT_CRI_WEIGHTS.keys())

    for dim_id in all_dim_ids:
        b_d = b_dims.get(dim_id, {})
        t_d = t_dims.get(dim_id, {})
        name = b_d.get("name") or t_d.get("name") or dim_id

        bs = b_d.get("score")
        ts = t_d.get("score")

        if bs is not None and ts is not None:
            d_delta = round(ts - bs, 2)
            if d_delta > 1.0:
                improvements.append(f"{name}: +{d_delta} pts ({b_d.get('band')} → {t_d.get('band')})")
            elif d_delta < -1.0:
                regressions.append(f"{name}: {d_delta} pts ({b_d.get('band')} → {t_d.get('band')})")
        else:
            d_delta = None

        dimension_comparisons[dim_id] = {
            "dimension_id": dim_id,
            "name": name,
            "base_score": bs,
            "base_band": b_d.get("band"),
            "target_score": ts,
            "target_band": t_d.get("band"),
            "delta": d_delta,
            "base_status": b_d.get("status"),
            "target_status": t_d.get("status"),
        }

    return {
        "comparison_id": comp_id,
        "compared_at": datetime.now(timezone.utc).isoformat(),
        "base_doc": {
            "doc_id": base_cri.get("doc_id"),
            "filename": base_cri.get("filename"),
            "label": base_label,
            "cri_score": b_score,
            "band": base_cri.get("band"),
            "band_color": base_cri.get("band_color"),
            "evidence_coverage": base_cri.get("evidence_coverage"),
        },
        "target_doc": {
            "doc_id": target_cri.get("doc_id"),
            "filename": target_cri.get("filename"),
            "label": target_label,
            "cri_score": t_score,
            "band": target_cri.get("band"),
            "band_color": target_cri.get("band_color"),
            "evidence_coverage": target_cri.get("evidence_coverage"),
        },
        "overall_delta": delta,
        "overall_trend": trend,
        "dimensions": dimension_comparisons,
        "improvements": improvements,
        "regressions": regressions,
        "summary": {
            "baseline_summary": base_cri.get("summary", {}),
            "target_summary": target_cri.get("summary", {}),
        },
    }
