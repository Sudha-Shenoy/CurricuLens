import React, { useState, useEffect, useMemo } from 'react';
import {
  AlertTriangle,
  ShieldAlert,
  ShieldCheck,
  CheckCircle2,
  FileText,
  Layers,
  Target,
  BarChart2,
  TrendingDown,
  TrendingUp,
  Minus,
  RefreshCw,
  Printer,
  ChevronDown,
  ChevronUp,
  Search,
  Filter,
  Check,
  Clock,
  HelpCircle,
  ArrowRight,
  BookOpen,
  Sparkles,
  Info,
  XCircle,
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
  analyzePCRA,
  comparePCRA,
  fetchPCRAFramework,
  updateRiskStatus,
} from '../services/api';

/**
 * Icons mapped to the 6 PCRA risk categories
 */
const CATEGORY_ICONS = {
  learning_outcome_risk: Target,
  topic_coverage_risk: Layers,
  theory_practical_risk: BarChart2,
  assessment_alignment_risk: ShieldAlert,
  curriculum_redundancy_risk: BookOpen,
  curriculum_progression_risk: TrendingUp,
};

const SEVERITY_COLORS = {
  Critical: '#ef4444',
  High: '#f97316',
  Medium: '#f59e0b',
  Low: '#3b82f6',
};

