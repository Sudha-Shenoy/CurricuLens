import React, { useState, useMemo } from 'react';
import {
  GitCompare,
  CheckCircle,
  AlertTriangle,
  XCircle,
  Sliders,
  Filter,
  Search,
  BookOpen,
  Award,
  RefreshCw,
  ArrowRight,
  Sparkles,
  Info,
  Check,
  ChevronDown,
  ChevronUp,
  MessageSquare,
  HelpCircle,
  ArrowUpRight,
  ShieldCheck,
} from 'lucide-react';
import { submitReviewAction, compareSyllabuses } from '../services/api.js';

/**
 * Safely extracts a displayable text string and source page from a topic value.
 * Handles strings, objects with keys {topic, source_page}, arrays, null, and undefined.
 */
function extractTopicTextAndPage(rawTopic, fallbackPage = null) {
  if (rawTopic === null || rawTopic === undefined) {
    return { text: null, page: fallbackPage };
  }

  if (typeof rawTopic === 'string') {
    const trimmed = rawTopic.trim();
    return { text: trimmed || null, page: fallbackPage };
  }

  if (typeof rawTopic === 'number') {
    return { text: String(rawTopic), page: fallbackPage };
  }

  if (Array.isArray(rawTopic)) {
    const extracted = rawTopic
      .map((item) => extractTopicTextAndPage(item).text)
      .filter(Boolean);
    return {
      text: extracted.length > 0 ? extracted.join(', ') : null,
      page: fallbackPage,
    };
  }

  if (typeof rawTopic === 'object') {
    const topicText =
      rawTopic.topic ??
      rawTopic.text ??
      rawTopic.name ??
      rawTopic.title ??
      rawTopic.description;
    const pageNum =
      rawTopic.source_page ??
      rawTopic.page ??
      rawTopic.page_number ??
      fallbackPage;

    if (typeof topicText === 'string') {
      return { text: topicText.trim() || null, page: pageNum };
    }
    if (typeof topicText === 'object' && topicText !== null) {
      return extractTopicTextAndPage(topicText, pageNum);
    }
    return { text: null, page: pageNum };
  }

  return { text: String(rawTopic), page: fallbackPage };
}

