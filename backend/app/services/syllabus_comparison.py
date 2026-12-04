"""
CurricuLens Syllabus Comparison Service
Orchestrates end-to-end semantic curriculum comparison between two academic syllabus versions:
- Base (v1 / Previous Scheme) vs Target (v2 / Revised Scheme)
- Subject alignment with scheme-code adaptation & semantic title matching
- Unit/Module alignment & movement tracking
- Dense topic-level semantic matching & multi-class categorization (Unchanged, Modified, Added, Removed, Needs Review)
- Course Outcomes (CO) alignment & diff analysis
- Transparent explainability statements and source page traceability
"""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple, Set
import numpy as np

from app.services.semantic_matcher import (
    compute_similarity_matrix,
    compute_single_similarity,
    generate_explanation,
    get_active_matching_metadata,
    DEFAULT_MODEL_NAME,
    DEFAULT_UNCHANGED_THRESHOLD,
    DEFAULT_MODIFIED_THRESHOLD,
    DEFAULT_REVIEW_THRESHOLD,
)
from app.services import document_store
from app.services import comparison_store


class ComparisonValidationException(Exception):
    """Raised when syllabus documents cannot be compared due to validation failures."""
    pass


def normalize_subject_code(code: str) -> str:
    """Normalizes subject codes across regulation prefixes (e.g. 1MMC102 -> MMC102)."""
    if not code:
        return ""
    c = code.strip().upper()
    import re
    # Remove leading digits if followed by 2+ uppercase letters (e.g. 1MMC102 -> MMC102, 21CS54 -> CS54)
    m = re.match(r"^\d{1,2}([A-Z]{2,}\d+.*)$", c)
    if m:
        return m.group(1)
    # Remove hyphens or spaces (e.g. BCA-301 -> BCA301)
    return re.sub(r"[-_\s]", "", c)


def expand_academic_title(title: str) -> str:
    """Normalizes academic subject title by expanding common academic acronyms and abbreviations."""
    if not title:
        return ""
    import re
    t = title.lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"\blab\b", "laboratory", t)
    t = re.sub(r"\bdbms\b", "database management systems", t)
    t = re.sub(r"\bos\b", "operating systems", t)
    t = re.sub(r"\bds\b", "data structures", t)
    t = re.sub(r"\bai\b", "artificial intelligence", t)
    t = re.sub(r"\bml\b", "machine learning", t)
    t = re.sub(r"\balgo\b", "algorithms", t)
    t = re.sub(r"[-_/,\.:;]", " ", t)
    return " ".join(t.split())


def clean_title_words(title: str) -> set:
    """Extracts normalized academic keyword tokens for lexical verification."""
    if not title:
        return set()
    import re
    t = expand_academic_title(title)
    words = re.findall(r"\b[a-z]{3,}\b", t)
    stopwords = {"and", "for", "with", "the", "from", "into", "under", "using", "based", "introduction"}
    stemmed = set()
    for w in words:
        if w in stopwords:
            continue
        if w.endswith("ies"):
            stemmed.add(w[:-3] + "y")
        elif w.endswith("s") and not w.endswith("ss"):
            stemmed.add(w[:-1])
        else:
            stemmed.add(w)
    return stemmed


def is_laboratory_course(sub: Dict[str, Any]) -> bool:
    """Detects whether an academic subject is a laboratory/practical course versus lecture theory."""
    title = (sub.get("subject_title") or "").lower()
    code = (sub.get("subject_code") or "").lower()
    credits = sub.get("credits")
    if "lab" in title or "laboratory" in title or "lab" in code or "mmcl" in code or "csl" in code:
        return True
    if credits is not None:
        try:
            if float(credits) <= 2.0:
                return True
        except (ValueError, TypeError):
            pass
    return False


def compute_academic_title_similarity(
    title_b: str,
    title_t: str,
    model_name: str = DEFAULT_MODEL_NAME,
) -> float:
    """
    Computes unified semantic and lexical title similarity.
    Prioritizes normalized semantic title matching while accounting for acronyms,
    minor wording variations, and abbreviations.
    """
    if not title_b or not title_t:
        return 0.0
    exp_b = expand_academic_title(title_b)
    exp_t = expand_academic_title(title_t)
    emb_sim = compute_single_similarity(exp_b, exp_t, model_name=model_name)
    w1 = clean_title_words(title_b)
    w2 = clean_title_words(title_t)
    if not w1 or not w2:
        return float(emb_sim)
    overlap = len(w1.intersection(w2))
    containment = overlap / min(len(w1), len(w2))
    jaccard = overlap / len(w1.union(w2))
    lex_score = 0.7 * containment + 0.3 * jaccard
    return float(max(emb_sim, 0.4 * emb_sim + 0.6 * lex_score))


def _extract_topic_strings(subject: Dict[str, Any], limit: int = 80) -> List[str]:
    """Extracts unique cleaned topic strings across all units of a subject."""
    topics: List[str] = []
    seen = set()
    for u in subject.get("units", []) or []:
        for t in u.get("topics", []) or []:
            txt = t.get("topic") if isinstance(t, dict) else str(t)
            cleaned = " ".join((txt or "").split()).strip()
            key = cleaned.lower()
            if len(cleaned) >= 3 and key not in seen:
                seen.add(key)
                topics.append(cleaned)
                if len(topics) >= limit:
                    return topics
    return topics


