import React, { useState, useEffect, useMemo, useCallback } from 'react';
import {
  LayoutDashboard,
  GitCompare,
  Award,
  ShieldAlert,
  GraduationCap,
  RefreshCw,
  ArrowRight,
  ArrowUpRight,
  TrendingUp,
  TrendingDown,
  Minus,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  BookOpen,
  FileText,
  Layers,
  Target,
  ShieldCheck,
  Info,
  Clock,
  FileDown,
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
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
} from 'recharts';
import {
  fetchIntegratedOverview,
  runIntegratedAnalytics,
  fetchComparison,
} from '../services/api.js';

const STATUS_BADGE_MAP = {
  complete: { label: 'Analyzed', bg: '#ecfdf5', color: '#047857', border: '#a7f3d0' },
  partial: { label: 'Partial Data', bg: '#fffbeb', color: '#b45309', border: '#fde68a' },
  not_analyzed: { label: 'Analysis Required', bg: '#f1f5f9', color: '#475569', border: '#cbd5e1' },
  unstructured: { label: 'Structuring Required', bg: '#fef2f2', color: '#b91c1c', border: '#fecaca' },
};

const SEVERITY_BADGE_COLORS = {
  Critical: { bg: '#fef2f2', color: '#b91c1c', border: '#fecaca' },
  High: { bg: '#fff7ed', color: '#c2410c', border: '#fed7aa' },
  Medium: { bg: '#fffbeb', color: '#b45309', border: '#fde68a' },
  Low: { bg: '#eff6ff', color: '#1d4ed8', border: '#bfdbfe' },
};

function formatDelta(val, suffix = '', invertGood = false) {
  if (val === null || val === undefined) return null;
  const sign = val > 0 ? '+' : '';
  let tone = 'neutral';
  if (val > 0) tone = invertGood ? 'negative' : 'positive';
  else if (val < 0) tone = invertGood ? 'positive' : 'negative';
  return { text: `${sign}${val}${suffix}`, tone };
}

function StatusPill({ status }) {
  const cfg = STATUS_BADGE_MAP[status] || STATUS_BADGE_MAP.not_analyzed;
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.25rem',
        padding: '0.2rem 0.625rem',
        borderRadius: '999px',
        fontSize: '0.75rem',
        fontWeight: 600,
        backgroundColor: cfg.bg,
        color: cfg.color,
        border: `1px solid ${cfg.border}`,
      }}
    >
      {status === 'complete' ? (
        <CheckCircle2 size={12} />
      ) : status === 'partial' ? (
        <Clock size={12} />
      ) : (
        <AlertCircle size={12} />
      )}
      {cfg.label}
    </span>
  );
}

function ModuleUnavailableBox({ moduleName, message, onRunMissing, isRunning, disabled }) {
  return (
    <div className="integrated-empty-module">
      <AlertCircle size={28} style={{ color: '#64748b' }} />
      <div>
        <h4 style={{ margin: '0 0 0.25rem', fontSize: '0.95rem', fontWeight: 700, color: '#0f172a' }}>
          {moduleName} — Analysis Required
        </h4>
        <p style={{ margin: 0, fontSize: '0.85rem', color: '#64748b' }}>
          {message || `Run integrated evaluation to generate ${moduleName} results for the selected syllabi.`}
        </p>
      </div>
      {onRunMissing && (
        <button
          className="btn btn-primary btn-sm"
          onClick={onRunMissing}
          disabled={isRunning || disabled}
        >
          <RefreshCw size={14} className={isRunning ? 'spinner-icon' : ''} />
          <span>{isRunning ? 'Running...' : 'Run Missing Analyses'}</span>
        </button>
      )}
    </div>
  );
}

