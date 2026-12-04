import React, { useState, useRef, useEffect } from 'react';
import {
  UploadCloud,
  FileText,
  CheckCircle,
  AlertTriangle,
  XCircle,
  Copy,
  Check,
  RefreshCw,
  Layers,
  FileCheck2,
  Trash2,
  Plus,
  GitCompare,
  ArrowRight,
  Info,
  Sparkles,
  BookOpen,
  GraduationCap,
  Award,
  Hash,
  Clock,
  HelpCircle,
  ChevronRight,
  Target,
  ShieldCheck,
  ShieldAlert,
  Building,
  LayoutDashboard,
  FileDown,
} from 'lucide-react';
import {
  uploadMultipleSyllabusPdfs,
  structureSyllabus,
  structureMultipleSyllabuses,
  compareSyllabuses,
  fetchStoredDocument,
  fetchComparison,
  API_BASE_URL,
} from '../services/api.js';
import ComparisonWorkspace from './ComparisonWorkspace.jsx';
import CurriculumReadinessDashboard from './CurriculumReadinessDashboard.jsx';
import CurriculumRiskDashboard from './CurriculumRiskDashboard.jsx';
import BloomsTaxonomyDashboard from './BloomsTaxonomyDashboard.jsx';
import IntegratedAnalyticsDashboard from './IntegratedAnalyticsDashboard.jsx';
import ReportGenerator from './ReportGenerator.jsx';

