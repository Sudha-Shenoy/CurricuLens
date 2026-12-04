import React, { useState, useEffect, useMemo } from 'react';
import {
  GraduationCap,
  Target,
  Layers,
  Award,
  Sparkles,
  Search,
  Filter,
  CheckCircle2,
  AlertTriangle,
  Clock,
  HelpCircle,
  FileText,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  TrendingUp,
  TrendingDown,
  ArrowRight,
  Info,
  ShieldCheck,
  Check,
  Edit3,
  ExternalLink,
  BookOpen,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
  PieChart,
  Pie,
} from 'recharts';
import {
  analyzeBlooms,
  compareBlooms,
  fetchBloomsFramework,
  fetchBloomsAnalysis,
  updateBloomsReview,
} from '../services/api';

const LEVEL_COLORS = {
  Remember: '#94a3b8',
  Understand: '#38bdf8',
  Apply: '#34d399',
  Analyze: '#fbbf24',
  Evaluate: '#f87171',
  Create: '#c084fc',
};

const QUALITY_BAND_COLORS = {
  Exemplary: '#10b981',
  Proficient: '#3b82f6',
  Developing: '#f59e0b',
  'Needs Revision': '#ef4444',
};

const BLOOMS_LEVELS = {
  Remember: { level: 1, name: 'Remember', tier: 'LOTS', color: '#94a3b8' },
  Understand: { level: 2, name: 'Understand', tier: 'LOTS', color: '#38bdf8' },
  Apply: { level: 3, name: 'Apply', tier: 'HOTS', color: '#34d399' },
  Analyze: { level: 4, name: 'Analyze', tier: 'HOTS', color: '#fbbf24' },
  Evaluate: { level: 5, name: 'Evaluate', tier: 'HOTS', color: '#f87171' },
  Create: { level: 6, name: 'Create', tier: 'HOTS', color: '#c084fc' },
};

