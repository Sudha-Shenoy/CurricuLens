import React, { useState, useEffect, useMemo } from 'react';
import {
  Award,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  Minus,
  Sliders,
  RefreshCw,
  Download,
  Info,
  ShieldCheck,
  BookOpen,
  Target,
  BarChart2,
  Layers,
  Sparkles,
  Printer,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import {
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend,
  Tooltip,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Cell,
} from 'recharts';
import {
  analyzeCRI,
  compareCRI,
  fetchCRIFramework,
  fetchCRIAnalysis,
} from '../services/api';

/**
 * Icons mapped to the 6 CRI dimensions
 */
const DIMENSION_ICONS = {
  structural_completeness: BookOpen,
  learning_outcome_coverage: Target,
  topic_coverage_distribution: Layers,
  theory_practical_balance: BarChart2,
  curriculum_progression: TrendingUp,
  assessment_alignment: ShieldCheck,
};

/**
 * Circular progress ring component for Overall Score
 */
function CircularScoreGauge({ score, band, bandColor, evidenceCoverage, size = 180 }) {
  const strokeWidth = 14;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const validScore = score !== null && score !== undefined ? Math.max(0, Math.min(100, score)) : 0;
  const strokeDashoffset = circumference - (validScore / 100) * circumference;

  return (
    <div className="cri-gauge-wrapper" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="cri-gauge-svg">
        <circle
          className="cri-gauge-bg"
          stroke="#e2e8f0"
          strokeWidth={strokeWidth}
          fill="transparent"
          r={radius}
          cx={size / 2}
          cy={size / 2}
        />
        <circle
          className="cri-gauge-progress"
          stroke={bandColor || '#3b82f6'}
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          fill="transparent"
          r={radius}
          cx={size / 2}
          cy={size / 2}
          style={{ transition: 'stroke-dashoffset 0.8s ease-in-out' }}
        />
      </svg>
      <div className="cri-gauge-content">
        <span className="cri-gauge-score">
          {score !== null && score !== undefined ? score.toFixed(1) : 'N/A'}
        </span>
        <span className="cri-gauge-max">/ 100</span>
        <span className="cri-gauge-band-chip" style={{ backgroundColor: `${bandColor}20`, color: bandColor }}>
          {band}
        </span>
        <span className="cri-gauge-coverage" title="Fraction of framework dimensions assessable from document">
          {evidenceCoverage}% Evidence
        </span>
      </div>
    </div>
  );
}

export default function CurriculumReadinessDashboard({
  documents = [],
  activeDocId = null,
  baseDocId = null,
  targetDocId = null,
  onSelectDoc = null,
}) {
  // View mode: 'single' or 'compare'
  const [viewMode, setViewMode] = useState(
    baseDocId && targetDocId && baseDocId !== targetDocId ? 'compare' : 'single'
  );
  const [selectedDocId, setSelectedDocId] = useState(activeDocId || (documents[0]?.doc_id ?? ''));

  // CRI Evaluation State
  const [singleAnalysis, setSingleAnalysis] = useState(null);
  const [comparisonAnalysis, setComparisonAnalysis] = useState(null);
  const [framework, setFramework] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Weight tuning modal state
  const [showWeightModal, setShowWeightModal] = useState(false);
  const [customWeights, setCustomWeights] = useState({
    structural_completeness: 20,
    learning_outcome_coverage: 20,
    topic_coverage_distribution: 20,
    theory_practical_balance: 15,
    curriculum_progression: 15,
    assessment_alignment: 10,
  });

  // Expandable dimension cards
  const [expandedCards, setExpandedCards] = useState({});

  // Filter documents that are successfully extracted
  const structuredDocs = useMemo(
    () => documents.filter((d) => d.success && d.structured_data),
    [documents]
  );

  // Load Framework Metadata on mount
  useEffect(() => {
    fetchCRIFramework()
      .then((data) => setFramework(data))
      .catch((err) => console.warn('Failed to fetch CRI framework metadata:', err));
  }, []);

  // Update selected doc if props change
  useEffect(() => {
    if (activeDocId && !selectedDocId) {
      setSelectedDocId(activeDocId);
    }
  }, [activeDocId]);

  // Execute Analysis when selectedDocId or viewMode changes
  useEffect(() => {
    let isCancelled = false;

    async function loadCRI() {
      setIsLoading(true);
      setError(null);

      try {
        if (viewMode === 'compare') {
          const bId = baseDocId || structuredDocs[0]?.doc_id;
          const tId = targetDocId || structuredDocs[1]?.doc_id;

          if (!bId || !tId || bId === tId) {
            setError('Please ensure two distinct structured syllabus documents are selected for comparison.');
            setIsLoading(false);
            return;
          }

          const baseDoc = structuredDocs.find((d) => d.doc_id === bId);
          const targetDoc = structuredDocs.find((d) => d.doc_id === tId);

          const baseLabel = baseDoc?.filename || 'Baseline Syllabus';
          const targetLabel = targetDoc?.filename || 'Target Syllabus';

          const res = await compareCRI(bId, tId, null, baseLabel, targetLabel);
          if (!isCancelled) {
            setComparisonAnalysis(res.comparison);
          }
        } else {
          const currentDocId = selectedDocId || structuredDocs[0]?.doc_id;
          if (!currentDocId) {
            setError('No structured syllabus document available for CRI evaluation.');
            setIsLoading(false);
            return;
          }

          const res = await analyzeCRI(currentDocId);
          if (!isCancelled) {
            setSingleAnalysis(res.analysis);
          }
        }
      } catch (err) {
        if (!isCancelled) {
          setError(err.message || 'Failed to evaluate Curriculum Readiness Index.');
        }
      } finally {
        if (!isCancelled) {
          setIsLoading(false);
        }
      }
    }

    if (structuredDocs.length > 0) {
      loadCRI();
    }

    return () => {
      isCancelled = true;
    };
  }, [viewMode, selectedDocId, baseDocId, targetDocId, structuredDocs.length]);

  // Re-run with custom weights
  const handleApplyCustomWeights = async () => {
    setIsLoading(true);
    setShowWeightModal(false);
    setError(null);

    // Normalize weights to sum to 1.00
    const sum = Object.values(customWeights).reduce((a, b) => a + Number(b), 0);
    const normalized = {};
    Object.entries(customWeights).forEach(([k, v]) => {
      normalized[k] = sum > 0 ? Number(v) / sum : 0.166;
    });

    try {
      if (viewMode === 'compare') {
        const bId = baseDocId || structuredDocs[0]?.doc_id;
        const tId = targetDocId || structuredDocs[1]?.doc_id;
        const res = await compareCRI(bId, tId, normalized);
        setComparisonAnalysis(res.comparison);
      } else {
        const currentDocId = selectedDocId || structuredDocs[0]?.doc_id;
        const res = await analyzeCRI(currentDocId, normalized);
        setSingleAnalysis(res.analysis);
      }
    } catch (err) {
      setError(`Failed to apply custom weights: ${err.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  const handleResetWeights = () => {
    setCustomWeights({
      structural_completeness: 20,
      learning_outcome_coverage: 20,
      topic_coverage_distribution: 20,
      theory_practical_balance: 15,
      curriculum_progression: 15,
      assessment_alignment: 10,
    });
  };

  const toggleCardExpanded = (dimId) => {
    setExpandedCards((prev) => ({ ...prev, [dimId]: !prev[dimId] }));
  };

  // Prepare Radar Chart Data for Single View
  const radarDataSingle = useMemo(() => {
    if (!singleAnalysis?.dimensions) return [];
    return Object.values(singleAnalysis.dimensions).map((d) => ({
      dimension: d.name.replace(' & ', '\n& ').replace('Coverage', 'Cov.'),
      fullName: d.name,
      Score: d.score !== null ? d.score : 0,
      Benchmark: 85, // Exemplary accreditation threshold
    }));
  }, [singleAnalysis]);

  // Prepare Radar Chart Data for Comparative View
  const radarDataCompare = useMemo(() => {
    if (!comparisonAnalysis?.dimensions) return [];
    return Object.values(comparisonAnalysis.dimensions).map((d) => ({
      dimension: d.name.replace(' & ', '\n& ').replace('Coverage', 'Cov.'),
      fullName: d.name,
      [comparisonAnalysis.base_doc?.label || 'Baseline']: d.base_score !== null ? d.base_score : 0,
      [comparisonAnalysis.target_doc?.label || 'Target']: d.target_score !== null ? d.target_score : 0,
    }));
  }, [comparisonAnalysis]);

  // Prepare Bar Chart Data for Single View
  const barDataSingle = useMemo(() => {
    if (!singleAnalysis?.dimensions) return [];
    return Object.values(singleAnalysis.dimensions).map((d) => ({
      name: d.name,
      score: d.score !== null ? d.score : 0,
      color: d.band_color || '#3b82f6',
      weight: `${Math.round(d.effective_weight * 100)}%`,
    }));
  }, [singleAnalysis]);

  // Prepare Bar Chart Data for Comparative View
  const barDataCompare = useMemo(() => {
    if (!comparisonAnalysis?.dimensions) return [];
    const baseLabel = comparisonAnalysis.base_doc?.label || 'Baseline';
    const targetLabel = comparisonAnalysis.target_doc?.label || 'Target';
    return Object.values(comparisonAnalysis.dimensions).map((d) => ({
      name: d.name,
      [baseLabel]: d.base_score !== null ? d.base_score : 0,
      [targetLabel]: d.target_score !== null ? d.target_score : 0,
      delta: d.delta,
    }));
  }, [comparisonAnalysis]);

  return (
    <div className="cri-dashboard-container">
      {/* Dashboard Top Header */}
      <div className="cri-dashboard-header">
        <div className="cri-header-info">
          <div className="cri-badge-row">
            <span className="badge badge-primary">
              <Award size={14} /> Curriculum Readiness Index (CRI)
            </span>
            <span className="badge badge-neutral">Project-Specific Heuristic Index (Advisory)</span>
          </div>
          <h2 className="cri-dashboard-title">Curriculum Readiness & Pedagogical Depth Assessment</h2>
          <p className="cri-dashboard-subtitle">
            Quantitative multi-dimensional evaluation measuring structural rigor, outcome-based cognitive diversity,
            topic distribution balance, and hands-on laboratory integration.
          </p>
        </div>

        {/* View Switcher and Action Toolbar */}
        <div className="cri-header-actions">
          <div className="cri-view-toggle">
            <button
              className={`toggle-btn ${viewMode === 'single' ? 'active' : ''}`}
              onClick={() => setViewMode('single')}
            >
              Single Syllabus
            </button>
            <button
              className={`toggle-btn ${viewMode === 'compare' ? 'active' : ''}`}
              onClick={() => setViewMode('compare')}
              disabled={structuredDocs.length < 2}
              title={structuredDocs.length < 2 ? 'Upload and structure at least 2 syllabi to compare' : ''}
            >
              Version Comparison
            </button>
          </div>

          <button
            className="btn btn-secondary btn-sm"
            onClick={() => setShowWeightModal(true)}
            title="Configure custom dimension weights"
          >
            <Sliders size={14} />
            <span>Tune Weights</span>
          </button>

          <button
            className="btn btn-secondary btn-sm"
            onClick={() => window.print()}
            title="Print or export readiness report"
          >
            <Printer size={14} />
            <span>Export Report</span>
          </button>
        </div>
      </div>

      {/* Academic Integrity & Advisory Scope Notice */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.75rem',
          backgroundColor: '#eff6ff',
          border: '1px solid #bfdbfe',
          borderRadius: '0.5rem',
          padding: '0.75rem 1rem',
          fontSize: '0.85rem',
          color: '#1e40af',
        }}
      >
        <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: '2px', color: '#2563eb' }} />
        <div>
          <strong>Project-Specific Heuristic Readiness Index:</strong> CRI is a proposed project-defined weighted evaluation framework (not a universally standardized metric or official VTU/NBA/NAAC accreditation certification). Higher numerical scores reflect documented syllabus completeness and do not automatically prove superior educational quality.
        </div>
      </div>

      {/* Document Switcher Toolbar (Single View) */}
      {viewMode === 'single' && structuredDocs.length > 1 && (
        <div className="cri-doc-selector-bar">
          <span className="selector-label">Evaluating Syllabus:</span>
          <select
            value={selectedDocId}
            onChange={(e) => {
              setSelectedDocId(e.target.value);
              if (onSelectDoc) onSelectDoc(e.target.value);
            }}
            className="cri-select-input"
          >
            {structuredDocs.map((doc) => (
              <option key={doc.doc_id} value={doc.doc_id}>
                {doc.filename} ({doc.structured_data?.subjects?.length || 0} subjects)
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Loading & Error States */}
      {isLoading && (
        <div className="cri-loading-state">
          <RefreshCw size={28} className="spinner-icon" />
          <p>Evaluating curriculum dimensions and computing Bloom's cognitive distribution...</p>
        </div>
      )}

      {error && (
        <div className="alert alert-error">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* =========================================================================
          VIEW MODE 1: SINGLE SYLLABUS EVALUATION VIEW
          ========================================================================= */}
      {!isLoading && !error && viewMode === 'single' && singleAnalysis && (
        <div className="cri-content-layout">
          {/* Section A: Overall Readiness Score Hero Card */}
          <div className="cri-hero-card">
            <div className="cri-hero-gauge-col">
              <CircularScoreGauge
                score={singleAnalysis.cri_score}
                band={singleAnalysis.band}
                bandColor={singleAnalysis.band_color}
                evidenceCoverage={singleAnalysis.evidence_coverage}
                size={190}
              />
            </div>

            <div className="cri-hero-narrative-col">
              <div className="cri-hero-status-row">
                <span
                  className="cri-hero-band-pill"
                  style={{ backgroundColor: `${singleAnalysis.band_color}20`, color: singleAnalysis.band_color }}
                >
                  <Award size={16} />
                  <span>{singleAnalysis.band}</span>
                </span>
                <span className="cri-hero-eval-date">
                  Document: <strong>{singleAnalysis.filename}</strong> • Analyzed {new Date(singleAnalysis.evaluated_at).toLocaleDateString()}
                </span>
              </div>

              <h3 className="cri-hero-title">
                {singleAnalysis.cri_score >= 85
                  ? 'Exemplary Curriculum Alignment'
                  : singleAnalysis.cri_score >= 70
                  ? 'Solid Curricular Readiness'
                  : 'Requires Curriculum Enhancement'}
              </h3>

              <p className="cri-hero-desc">{singleAnalysis.band_description}</p>

              <div className="cri-metric-chips-row">
                <div className="cri-chip">
                  <span className="chip-label">Subjects Evaluated</span>
                  <span className="chip-value">{singleAnalysis.summary?.total_subjects || 0}</span>
                </div>
                <div className="cri-chip">
                  <span className="chip-label">Assessable Dimensions</span>
                  <span className="chip-value">
                    {singleAnalysis.summary?.assessable_dimensions || 0} / 6
                  </span>
                </div>
                <div className="cri-chip">
                  <span className="chip-label">Evidence Coverage</span>
                  <span className="chip-value">{singleAnalysis.evidence_coverage}%</span>
                </div>
                <div className="cri-chip">
                  <span className="chip-label">Readiness Band</span>
                  <span className="chip-value" style={{ color: singleAnalysis.band_color || '#10b981' }}>
                    {singleAnalysis.band || 'Not Rated'}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Section B: Visualizations Grid (Radar + Bar Chart) */}
          <div className="cri-charts-grid">
            {/* Chart 1: Radar Chart (Spider Polygon) */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Curriculum Dimension Balance (Spider Chart)</h4>
                  <p className="chart-subtitle">Six-axis pedagogical profile vs. Exemplary Benchmark (85 pts)</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={320}>
                  <RadarChart data={radarDataSingle} margin={{ top: 20, right: 30, bottom: 20, left: 30 }}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="dimension" tick={{ fill: '#475569', fontSize: 11 }} />
                    <PolarRadiusAxis angle={30} domain={[0, 100]} stroke="#94a3b8" />
                    <Radar
                      name="Syllabus Score"
                      dataKey="Score"
                      stroke="#0066FF"
                      fill="#0066FF"
                      fillOpacity={0.45}
                    />
                    <Radar
                      name="Benchmark (85)"
                      dataKey="Benchmark"
                      stroke="#10b981"
                      fill="#10b981"
                      fillOpacity={0.12}
                      strokeDasharray="4 4"
                    />
                    <Legend />
                    <Tooltip
                      formatter={(val, name, item) => [`${val} / 100`, item.payload.fullName || name]}
                      contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }}
                    />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 2: Dimension Scores Bar Chart */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Dimension Scores & Weighting</h4>
                  <p className="chart-subtitle">Effective normalized weights and individual dimension scores</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={320}>
                  <BarChart
                    data={barDataSingle}
                    layout="vertical"
                    margin={{ top: 10, right: 30, left: 90, bottom: 10 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} stroke="#f1f5f9" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      tick={{ fill: '#334155', fontSize: 11 }}
                      width={120}
                    />
                    <Tooltip
                      formatter={(val, name, item) => [
                        `${val} pts (Effective Weight: ${item.payload.weight})`,
                        'Readiness Score',
                      ]}
                      contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }}
                    />
                    <Bar dataKey="score" radius={[0, 6, 6, 0]}>
                      {barDataSingle.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Section C: Detailed Dimension Breakdown Cards (6 Cards) */}
          <div className="cri-dimensions-section">
            <div className="section-title-row">
              <h3 className="section-title">Dimension-by-Dimension Evaluation</h3>
              <span className="section-subtitle">
                Measurable pedagogical indicators, empirical evidence, and remediation plans
              </span>
            </div>

            <div className="cri-dimension-cards-grid">
              {Object.values(singleAnalysis.dimensions || {}).map((dim) => {
                const IconComponent = DIMENSION_ICONS[dim.dimension_id] || BookOpen;
                const isExpanded = expandedCards[dim.dimension_id];

                return (
                  <div key={dim.dimension_id} className="cri-dimension-card">
                    <div className="dimension-card-header">
                      <div className="dim-icon-wrapper" style={{ backgroundColor: `${dim.band_color}18`, color: dim.band_color }}>
                        <IconComponent size={20} />
                      </div>
                      <div className="dim-title-box">
                        <h4 className="dim-name">{dim.name}</h4>
                        <div className="dim-meta-row">
                          <span className="dim-weight-tag">
                            Nominal: {Math.round(dim.nominal_weight * 100)}% • Eff: {Math.round(dim.effective_weight * 100)}%
                          </span>
                          <span
                            className="dim-status-pill"
                            style={{
                              backgroundColor: dim.status === 'assessable' ? '#dcfce7' : '#fef3c7',
                              color: dim.status === 'assessable' ? '#15803d' : '#b45309',
                            }}
                          >
                            {dim.status === 'assessable' ? 'Assessable' : 'Not Assessable'}
                          </span>
                        </div>
                      </div>
                      <div className="dim-score-badge" style={{ backgroundColor: `${dim.band_color}15`, color: dim.band_color }}>
                        <span className="score-val">{dim.score !== null ? dim.score.toFixed(1) : 'N/A'}</span>
                        <span className="score-max">/ 100</span>
                      </div>
                    </div>

                    {/* Score Bar */}
                    <div className="dim-progress-track">
                      <div
                        className="dim-progress-fill"
                        style={{
                          width: `${dim.score || 0}%`,
                          backgroundColor: dim.band_color || '#3b82f6',
                        }}
                      />
                    </div>

                    {/* Measurable Indicators Chips */}
                    <div className="dim-indicators-row">
                      {Object.entries(dim.indicators || {})
                        .filter(([k]) => !['blooms_distribution', 'pillar_coverage_details'].includes(k))
                        .slice(0, 4)
                        .map(([k, v]) => (
                          <div key={k} className="indicator-chip">
                            <span className="ind-name">{k.replace(/_/g, ' ')}:</span>
                            <span className="ind-val">{typeof v === 'number' ? v : String(v)}</span>
                          </div>
                        ))}
                    </div>

                    {/* Collapsible Details */}
                    <div className="dim-collapsible-section">
                      <button
                        className="dim-toggle-btn"
                        onClick={() => toggleCardExpanded(dim.dimension_id)}
                      >
                        <span>{isExpanded ? 'Hide Evidence & Recommendations' : 'View Evidence, Gaps & Remediation'}</span>
                        {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                      </button>

                      {isExpanded && (
                        <div className="dim-expanded-body">
                          {/* Evidence */}
                          <div className="dim-sub-block">
                            <h5 className="dim-sub-title">
                              <CheckCircle2 size={13} className="text-emerald-500" />
                              <span>Observed Evidence</span>
                            </h5>
                            <ul className="dim-bullet-list">
                              {(dim.evidence || []).map((ev, i) => (
                                <li key={i}>{ev}</li>
                              ))}
                            </ul>
                          </div>

                          {/* Gaps */}
                          {dim.gaps && dim.gaps.length > 0 && (
                            <div className="dim-sub-block">
                              <h5 className="dim-sub-title">
                                <AlertTriangle size={13} className="text-amber-500" />
                                <span>Identified Deficiencies / Gaps</span>
                              </h5>
                              <ul className="dim-bullet-list dim-gaps-list">
                                {dim.gaps.map((gap, i) => (
                                  <li key={i}>{gap}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Recommendations */}
                          {dim.recommendations && dim.recommendations.length > 0 && (
                            <div className="dim-sub-block">
                              <h5 className="dim-sub-title">
                                <Lightbulb size={13} className="text-blue-500" />
                                <span>Actionable Recommendations</span>
                              </h5>
                              <ul className="dim-bullet-list dim-recs-list">
                                {dim.recommendations.map((rec, i) => (
                                  <li key={i}>{rec}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Section D: Qualitative Insights & Strategic Action Plan */}
          <div className="cri-insights-grid">
            {/* Column 1: Strengths */}
            <div className="insight-card insight-strengths">
              <div className="insight-card-header">
                <CheckCircle2 size={18} className="text-emerald-600" />
                <h4>Curricular Strengths</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.strengths || []).map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>

            {/* Column 2: Gaps & Risks */}
            <div className="insight-card insight-gaps">
              <div className="insight-card-header">
                <AlertTriangle size={18} className="text-amber-600" />
                <h4>Pedagogical Deficiencies</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.gaps || []).map((g, i) => (
                  <li key={i}>{g}</li>
                ))}
              </ul>
            </div>

            {/* Column 3: Recommendations */}
            <div className="insight-card insight-recs">
              <div className="insight-card-header">
                <Lightbulb size={18} className="text-blue-600" />
                <h4>Advisory Improvement Recommendations</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.recommendations || []).map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          VIEW MODE 2: VERSION COMPARISON VIEW (BASELINE VS TARGET)
          ========================================================================= */}
      {!isLoading && !error && viewMode === 'compare' && comparisonAnalysis && (
        <div className="cri-compare-layout">
          {/* Comparison Hero Header */}
          <div className="cri-compare-hero">
            <div className="compare-hero-col base-col">
              <span className="compare-scheme-tag">Baseline Syllabus</span>
              <h4 className="compare-doc-title">{comparisonAnalysis.base_doc?.filename}</h4>
              <div className="compare-score-display">
                <span className="score-num">{comparisonAnalysis.base_doc?.cri_score?.toFixed(1) || 'N/A'}</span>
                <span className="score-denom">/ 100</span>
              </div>
              <span
                className="band-pill"
                style={{
                  backgroundColor: `${comparisonAnalysis.base_doc?.band_color}20`,
                  color: comparisonAnalysis.base_doc?.band_color,
                }}
              >
                {comparisonAnalysis.base_doc?.band}
              </span>
            </div>

            {/* Center Delta Indicator */}
            <div className="compare-delta-col">
              <div
                className={`delta-badge-large ${
                  comparisonAnalysis.overall_delta > 0
                    ? 'positive'
                    : comparisonAnalysis.overall_delta < 0
                    ? 'negative'
                    : 'neutral'
                }`}
              >
                {comparisonAnalysis.overall_delta > 0 ? (
                  <TrendingUp size={24} />
                ) : comparisonAnalysis.overall_delta < 0 ? (
                  <TrendingDown size={24} />
                ) : (
                  <Minus size={24} />
                )}
                <span className="delta-number">
                  {comparisonAnalysis.overall_delta > 0 ? `+${comparisonAnalysis.overall_delta}` : comparisonAnalysis.overall_delta}
                </span>
                <span className="delta-unit">PTS</span>
              </div>
              <span className="delta-status-label">
                {comparisonAnalysis.overall_trend === 'improved'
                  ? 'Curriculum Readiness Enhanced'
                  : comparisonAnalysis.overall_trend === 'regressed'
                  ? 'Curriculum Readiness Decreased'
                  : 'Curriculum Readiness Maintained'}
              </span>
            </div>

            <div className="compare-hero-col target-col">
              <span className="compare-scheme-tag target-tag">Target / Updated Syllabus</span>
              <h4 className="compare-doc-title">{comparisonAnalysis.target_doc?.filename}</h4>
              <div className="compare-score-display">
                <span className="score-num">{comparisonAnalysis.target_doc?.cri_score?.toFixed(1) || 'N/A'}</span>
                <span className="score-denom">/ 100</span>
              </div>
              <span
                className="band-pill"
                style={{
                  backgroundColor: `${comparisonAnalysis.target_doc?.band_color}20`,
                  color: comparisonAnalysis.target_doc?.band_color,
                }}
              >
                {comparisonAnalysis.target_doc?.band}
              </span>
            </div>
          </div>

          {/* Comparative Charts Grid */}
          <div className="cri-charts-grid">
            {/* Comparative Dual Radar */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Pedagogical Evolution Overlay (Radar)</h4>
                  <p className="chart-subtitle">Direct dimensional comparison between syllabus revisions</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={320}>
                  <RadarChart data={radarDataCompare} margin={{ top: 20, right: 30, bottom: 20, left: 30 }}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="dimension" tick={{ fill: '#475569', fontSize: 11 }} />
                    <PolarRadiusAxis angle={30} domain={[0, 100]} stroke="#94a3b8" />
                    <Radar
                      name={comparisonAnalysis.base_doc?.label || 'Baseline'}
                      dataKey={comparisonAnalysis.base_doc?.label || 'Baseline'}
                      stroke="#64748B"
                      fill="#64748B"
                      fillOpacity={0.25}
                    />
                    <Radar
                      name={comparisonAnalysis.target_doc?.label || 'Target'}
                      dataKey={comparisonAnalysis.target_doc?.label || 'Target'}
                      stroke="#0066FF"
                      fill="#0066FF"
                      fillOpacity={0.45}
                    />
                    <Legend />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Comparative Dual Bar Chart */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Dimensional Score Comparison</h4>
                  <p className="chart-subtitle">Side-by-side progression across the 6 readiness dimensions</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={320}>
                  <BarChart
                    data={barDataCompare}
                    margin={{ top: 20, right: 20, left: 10, bottom: 40 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: '#475569', fontSize: 10 }}
                      interval={0}
                      angle={-20}
                      textAnchor="end"
                    />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 11 }} />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                    <Legend verticalAlign="top" wrapperStyle={{ paddingBottom: 10 }} />
                    <Bar
                      dataKey={comparisonAnalysis.base_doc?.label || 'Baseline'}
                      fill="#94a3b8"
                      radius={[4, 4, 0, 0]}
                    />
                    <Bar
                      dataKey={comparisonAnalysis.target_doc?.label || 'Target'}
                      fill="#0066FF"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Comparative Table */}
          <div className="cri-compare-table-card">
            <h4 className="table-card-title">Curriculum Dimension Transition Matrix</h4>
            <div className="compare-table-wrapper">
              <table className="cri-table">
                <thead>
                  <tr>
                    <th>Dimension</th>
                    <th>Baseline Scheme</th>
                    <th>Target Scheme</th>
                    <th>Delta (Δ)</th>
                    <th>Classification Progression</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.values(comparisonAnalysis.dimensions || {}).map((row) => (
                    <tr key={row.dimension_id}>
                      <td className="font-semibold text-slate-800">{row.name}</td>
                      <td>
                        <span className="score-tag">{row.base_score !== null ? row.base_score.toFixed(1) : 'N/A'}</span>
                      </td>
                      <td>
                        <span className="score-tag font-bold text-blue-600">
                          {row.target_score !== null ? row.target_score.toFixed(1) : 'N/A'}
                        </span>
                      </td>
                      <td>
                        {row.delta !== null ? (
                          <span
                            className={`delta-pill ${
                              row.delta > 0 ? 'text-emerald-600 font-bold' : row.delta < 0 ? 'text-rose-600' : 'text-slate-500'
                            }`}
                          >
                            {row.delta > 0 ? `+${row.delta}` : row.delta} pts
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td>
                        <div className="transition-tags-cell">
                          <span className="band-chip-small">{row.base_band}</span>
                          <ArrowRight size={12} className="text-slate-400" />
                          <span className="band-chip-small font-semibold text-blue-600">{row.target_band}</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Improvements and Regressions Grid */}
          <div className="cri-transition-insights-grid">
            <div className="insight-card insight-strengths">
              <div className="insight-card-header">
                <TrendingUp size={18} className="text-emerald-600" />
                <h4>Key Curriculum Enhancements in Revision</h4>
              </div>
              <ul className="insight-list">
                {(comparisonAnalysis.improvements || []).length > 0 ? (
                  comparisonAnalysis.improvements.map((imp, i) => <li key={i}>{imp}</li>)
                ) : (
                  <li>Dimensions maintained consistent scores without significant positive shifts.</li>
                )}
              </ul>
            </div>

            <div className="insight-card insight-gaps">
              <div className="insight-card-header">
                <TrendingDown size={18} className="text-rose-600" />
                <h4>Curricular Regressions / Attention Points</h4>
              </div>
              <ul className="insight-list">
                {(comparisonAnalysis.regressions || []).length > 0 ? (
                  comparisonAnalysis.regressions.map((reg, i) => <li key={i}>{reg}</li>)
                ) : (
                  <li>No dimension exhibited a statistically significant pedagogical regression.</li>
                )}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          WEIGHT TUNING MODAL
          ========================================================================= */}
      {showWeightModal && (
        <div className="modal-overlay">
          <div className="modal-container cri-weight-modal">
            <div className="modal-header">
              <div className="modal-title-box">
                <Sliders size={20} className="text-blue-600" />
                <h3>Customize Dimension Weights</h3>
              </div>
              <button className="modal-close-btn" onClick={() => setShowWeightModal(false)}>
                ×
              </button>
            </div>

            <div className="modal-body">
              <p className="modal-intro">
                Adjust the importance weighting across the 6 curriculum readiness dimensions to reflect
                specific institutional focus (e.g. Outcome-Based Education (OBE), practical lab readiness, or foundational theory).
              </p>

              {/* Presets */}
              <div className="weights-presets-row">
                <span className="presets-label">Presets:</span>
                <button
                  className="preset-btn"
                  onClick={() =>
                    setCustomWeights({
                      structural_completeness: 20,
                      learning_outcome_coverage: 20,
                      topic_coverage_distribution: 20,
                      theory_practical_balance: 15,
                      curriculum_progression: 15,
                      assessment_alignment: 10,
                    })
                  }
                >
                  Balanced (Default)
                </button>
                <button
                  className="preset-btn"
                  onClick={() =>
                    setCustomWeights({
                      structural_completeness: 15,
                      learning_outcome_coverage: 30,
                      topic_coverage_distribution: 15,
                      theory_practical_balance: 15,
                      curriculum_progression: 10,
                      assessment_alignment: 15,
                    })
                  }
                >
                  Outcome-Based (OBE) Focus
                </button>
                <button
                  className="preset-btn"
                  onClick={() =>
                    setCustomWeights({
                      structural_completeness: 10,
                      learning_outcome_coverage: 15,
                      topic_coverage_distribution: 25,
                      theory_practical_balance: 30,
                      curriculum_progression: 10,
                      assessment_alignment: 10,
                    })
                  }
                >
                  Industry & Lab Focus
                </button>
              </div>

              {/* Slider Inputs */}
              <div className="weight-sliders-list">
                {Object.entries(customWeights).map(([key, val]) => (
                  <div key={key} className="weight-slider-item">
                    <div className="slider-label-row">
                      <span className="slider-name">
                        {key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                      </span>
                      <span className="slider-val-badge">{val}%</span>
                    </div>
                    <input
                      type="range"
                      min="0"
                      max="50"
                      step="5"
                      value={val}
                      onChange={(e) =>
                        setCustomWeights((prev) => ({
                          ...prev,
                          [key]: parseInt(e.target.value, 10),
                        }))
                      }
                      className="slider-input"
                    />
                  </div>
                ))}
              </div>

              <div className="weights-total-row">
                <span>Total Weight Allocation:</span>
                <span
                  className={`total-badge ${
                    Object.values(customWeights).reduce((a, b) => a + Number(b), 0) === 100
                      ? 'text-emerald-600 font-bold'
                      : 'text-amber-600'
                  }`}
                >
                  {Object.values(customWeights).reduce((a, b) => a + Number(b), 0)}%
                </span>
              </div>
            </div>

            <div className="modal-footer">
              <button className="btn btn-secondary btn-sm" onClick={handleResetWeights}>
                Reset to Default
              </button>
              <button className="btn btn-primary btn-sm" onClick={handleApplyCustomWeights}>
                Apply & Recalculate CRI
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