def _extract_domain_keywords(subject: Dict[str, Any]) -> set:
    """Extracts meaningful domain vocabulary from unit titles, topics, and course outcomes."""
    import re
    chunks: List[str] = []
    for u in subject.get("units", []) or []:
        ut = (u.get("unit_title") or "").strip()
        if ut and not re.match(r"^(?:unit|module|chapter|part)\s*[-:]?\s*\d+$", ut, re.I):
            chunks.append(ut)
        for t in u.get("topics", []) or []:
            txt = t.get("topic") if isinstance(t, dict) else str(t)
            if txt:
                chunks.append(txt)
    for c in subject.get("course_outcomes", []) or []:
        if c.get("description"):
            chunks.append(c["description"])

    stop = {
        "and", "for", "with", "the", "from", "into", "under", "using", "based",
        "introduction", "overview", "concepts", "basic", "basics", "fundamentals",
        "applications", "application", "system", "systems", "course", "unit",
        "module", "understand", "apply", "analyze", "demonstrate", "ability",
        "problem", "concepts", "various", "different", "techniques", "methods",
    }
    words = set(re.findall(r"\b[a-z]{3,}\b", " ".join(chunks).lower()))
    return {w for w in words if w not in stop}


def compute_content_similarity(
    base_sub: Dict[str, Any],
    target_sub: Dict[str, Any],
    model_name: str = DEFAULT_MODEL_NAME,
) -> Tuple[float, float, float]:
    """
    Validates candidate subject alignment against academic content:
    - Descriptive unit titles (ignoring generic 'Unit 1' / 'Module 1' numbering placeholders)
    - Extracted unit topics semantic/lexical overlap and shared domain vocabulary
    - Course outcomes (CO) semantic similarity
    Returns (content_sim, unit_sim, co_sim).
    """
    import re
    generic_unit_re = re.compile(r"^(?:unit|module|chapter|part)\s*[-:]?\s*\d+$", re.I)

    b_units = [
        u.get("unit_title", "").strip()
        for u in base_sub.get("units", [])
        if (u.get("unit_title") or "").strip() and not generic_unit_re.match(u.get("unit_title", "").strip())
    ]
    t_units = [
        u.get("unit_title", "").strip()
        for u in target_sub.get("units", [])
        if (u.get("unit_title") or "").strip() and not generic_unit_re.match(u.get("unit_title", "").strip())
    ]
    unit_sim = 0.0
    if b_units and t_units:
        u_mat = compute_similarity_matrix(b_units, t_units, model_name=model_name)
        unit_sim = float(0.5 * np.mean(np.max(u_mat, axis=1)) + 0.5 * np.mean(np.max(u_mat, axis=0)))

    b_topics = _extract_topic_strings(base_sub)
    t_topics = _extract_topic_strings(target_sub)
    topic_sim = 0.0
    if b_topics and t_topics:
        top_mat = compute_similarity_matrix(b_topics, t_topics, model_name=model_name)
        b_to_t = float(np.mean(np.max(top_mat, axis=1)))
        t_to_b = float(np.mean(np.max(top_mat, axis=0)))
        # Weight stronger coverage direction (0.7) so expanded courses (e.g. OS -> OS + Shell Scripting) retain match fidelity
        topic_sim = 0.70 * max(b_to_t, t_to_b) + 0.30 * min(b_to_t, t_to_b)

    b_kw = _extract_domain_keywords(base_sub)
    t_kw = _extract_domain_keywords(target_sub)
    kw_overlap = 0.0
    if b_kw and t_kw:
        inter = len(b_kw.intersection(t_kw))
        kw_containment = inter / min(len(b_kw), len(t_kw))
        kw_jaccard = inter / len(b_kw.union(t_kw))
        kw_overlap = 0.80 * kw_containment + 0.20 * kw_jaccard

    b_cos = [c.get("description", "") for c in base_sub.get("course_outcomes", []) if c.get("description")]
    t_cos = [c.get("description", "") for c in target_sub.get("course_outcomes", []) if c.get("description")]
    co_sim = 0.0
    if b_cos and t_cos:
        c_mat = compute_similarity_matrix(b_cos, t_cos, model_name=model_name)
        co_b_to_t = float(np.mean(np.max(c_mat, axis=1)))
        co_t_to_b = float(np.mean(np.max(c_mat, axis=0)))
        co_sim = 0.65 * max(co_b_to_t, co_t_to_b) + 0.35 * min(co_b_to_t, co_t_to_b)

    weighted_parts: List[Tuple[float, float]] = []
    if len(b_units) >= 2 and len(t_units) >= 2:
        weighted_parts.append((0.20, unit_sim))
    elif b_units and t_units and unit_sim > 0.0:
        weighted_parts.append((0.15, unit_sim))
    if b_topics and t_topics:
        weighted_parts.append((0.50, max(topic_sim, kw_overlap)))
    if b_cos and t_cos:
        weighted_parts.append((0.30, co_sim))

    if weighted_parts:
        tot_w = sum(w for w, _ in weighted_parts)
        content_sim = sum(w * v for w, v in weighted_parts) / tot_w
    elif b_kw and t_kw:
        content_sim = kw_overlap
    else:
        content_sim = 0.0

    return float(content_sim), float(unit_sim), float(co_sim)