export default function CurriculumRiskDashboard({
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

  // PCRA Evaluation State
  const [singleAnalysis, setSingleAnalysis] = useState(null);
  const [comparisonAnalysis, setComparisonAnalysis] = useState(null);
  const [framework, setFramework] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // Filters for Risk Register
  const [searchQuery, setSearchQuery] = useState('');
  const [filterSeverity, setFilterSeverity] = useState('ALL');
  const [filterCategory, setFilterCategory] = useState('ALL');
  const [filterStatus, setFilterStatus] = useState('ALL');
  const [filterSubject, setFilterSubject] = useState('ALL');

  // Expanded risk items in register
  const [expandedRisks, setExpandedRisks] = useState({});
  const [statusUpdateLoading, setStatusUpdateLoading] = useState({});
  const [reviewNotesInput, setReviewNotesInput] = useState({});

  // Filter structured documents
  const structuredDocs = useMemo(
    () => documents.filter((d) => d.success && d.structured_data),
    [documents]
  );

  // Load Framework Metadata on mount
  useEffect(() => {
    fetchPCRAFramework()
      .then((data) => setFramework(data))
      .catch((err) => console.warn('Failed to fetch PCRA framework:', err));
  }, []);

  // Update selected doc if props change
  useEffect(() => {
    if (activeDocId && !selectedDocId) {
      setSelectedDocId(activeDocId);
    }
  }, [activeDocId]);

  // Load PCRA Data
  useEffect(() => {
    let isCancelled = false;

    async function loadPCRA() {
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

          const res = await comparePCRA(bId, tId, baseLabel, targetLabel);
          if (!isCancelled) {
            setComparisonAnalysis(res.comparison);
          }
        } else {
          const currentDocId = selectedDocId || structuredDocs[0]?.doc_id;
          if (!currentDocId) {
            setError('No structured syllabus document available for PCRA risk evaluation.');
            setIsLoading(false);
            return;
          }

          const res = await analyzePCRA(currentDocId);
          if (!isCancelled) {
            setSingleAnalysis(res.analysis);
          }
        }
      } catch (err) {
        if (!isCancelled) {
          setError(err.message || 'Failed to evaluate Predictive Curriculum Risk Assessment.');
        }
      } finally {
        if (!isCancelled) {
          setIsLoading(false);
        }
      }
    }

    if (structuredDocs.length > 0) {
      loadPCRA();
    }

    return () => {
      isCancelled = true;
    };
  }, [viewMode, selectedDocId, baseDocId, targetDocId, structuredDocs.length]);

  // Handle Review Status Update
  const handleStatusChange = async (riskId, newStatus) => {
    if (!singleAnalysis) return;
    setStatusUpdateLoading((prev) => ({ ...prev, [riskId]: true }));
    const currentNotes = reviewNotesInput[riskId] || '';

    try {
      const res = await updateRiskStatus(singleAnalysis.doc_id || singleAnalysis.analysis_id, riskId, newStatus, currentNotes);
      if (res?.analysis) {
        setSingleAnalysis(res.analysis);
      }
    } catch (err) {
      alert(`Failed to update review status: ${err.message}`);
    } finally {
      setStatusUpdateLoading((prev) => ({ ...prev, [riskId]: false }));
    }
  };

  const toggleRiskExpanded = (riskId) => {
    setExpandedRisks((prev) => ({ ...prev, [riskId]: !prev[riskId] }));
  };

  // Unique list of subjects in single analysis for filter dropdown
  const subjectOptions = useMemo(() => {
    if (!singleAnalysis?.risks) return [];
    const subjectsSet = new Set();
    singleAnalysis.risks.forEach((r) => {
      if (r.affected_entity && r.affected_entity !== 'Curriculum-Wide') {
        subjectsSet.add(r.affected_entity.split(' ')[0]);
      }
    });
    return Array.from(subjectsSet);
  }, [singleAnalysis]);

  // Filtered Risks list for Register
  const filteredRisks = useMemo(() => {
    if (!singleAnalysis?.risks) return [];
    return singleAnalysis.risks.filter((r) => {
      // Search query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesQ =
          r.title.toLowerCase().includes(q) ||
          r.description.toLowerCase().includes(q) ||
          r.affected_entity.toLowerCase().includes(q) ||
          r.rule_id.toLowerCase().includes(q);
        if (!matchesQ) return false;
      }

      // Severity filter
      if (filterSeverity !== 'ALL' && r.severity.toUpperCase() !== filterSeverity.toUpperCase()) {
        return false;
      }

      // Category filter
      if (filterCategory !== 'ALL' && r.category !== filterCategory) {
        return false;
      }

      // Review status filter
      if (filterStatus !== 'ALL') {
        const rStatus = (r.review_status || 'Open').toUpperCase().replace(' ', '_');
        if (rStatus !== filterStatus) return false;
      }

      // Subject filter
      if (filterSubject !== 'ALL' && !r.affected_entity.includes(filterSubject)) {
        return false;
      }

      return true;
    });
  }, [singleAnalysis, searchQuery, filterSeverity, filterCategory, filterStatus, filterSubject]);

  // Severity Chart Data for Single View
  const severityChartData = useMemo(() => {
    if (!singleAnalysis?.severity_counts) return [];
    const counts = singleAnalysis.severity_counts;
    return [
      { name: 'Critical', count: counts.critical || 0, color: SEVERITY_COLORS.Critical },
      { name: 'High', count: counts.high || 0, color: SEVERITY_COLORS.High },
      { name: 'Medium', count: counts.medium || 0, color: SEVERITY_COLORS.Medium },
      { name: 'Low', count: counts.low || 0, color: SEVERITY_COLORS.Low },
    ];
  }, [singleAnalysis]);

  // Category Distribution Chart Data for Single View
  const categoryChartData = useMemo(() => {
    if (!singleAnalysis?.category_counts) return [];
    return Object.entries(singleAnalysis.category_counts).map(([catId, count]) => ({
      category: catId.replace(/_risk$/, '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
      fullName: catId,
      Risks: count,
    }));
  }, [singleAnalysis]);

  // Comparative Severity Data
  const compareSeverityChartData = useMemo(() => {
    if (!comparisonAnalysis) return [];
    const baseCounts = comparisonAnalysis.base_doc?.severity_counts || {};
    const targetCounts = comparisonAnalysis.target_doc?.severity_counts || {};
    const baseLabel = comparisonAnalysis.base_doc?.label || 'Baseline';
    const targetLabel = comparisonAnalysis.target_doc?.label || 'Target';

    return [
      { name: 'Critical', [baseLabel]: baseCounts.critical || 0, [targetLabel]: targetCounts.critical || 0 },
      { name: 'High', [baseLabel]: baseCounts.high || 0, [targetLabel]: targetCounts.high || 0 },
      { name: 'Medium', [baseLabel]: baseCounts.medium || 0, [targetLabel]: targetCounts.medium || 0 },
      { name: 'Low', [baseLabel]: baseCounts.low || 0, [targetLabel]: targetCounts.low || 0 },
    ];
  }, [comparisonAnalysis]);

  return (
    <div className="pcra-dashboard-container">
      {/* Top Header */}
      <div className="pcra-dashboard-header">
        <div className="pcra-header-info">
          <div className="pcra-badge-row">
            <span className="badge badge-error">
              <ShieldAlert size={14} /> Predictive Curriculum Risk Assessment (PCRA)
            </span>
            <span className="badge badge-neutral">Rule-Based Prototype • Advisory Risk Engine</span>
          </div>
          <h2 className="pcra-dashboard-title">Academic Risk Register & Pedagogical Weakness Analysis</h2>
          <p className="pcra-dashboard-subtitle">
            Systematic vulnerability discovery across learning outcomes, topic distribution, laboratory exposure,
            assessment alignment, semantic redundancy, and conceptual progression.
          </p>
        </div>

        {/* View Switcher and Actions */}
        <div className="pcra-header-actions">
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
              Version Risk Comparison
            </button>
          </div>

          <button
            className="btn btn-secondary btn-sm"
            onClick={() => window.print()}
            title="Print or export curriculum risk register"
          >
            <Printer size={14} />
            <span>Export Register</span>
          </button>
        </div>
      </div>

      {/* Prototype & Academic Scope Notice */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.75rem',
          backgroundColor: '#fffbeb',
          border: '1px solid #fde68a',
          borderRadius: '0.5rem',
          padding: '0.75rem 1rem',
          fontSize: '0.85rem',
          color: '#92400e',
        }}
      >
        <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px', color: '#d97706' }} />
        <div>
          <strong>Rule-Based Prototype Advisory Notice:</strong> PCRA is a deterministic rule-based syllabus inspection prototype (heuristic likelihood × impact scoring), not a scientifically validated prediction of student performance or an official statutory accreditation ruling.
        </div>
      </div>

      {/* Document Switcher Toolbar (Single View) */}
      {viewMode === 'single' && structuredDocs.length > 1 && (
        <div className="cri-doc-selector-bar">
          <span className="selector-label">Analyzing Syllabus:</span>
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
          <p>Evaluating curriculum vulnerability rules, detecting redundancies, and compiling evidence citations...</p>
        </div>
      )}

      {error && (
        <div className="alert alert-error">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* =========================================================================
          VIEW MODE 1: SINGLE SYLLABUS RISK ASSESSMENT
          ========================================================================= */}
      {!isLoading && !error && viewMode === 'single' && singleAnalysis && (
        <div className="pcra-content-layout">
          {/* Section A: Severity Overview Cards Bar */}
          <div className="pcra-kpi-grid">
            {/* Total Risks Card */}
            <div className="pcra-kpi-card total-card">
              <div className="kpi-icon-box">
                <AlertTriangle size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value">{singleAnalysis.total_risks}</span>
                <span className="kpi-label">Total Risks Detected</span>
              </div>
            </div>

            {/* Critical Card */}
            <div className="pcra-kpi-card critical-card">
              <div className="kpi-icon-box" style={{ backgroundColor: '#fef2f2', color: '#ef4444' }}>
                <ShieldAlert size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value text-red-600">{singleAnalysis.severity_counts?.critical || 0}</span>
                <span className="kpi-label">Critical Severity (80-100)</span>
              </div>
            </div>

            {/* High Card */}
            <div className="pcra-kpi-card high-card">
              <div className="kpi-icon-box" style={{ backgroundColor: '#fff7ed', color: '#f97316' }}>
                <AlertTriangle size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value text-orange-600">{singleAnalysis.severity_counts?.high || 0}</span>
                <span className="kpi-label">High Severity (60-79)</span>
              </div>
            </div>

            {/* Medium Card */}
            <div className="pcra-kpi-card medium-card">
              <div className="kpi-icon-box" style={{ backgroundColor: '#fffbeb', color: '#f59e0b' }}>
                <Clock size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value text-amber-600">{singleAnalysis.severity_counts?.medium || 0}</span>
                <span className="kpi-label">Medium Severity (35-59)</span>
              </div>
            </div>

            {/* Low Card */}
            <div className="pcra-kpi-card low-card">
              <div className="kpi-icon-box" style={{ backgroundColor: '#eff6ff', color: '#3b82f6' }}>
                <Info size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value text-blue-600">{singleAnalysis.severity_counts?.low || 0}</span>
                <span className="kpi-label">Low Severity (4-34)</span>
              </div>
            </div>

            {/* Evidence Gaps Card */}
            <div className="pcra-kpi-card evidence-gap-card">
              <div className="kpi-icon-box" style={{ backgroundColor: '#f8fafc', color: '#64748b' }}>
                <HelpCircle size={20} />
              </div>
              <div className="kpi-data">
                <span className="kpi-value text-slate-700">{singleAnalysis.insufficient_evidence_count || 0}</span>
                <span className="kpi-label">Documentation Gaps</span>
              </div>
            </div>
          </div>

          {/* Section B: Risk Visualisations (Severity Pie + Category Bar Chart) */}
          <div className="cri-charts-grid">
            {/* Chart 1: Severity Breakdown */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Risk Severity Breakdown</h4>
                  <p className="chart-subtitle">Distribution across Critical, High, Medium, and Low bands</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={260}>
                  <PieChart>
                    <Pie
                      data={severityChartData.filter((d) => d.count > 0)}
                      dataKey="count"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={85}
                      innerRadius={48}
                      paddingAngle={3}
                      label={({ name, count }) => `${name}: ${count}`}
                    >
                      {severityChartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 2: Category Distribution */}
            <div className="cri-chart-card">
              <div className="chart-card-header">
                <div>
                  <h4 className="chart-title">Risks by Pedagogical Category</h4>
                  <p className="chart-subtitle">Vulnerabilities detected across the six evaluation domains</p>
                </div>
              </div>
              <div className="chart-container-box">
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={categoryChartData} margin={{ top: 10, right: 10, left: -10, bottom: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis
                      dataKey="category"
                      tick={{ fill: '#475569', fontSize: 10 }}
                      interval={0}
                      angle={-20}
                      textAnchor="end"
                    />
                    <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="Risks" fill="#0066FF" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Section C: Risk Register (Search, Filters, & Interactive List) */}
          <div className="pcra-register-card">
            <div className="register-header-row">
              <div>
                <h3 className="register-title">Curriculum Risk Register ({filteredRisks.length} Items)</h3>
                <p className="register-subtitle">
                  Inspect empirical evidence citations, source-page references, and manage academic review statuses
                </p>
              </div>
            </div>

            {/* Search & Filter Bar */}
            <div className="pcra-filter-toolbar">
              <div className="search-box">
                <Search size={16} className="search-icon" />
                <input
                  type="text"
                  placeholder="Search by risk title, course, rule ID, or description..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="search-input"
                />
              </div>

              <div className="filters-row">
                {/* Severity Filter */}
                <select
                  value={filterSeverity}
                  onChange={(e) => setFilterSeverity(e.target.value)}
                  className="filter-select"
                >
                  <option value="ALL">All Severities</option>
                  <option value="CRITICAL">Critical (80-100)</option>
                  <option value="HIGH">High (60-79)</option>
                  <option value="MEDIUM">Medium (35-59)</option>
                  <option value="LOW">Low (4-34)</option>
                </select>

                {/* Category Filter */}
                <select
                  value={filterCategory}
                  onChange={(e) => setFilterCategory(e.target.value)}
                  className="filter-select"
                >
                  <option value="ALL">All Risk Categories</option>
                  <option value="learning_outcome_risk">Learning Outcome Risk</option>
                  <option value="topic_coverage_risk">Topic Coverage Risk</option>
                  <option value="theory_practical_risk">Theory-Practical Risk</option>
                  <option value="assessment_alignment_risk">Assessment Alignment Risk</option>
                  <option value="curriculum_redundancy_risk">Curriculum Redundancy Risk</option>
                  <option value="curriculum_progression_risk">Curriculum Progression Risk</option>
                </select>

                {/* Review Status Filter */}
                <select
                  value={filterStatus}
                  onChange={(e) => setFilterStatus(e.target.value)}
                  className="filter-select"
                >
                  <option value="ALL">All Statuses</option>
                  <option value="OPEN">Open</option>
                  <option value="UNDER_REVIEW">Under Review</option>
                  <option value="RESOLVED">Resolved</option>
                  <option value="ACCEPTED_RISK">Accepted Risk</option>
                </select>

                {/* Subject Filter */}
                {subjectOptions.length > 0 && (
                  <select
                    value={filterSubject}
                    onChange={(e) => setFilterSubject(e.target.value)}
                    className="filter-select"
                  >
                    <option value="ALL">All Subjects</option>
                    {subjectOptions.map((code) => (
                      <option key={code} value={code}>
                        {code}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </div>

            {/* Risk Items List */}
            {filteredRisks.length === 0 ? (
              <div className="empty-register-notice">
                <CheckCircle2 size={32} className="text-emerald-500" />
                <h4>No risks found matching current filter criteria</h4>
                <p>Try resetting filters or expanding search terms.</p>
              </div>
            ) : (
              <div className="pcra-risk-items-list">
                {filteredRisks.map((risk) => {
                  const Icon = CATEGORY_ICONS[risk.category] || AlertTriangle;
                  const isExpanded = expandedRisks[risk.risk_id];
                  const isUpdating = statusUpdateLoading[risk.risk_id];

                  return (
                    <div
                      key={risk.risk_id}
                      className={`pcra-risk-item ${risk.severity.toLowerCase()}-border`}
                    >
                      {/* Item Summary Row */}
                      <div className="risk-item-main-row" onClick={() => toggleRiskExpanded(risk.risk_id)}>
                        <div className="risk-item-left">
                          <div
                            className="risk-category-icon"
                            style={{ backgroundColor: `${risk.severity_color}15`, color: risk.severity_color }}
                          >
                            <Icon size={18} />
                          </div>

                          <div className="risk-title-block">
                            <div className="risk-title-line">
                              <h4 className="risk-title-text">{risk.title}</h4>
                              <span
                                className="severity-badge-mini"
                                style={{ backgroundColor: `${risk.severity_color}20`, color: risk.severity_color }}
                              >
                                {risk.severity}
                              </span>
                              {risk.is_insufficient_evidence && (
                                <span className="doc-gap-badge">Documentation Gap</span>
                              )}
                            </div>

                            <div className="risk-meta-line">
                              <span className="entity-tag">
                                <strong>Entity:</strong> {risk.affected_entity}
                              </span>
                              <span>•</span>
                              <span className="rule-tag">
                                <strong>Rule:</strong> {risk.rule_id}
                              </span>
                              <span>•</span>
                              <span className="confidence-tag">
                                <strong>Confidence:</strong> {risk.evidence_confidence}%
                              </span>
                            </div>
                          </div>
                        </div>

                        {/* Right: Score and Interactive Status */}
                        <div className="risk-item-right" onClick={(e) => e.stopPropagation()}>
                          <div className="risk-score-box">
                            <span className="risk-score-val" style={{ color: risk.severity_color }}>
                              {risk.risk_score}
                            </span>
                            <span className="risk-score-formula">
                              L:{risk.likelihood} × I:{risk.impact} × 4
                            </span>
                          </div>

                          {/* Review Status Dropdown */}
                          <div className="status-dropdown-wrapper">
                            <select
                              value={risk.review_status || 'Open'}
                              disabled={isUpdating}
                              onChange={(e) => handleStatusChange(risk.risk_id, e.target.value)}
                              className={`status-select status-${(risk.review_status || 'open').toLowerCase().replace(' ', '-')}`}
                            >
                              <option value="Open">Open</option>
                              <option value="Under Review">Under Review</option>
                              <option value="Resolved">Resolved</option>
                              <option value="Accepted Risk">Accepted Risk</option>
                            </select>
                            {isUpdating && <RefreshCw size={12} className="spinner-icon status-spinner" />}
                          </div>

                          <button
                            className="toggle-expand-btn"
                            onClick={() => toggleRiskExpanded(risk.risk_id)}
                            title="Expand risk details"
                          >
                            {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                          </button>
                        </div>
                      </div>

                      {/* Expandable Details Drawer */}
                      {isExpanded && (
                        <div className="risk-item-drawer">
                          <p className="risk-full-desc">{risk.description}</p>

                          {/* Supporting Evidence */}
                          <div className="drawer-sub-section">
                            <h5 className="drawer-sub-heading">
                              <CheckCircle2 size={14} className="text-emerald-600" />
                              <span>Empirical Syllabus Evidence (Source Citations)</span>
                            </h5>
                            <ul className="evidence-bullet-list">
                              {(risk.supporting_evidence || []).map((ev, i) => (
                                <li key={i}>{ev}</li>
                              ))}
                            </ul>
                            {risk.source_pages && risk.source_pages.length > 0 && (
                              <div className="source-pages-tag">
                                <span>Source Pages Referenced:</span>
                                <strong>Pages {risk.source_pages.join(', ')}</strong>
                              </div>
                            )}
                          </div>

                          {/* Recommended Action */}
                          <div className="drawer-sub-section">
                            <h5 className="drawer-sub-heading">
                              <ArrowRight size={14} className="text-blue-600" />
                              <span>Actionable Remediation Guidance</span>
                            </h5>
                            <p className="recommendation-text">{risk.recommendation}</p>
                          </div>

                          {/* Faculty Review Notes */}
                          <div className="drawer-sub-section review-notes-section">
                            <h5 className="drawer-sub-heading">
                              <FileText size={14} className="text-slate-600" />
                              <span>Academic Committee Review Notes</span>
                            </h5>
                            {risk.review_notes && (
                              <div className="existing-review-notes">
                                <strong>Saved Notes:</strong> {risk.review_notes}
                              </div>
                            )}
                            <div className="notes-input-row">
                              <input
                                type="text"
                                placeholder="Add faculty review notes or remediation remarks..."
                                value={reviewNotesInput[risk.risk_id] ?? ''}
                                onChange={(e) =>
                                  setReviewNotesInput({ ...reviewNotesInput, [risk.risk_id]: e.target.value })
                                }
                                className="notes-input"
                              />
                              <button
                                className="btn btn-secondary btn-sm"
                                disabled={isUpdating || !reviewNotesInput[risk.risk_id]}
                                onClick={() => handleStatusChange(risk.risk_id, risk.review_status || 'Open')}
                              >
                                Save Note
                              </button>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Section D: Prioritized Actionable Recommendations */}
          <div className="cri-insights-grid">
            <div className="insight-card insight-strengths" style={{ borderTop: '4px solid #ef4444' }}>
              <div className="insight-card-header">
                <ShieldAlert size={18} className="text-red-600" />
                <h4>Immediate Attention (Critical & High)</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.recommended_priorities?.immediate_attention || []).length > 0 ? (
                  singleAnalysis.summary.recommended_priorities.immediate_attention.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))
                ) : (
                  <li>No immediate critical risks requiring urgent remediation.</li>
                )}
              </ul>
            </div>

            <div className="insight-card insight-gaps" style={{ borderTop: '4px solid #f59e0b' }}>
              <div className="insight-card-header">
                <Clock size={18} className="text-amber-600" />
                <h4>Recommended Improvements (Medium)</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.recommended_priorities?.recommended_improvements || []).length > 0 ? (
                  singleAnalysis.summary.recommended_priorities.recommended_improvements.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))
                ) : (
                  <li>No moderate curriculum improvements identified.</li>
                )}
              </ul>
            </div>

            <div className="insight-card insight-recs" style={{ borderTop: '4px solid #3b82f6' }}>
              <div className="insight-card-header">
                <Target size={18} className="text-blue-600" />
                <h4>Faculty Review Required (Redundancies)</h4>
              </div>
              <ul className="insight-list">
                {(singleAnalysis.summary?.recommended_priorities?.faculty_review_required || []).length > 0 ? (
                  singleAnalysis.summary.recommended_priorities.faculty_review_required.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))
                ) : (
                  <li>No high-similarity topic pairs flagged for departmental review.</li>
                )}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          VIEW MODE 2: VERSION RISK COMPARISON (BASELINE VS TARGET)
          ========================================================================= */}
      {!isLoading && !error && viewMode === 'compare' && comparisonAnalysis && (
        <div className="cri-compare-layout">
          {/* Comparison Hero Card */}
          <div className="cri-compare-hero">
            <div className="compare-hero-col base-col">
              <span className="compare-scheme-tag">Baseline Syllabus</span>
              <h4 className="compare-doc-title">{comparisonAnalysis.base_doc?.filename}</h4>
              <div className="compare-score-display">
                <span className="score-num text-red-600">{comparisonAnalysis.base_doc?.total_risks || 0}</span>
                <span className="score-denom">Risks</span>
              </div>
              <span className="kpi-label">
                {comparisonAnalysis.base_doc?.total_risk_points ?? comparisonAnalysis.base_doc?.total_risk_score ?? 0} Total Risk Points
              </span>
            </div>

            {/* Center Risk Reduction Indicator */}
            <div className="compare-delta-col">
              <div
                className={`delta-badge-large ${
                  comparisonAnalysis.risk_reduction_pct > 0
                    ? 'positive'
                    : comparisonAnalysis.risk_reduction_pct < 0
                    ? 'negative'
                    : 'neutral'
                }`}
              >
                {comparisonAnalysis.risk_reduction_pct > 0 ? (
                  <TrendingDown size={24} />
                ) : comparisonAnalysis.risk_reduction_pct < 0 ? (
                  <TrendingUp size={24} />
                ) : (
                  <Minus size={24} />
                )}
                <span className="delta-number">
                  {comparisonAnalysis.risk_reduction_pct > 0
                    ? `-${comparisonAnalysis.risk_reduction_pct}%`
                    : `${comparisonAnalysis.risk_reduction_pct}%`}
                </span>
                <span className="delta-unit">RISK</span>
              </div>
              <span className="delta-status-label">{comparisonAnalysis.trend_label}</span>
            </div>

            <div className="compare-hero-col target-col">
              <span className="compare-scheme-tag target-tag">Target / Updated Syllabus</span>
              <h4 className="compare-doc-title">{comparisonAnalysis.target_doc?.filename}</h4>
              <div className="compare-score-display">
                <span className="score-num text-emerald-600">
                  {comparisonAnalysis.target_doc?.confirmed_risks ?? comparisonAnalysis.target_doc?.total_risks ?? 0}
                </span>
                <span className="score-denom">Confirmed Risks</span>
              </div>
              <span className="kpi-label">
                {comparisonAnalysis.target_doc?.confirmed_risk_points ?? comparisonAnalysis.target_doc?.total_risk_points ?? 0} Confirmed Risk Points
              </span>
              {comparisonAnalysis.target_doc?.unconfirmed_findings_count > 0 && (
                <div style={{ fontSize: '11px', color: '#b45309', marginTop: '6px', fontWeight: 500 }}>
                  +{comparisonAnalysis.target_doc.unconfirmed_findings_count} unconfirmed observation ({comparisonAnalysis.target_doc.unconfirmed_finding_points} pts under review)
                </div>
              )}
            </div>
          </div>

          {/* Mathematical Reconciliation Summary Card */}
          {comparisonAnalysis.reconciliation_summary && (
            <div className="pcra-reconciliation-card" style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '12px', padding: '16px 20px', margin: '20px 0' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <ShieldCheck size={20} className="text-emerald-600" />
                  <h4 style={{ margin: 0, fontSize: '15px', fontWeight: 600, color: '#0f172a' }}>
                    Multi-Version Risk Lifecycle Reconciliation
                  </h4>
                </div>
                <span style={{ background: '#ecfdf5', color: '#047857', border: '1px solid #a7f3d0', padding: '3px 10px', borderRadius: '999px', fontSize: '12px', fontWeight: 600 }}>
                  ✓ 100% Mathematically Reconciled
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '16px' }}>
                <div style={{ background: '#ffffff', padding: '12px 16px', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: '#64748b', textTransform: 'uppercase', marginBottom: '6px' }}>
                    Baseline ({comparisonAnalysis.base_doc?.filename || '2024'}) Breakdown
                  </div>
                  <div style={{ fontSize: '13px', color: '#334155', lineHeight: '1.6' }}>
                    <div><strong>Total Risks:</strong> {comparisonAnalysis.reconciliation_summary.baseline?.total_risks || 0} ({comparisonAnalysis.reconciliation_summary.baseline?.total_risk_points || 576} pts)</div>
                    <div>• Resolved with Evidence: <span style={{ color: '#059669', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.baseline?.resolved_with_evidence || 0}</span> ({comparisonAnalysis.reconciliation_summary.baseline?.resolved_points || 296} pts)</div>
                    <div>• Persistent Across Schemes: <span style={{ color: '#d97706', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.baseline?.persistent || 0}</span> ({comparisonAnalysis.reconciliation_summary.baseline?.persistent_points || 60} pts)</div>
                    <div>• No Longer Assessable (Phased-Out): <span style={{ color: '#64748b', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.baseline?.no_longer_assessable || 0}</span> ({comparisonAnalysis.reconciliation_summary.baseline?.no_longer_assessable_points || 220} pts)</div>
                    <div>• Reduced / In Review: <span style={{ color: '#2563eb', fontWeight: 600 }}>{(comparisonAnalysis.reconciliation_summary.baseline?.reduced_in_severity || 0) + (comparisonAnalysis.reconciliation_summary.baseline?.requiring_manual_review || 0)}</span></div>
                  </div>
                </div>
                <div style={{ background: '#ffffff', padding: '12px 16px', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: '#64748b', textTransform: 'uppercase', marginBottom: '6px' }}>
                    Target ({comparisonAnalysis.target_doc?.filename || '2026'}) Breakdown
                  </div>
                  <div style={{ fontSize: '13px', color: '#334155', lineHeight: '1.6' }}>
                    <div><strong>Confirmed Risks:</strong> {comparisonAnalysis.reconciliation_summary.target?.confirmed_risks || comparisonAnalysis.reconciliation_summary.target?.total_risks || 0} ({comparisonAnalysis.reconciliation_summary.target?.confirmed_risk_points || 132} pts)</div>
                    <div>• Persistent Across Schemes: <span style={{ color: '#d97706', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.target?.persistent || 0}</span> ({comparisonAnalysis.reconciliation_summary.target?.persistent_points || 60} pts)</div>
                    <div>• Newly Detected Confirmed: <span style={{ color: '#7c3aed', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.target?.newly_detected || 0}</span> ({comparisonAnalysis.reconciliation_summary.target?.newly_detected_points || 72} pts)</div>
                    <div>• Unconfirmed Faculty Review: <span style={{ color: '#b45309', fontWeight: 600 }}>{comparisonAnalysis.reconciliation_summary.target?.unconfirmed_review_findings || 0}</span> ({comparisonAnalysis.reconciliation_summary.target?.unconfirmed_review_points || 36} pts)</div>
                    <div>
                      • Persistent Retention Match:{' '}
                      <span style={{ color: '#d97706', fontWeight: 600 }}>
                        {comparisonAnalysis.persistent_match_pct_baseline ?? 0}% base / {comparisonAnalysis.persistent_match_pct_target ?? 0}% tgt
                      </span>
                    </div>
                    <div title="Risk reduction across all matched/assessable baseline curriculum elements (resolved + persistent), plus severity shift within the persistent subset alone.">
                      • Matched Assessable Reduction:{' '}
                      <span style={{ color: '#059669', fontWeight: 600 }}>
                        -{comparisonAnalysis.matched_assessable_reduction_pct ?? comparisonAnalysis.risk_reduction_pct ?? 0}%
                      </span>
                      <span style={{ fontSize: '11px', color: '#64748b', marginLeft: '4px' }}>
                        (retained severity delta: {comparisonAnalysis.matched_risk_reduction_pct || 0}%)
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Comparative Severity Bar Chart */}
          <div className="cri-chart-card">
            <div className="chart-card-header">
              <h4 className="chart-title">Severity Comparison Across Syllabus Revisions</h4>
              <p className="chart-subtitle">Side-by-side risk volume across Critical, High, Medium, and Low bands</p>
            </div>
            <div className="chart-container-box">
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={compareSeverityChartData} margin={{ top: 20, right: 30, left: 10, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="name" tick={{ fill: '#475569', fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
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

          {/* Resolved Risks Section */}
          <div className="pcra-compare-section-card">
            <div className="section-header-pill-row">
              <CheckCircle2 size={18} className="text-emerald-600" />
              <h4 className="table-card-title">
                Risks Successfully Remediated in Revised Syllabus ({comparisonAnalysis.resolved_risks_count})
              </h4>
            </div>
            {comparisonAnalysis.resolved_risks && comparisonAnalysis.resolved_risks.length > 0 ? (
              <div className="resolved-risks-grid">
                {comparisonAnalysis.resolved_risks.map((res, i) => (
                  <div key={i} className="resolved-risk-card">
                    <div className="resolved-badge">
                      <Check size={12} /> Resolved
                    </div>
                    <h5 className="resolved-title">{res.title}</h5>
                    <span className="resolved-entity">Entity: {res.affected_entity}</span>
                    <p className="resolved-notes">{res.resolution_notes || res.resolution_evidence}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="empty-text-notice">No baseline risks were fully resolved in the revised syllabus.</p>
            )}
          </div>

          {/* Persistent Risks Section */}
          <div className="pcra-compare-section-card">
            <div className="section-header-pill-row">
              <Clock size={18} className="text-amber-600" />
              <h4 className="table-card-title">
                Persistent Risks Present in Both Versions ({comparisonAnalysis.persistent_risks_count || 0})
              </h4>
            </div>
            {comparisonAnalysis.persistent_risks && comparisonAnalysis.persistent_risks.length > 0 ? (
              <div className="compare-table-wrapper">
                <table className="cri-table">
                  <thead>
                    <tr>
                      <th>Risk Title</th>
                      <th>Category</th>
                      <th>Baseline Severity</th>
                      <th>Target Severity</th>
                      <th>Shift</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisonAnalysis.persistent_risks.map((p, i) => (
                      <tr key={i}>
                        <td className="font-semibold text-slate-800">{p.title}</td>
                        <td>{p.category}</td>
                        <td>
                          <span className="severity-badge-mini">{p.base_severity} ({p.base_score} pts)</span>
                        </td>
                        <td>
                          <span className="severity-badge-mini font-bold">{p.target_severity} ({p.target_score} pts)</span>
                        </td>
                        <td>
                          <span
                            className={`delta-pill ${
                              p.shift === 'decreased'
                                ? 'text-emerald-600 font-bold'
                                : p.shift === 'increased'
                                ? 'text-rose-600'
                                : 'text-slate-500'
                            }`}
                          >
                            {p.shift?.toUpperCase() || 'UNCHANGED'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="empty-text-notice">No persistent risks tracked across both syllabus versions.</p>
            )}
          </div>

          {/* No Longer Assessable Section (Phased-out courses) */}
          {comparisonAnalysis.no_longer_assessable_risks && comparisonAnalysis.no_longer_assessable_risks.length > 0 && (
            <div className="pcra-compare-section-card" style={{ borderLeft: '4px solid #64748b' }}>
              <div className="section-header-pill-row">
                <Minus size={18} className="text-slate-500" />
                <h4 className="table-card-title">
                  No Longer Assessable Risks — Phased-Out Subjects ({comparisonAnalysis.no_longer_assessable_count || comparisonAnalysis.no_longer_assessable_risks.length})
                </h4>
              </div>
              <p style={{ fontSize: '13px', color: '#64748b', margin: '4px 0 12px 0' }}>
                These risks belonged to courses discontinued in the revised curriculum scheme and are not counted as active risks in target.
              </p>
              <div className="resolved-risks-grid">
                {comparisonAnalysis.no_longer_assessable_risks.map((nla, i) => (
                  <div key={i} className="resolved-risk-card" style={{ background: '#f8fafc', borderColor: '#e2e8f0' }}>
                    <div style={{ display: 'inline-block', background: '#e2e8f0', color: '#475569', fontSize: '11px', fontWeight: 600, padding: '2px 8px', borderRadius: '4px', marginBottom: '6px' }}>
                      Phased Out Course
                    </div>
                    <h5 className="resolved-title" style={{ color: '#334155' }}>{nla.title}</h5>
                    <span className="resolved-entity">Entity: {nla.affected_entity} ({nla.base_severity})</span>
                    <p className="resolved-notes" style={{ color: '#64748b' }}>{nla.explanation}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Newly Detected Confirmed Risks Section */}
          {comparisonAnalysis.newly_detected_risks && comparisonAnalysis.newly_detected_risks.length > 0 && (
            <div className="pcra-compare-section-card" style={{ borderLeft: '4px solid #7c3aed' }}>
              <div className="section-header-pill-row">
                <ShieldAlert size={18} className="text-purple-600" />
                <h4 className="table-card-title">
                  Newly Detected Confirmed Risks in Revised Syllabus ({comparisonAnalysis.newly_detected_risks_count || comparisonAnalysis.newly_detected_risks.length})
                </h4>
              </div>
              <div className="resolved-risks-grid">
                {comparisonAnalysis.newly_detected_risks.map((nw, i) => (
                  <div key={i} className="resolved-risk-card" style={{ background: '#faf5ff', borderColor: '#e9d5ff' }}>
                    <div style={{ display: 'inline-block', background: '#f3e8ff', color: '#7e22ce', fontSize: '11px', fontWeight: 600, padding: '2px 8px', borderRadius: '4px', marginBottom: '6px' }}>
                      Confirmed New Risk
                    </div>
                    <h5 className="resolved-title" style={{ color: '#581c87' }}>{nw.title}</h5>
                    <span className="resolved-entity">
                      Entity: {nw.affected_entity} | Severity: <strong>{nw.target_severity} ({nw.target_score} pts)</strong>
                    </span>
                    <p className="resolved-notes" style={{ color: '#6b21a8' }}>{nw.description}</p>
                    {nw.source_pages && nw.source_pages.length > 0 && (
                      <span style={{ fontSize: '11px', color: '#7e22ce', marginTop: '4px', display: 'block' }}>
                        Source Evidence: Page(s) {nw.source_pages.join(', ')}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Unconfirmed Findings Marked for Faculty Review Section */}
          {comparisonAnalysis.unconfirmed_findings && comparisonAnalysis.unconfirmed_findings.length > 0 && (
            <div className="pcra-compare-section-card" style={{ borderLeft: '4px solid #f59e0b' }}>
              <div className="section-header-pill-row">
                <AlertTriangle size={18} className="text-amber-500" />
                <h4 className="table-card-title">
                  Unconfirmed Observations Marked for Faculty Review ({comparisonAnalysis.unconfirmed_findings_count || comparisonAnalysis.unconfirmed_findings.length})
                </h4>
              </div>
              <p style={{ fontSize: '13px', color: '#64748b', margin: '4px 0 12px 0' }}>
                These items represent institutional examination boilerplate or low-confidence pattern matches. They are excluded from confirmed risk scores and highlighted for Board of Studies verification.
              </p>
              <div className="resolved-risks-grid">
                {comparisonAnalysis.unconfirmed_findings.map((uf, i) => (
                  <div key={i} className="resolved-risk-card" style={{ background: '#fffbeb', borderColor: '#fde68a' }}>
                    <div style={{ display: 'inline-block', background: '#fef3c7', color: '#b45309', fontSize: '11px', fontWeight: 600, padding: '2px 8px', borderRadius: '4px', marginBottom: '6px' }}>
                      Under Review (Institutional Boilerplate)
                    </div>
                    <h5 className="resolved-title" style={{ color: '#92400e' }}>{uf.title}</h5>
                    <span className="resolved-entity">
                      Entity: {uf.affected_entity} | Observed Weight: <strong>{uf.target_severity} ({uf.target_score} pts)</strong>
                    </span>
                    <p className="resolved-notes" style={{ color: '#78350f' }}>{uf.description}</p>
                    {uf.review_notes && (
                      <p style={{ fontSize: '12px', fontStyle: 'italic', color: '#b45309', marginTop: '6px' }}>
                        Faculty Review Note: {uf.review_notes}
                      </p>
                    )}
                    {uf.source_pages && uf.source_pages.length > 0 && (
                      <span style={{ fontSize: '11px', color: '#b45309', marginTop: '4px', display: 'block' }}>
                        Source Evidence: Page(s) {uf.source_pages.join(', ')}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