export default function IntegratedAnalyticsDashboard({
  documents = [],
  baseDocId = '',
  targetDocId = '',
  onChangeBaseDoc = null,
  onChangeTargetDoc = null,
  onNavigateModule = null,
  onComparisonSynced = null,
}) {
  const successfulDocs = useMemo(
    () => documents.filter((d) => d.success),
    [documents]
  );
  const structuredDocs = useMemo(
    () => documents.filter((d) => d.success && d.structured_data),
    [documents]
  );

  const [localBaseId, setLocalBaseId] = useState(
    baseDocId || structuredDocs[0]?.doc_id || successfulDocs[0]?.doc_id || ''
  );
  const [localTargetId, setLocalTargetId] = useState(
    targetDocId || structuredDocs[1]?.doc_id || successfulDocs[1]?.doc_id || ''
  );

  const [overview, setOverview] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isRunningAnalysis, setIsRunningAnalysis] = useState(false);
  const [error, setError] = useState(null);

  // Sync parent doc IDs into local state when changed externally
  useEffect(() => {
    if (baseDocId && baseDocId !== localBaseId) {
      setLocalBaseId(baseDocId);
    } else if (!localBaseId && structuredDocs[0]) {
      setLocalBaseId(structuredDocs[0].doc_id);
    }
  }, [baseDocId, structuredDocs]);

  useEffect(() => {
    if (targetDocId && targetDocId !== localTargetId) {
      setLocalTargetId(targetDocId);
    } else if (!localTargetId && structuredDocs[1]) {
      setLocalTargetId(structuredDocs[1].doc_id);
    }
  }, [targetDocId, structuredDocs]);

  const handleBaseChange = (id) => {
    setLocalBaseId(id);
    if (onChangeBaseDoc) onChangeBaseDoc(id);
  };

  const handleTargetChange = (id) => {
    setLocalTargetId(id);
    if (onChangeTargetDoc) onChangeTargetDoc(id);
  };

  const loadOverview = useCallback(async () => {
    if (!localBaseId || !localTargetId || localBaseId === localTargetId) {
      setOverview(null);
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchIntegratedOverview(localBaseId, localTargetId);
      setOverview(data);
    } catch (err) {
      setError(err.message || 'Failed to load integrated curriculum analytics overview.');
    } finally {
      setIsLoading(false);
    }
  }, [localBaseId, localTargetId]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleRunCompareAnalyze = async (forceRefresh = false) => {
    if (!localBaseId || !localTargetId || localBaseId === localTargetId) {
      setError('Please select two distinct structured syllabus documents to compare and analyze.');
      return;
    }
    setIsRunningAnalysis(true);
    setError(null);
    try {
      const data = await runIntegratedAnalytics(localBaseId, localTargetId, forceRefresh);
      setOverview(data);

      // Sync Stage 5 comparison object up to parent workspace if newly created
      if (data?.stage5_semantic_comparison?.comparison_id && onComparisonSynced) {
        try {
          const fullComp = await fetchComparison(data.stage5_semantic_comparison.comparison_id);
          onComparisonSynced(fullComp);
        } catch {
          // Non-fatal sync
        }
      }
    } catch (err) {
      setError(err.message || 'Integrated curriculum evaluation failed.');
    } finally {
      setIsRunningAnalysis(false);
    }
  };

  const handleOpenStage5Workspace = async () => {
    const compId = overview?.stage5_semantic_comparison?.comparison_id;
    if (compId && onComparisonSynced) {
      try {
        const fullComp = await fetchComparison(compId);
        onComparisonSynced(fullComp);
      } catch {
        // Ignore if parent already holds it
      }
    }
    if (onNavigateModule) onNavigateModule('comparison');
  };

  // Derived data from overview
  const baseDocMeta = overview?.documents?.baseline;
  const targetDocMeta = overview?.documents?.target;
  const kpis = overview?.kpis;
  const s5 = overview?.stage5_semantic_comparison;
  const s6 = overview?.stage6_cri;
  const s7 = overview?.stage7_pcra;
  const s8 = overview?.stage8_blooms;
  const evolution = overview?.curriculum_evolution;
  const avail = overview?.data_availability || {};

  // Chart Data: Stage 6 CRI Radar
  const criRadarData = useMemo(() => {
    if (!s6?.available || !s6.dimensions_comparison) return [];
    const baseLabel = baseDocMeta?.scheme_label || 'Baseline';
    const targetLabel = targetDocMeta?.scheme_label || 'Target';
    return s6.dimensions_comparison.map((d) => ({
      dimension: d.name.replace(' and ', ' & ').replace('Curriculum ', ''),
      [baseLabel]: d.base_score ?? 0,
      [targetLabel]: d.target_score ?? 0,
      hasBase: d.base_score !== null && d.base_score !== undefined,
      hasTarget: d.target_score !== null && d.target_score !== undefined,
    }));
  }, [s6, baseDocMeta, targetDocMeta]);

  // Chart Data: Stage 8 LOTS vs HOTS
  const lotsHotsChartData = useMemo(() => {
    if (!s8?.available) return [];
    const rows = [];
    if (s8.baseline) {
      rows.push({
        version: baseDocMeta?.scheme_label || 'Baseline',
        LOTS: s8.baseline.lots_percentage,
        HOTS: s8.baseline.hots_percentage,
      });
    }
    if (s8.target) {
      rows.push({
        version: targetDocMeta?.scheme_label || 'Target',
        LOTS: s8.target.lots_percentage,
        HOTS: s8.target.hots_percentage,
      });
    }
    return rows;
  }, [s8, baseDocMeta, targetDocMeta]);

  const baseSchemeName = baseDocMeta?.scheme_label || 'Baseline';
  const targetSchemeName = targetDocMeta?.scheme_label || 'Target';
  const canAnalyzeBoth =
    localBaseId &&
    localTargetId &&
    localBaseId !== localTargetId &&
    structuredDocs.some((d) => d.doc_id === localBaseId) &&
    structuredDocs.some((d) => d.doc_id === localTargetId);

  return (
    <div className="integrated-dashboard-container" id="integrated-analytics-dashboard">
      {/* =====================================================================
          TOP HEADER & SELECTOR CONTROL PANEL
         ===================================================================== */}
      <div className="cri-dashboard-header">
        <div className="cri-header-info">
          <div className="cri-badge-row">
            <span className="badge badge-primary">
              <LayoutDashboard size={13} /> Integrated Curriculum Analytics Dashboard
            </span>
            {overview?.overall_status && <StatusPill status={overview.overall_status} />}
          </div>
          <h2 className="cri-dashboard-title">Integrated Curriculum Intelligence Overview</h2>
          <p className="cri-dashboard-subtitle">
            Consolidated executive view uniting Semantic Syllabus Comparison, Curriculum Readiness Index (CRI),
            Predictive Curriculum Risk Assessment (PCRA), and Bloom&apos;s Taxonomy Outcome Evaluation.
          </p>
        </div>

        <div className="cri-header-actions">
          <button
            className="btn btn-primary btn-sm"
            onClick={() => handleRunCompareAnalyze(false)}
            disabled={isRunningAnalysis || !canAnalyzeBoth}
            title={
              !canAnalyzeBoth
                ? 'Select two distinct structured syllabus documents to run integrated analysis'
                : 'Execute any missing module evaluations for the selected syllabus pair'
            }
          >
            <RefreshCw size={14} className={isRunningAnalysis ? 'spinner-icon' : ''} />
            <span>
              {isRunningAnalysis
                ? 'Evaluating Modules...'
                : overview?.overall_status === 'complete'
                ? 'Re-Sync / Compare'
                : 'Compare / Analyze'}
            </span>
          </button>

          {overview?.overall_status === 'complete' && (
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => handleRunCompareAnalyze(true)}
              disabled={isRunningAnalysis || !canAnalyzeBoth}
              title="Force fresh re-evaluation across all modules"
            >
              <RefreshCw size={14} />
              <span>Refresh All</span>
            </button>
          )}

          {onNavigateModule && (
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigateModule('reports')}
              title="Export module evaluations into a comprehensive academic PDF report"
            >
              <FileDown size={14} />
              <span>Export PDF Report</span>
            </button>
          )}
        </div>
      </div>

      {/* Document Pair Selector & Module Availability Bar */}
      <div className="integrated-control-card">
        <div className="integrated-selectors-row">
          <div className="integrated-select-group">
            <label htmlFor="integrated-base-select">Baseline Syllabus (v1)</label>
            <select
              id="integrated-base-select"
              className="cri-select-input"
              value={localBaseId}
              onChange={(e) => handleBaseChange(e.target.value)}
            >
              {successfulDocs.length === 0 && <option value="">No uploaded documents</option>}
              {successfulDocs.map((doc) => (
                <option key={`int-base-${doc.doc_id}`} value={doc.doc_id}>
                  {doc.filename} {doc.structured_data ? `(${doc.structured_data.subjects?.length || 0} subjects)` : '(Unstructured)'}
                </option>
              ))}
            </select>
            {baseDocMeta && (
              <div className="integrated-doc-meta-chip">
                <FileText size={12} />
                <span>
                  <strong>{baseDocMeta.scheme_label}</strong> • {baseDocMeta.filename} ({baseDocMeta.total_pages || '?'} pages)
                </span>
              </div>
            )}
          </div>

          <div className="integrated-arrow-sep">
            <ArrowRight size={20} />
          </div>

          <div className="integrated-select-group">
            <label htmlFor="integrated-target-select">Target Syllabus (v2)</label>
            <select
              id="integrated-target-select"
              className="cri-select-input"
              value={localTargetId}
              onChange={(e) => handleTargetChange(e.target.value)}
            >
              {successfulDocs.length === 0 && <option value="">No uploaded documents</option>}
              {successfulDocs.map((doc) => (
                <option key={`int-target-${doc.doc_id}`} value={doc.doc_id}>
                  {doc.filename} {doc.structured_data ? `(${doc.structured_data.subjects?.length || 0} subjects)` : '(Unstructured)'}
                </option>
              ))}
            </select>
            {targetDocMeta && (
              <div className="integrated-doc-meta-chip target">
                <FileText size={12} />
                <span>
                  <strong>{targetDocMeta.scheme_label}</strong> • {targetDocMeta.filename} ({targetDocMeta.total_pages || '?'} pages)
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Data Availability Matrix */}
        {overview && (
          <div className="integrated-availability-strip">
            <span className="avail-strip-label">Module Data Status:</span>
            <div className="avail-item">
              <span>Semantic Comparison:</span>
              <StatusPill status={avail.stage5_semantic_comparison} />
            </div>
            <div className="avail-item">
              <span>CRI Readiness:</span>
              <StatusPill status={avail.stage6_cri} />
            </div>
            <div className="avail-item">
              <span>PCRA Risk:</span>
              <StatusPill status={avail.stage7_pcra} />
            </div>
            <div className="avail-item">
              <span>Bloom&apos;s Taxonomy:</span>
              <StatusPill status={avail.stage8_blooms} />
            </div>
          </div>
        )}
      </div>

      {/* Warning if distinct documents not selected */}
      {(!localBaseId || !localTargetId || localBaseId === localTargetId) && (
        <div className="integrated-alert warning">
          <AlertTriangle size={18} />
          <span>
            Please select two distinct structured syllabus documents (Baseline and Target) above to inspect the consolidated analytics overview.
          </span>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="integrated-alert error">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* Loading State */}
      {(isLoading || isRunningAnalysis) && !overview && (
        <div className="cri-loading-state">
          <RefreshCw size={32} className="spinner-icon" style={{ color: '#2563eb' }} />
          <p style={{ margin: 0, fontWeight: 600 }}>
            {isRunningAnalysis
              ? 'Running missing curriculum module evaluations...'
              : 'Loading consolidated curriculum analytics...'}
          </p>
        </div>
      )}

      {/* =====================================================================
          MAIN CONSOLIDATED DASHBOARD CONTENT
         ===================================================================== */}
      {overview && (
        <>
          {/* -----------------------------------------------------------------
              SECTION 3: 8 KEY PERFORMANCE INDICATORS (KPIs)
             ----------------------------------------------------------------- */}
          <div className="integrated-section">
            <div className="integrated-section-header">
              <div>
                <h3 className="integrated-section-title">Executive Curriculum KPIs</h3>
                <p className="integrated-section-subtitle">
                  Direct cross-module indicators retrieved from structured syllabi and persisted analyses
                </p>
              </div>
            </div>

            <div className="integrated-kpi-grid">
              {/* KPI 1: Total Subjects */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Total Subjects</span>
                  <BookOpen size={17} className="kpi-icon blue" />
                </div>
                {kpis.total_subjects.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.total_subjects.base} <span className="kpi-arrow">→</span> {kpis.total_subjects.target}
                    </div>
                    <div className="kpi-sub-row">
                      <span className={`kpi-delta-pill ${kpis.total_subjects.delta >= 0 ? 'positive' : 'negative'}`}>
                        {kpis.total_subjects.delta >= 0 ? `+${kpis.total_subjects.delta}` : kpis.total_subjects.delta} subjects
                      </span>
                      <span className="kpi-hint">{baseSchemeName} vs {targetSchemeName}</span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">Structuring Required</div>
                )}
              </div>

              {/* KPI 2: Total Course Outcomes */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Total Course Outcomes</span>
                  <Target size={17} className="kpi-icon indigo" />
                </div>
                {kpis.total_course_outcomes.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.total_course_outcomes.base} <span className="kpi-arrow">→</span> {kpis.total_course_outcomes.target}
                    </div>
                    <div className="kpi-sub-row">
                      <span className={`kpi-delta-pill ${kpis.total_course_outcomes.delta >= 0 ? 'positive' : 'negative'}`}>
                        {kpis.total_course_outcomes.delta >= 0 ? `+${kpis.total_course_outcomes.delta}` : kpis.total_course_outcomes.delta} COs
                      </span>
                      <span className="kpi-hint">OBE statement coverage</span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">Structuring Required</div>
                )}
              </div>

              {/* KPI 3: Total Topics */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Total Topics</span>
                  <Layers size={17} className="kpi-icon blue" />
                </div>
                {kpis.total_topics.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.total_topics.base} <span className="kpi-arrow">→</span> {kpis.total_topics.target}
                    </div>
                    <div className="kpi-sub-row">
                      <span className={`kpi-delta-pill ${kpis.total_topics.delta >= 0 ? 'positive' : 'negative'}`}>
                        {kpis.total_topics.delta >= 0 ? `+${kpis.total_topics.delta}` : kpis.total_topics.delta} topics
                      </span>
                      <span className="kpi-hint">Extracted across all units</span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">Structuring Required</div>
                )}
              </div>

              {/* KPI 4: Semantic Topic Changes */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Semantic Topic Changes</span>
                  <GitCompare size={17} className="kpi-icon indigo" />
                </div>
                {kpis.semantic_topic_changes.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.semantic_topic_changes.total_changed}
                      <span className="kpi-denom"> / {kpis.semantic_topic_changes.total_topics_analyzed}</span>
                    </div>
                    <div className="kpi-sub-row">
                      <span className="kpi-delta-pill neutral">
                        +{kpis.semantic_topic_changes.added} added • -{kpis.semantic_topic_changes.removed} removed
                      </span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">Semantic Analysis Required</div>
                )}
              </div>

              {/* KPI 5: Curriculum Readiness Index (CRI) */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Curriculum Readiness Index</span>
                  <Award size={17} className="kpi-icon blue" />
                </div>
                {kpis.curriculum_readiness_index.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.curriculum_readiness_index.base_score !== null ? kpis.curriculum_readiness_index.base_score : 'N/A'}
                      <span className="kpi-arrow">→</span>
                      {kpis.curriculum_readiness_index.target_score !== null ? kpis.curriculum_readiness_index.target_score : 'N/A'}
                    </div>
                    <div className="kpi-sub-row">
                      {kpis.curriculum_readiness_index.delta !== null ? (
                        <span
                          className={`kpi-delta-pill ${
                            kpis.curriculum_readiness_index.delta >= 0 ? 'positive' : 'negative'
                          }`}
                        >
                          {kpis.curriculum_readiness_index.delta >= 0
                            ? `+${kpis.curriculum_readiness_index.delta}`
                            : kpis.curriculum_readiness_index.delta}{' '}
                          pts
                        </span>
                      ) : (
                        <span className="kpi-delta-pill neutral">Partial CRI Data</span>
                      )}
                      <span className="kpi-hint">
                        {kpis.curriculum_readiness_index.target_band || kpis.curriculum_readiness_index.base_band || ''}
                      </span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">CRI Analysis Required</div>
                )}
              </div>

              {/* KPI 6: Total Identified Risks */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">Total Identified Risks</span>
                  <ShieldAlert size={17} className="kpi-icon amber" />
                </div>
                {kpis.total_identified_risks.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.total_identified_risks.base_count !== null ? kpis.total_identified_risks.base_count : 'N/A'}
                      <span className="kpi-arrow">→</span>
                      {kpis.total_identified_risks.target_confirmed_count !== null
                        ? kpis.total_identified_risks.target_confirmed_count
                        : 'N/A'}
                    </div>
                    <div className="kpi-sub-row">
                      {kpis.total_identified_risks.reduction_pct !== null ? (
                        <span
                          className={`kpi-delta-pill ${
                            kpis.total_identified_risks.reduction_pct >= 0 ? 'positive' : 'negative'
                          }`}
                        >
                          -{kpis.total_identified_risks.reduction_pct}% risk pts ({kpis.total_identified_risks.resolved_count} resolved)
                        </span>
                      ) : (
                        <span className="kpi-delta-pill neutral">
                          {kpis.total_identified_risks.base_points ?? '?'} → {kpis.total_identified_risks.target_confirmed_points ?? '?'} pts
                        </span>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">PCRA Analysis Required</div>
                )}
              </div>

              {/* KPI 7: High and Critical Risks */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">High & Critical Risks</span>
                  <AlertTriangle size={17} className="kpi-icon red" />
                </div>
                {kpis.high_and_critical_risks.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.high_and_critical_risks.base_total !== null ? kpis.high_and_critical_risks.base_total : 'N/A'}
                      <span className="kpi-arrow">→</span>
                      {kpis.high_and_critical_risks.target_total !== null ? kpis.high_and_critical_risks.target_total : 'N/A'}
                    </div>
                    <div className="kpi-sub-row">
                      {kpis.high_and_critical_risks.delta !== null ? (
                        <span
                          className={`kpi-delta-pill ${
                            kpis.high_and_critical_risks.delta <= 0 ? 'positive' : 'negative'
                          }`}
                        >
                          {kpis.high_and_critical_risks.delta > 0
                            ? `+${kpis.high_and_critical_risks.delta}`
                            : kpis.high_and_critical_risks.delta}{' '}
                          severe risks
                        </span>
                      ) : (
                        <span className="kpi-delta-pill neutral">Partial PCRA Data</span>
                      )}
                      <span className="kpi-hint">
                        Target: {kpis.high_and_critical_risks.target_critical ?? 0} Crit / {kpis.high_and_critical_risks.target_high ?? 0} High
                      </span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">PCRA Analysis Required</div>
                )}
              </div>

              {/* KPI 8: HOTS Percentage */}
              <div className="integrated-kpi-card">
                <div className="kpi-top">
                  <span className="kpi-name">HOTS Percentage (L3–L6)</span>
                  <GraduationCap size={17} className="kpi-icon indigo" />
                </div>
                {kpis.hots_percentage.available ? (
                  <>
                    <div className="kpi-main-val">
                      {kpis.hots_percentage.base_pct !== null ? `${kpis.hots_percentage.base_pct}%` : 'N/A'}
                      <span className="kpi-arrow">→</span>
                      {kpis.hots_percentage.target_pct !== null ? `${kpis.hots_percentage.target_pct}%` : 'N/A'}
                    </div>
                    <div className="kpi-sub-row">
                      {kpis.hots_percentage.delta_pct !== null ? (
                        <span
                          className={`kpi-delta-pill ${
                            kpis.hots_percentage.delta_pct >= 0 ? 'positive' : 'negative'
                          }`}
                        >
                          {kpis.hots_percentage.delta_pct >= 0
                            ? `+${kpis.hots_percentage.delta_pct}`
                            : kpis.hots_percentage.delta_pct}
                          % pts
                        </span>
                      ) : (
                        <span className="kpi-delta-pill neutral">Partial Bloom's Data</span>
                      )}
                      <span className="kpi-hint">
                        {kpis.hots_percentage.target_hots_count ?? '?'}/{kpis.hots_percentage.target_total_cos ?? '?'} COs
                      </span>
                    </div>
                  </>
                ) : (
                  <div className="kpi-unavailable">Bloom&apos;s Analysis Required</div>
                )}
              </div>
            </div>
          </div>

          {/* -----------------------------------------------------------------
              SECTION 4: SEMANTIC COMPARISON OVERVIEW
             ----------------------------------------------------------------- */}
          <div className="integrated-section">
            <div className="integrated-section-header">
              <div>
                <div className="integrated-stage-tag">Semantic Syllabus Comparison Engine</div>
                <h3 className="integrated-section-title">Semantic Alignment & Topic Evolution Overview</h3>
              </div>
              {onNavigateModule && (
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={handleOpenStage5Workspace}
                  disabled={!s5?.available}
                  title={s5?.available ? 'Open detailed Semantic Comparison workspace' : 'Run Semantic Comparison analysis first'}
                >
                  <span>Open Semantic Comparison Workspace</span>
                  <ArrowUpRight size={14} />
                </button>
              )}
            </div>

            {!s5?.available ? (
              <ModuleUnavailableBox
                moduleName="Semantic Syllabus Comparison"
                message={s5?.message}
                onRunMissing={() => handleRunCompareAnalyze(false)}
                isRunning={isRunningAnalysis}
                disabled={!canAnalyzeBoth}
              />
            ) : (
              <div className="integrated-stage-body">
                {/* Summary Stat Strip */}
                <div className="integrated-mini-stats-grid">
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Aligned Subjects</span>
                    <span className="mini-stat-val blue">{s5.statistics.aligned_subjects_count}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Newly Introduced</span>
                    <span className="mini-stat-val green">+{s5.statistics.added_subjects_count}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Phased-Out Subjects</span>
                    <span className="mini-stat-val red">-{s5.statistics.removed_subjects_count}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Unchanged Topics</span>
                    <span className="mini-stat-val green">{s5.statistics.unchanged_topics}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Modified Topics</span>
                    <span className="mini-stat-val amber">{s5.statistics.modified_topics}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Added Topics</span>
                    <span className="mini-stat-val blue">{s5.statistics.added_topics}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Removed Topics</span>
                    <span className="mini-stat-val red">{s5.statistics.removed_topics}</span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Manual Review Needed</span>
                    <span className="mini-stat-val indigo">{s5.statistics.needs_review_topics}</span>
                  </div>
                </div>

                {/* Chart + Canonical Subject Alignment Table */}
                <div className="integrated-two-col">
                  <div className="integrated-panel">
                    <h4 className="panel-title">Topic Semantic Classification Distribution</h4>
                    <p className="panel-subtitle">
                      Breakdown of {s5.statistics.total_topics_analyzed} evaluated syllabus topics
                    </p>
                    <div style={{ width: '100%', height: 260 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={s5.topic_distribution_chart} margin={{ top: 15, right: 16, left: 0, bottom: 10 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                          <XAxis dataKey="category" tick={{ fill: '#475569', fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                          <Bar dataKey="count" name="Topics" radius={[6, 6, 0, 0]}>
                            {s5.topic_distribution_chart.map((entry, idx) => (
                              <Cell key={`s5-cell-${idx}`} fill={entry.color} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="integrated-panel">
                    <h4 className="panel-title">Canonical Subject Alignment Summary</h4>
                    <p className="panel-subtitle">
                      Verified subject crosswalks alongside added and phased-out courses
                    </p>

                    {s5.aligned_subjects.length > 0 ? (
                      <div className="integrated-table-wrap">
                        <table className="integrated-table">
                          <thead>
                            <tr>
                              <th>Canonical Crosswalk</th>
                              <th>Method</th>
                              <th>Confidence</th>
                              <th>Topic Breakdown</th>
                            </tr>
                          </thead>
                          <tbody>
                            {s5.aligned_subjects.map((pair, idx) => (
                              <tr key={`align-${idx}`}>
                                <td>
                                  <div style={{ fontWeight: 700, color: '#0f172a' }}>
                                    {pair.base_subject_code} → {pair.target_subject_code}
                                  </div>
                                  <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                                    {pair.target_subject_title || pair.base_subject_title}
                                  </div>
                                </td>
                                <td>
                                  <span className="code-pill">{pair.alignment_method}</span>
                                </td>
                                <td style={{ fontWeight: 600 }}>
                                  {pair.alignment_confidence !== null && pair.alignment_confidence !== undefined
                                    ? `${Math.round(pair.alignment_confidence * 100)}%`
                                    : 'Verified'}
                                </td>
                                <td style={{ fontSize: '0.78rem', color: '#334155' }}>
                                  {pair.unchanged_topics} unchanged, {pair.modified_topics} modified, +{pair.added_topics} added, -{pair.removed_topics} removed
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p style={{ fontSize: '0.85rem', color: '#64748b' }}>
                        No direct aligned subjects found between these two syllabus versions.
                      </p>
                    )}

                    {/* Added & Phased-out Subject Chips */}
                    <div className="integrated-subject-chips-row">
                      {s5.newly_introduced_subjects?.length > 0 && (
                        <div>
                          <div className="chip-group-label">Newly Introduced ({s5.newly_introduced_subjects.length})</div>
                          <div className="chip-list">
                            {s5.newly_introduced_subjects.map((sub, i) => (
                              <span key={`add-sub-${i}`} className="subject-chip added">
                                +{sub.subject_code}: {sub.subject_title}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {s5.phased_out_subjects?.length > 0 && (
                        <div>
                          <div className="chip-group-label">Phased Out ({s5.phased_out_subjects.length})</div>
                          <div className="chip-list">
                            {s5.phased_out_subjects.map((sub, i) => (
                              <span key={`rem-sub-${i}`} className="subject-chip removed">
                                -{sub.subject_code}: {sub.subject_title}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* -----------------------------------------------------------------
              SECTION 5: CURRICULUM READINESS OVERVIEW – STAGE 6 (CRI)
             ----------------------------------------------------------------- */}
          <div className="integrated-section">
            <div className="integrated-section-header">
              <div>
                <div className="integrated-stage-tag">Curriculum Readiness Index (CRI)</div>
                <h3 className="integrated-section-title">Six-Dimension Curriculum Readiness Comparison</h3>
              </div>
              {onNavigateModule && (
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigateModule('cri')}
                >
                  <span>Open Detailed CRI Dashboard</span>
                  <ArrowUpRight size={14} />
                </button>
              )}
            </div>

            {!s6?.available ? (
              <ModuleUnavailableBox
                moduleName="Curriculum Readiness Index"
                message={s6?.message}
                onRunMissing={() => handleRunCompareAnalyze(false)}
                isRunning={isRunningAnalysis}
                disabled={!canAnalyzeBoth}
              />
            ) : (
              <div className="integrated-stage-body">
                {/* Hero Comparison Score Row */}
                <div className="integrated-cri-score-banner">
                  <div className="cri-banner-col">
                    <span className="cri-banner-label">Baseline ({baseSchemeName})</span>
                    <div className="cri-banner-score">
                      {s6.baseline ? `${s6.baseline.cri_score} / 100` : 'Not Analyzed'}
                    </div>
                    {s6.baseline && (
                      <span
                        className="band-pill"
                        style={{
                          backgroundColor: `${s6.baseline.band_color}20`,
                          color: s6.baseline.band_color,
                        }}
                      >
                        {s6.baseline.band}
                      </span>
                    )}
                  </div>

                  <div className="cri-banner-delta">
                    {s6.overall_delta !== null && s6.overall_delta !== undefined ? (
                      <>
                        <div className={`delta-chip ${s6.overall_delta >= 0 ? 'positive' : 'negative'}`}>
                          {s6.overall_delta > 0 ? <TrendingUp size={18} /> : s6.overall_delta < 0 ? <TrendingDown size={18} /> : <Minus size={18} />}
                          <span>{s6.overall_delta > 0 ? `+${s6.overall_delta}` : s6.overall_delta} pts</span>
                        </div>
                        <span style={{ fontSize: '0.78rem', color: '#64748b', fontWeight: 600 }}>
                          {s6.overall_trend === 'improved'
                            ? 'Readiness Enhanced'
                            : s6.overall_trend === 'regressed'
                            ? 'Readiness Decreased'
                            : 'Readiness Stable'}
                        </span>
                      </>
                    ) : (
                      <span style={{ fontSize: '0.8rem', color: '#64748b' }}>Partial Comparison</span>
                    )}
                  </div>

                  <div className="cri-banner-col">
                    <span className="cri-banner-label">Target ({targetSchemeName})</span>
                    <div className="cri-banner-score">
                      {s6.target ? `${s6.target.cri_score} / 100` : 'Not Analyzed'}
                    </div>
                    {s6.target && (
                      <span
                        className="band-pill"
                        style={{
                          backgroundColor: `${s6.target.band_color}20`,
                          color: s6.target.band_color,
                        }}
                      >
                        {s6.target.band}
                      </span>
                    )}
                  </div>
                </div>

                {/* Radar Chart + Dimension Table */}
                <div className="integrated-two-col">
                  <div className="integrated-panel">
                    <h4 className="panel-title">6-Dimension CRI Radar Overlay</h4>
                    <p className="panel-subtitle">Baseline vs Target normalized dimensional readiness (0–100)</p>
                    <div style={{ width: '100%', height: 310 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <RadarChart data={criRadarData} margin={{ top: 15, right: 25, bottom: 15, left: 25 }}>
                          <PolarGrid stroke="#e2e8f0" />
                          <PolarAngleAxis dataKey="dimension" tick={{ fill: '#475569', fontSize: 10.5 }} />
                          <PolarRadiusAxis angle={30} domain={[0, 100]} stroke="#94a3b8" />
                          {s6.base_available && (
                            <Radar
                              name={baseSchemeName}
                              dataKey={baseSchemeName}
                              stroke="#64748B"
                              fill="#64748B"
                              fillOpacity={0.22}
                            />
                          )}
                          {s6.target_available && (
                            <Radar
                              name={targetSchemeName}
                              dataKey={targetSchemeName}
                              stroke="#2563EB"
                              fill="#2563EB"
                              fillOpacity={0.38}
                            />
                          )}
                          <Legend />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                        </RadarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="integrated-panel">
                    <h4 className="panel-title">Dimension-Wise Score Progression</h4>
                    <p className="panel-subtitle">Improvements and regressions across all six CRI dimensions</p>
                    <div className="integrated-table-wrap">
                      <table className="integrated-table">
                        <thead>
                          <tr>
                            <th>CRI Dimension</th>
                            <th>Baseline</th>
                            <th>Target</th>
                            <th>Delta (Δ)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {s6.dimensions_comparison.map((dim) => {
                            const deltaFmt = formatDelta(dim.delta, ' pts');
                            return (
                              <tr key={dim.dimension_id}>
                                <td style={{ fontWeight: 600, color: '#0f172a' }}>{dim.name}</td>
                                <td>{dim.base_score !== null ? `${dim.base_score}` : 'N/A'}</td>
                                <td>{dim.target_score !== null ? `${dim.target_score}` : 'N/A'}</td>
                                <td>
                                  {deltaFmt ? (
                                    <span className={`kpi-delta-pill ${deltaFmt.tone}`}>
                                      {deltaFmt.text}
                                    </span>
                                  ) : (
                                    <span className="kpi-delta-pill neutral">N/A</span>
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    {/* Strengths & Gaps */}
                    <div className="integrated-strengths-gaps">
                      {(s6.target?.strengths || s6.baseline?.strengths)?.length > 0 && (
                        <div className="sg-box strengths">
                          <div className="sg-title">Key Strengths ({s6.target ? targetSchemeName : baseSchemeName})</div>
                          <ul>
                            {(s6.target?.strengths || s6.baseline?.strengths).slice(0, 3).map((item, idx) => (
                              <li key={`str-${idx}`}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {(s6.target?.gaps || s6.baseline?.gaps)?.length > 0 && (
                        <div className="sg-box gaps">
                          <div className="sg-title">Areas Requiring Attention</div>
                          <ul>
                            {(s6.target?.gaps || s6.baseline?.gaps).slice(0, 3).map((item, idx) => (
                              <li key={`gap-${idx}`}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                <div className="integrated-disclaimer-bar">
                  <ShieldCheck size={15} />
                  <span>{s6.academic_disclaimer}</span>
                </div>
              </div>
            )}
          </div>

          {/* -----------------------------------------------------------------
              SECTION 6: CURRICULUM RISK OVERVIEW – STAGE 7 (PCRA)
             ----------------------------------------------------------------- */}
          <div className="integrated-section">
            <div className="integrated-section-header">
              <div>
                <div className="integrated-stage-tag">Predictive Curriculum Risk Assessment (PCRA)</div>
                <h3 className="integrated-section-title">Risk Distribution & Multi-Version Lifecycle Reconciliation</h3>
              </div>
              {onNavigateModule && (
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigateModule('pcra')}
                >
                  <span>Open Detailed PCRA Dashboard</span>
                  <ArrowUpRight size={14} />
                </button>
              )}
            </div>

            {!s7?.available ? (
              <ModuleUnavailableBox
                moduleName="Predictive Curriculum Risk Assessment"
                message={s7?.message}
                onRunMissing={() => handleRunCompareAnalyze(false)}
                isRunning={isRunningAnalysis}
                disabled={!canAnalyzeBoth}
              />
            ) : (
              <div className="integrated-stage-body">
                {/* Risk Summary & Lifecycle Counts */}
                <div className="integrated-mini-stats-grid">
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Baseline Total Risks</span>
                    <span className="mini-stat-val">
                      {s7.baseline ? `${s7.baseline.total_risks} (${s7.baseline.total_risk_points} pts)` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Target Confirmed Risks</span>
                    <span className="mini-stat-val blue">
                      {s7.target ? `${s7.target.confirmed_risks} (${s7.target.confirmed_risk_points} pts)` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Target Observed (Incl. Review)</span>
                    <span className="mini-stat-val">
                      {s7.target ? `${s7.target.total_risks} (${s7.target.total_risk_points} pts)` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Confirmed Risk Reduction</span>
                    <span className="mini-stat-val green">
                      {s7.comparison ? `-${s7.comparison.risk_reduction_pct}%` : 'Pending'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Resolved Risks</span>
                    <span className="mini-stat-val green">
                      {s7.comparison ? s7.comparison.resolved_risks_count : 'Pending'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Persistent Risks</span>
                    <span className="mini-stat-val amber">
                      {s7.comparison ? s7.comparison.persistent_risks_count : 'Pending'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Newly Detected</span>
                    <span className="mini-stat-val indigo">
                      {s7.comparison ? s7.comparison.newly_detected_risks_count : 'Pending'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">No Longer Assessable</span>
                    <span className="mini-stat-val">
                      {s7.comparison ? s7.comparison.no_longer_assessable_count : 'Pending'}
                    </span>
                  </div>
                </div>

                {/* Severity Chart + Category Chart */}
                <div className="integrated-two-col">
                  <div className="integrated-panel">
                    <h4 className="panel-title">Risk Severity Distribution (Baseline vs Target)</h4>
                    <p className="panel-subtitle">
                      Volume of Critical, High, Medium, and Low severity findings (Target shows confirmed risks)
                    </p>
                    <div style={{ width: '100%', height: 270 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={s7.severity_distribution} margin={{ top: 15, right: 16, left: 0, bottom: 10 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                          <XAxis dataKey="severity" tick={{ fill: '#475569', fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                          <Legend />
                          {s7.base_available && (
                            <Bar dataKey="baseline" name={`${baseSchemeName} Risks`} fill="#94a3b8" radius={[4, 4, 0, 0]} />
                          )}
                          {s7.target_available && (
                            <Bar dataKey="target_confirmed" name={`${targetSchemeName} (Confirmed)`} fill="#2563eb" radius={[4, 4, 0, 0]} />
                          )}
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="integrated-panel">
                    <h4 className="panel-title">Risk Category Breakdown</h4>
                    <p className="panel-subtitle">Distribution across the 6 PCRA pedagogical vulnerability categories</p>
                    <div style={{ width: '100%', height: 270 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={s7.category_distribution}
                          layout="vertical"
                          margin={{ top: 10, right: 20, left: 30, bottom: 5 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f1f5f9" />
                          <XAxis type="number" allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} />
                          <YAxis
                            type="category"
                            dataKey="category_name"
                            width={145}
                            tick={{ fill: '#334155', fontSize: 10.5 }}
                          />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                          <Legend />
                          {s7.base_available && (
                            <Bar dataKey="baseline" name={baseSchemeName} fill="#94a3b8" radius={[0, 4, 4, 0]} />
                          )}
                          {s7.target_available && (
                            <Bar dataKey="target" name={targetSchemeName} fill="#4f46e5" radius={[0, 4, 4, 0]} />
                          )}
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>

                {/* Top Priority Risks Table */}
                {s7.top_priority_risks?.length > 0 && (
                  <div className="integrated-panel">
                    <h4 className="panel-title">Top Priority Curriculum Risks & Evidence References</h4>
                    <p className="panel-subtitle">
                      Highest-scoring findings sorted by PCRA score (Likelihood × Impact × 4) with syllabus page traceability
                    </p>
                    <div className="integrated-table-wrap">
                      <table className="integrated-table">
                        <thead>
                          <tr>
                            <th>Version</th>
                            <th>Severity & Score</th>
                            <th>Affected Subject / Entity</th>
                            <th>Risk Finding & Evidence</th>
                            <th>Pages</th>
                          </tr>
                        </thead>
                        <tbody>
                          {s7.top_priority_risks.slice(0, 8).map((r, idx) => {
                            const sevStyle = SEVERITY_BADGE_COLORS[r.severity] || SEVERITY_BADGE_COLORS.Low;
                            return (
                              <tr key={`prio-risk-${idx}`}>
                                <td>
                                  <span className={`version-pill ${r.version === 'Target' ? 'target' : 'base'}`}>
                                    {r.version}
                                  </span>
                                </td>
                                <td>
                                  <span
                                    style={{
                                      display: 'inline-block',
                                      padding: '0.15rem 0.5rem',
                                      borderRadius: '999px',
                                      fontSize: '0.72rem',
                                      fontWeight: 700,
                                      backgroundColor: sevStyle.bg,
                                      color: sevStyle.color,
                                      border: `1px solid ${sevStyle.border}`,
                                    }}
                                  >
                                    {r.severity} ({r.risk_score} pts)
                                  </span>
                                  {r.is_insufficient_evidence && (
                                    <div style={{ fontSize: '0.7rem', color: '#b45309', marginTop: '2px' }}>
                                      Unconfirmed / Under Review
                                    </div>
                                  )}
                                </td>
                                <td style={{ fontWeight: 600, color: '#0f172a' }}>{r.affected_entity}</td>
                                <td>
                                  <div style={{ fontWeight: 600, color: '#1e293b' }}>{r.title}</div>
                                  <div style={{ fontSize: '0.78rem', color: '#475569', marginTop: '2px' }}>
                                    {r.supporting_evidence?.[0] || r.description}
                                  </div>
                                </td>
                                <td style={{ fontSize: '0.78rem', color: '#64748b', whiteSpace: 'nowrap' }}>
                                  {r.source_pages?.length > 0 ? `p. ${r.source_pages.join(', ')}` : 'N/A'}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                <div className="integrated-disclaimer-bar">
                  <ShieldCheck size={15} />
                  <span>{s7.academic_disclaimer}</span>
                </div>
              </div>
            )}
          </div>

          {/* -----------------------------------------------------------------
              SECTION 7: BLOOM'S TAXONOMY OVERVIEW – STAGE 8
             ----------------------------------------------------------------- */}
          <div className="integrated-section">
            <div className="integrated-section-header">
              <div>
                <div className="integrated-stage-tag">Bloom&apos;s Taxonomy Outcome Evaluation</div>
                <h3 className="integrated-section-title">Cognitive Level Distribution & LOTS/HOTS Evolution</h3>
              </div>
              {onNavigateModule && (
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigateModule('blooms')}
                >
                  <span>Open Detailed Bloom&apos;s Dashboard</span>
                  <ArrowUpRight size={14} />
                </button>
              )}
            </div>

            {!s8?.available ? (
              <ModuleUnavailableBox
                moduleName="Bloom's Taxonomy Evaluation"
                message={s8?.message}
                onRunMissing={() => handleRunCompareAnalyze(false)}
                isRunning={isRunningAnalysis}
                disabled={!canAnalyzeBoth}
              />
            ) : (
              <div className="integrated-stage-body">
                {/* Summary Strip */}
                <div className="integrated-mini-stats-grid">
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">COs Evaluated</span>
                    <span className="mini-stat-val">
                      {s8.baseline ? s8.baseline.total_outcomes : 'N/A'} → {s8.target ? s8.target.total_outcomes : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">LOTS Share (L1–L2)</span>
                    <span className="mini-stat-val amber">
                      {s8.baseline ? `${s8.baseline.lots_percentage}%` : 'N/A'} → {s8.target ? `${s8.target.lots_percentage}%` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">HOTS Share (L3–L6)</span>
                    <span className="mini-stat-val green">
                      {s8.baseline ? `${s8.baseline.hots_percentage}%` : 'N/A'} → {s8.target ? `${s8.target.hots_percentage}%` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Avg Cognitive Level</span>
                    <span className="mini-stat-val indigo">
                      {s8.baseline ? `L${s8.baseline.average_cognitive_level}` : 'N/A'} → {s8.target ? `L${s8.target.average_cognitive_level}` : 'N/A'}
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Avg Quality Score</span>
                    <span className="mini-stat-val blue">
                      {s8.baseline ? s8.baseline.average_quality_score : 'N/A'} → {s8.target ? s8.target.average_quality_score : 'N/A'}/100
                    </span>
                  </div>
                  <div className="mini-stat-box">
                    <span className="mini-stat-label">Requiring Faculty Review</span>
                    <span className="mini-stat-val amber">
                      {s8.baseline ? s8.baseline.outcomes_requiring_faculty_review : 'N/A'} → {s8.target ? s8.target.outcomes_requiring_faculty_review : 'N/A'}
                    </span>
                  </div>
                </div>

                {/* 6-Level Chart + LOTS/HOTS Comparison */}
                <div className="integrated-two-col">
                  <div className="integrated-panel">
                    <h4 className="panel-title">Six-Level Cognitive Distribution (L1–L6)</h4>
                    <p className="panel-subtitle">Percentage of Course Outcomes across Remember through Create</p>
                    <div style={{ width: '100%', height: 280 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={s8.level_comparisons} margin={{ top: 15, right: 16, left: 0, bottom: 15 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                          <XAxis dataKey="level_label" tick={{ fill: '#475569', fontSize: 10.5 }} />
                          <YAxis unit="%" tick={{ fill: '#64748b', fontSize: 11 }} />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                          <Legend />
                          {s8.base_available && (
                            <Bar dataKey="baseline_pct" name={`${baseSchemeName} (%)`} fill="#94a3b8" radius={[4, 4, 0, 0]} />
                          )}
                          {s8.target_available && (
                            <Bar dataKey="target_pct" name={`${targetSchemeName} (%)`} fill="#4f46e5" radius={[4, 4, 0, 0]} />
                          )}
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="integrated-panel">
                    <h4 className="panel-title">LOTS vs HOTS Proportion & Level Breakdown</h4>
                    <p className="panel-subtitle">Lower-Order (L1–L2) vs Higher-Order (L3–L6) balance across schemes</p>
                    <div style={{ width: '100%', height: 185 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={lotsHotsChartData} layout="vertical" margin={{ top: 10, right: 20, left: 10, bottom: 5 }}>
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f1f5f9" />
                          <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fill: '#64748b', fontSize: 11 }} />
                          <YAxis type="category" dataKey="version" width={95} tick={{ fill: '#334155', fontSize: 11 }} />
                          <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#cbd5e1' }} />
                          <Legend />
                          <Bar dataKey="LOTS" stackId="a" name="LOTS (L1–L2 %)" fill="#f59e0b" />
                          <Bar dataKey="HOTS" stackId="a" name="HOTS (L3–L6 %)" fill="#10b981" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>

                    {/* Exact 6-Level Counts Table */}
                    <div className="integrated-table-wrap" style={{ marginTop: '0.75rem' }}>
                      <table className="integrated-table compact">
                        <thead>
                          <tr>
                            <th>Bloom's Level</th>
                            <th>Tier</th>
                            <th>Baseline</th>
                            <th>Target</th>
                          </tr>
                        </thead>
                        <tbody>
                          {s8.level_comparisons.map((lvl) => (
                            <tr key={lvl.level_name}>
                              <td style={{ fontWeight: 600 }}>
                                L{lvl.level_number} • {lvl.level_name}
                              </td>
                              <td>{lvl.tier}</td>
                              <td>
                                {lvl.baseline_count !== null ? `${lvl.baseline_count} (${lvl.baseline_pct}%)` : 'N/A'}
                              </td>
                              <td>
                                {lvl.target_count !== null ? `${lvl.target_count} (${lvl.target_pct}%)` : 'N/A'}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>

                <div className="integrated-disclaimer-bar">
                  <ShieldCheck size={15} />
                  <span>{s8.academic_disclaimer}</span>
                </div>
              </div>
            )}
          </div>

          {/* -----------------------------------------------------------------
              SECTION 8: CONSOLIDATED CURRICULUM EVOLUTION & ACADEMIC INTEGRITY
             ----------------------------------------------------------------- */}
          {evolution && (
            <div className="integrated-section">
              <div className="integrated-section-header">
                <div>
                  <div className="integrated-stage-tag">Synthesis & Evidence</div>
                  <h3 className="integrated-section-title">Curriculum Evolution & Cross-Version Comparison</h3>
                  <p className="integrated-section-subtitle">
                    Evidence-grounded comparison synthesizing structural scope, readiness, risk trajectory, and cognitive depth
                  </p>
                </div>
              </div>

              <div className="integrated-evolution-grid">
                {evolution.highlights.map((item, idx) => (
                  <div key={`evo-${idx}`} className="evolution-card">
                    <div className="evo-card-top">
                      <span className="evo-module-tag">{item.module}</span>
                      <span className="evo-metric-val">{item.metric}</span>
                    </div>
                    <h4 className="evo-area-title">{item.area}</h4>
                    <p className="evo-evidence-text">{item.evidence}</p>
                  </div>
                ))}
              </div>

              {evolution.missing_modules?.length > 0 && (
                <div className="integrated-alert warning" style={{ marginTop: '1rem' }}>
                  <Info size={16} />
                  <span>
                    Incomplete modules not yet included in synthesis: <strong>{evolution.missing_modules.join(', ')}</strong>. Click <strong>Compare / Analyze</strong> above to populate all modules.
                  </span>
                </div>
              )}

              <div className="integrated-caveat-box">
                <Info size={18} style={{ flexShrink: 0, color: '#1e40af', marginTop: '2px' }} />
                <div>
                  <strong>Academic Integrity & Evaluation Scope Notice:</strong> {evolution.interpretation_caveat}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