def align_subjects(
    base_subjects: List[Dict[str, Any]],
    target_subjects: List[Dict[str, Any]],
    model_name: str = DEFAULT_MODEL_NAME,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Aligns corresponding subjects between Base and Target curricula using a rigorous
    semantic-first multi-signal hierarchy:
    1. Prioritizes normalized subject title similarity. Never uses course code as sole condition.
    2. Validates candidate alignments using unit titles and course outcomes where available.
    3. Strictly rejects coincidental code matches when title and content are unrelated (e.g. Discrete Math vs DBMS).
    4. Recognizes renamed or resequenced subjects when title & content confirm alignment.
    5. Flags genuinely ambiguous candidates for manual committee review.
    6. Preserves all unmatched subjects as newly introduced or phased out.
    Returns (aligned_pairs, removed_subjects, added_subjects, ambiguous_subjects).
    """
    candidate_pairs = []

    # Step 1: Score all (base, target) subject pairs across Title, Content, and Code
    for b_idx, b_sub in enumerate(base_subjects):
        b_code = (b_sub.get("subject_code") or "").strip().upper()
        b_title = b_sub.get("subject_title") or ""
        b_lab = is_laboratory_course(b_sub)
        b_norm_code = normalize_subject_code(b_code)

        for t_idx, t_sub in enumerate(target_subjects):
            t_code = (t_sub.get("subject_code") or "").strip().upper()
            t_title = t_sub.get("subject_title") or ""
            t_lab = is_laboratory_course(t_sub)
            t_norm_code = normalize_subject_code(t_code)

            title_sim = compute_academic_title_similarity(b_title, t_title, model_name=model_name)
            content_sim, unit_sim, co_sim = compute_content_similarity(b_sub, t_sub, model_name=model_name)

            is_exact_code = (b_code == t_code and bool(b_code))
            is_scheme_code = (b_norm_code == t_norm_code and bool(b_norm_code) and not is_exact_code)
            code_matched = (is_exact_code or is_scheme_code)

            # Strict Rule: Reject coincidental code match if title & content are unrelated
            is_coincidental_code = code_matched and (title_sim < 0.40 and content_sim < 0.40)

            type_matched = (b_lab == t_lab)

            # Multi-signal composite academic score
            if title_sim >= 0.70:
                academic_score = 0.70 * title_sim + 0.30 * (content_sim if content_sim > 0 else title_sim)
            else:
                academic_score = 0.50 * title_sim + 0.50 * (content_sim if content_sim > 0 else title_sim)

            # Supporting boost for code match only if academic content supports it
            if code_matched and not is_coincidental_code and academic_score >= 0.50:
                academic_score = min(1.0, academic_score + 0.05)

            alignment_method = "title_semantic_similarity"
            if is_exact_code and not is_coincidental_code:
                alignment_method = "exact_code_verified"
            elif is_scheme_code and not is_coincidental_code:
                alignment_method = "scheme_adapted_code_verified"
            elif title_sim >= 0.70:
                alignment_method = "title_semantic_similarity"

            candidate_pairs.append({
                "b_idx": b_idx,
                "t_idx": t_idx,
                "base_subject": b_sub,
                "target_subject": t_sub,
                "b_code": b_code,
                "t_code": t_code,
                "b_title": b_title,
                "t_title": t_title,
                "title_similarity": float(title_sim),
                "content_similarity": float(content_sim),
                "unit_similarity": float(unit_sim),
                "co_similarity": float(co_sim),
                "academic_score": float(academic_score),
                "code_matched": code_matched,
                "is_coincidental_code": is_coincidental_code,
                "type_matched": type_matched,
                "alignment_method": alignment_method,
            })

    # Step 2: Greedy Bipartite Matching prioritized by academic evidence
    candidate_pairs.sort(key=lambda x: x["academic_score"], reverse=True)

    aligned_pairs = []
    matched_base_indices = set()
    matched_target_indices = set()

    for cand in candidate_pairs:
        b_idx = cand["b_idx"]
        t_idx = cand["t_idx"]
        if b_idx in matched_base_indices or t_idx in matched_target_indices:
            continue
        if cand["is_coincidental_code"]:
            continue
        if not cand["type_matched"]:
            continue

        title_sim = cand["title_similarity"]
        score = cand["academic_score"]
        content_sim = cand["content_similarity"]

        # Confirmed alignment:
        # 1) Standard multi-signal match (title >= 0.635 & compatible content >= 0.35)
        # 2) Near-exact normalized title match (title >= 0.85, e.g. DBMS -> DATABASE MANAGEMENT SYSTEM)
        #    supported by verified topic/unit/CO overlap (>= 0.22) across modernized units
        is_confirmed = (
            (title_sim >= 0.635 and (content_sim >= 0.35 or content_sim == 0.0))
            or (title_sim >= 0.85 and (content_sim >= 0.22 or content_sim == 0.0))
        )

        if is_confirmed:
            matched_base_indices.add(b_idx)
            matched_target_indices.add(t_idx)
            aligned_pairs.append({
                "base_subject": cand["base_subject"],
                "target_subject": cand["target_subject"],
                "alignment_method": cand["alignment_method"],
                "alignment_confidence": round(score, 4),
                "title_similarity": round(title_sim, 4),
                "content_similarity": round(content_sim, 4),
            })

    # Step 3: Collect Ambiguous Candidates among remaining unassigned subjects
    ambiguous_pairs = []
    for cand in candidate_pairs:
        b_idx = cand["b_idx"]
        t_idx = cand["t_idx"]
        if b_idx in matched_base_indices or t_idx in matched_target_indices:
            continue
        if cand["is_coincidental_code"]:
            continue

        title_sim = cand["title_similarity"]
        content_sim = cand["content_similarity"]
        score = cand["academic_score"]
        type_matched = cand["type_matched"]

        # Condition for flagging as ambiguous committee candidate
        if title_sim >= 0.45 or (score >= 0.45 and (cand["unit_similarity"] >= 0.50 or cand["co_similarity"] >= 0.50)):
            if not type_matched:
                reason = "Curriculum restructuring between lecture theory and laboratory course"
            elif title_sim >= 0.50:
                reason = "Significant semantic title overlap with potential curriculum paradigm replacement"
            else:
                reason = "Moderate semantic title and unit content overlap requiring committee verification"

            amb_method = "ambiguous_curriculum_candidate" if not type_matched else "ambiguous_title_candidate"
            ambiguous_pairs.append({
                "base_subject": cand["base_subject"],
                "target_subject": cand["target_subject"],
                "alignment_method": amb_method,
                "alignment_confidence": round(score, 4),
                "title_similarity": round(title_sim, 4),
                "content_similarity": round(content_sim, 4),
                "reason": reason,
            })

    # Step 4: Collect Truly Phased-Out and Newly Introduced Subjects
    removed_subjects = [base_subjects[i] for i in range(len(base_subjects)) if i not in matched_base_indices]
    added_subjects = [target_subjects[j] for j in range(len(target_subjects)) if j not in matched_target_indices]

    return aligned_pairs, removed_subjects, added_subjects, ambiguous_pairs


def compare_course_outcomes(
    base_cos: List[Dict[str, Any]],
    target_cos: List[Dict[str, Any]],
    model_name: str = DEFAULT_MODEL_NAME,
    unchanged_threshold: float = DEFAULT_UNCHANGED_THRESHOLD,
    modified_threshold: float = DEFAULT_MODIFIED_THRESHOLD,
) -> List[Dict[str, Any]]:
    """Compares Course Outcomes between aligned subjects."""
    if not base_cos and not target_cos:
        return []

    co_comparisons = []
    base_descs = [co.get("description", "") for co in base_cos]
    target_descs = [co.get("description", "") for co in target_cos]

    if not base_descs:
        for co in target_cos:
            co_comparisons.append({
                "co_id": co.get("outcome_id"),
                "base_co": None,
                "target_co": co.get("description"),
                "classification": "added",
                "similarity_score": 0.0,
                "target_page": co.get("source_page"),
                "explanation": "Newly added Course Outcome in revised syllabus.",
            })
        return co_comparisons

    if not target_descs:
        for co in base_cos:
            co_comparisons.append({
                "co_id": co.get("outcome_id"),
                "base_co": co.get("description"),
                "target_co": None,
                "classification": "removed",
                "similarity_score": 0.0,
                "base_page": co.get("source_page"),
                "explanation": "Course Outcome removed in revised syllabus.",
            })
        return co_comparisons

    sim_mat = compute_similarity_matrix(base_descs, target_descs, model_name=model_name)

    matched_targets = set()
    for b_idx, b_co in enumerate(base_cos):
        best_t_idx = int(np.argmax(sim_mat[b_idx]))
        best_score = float(sim_mat[b_idx, best_t_idx])

        if best_score >= modified_threshold and best_t_idx not in matched_targets:
            matched_targets.add(best_t_idx)
            t_co = target_cos[best_t_idx]
            classification = "unchanged" if best_score >= unchanged_threshold else "modified"
            co_comparisons.append({
                "base_co_id": b_co.get("outcome_id"),
                "target_co_id": t_co.get("outcome_id"),
                "base_co": b_co.get("description"),
                "target_co": t_co.get("description"),
                "classification": classification,
                "similarity_score": round(best_score, 4),
                "base_page": b_co.get("source_page"),
                "target_page": t_co.get("source_page"),
                "explanation": f"Course Outcome matched with {best_score * 100:.1f}% semantic similarity.",
            })
        else:
            co_comparisons.append({
                "base_co_id": b_co.get("outcome_id"),
                "target_co_id": None,
                "base_co": b_co.get("description"),
                "target_co": None,
                "classification": "removed",
                "similarity_score": 0.0,
                "base_page": b_co.get("source_page"),
                "explanation": "Course Outcome omitted in revised syllabus.",
            })

    # Unmatched target COs -> Added
    for t_idx, t_co in enumerate(target_cos):
        if t_idx not in matched_targets:
            co_comparisons.append({
                "base_co_id": None,
                "target_co_id": t_co.get("outcome_id"),
                "base_co": None,
                "target_co": t_co.get("description"),
                "classification": "added",
                "similarity_score": 0.0,
                "target_page": t_co.get("source_page"),
                "explanation": "Newly introduced Course Outcome in revised curriculum.",
            })

    return co_comparisons


def compare_aligned_subject_topics(
    base_sub: Dict[str, Any],
    target_sub: Dict[str, Any],
    model_name: str = DEFAULT_MODEL_NAME,
    unchanged_threshold: float = DEFAULT_UNCHANGED_THRESHOLD,
    modified_threshold: float = DEFAULT_MODIFIED_THRESHOLD,
    review_threshold: float = DEFAULT_REVIEW_THRESHOLD,
) -> Dict[str, Any]:
    """
    Performs dense topic matching within an aligned subject pair.
    Tracks unit alignment, unit migration, topic changes, and Course Outcomes.
    """
    # 1. Extract Base Topics
    base_items = []
    for u in base_sub.get("units", []):
        u_num = u.get("unit_number", 1)
        u_title = u.get("unit_title", f"Unit {u_num}")
        u_page = u.get("source_page")
        for t_idx, t in enumerate(u.get("topics", [])):
            t_str = t.get("topic") if isinstance(t, dict) else str(t)
            t_page = t.get("source_page", u_page) if isinstance(t, dict) else u_page
            base_items.append({
                "id": f"b_{base_sub.get('subject_code')}_u{u_num}_{t_idx}",
                "topic": t_str,
                "unit_number": u_num,
                "unit_title": u_title,
                "source_page": t_page,
            })

    # 2. Extract Target Topics
    target_items = []
    for u in target_sub.get("units", []):
        u_num = u.get("unit_number", 1)
        u_title = u.get("unit_title", f"Unit {u_num}")
        u_page = u.get("source_page")
        for t_idx, t in enumerate(u.get("topics", [])):
            t_str = t.get("topic") if isinstance(t, dict) else str(t)
            t_page = t.get("source_page", u_page) if isinstance(t, dict) else u_page
            target_items.append({
                "id": f"t_{target_sub.get('subject_code')}_u{u_num}_{t_idx}",
                "topic": t_str,
                "unit_number": u_num,
                "unit_title": u_title,
                "source_page": t_page,
            })

    base_texts = [b["topic"] for b in base_items]
    target_texts = [t["topic"] for t in target_items]

    topic_diffs = []
    matched_base_indices = set()
    matched_target_indices = set()

    if base_texts and target_texts:
        # Pairwise similarity matrix
        sim_matrix = compute_similarity_matrix(base_texts, target_texts, model_name=model_name)

        # Candidate pairs sorted by similarity descending
        candidates = []
        for i in range(len(base_texts)):
            for j in range(len(target_texts)):
                candidates.append((float(sim_matrix[i, j]), i, j))
        candidates.sort(key=lambda x: x[0], reverse=True)

        for score, i, j in candidates:
            if i in matched_base_indices or j in matched_target_indices:
                continue

            # Classify match
            if score >= review_threshold:
                matched_base_indices.add(i)
                matched_target_indices.add(j)

                b_item = base_items[i]
                t_item = target_items[j]

                if score >= unchanged_threshold:
                    classification = "unchanged"
                elif score >= modified_threshold:
                    classification = "modified"
                else:
                    classification = "needs_review"

                unit_moved = (b_item["unit_number"] != t_item["unit_number"])
                explanation = generate_explanation(
                    classification=classification,
                    similarity=score,
                    base_topic=b_item["topic"],
                    target_topic=t_item["topic"],
                    base_unit=b_item["unit_number"],
                    target_unit=t_item["unit_number"],
                )

                b_code = base_sub.get("subject_code") or ""
                t_code = target_sub.get("subject_code") or ""
                b_title = base_sub.get("subject_title") or ""
                t_title = target_sub.get("subject_title") or ""
                canonical_id = f"{b_code}->{t_code}" if b_code and t_code and b_code != t_code else (t_code or b_code or "Unknown")
                sub_label = f"{b_code} → {t_code}" if b_code and t_code and b_code != t_code else (t_code or b_code or "Unknown Subject")
                primary_title = t_title or b_title

                topic_diffs.append({
                    "match_id": f"match_{uuid.uuid4().hex[:8]}",
                    "base_topic": b_item["topic"],
                    "target_topic": t_item["topic"],
                    "base_unit": b_item["unit_number"],
                    "target_unit": t_item["unit_number"],
                    "base_unit_title": b_item["unit_title"],
                    "target_unit_title": t_item["unit_title"],
                    "unit_moved": unit_moved,
                    "similarity": round(score, 4),
                    "similarity_score": round(score, 4),
                    "category": classification,
                    "classification": classification,
                    "review_status": "automatic",
                    "base_page": b_item["source_page"],
                    "target_page": t_item["source_page"],
                    "canonical_subject_id": canonical_id,
                    "base_subject_code": b_code,
                    "target_subject_code": t_code,
                    "subject_code": sub_label,
                    "display_subject_code": sub_label,
                    "subject_title": primary_title,
                    "base_subject_title": b_title,
                    "target_subject_title": t_title,
                    "explanation": explanation,
                })

    # Unmatched Base Topics -> Removed
    b_code = base_sub.get("subject_code") or ""
    t_code = target_sub.get("subject_code") or ""
    b_title = base_sub.get("subject_title") or ""
    t_title = target_sub.get("subject_title") or ""
    canonical_id = f"{b_code}->{t_code}" if b_code and t_code and b_code != t_code else (b_code or t_code or "Unknown")
    sub_label = f"{b_code} → {t_code}" if b_code and t_code and b_code != t_code else (b_code or t_code or "Unknown Subject")
    primary_title = b_title or t_title
    for i, b_item in enumerate(base_items):
        if i not in matched_base_indices:
            topic_diffs.append({
                "match_id": f"rem_{uuid.uuid4().hex[:8]}",
                "base_topic": b_item["topic"],
                "target_topic": None,
                "base_unit": b_item["unit_number"],
                "target_unit": None,
                "base_unit_title": b_item["unit_title"],
                "target_unit_title": None,
                "unit_moved": False,
                "similarity": 0.0,
                "similarity_score": 0.0,
                "category": "removed",
                "classification": "removed",
                "review_status": "automatic",
                "base_page": b_item["source_page"],
                "target_page": None,
                "canonical_subject_id": canonical_id,
                "base_subject_code": b_code,
                "target_subject_code": t_code,
                "subject_code": sub_label,
                "display_subject_code": sub_label,
                "subject_title": primary_title,
                "base_subject_title": b_title,
                "target_subject_title": t_title,
                "explanation": f"Omitted topic from baseline Unit {b_item['unit_number']}; no matching topic in updated syllabus.",
            })

    # Unmatched Target Topics -> Added
    primary_title = t_title or b_title
    for j, t_item in enumerate(target_items):
        if j not in matched_target_indices:
            topic_diffs.append({
                "match_id": f"add_{uuid.uuid4().hex[:8]}",
                "base_topic": None,
                "target_topic": t_item["topic"],
                "base_unit": None,
                "target_unit": t_item["unit_number"],
                "base_unit_title": None,
                "target_unit_title": t_item["unit_title"],
                "unit_moved": False,
                "similarity": 0.0,
                "similarity_score": 0.0,
                "category": "added",
                "classification": "added",
                "review_status": "automatic",
                "base_page": None,
                "target_page": t_item["source_page"],
                "canonical_subject_id": canonical_id,
                "base_subject_code": b_code,
                "target_subject_code": t_code,
                "subject_code": sub_label,
                "display_subject_code": sub_label,
                "subject_title": primary_title,
                "base_subject_title": b_title,
                "target_subject_title": t_title,
                "explanation": f"Newly introduced topic in updated Unit {t_item['unit_number']}.",
            })

    # Unit-level alignment statistics
    base_unit_count = len(base_sub.get("units", []))
    target_unit_count = len(target_sub.get("units", []))

    # Course outcomes comparisons
    co_diffs = compare_course_outcomes(
        base_cos=base_sub.get("course_outcomes", []),
        target_cos=target_sub.get("course_outcomes", []),
        model_name=model_name,
        unchanged_threshold=unchanged_threshold,
        modified_threshold=modified_threshold,
    )

    return {
        "canonical_subject_id": canonical_id,
        "subject_code": sub_label,
        "display_subject_code": sub_label,
        "base_subject_code": b_code,
        "target_subject_code": t_code,
        "base_subject_title": b_title,
        "target_subject_title": t_title,
        "subject_title": primary_title,
        "base_credits": base_sub.get("credits"),
        "target_credits": target_sub.get("credits"),
        "base_units_count": base_unit_count,
        "target_units_count": target_unit_count,
        "units_changed": (base_unit_count != target_unit_count),
        "total_topics_analyzed": len(topic_diffs),
        "topic_comparisons": topic_diffs,
        "course_outcome_comparisons": co_diffs,
    }


def compare_syllabuses(
    base_doc_id: str,
    target_doc_id: str,
    model_name: str = DEFAULT_MODEL_NAME,
    unchanged_threshold: float = DEFAULT_UNCHANGED_THRESHOLD,
    modified_threshold: float = DEFAULT_MODIFIED_THRESHOLD,
    review_threshold: float = DEFAULT_REVIEW_THRESHOLD,
) -> Dict[str, Any]:
    """
    Main entry point for comparing two structured syllabus documents.
    Validates documents, aligns subjects, executes dense topic matching,
    tracks unit changes and COs, and persists comparison results.
    """
    # 1. Document Validation
    base_doc = document_store.get_document(base_doc_id)
    target_doc = document_store.get_document(target_doc_id)

    if not base_doc:
        raise ComparisonValidationException(f"Base syllabus document ID '{base_doc_id}' not found in current session.")
    if not target_doc:
        raise ComparisonValidationException(f"Target syllabus document ID '{target_doc_id}' not found in current session.")

    base_struct = base_doc.get("structured_data")
    target_struct = target_doc.get("structured_data")

    if not base_struct or not base_struct.get("success"):
        raise ComparisonValidationException(
            f"Base document '{base_doc.get('filename')}' has not completed Stage 4.1 structuring. Please structure it first."
        )
    if not target_struct or not target_struct.get("success"):
        raise ComparisonValidationException(
            f"Target document '{target_doc.get('filename')}' has not completed Stage 4.1 structuring. Please structure it first."
        )

    # Check for scanned image-only PDFs
    if base_struct.get("parsing_quality", {}).get("ocr_required") or base_doc.get("ocr_required"):
        raise ComparisonValidationException(
            f"Base document '{base_doc.get('filename')}' is a scanned image-only PDF. OCR preprocessing is required before comparison."
        )
    if target_struct.get("parsing_quality", {}).get("ocr_required") or target_doc.get("ocr_required"):
        raise ComparisonValidationException(
            f"Target document '{target_doc.get('filename')}' is a scanned image-only PDF. OCR preprocessing is required before comparison."
        )

    base_subjects = base_struct.get("subjects", [])
    target_subjects = target_struct.get("subjects", [])

    if not base_subjects:
        raise ComparisonValidationException(f"Base syllabus '{base_doc.get('filename')}' contains 0 identified academic subjects.")
    if not target_subjects:
        raise ComparisonValidationException(f"Target syllabus '{target_doc.get('filename')}' contains 0 identified academic subjects.")

    comp_id = f"comp_{uuid.uuid4().hex[:8]}"

    # 2. Subject Alignment (Semantic-First with Candidate Code Validation)
    aligned_pairs, removed_subs, added_subs, ambiguous_subs = align_subjects(
        base_subjects=base_subjects,
        target_subjects=target_subjects,
        model_name=model_name,
    )

    subject_comparisons = []
    all_topic_diffs = []
    all_co_diffs = []

    # 3. Process Aligned Subjects
    for pair in aligned_pairs:
        b_sub = pair["base_subject"]
        t_sub = pair["target_subject"]

        sub_diff = compare_aligned_subject_topics(
            base_sub=b_sub,
            target_sub=t_sub,
            model_name=model_name,
            unchanged_threshold=unchanged_threshold,
            modified_threshold=modified_threshold,
            review_threshold=review_threshold,
        )
        sub_diff["alignment_status"] = "aligned"
        sub_diff["alignment_method"] = pair["alignment_method"]
        sub_diff["alignment_confidence"] = pair["alignment_confidence"]
        sub_diff["title_similarity"] = pair["title_similarity"]

        subject_comparisons.append(sub_diff)
        all_topic_diffs.extend(sub_diff["topic_comparisons"])
        all_co_diffs.extend(sub_diff["course_outcome_comparisons"])

    aligned_topics_count = len(all_topic_diffs)

    # 4. Handle Phased-Out / Removed Subjects (Preserve baseline topics)
    removed_subject_summaries = []
    for rem_sub in removed_subs:
        b_code = rem_sub.get("subject_code") or ""
        b_title = rem_sub.get("subject_title") or ""
        sub_label = f"[Phased Out] {b_code}"

        rem_topic_diffs = []
        for u in rem_sub.get("units", []):
            u_num = u.get("unit_number")
            u_title = u.get("unit_title")
            for topic in u.get("topics", []):
                t_str = topic.get("topic") if isinstance(topic, dict) else str(topic)
                t_page = topic.get("source_page") if isinstance(topic, dict) else (u.get("source_page") or rem_sub.get("source_page"))
                rem_topic_diffs.append({
                    "match_id": f"rem_{uuid.uuid4().hex[:8]}",
                    "base_topic": t_str,
                    "target_topic": None,
                    "base_unit": u_num,
                    "target_unit": None,
                    "base_unit_title": u_title,
                    "target_unit_title": None,
                    "unit_moved": False,
                    "similarity": 0.0,
                    "similarity_score": 0.0,
                    "category": "removed",
                    "classification": "removed",
                    "review_status": "automatic",
                    "base_page": t_page,
                    "target_page": None,
                    "canonical_subject_id": b_code,
                    "base_subject_code": b_code,
                    "target_subject_code": None,
                    "subject_code": sub_label,
                    "display_subject_code": sub_label,
                    "subject_title": b_title,
                    "base_subject_title": b_title,
                    "target_subject_title": None,
                    "explanation": f"Discontinued topic from baseline Unit {u_num} under phased-out subject '{b_title}' ({b_code}).",
                })

        rem_co_diffs = []
        for co in rem_sub.get("course_outcomes", []):
            rem_co_diffs.append({
                "co_id": co.get("outcome_id"),
                "base_co": co.get("description"),
                "target_co": None,
                "classification": "removed",
                "similarity_score": 0.0,
                "base_page": co.get("source_page"),
                "explanation": f"Course Outcome phased out with discontinued subject '{b_title}'.",
            })

        rem_sub_diff = {
            "canonical_subject_id": b_code,
            "subject_code": sub_label,
            "display_subject_code": sub_label,
            "base_subject_code": b_code,
            "target_subject_code": None,
            "base_subject_title": b_title,
            "target_subject_title": None,
            "subject_title": b_title,
            "alignment_status": "phased_out",
            "alignment_method": "phased_out_from_baseline",
            "alignment_confidence": 0.0,
            "title_similarity": 0.0,
            "base_credits": rem_sub.get("credits"),
            "target_credits": None,
            "base_units_count": len(rem_sub.get("units", [])),
            "target_units_count": 0,
            "units_changed": True,
            "total_topics_analyzed": len(rem_topic_diffs),
            "topic_comparisons": rem_topic_diffs,
            "course_outcome_comparisons": rem_co_diffs,
        }

        subject_comparisons.append(rem_sub_diff)
        all_topic_diffs.extend(rem_topic_diffs)
        all_co_diffs.extend(rem_co_diffs)

        removed_subject_summaries.append({
            "subject_code": b_code,
            "subject_title": b_title,
            "credits": rem_sub.get("credits"),
            "total_topics": len(rem_topic_diffs),
            "status": "removed",
            "source_page": rem_sub.get("source_page"),
        })

    # 5. Handle Newly Introduced / Added Subjects (Preserve target topics)
    added_subject_summaries = []
    for add_sub in added_subs:
        t_code = add_sub.get("subject_code") or ""
        t_title = add_sub.get("subject_title") or ""
        sub_label = f"[New] {t_code}"

        add_topic_diffs = []
        for u in add_sub.get("units", []):
            u_num = u.get("unit_number")
            u_title = u.get("unit_title")
            for topic in u.get("topics", []):
                t_str = topic.get("topic") if isinstance(topic, dict) else str(topic)
                t_page = topic.get("source_page") if isinstance(topic, dict) else (u.get("source_page") or add_sub.get("source_page"))
                add_topic_diffs.append({
                    "match_id": f"add_{uuid.uuid4().hex[:8]}",
                    "base_topic": None,
                    "target_topic": t_str,
                    "base_unit": None,
                    "target_unit": u_num,
                    "base_unit_title": None,
                    "target_unit_title": u_title,
                    "unit_moved": False,
                    "similarity": 0.0,
                    "similarity_score": 0.0,
                    "category": "added",
                    "classification": "added",
                    "review_status": "automatic",
                    "base_page": None,
                    "target_page": t_page,
                    "canonical_subject_id": t_code,
                    "base_subject_code": None,
                    "target_subject_code": t_code,
                    "subject_code": sub_label,
                    "display_subject_code": sub_label,
                    "subject_title": t_title,
                    "base_subject_title": None,
                    "target_subject_title": t_title,
                    "explanation": f"Newly introduced topic in updated subject '{t_title}' ({t_code}) Unit {u_num}.",
                })

        add_co_diffs = []
        for co in add_sub.get("course_outcomes", []):
            add_co_diffs.append({
                "co_id": co.get("outcome_id"),
                "base_co": None,
                "target_co": co.get("description"),
                "classification": "added",
                "similarity_score": 0.0,
                "target_page": co.get("source_page"),
                "explanation": f"Newly introduced Course Outcome in updated subject '{t_title}'.",
            })

        add_sub_diff = {
            "canonical_subject_id": t_code,
            "subject_code": sub_label,
            "display_subject_code": sub_label,
            "base_subject_code": None,
            "target_subject_code": t_code,
            "base_subject_title": None,
            "target_subject_title": t_title,
            "subject_title": t_title,
            "alignment_status": "newly_introduced",
            "alignment_method": "newly_introduced_in_target",
            "alignment_confidence": 0.0,
            "title_similarity": 0.0,
            "base_credits": None,
            "target_credits": add_sub.get("credits"),
            "base_units_count": 0,
            "target_units_count": len(add_sub.get("units", [])),
            "units_changed": True,
            "total_topics_analyzed": len(add_topic_diffs),
            "topic_comparisons": add_topic_diffs,
            "course_outcome_comparisons": add_co_diffs,
        }

        subject_comparisons.append(add_sub_diff)
        all_topic_diffs.extend(add_topic_diffs)
        all_co_diffs.extend(add_co_diffs)

        added_subject_summaries.append({
            "subject_code": t_code,
            "subject_title": t_title,
            "credits": add_sub.get("credits"),
            "total_topics": len(add_topic_diffs),
            "status": "added",
            "source_page": add_sub.get("source_page"),
        })

    # 6. Overall Comparison Statistics
    unchanged_count = sum(1 for t in all_topic_diffs if t.get("classification") == "unchanged")
    modified_count = sum(1 for t in all_topic_diffs if t.get("classification") == "modified")
    added_count = sum(1 for t in all_topic_diffs if t.get("classification") == "added")
    removed_count = sum(1 for t in all_topic_diffs if t.get("classification") == "removed")
    needs_review_count = sum(1 for t in all_topic_diffs if t.get("classification") == "needs_review")
    unit_movement_count = sum(1 for t in all_topic_diffs if t.get("unit_moved"))

    stats = {
        "total_base_subjects": len(base_subjects),
        "total_target_subjects": len(target_subjects),
        "total_subjects_compared": len(aligned_pairs),
        "aligned_subjects_count": len(aligned_pairs),
        "removed_subjects_count": len(removed_subs),
        "added_subjects_count": len(added_subs),
        "subjects_removed": len(removed_subs),
        "subjects_added": len(added_subs),
        "ambiguous_subjects_count": len(ambiguous_subs),
        "aligned_topics_analyzed": aligned_topics_count,
        "total_topics_analyzed": len(all_topic_diffs),
        "unchanged_topics": unchanged_count,
        "modified_topics": modified_count,
        "added_topics": added_count,
        "removed_topics": removed_count,
        "needs_review_topics": needs_review_count,
        "topics_with_unit_movement": unit_movement_count,
        "total_course_outcomes_compared": len(all_co_diffs),
        "manually_reviewed_count": 0,
    }

    matching_meta = get_active_matching_metadata(model_name)

    result = {
        "success": True,
        "comparison_id": comp_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "matching_engine": matching_meta,
        "config": {
            "model_name": model_name,
            "matching_backend": matching_meta["matching_backend"],
            "neural_embeddings_used": matching_meta["neural_embeddings_used"],
            "unchanged_threshold": unchanged_threshold,
            "modified_threshold": modified_threshold,
            "review_threshold": review_threshold,
        },
        "base_document": {
            "doc_id": base_doc_id,
            "filename": base_doc.get("filename"),
            "metadata": base_struct.get("metadata", {}),
            "total_pages": base_doc.get("total_pages"),
        },
        "target_document": {
            "doc_id": target_doc_id,
            "filename": target_doc.get("filename"),
            "metadata": target_struct.get("metadata", {}),
            "total_pages": target_doc.get("total_pages"),
        },
        "comparison_statistics": stats,
        "aligned_subjects": aligned_pairs,
        "ambiguous_subjects": ambiguous_subs,
        "subject_comparisons": subject_comparisons,
        "removed_subjects": removed_subject_summaries,
        "added_subjects": added_subject_summaries,
        "all_topic_comparisons": all_topic_diffs,
    }

    # Save to comparison store
    comparison_store.save_comparison(comp_id, result)
    return result