export default function SyllabusUpload({ user = null, workspaceAction = null }) {
  const storageKey = user?.user_id
    ? `curriculens_workspace_${user.user_id}`
    : 'curriculens_workspace_default';

  const [documents, setDocuments] = useState([]);
  const [activeDocId, setActiveDocId] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgressText, setUploadProgressText] = useState('');
  const [globalError, setGlobalError] = useState(null);

  // Active viewer tabs: 'structure' (Academic Structure) or 'raw' (Raw Extracted Text)
  const [viewerMode, setViewerMode] = useState('structure');
  const [rawTab, setRawTab] = useState('full'); // 'full' or 'pages'
  const [selectedPage, setSelectedPage] = useState(1);
  const [copied, setCopied] = useState(false);

  // Structuring state
  const [structuringDocIds, setStructuringDocIds] = useState(new Set());
  const [structuringAll, setStructuringAll] = useState(false);

  // Comparison state (Semantic Comparison Engine)
  const [baseDocId, setBaseDocId] = useState('');
  const [targetDocId, setTargetDocId] = useState('');
  const [comparisonResult, setComparisonResult] = useState(null);
  const [isComparing, setIsComparing] = useState(false);
  const [comparisonError, setComparisonError] = useState(null);
  const [activeMainTab, setActiveMainTab] = useState('documents'); // 'documents' | 'comparison' | 'cri' | 'pcra' | 'blooms' | 'integrated' | 'reports'
  const [workspaceHydrated, setWorkspaceHydrated] = useState(false);
  const [pendingModuleHint, setPendingModuleHint] = useState(null);

  // Sync deep-link tab requests coming from Intelligence Modules or Overview actions
  useEffect(() => {
    if (!workspaceAction) return;
    if (workspaceAction.tab) {
      setActiveMainTab(workspaceAction.tab);
      setPendingModuleHint(workspaceAction.tab);
    }
    if (workspaceAction.scrollToWorkspace) {
      window.setTimeout(() => {
        const el = document.getElementById('syllabus-upload-section');
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }, 60);
    }
  }, [workspaceAction]);

  // Restore saved workspace documents, comparison, and active tab on mount / refresh
  useEffect(() => {
    let cancelled = false;
    async function restoreWorkspace() {
      try {
        const raw = window.localStorage.getItem(storageKey);
        if (!raw) {
          if (!cancelled) setWorkspaceHydrated(true);
          return;
        }
        const saved = JSON.parse(raw);
        const docIds = Array.isArray(saved?.docIds) ? saved.docIds.filter(Boolean) : [];
        if (docIds.length > 0) {
          const settled = await Promise.allSettled(docIds.map((id) => fetchStoredDocument(id)));
          const restoredDocs = settled
            .filter((r) => r.status === 'fulfilled' && r.value)
            .map((r) => ({ ...r.value, success: true }));

          if (!cancelled && restoredDocs.length > 0) {
            const validIds = new Set(restoredDocs.map((d) => d.doc_id));
            setDocuments(restoredDocs);
            if (saved.activeDocId && validIds.has(saved.activeDocId)) {
              setActiveDocId(saved.activeDocId);
            } else {
              setActiveDocId(restoredDocs[0].doc_id);
            }
            if (saved.baseDocId && validIds.has(saved.baseDocId)) {
              setBaseDocId(saved.baseDocId);
            } else if (restoredDocs[0]) {
              setBaseDocId(restoredDocs[0].doc_id);
            }
            if (saved.targetDocId && validIds.has(saved.targetDocId)) {
              setTargetDocId(saved.targetDocId);
            } else if (restoredDocs[1]) {
              setTargetDocId(restoredDocs[1].doc_id);
            }

            if (saved.comparisonId) {
              try {
                const compRes = await fetchComparison(saved.comparisonId);
                if (!cancelled && compRes) {
                  setComparisonResult(compRes.data || compRes);
                }
              } catch {
                // Stored comparison optional
              }
            }
            if (saved.activeMainTab && !workspaceAction?.tab) {
              setActiveMainTab(saved.activeMainTab);
            }
          }
        }
      } catch {
        // Ignore malformed saved state
      } finally {
        if (!cancelled) setWorkspaceHydrated(true);
      }
    }
    restoreWorkspace();
    return () => {
      cancelled = true;
    };
  }, [storageKey]);

  // Persist workspace identifiers across page refresh
  useEffect(() => {
    if (!workspaceHydrated) return;
    try {
      const payload = {
        docIds: documents.filter((d) => d.success && d.doc_id).map((d) => d.doc_id),
        activeDocId,
        baseDocId,
        targetDocId,
        comparisonId: comparisonResult?.comparison_id || null,
        activeMainTab,
      };
      window.localStorage.setItem(storageKey, JSON.stringify(payload));
    } catch {
      // Ignore storage quota errors
    }
  }, [workspaceHydrated, storageKey, documents, activeDocId, baseDocId, targetDocId, comparisonResult, activeMainTab]);

  // Active subject filter for multi-subject syllabus inspection
  const [selectedSubjectCode, setSelectedSubjectCode] = useState('ALL');

  const fileInputRef = useRef(null);
  const addMoreInputRef = useRef(null);

  const formatFileSize = (bytes) => {
    if (!bytes && bytes !== 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${(bytes / Math.pow(k, i)).toFixed(2)} ${sizes[i]}`;
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    const droppedFiles = Array.from(e.dataTransfer.files || []);
    if (droppedFiles.length > 0) {
      handleFilesUpload(droppedFiles);
    }
  };

  const handleFileInputChange = (e) => {
    const selectedFiles = Array.from(e.target.files || []);
    if (selectedFiles.length > 0) {
      handleFilesUpload(selectedFiles);
    }
    if (e.target) e.target.value = '';
  };

  const handleFilesUpload = async (rawFiles) => {
    if (!rawFiles || rawFiles.length === 0) return;

    setGlobalError(null);
    setIsUploading(true);

    const count = rawFiles.length;
    setUploadProgressText(
      count === 1
        ? 'Processing syllabus document...'
        : `Uploading & extracting ${count} syllabus documents with PyMuPDF...`
    );

    try {
      const response = await uploadMultipleSyllabusPdfs(rawFiles);
      const newDocs = response.documents || [];

      setDocuments((prevDocs) => {
        const updated = [...prevDocs, ...newDocs];
        if (!activeDocId && newDocs.length > 0) {
          const firstSuccess = newDocs.find((d) => d.success) || newDocs[0];
          setActiveDocId(firstSuccess.doc_id);
        }

        const successfulDocs = updated.filter((d) => d.success);
        if (successfulDocs.length >= 2) {
          setBaseDocId((prev) => prev || successfulDocs[0].doc_id);
          setTargetDocId((prev) => {
            if (prev && prev !== successfulDocs[0].doc_id) return prev;
            return successfulDocs[1].doc_id;
          });
        }

        return updated;
      });
    } catch (err) {
      let message = err.message || 'An error occurred during file upload.';
      if (message.includes('Failed to fetch') || message.includes('NetworkError')) {
        message =
          `Cannot connect to CurricuLens backend at ${API_BASE_URL}. Please ensure FastAPI server is running.`;
      }
      setGlobalError(message);
    } finally {
      setIsUploading(false);
      setUploadProgressText('');
    }
  };

  // Trigger structuring for a single document
  const handleStructureDocument = async (docId, e) => {
    if (e) e.stopPropagation();
    setGlobalError(null);
    setStructuringDocIds((prev) => new Set(prev).add(docId));

    try {
      const structuredResult = await structureSyllabus(docId);
      setDocuments((prev) =>
        prev.map((d) =>
          d.doc_id === docId ? { ...d, structured_data: structuredResult } : d
        )
      );
      // Switch viewer mode to structure preview
      if (activeDocId === docId) {
        setViewerMode('structure');
      }
    } catch (err) {
      setGlobalError(`Failed to structure document: ${err.message}`);
    } finally {
      setStructuringDocIds((prev) => {
        const next = new Set(prev);
        next.delete(docId);
        return next;
      });
    }
  };

  // Trigger structuring for all uploaded successful documents
  const handleStructureAll = async () => {
    const unformattedIds = documents
      .filter((d) => d.success && !d.structured_data)
      .map((d) => d.doc_id);

    if (unformattedIds.length === 0) return;

    setGlobalError(null);
    setStructuringAll(true);
    setStructuringDocIds(new Set(unformattedIds));

    try {
      const response = await structureMultipleSyllabuses(unformattedIds);
      const structuredMap = {};
      (response.documents || []).forEach((res) => {
        structuredMap[res.doc_id] = res;
      });

      setDocuments((prev) =>
        prev.map((d) => {
          if (structuredMap[d.doc_id]) {
            return { ...d, structured_data: structuredMap[d.doc_id] };
          }
          return d;
        })
      );
      setViewerMode('structure');
    } catch (err) {
      setGlobalError(`Batch structuring error: ${err.message}`);
    } finally {
      setStructuringAll(false);
      setStructuringDocIds(new Set());
    }
  };

  const handleRemoveDocument = (docIdToRemove, e) => {
    e.stopPropagation();
    setDocuments((prev) => {
      const remaining = prev.filter((d) => d.doc_id !== docIdToRemove);

      if (activeDocId === docIdToRemove) {
        const nextActive = remaining.find((d) => d.success) || remaining[0];
        setActiveDocId(nextActive ? nextActive.doc_id : null);
      }

      if (baseDocId === docIdToRemove) {
        const remainingSuccess = remaining.filter((d) => d.success);
        setBaseDocId(remainingSuccess[0] ? remainingSuccess[0].doc_id : '');
      }
      if (targetDocId === docIdToRemove) {
        const remainingSuccess = remaining.filter((d) => d.success);
        setTargetDocId(
          remainingSuccess[1]
            ? remainingSuccess[1].doc_id
            : remainingSuccess[0] && remainingSuccess[0].doc_id !== baseDocId
            ? remainingSuccess[0].doc_id
            : ''
        );
      }

      return remaining;
    });
  };

  const handleStartComparison = async () => {
    if (!baseDocId || !targetDocId || baseDocId === targetDocId) {
      setComparisonError('Please choose two distinct syllabus documents for version comparison.');
      return;
    }

    setIsComparing(true);
    setComparisonError(null);

    try {
      // Auto-structure base if needed
      let currentBaseDoc = documents.find((d) => d.doc_id === baseDocId);
      if (!currentBaseDoc?.structured_data) {
        setUploadProgressText(`Structuring baseline syllabus (${currentBaseDoc?.filename})...`);
        const bRes = await structureSyllabus(baseDocId);
        const bData = bRes && (bRes.data || bRes);
        if (bData && (bData.subjects || bData.metadata)) {
          setDocuments((prev) =>
            prev.map((d) => (d.doc_id === baseDocId ? { ...d, structured_data: bData } : d))
          );
        }
      }

      // Auto-structure target if needed
      let currentTargetDoc = documents.find((d) => d.doc_id === targetDocId);
      if (!currentTargetDoc?.structured_data) {
        setUploadProgressText(`Structuring target syllabus (${currentTargetDoc?.filename})...`);
        const tRes = await structureSyllabus(targetDocId);
        const tData = tRes && (tRes.data || tRes);
        if (tData && (tData.subjects || tData.metadata)) {
          setDocuments((prev) =>
            prev.map((d) => (d.doc_id === targetDocId ? { ...d, structured_data: tData } : d))
          );
        }
      }

      setUploadProgressText('Computing dense semantic embeddings and cross-version topic comparison...');
      const compRes = await compareSyllabuses(baseDocId, targetDocId);
      const resultData = compRes && (compRes.data || compRes);
      if (resultData && (resultData.success || resultData.comparison_id)) {
        setComparisonResult(resultData);
        setActiveMainTab('comparison');
      } else {
        const errorMsg = compRes?.error || compRes?.detail || compRes?.message || 'Failed to compare syllabuses.';
        setComparisonError(errorMsg);
      }
    } catch (err) {
      setComparisonError(err.message || 'Error occurred while running semantic comparison.');
    } finally {
      setIsComparing(false);
      setUploadProgressText('');
    }
  };

  const handleClearAll = () => {
    setDocuments([]);
    setActiveDocId(null);
    setBaseDocId('');
    setTargetDocId('');
    setComparisonResult(null);
    setComparisonError(null);
    setActiveMainTab('documents');
    setGlobalError(null);
    setSelectedPage(1);
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (addMoreInputRef.current) addMoreInputRef.current.value = '';
  };

  const activeDoc = documents.find((d) => d.doc_id === activeDocId);
  const structuredData = activeDoc?.structured_data;

  const handleCopyText = () => {
    if (!activeDoc) return;
    const textToCopy =
      rawTab === 'full'
        ? activeDoc.full_text
        : activeDoc.pages[selectedPage - 1]?.text || '';

    navigator.clipboard.writeText(textToCopy);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const successfulDocuments = documents.filter((d) => d.success);
  const baseDocument = documents.find((d) => d.doc_id === baseDocId);
  const targetDocument = documents.find((d) => d.doc_id === targetDocId);
  const hasUnstructuredDocs = successfulDocuments.some((d) => !d.structured_data);

  return (
    <div className="upload-container" id="syllabus-upload-section">
      {/* Section Header */}
      <div className="upload-header">
        <div className="upload-header-left">
          <div className="upload-badge">
            <FileCheck2 size={15} />
            <span>Document Ingestion & Academic Structuring</span>
          </div>
          <h3 className="upload-title">Syllabus Ingestion & Topic Extraction</h3>
          <p className="upload-subtitle">
            Upload curriculum documents, extract academic units, organize learning objectives, and prepare structured representations for cross-version comparison.
          </p>
        </div>

        {documents.length > 0 && (
          <div className="header-actions">
            {hasUnstructuredDocs && (
              <button
                className="btn btn-primary btn-sm"
                onClick={handleStructureAll}
                disabled={structuringAll || isUploading}
              >
                {structuringAll ? (
                  <RefreshCw size={14} className="spinner-icon" />
                ) : (
                  <Sparkles size={14} />
                )}
                <span>
                  {structuringAll ? 'Structuring All...' : 'Structure All Syllabi'}
                </span>
              </button>
            )}

            <button
              className="btn btn-secondary btn-sm"
              onClick={() => addMoreInputRef.current?.click()}
              disabled={isUploading}
            >
              <Plus size={14} />
              <span>Add More PDFs</span>
            </button>
            <input
              ref={addMoreInputRef}
              type="file"
              multiple
              accept=".pdf,application/pdf"
              className="hidden-file-input"
              onChange={handleFileInputChange}
            />

            <button
              className="btn btn-outline-danger btn-sm"
              onClick={handleClearAll}
              disabled={isUploading}
            >
              <Trash2 size={14} />
              <span>Clear All</span>
            </button>
          </div>
        )}
      </div>

      {/* Primary Dropzone (shown when no documents uploaded yet) */}
      {documents.length === 0 && (
        <div
          className={`dropzone ${dragActive ? 'drag-active' : ''} ${isUploading ? 'uploading' : ''}`}
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          onClick={() => !isUploading && fileInputRef.current?.click()}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,application/pdf"
            className="hidden-file-input"
            onChange={handleFileInputChange}
            disabled={isUploading}
          />

          <div className="dropzone-content">
            <div className={`dropzone-icon-box ${isUploading ? 'spinning' : ''}`}>
              {isUploading ? (
                <RefreshCw size={36} className="spinner-icon" />
              ) : (
                <UploadCloud size={36} className="upload-cloud-icon" />
              )}
            </div>

            <div className="dropzone-texts">
              {isUploading ? (
                <>
                  <h4 className="dropzone-heading">{uploadProgressText}</h4>
                  <p className="dropzone-instruction">
                    Reading pages, normalizing layout, and extracting structured text with PyMuPDF.
                  </p>
                </>
              ) : (
                <>
                  <h4 className="dropzone-heading">
                    Drag and drop syllabus PDFs here, or <span className="browse-link">Browse files</span>
                  </h4>
                  <p className="dropzone-instruction">
                    Upload <strong>one or multiple .pdf files</strong> (R2020, R2024, etc. • Max 15 MB per file)
                  </p>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Global Error Alert */}
      {globalError && (
        <div className="alert alert-error">
          <XCircle size={18} className="alert-icon" />
          <div className="alert-content">
            <strong>Notice:</strong> {globalError}
          </div>
          <button className="alert-dismiss" onClick={() => setGlobalError(null)}>
            ×
          </button>
        </div>
      )}

      {/* Helpful banner when user deep-links to a module before uploading any syllabus PDF */}
      {documents.length === 0 && pendingModuleHint && pendingModuleHint !== 'documents' && (
        <div className="alert alert-info workspace-deep-link-banner">
          <Info size={18} className="alert-icon" />
          <div className="alert-content">
            <strong>Ready to launch {pendingModuleHint.toUpperCase()} evaluation:</strong> Upload at least one syllabus PDF above to inspect and analyze it in the workspace.
          </div>
          <button className="alert-dismiss" onClick={() => setPendingModuleHint(null)}>
            ×
          </button>
        </div>
      )}

      {/* Documents List & Comparison Staging Workspace */}
      {documents.length > 0 && (
        <div className="multi-doc-workspace">
          {/* Ongoing upload progress banner */}
          {isUploading && (
            <div className="batch-upload-indicator">
              <RefreshCw size={16} className="spinner-icon" />
              <span>{uploadProgressText}</span>
            </div>
          )}

          {/* Staged Comparison Selector (Comparison Readiness) */}
          {successfulDocuments.length >= 2 && (
            <div className="comparison-staging-card">
              <div className="staging-header">
                <div className="staging-title-box">
                  <GitCompare size={18} className="staging-icon" />
                  <h4>Curriculum Version Comparison Staging</h4>
                </div>
                <span className="staging-badge">Comparison Ready</span>
              </div>
              <p className="staging-desc">
                Select the baseline syllabus (Previous Regulation) and the revised syllabus (Current Regulation) for upcoming cross-version gap analysis.
              </p>

              <div className="staging-selectors-grid">
                <div className="staging-select-box">
                  <label htmlFor="base-syllabus-select">
                    <span className="version-tag base-tag">Base / Previous Syllabus (v1)</span>
                  </label>
                  <select
                    id="base-syllabus-select"
                    value={baseDocId}
                    onChange={(e) => setBaseDocId(e.target.value)}
                  >
                    {successfulDocuments.map((doc) => (
                      <option key={`base-${doc.doc_id}`} value={doc.doc_id}>
                        {doc.filename} ({doc.total_pages} pages)
                      </option>
                    ))}
                  </select>
                </div>

                <div className="staging-arrow">
                  <ArrowRight size={20} />
                </div>

                <div className="staging-select-box">
                  <label htmlFor="target-syllabus-select">
                    <span className="version-tag target-tag">Target / Updated Syllabus (v2)</span>
                  </label>
                  <select
                    id="target-syllabus-select"
                    value={targetDocId}
                    onChange={(e) => setTargetDocId(e.target.value)}
                  >
                    {successfulDocuments.map((doc) => (
                      <option key={`target-${doc.doc_id}`} value={doc.doc_id}>
                        {doc.filename} ({doc.total_pages} pages)
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {baseDocId && targetDocId && baseDocId === targetDocId ? (
                <div className="staging-warning">
                  <AlertTriangle size={14} />
                  <span>Please choose two distinct syllabus documents for version comparison.</span>
                </div>
              ) : (
                baseDocument &&
                targetDocument && (
                  <div className="staging-summary-pill">
                    <Info size={14} />
                    <span>
                      Staged for comparison: <strong>{baseDocument.filename}</strong> (v1) vs{' '}
                      <strong>{targetDocument.filename}</strong> (v2)
                    </span>
                  </div>
                )
              )}

              {/* Staging Action Row (Single Consolidated Workspace Action Bar) */}
              <div className="staging-actions-row">
                <button
                  className={`btn ${activeMainTab === 'documents' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('documents')}
                  title="View uploaded syllabus documents and extracted academic structure"
                >
                  <FileText size={14} />
                  <span>Uploaded Syllabi &amp; Structure</span>
                </button>

                <button
                  className="btn btn-primary btn-compare-cta"
                  disabled={isComparing || !baseDocId || !targetDocId || baseDocId === targetDocId}
                  onClick={handleStartComparison}
                >
                  {isComparing ? (
                    <>
                      <RefreshCw size={15} className="spinner-icon" />
                      <span>{uploadProgressText || 'Comparing Syllabuses...'}</span>
                    </>
                  ) : (
                    <>
                      <GitCompare size={15} />
                      <span>Compare Syllabuses (Dense Semantic Engine)</span>
                    </>
                  )}
                </button>

                {comparisonResult && (
                  <button
                    className={`btn ${activeMainTab === 'comparison' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                    onClick={() => setActiveMainTab('comparison')}
                  >
                    <ArrowRight size={14} />
                    <span>
                      View Comparison Results ({comparisonResult.comparison_statistics?.total_topics_analyzed || 0} Topics)
                    </span>
                  </button>
                )}

                <button
                  className={`btn ${activeMainTab === 'cri' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('cri')}
                  title="Evaluate Curriculum Readiness Index across 6 dimensions"
                >
                  <Award size={14} />
                  <span>Curriculum Readiness Index (CRI)</span>
                </button>

                <button
                  className={`btn ${activeMainTab === 'pcra' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('pcra')}
                  title="Analyze and compare curriculum risks across 6 vulnerability categories"
                >
                  <ShieldAlert size={14} />
                  <span>Risk Assessment (PCRA)</span>
                </button>

                <button
                  className={`btn ${activeMainTab === 'blooms' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('blooms')}
                  title="Evaluate learning outcomes across Revised Bloom's Taxonomy cognitive levels"
                >
                  <GraduationCap size={14} />
                  <span>Bloom's Taxonomy Evaluation</span>
                </button>

                <button
                  className={`btn ${activeMainTab === 'integrated' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('integrated')}
                  title="Open consolidated Integrated Curriculum Analytics Dashboard"
                >
                  <LayoutDashboard size={14} />
                  <span>Integrated Analytics Dashboard</span>
                </button>

                <button
                  className={`btn ${activeMainTab === 'reports' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('reports')}
                  title="Generate and export comprehensive academic PDF evaluation reports"
                >
                  <FileDown size={14} />
                  <span>Export PDF Report</span>
                </button>
              </div>

              {comparisonError && (
                <div className="staging-error-banner">
                  <XCircle size={15} />
                  <span>{comparisonError}</span>
                </div>
              )}
            </div>
          )}

          {/* Single-Document Workspace Navigation Fallback (when < 2 documents staged) */}
          {successfulDocuments.length < 2 && activeMainTab !== 'documents' && (
            <div className="single-doc-action-bar">
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => setActiveMainTab('documents')}
              >
                <FileText size={14} />
                <span>← Back to Uploaded Syllabi &amp; Structure</span>
              </button>
              <div className="single-doc-quick-modules">
                <button
                  className={`btn ${activeMainTab === 'cri' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('cri')}
                >
                  <Award size={14} />
                  <span>CRI</span>
                </button>
                <button
                  className={`btn ${activeMainTab === 'pcra' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('pcra')}
                >
                  <ShieldAlert size={14} />
                  <span>PCRA</span>
                </button>
                <button
                  className={`btn ${activeMainTab === 'blooms' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setActiveMainTab('blooms')}
                >
                  <GraduationCap size={14} />
                  <span>Bloom&apos;s Taxonomy</span>
                </button>
              </div>
            </div>
          )}

          {/* Main Workspace View Router */}
          {activeMainTab === 'reports' ? (
            <ReportGenerator
              documents={documents}
              baseDocId={baseDocId}
              targetDocId={targetDocId}
              onChangeBaseDoc={(id) => setBaseDocId(id)}
              onChangeTargetDoc={(id) => setTargetDocId(id)}
              onComparisonSynced={(comp) => setComparisonResult(comp)}
            />
          ) : activeMainTab === 'integrated' ? (
            <IntegratedAnalyticsDashboard
              documents={documents}
              baseDocId={baseDocId}
              targetDocId={targetDocId}
              onChangeBaseDoc={(id) => setBaseDocId(id)}
              onChangeTargetDoc={(id) => setTargetDocId(id)}
              onComparisonSynced={(comp) => setComparisonResult(comp)}
              onNavigateModule={(tabName) => setActiveMainTab(tabName)}
            />
          ) : activeMainTab === 'comparison' && comparisonResult ? (
            <ComparisonWorkspace
              comparisonResult={comparisonResult}
              onUpdateComparison={setComparisonResult}
              baseDoc={baseDocument}
              targetDoc={targetDocument}
            />
          ) : activeMainTab === 'cri' ? (
            <CurriculumReadinessDashboard
              documents={documents}
              activeDocId={activeDocId}
              baseDocId={baseDocId}
              targetDocId={targetDocId}
              onSelectDoc={(id) => setActiveDocId(id)}
            />
          ) : activeMainTab === 'pcra' ? (
            <CurriculumRiskDashboard
              documents={documents}
              activeDocId={activeDocId}
              baseDocId={baseDocId}
              targetDocId={targetDocId}
              onSelectDoc={(id) => setActiveDocId(id)}
            />
          ) : activeMainTab === 'blooms' ? (
            <BloomsTaxonomyDashboard
              documents={documents}
              activeDocId={activeDocId}
              baseDocId={baseDocId}
              targetDocId={targetDocId}
              onSelectDoc={(id) => setActiveDocId(id)}
            />
          ) : (
            <>
              {/* Uploaded Documents Grid */}
          <div className="documents-list-section">
            <div className="documents-list-header">
              <span className="section-label">
                Uploaded Documents ({documents.length})
              </span>
              <span className="section-hint">Click a card to inspect academic units & topics</span>
            </div>

            <div className="documents-grid">
              {documents.map((doc) => {
                const isSelected = doc.doc_id === activeDocId;
                const isBase = doc.doc_id === baseDocId;
                const isTarget = doc.doc_id === targetDocId;
                const isStructuringThis = structuringDocIds.has(doc.doc_id);
                const hasStructure = Boolean(doc.structured_data);

                return (
                  <div
                    key={doc.doc_id}
                    className={`doc-card ${isSelected ? 'selected' : ''} ${!doc.success ? 'card-failed' : ''}`}
                    onClick={() => setActiveDocId(doc.doc_id)}
                  >
                    <div className="doc-card-top">
                      <div className={`doc-card-icon ${doc.success ? 'blue' : 'red'}`}>
                        <FileText size={18} />
                      </div>
                      <div className="doc-card-tags">
                        {isBase && <span className="version-tag base-tag">Base (v1)</span>}
                        {isTarget && <span className="version-tag target-tag">Target (v2)</span>}
                        <button
                          className="doc-remove-btn"
                          title="Remove document"
                          onClick={(e) => handleRemoveDocument(doc.doc_id, e)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </div>

                    <div className="doc-card-body">
                      <div className="doc-card-name" title={doc.filename}>
                        {doc.filename}
                      </div>

                      {doc.success ? (
                        <div className="doc-card-stats">
                          <span>{doc.total_pages} pages</span>
                          <span>•</span>
                          <span>{doc.extracted_characters.toLocaleString()} chars</span>
                          {doc.file_size_bytes > 0 && (
                            <>
                              <span>•</span>
                              <span>{formatFileSize(doc.file_size_bytes)}</span>
                            </>
                          )}
                        </div>
                      ) : (
                        <div className="doc-card-error">
                          <XCircle size={13} />
                          <span>{doc.error || 'Extraction failed'}</span>
                        </div>
                      )}

                      {/* Structuring Status Bar */}
                      {doc.success && (
                        <div className="doc-card-structure-status">
                          {hasStructure ? (
                            <div className="structure-card-actions-row">
                              <div className="structure-ready-pill">
                                <Sparkles size={12} className="sparkle-icon" />
                                <span>
                                  {doc.structured_data.extraction_statistics?.units_identified || 0} Units •{' '}
                                  {doc.structured_data.extraction_statistics?.topics_identified || 0} Topics
                                </span>
                              </div>
                              <div className="structure-card-buttons-group">
                                <button
                                  className="btn-cri-pill"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveDocId(doc.doc_id);
                                    setActiveMainTab('cri');
                                  }}
                                  title="Evaluate Curriculum Readiness Index (CRI) for this syllabus"
                                >
                                  <Award size={11} />
                                  <span>CRI</span>
                                </button>
                                <button
                                  className="btn-pcra-pill"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveDocId(doc.doc_id);
                                    setActiveMainTab('pcra');
                                  }}
                                  title="Analyze Curriculum Risks (PCRA) for this syllabus"
                                >
                                  <ShieldAlert size={11} />
                                  <span>Risks</span>
                                </button>
                                <button
                                  className="btn-blooms-pill"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveDocId(doc.doc_id);
                                    setActiveMainTab('blooms');
                                  }}
                                  title="Evaluate Bloom's Taxonomy learning outcomes for this syllabus"
                                  style={{
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '0.25rem',
                                    padding: '0.2rem 0.5rem',
                                    borderRadius: '1rem',
                                    fontSize: '0.6875rem',
                                    fontWeight: 700,
                                    backgroundColor: '#e0e7ff',
                                    color: '#4338ca',
                                    border: '1px solid #c7d2fe',
                                    cursor: 'pointer',
                                    transition: 'all 0.15s ease',
                                  }}
                                >
                                  <GraduationCap size={11} />
                                  <span>Bloom's</span>
                                </button>
                              </div>
                            </div>
                          ) : (
                            <button
                              className="btn btn-structure-mini"
                              onClick={(e) => handleStructureDocument(doc.doc_id, e)}
                              disabled={isStructuringThis}
                            >
                              {isStructuringThis ? (
                                <>
                                  <RefreshCw size={11} className="spinner-icon" />
                                  <span>Structuring...</span>
                                </>
                              ) : (
                                <>
                                  <Sparkles size={11} />
                                  <span>Structure Syllabus</span>
                                </>
                              )}
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="doc-card-footer">
                      {doc.success ? (
                        <span className={`status-badge ${hasStructure ? 'green' : 'blue'}`}>
                          {hasStructure ? 'Structured' : 'Extracted'}
                        </span>
                      ) : (
                        <span className="status-badge red">Failed</span>
                      )}
                      <span className="doc-id-label">ID: {doc.doc_id}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Active Document Inspector Viewer */}
          {activeDoc && (
            <div className="extraction-result-card">
              {/* Document Meta Header */}
              <div className="result-meta-bar">
                <div className="meta-left">
                  <div className={`doc-icon-box ${activeDoc.success ? 'blue' : 'red'}`}>
                    <FileText size={22} className="doc-icon" />
                  </div>
                  <div className="doc-details">
                    <span className="doc-filename">{activeDoc.filename}</span>
                    <span className="doc-size-badge">
                      Document ID: <code>{activeDoc.doc_id}</code> •{' '}
                      {activeDoc.file_size_bytes ? formatFileSize(activeDoc.file_size_bytes) : 'PDF'}
                    </span>
                  </div>
                </div>

                <div className="meta-stats-chips">
                  {structuredData?.parsing_quality && (
                    <div
                      className={`meta-chip chip-quality quality-${structuredData.parsing_quality.rating?.toLowerCase() || 'high'}`}
                      title={structuredData.parsing_quality.metadata_completeness}
                    >
                      <ShieldCheck size={14} />
                      <span>Quality: <strong>{structuredData.parsing_quality.score}%</strong> ({structuredData.parsing_quality.rating})</span>
                    </div>
                  )}
                  {structuredData && (
                    <div className="meta-chip chip-primary">
                      <Award size={14} />
                      <span>{structuredData.metadata?.regulation_year !== 'Not identified' ? `Reg. ${structuredData.metadata?.regulation_year}` : 'Curriculum'}</span>
                    </div>
                  )}
                  <div className="meta-chip">
                    <Layers size={14} />
                    <span><strong>{activeDoc.total_pages}</strong> Pages</span>
                  </div>
                  <div className="meta-chip">
                    <FileText size={14} />
                    <span><strong>{activeDoc.extracted_characters?.toLocaleString() || 0}</strong> Characters</span>
                  </div>
                  {activeDoc.success && !structuredData && (
                    <button
                      className="btn btn-primary btn-sm"
                      onClick={() => handleStructureDocument(activeDoc.doc_id)}
                      disabled={structuringDocIds.has(activeDoc.doc_id)}
                    >
                      {structuringDocIds.has(activeDoc.doc_id) ? (
                        <RefreshCw size={13} className="spinner-icon" />
                      ) : (
                        <Sparkles size={13} />
                      )}
                      <span>
                        {structuringDocIds.has(activeDoc.doc_id) ? 'Structuring...' : 'Structure Syllabus'}
                      </span>
                    </button>
                  )}
                </div>
              </div>

              {/* OCR Scanned Document Notice Banner */}
              {(activeDoc.ocr_required || structuredData?.parsing_quality?.ocr_required) && (
                <div className="alert alert-warning ocr-alert">
                  <AlertTriangle size={18} className="alert-icon" />
                  <div className="alert-content">
                    <strong>Optical Character Recognition (OCR) Required:</strong>
                    <p>
                      No selectable digital text stream was detected in <em>{activeDoc.filename}</em>. This document is a scanned image-only PDF.
                      CurricuLens upholds academic integrity with zero synthetic hallucination. Please upload a digital text-layer PDF or apply OCR preprocessing.
                    </p>
                  </div>
                </div>
              )}

              {/* Viewer Mode Tabs Switcher */}
              <div className="viewer-mode-bar">
                <div className="mode-tabs">
                  <button
                    className={`mode-tab-btn ${viewerMode === 'structure' ? 'active' : ''}`}
                    onClick={() => setViewerMode('structure')}
                  >
                    <GraduationCap size={15} />
                    <span>Academic Structure</span>
                    {structuredData && <span className="tab-pill">Ready</span>}
                  </button>
                  <button
                    className={`mode-tab-btn ${viewerMode === 'raw' ? 'active' : ''}`}
                    onClick={() => setViewerMode('raw')}
                  >
                    <FileText size={15} />
                    <span>Raw Extracted Text</span>
                  </button>
                </div>
              </div>

              {/* View 1: Academic Structure Preview */}
              {viewerMode === 'structure' && (
                <div className="structure-preview-pane">
                  {!structuredData ? (
                    <div className="unstructured-callout">
                      <div className="callout-icon-box">
                        <Sparkles size={32} />
                      </div>
                      <h4>Structured Academic Information Not Yet Extracted</h4>
                      <p>
                        Run the academic syllabus parser to extract course metadata, units, topics, subtopics, and Course Outcomes (COs).
                      </p>
                      <button
                        className="btn btn-primary"
                        onClick={() => handleStructureDocument(activeDoc.doc_id)}
                        disabled={structuringDocIds.has(activeDoc.doc_id)}
                      >
                        {structuringDocIds.has(activeDoc.doc_id) ? (
                          <>
                            <RefreshCw size={15} className="spinner-icon" />
                            <span>Structuring Syllabus...</span>
                          </>
                        ) : (
                          <>
                            <Sparkles size={15} />
                            <span>Structure This Syllabus</span>
                          </>
                        )}
                      </button>
                    </div>
                  ) : (
                    <div className="structured-content-container">
                      {/* Metadata Summary Banner */}
                      <div className="curriculum-meta-grid">
                        {structuredData.metadata?.university && structuredData.metadata.university !== 'Not identified' && (
                          <div className="meta-card">
                            <span className="meta-card-label">University</span>
                            <span className="meta-card-value">{structuredData.metadata.university}</span>
                          </div>
                        )}
                        {structuredData.metadata?.institution && structuredData.metadata.institution !== 'Not identified' && (
                          <div className="meta-card">
                            <span className="meta-card-label">Institution / College</span>
                            <span className="meta-card-value">{structuredData.metadata.institution}</span>
                          </div>
                        )}
                        {structuredData.metadata?.department && structuredData.metadata.department !== 'Not identified' && (
                          <div className="meta-card">
                            <span className="meta-card-label">Department</span>
                            <span className="meta-card-value">{structuredData.metadata.department}</span>
                          </div>
                        )}
                        <div className="meta-card">
                          <span className="meta-card-label">Programme</span>
                          <span className="meta-card-value">
                            {structuredData.metadata?.programme || 'Not identified'}
                          </span>
                        </div>
                        {structuredData.metadata?.degree_type && structuredData.metadata.degree_type !== 'Not identified' && (
                          <div className="meta-card">
                            <span className="meta-card-label">Degree Type</span>
                            <span className="meta-card-value">{structuredData.metadata.degree_type}</span>
                          </div>
                        )}
                        <div className="meta-card">
                          <span className="meta-card-label">Scheme / Regulation</span>
                          <span className="meta-card-value highlight">
                            {structuredData.metadata?.regulation_year !== 'Not identified'
                              ? `Scheme ${structuredData.metadata?.regulation_year}`
                              : 'Not identified'}
                          </span>
                        </div>
                        {structuredData.metadata?.academic_year && structuredData.metadata.academic_year !== 'Not identified' && (
                          <div className="meta-card">
                            <span className="meta-card-label">Academic Year</span>
                            <span className="meta-card-value">{structuredData.metadata.academic_year}</span>
                          </div>
                        )}
                        <div className="meta-card">
                          <span className="meta-card-label">Semester</span>
                          <span className="meta-card-value">
                            {structuredData.metadata?.semester !== 'Not identified'
                              ? `Semester ${structuredData.metadata?.semester}`
                              : 'Not identified'}
                          </span>
                        </div>
                        <div className="meta-card">
                          <span className="meta-card-label">Identified Subjects</span>
                          <span className="meta-card-value">
                            {structuredData.extraction_statistics?.subjects_identified || (structuredData.subjects?.length || 1)} Subjects
                          </span>
                        </div>
                      </div>

                      {/* Extraction Statistics Metrics */}
                      <div className="stats-metric-strip">
                        <div className="stat-pill">
                          <span className="stat-pill-num">
                            {structuredData.extraction_statistics?.subjects_identified || structuredData.subjects?.length || 0}
                          </span>
                          <span className="stat-pill-label">Subjects Parsed</span>
                        </div>
                        <div className="stat-pill">
                          <span className="stat-pill-num">
                            {structuredData.extraction_statistics?.units_identified || 0}
                          </span>
                          <span className="stat-pill-label">Units / Modules</span>
                        </div>
                        <div className="stat-pill">
                          <span className="stat-pill-num">
                            {structuredData.extraction_statistics?.topics_identified || 0}
                          </span>
                          <span className="stat-pill-label">Academic Topics</span>
                        </div>
                        <div className="stat-pill">
                          <span className="stat-pill-num">
                            {structuredData.extraction_statistics?.course_outcomes_identified || 0}
                          </span>
                          <span className="stat-pill-label">Course Outcomes (COs)</span>
                        </div>
                        {structuredData.parsing_quality && (
                          <div className={`stat-pill quality-pill-${structuredData.parsing_quality.rating?.toLowerCase() || 'high'}`}>
                            <span className="stat-pill-num">
                              {structuredData.parsing_quality.score}%
                            </span>
                            <span className="stat-pill-label">Quality Score ({structuredData.parsing_quality.rating})</span>
                          </div>
                        )}
                      </div>

                      {/* Parsing Warnings (if any) */}
                      {structuredData.parsing_warnings &&
                        structuredData.parsing_warnings.length > 0 && (
                          <div className="alert alert-warning">
                            <AlertTriangle size={18} className="alert-icon" />
                            <div className="alert-content">
                              <strong>Extraction Notices & Traceability:</strong>
                              <ul className="warnings-list">
                                {structuredData.parsing_warnings.map((w, i) => (
                                  <li key={i}>{w}</li>
                                ))}
                              </ul>
                            </div>
                          </div>
                        )}

                      {/* Multi-Subject Interactive Filter Tab Bar */}
                      {structuredData.subjects && structuredData.subjects.length > 1 && (
                        <div className="subject-filter-nav">
                          <span className="filter-nav-label">Filter Subject:</span>
                          <div className="filter-nav-buttons">
                            <button
                              className={`filter-btn ${selectedSubjectCode === 'ALL' ? 'active' : ''}`}
                              onClick={() => setSelectedSubjectCode('ALL')}
                            >
                              All Subjects ({structuredData.subjects.length})
                            </button>
                            {structuredData.subjects.map((s) => (
                              <button
                                key={s.subject_code}
                                className={`filter-btn ${selectedSubjectCode === s.subject_code ? 'active' : ''}`}
                                onClick={() => setSelectedSubjectCode(s.subject_code)}
                              >
                                <span className="btn-code">{s.subject_code}</span>
                                <span className="btn-title-hint">{s.subject_title}</span>
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Subject Breakdown */}
                      {(selectedSubjectCode === 'ALL'
                        ? structuredData.subjects
                        : structuredData.subjects?.filter((s) => s.subject_code === selectedSubjectCode)
                      )?.map((sub, sIdx) => (
                        <div key={sub.subject_code || sIdx} className="subject-container-card">
                          <div className="subject-header">
                            <div className="subject-title-box">
                              <span className="subject-code-tag">
                                {sub.subject_code !== 'Not identified'
                                  ? sub.subject_code
                                  : 'Course'}
                              </span>
                              <h4 className="subject-title">{sub.subject_title}</h4>
                              {sub.source_page && (
                                <span className="source-page-badge" title="Source page range in syllabus PDF">
                                  Pages {sub.source_page}{sub.source_page_end && sub.source_page_end !== sub.source_page ? `–${sub.source_page_end}` : ''}
                                </span>
                              )}
                            </div>

                            <div className="subject-attributes">
                              {sub.credits && (
                                <span className="attribute-chip">
                                  <strong>{sub.credits}</strong> Credits
                                </span>
                              )}
                              {sub.cie_marks && sub.see_marks && (
                                <span className="attribute-chip">
                                  CIE: {sub.cie_marks} / SEE: {sub.see_marks} ({sub.total_marks || 100} Marks)
                                </span>
                              )}
                              {sub.teaching_hours && (
                                <span className="attribute-chip">
                                  <Clock size={12} />
                                  <span>{sub.teaching_hours}</span>
                                </span>
                              )}
                              {sub.examination_type && (
                                <span className="attribute-chip">
                                  <span>{sub.examination_type}</span>
                                </span>
                              )}
                            </div>
                          </div>

                          {/* Units & Topics List */}
                          <div className="units-section">
                            <h5 className="sub-section-title">
                              <BookOpen size={15} />
                              <span>Course Units & Topics ({sub.units?.length || 0})</span>
                            </h5>

                            <div className="units-accordion">
                              {sub.units?.map((u) => (
                                <div key={u.unit_number} className="unit-card">
                                  <div className="unit-card-header">
                                    <span className="unit-badge">Unit {u.unit_number}</span>
                                    <h6 className="unit-heading">{u.unit_title}</h6>
                                    {u.source_page && (
                                      <span className="unit-source-badge">
                                        Page {u.source_page}
                                      </span>
                                    )}
                                    <span className="unit-topics-count">
                                      {u.topics?.length || 0} Topics
                                    </span>
                                  </div>

                                  <div className="unit-topics-body">
                                    <div className="topics-tags-wrapper">
                                      {u.topics?.map((topicItem, tIdx) => {
                                        const topicText = typeof topicItem === 'object' ? topicItem.topic : topicItem;
                                        const topicPage = typeof topicItem === 'object' ? topicItem.source_page : null;
                                        return (
                                          <span key={tIdx} className="topic-tag">
                                            <span>{topicText}</span>
                                            {topicPage && (
                                              <span className="topic-page-pill" title={`Source Page ${topicPage}`}>
                                                p.{topicPage}
                                              </span>
                                            )}
                                          </span>
                                        );
                                      })}
                                    </div>

                                    {u.subtopics && u.subtopics.length > 0 && (
                                      <div className="subtopics-drawer">
                                        <span className="subtopics-label">Subtopics / Focus:</span>
                                        <div className="subtopics-tags-wrapper">
                                          {u.subtopics.map((subtop, stIdx) => {
                                            const subText = typeof subtop === 'object' ? subtop.subtopic || subtop.topic : subtop;
                                            return (
                                              <span key={stIdx} className="subtopic-tag">
                                                {subText}
                                              </span>
                                            );
                                          })}
                                        </div>
                                      </div>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>

                          {/* Course Objectives Section */}
                          {sub.course_objectives && sub.course_objectives.length > 0 && (
                            <div className="objectives-section">
                              <h5 className="sub-section-title">
                                <Target size={15} />
                                <span>Course Objectives ({sub.course_objectives.length})</span>
                              </h5>
                              <div className="objectives-grid">
                                {sub.course_objectives.map((obj, oIdx) => (
                                  <div key={oIdx} className="objective-card">
                                    <div className="outcome-top-bar">
                                      <span className="objective-id-badge">{obj.objective_id}</span>
                                      {obj.source_page && (
                                        <span className="outcome-source-page">Page {obj.source_page}</span>
                                      )}
                                    </div>
                                    <p className="outcome-text">{obj.description}</p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Course Outcomes Section */}
                          {sub.course_outcomes && sub.course_outcomes.length > 0 && (
                            <div className="outcomes-section">
                              <h5 className="sub-section-title">
                                <Award size={15} />
                                <span>Course Outcomes (COs) ({sub.course_outcomes.length})</span>
                              </h5>

                              <div className="outcomes-grid">
                                {sub.course_outcomes.map((co, cIdx) => (
                                  <div key={cIdx} className="outcome-card">
                                    <div className="outcome-top-bar">
                                      <span className="outcome-id-badge">{co.outcome_id}</span>
                                      {co.source_page && (
                                        <span className="outcome-source-page">Page {co.source_page}</span>
                                      )}
                                    </div>
                                    <p className="outcome-text">{co.description}</p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* View 2: Raw Extracted Text View (Preserved) */}
              {viewerMode === 'raw' && (
                <div className="raw-preview-pane">
                  <div className="preview-controls">
                    <div className="tabs-group">
                      <button
                        className={`tab-btn ${rawTab === 'full' ? 'active' : ''}`}
                        onClick={() => setRawTab('full')}
                      >
                        Full Syllabus Text
                      </button>
                      <button
                        className={`tab-btn ${rawTab === 'pages' ? 'active' : ''}`}
                        onClick={() => setRawTab('pages')}
                      >
                        Page-by-Page View ({activeDoc.total_pages})
                      </button>
                    </div>

                    <div className="preview-actions">
                      {rawTab === 'pages' && (
                        <div className="page-selector">
                          <label htmlFor="page-select">Page:</label>
                          <select
                            id="page-select"
                            value={selectedPage}
                            onChange={(e) => setSelectedPage(Number(e.target.value))}
                          >
                            {activeDoc.pages.map((p) => (
                              <option key={p.page_number} value={p.page_number}>
                                Page {p.page_number} ({p.character_count} chars)
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <button className="btn btn-secondary btn-sm" onClick={handleCopyText}>
                        {copied ? <Check size={14} className="text-green" /> : <Copy size={14} />}
                        <span>{copied ? 'Copied!' : 'Copy Text'}</span>
                      </button>
                    </div>
                  </div>

                  <div className="extracted-text-viewer">
                    {rawTab === 'full' ? (
                      activeDoc.full_text ? (
                        <pre className="text-preview-content">{activeDoc.full_text}</pre>
                      ) : (
                        <div className="empty-text-notice">
                          <p>No text could be extracted from this document.</p>
                        </div>
                      )
                    ) : (
                      <div>
                        <div className="page-view-header">
                          <span>Page {selectedPage} of {activeDoc.total_pages}</span>
                          <span>{activeDoc.pages[selectedPage - 1]?.character_count || 0} characters</span>
                        </div>
                        {activeDoc.pages[selectedPage - 1]?.text ? (
                          <pre className="text-preview-content">
                            {activeDoc.pages[selectedPage - 1]?.text}
                          </pre>
                        ) : (
                          <div className="empty-text-notice">
                            <p>Page {selectedPage} contains no embedded text (blank or image page).</p>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
