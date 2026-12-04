import React, { useState, useEffect, useMemo } from 'react';
import {
  FileDown,
  FileText,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  RefreshCw,
  ArrowRight,
  Download,
  Building,
  Layers,
  Award,
  ShieldAlert,
  GraduationCap,
  GitCompare,
  LayoutDashboard,
  ShieldCheck,
  Clock,
} from 'lucide-react';
import {
  generatePdfReport,
  downloadPdfReport,
  fetchIntegratedOverview,
  runIntegratedAnalytics,
  fetchComparison,
  listPdfReports,
  API_BASE_URL,
  buildApiUrl,
} from '../services/api.js';

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return 'N/A';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ReportGenerator({
  documents = [],
  baseDocId = '',
  targetDocId = '',
  onChangeBaseDoc = null,
  onChangeTargetDoc = null,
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

  // Module selection checkboxes
  const [includeStage5, setIncludeStage5] = useState(true);
  const [includeStage6, setIncludeStage6] = useState(true);
  const [includeStage7, setIncludeStage7] = useState(true);
  const [includeStage8, setIncludeStage8] = useState(true);
  const [includeStage9, setIncludeStage9] = useState(true);
  const [autoAnalyzeMissing, setAutoAnalyzeMissing] = useState(true);
  const [generationStepText, setGenerationStepText] = useState('Generating PDF Report...');

  // Optional Report Branding / Metadata
  const [reportTitle, setReportTitle] = useState(
    'Comprehensive Curriculum Intelligence & Cross-Version Evaluation Report'
  );
  const [institutionName, setInstitutionName] = useState('');
  const [departmentName, setDepartmentName] = useState('');
  const [preparedBy, setPreparedBy] = useState('');

  // Status & generated artifacts
  const [availability, setAvailability] = useState(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);
  const [generatedReport, setGeneratedReport] = useState(null);
  const [recentReports, setRecentReports] = useState([]);

  // Sync parent doc IDs
  useEffect(() => {
    if (baseDocId && baseDocId !== localBaseId) setLocalBaseId(baseDocId);
    else if (!localBaseId && structuredDocs[0]) setLocalBaseId(structuredDocs[0].doc_id);
  }, [baseDocId, structuredDocs]);

  useEffect(() => {
    if (targetDocId && targetDocId !== localTargetId) setLocalTargetId(targetDocId);
    else if (!localTargetId && structuredDocs[1]) setLocalTargetId(structuredDocs[1].doc_id);
  }, [targetDocId, structuredDocs]);

  // Fetch data availability preview whenever document pair changes
  useEffect(() => {
    let cancelled = false;
    async function checkAvail() {
      if (!localBaseId || !localTargetId || localBaseId === localTargetId) {
        setAvailability(null);
        return;
      }
      try {
        const res = await fetchIntegratedOverview(localBaseId, localTargetId);
        if (!cancelled) setAvailability(res.data_availability);
      } catch {
        if (!cancelled) setAvailability(null);
      }
    }
    checkAvail();
    return () => {
      cancelled = true;
    };
  }, [localBaseId, localTargetId]);

  // Load recent reports history on mount
  useEffect(() => {
    listPdfReports()
      .then((res) => {
        if (res.success && Array.isArray(res.reports)) {
          setRecentReports(res.reports.slice(0, 6));
        }
      })
      .catch(() => {});
  }, []);

  const handleBaseChange = (id) => {
    setLocalBaseId(id);
    if (onChangeBaseDoc) onChangeBaseDoc(id);
  };

  const handleTargetChange = (id) => {
    setLocalTargetId(id);
    if (onChangeTargetDoc) onChangeTargetDoc(id);
  };

  const selectAllStages = () => {
    setIncludeStage5(true);
    setIncludeStage6(true);
    setIncludeStage7(true);
    setIncludeStage8(true);
    setIncludeStage9(true);
  };

  const selectedCount = [
    includeStage5,
    includeStage6,
    includeStage7,
    includeStage8,
    includeStage9,
  ].filter(Boolean).length;

  const isCompleteReport = selectedCount === 5;
  const canGenerate =
    Boolean(localBaseId && localTargetId && localBaseId !== localTargetId) && selectedCount > 0;

  const handleGeneratePdf = async () => {
    if (!canGenerate) {
      setError('Select two distinct syllabi and at least one analytical section before generating.');
      return;
    }
    setIsGenerating(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const needsAutoRun =
        autoAnalyzeMissing &&
        (!availability ||
          (includeStage5 && availability.stage5_semantic_comparison !== 'complete') ||
          (includeStage6 && availability.stage6_cri !== 'complete') ||
          (includeStage7 && availability.stage7_pcra !== 'complete') ||
          (includeStage8 && availability.stage8_blooms !== 'complete'));

      if (needsAutoRun) {
        setGenerationStepText('Running missing evaluations before PDF export...');
        const syncedOverview = await runIntegratedAnalytics(localBaseId, localTargetId, false);
        if (syncedOverview?.data_availability) {
          setAvailability(syncedOverview.data_availability);
        }
        if (syncedOverview?.stage5_semantic_comparison?.comparison_id && onComparisonSynced) {
          try {
            const fullComp = await fetchComparison(syncedOverview.stage5_semantic_comparison.comparison_id);
            if (fullComp) onComparisonSynced(fullComp.data || fullComp);
          } catch {
            // Optional sync
          }
        }
      }

      setGenerationStepText('Building publication PDF report...');
      const payload = {
        base_doc_id: localBaseId,
        target_doc_id: localTargetId,
        include_stage5: includeStage5,
        include_stage6: includeStage6,
        include_stage7: includeStage7,
        include_stage8: includeStage8,
        include_stage9: includeStage9,
        report_title: reportTitle.trim() || null,
        institution_name: institutionName.trim() || null,
        department_name: departmentName.trim() || null,
        prepared_by: preparedBy.trim() || null,
        auto_analyze_missing: autoAnalyzeMissing,
      };

      const res = await generatePdfReport(payload);
      setGeneratedReport(res);
      setAvailability(res.data_availability || availability);
      setSuccessMsg(
        `PDF report "${res.filename}" generated successfully (${res.page_count} pages, ${formatBytes(res.file_size_bytes)}).`
      );
      setRecentReports((prev) => [res, ...prev.filter((r) => r.report_id !== res.report_id)].slice(0, 6));
    } catch (err) {
      setError(err.message || 'Failed to generate PDF report.');
    } finally {
      setIsGenerating(false);
    }
  };

  const handleDownloadPdf = async (reportObj) => {
    if (!reportObj?.filename) return;
    setIsDownloading(true);
    setError(null);
    try {
      await downloadPdfReport(reportObj.filename, reportObj.filename);
    } catch (err) {
      setError(err.message || 'Failed to download PDF file.');
    } finally {
      setIsDownloading(false);
    }
  };

  const moduleCheckboxes = [
    {
      key: 'stage5',
      label: 'Semantic Syllabus Comparison',
      desc: 'Canonical subject alignment, added/phased-out subjects, topic classification distribution & chart',
      checked: includeStage5,
      setter: setIncludeStage5,
      status: availability?.stage5_semantic_comparison,
      icon: GitCompare,
    },
    {
      key: 'stage6',
      label: 'Curriculum Readiness Index (CRI)',
      desc: 'Overall readiness scores, 6-dimension comparison table & bar chart, strengths, gaps, disclaimer',
      checked: includeStage6,
      setter: setIncludeStage6,
      status: availability?.stage6_cri,
      icon: Award,
    },
    {
      key: 'stage7',
      label: 'Predictive Curriculum Risk Assessment (PCRA)',
      desc: 'Severity/category breakdown & chart, lifecycle reconciliation, priority risk register with page refs',
      checked: includeStage7,
      setter: setIncludeStage7,
      status: availability?.stage7_pcra,
      icon: ShieldAlert,
    },
    {
      key: 'stage8',
      label: "Bloom's Taxonomy Outcome Evaluation",
      desc: 'L1–L6 distribution table & chart, LOTS/HOTS split, quality scores, aligned-subject evolution',
      checked: includeStage8,
      setter: setIncludeStage8,
      status: availability?.stage8_blooms,
      icon: GraduationCap,
    },
    {
      key: 'stage9',
      label: 'Integrated Analytics Synthesis',
      desc: 'Consolidated 8-KPI matrix, cross-module curriculum evolution findings, data availability summary',
      checked: includeStage9,
      setter: setIncludeStage9,
      status: availability ? (Object.values(availability).every((v) => v === 'complete') ? 'complete' : 'partial') : null,
      icon: LayoutDashboard,
    },
  ];

  return (
    <div className="integrated-dashboard-container" id="report-generator-section">
      {/* Header */}
      <div className="cri-dashboard-header">
        <div className="cri-header-info">
          <div className="cri-badge-row">
            <span className="badge badge-primary">
              <FileDown size={13} /> Academic PDF Report Export
            </span>
            <span className="badge badge-neutral">ReportLab Publication Engine</span>
          </div>
          <h2 className="cri-dashboard-title">Generate Academic Evaluation PDF Report</h2>
          <p className="cri-dashboard-subtitle">
            Compile persisted curriculum intelligence findings, vector charts, source page citations,
            and methodology disclosures into a downloadable publication-ready PDF document.
          </p>
        </div>

        <div className="cri-header-actions">
          <button
            className={`btn ${isCompleteReport ? 'btn-primary' : 'btn-secondary'} btn-sm`}
            onClick={selectAllStages}
            type="button"
          >
            <Layers size={14} />
            <span>Complete Integrated Report (All 5 Modules)</span>
          </button>
        </div>
      </div>

      {/* Main Configuration Card */}
      <div className="report-config-grid">
        {/* Left Column: Document Pair + Institutional Branding */}
        <div className="integrated-section">
          <div className="integrated-section-header">
            <div>
              <div className="integrated-stage-tag">Step 1 • Syllabus Pair & Report Metadata</div>
              <h3 className="integrated-section-title">Select Documents & Cover Details</h3>
            </div>
          </div>

          <div className="report-form-stack">
            <div className="integrated-select-group">
              <label htmlFor="report-base-select">Baseline Syllabus (v1)</label>
              <select
                id="report-base-select"
                className="cri-select-input"
                value={localBaseId}
                onChange={(e) => handleBaseChange(e.target.value)}
              >
                {successfulDocs.length === 0 && <option value="">No uploaded documents</option>}
                {successfulDocs.map((doc) => (
                  <option key={`rep-base-${doc.doc_id}`} value={doc.doc_id}>
                    {doc.filename} ({doc.total_pages || '?'} pages)
                  </option>
                ))}
              </select>
            </div>

            <div className="integrated-select-group">
              <label htmlFor="report-target-select">Target Syllabus (v2)</label>
              <select
                id="report-target-select"
                className="cri-select-input"
                value={localTargetId}
                onChange={(e) => handleTargetChange(e.target.value)}
              >
                {successfulDocs.length === 0 && <option value="">No uploaded documents</option>}
                {successfulDocs.map((doc) => (
                  <option key={`rep-target-${doc.doc_id}`} value={doc.doc_id}>
                    {doc.filename} ({doc.total_pages || '?'} pages)
                  </option>
                ))}
              </select>
            </div>

            <div className="report-field-group">
              <label htmlFor="report-title-input">Report Title</label>
              <input
                id="report-title-input"
                type="text"
                className="report-text-input"
                value={reportTitle}
                onChange={(e) => setReportTitle(e.target.value)}
                placeholder="Comprehensive Curriculum Evaluation Report"
              />
            </div>

            <div className="report-two-inputs">
              <div className="report-field-group">
                <label htmlFor="report-inst-input">Institution Name (Optional)</label>
                <input
                  id="report-inst-input"
                  type="text"
                  className="report-text-input"
                  value={institutionName}
                  onChange={(e) => setInstitutionName(e.target.value)}
                  placeholder="e.g. Visvesvaraya Technological University"
                />
              </div>

              <div className="report-field-group">
                <label htmlFor="report-dept-input">Department / School (Optional)</label>
                <input
                  id="report-dept-input"
                  type="text"
                  className="report-text-input"
                  value={departmentName}
                  onChange={(e) => setDepartmentName(e.target.value)}
                  placeholder="e.g. Department of MCA"
                />
              </div>
            </div>

            <div className="report-field-group">
              <label htmlFor="report-prep-input">Prepared By / Committee (Optional)</label>
              <input
                id="report-prep-input"
                type="text"
                className="report-text-input"
                value={preparedBy}
                onChange={(e) => setPreparedBy(e.target.value)}
                placeholder="e.g. Board of Studies — Computer Applications"
              />
            </div>
          </div>
        </div>

        {/* Right Column: Module Selection & Generate Action */}
        <div className="integrated-section">
          <div className="integrated-section-header">
            <div>
              <div className="integrated-stage-tag">Step 2 • Report Sections ({selectedCount}/5 Selected)</div>
              <h3 className="integrated-section-title">Select Analytical Modules to Include</h3>
              <p className="integrated-section-subtitle">
                Cover Page, Executive Summary, Document Inventory, Conclusion, Methodology, and Appendix are always included.
              </p>
            </div>
          </div>

          <div className="report-modules-checklist">
            {moduleCheckboxes.map((mod) => {
              const IconComp = mod.icon;
              return (
                <label
                  key={mod.key}
                  className={`report-module-option ${mod.checked ? 'selected' : ''}`}
                >
                  <input
                    type="checkbox"
                    checked={mod.checked}
                    onChange={(e) => mod.setter(e.target.checked)}
                  />
                  <div className="report-module-info">
                    <div className="report-module-top">
                      <span className="report-module-title">
                        <IconComp size={15} />
                        {mod.label}
                      </span>
                      {mod.status && (
                        <span className={`report-avail-tag ${mod.status}`}>
                          {mod.status === 'complete'
                            ? 'Stored'
                            : mod.status === 'partial'
                            ? 'Partial'
                            : 'Not Analyzed'}
                        </span>
                      )}
                    </div>
                    <p className="report-module-desc">{mod.desc}</p>
                  </div>
                </label>
              );
            })}
          </div>

          <label className="report-auto-toggle">
            <input
              type="checkbox"
              checked={autoAnalyzeMissing}
              onChange={(e) => setAutoAnalyzeMissing(e.target.checked)}
            />
            <span>
              Automatically execute any missing module evaluations before building PDF (when unchecked, unanalyzed modules are flagged clearly without fabricating data)
            </span>
          </label>

          <div className="report-actions-bar">
            <button
              id="generate-pdf-btn"
              className="btn btn-primary"
              onClick={handleGeneratePdf}
              disabled={isGenerating || !canGenerate}
            >
              {isGenerating ? (
                <>
                  <RefreshCw size={16} className="spinner-icon" />
                  <span>{generationStepText}</span>
                </>
              ) : (
                <>
                  <FileDown size={16} />
                  <span>
                    {isCompleteReport ? 'Generate Complete PDF Report' : `Generate Selected-Modules PDF (${selectedCount})`}
                  </span>
                </>
              )}
            </button>

            {generatedReport && (
              <button
                id="download-pdf-btn"
                className="btn btn-secondary"
                onClick={() => handleDownloadPdf(generatedReport)}
                disabled={isDownloading}
              >
                <Download size={16} />
                <span>{isDownloading ? 'Downloading...' : 'Download PDF'}</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Validation Warning */}
      {localBaseId && localTargetId && localBaseId === localTargetId && (
        <div className="integrated-alert warning">
          <AlertTriangle size={18} />
          <span>Please select two distinct syllabus documents for baseline and target comparison.</span>
        </div>
      )}

      {/* Error & Success Feedback */}
      {error && (
        <div className="integrated-alert error">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="report-success-banner">
          <CheckCircle2 size={18} />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Generated Report Details Card */}
      {generatedReport && (
        <div className="integrated-section" id="generated-report-summary">
          <div className="integrated-section-header">
            <div>
              <div className="integrated-stage-tag">Export Ready</div>
              <h3 className="integrated-section-title">Generated PDF Report Summary</h3>
            </div>
            <button
              className="btn btn-primary btn-sm"
              onClick={() => handleDownloadPdf(generatedReport)}
              disabled={isDownloading}
            >
              <Download size={14} />
              <span>Download {generatedReport.filename}</span>
            </button>
          </div>

          <div className="integrated-mini-stats-grid">
            <div className="mini-stat-box">
              <span className="mini-stat-label">Report ID</span>
              <span className="mini-stat-val" style={{ fontSize: '0.88rem' }}>{generatedReport.report_id}</span>
            </div>
            <div className="mini-stat-box">
              <span className="mini-stat-label">PDF Pages</span>
              <span className="mini-stat-val blue">{generatedReport.page_count} pages</span>
            </div>
            <div className="mini-stat-box">
              <span className="mini-stat-label">File Size</span>
              <span className="mini-stat-val indigo">{formatBytes(generatedReport.file_size_bytes)}</span>
            </div>
            <div className="mini-stat-box">
              <span className="mini-stat-label">Syllabi Compared</span>
              <span className="mini-stat-val" style={{ fontSize: '0.84rem' }}>
                {generatedReport.base_filename} → {generatedReport.target_filename}
              </span>
            </div>
          </div>

          {generatedReport.missing_analyses?.length > 0 && (
            <div className="integrated-alert warning">
              <AlertCircle size={16} />
              <span>
                Note: The following included sections had incomplete stored data and were marked accordingly inside the PDF without fabrication:{' '}
                <strong>{generatedReport.missing_analyses.join('; ')}</strong>.
              </span>
            </div>
          )}

          <div className="integrated-disclaimer-bar">
            <ShieldCheck size={15} />
            <span>
              Direct backend endpoint:{' '}
              <a
                href={buildApiUrl(generatedReport.download_url)}
                target="_blank"
                rel="noreferrer"
                style={{ color: '#2563eb', fontWeight: 600 }}
              >
                {generatedReport.filename}
              </a>
            </span>
          </div>
        </div>
      )}

      {/* Recent Reports History */}
      {recentReports.length > 0 && (
        <div className="integrated-section">
          <div className="integrated-section-header">
            <div>
              <h3 className="integrated-section-title">Generated Report History</h3>
              <p className="integrated-section-subtitle">Previously generated PDF exports stored on the backend server</p>
            </div>
          </div>
          <div className="integrated-table-wrap">
            <table className="integrated-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Syllabi Compared</th>
                  <th>Pages & Size</th>
                  <th>Generated</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {recentReports.map((rep) => (
                  <tr key={rep.report_id}>
                    <td style={{ fontWeight: 600, color: '#0f172a' }}>{rep.filename}</td>
                    <td>{rep.base_filename} → {rep.target_filename}</td>
                    <td>{rep.page_count} pp • {formatBytes(rep.file_size_bytes)}</td>
                    <td style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      {rep.generated_at ? new Date(rep.generated_at).toLocaleString() : '—'}
                    </td>
                    <td>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleDownloadPdf(rep)}
                        disabled={isDownloading}
                      >
                        <Download size={13} />
                        <span>Download</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