export default function BloomsTaxonomyDashboard({
  documents = [],
  activeDocId = null,
  baseDocId = null,
  targetDocId = null,
  onSelectDoc = null,
}) {
  const structuredDocs = useMemo(
    () => documents.filter((d) => d.success && d.structured_data),
    [documents]
  );
  const activeSyllabusDocs = structuredDocs.length > 0 ? structuredDocs : documents;

  const [viewMode, setViewMode] = useState(
    baseDocId && targetDocId && baseDocId !== targetDocId ? 'compare' : 'single'
  );
  const [selectedDocId, setSelectedDocId] = useState(
    activeDocId || activeSyllabusDocs[0]?.doc_id || ''
  );
  const [compBaseId, setCompBaseId] = useState(
    baseDocId || activeSyllabusDocs[0]?.doc_id || ''
  );
  const [compTargetId, setCompTargetId] = useState(
    targetDocId || activeSyllabusDocs[1]?.doc_id || ''
  );

  // Framework metadata
  const [framework, setFramework] = useState(null);

  // Single analysis state
  const [analysis, setAnalysis] = useState(null);
  const [isLoadingAnalysis, setIsLoadingAnalysis] = useState(false);
  const [analysisError, setAnalysisError] = useState(null);

  // Comparison state
  const [comparison, setComparison] = useState(null);
  const [isLoadingComparison, setIsLoadingComparison] = useState(false);
  const [comparisonError, setComparisonError] = useState(null);

  // Table filters
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedSubjectFilter, setSelectedSubjectFilter] = useState('ALL');
  const [selectedLevelFilter, setSelectedLevelFilter] = useState('ALL');
  const [selectedStatusFilter, setSelectedStatusFilter] = useState('ALL');
  const [expandedOutcomeId, setExpandedOutcomeId] = useState(null);

  // Faculty Review modal/editor state
  const [reviewModalOutcome, setReviewModalOutcome] = useState(null);
  const [reviewStatusInput, setReviewStatusInput] = useState('Verified');
  const [reviewNotesInput, setReviewNotesInput] = useState('');
  const [reviewLevelInput, setReviewLevelInput] = useState('');
  const [isUpdatingReview, setIsUpdatingReview] = useState(false);
  const [reviewUpdateMessage, setReviewUpdateMessage] = useState(null);

  // Load framework on mount
  useEffect(() => {
    async function loadFw() {
      try {
        const fw = await fetchBloomsFramework();
        setFramework(fw);
      } catch (err) {
        console.warn('Failed to load Blooms framework:', err);
      }
    }
    loadFw();
  }, []);

  // Sync selectedDocId when prop changes or documents become available
  useEffect(() => {
    if (activeDocId && activeDocId !== selectedDocId) {
      setSelectedDocId(activeDocId);
    } else if (!selectedDocId && activeSyllabusDocs.length > 0) {
      setSelectedDocId(activeSyllabusDocs[0].doc_id);
    }
  }, [activeDocId, activeSyllabusDocs, selectedDocId]);

  // Sync comparison base/target IDs
  useEffect(() => {
    if (baseDocId) setCompBaseId(baseDocId);
    else if (!compBaseId && activeSyllabusDocs[0]) setCompBaseId(activeSyllabusDocs[0].doc_id);

    if (targetDocId) setCompTargetId(targetDocId);
    else if (!compTargetId && activeSyllabusDocs[1]) setCompTargetId(activeSyllabusDocs[1].doc_id);
  }, [baseDocId, targetDocId, activeSyllabusDocs]);

  // Load single analysis when selectedDocId changes
  useEffect(() => {
    if (!selectedDocId || viewMode !== 'single') return;

    let isMounted = true;
    async function loadAnalysis() {
      setIsLoadingAnalysis(true);
      setAnalysisError(null);
      try {
        const res = await fetchBloomsAnalysis(selectedDocId);
        if (isMounted && res.success) {
          setAnalysis(res.analysis);
        }
      } catch (err) {
        try {
          const runRes = await analyzeBlooms(selectedDocId);
          if (isMounted && runRes.success) {
            setAnalysis(runRes.analysis);
          }
        } catch (runErr) {
          if (isMounted) {
            setAnalysisError(runErr.message || 'Failed to evaluate Bloom\'s taxonomy.');
          }
        }
      } finally {
        if (isMounted) setIsLoadingAnalysis(false);
      }
    }

    loadAnalysis();
    return () => {
      isMounted = false;
    };
  }, [selectedDocId, viewMode]);

  // Load comparison when comparison IDs change
  useEffect(() => {
    if (viewMode !== 'compare' || !compBaseId || !compTargetId || compBaseId === compTargetId) return;

    let isMounted = true;
    async function loadComp() {
      setIsLoadingComparison(true);
      setComparisonError(null);
      try {
        const res = await compareBlooms(compBaseId, compTargetId, '2024 Scheme', '2026 Scheme');
        if (isMounted && res.success) {
          setComparison(res.comparison);
        }
      } catch (err) {
        if (isMounted) {
          setComparisonError(err.message || 'Failed to execute comparative Bloom\'s evaluation.');
        }
      } finally {
        if (isMounted) setIsLoadingComparison(false);
      }
    }

    loadComp();
    return () => {
      isMounted = false;
    };
  }, [compBaseId, compTargetId, viewMode]);

  // Manual Trigger: Single Analysis
  const handleRunAnalysis = async () => {
    if (!selectedDocId) return;
    setIsLoadingAnalysis(true);
    setAnalysisError(null);
    try {
      const res = await analyzeBlooms(selectedDocId);
      if (res.success) setAnalysis(res.analysis);
    } catch (err) {
      setAnalysisError(err.message || 'Analysis failed.');
    } finally {
      setIsLoadingAnalysis(false);
    }
  };

  // Manual Trigger: Comparison
  const handleRunComparison = async () => {
    if (!compBaseId || !compTargetId || compBaseId === compTargetId) {
      setComparisonError('Please select two distinct syllabus versions for comparison.');
      return;
    }
    setIsLoadingComparison(true);
    setComparisonError(null);
    try {
      const res = await compareBlooms(compBaseId, compTargetId, '2024 Scheme', '2026 Scheme');
      if (res.success) setComparison(res.comparison);
    } catch (err) {
      setComparisonError(err.message || 'Comparison failed.');
    } finally {
      setIsLoadingComparison(false);
    }
  };

  // Open review modal
  const handleOpenReviewModal = (co) => {
    setReviewModalOutcome(co);
    setReviewStatusInput(co.review_status || 'Verified');
    setReviewNotesInput(co.review_notes || '');
    setReviewLevelInput(co.faculty_overridden_level || co.primary_level || 'Apply');
    setReviewUpdateMessage(null);
  };

  // Submit faculty review update
  const handleSaveReview = async () => {
    if (!reviewModalOutcome || !selectedDocId) return;
    setIsUpdatingReview(true);
    setReviewUpdateMessage(null);
    try {
      const outcomeId = reviewModalOutcome.outcome_id;
      const res = await updateBloomsReview(
        selectedDocId,
        outcomeId,
        reviewStatusInput,
        reviewNotesInput,
        reviewLevelInput !== reviewModalOutcome.primary_level ? reviewLevelInput : null,
        reviewModalOutcome.subject_code
      );
      if (res.success) {
        setAnalysis(res.analysis);
        setReviewUpdateMessage({ type: 'success', text: `Course Outcome ${outcomeId} successfully updated.` });
        setTimeout(() => {
          setReviewModalOutcome(null);
          setReviewUpdateMessage(null);
        }, 1200);
      }
    } catch (err) {
      setReviewUpdateMessage({ type: 'error', text: err.message || 'Failed to update review status.' });
    } finally {
      setIsUpdatingReview(false);
    }
  };

  // Filtered outcomes list
  const filteredOutcomes = useMemo(() => {
    if (!analysis?.evaluated_outcomes) return [];
    return analysis.evaluated_outcomes.filter((co) => {
      const matchesSearch =
        searchQuery === '' ||
        co.original_statement.toLowerCase().includes(searchQuery.toLowerCase()) ||
        co.outcome_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
        co.subject_code.toLowerCase().includes(searchQuery.toLowerCase()) ||
        co.primary_level.toLowerCase().includes(searchQuery.toLowerCase());

      const matchesSubj =
        selectedSubjectFilter === 'ALL' || co.subject_code === selectedSubjectFilter;

      const matchesLevel =
        selectedLevelFilter === 'ALL' || co.primary_level === selectedLevelFilter;

      const matchesStatus =
        selectedStatusFilter === 'ALL' || co.review_status === selectedStatusFilter;

      return matchesSearch && matchesSubj && matchesLevel && matchesStatus;
    });
  }, [analysis, searchQuery, selectedSubjectFilter, selectedLevelFilter, selectedStatusFilter]);

  // Distinct subjects in current analysis
  const distinctSubjects = useMemo(() => {
    if (!analysis?.evaluated_outcomes) return [];
    const map = new Map();
    analysis.evaluated_outcomes.forEach((co) => {
      if (!map.has(co.subject_code)) {
        map.set(co.subject_code, co.subject_title);
      }
    });
    return Array.from(map.entries()).map(([code, title]) => ({ code, title }));
  }, [analysis]);

  // Chart data for 6 Bloom's levels
  const levelChartData = useMemo(() => {
    if (!analysis?.distribution) return [];
    return Object.values(analysis.distribution).map((d) => ({
      name: d.name,
      level: `L${d.level}`,
      count: d.count,
      percentage: d.percentage,
      color: LEVEL_COLORS[d.name] || '#3b82f6',
      tier: d.tier,
    }));
  }, [analysis]);

  // Donut chart data for LOTS vs HOTS
  const tierChartData = useMemo(() => {
    if (!analysis) return [];
    return [
      { name: 'LOTS (L1-L2)', value: analysis.lots_count || 0, color: '#38bdf8' },
      { name: 'HOTS (L3-L6)', value: analysis.hots_count || 0, color: '#10b981' },
    ];
  }, [analysis]);

  return (
    <div className="pcra-dashboard-container" style={{ padding: '1.5rem', maxWidth: '1440px', margin: '0 auto' }}>
      {/* Header and View Mode Switcher */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{ backgroundColor: '#e0e7ff', color: '#4338ca', padding: '0.5rem', borderRadius: '0.5rem', display: 'flex' }}>
              <GraduationCap size={26} />
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: '1.5rem', fontWeight: 700, color: '#0f172a' }}>
                Bloom's Taxonomy Outcome Evaluation
              </h2>
              <p style={{ margin: 0, fontSize: '0.875rem', color: '#64748b' }}>
                Evidence-based cognitive classification, outcome quality appraisal, and curriculum version comparison
              </p>
            </div>
          </div>
        </div>

        {/* View Mode Toggle */}
        <div className="cri-view-toggle" style={{ display: 'flex', backgroundColor: '#f1f5f9', padding: '0.25rem', borderRadius: '0.5rem', border: '1px solid #e2e8f0' }}>
          <button
            className={`toggle-btn ${viewMode === 'single' ? 'active' : ''}`}
            onClick={() => setViewMode('single')}
            style={{
              padding: '0.5rem 1rem',
              borderRadius: '0.375rem',
              border: 'none',
              fontWeight: 600,
              fontSize: '0.875rem',
              cursor: 'pointer',
              backgroundColor: viewMode === 'single' ? '#ffffff' : 'transparent',
              color: viewMode === 'single' ? '#0f172a' : '#64748b',
              boxShadow: viewMode === 'single' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
              transition: 'all 0.2s',
            }}
          >
            Syllabus Evaluation
          </button>
          <button
            className={`toggle-btn ${viewMode === 'compare' ? 'active' : ''}`}
            onClick={() => setViewMode('compare')}
            style={{
              padding: '0.5rem 1rem',
              borderRadius: '0.375rem',
              border: 'none',
              fontWeight: 600,
              fontSize: '0.875rem',
              cursor: 'pointer',
              backgroundColor: viewMode === 'compare' ? '#ffffff' : 'transparent',
              color: viewMode === 'compare' ? '#0f172a' : '#64748b',
              boxShadow: viewMode === 'compare' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
              transition: 'all 0.2s',
            }}
          >
            Version Comparison (2024 vs 2026)
          </button>
        </div>
      </div>

      {/* Academic Integrity Notice */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.75rem',
          backgroundColor: '#eff6ff',
          border: '1px solid #bfdbfe',
          borderRadius: '0.5rem',
          padding: '0.75rem 1rem',
          marginBottom: '1.5rem',
          fontSize: '0.875rem',
          color: '#1e40af',
        }}
      >
        <ShieldCheck size={20} style={{ flexShrink: 0, marginTop: '2px', color: '#2563eb' }} />
        <div>
          <strong>AI-Assisted Educational Recommendation Notice:</strong> Bloom's Taxonomy cognitive level classifications and quality observations are pedagogical recommendations generated by CurricuLens. They are intended to support institutional Outcome-Based Education (OBE) self-study reports and Board of Studies deliberations, not to replace official faculty committee evaluations or statutory accreditation audits.
        </div>
      </div>

      {/* Control Bar: Document Selectors */}
      <div
        style={{
          backgroundColor: '#ffffff',
          borderRadius: '0.75rem',
          border: '1px solid #e2e8f0',
          padding: '1rem',
          marginBottom: '1.5rem',
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          boxShadow: '0 1px 2px rgba(0,0,0,0.05)',
        }}
      >
        {viewMode === 'single' ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap', flex: 1 }}>
            <label style={{ fontSize: '0.875rem', fontWeight: 600, color: '#334155' }}>Select Syllabus:</label>
            <select
              value={selectedDocId}
              onChange={(e) => {
                setSelectedDocId(e.target.value);
                if (onSelectDoc) onSelectDoc(e.target.value);
              }}
              style={{
                padding: '0.5rem 0.75rem',
                borderRadius: '0.375rem',
                border: '1px solid #cbd5e1',
                fontSize: '0.875rem',
                minWidth: '280px',
                backgroundColor: '#f8fafc',
              }}
            >
              {activeSyllabusDocs.map((d) => (
                <option key={d.doc_id} value={d.doc_id}>
                  {d.filename || d.doc_id}
                </option>
              ))}
            </select>

            <button
              onClick={handleRunAnalysis}
              disabled={isLoadingAnalysis}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.5rem 1rem',
                backgroundColor: '#2563eb',
                color: '#ffffff',
                border: 'none',
                borderRadius: '0.375rem',
                fontSize: '0.875rem',
                fontWeight: 600,
                cursor: isLoadingAnalysis ? 'not-allowed' : 'pointer',
              }}
            >
              <RefreshCw size={15} className={isLoadingAnalysis ? 'animate-spin' : ''} />
              {isLoadingAnalysis ? 'Evaluating Outcomes...' : 'Re-Evaluate Syllabus'}
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap', flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.875rem', fontWeight: 600, color: '#64748b' }}>Baseline:</span>
              <select
                value={compBaseId}
                onChange={(e) => setCompBaseId(e.target.value)}
                style={{ padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              >
                {documents.map((d) => (
                  <option key={d.doc_id} value={d.doc_id}>
                    {d.filename || d.doc_id}
                  </option>
                ))}
              </select>
            </div>

            <ArrowRight size={18} style={{ color: '#94a3b8' }} />

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.875rem', fontWeight: 600, color: '#64748b' }}>Target:</span>
              <select
                value={compTargetId}
                onChange={(e) => setCompTargetId(e.target.value)}
                style={{ padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              >
                {documents.map((d) => (
                  <option key={d.doc_id} value={d.doc_id}>
                    {d.filename || d.doc_id}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={handleRunComparison}
              disabled={isLoadingComparison}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.5rem 1rem',
                backgroundColor: '#4f46e5',
                color: '#ffffff',
                border: 'none',
                borderRadius: '0.375rem',
                fontSize: '0.875rem',
                fontWeight: 600,
                cursor: isLoadingComparison ? 'not-allowed' : 'pointer',
              }}
            >
              <RefreshCw size={15} className={isLoadingComparison ? 'animate-spin' : ''} />
              {isLoadingComparison ? 'Comparing Versions...' : 'Compare Syllabi'}
            </button>
          </div>
        )}
      </div>

      {/* Global Error Banner */}
      {(analysisError || comparisonError) && (
        <div style={{ backgroundColor: '#fef2f2', border: '1px solid #fecaca', borderRadius: '0.5rem', padding: '0.75rem 1rem', marginBottom: '1.5rem', color: '#b91c1c', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertTriangle size={18} />
          <span>{analysisError || comparisonError}</span>
        </div>
      )}

      {/* ==================================================================== */}
      {/* SINGLE SYLLABUS VIEW */}
      {/* ==================================================================== */}
      {/* Loading State for Single View */}
      {viewMode === 'single' && isLoadingAnalysis && !analysis && (
        <div style={{ textAlign: 'center', padding: '4rem 2rem', backgroundColor: '#ffffff', borderRadius: '0.75rem', border: '1px solid #e2e8f0', marginBottom: '1.5rem' }}>
          <RefreshCw size={32} className="animate-spin" style={{ color: '#4f46e5', margin: '0 auto 1rem', display: 'block' }} />
          <h3 style={{ fontSize: '1.125rem', fontWeight: 600, color: '#1e293b', margin: '0 0 0.5rem' }}>
            Evaluating Course Outcomes...
          </h3>
          <p style={{ fontSize: '0.875rem', color: '#64748b', margin: 0 }}>
            Classifying action verbs and contextual cognitive complexity across Bloom's levels.
          </p>
        </div>
      )}

      {/* Empty State for Single View if no analysis available and not loading */}
      {viewMode === 'single' && !analysis && !isLoadingAnalysis && (
        <div style={{ textAlign: 'center', padding: '3rem 2rem', backgroundColor: '#ffffff', borderRadius: '0.75rem', border: '1px solid #e2e8f0', marginBottom: '1.5rem' }}>
          <GraduationCap size={40} style={{ color: '#94a3b8', margin: '0 auto 1rem', display: 'block' }} />
          <h3 style={{ fontSize: '1.125rem', fontWeight: 600, color: '#1e293b', margin: '0 0 0.5rem' }}>
            No Evaluation Data Available
          </h3>
          <p style={{ fontSize: '0.875rem', color: '#64748b', marginBottom: '1rem' }}>
            Select a structured syllabus document above to evaluate Course Outcomes against Revised Bloom's Taxonomy.
          </p>
          <button
            onClick={handleRunAnalysis}
            disabled={!selectedDocId}
            style={{
              padding: '0.5rem 1.25rem',
              borderRadius: '0.375rem',
              backgroundColor: '#4f46e5',
              color: '#ffffff',
              border: 'none',
              fontWeight: 600,
              fontSize: '0.875rem',
              cursor: selectedDocId ? 'pointer' : 'not-allowed',
            }}
          >
            Run Bloom's Evaluation
          </button>
        </div>
      )}

      {viewMode === 'single' && analysis && (
        <div>
          {/* Top KPI Cards Row */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
            {/* Card 1: Total COs */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Total Outcomes</span>
                <Target size={18} style={{ color: '#3b82f6' }} />
              </div>
              <div style={{ fontSize: '2rem', fontWeight: 800, color: '#0f172a', marginTop: '0.5rem' }}>
                {analysis.total_outcomes}
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                Across {analysis.total_subjects} academic subjects
              </div>
            </div>

            {/* Card 2: HOTS Proportion */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>HOTS Ratio (L3–L6)</span>
                <TrendingUp size={18} style={{ color: '#10b981' }} />
              </div>
              <div style={{ fontSize: '2rem', fontWeight: 800, color: '#10b981', marginTop: '0.5rem' }}>
                {analysis.hots_percentage}%
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                {analysis.hots_count} HOTS vs {analysis.lots_count} LOTS ({analysis.lots_percentage}%)
              </div>
            </div>

            {/* Card 3: Average Cognitive Level */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Avg Cognitive Level</span>
                <Layers size={18} style={{ color: '#8b5cf6' }} />
              </div>
              <div style={{ fontSize: '2rem', fontWeight: 800, color: '#8b5cf6', marginTop: '0.5rem' }}>
                L{analysis.average_cognitive_level}
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                Scale 1.0 (Remember) to 6.0 (Create)
              </div>
            </div>

            {/* Card 4: Average Quality Score */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Outcome Quality</span>
                <Award size={18} style={{ color: '#f59e0b' }} />
              </div>
              <div style={{ fontSize: '2rem', fontWeight: 800, color: '#f59e0b', marginTop: '0.5rem' }}>
                {analysis.average_quality_score}/100
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                Clarity, measurability & specificity
              </div>
            </div>

            {/* Card 5: Review Status */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Review Status</span>
                <CheckCircle2 size={18} style={{ color: '#0ea5e9' }} />
              </div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#0f172a', marginTop: '0.5rem' }}>
                {analysis.review_summary?.Verified || 0} Verified
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#d97706', marginTop: '0.25rem', fontWeight: 600 }}>
                {analysis.review_summary?.['Needs Faculty Review'] || 0} Needs Faculty Review
              </div>
            </div>
          </div>

          {/* Heuristic Profile Banner */}
          {analysis.cognitive_profile_heuristics && (
            <div style={{ backgroundColor: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1rem 1.25rem', marginBottom: '1.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                <Sparkles size={18} style={{ color: '#4f46e5' }} />
                <span style={{ fontSize: '0.875rem', fontWeight: 700, color: '#1e293b' }}>
                  Curriculum Cognitive Profile: {analysis.cognitive_profile_heuristics.profile_name}
                </span>
                <span style={{ fontSize: '0.75rem', backgroundColor: '#e2e8f0', color: '#475569', padding: '0.125rem 0.5rem', borderRadius: '1rem' }}>
                  {analysis.cognitive_profile_heuristics.heuristic_type}
                </span>
              </div>
              <ul style={{ margin: 0, paddingLeft: '1.25rem', fontSize: '0.875rem', color: '#475569' }}>
                {analysis.cognitive_profile_heuristics.observations?.map((obs, idx) => (
                  <li key={idx} style={{ marginBottom: '0.25rem' }}>{obs}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Charts Row */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '1.5rem', marginBottom: '1.5rem' }}>
            {/* Chart 1: 6-Level Bloom's Distribution */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a', marginBottom: '1rem' }}>
                Distribution Across Revised Bloom's Cognitive Levels
              </h3>
              <div style={{ height: '280px' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={levelChartData} margin={{ top: 10, right: 20, left: -10, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748b' }} interval={0} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} />
                    <Tooltip
                      formatter={(val, name, item) => [
                        `${val} outcomes (${item.payload.percentage}%)`,
                        `${item.payload.tier} Tier`,
                      ]}
                      contentStyle={{ backgroundColor: '#ffffff', borderRadius: '0.5rem', border: '1px solid #cbd5e1' }}
                    />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {levelChartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              {/* Level Legend Pills */}
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center', marginTop: '0.5rem' }}>
                {levelChartData.map((item) => (
                  <div key={item.name} style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', fontSize: '0.75rem', color: '#475569' }}>
                    <span style={{ width: '10px', height: '10px', borderRadius: '2px', backgroundColor: item.color }} />
                    <span>{item.name}: <strong>{item.count}</strong> ({item.percentage}%)</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Chart 2: LOTS vs HOTS Cognitive Tier Balance */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a', marginBottom: '1rem' }}>
                Cognitive Complexity Tier Balance (LOTS vs HOTS)
              </h3>
              <div style={{ height: '280px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={tierChartData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={65}
                      outerRadius={95}
                      paddingAngle={3}
                      label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(1)}%`}
                    >
                      {tierChartData.map((entry, index) => (
                        <Cell key={`tier-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(val) => [`${val} Course Outcomes`, 'Count']}
                      contentStyle={{ backgroundColor: '#ffffff', borderRadius: '0.5rem', border: '1px solid #cbd5e1' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div style={{ textAlign: 'center', fontSize: '0.8125rem', color: '#64748b' }}>
                LOTS: Remember (L1) & Understand (L2) • HOTS: Apply (L3), Analyze (L4), Evaluate (L5), Create (L6)
              </div>
            </div>
          </div>

          {/* Subject-Wise Cognitive Summary Table */}
          <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', marginBottom: '1.5rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
            <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a', marginBottom: '1rem' }}>
              Subject-Wise Cognitive Level Distribution
            </h3>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
                <thead>
                  <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0', textAlign: 'left', color: '#475569' }}>
                    <th style={{ padding: '0.75rem 1rem' }}>Subject Code & Title</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>Total COs</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L1 Rem</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L2 Und</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L3 App</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L4 Ana</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L5 Eva</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>L6 Cre</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>LOTS</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>HOTS</th>
                    <th style={{ padding: '0.75rem', textAlign: 'center' }}>Avg Lvl</th>
                    <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>Conf / Review</th>
                  </tr>
                </thead>
                <tbody>
                  {analysis.subject_summaries?.map((s) => {
                    const lotsPct = s.lots_percentage ?? (s.total_outcomes ? ((s.lots_count / s.total_outcomes) * 100).toFixed(1) : '0.0');
                    return (
                    <tr key={s.subject_code} style={{ borderBottom: '1px solid #f1f5f9' }}>
                      <td style={{ padding: '0.75rem 1rem' }}>
                        <span style={{ fontWeight: 700, color: '#0f172a' }}>{s.subject_code}</span>
                        <div style={{ color: '#64748b', fontSize: '0.8125rem' }}>{s.subject_title}</div>
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', fontWeight: 600 }}>{s.total_outcomes}</td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Remember ? '#0f172a' : '#cbd5e1' }}>
                        {s.level_distribution?.Remember || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Understand ? '#0284c7' : '#cbd5e1', fontWeight: s.level_distribution?.Understand ? 600 : 400 }}>
                        {s.level_distribution?.Understand || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Apply ? '#059669' : '#cbd5e1', fontWeight: s.level_distribution?.Apply ? 600 : 400 }}>
                        {s.level_distribution?.Apply || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Analyze ? '#d97706' : '#cbd5e1', fontWeight: s.level_distribution?.Analyze ? 600 : 400 }}>
                        {s.level_distribution?.Analyze || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Evaluate ? '#dc2626' : '#cbd5e1', fontWeight: s.level_distribution?.Evaluate ? 600 : 400 }}>
                        {s.level_distribution?.Evaluate || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: s.level_distribution?.Create ? '#7c3aed' : '#cbd5e1', fontWeight: s.level_distribution?.Create ? 600 : 400 }}>
                        {s.level_distribution?.Create || 0}
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', color: '#b45309', fontWeight: 600 }}>
                        {s.lots_count || 0} ({lotsPct}%)
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center' }}>
                        <span
                          style={{
                            fontWeight: 700,
                            padding: '0.25rem 0.5rem',
                            borderRadius: '0.375rem',
                            fontSize: '0.8125rem',
                            backgroundColor: s.hots_percentage >= 70 ? '#ecfdf5' : s.hots_percentage >= 50 ? '#eff6ff' : '#fffbeb',
                            color: s.hots_percentage >= 70 ? '#059669' : s.hots_percentage >= 50 ? '#2563eb' : '#d97706',
                          }}
                        >
                          {s.hots_count || 0} ({s.hots_percentage}%)
                        </span>
                      </td>
                      <td style={{ padding: '0.75rem', textAlign: 'center', fontWeight: 600, color: '#334155' }}>
                        {s.average_cognitive_level ? `L${s.average_cognitive_level}` : '—'}
                      </td>
                      <td style={{ padding: '0.75rem 1rem', textAlign: 'right', fontSize: '0.8125rem', color: '#475569' }}>
                        <div>{s.average_confidence ? `${Math.round(s.average_confidence * 100)}% conf` : '—'}</div>
                        <div style={{ color: (s.needs_review_count || 0) > 0 ? '#d97706' : '#059669', fontWeight: 600 }}>
                          {(s.needs_review_count || 0) > 0 ? `${s.needs_review_count} Review` : 'All Verified'}
                        </div>
                      </td>
                    </tr>
                    );
                  })}
                </tbody>
                <tfoot>
                  <tr style={{ backgroundColor: '#f8fafc', borderTop: '2px solid #cbd5e1', fontWeight: 700, color: '#0f172a' }}>
                    <td style={{ padding: '0.75rem 1rem' }}>Total Reconciled Syllabus ({analysis.total_subjects} Subjects)</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.total_outcomes}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Remember?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Understand?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Apply?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Analyze?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Evaluate?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>{analysis.distribution?.Create?.count || 0}</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center', color: '#b45309' }}>{analysis.lots_count} ({analysis.lots_percentage}%)</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center', color: '#059669' }}>{analysis.hots_count} ({analysis.hots_percentage}%)</td>
                    <td style={{ padding: '0.75rem', textAlign: 'center' }}>L{analysis.average_cognitive_level}</td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>{analysis.review_summary?.['Needs Faculty Review'] || 0} Review</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>

          {/* Detailed Course Outcomes Classification Table */}
          <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '1rem' }}>
              <div>
                <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a' }}>
                  Course Outcomes Evaluation Register
                </h3>
                <p style={{ margin: 0, fontSize: '0.8125rem', color: '#64748b' }}>
                  Showing {filteredOutcomes.length} of {analysis.total_outcomes} Course Outcomes with evidence-based classifications
                </p>
              </div>

              {/* Filters */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                {/* Search */}
                <div style={{ position: 'relative', minWidth: '180px' }}>
                  <Search size={14} style={{ position: 'absolute', left: '0.625rem', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
                  <input
                    type="text"
                    placeholder="Search outcome..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    style={{
                      padding: '0.375rem 0.625rem 0.375rem 1.875rem',
                      borderRadius: '0.375rem',
                      border: '1px solid #cbd5e1',
                      fontSize: '0.8125rem',
                      width: '100%',
                    }}
                  />
                </div>

                {/* Subject Filter */}
                <select
                  value={selectedSubjectFilter}
                  onChange={(e) => setSelectedSubjectFilter(e.target.value)}
                  style={{ padding: '0.375rem 0.625rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
                >
                  <option value="ALL">All Subjects</option>
                  {distinctSubjects.map((s) => (
                    <option key={s.code} value={s.code}>{s.code} - {s.title.substring(0, 24)}...</option>
                  ))}
                </select>

                {/* Level Filter */}
                <select
                  value={selectedLevelFilter}
                  onChange={(e) => setSelectedLevelFilter(e.target.value)}
                  style={{ padding: '0.375rem 0.625rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
                >
                  <option value="ALL">All Levels</option>
                  {Object.keys(BLOOMS_LEVELS).map((lvl) => (
                    <option key={lvl} value={lvl}>{lvl}</option>
                  ))}
                </select>

                {/* Review Status Filter */}
                <select
                  value={selectedStatusFilter}
                  onChange={(e) => setSelectedStatusFilter(e.target.value)}
                  style={{ padding: '0.375rem 0.625rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
                >
                  <option value="ALL">All Statuses</option>
                  <option value="Verified">Verified</option>
                  <option value="Needs Faculty Review">Needs Faculty Review</option>
                  <option value="Under Review">Under Review</option>
                  <option value="Disputed">Disputed</option>
                </select>
              </div>
            </div>

            {/* Register Table */}
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
                <thead>
                  <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0', textAlign: 'left', color: '#475569' }}>
                    <th style={{ padding: '0.75rem 1rem', width: '100px' }}>Subject</th>
                    <th style={{ padding: '0.75rem 0.5rem', width: '60px' }}>CO</th>
                    <th style={{ padding: '0.75rem 1rem' }}>Original Course Outcome Statement</th>
                    <th style={{ padding: '0.75rem', width: '120px', textAlign: 'center' }}>Bloom's Level</th>
                    <th style={{ padding: '0.75rem', width: '90px', textAlign: 'center' }}>Confidence</th>
                    <th style={{ padding: '0.75rem', width: '100px', textAlign: 'center' }}>Quality</th>
                    <th style={{ padding: '0.75rem', width: '140px', textAlign: 'center' }}>Status</th>
                    <th style={{ padding: '0.75rem 1rem', width: '100px', textAlign: 'right' }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredOutcomes.map((co) => {
                    const isExpanded = expandedOutcomeId === `${co.subject_code}_${co.outcome_id}`;
                    const levelColor = LEVEL_COLORS[co.primary_level] || '#3b82f6';
                    const qualityColor = QUALITY_BAND_COLORS[co.quality_evaluation?.quality_band] || '#3b82f6';

                    return (
                      <React.Fragment key={`${co.subject_code}_${co.outcome_id}`}>
                        <tr
                          style={{
                            borderBottom: '1px solid #f1f5f9',
                            backgroundColor: isExpanded ? '#f8fafc' : 'transparent',
                            transition: 'background-color 0.15s',
                          }}
                        >
                          <td style={{ padding: '0.75rem 1rem' }}>
                            <div style={{ fontWeight: 700, color: '#0f172a' }}>{co.subject_code}</div>
                            {co.source_page && (
                              <div style={{ fontSize: '0.75rem', color: '#64748b' }}>p. {co.source_page}</div>
                            )}
                          </td>
                          <td style={{ padding: '0.75rem 0.5rem', fontWeight: 600, color: '#334155' }}>
                            {co.outcome_id}
                          </td>
                          <td style={{ padding: '0.75rem 1rem', color: '#1e293b', lineHeight: 1.4 }}>
                            {co.original_statement}
                            {co.action_verb && (
                              <span style={{ marginLeft: '0.5rem', fontSize: '0.75rem', color: '#64748b', fontStyle: 'italic' }}>
                                (Verb: "{co.action_verb}")
                              </span>
                            )}
                          </td>
                          <td style={{ padding: '0.75rem', textAlign: 'center' }}>
                            <span
                              style={{
                                display: 'inline-block',
                                padding: '0.25rem 0.625rem',
                                borderRadius: '1rem',
                                fontSize: '0.75rem',
                                fontWeight: 700,
                                backgroundColor: `${levelColor}15`,
                                color: levelColor,
                                border: `1px solid ${levelColor}40`,
                              }}
                            >
                              L{co.level_number} • {co.primary_level}
                            </span>
                            {co.source_blooms_level && (
                              <div style={{ marginTop: '0.25rem', fontSize: '0.7rem', fontWeight: 600, color: co.source_vs_generated_status === 'Match' ? '#059669' : '#d97706' }}>
                                Src: {co.source_blooms_level} ({co.source_vs_generated_status})
                              </div>
                            )}
                          </td>
                          <td style={{ padding: '0.75rem', textAlign: 'center' }}>
                            <span
                              style={{
                                fontSize: '0.8125rem',
                                fontWeight: 600,
                                color: co.confidence_score >= 0.75 ? '#059669' : co.confidence_score >= 0.60 ? '#d97706' : '#dc2626',
                              }}
                            >
                              {(co.confidence_score * 100).toFixed(0)}%
                            </span>
                          </td>
                          <td style={{ padding: '0.75rem', textAlign: 'center' }}>
                            <span
                              style={{
                                display: 'inline-block',
                                padding: '0.2rem 0.5rem',
                                borderRadius: '0.25rem',
                                fontSize: '0.75rem',
                                fontWeight: 600,
                                backgroundColor: `${qualityColor}15`,
                                color: qualityColor,
                              }}
                            >
                              {co.quality_evaluation?.quality_band || 'Proficient'}
                            </span>
                          </td>
                          <td style={{ padding: '0.75rem', textAlign: 'center' }}>
                            <span
                              style={{
                                display: 'inline-block',
                                padding: '0.25rem 0.5rem',
                                borderRadius: '0.375rem',
                                fontSize: '0.75rem',
                                fontWeight: 600,
                                backgroundColor:
                                  co.review_status === 'Verified' ? '#ecfdf5' : co.review_status === 'Disputed' ? '#fef2f2' : '#fffbeb',
                                color:
                                  co.review_status === 'Verified' ? '#059669' : co.review_status === 'Disputed' ? '#dc2626' : '#d97706',
                              }}
                            >
                              {co.review_status}
                            </span>
                          </td>
                          <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '0.375rem' }}>
                              <button
                                onClick={() => handleOpenReviewModal(co)}
                                title="Faculty Review Action"
                                style={{
                                  padding: '0.25rem 0.5rem',
                                  borderRadius: '0.25rem',
                                  border: '1px solid #cbd5e1',
                                  backgroundColor: '#ffffff',
                                  cursor: 'pointer',
                                  color: '#3b82f6',
                                  fontSize: '0.75rem',
                                  display: 'flex',
                                  alignItems: 'center',
                                  gap: '0.25rem',
                                }}
                              >
                                <Edit3 size={12} />
                                Review
                              </button>
                              <button
                                onClick={() =>
                                  setExpandedOutcomeId(isExpanded ? null : `${co.subject_code}_${co.outcome_id}`)
                                }
                                style={{
                                  padding: '0.25rem 0.375rem',
                                  borderRadius: '0.25rem',
                                  border: '1px solid #cbd5e1',
                                  backgroundColor: '#ffffff',
                                  cursor: 'pointer',
                                  color: '#64748b',
                                }}
                              >
                                {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                              </button>
                            </div>
                          </td>
                        </tr>

                        {/* Expanded Drawer for In-Depth Evidence & Suggestions */}
                        {isExpanded && (
                          <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0' }}>
                            <td colSpan={8} style={{ padding: '1rem 1.5rem' }}>
                              <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '1.5rem' }}>
                                {/* Left: Classification Rationale */}
                                <div>
                                  <div style={{ fontSize: '0.8125rem', fontWeight: 700, color: '#334155', marginBottom: '0.375rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
                                    <Info size={14} style={{ color: '#2563eb' }} />
                                    Classification Rationale:
                                  </div>
                                  <div style={{ fontSize: '0.875rem', color: '#475569', lineHeight: 1.5, backgroundColor: '#ffffff', padding: '0.75rem', borderRadius: '0.375rem', border: '1px solid #e2e8f0' }}>
                                    {co.classification_rationale}
                                    {co.secondary_level && (
                                      <div style={{ marginTop: '0.375rem', fontSize: '0.8125rem', color: '#8b5cf6' }}>
                                        <strong>Secondary Candidate Level:</strong> {co.secondary_level} (Runner-up)
                                      </div>
                                    )}
                                    {co.review_notes && (
                                      <div style={{ marginTop: '0.5rem', fontSize: '0.8125rem', color: '#047857', borderTop: '1px dashed #cbd5e1', paddingTop: '0.375rem' }}>
                                        <strong>Faculty Review Notes:</strong> {co.review_notes}
                                      </div>
                                    )}
                                  </div>
                                </div>

                                {/* Right: Quality Observations & Pedagogical Improvement Suggestions */}
                                <div>
                                  <div style={{ fontSize: '0.8125rem', fontWeight: 700, color: '#334155', marginBottom: '0.375rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
                                    <Sparkles size={14} style={{ color: '#f59e0b' }} />
                                    Quality Appraisal & Improvement Suggestions:
                                  </div>
                                  <div style={{ fontSize: '0.8125rem', color: '#475569', backgroundColor: '#ffffff', padding: '0.75rem', borderRadius: '0.375rem', border: '1px solid #e2e8f0' }}>
                                    <div style={{ display: 'flex', gap: '1rem', marginBottom: '0.5rem', fontSize: '0.75rem' }}>
                                      <span>Actionable: <strong>{co.quality_evaluation?.is_action_oriented ? 'Yes' : 'No'}</strong></span>
                                      <span>Measurable: <strong>{co.quality_evaluation?.is_measurable ? 'Yes' : 'No'}</strong></span>
                                      <span>Clarity: <strong>{co.quality_evaluation?.clarity_score}/100</strong></span>
                                      <span>Specificity: <strong>{co.quality_evaluation?.specificity_score}/100</strong></span>
                                    </div>
                                    {co.quality_evaluation?.observations?.map((obs, idx) => (
                                      <div key={idx} style={{ color: '#475569', marginBottom: '0.25rem' }}>
                                        • {obs}
                                      </div>
                                    ))}
                                    {co.quality_evaluation?.improvement_suggestions?.map((sug, idx) => (
                                      <div key={idx} style={{ color: '#2563eb', fontWeight: 600, marginTop: '0.25rem' }}>
                                        💡 Suggestion: {sug}
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* VERSION COMPARISON VIEW (2024 vs 2026 Schemes) */}
      {/* ==================================================================== */}
      {viewMode === 'compare' && comparison && (
        <div>
          {/* Comparative Top KPI Cards Row */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
            {/* Card 1: Total COs Expansion */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Outcomes Expansion</span>
                <Target size={18} style={{ color: '#3b82f6' }} />
              </div>
              <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#0f172a', marginTop: '0.5rem' }}>
                {comparison.baseline_total_outcomes} → {comparison.target_total_outcomes}
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#059669', marginTop: '0.25rem', fontWeight: 600 }}>
                +{comparison.target_total_outcomes - comparison.baseline_total_outcomes} Course Outcomes (+{(((comparison.target_total_outcomes - comparison.baseline_total_outcomes)/comparison.baseline_total_outcomes)*100).toFixed(0)}%)
              </div>
            </div>

            {/* Card 2: HOTS Ratio Shift */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>HOTS Ratio Shift</span>
                <TrendingUp size={18} style={{ color: '#10b981' }} />
              </div>
              <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#10b981', marginTop: '0.5rem' }}>
                +{comparison.hots_shift_percentage}% pts
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                {comparison.baseline_hots_percentage}% (2024) → {comparison.target_hots_percentage}% (2026)
              </div>
            </div>

            {/* Card 3: Avg Cognitive Level Shift */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Avg Complexity Shift</span>
                <Layers size={18} style={{ color: '#8b5cf6' }} />
              </div>
              <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#8b5cf6', marginTop: '0.5rem' }}>
                +{comparison.avg_level_shift} Levels
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                L{comparison.baseline_avg_cognitive_level} → L{comparison.target_avg_cognitive_level}
              </div>
            </div>

            {/* Card 4: Quality Shift */}
            <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#64748b', fontSize: '0.875rem', fontWeight: 600 }}>
                <span>Avg Quality Score</span>
                <Award size={18} style={{ color: '#f59e0b' }} />
              </div>
              <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#f59e0b', marginTop: '0.5rem' }}>
                {comparison.target_avg_quality}/100
              </div>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem' }}>
                Delta: {comparison.quality_shift > 0 ? `+${comparison.quality_shift}` : comparison.quality_shift} pts vs Baseline
              </div>
            </div>
          </div>

          {/* Narrative Summary Box */}
          <div style={{ backgroundColor: '#eff6ff', border: '1px solid #bfdbfe', borderRadius: '0.75rem', padding: '1rem 1.25rem', marginBottom: '1.5rem', color: '#1e40af' }}>
            <div style={{ fontWeight: 700, marginBottom: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Sparkles size={16} />
              Curriculum Evolution Narrative:
            </div>
            <div style={{ fontSize: '0.875rem', lineHeight: 1.5 }}>
              {comparison.trend_summary}
            </div>
          </div>

          {/* Level by Level Comparison Chart */}
          <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', marginBottom: '1.5rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
            <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a', marginBottom: '1rem' }}>
              Cognitive Level Shift Comparison (2024 Baseline vs 2026 Target Scheme)
            </h3>
            <div style={{ height: '320px' }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparison.level_comparisons} margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="level_name" tick={{ fontSize: 12, fill: '#64748b' }} />
                  <YAxis unit="%" tick={{ fontSize: 12, fill: '#64748b' }} />
                  <Tooltip
                    formatter={(val, name, item) => [
                      `${val}% (${name === 'baseline_pct' ? item.payload.baseline_count : item.payload.target_count} outcomes)`,
                      name === 'baseline_pct' ? '2024 Scheme' : '2026 Scheme',
                    ]}
                    contentStyle={{ backgroundColor: '#ffffff', borderRadius: '0.5rem', border: '1px solid #cbd5e1' }}
                  />
                  <Legend
                    formatter={(val) => (val === 'baseline_pct' ? '2024 Baseline (% Outcomes)' : '2026 Target (% Outcomes)')}
                  />
                  <Bar dataKey="baseline_pct" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="target_pct" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Aligned Subjects Deep-Dive (Stage 5 Canonical Subject Alignment) */}
          <div style={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '0.75rem', padding: '1.25rem', marginBottom: '1.5rem', boxShadow: '0 1px 2px rgba(0,0,0,0.05)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
              <BookOpen size={18} style={{ color: '#2563eb' }} />
              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#0f172a' }}>
                Aligned Subjects Cognitive Evolution
              </h3>
            </div>
            <p style={{ margin: 0, fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Traces Course Outcome transformations exclusively across validated matching subjects, preserving curricular integrity.
            </p>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '1rem' }}>
              {comparison.aligned_subjects_comparison?.map((al) => (
                <div key={al.canonical_subject} style={{ border: '1px solid #e2e8f0', borderRadius: '0.5rem', padding: '1rem', backgroundColor: '#f8fafc' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                    <div>
                      <div style={{ fontWeight: 700, color: '#0f172a', fontSize: '0.9375rem' }}>
                        {al.canonical_subject}
                      </div>
                      <div style={{ fontSize: '0.8125rem', color: '#64748b' }}>
                        {al.baseline_subject_code} → {al.target_subject_code}
                      </div>
                    </div>
                    <span
                      style={{
                        padding: '0.25rem 0.5rem',
                        borderRadius: '0.375rem',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        backgroundColor: al.hots_delta_pct >= 0 ? '#ecfdf5' : '#fef2f2',
                        color: al.hots_delta_pct >= 0 ? '#059669' : '#dc2626',
                      }}
                    >
                      HOTS {al.hots_delta_pct >= 0 ? `+${al.hots_delta_pct}%` : `${al.hots_delta_pct}%`}
                    </span>
                  </div>

                  <div style={{ display: 'flex', gap: '1.5rem', fontSize: '0.8125rem', color: '#475569', marginBottom: '0.5rem' }}>
                    <div>2024: <strong>{al.baseline_outcomes_count} COs</strong> ({al.baseline_hots_pct}% HOTS)</div>
                    <ArrowRight size={14} style={{ color: '#94a3b8', alignSelf: 'center' }} />
                    <div>2026: <strong>{al.target_outcomes_count} COs</strong> ({al.target_hots_pct}% HOTS)</div>
                  </div>

                  <div style={{ fontSize: '0.8125rem', color: '#334155', fontStyle: 'italic', backgroundColor: '#ffffff', padding: '0.5rem 0.75rem', borderRadius: '0.25rem', border: '1px solid #e2e8f0' }}>
                    {al.evolution_summary}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* FACULTY REVIEW MODAL */}
      {/* ==================================================================== */}
      {reviewModalOutcome && (
        <div
          style={{
            position: 'fixed',
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.6)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 9999,
            padding: '1rem',
          }}
        >
          <div
            style={{
              backgroundColor: '#ffffff',
              borderRadius: '0.75rem',
              maxWidth: '600px',
              width: '100%',
              padding: '1.5rem',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Edit3 size={18} style={{ color: '#2563eb' }} />
                <h3 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 700, color: '#0f172a' }}>
                  Faculty Review Action: {reviewModalOutcome.subject_code} {reviewModalOutcome.outcome_id}
                </h3>
              </div>
              <button
                onClick={() => setReviewModalOutcome(null)}
                style={{ border: 'none', background: 'transparent', fontSize: '1.25rem', cursor: 'pointer', color: '#64748b' }}
              >
                ✕
              </button>
            </div>

            <div style={{ fontSize: '0.875rem', color: '#475569', marginBottom: '1rem', backgroundColor: '#f8fafc', padding: '0.75rem', borderRadius: '0.375rem', border: '1px solid #e2e8f0' }}>
              <strong>Original Statement:</strong> {reviewModalOutcome.original_statement}
            </div>

            {/* Level Override Option */}
            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.25rem' }}>
                Assigned Bloom's Level (AI Recommendation: {reviewModalOutcome.primary_level})
              </label>
              <select
                value={reviewLevelInput}
                onChange={(e) => setReviewLevelInput(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              >
                {Object.keys(BLOOMS_LEVELS).map((lvl) => (
                  <option key={lvl} value={lvl}>
                    L{BLOOMS_LEVELS[lvl].level} • {lvl} ({BLOOMS_LEVELS[lvl].tier})
                  </option>
                ))}
              </select>
            </div>

            {/* Review Status */}
            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.25rem' }}>
                Faculty Review Decision
              </label>
              <select
                value={reviewStatusInput}
                onChange={(e) => setReviewStatusInput(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              >
                <option value="Verified">Verified (Confirmed by Departmental Committee)</option>
                <option value="Needs Faculty Review">Needs Faculty Review (Pending Academic Meeting)</option>
                <option value="Under Review">Under Review (Under Active Evaluation)</option>
                <option value="Disputed">Disputed (Marked for Revision by Syllabus Author)</option>
              </select>
            </div>

            {/* Review Notes */}
            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.25rem' }}>
                Review Notes / Justification
              </label>
              <textarea
                rows={3}
                placeholder="Enter justification or recommendations for course outcome revision..."
                value={reviewNotesInput}
                onChange={(e) => setReviewNotesInput(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              />
            </div>

            {/* Message Banner */}
            {reviewUpdateMessage && (
              <div
                style={{
                  padding: '0.5rem 0.75rem',
                  borderRadius: '0.375rem',
                  marginBottom: '1rem',
                  fontSize: '0.8125rem',
                  backgroundColor: reviewUpdateMessage.type === 'success' ? '#ecfdf5' : '#fef2f2',
                  color: reviewUpdateMessage.type === 'success' ? '#059669' : '#dc2626',
                }}
              >
                {reviewUpdateMessage.text}
              </div>
            )}

            {/* Buttons */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                onClick={() => setReviewModalOutcome(null)}
                style={{ padding: '0.5rem 1rem', borderRadius: '0.375rem', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer', fontSize: '0.875rem' }}
              >
                Cancel
              </button>
              <button
                onClick={handleSaveReview}
                disabled={isUpdatingReview}
                style={{
                  padding: '0.5rem 1rem',
                  borderRadius: '0.375rem',
                  border: 'none',
                  backgroundColor: '#2563eb',
                  color: '#ffffff',
                  fontWeight: 600,
                  cursor: isUpdatingReview ? 'not-allowed' : 'pointer',
                  fontSize: '0.875rem',
                }}
              >
                {isUpdatingReview ? 'Saving...' : 'Save Review Decision'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