function ComparisonWorkspace({
  comparisonResult,
  onUpdateComparison,
  baseDoc,
  targetDoc,
}) {
  const [filterCategory, setFilterCategory] = useState('ALL');
  const [selectedSubjectCode, setSelectedSubjectCode] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [showConfig, setShowConfig] = useState(false);
  const [showSubjectDetails, setShowSubjectDetails] = useState(false);

  // Configurable threshold controls
  const [unchangedThresh, setUnchangedThresh] = useState(
    comparisonResult?.configuration?.unchanged_threshold || 0.82
  );
  const [modifiedThresh, setModifiedThresh] = useState(
    comparisonResult?.configuration?.modified_threshold || 0.60
  );
  const [reviewThresh, setReviewThresh] = useState(
    comparisonResult?.configuration?.review_threshold || 0.45
  );
  const [modelName, setModelName] = useState(
    comparisonResult?.configuration?.model_name || 'all-MiniLM-L6-v2'
  );
  const [isRecomputing, setIsRecomputing] = useState(false);
  const [recomputeError, setRecomputeError] = useState(null);

  // Review interaction state for topic cards
  const [reviewingMatchId, setReviewingMatchId] = useState(null);
  const [reviewAction, setReviewAction] = useState('confirm_match');
  const [reviewNotes, setReviewNotes] = useState('');
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewSuccessMsg, setReviewSuccessMsg] = useState('');

  if (!comparisonResult) {
    return null;
  }

  const {
    comparison_id,
    created_at,
    comparison_statistics,
    subject_comparisons,
    all_topic_comparisons,
    aligned_subjects,
    ambiguous_subjects,
    removed_subjects,
    added_subjects,
  } = comparisonResult;

  // Handle re-running comparison with custom thresholds
  const handleRecompute = async () => {
    setIsRecomputing(true);
    setRecomputeError(null);
    try {
      const res = await compareSyllabuses(baseDoc.doc_id, targetDoc.doc_id, {
        model_name: modelName,
        unchanged_threshold: Number(unchangedThresh),
        modified_threshold: Number(modifiedThresh),
        review_threshold: Number(reviewThresh),
      });
      const resultData = res && (res.data || res);
      if (resultData && (resultData.success || resultData.comparison_id)) {
        onUpdateComparison(resultData);
      } else {
        setRecomputeError(res?.error || res?.detail || res?.message || 'Failed to recompute comparison with given parameters.');
      }
    } catch (err) {
      setRecomputeError(err.message || 'Error executing recomputation.');
    } finally {
      setIsRecomputing(false);
    }
  };

  // Handle manual review submission
  const handleSubmitReview = async (matchId) => {
    if (!matchId) return;
    setSubmittingReview(true);
    setReviewSuccessMsg('');
    try {
      const res = await submitReviewAction(comparison_id, {
        match_id: matchId,
        action: reviewAction,
        user_notes: reviewNotes || `Decision applied by syllabus reviewer.`,
      });
      const resultData = res && (res.data || res);
      if (resultData && (resultData.success || resultData.comparison_id)) {
        onUpdateComparison(resultData);
        setReviewingMatchId(null);
        setReviewNotes('');
        setReviewSuccessMsg(`Review decision recorded for match #${matchId}.`);
        setTimeout(() => setReviewSuccessMsg(''), 4000);
      }
    } catch (err) {
      alert(`Review submission error: ${err.message}`);
    } finally {
      setSubmittingReview(false);
    }
  };

  // Step 1: Map every topic match_id to its parent subject comparison metadata
  const topicToSubjectMap = useMemo(() => {
    const map = new Map();
    (subject_comparisons || []).forEach((sc, sIdx) => {
      const bCode = sc.base_subject_code || '';
      const tCode = sc.target_subject_code || '';
      const canonicalId =
        sc.canonical_subject_id ||
        (bCode && tCode && bCode !== tCode ? `${bCode}->${tCode}` : (tCode || bCode || `sub_${sIdx}`));
      const displayCode =
        sc.display_subject_code ||
        sc.subject_code ||
        (bCode && tCode && bCode !== tCode ? `${bCode} → ${tCode}` : (tCode || bCode || 'Subject'));
      const title = sc.subject_title || sc.target_subject_title || sc.base_subject_title || '';

      const parentMeta = {
        canonical_subject_id: canonicalId,
        subject_code: displayCode,
        display_subject_code: displayCode,
        base_subject_code: bCode,
        target_subject_code: tCode,
        subject_title: title,
        base_subject_title: sc.base_subject_title || '',
        target_subject_title: sc.target_subject_title || '',
      };

      (sc.topic_comparisons || []).forEach((tItem) => {
        if (tItem && typeof tItem === 'object') {
          if (tItem.match_id) {
            map.set(tItem.match_id, parentMeta);
          }
          const bExt = extractTopicTextAndPage(tItem.base_topic);
          const tExt = extractTopicTextAndPage(tItem.target_topic);
          if (bExt.text || tExt.text) {
            const pairKey = `${bExt.text || ''}:::${tExt.text || ''}`;
            map.set(pairKey, parentMeta);
          }
        }
      });
    });
    return map;
  }, [subject_comparisons]);

  // Step 2: Canonical Subject Options for Dropdown Selection
  const subjectOptions = useMemo(() => {
    const options = [];
    (subject_comparisons || []).forEach((sc, sIdx) => {
      const bCode = sc.base_subject_code || '';
      const tCode = sc.target_subject_code || '';
      const status = sc.alignment_status || (bCode && tCode ? 'aligned' : bCode ? 'phased_out' : 'newly_introduced');
      const canonicalId =
        sc.canonical_subject_id ||
        (bCode && tCode && bCode !== tCode ? `${bCode}->${tCode}` : (tCode || bCode || `sub_${sIdx}`));
      const title = sc.subject_title || sc.target_subject_title || sc.base_subject_title || '';
      const count = Array.isArray(sc.topic_comparisons) ? sc.topic_comparisons.length : 0;

      let displayCode = '';
      let displayLabel = '';

      if (status === 'phased_out') {
        displayCode = `[Phased Out] ${bCode}`;
        displayLabel = `[Phased Out] ${bCode ? `${bCode} - ` : ''}${title} (${count} topics)`;
      } else if (status === 'newly_introduced') {
        displayCode = `[New] ${tCode}`;
        displayLabel = `[New] ${tCode ? `${tCode} - ` : ''}${title} (${count} topics)`;
      } else {
        displayCode = bCode && tCode && bCode !== tCode ? `${bCode} → ${tCode}` : (tCode || bCode || 'Subject');
        displayLabel = `${displayCode}${title ? ` - ${title}` : ''} (${count} topics)`;
      }

      options.push({
        canonicalId,
        displayLabel,
        bCode,
        tCode,
        displayCode,
        title,
        status,
        count,
      });
    });

    // Logical display order: Aligned subjects first, then Phased Out, then Newly Introduced
    const orderPriority = { aligned: 1, phased_out: 2, newly_introduced: 3 };
    options.sort((a, b) => (orderPriority[a.status] || 99) - (orderPriority[b.status] || 99));

    return options;
  }, [subject_comparisons]);

  // Step 3: Comprehensive Normalization Layer for Topic Comparisons
  const normalizedTopics = useMemo(() => {
    let rawList =
      Array.isArray(all_topic_comparisons) && all_topic_comparisons.length > 0
        ? all_topic_comparisons
        : Array.isArray(comparisonResult?.all_topic_diffs) && comparisonResult.all_topic_diffs.length > 0
          ? comparisonResult.all_topic_diffs
          : [];

    // Fallback: If flattened list is empty, reconstruct directly from subject_comparisons
    if (rawList.length === 0 && Array.isArray(subject_comparisons)) {
      rawList = subject_comparisons.flatMap((s) => s.topic_comparisons || []);
    }

    return rawList.map((item, idx) => {
      if (!item || typeof item !== 'object') {
        return {
          match_id: `topic_fallback_${idx}`,
          category: 'needs_review',
          classification: 'needs_review',
          similarity: null,
          similarity_score: null,
          canonical_subject_id: 'general',
          subject_code: 'General',
          display_subject_code: 'General',
          base_topic: 'Unknown topic',
          target_topic: 'Unknown topic',
          explanation: 'Unspecified topic comparison record.',
          review_status: 'automatic',
          unit_moved: false,
        };
      }

      // Safe category determination with fallback
      const rawCategory = item.category || item.classification || 'needs_review';
      const safeCategory = typeof rawCategory === 'string' && rawCategory.trim()
        ? rawCategory.trim().toLowerCase()
        : 'needs_review';

      // Safe numeric similarity
      let safeSimilarity = null;
      if (typeof item.similarity === 'number' && !isNaN(item.similarity)) {
        safeSimilarity = item.similarity;
      } else if (typeof item.similarity_score === 'number' && !isNaN(item.similarity_score)) {
        safeSimilarity = item.similarity_score;
      }

      // Safe normalization of base_topic and target_topic (handling { topic, source_page } objects)
      const baseInfo = extractTopicTextAndPage(item.base_topic, item.base_page);
      const targetInfo = extractTopicTextAndPage(item.target_topic, item.target_page);

      const safeBaseTopic = baseInfo.text;
      const safeTargetTopic = targetInfo.text;
      const safeBasePage = baseInfo.page ?? item.base_page ?? null;
      const safeTargetPage = targetInfo.page ?? item.target_page ?? null;

      // Retrieve parent subject metadata if available
      const pairKey = `${safeBaseTopic || ''}:::${safeTargetTopic || ''}`;
      const parentMeta =
        (item.match_id && topicToSubjectMap.get(item.match_id)) ||
        topicToSubjectMap.get(pairKey) ||
        {};

      const bCode = item.base_subject_code || parentMeta.base_subject_code || '';
      const tCode = item.target_subject_code || parentMeta.target_subject_code || '';
      const canonicalSubId =
        item.canonical_subject_id ||
        parentMeta.canonical_subject_id ||
        (bCode && tCode && bCode !== tCode ? `${bCode}->${tCode}` : (tCode || bCode || ''));
      const subCode =
        item.display_subject_code ||
        item.subject_code ||
        parentMeta.subject_code ||
        (bCode && tCode && bCode !== tCode ? `${bCode} → ${tCode}` : (tCode || bCode || (canonicalSubId || 'General')));
      const subTitle = item.subject_title || parentMeta.subject_title || '';

      const safeExplanation = typeof item.explanation === 'string'
        ? item.explanation
        : (item.explanation?.explanation || item.explanation?.text || '');

      return {
        ...item,
        match_id: item.match_id || `match_${idx}`,
        base_topic: safeBaseTopic,
        target_topic: safeTargetTopic,
        base_page: safeBasePage,
        target_page: safeTargetPage,
        explanation: safeExplanation,
        category: safeCategory,
        classification: safeCategory,
        similarity: safeSimilarity,
        similarity_score: safeSimilarity,
        canonical_subject_id: canonicalSubId,
        subject_code: subCode,
        display_subject_code: subCode,
        base_subject_code: bCode,
        target_subject_code: tCode,
        subject_title: subTitle,
      };
    });
  }, [all_topic_comparisons, comparisonResult, subject_comparisons, topicToSubjectMap]);

  // Step 4: Topics scoped by the selected Subject (ensures immediate updates to counts & cards)
  const subjectScopedTopics = useMemo(() => {
    if (selectedSubjectCode === 'ALL') {
      return normalizedTopics;
    }
    return normalizedTopics.filter((item) => {
      // Exact canonical subject match
      if (item.canonical_subject_id === selectedSubjectCode) return true;
      // Exact aligned pair match
      if (selectedSubjectCode.includes('->') && item.canonical_subject_id === selectedSubjectCode) return true;
      // Discrete code matching without substring leakage
      if (item.base_subject_code && item.base_subject_code === selectedSubjectCode && !item.target_subject_code) return true;
      if (item.target_subject_code && item.target_subject_code === selectedSubjectCode && !item.base_subject_code) return true;
      if (item.display_subject_code && item.display_subject_code === selectedSubjectCode) return true;
      if (item.subject_code && item.subject_code === selectedSubjectCode) return true;
      return false;
    });
  }, [normalizedTopics, selectedSubjectCode]);

  // Dynamic Category Counters derived from Subject-Scoped Topics
  const categoryCounts = useMemo(() => {
    const counts = {
      all: subjectScopedTopics.length,
      unchanged: 0,
      modified: 0,
      added: 0,
      removed: 0,
      needs_review: 0,
      unit_moved: 0,
    };
    subjectScopedTopics.forEach((t) => {
      const rawCat = t.category || t.classification || 'needs_review';
      const cat = typeof rawCat === 'string' && rawCat.trim() ? rawCat.trim().toLowerCase() : 'needs_review';
      if (cat === 'unchanged') counts.unchanged += 1;
      else if (cat === 'modified') counts.modified += 1;
      else if (cat === 'added') counts.added += 1;
      else if (cat === 'removed') counts.removed += 1;
      else if (cat === 'needs_review') counts.needs_review += 1;

      if (t.unit_moved) counts.unit_moved += 1;
    });
    return counts;
  }, [subjectScopedTopics]);

  // Filter topics based on active category, subject-scoped list, and search query
  const filteredTopics = useMemo(() => {
    return subjectScopedTopics.filter((item) => {
      // Category filter
      if (filterCategory !== 'ALL') {
        const rawCat = item.category || item.classification || 'needs_review';
        const cat = typeof rawCat === 'string' && rawCat.trim() ? rawCat.trim().toLowerCase() : 'needs_review';

        if (filterCategory === 'needs_review') {
          const isReview =
            cat === 'needs_review' ||
            item.review_status === 'needs_review';
          if (!isReview) return false;
        } else if (filterCategory === 'unit_moved') {
          if (!item.unit_moved) return false;
        } else {
          if (cat !== filterCategory) {
            return false;
          }
        }
      }

      // Search query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const baseText = typeof item.base_topic === 'string' ? item.base_topic.toLowerCase() : '';
        const targetText = typeof item.target_topic === 'string' ? item.target_topic.toLowerCase() : '';
        const expl = typeof item.explanation === 'string' ? item.explanation.toLowerCase() : '';
        const sub = typeof item.subject_code === 'string' ? item.subject_code.toLowerCase() : '';
        if (!baseText.includes(q) && !targetText.includes(q) && !expl.includes(q) && !sub.includes(q)) {
          return false;
        }
      }

      return true;
    });
  }, [subjectScopedTopics, filterCategory, searchQuery]);

  return (
    <div className="comparison-workspace-container">
      {/* Header Bar */}
      <div className="comp-header-bar">
        <div className="comp-title-area">
          <div className="comp-badge">
            <GitCompare size={18} />
            <span>CurricuLens Semantic Engine</span>
          </div>
          <h3 className="comp-main-heading">
            Semantic Curriculum Comparison & Gap Analysis
          </h3>
          <div className="comp-documents-pair">
            <span className="doc-version-pill base-pill">
              Base: <strong>{baseDoc?.filename || 'v1'}</strong>
            </span>
            <ArrowRight size={16} className="text-muted" />
            <span className="doc-version-pill target-pill">
              Target: <strong>{targetDoc?.filename || 'v2'}</strong>
            </span>
          </div>

          {/* Comparison ID, Timestamp & Alignment Debug Strip */}
          <div className="comp-debug-strip">
            <span className="debug-badge id-badge" title="Unique Comparison Identifier">
              <strong>ID:</strong> {comparison_id || 'N/A'}
            </span>
            {created_at && (
              <span className="debug-badge time-badge" title="Timestamp when comparison was computed">
                <strong>Generated:</strong> {new Date(created_at).toLocaleString()}
              </span>
            )}
            <span className="debug-badge align-badge" title="Subject alignment breakdown">
              <strong>Subjects:</strong> {comparison_statistics?.aligned_subjects_count ?? subject_comparisons?.length ?? 0} Aligned
              {comparison_statistics?.removed_subjects_count ? `, ${comparison_statistics.removed_subjects_count} Removed` : ''}
              {comparison_statistics?.added_subjects_count ? `, ${comparison_statistics.added_subjects_count} Added` : ''}
              {comparison_statistics?.ambiguous_subjects_count ? `, ${comparison_statistics.ambiguous_subjects_count} Ambiguous` : ''}
            </span>
          </div>
        </div>

        <div className="comp-header-actions">
          <button
            className="btn btn-primary btn-sm btn-recompute"
            onClick={handleRecompute}
            disabled={isRecomputing}
            title="Re-run dense semantic comparison with fresh alignment logic"
          >
            <RefreshCw size={14} className={isRecomputing ? 'spinner-icon' : ''} />
            <span>{isRecomputing ? 'Recomputing...' : 'Re-run Fresh Comparison'}</span>
          </button>

          <button
            className={`btn btn-secondary btn-sm ${showConfig ? 'active' : ''}`}
            onClick={() => setShowConfig(!showConfig)}
          >
            <Sliders size={14} />
            <span>Threshold Controls {showConfig ? <ChevronUp size={14} /> : <ChevronDown size={14} />}</span>
          </button>
        </div>
      </div>

      {/* Threshold & Model Configuration Drawer */}
      {showConfig && (
        <div className="comp-config-drawer">
          <div className="config-drawer-header">
            <Sliders size={16} />
            <h5>Dense Semantic Matching Configuration</h5>
            <span className="config-subtext">Adjust cosine similarity thresholds and neural model</span>
          </div>

          <div className="config-grid">
            <div className="config-field">
              <label>Model Architecture</label>
              <select value={modelName} onChange={(e) => setModelName(e.target.value)}>
                <option value="all-MiniLM-L6-v2">all-MiniLM-L6-v2 (Fast Dense Embeddings)</option>
                <option value="paraphrase-MiniLM-L3-v2">paraphrase-MiniLM-L3-v2 (Ultra Lightweight)</option>
              </select>
            </div>

            <div className="config-field">
              <div className="slider-label-row">
                <label>Unchanged Threshold (Cosine)</label>
                <span className="slider-value">{(unchangedThresh * 100).toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min="0.70"
                max="0.95"
                step="0.01"
                value={unchangedThresh}
                onChange={(e) => setUnchangedThresh(parseFloat(e.target.value))}
              />
              <span className="field-hint">Similarity ≥ {(unchangedThresh * 100).toFixed(0)}% is marked Unchanged</span>
            </div>

            <div className="config-field">
              <div className="slider-label-row">
                <label>Modified Threshold (Cosine)</label>
                <span className="slider-value">{(modifiedThresh * 100).toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min="0.50"
                max="0.80"
                step="0.01"
                value={modifiedThresh}
                onChange={(e) => setModifiedThresh(parseFloat(e.target.value))}
              />
              <span className="field-hint">Similarity between {(modifiedThresh * 100).toFixed(0)}% - {(unchangedThresh * 100).toFixed(0)}% is Modified</span>
            </div>

            <div className="config-field">
              <div className="slider-label-row">
                <label>Needs Review Threshold</label>
                <span className="slider-value">{(reviewThresh * 100).toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min="0.30"
                max="0.60"
                step="0.01"
                value={reviewThresh}
                onChange={(e) => setReviewThresh(parseFloat(e.target.value))}
              />
              <span className="field-hint">Similarity between {(reviewThresh * 100).toFixed(0)}% - {(modifiedThresh * 100).toFixed(0)}% flagged for Review</span>
            </div>
          </div>

          <div className="config-actions-bar">
            {recomputeError && <span className="config-error">{recomputeError}</span>}
            <button
              className="btn btn-primary btn-sm"
              onClick={handleRecompute}
              disabled={isRecomputing}
            >
              {isRecomputing ? (
                <>
                  <RefreshCw size={14} className="spinner-icon" />
                  <span>Recomputing Embeddings...</span>
                </>
              ) : (
                <>
                  <Sparkles size={14} />
                  <span>Apply & Recompute Comparison</span>
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Review Feedback Banner */}
      {reviewSuccessMsg && (
        <div className="comp-toast-success">
          <CheckCircle size={16} />
          <span>{reviewSuccessMsg}</span>
        </div>
      )}

      {/* Comparison Statistics Dashboard (6 Cards) */}
      <div className="comp-stats-dashboard">
        <div className="stat-card stat-subjects">
          <div className="stat-card-top">
            <span className="stat-label">Subjects Compared</span>
            <BookOpen size={18} className="stat-icon" />
          </div>
          <div className="stat-number">{comparison_statistics?.total_subjects_compared || 0}</div>
          <div className="stat-subtext">
            <span>{comparison_statistics?.aligned_subjects_count || 0} aligned across schemes</span>
          </div>
        </div>

        <div className="stat-card stat-unchanged">
          <div className="stat-card-top">
            <span className="stat-label">Unchanged Topics</span>
            <CheckCircle size={18} className="stat-icon text-green" />
          </div>
          <div className="stat-number">{comparison_statistics?.unchanged_topics || 0}</div>
          <div className="stat-subtext">
            <span>
              {comparison_statistics?.total_topics_analyzed
                ? ((comparison_statistics.unchanged_topics / comparison_statistics.total_topics_analyzed) * 100).toFixed(1)
                : 0}
              % retention
            </span>
          </div>
        </div>

        <div className="stat-card stat-modified">
          <div className="stat-card-top">
            <span className="stat-label">Modified Topics</span>
            <RefreshCw size={18} className="stat-icon text-blue" />
          </div>
          <div className="stat-number">{comparison_statistics?.modified_topics || 0}</div>
          <div className="stat-subtext">
            <span>Evolved & expanded scope</span>
          </div>
        </div>

        <div className="stat-card stat-added">
          <div className="stat-card-top">
            <span className="stat-label">Newly Added</span>
            <Sparkles size={18} className="stat-icon text-purple" />
          </div>
          <div className="stat-number">{comparison_statistics?.added_topics || 0}</div>
          <div className="stat-subtext">
            <span>Fresh topics in v2</span>
          </div>
        </div>

        <div className="stat-card stat-removed">
          <div className="stat-card-top">
            <span className="stat-label">Removed Topics</span>
            <XCircle size={18} className="stat-icon text-red" />
          </div>
          <div className="stat-number">{comparison_statistics?.removed_topics || 0}</div>
          <div className="stat-subtext">
            <span>Discontinued from v1</span>
          </div>
        </div>

        <div className="stat-card stat-review">
          <div className="stat-card-top">
            <span className="stat-label">Needs Review</span>
            <AlertTriangle size={18} className="stat-icon text-amber" />
          </div>
          <div className="stat-number">{comparison_statistics?.needs_review_topics || 0}</div>
          <div className="stat-subtext">
            <span>
              {comparison_statistics?.manually_reviewed_count || 0} already verified
            </span>
          </div>
        </div>
      </div>

      {/* Special Movements & Scheme Changes Banner */}
      <div className="comp-insights-ribbon">
        <div className="insight-pill">
          <ArrowUpRight size={15} />
          <span>
            <strong>{comparison_statistics?.topics_with_unit_movement || 0} Topics</strong> moved across course units
          </span>
        </div>
        {comparison_statistics?.subjects_added > 0 && (
          <div className="insight-pill purple-pill">
            <Sparkles size={15} />
            <span>
              <strong>+{comparison_statistics.subjects_added} Subject</strong> newly introduced in target scheme
            </span>
          </div>
        )}
        {comparison_statistics?.subjects_removed > 0 && (
          <div className="insight-pill red-pill">
            <XCircle size={15} />
            <span>
              <strong>-{comparison_statistics.subjects_removed} Subject</strong> phased out from base scheme
            </span>
          </div>
        )}
        <button
          className="btn-link-details"
          onClick={() => setShowSubjectDetails(!showSubjectDetails)}
        >
          {showSubjectDetails ? 'Hide Subject & CO Details' : 'View Subject & CO Alignment'}
        </button>
      </div>

      {/* Subject-Level & CO Alignment Details Drawer */}
      {showSubjectDetails && (
        <div className="subject-alignment-panel">
          <div className="sub-align-header">
            <BookOpen size={16} />
            <h5>Subject Alignment & Course Outcome (CO) Change Analysis</h5>
          </div>

          <div className="sub-align-list">
            {(subject_comparisons || []).map((sc, sIdx) => (
              <div key={sIdx} className="sub-align-card">
                <div className="sub-align-top">
                  <div className="sub-codes-pair">
                    <span className="sub-code-badge base">{sc.base_subject_code}</span>
                    <ArrowRight size={14} />
                    <span className="sub-code-badge target">{sc.target_subject_code}</span>
                    <span className="sub-title-text">{sc.base_subject_title || sc.target_subject_title}</span>
                  </div>
                  <div className="sub-align-meta">
                    <span className="align-method-chip">{sc.alignment_method}</span>
                    <span className="align-conf-chip">
                      {(sc.alignment_confidence * 100).toFixed(0)}% Match
                    </span>
                  </div>
                </div>

                {/* CO Comparison Summary */}
                {sc.course_outcomes_diff && (
                  <div className="co-diff-summary">
                    <div className="co-diff-heading">
                      <Award size={14} />
                      <span>Course Outcomes (CO) Status:</span>
                    </div>
                    <div className="co-badges-row">
                      <span className="co-badge green">
                        {sc.course_outcomes_diff.unchanged_cos || 0} Retained
                      </span>
                      <span className="co-badge blue">
                        {sc.course_outcomes_diff.modified_cos || 0} Updated
                      </span>
                      <span className="co-badge purple">
                        {sc.course_outcomes_diff.added_cos || 0} Added
                      </span>
                      <span className="co-badge red">
                        {sc.course_outcomes_diff.removed_cos || 0} Removed
                      </span>
                    </div>
                  </div>
                )}
              </div>
            ))}

            {/* Ambiguous Subject Candidates (Flagged for Academic Review) */}
            {ambiguous_subjects && ambiguous_subjects.length > 0 && (
              <div className="ambiguous-subjects-section">
                <div className="sub-group-title text-amber">
                  <AlertTriangle size={14} />
                  <span>Ambiguous Subject Candidates ({ambiguous_subjects.length}) — Flagged for Committee Review</span>
                </div>
                {ambiguous_subjects.map((amb, aIdx) => (
                  <div key={`amb-${aIdx}`} className="sub-align-card card-ambiguous">
                    <div className="sub-align-top">
                      <div className="sub-codes-pair">
                        <span className="sub-code-badge base">{amb.base_subject?.subject_code}</span>
                        <ArrowRight size={14} />
                        <span className="sub-code-badge target">{amb.target_subject?.subject_code}</span>
                        <span className="sub-title-text">
                          {amb.base_subject?.subject_title} vs {amb.target_subject?.subject_title}
                        </span>
                      </div>
                      <div className="sub-align-meta">
                        <span className="align-method-chip text-amber">{amb.alignment_method}</span>
                        <span className="align-conf-chip text-amber">
                          {(amb.title_similarity * 100).toFixed(0)}% Similarity
                        </span>
                      </div>
                    </div>
                    {amb.reason && (
                      <p className="amb-reason-text">
                        <Info size={12} />
                        <span>{amb.reason}</span>
                      </p>
                    )}
                    <div className="amb-filter-actions" style={{ display: 'flex', gap: '8px', marginTop: '8px' }}>
                      {amb.base_subject?.subject_code && (
                        <button
                          type="button"
                          className="btn-filter-sub"
                          style={{ fontSize: '11px', padding: '3px 8px', borderRadius: '4px', border: '1px solid #cbd5e1', background: '#fff', cursor: 'pointer' }}
                          onClick={() => setSelectedSubjectCode(amb.base_subject.subject_code)}
                        >
                          Filter {amb.base_subject.subject_code} Baseline Topics
                        </button>
                      )}
                      {amb.target_subject?.subject_code && (
                        <button
                          type="button"
                          className="btn-filter-sub"
                          style={{ fontSize: '11px', padding: '3px 8px', borderRadius: '4px', border: '1px solid #cbd5e1', background: '#fff', cursor: 'pointer' }}
                          onClick={() => setSelectedSubjectCode(amb.target_subject.subject_code)}
                        >
                          Filter {amb.target_subject.subject_code} Target Topics
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Newly Introduced Subjects */}
            {added_subjects && added_subjects.length > 0 && (
              <div className="added-subjects-section">
                <div className="sub-group-title text-purple">
                  <Sparkles size={14} />
                  <span>Newly Introduced Subjects in Revised Scheme ({added_subjects.length})</span>
                </div>
                <div className="unmatched-subs-grid">
                  {added_subjects.map((asub, asIdx) => (
                    <div
                      key={`added-${asIdx}`}
                      className="unmatched-sub-pill pill-added"
                      style={{ cursor: 'pointer' }}
                      title={`Click to filter ${asub.subject_code} topics`}
                      onClick={() => setSelectedSubjectCode(asub.subject_code)}
                    >
                      <span className="sub-code-badge target">{asub.subject_code}</span>
                      <span className="unmatched-title">{asub.subject_title}</span>
                      {asub.total_topics > 0 && <span className="sub-topics-badge">{asub.total_topics} Topics</span>}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Phased Out / Removed Subjects */}
            {removed_subjects && removed_subjects.length > 0 && (
              <div className="removed-subjects-section">
                <div className="sub-group-title text-red">
                  <XCircle size={14} />
                  <span>Phased Out Subjects from Baseline Scheme ({removed_subjects.length})</span>
                </div>
                <div className="unmatched-subs-grid">
                  {removed_subjects.map((rsub, rsIdx) => (
                    <div
                      key={`removed-${rsIdx}`}
                      className="unmatched-sub-pill pill-removed"
                      style={{ cursor: 'pointer' }}
                      title={`Click to filter ${rsub.subject_code} topics`}
                      onClick={() => setSelectedSubjectCode(rsub.subject_code)}
                    >
                      <span className="sub-code-badge base">{rsub.subject_code}</span>
                      <span className="unmatched-title">{rsub.subject_title}</span>
                      {rsub.total_topics > 0 && <span className="sub-topics-badge">{rsub.total_topics} Topics</span>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Filter and Navigation Toolbar */}
      <div className="comp-toolbar">
        <div className="category-filter-tabs">
          <button
            className={`cat-tab ${filterCategory === 'ALL' ? 'active' : ''}`}
            onClick={() => setFilterCategory('ALL')}
          >
            All Topics ({categoryCounts.all})
          </button>
          <button
            className={`cat-tab tab-unchanged ${filterCategory === 'unchanged' ? 'active' : ''}`}
            onClick={() => setFilterCategory('unchanged')}
          >
            Unchanged ({categoryCounts.unchanged})
          </button>
          <button
            className={`cat-tab tab-modified ${filterCategory === 'modified' ? 'active' : ''}`}
            onClick={() => setFilterCategory('modified')}
          >
            Modified ({categoryCounts.modified})
          </button>
          <button
            className={`cat-tab tab-added ${filterCategory === 'added' ? 'active' : ''}`}
            onClick={() => setFilterCategory('added')}
          >
            Added ({categoryCounts.added})
          </button>
          <button
            className={`cat-tab tab-removed ${filterCategory === 'removed' ? 'active' : ''}`}
            onClick={() => setFilterCategory('removed')}
          >
            Removed ({categoryCounts.removed})
          </button>
          <button
            className={`cat-tab tab-review ${filterCategory === 'needs_review' ? 'active' : ''}`}
            onClick={() => setFilterCategory('needs_review')}
          >
            Needs Review ({categoryCounts.needs_review})
          </button>
          <button
            className={`cat-tab tab-movement ${filterCategory === 'unit_moved' ? 'active' : ''}`}
            onClick={() => setFilterCategory('unit_moved')}
          >
            Unit Moved ({categoryCounts.unit_moved})
          </button>
        </div>

        <div className="comp-filter-selectors">
          {/* Subject Filter Dropdown */}
          <div className="filter-select-wrapper">
            <label htmlFor="comp-sub-select">Subject:</label>
            <select
              id="comp-sub-select"
              value={selectedSubjectCode}
              onChange={(e) => setSelectedSubjectCode(e.target.value)}
            >
              <option value="ALL">All Subjects ({subjectOptions.length})</option>
              {subjectOptions.map((opt, sIdx) => (
                <option key={sIdx} value={opt.canonicalId}>
                  {opt.displayLabel}
                </option>
              ))}
            </select>
          </div>

          {/* Search Box */}
          <div className="comp-search-box">
            <Search size={14} className="search-icon" />
            <input
              type="text"
              placeholder="Search topic or concept..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button className="search-clear-btn" onClick={() => setSearchQuery('')}>
                ×
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Filter Results Counter */}
      <div className="comp-results-info">
        <span>
          Showing <strong>{filteredTopics.length}</strong> topics matching active criteria
        </span>
      </div>

      {/* Detailed Side-by-Side Topic Comparison Cards */}
      <div className="topic-diff-list">
        {filteredTopics.length === 0 ? (
          <div className="comp-empty-state">
            <Info size={24} />
            <p>No topic comparisons match your selected filter criteria.</p>
          </div>
        ) : (
          filteredTopics.map((topicItem, tIdx) => {
            const isReviewOpen = reviewingMatchId === topicItem.match_id;
            const isManuallyReviewed = topicItem.review_status === 'manually_reviewed';

            const rawCat = topicItem?.category || topicItem?.classification || 'needs_review';
            const cat = typeof rawCat === 'string' && rawCat.trim() ? rawCat.trim().toLowerCase() : 'needs_review';
            const catLabel = cat === 'needs_review' ? 'Needs Review' : (typeof cat === 'string' ? cat.toUpperCase() : 'REVIEW');
            const similarityVal = topicItem.similarity;
            const hasSimilarity = typeof similarityVal === 'number' && !isNaN(similarityVal);

            return (
              <div
                key={topicItem.match_id || tIdx}
                className={`topic-diff-card card-${cat} ${topicItem.unit_moved ? 'card-unit-moved' : ''
                  }`}
              >
                {/* Topic Card Top Bar */}
                <div className="diff-card-header">
                  <div className="diff-header-left">
                    <span className={`category-tag tag-${cat}`}>
                      {catLabel}
                    </span>

                    {hasSimilarity && (
                      <span
                        className="similarity-pill"
                        title={`Cosine Similarity: ${(similarityVal * 100).toFixed(1)}%`}
                      >
                        {(similarityVal * 100).toFixed(0)}% Similarity
                      </span>
                    )}

                    {topicItem.unit_moved && (
                      <span className="unit-movement-pill">
                        <ArrowUpRight size={13} />
                        <span>Unit {topicItem.base_unit ?? '?'} → Unit {topicItem.target_unit ?? '?'}</span>
                      </span>
                    )}

                    <span className="subject-origin-pill">{topicItem.subject_code || 'General'}</span>
                  </div>

                  <div className="diff-header-right">
                    {isManuallyReviewed && (
                      <span className="reviewed-badge">
                        <ShieldCheck size={13} />
                        <span>Reviewed ({topicItem.user_action})</span>
                      </span>
                    )}

                    <button
                      className="btn-review-toggle"
                      onClick={() => setReviewingMatchId(isReviewOpen ? null : topicItem.match_id)}
                      title="Manual Review & Verification"
                    >
                      <MessageSquare size={13} />
                      <span>{isReviewOpen ? 'Close Review' : 'Review Match'}</span>
                    </button>
                  </div>
                </div>

                {/* Side-by-side Topic Comparison Content */}
                <div className="diff-card-body">
                  <div className="side-by-side-grid">
                    {/* Base Document Topic Side */}
                    <div className={`diff-side base-side ${!topicItem.base_topic ? 'empty-side' : ''}`}>
                      <div className="side-indicator-row">
                        <span className="side-indicator base-indicator">Base Syllabus (v1)</span>
                        {topicItem.base_unit && (
                          <span className="unit-label">Unit {topicItem.base_unit}</span>
                        )}
                        {topicItem.base_page && (
                          <span className="page-label">p. {topicItem.base_page}</span>
                        )}
                      </div>
                      <div className="diff-topic-content">
                        {topicItem.base_topic ? (
                          <p className="topic-text">
                            {typeof topicItem.base_topic === 'string'
                              ? topicItem.base_topic
                              : (topicItem.base_topic?.topic || String(topicItem.base_topic || ''))}
                          </p>
                        ) : (
                          <span className="not-present-text">— Not present in base syllabus —</span>
                        )}
                      </div>
                    </div>

                    {/* Target Document Topic Side */}
                    <div className={`diff-side target-side ${!topicItem.target_topic ? 'empty-side' : ''}`}>
                      <div className="side-indicator-row">
                        <span className="side-indicator target-indicator">Target Syllabus (v2)</span>
                        {topicItem.target_unit && (
                          <span className="unit-label">Unit {topicItem.target_unit}</span>
                        )}
                        {topicItem.target_page && (
                          <span className="page-label">p. {topicItem.target_page}</span>
                        )}
                      </div>
                      <div className="diff-topic-content">
                        {topicItem.target_topic ? (
                          <p className="topic-text">
                            {typeof topicItem.target_topic === 'string'
                              ? topicItem.target_topic
                              : (topicItem.target_topic?.topic || String(topicItem.target_topic || ''))}
                          </p>
                        ) : (
                          <span className="not-present-text">— Discontinued in target syllabus —</span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* AI Explanation Statement */}
                  {topicItem.explanation && (
                    <div className="diff-explanation-box">
                      <Info size={14} className="explanation-icon" />
                      <p className="explanation-text">{topicItem.explanation}</p>
                    </div>
                  )}

                  {/* User Review Note Display */}
                  {isManuallyReviewed && topicItem.user_notes && (
                    <div className="reviewer-notes-box">
                      <span className="reviewer-notes-label">Committee Reviewer Note:</span>
                      <p className="reviewer-notes-text">"{topicItem.user_notes}"</p>
                    </div>
                  )}

                  {/* Manual Review Action Panel */}
                  {isReviewOpen && (
                    <div className="manual-review-panel">
                      <div className="review-panel-header">
                        <ShieldCheck size={15} />
                        <h6>Academic Review Decision for Match #{topicItem.match_id}</h6>
                      </div>

                      <div className="review-decision-row">
                        <div className="action-buttons-group">
                          <button
                            type="button"
                            className={`action-btn ${reviewAction === 'confirm_match' ? 'active-green' : ''}`}
                            onClick={() => setReviewAction('confirm_match')}
                          >
                            <Check size={13} />
                            <span>Confirm Match</span>
                          </button>
                          <button
                            type="button"
                            className={`action-btn ${reviewAction === 'reject_match' ? 'active-red' : ''}`}
                            onClick={() => setReviewAction('reject_match')}
                          >
                            <XCircle size={13} />
                            <span>Reject Match</span>
                          </button>
                          <button
                            type="button"
                            className={`action-btn ${reviewAction === 'mark_added' ? 'active-purple' : ''}`}
                            onClick={() => setReviewAction('mark_added')}
                          >
                            <Sparkles size={13} />
                            <span>Mark Added</span>
                          </button>
                          <button
                            type="button"
                            className={`action-btn ${reviewAction === 'mark_removed' ? 'active-amber' : ''}`}
                            onClick={() => setReviewAction('mark_removed')}
                          >
                            <XCircle size={13} />
                            <span>Mark Removed</span>
                          </button>
                        </div>
                      </div>

                      <div className="review-notes-row">
                        <input
                          type="text"
                          placeholder="Academic rationale (e.g. Concept verified identical by MCA board)..."
                          value={reviewNotes}
                          onChange={(e) => setReviewNotes(e.target.value)}
                        />
                        <button
                          className="btn btn-primary btn-sm"
                          disabled={submittingReview}
                          onClick={() => handleSubmitReview(topicItem.match_id)}
                        >
                          {submittingReview ? (
                            <>
                              <RefreshCw size={13} className="spinner-icon" />
                              <span>Saving...</span>
                            </>
                          ) : (
                            <span>Save Decision</span>
                          )}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

class ComparisonErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  componentDidCatch(error, errorInfo) {
    console.error("ComparisonWorkspace render error caught:", error, errorInfo);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div
          className="comp-empty-state"
          style={{
            padding: '2rem',
            border: '1px solid #ef4444',
            borderRadius: '8px',
            background: '#fef2f2',
            color: '#991b1b',
            margin: '1.5rem 0',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem' }}>
            <AlertTriangle size={24} color="#dc2626" />
            <h4 style={{ margin: 0, color: '#b91c1c' }}>Comparison Workspace Rendering Error</h4>
          </div>
          <p style={{ margin: '0 0 1rem 0', fontSize: '0.95rem' }}>
            {this.state.error?.message || 'An unexpected rendering error occurred while displaying topic comparisons.'}
          </p>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => this.setState({ hasError: false, error: null })}
          >
            Retry Rendering
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function SafeComparisonWorkspace(props) {
  return (
    <ComparisonErrorBoundary>
      <ComparisonWorkspace {...props} />
    </ComparisonErrorBoundary>
  );
}
