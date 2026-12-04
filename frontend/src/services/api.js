/**
 * CurricuLens API Client Service
 * Provides communication utilities with the FastAPI backend.
 */

export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001';
export const AUTH_TOKEN_KEY = 'curriculens_auth_token';

export function getStoredAuthToken() {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function setStoredAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(AUTH_TOKEN_KEY, token);
    } else {
      window.localStorage.removeItem(AUTH_TOKEN_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode errors cleanly
  }
}

export function clearStoredAuthToken() {
  setStoredAuthToken('');
}

export const UNAUTHORIZED_EVENT = 'curriculens:unauthorized';

function buildAuthHeaders(extra = {}) {
  const token = getStoredAuthToken();
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

async function authorizedFetch(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: buildAuthHeaders(options.headers || {}),
  });

  if (response.status === 401) {
    clearStoredAuthToken();
    let detailMsg = 'Your session has expired or is unauthorized. Please sign in again.';
    try {
      const cloned = response.clone();
      const errJson = await cloned.json();
      if (errJson?.detail) detailMsg = errJson.detail;
    } catch {
      // Ignore JSON parsing failure on 401 body
    }
    window.dispatchEvent(
      new CustomEvent(UNAUTHORIZED_EVENT, { detail: { message: detailMsg } })
    );
  }

  return response;
}

export async function fetchHealthStatus() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP Error: ${response.status}`);
    }

    const data = await response.json();
    return {
      connected: true,
      status: data.status,
      application: data.application,
      url: API_BASE_URL,
    };
  } catch (error) {
    return {
      connected: false,
      status: 'offline',
      error: error.message,
      url: API_BASE_URL,
    };
  }
}

export async function fetchRootInfo() {
  try {
    const response = await fetch(`${API_BASE_URL}/`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP Error: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    return { error: error.message };
  }
}

/**
 * Uploads a syllabus PDF to the backend for text extraction.
 * Uses multipart/form-data FormData without manual Content-Type header.
 * @param {File} file - The PDF File object from file input or drag-and-drop
 * @returns {Promise<Object>} Extraction results including pages and statistics
 */
export async function uploadSyllabusPdf(file) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await authorizedFetch(`${API_BASE_URL}/api/upload`, {
    method: 'POST',
    body: formData,
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage = data.detail || data.message || `Upload failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Uploads multiple syllabus PDFs to the backend in a single request.
 * Preserves individual document extraction results.
 * @param {File[]} files - Array of PDF File objects
 * @returns {Promise<Object>} Object with documents array, total_successful, etc.
 */
export async function uploadMultipleSyllabusPdfs(files) {
  const formData = new FormData();
  for (const file of files) {
    formData.append('files', file);
  }

  const response = await authorizedFetch(`${API_BASE_URL}/api/upload/multiple`, {
    method: 'POST',
    body: formData,
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Upload failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Structures an uploaded syllabus document by extracting metadata, units, topics, and course outcomes.
 * @param {string} docId - The unique document identifier
 * @returns {Promise<Object>} Structured academic data response
 */
export async function structureSyllabus(docId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/structure/${encodeURIComponent(docId)}`, {
    method: 'POST',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Structuring failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Structures multiple uploaded syllabus documents in a batch.
 * @param {string[]} docIds - Array of document identifiers
 * @returns {Promise<Object>} Batch structuring result object
 */
export async function structureMultipleSyllabuses(docIds) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/structure/multiple`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({ doc_ids: docIds }),
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Batch structuring failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Runs dense semantic comparison between two syllabus documents.
 * @param {string} baseDocId - Base syllabus document ID (v1)
 * @param {string} targetDocId - Target syllabus document ID (v2)
 * @param {Object} [config] - Optional matching thresholds and model name
 * @returns {Promise<Object>} Comprehensive comparison result
 */
export async function compareSyllabuses(baseDocId, targetDocId, config = {}) {
  const payload = {
    base_doc_id: baseDocId,
    target_doc_id: targetDocId,
    model_name: config.modelName || 'all-MiniLM-L6-v2',
    unchanged_threshold: config.unchangedThreshold !== undefined ? config.unchangedThreshold : 0.82,
    modified_threshold: config.modifiedThreshold !== undefined ? config.modifiedThreshold : 0.60,
    review_threshold: config.reviewThreshold !== undefined ? config.reviewThreshold : 0.45,
  };

  const response = await authorizedFetch(`${API_BASE_URL}/api/compare`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Comparison failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Retrieves a persisted syllabus comparison result by its comparison ID.
 * @param {string} comparisonId - The unique comparison identifier
 * @returns {Promise<Object>} Comparison result
 */
export async function fetchComparison(comparisonId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/compare/${encodeURIComponent(comparisonId)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Failed to fetch comparison with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Submits a manual review decision for an ambiguous or disputed topic match.
 * @param {string} comparisonId - Comparison ID
 * @param {string} matchId - Topic match identifier
 * @param {string} action - 'confirm_match', 'reject_match', 'mark_added', 'mark_removed', etc.
 * @param {string} [userNotes] - Explanatory notes
 * @returns {Promise<Object>} Updated comparison response
 */
export async function submitReviewAction(comparisonId, matchId, action, userNotes = '') {
  const response = await authorizedFetch(`${API_BASE_URL}/api/compare/${encodeURIComponent(comparisonId)}/review`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({
      match_id: matchId,
      action: action,
      user_notes: userNotes,
    }),
  });

  const data = await response.json();

  if (!response.ok) {
    const errorMessage =
      data.detail || data.message || `Manual review submission failed with status ${response.status}`;
    throw new Error(errorMessage);
  }

  return data;
}

/**
 * Lists all previous comparison sessions.
 * @returns {Promise<Object>} List of comparisons
 */
export async function listComparisons() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/compare`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to list comparisons');
  }

  return data;
}

/**
 * ============================================================================
 * STAGE 6: CURRICULUM READINESS INDEX (CRI) API SERVICES
 * ============================================================================
 */

/**
 * Fetches the CRI evaluation framework metadata including dimensions,
 * default weights, interpretation bands, and Bloom's taxonomy definitions.
 * @returns {Promise<Object>} Framework metadata
 */
export async function fetchCRIFramework() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/cri/framework`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to fetch CRI framework metadata');
  }
  return data;
}

/**
 * Computes the Curriculum Readiness Index (CRI) for a structured syllabus document.
 * @param {string} docId - The unique document identifier
 * @param {Object} [customWeights] - Optional custom dimension weights
 * @returns {Promise<Object>} Full CRI evaluation analysis
 */
export async function analyzeCRI(docId, customWeights = null) {
  const payload = {
    doc_id: docId,
  };
  if (customWeights) {
    payload.weights = customWeights;
  }

  const response = await authorizedFetch(`${API_BASE_URL}/api/cri/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `CRI evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Compares two syllabus versions across all 6 CRI dimensions.
 * @param {string} baseDocId - Baseline syllabus document ID (v1)
 * @param {string} targetDocId - Target syllabus document ID (v2)
 * @param {Object} [customWeights] - Optional custom dimension weights
 * @param {string} [baseLabel] - Label for baseline
 * @param {string} [targetLabel] - Label for target
 * @returns {Promise<Object>} Comprehensive comparative CRI analysis
 */
export async function compareCRI(baseDocId, targetDocId, customWeights = null, baseLabel = 'Baseline Syllabus', targetLabel = 'Target Syllabus') {
  const payload = {
    base_doc_id: baseDocId,
    target_doc_id: targetDocId,
    base_label: baseLabel,
    target_label: targetLabel,
  };
  if (customWeights) {
    payload.weights = customWeights;
  }

  const response = await authorizedFetch(`${API_BASE_URL}/api/cri/compare`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Comparative CRI evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Retrieves a cached CRI analysis by analysis ID or document ID.
 * Automatically evaluates if not previously cached.
 * @param {string} idOrDocId - Analysis ID or Document ID
 * @returns {Promise<Object>} CRI analysis object
 */
export async function fetchCRIAnalysis(idOrDocId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/cri/${encodeURIComponent(idOrDocId)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to fetch CRI analysis with status ${response.status}`);
  }
  return data;
}

/**
 * Lists all previous CRI analyses.
 * @returns {Promise<Object>} List of analyses
 */
export async function listCRIAnalyses() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/cri/list`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to list CRI analyses');
  }
  return data;
}

/**
 * ============================================================================
 * STAGE 7: PREDICTIVE CURRICULUM RISK ASSESSMENT (PCRA) API SERVICES
 * ============================================================================
 */

/**
 * Fetches PCRA framework metadata including risk categories, severity bands,
 * review statuses, and scoring formulas.
 * @returns {Promise<Object>} Framework metadata
 */
export async function fetchPCRAFramework() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/pcra/framework`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to fetch PCRA framework metadata');
  }
  return data;
}

/**
 * Executes Predictive Curriculum Risk Assessment (PCRA) on a structured syllabus document.
 * @param {string} docId - The unique document identifier
 * @returns {Promise<Object>} Comprehensive PCRA risk evaluation response
 */
export async function analyzePCRA(docId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/pcra/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({ doc_id: docId }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `PCRA risk evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Compares curriculum risk registers across two syllabus versions (Baseline vs Target).
 * @param {string} baseDocId - Baseline syllabus document ID (v1)
 * @param {string} targetDocId - Target syllabus document ID (v2)
 * @param {string} [baseLabel] - Label for baseline
 * @param {string} [targetLabel] - Label for target
 * @returns {Promise<Object>} Comparative risk assessment analysis
 */
export async function comparePCRA(baseDocId, targetDocId, baseLabel = 'Baseline Syllabus', targetLabel = 'Target Syllabus') {
  const payload = {
    base_doc_id: baseDocId,
    target_doc_id: targetDocId,
    base_label: baseLabel,
    target_label: targetLabel,
  };

  const response = await authorizedFetch(`${API_BASE_URL}/api/pcra/compare`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Comparative risk evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Retrieves a cached PCRA analysis by analysis ID or document ID.
 * Automatically evaluates if not previously cached.
 * @param {string} idOrDocId - Analysis ID or Document ID
 * @returns {Promise<Object>} PCRA analysis object
 */
export async function fetchPCRAAnalysis(idOrDocId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/pcra/${encodeURIComponent(idOrDocId)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to fetch PCRA analysis with status ${response.status}`);
  }
  return data;
}

/**
 * Updates the review status and faculty notes for a specific risk record.
 * @param {string} idOrDocId - Analysis ID or Document ID
 * @param {string} riskId - The unique risk identifier
 * @param {string} newStatus - 'Open', 'Under Review', 'Resolved', 'Accepted Risk'
 * @param {string} [notes] - Optional explanatory review notes
 * @returns {Promise<Object>} Updated analysis object
 */
export async function updateRiskStatus(idOrDocId, riskId, newStatus, notes = '') {
  const response = await authorizedFetch(
    `${API_BASE_URL}/api/pcra/${encodeURIComponent(idOrDocId)}/risks/${encodeURIComponent(riskId)}/status`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: JSON.stringify({
        status: newStatus,
        notes: notes,
      }),
    }
  );

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to update risk status with status ${response.status}`);
  }
  return data;
}

/**
 * Lists all previous PCRA analyses.
 * @returns {Promise<Object>} List of analyses
 */
export async function listPCRAAnalyses() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/pcra/list`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to list PCRA analyses');
  }
  return data;
}

// ============================================================================
// Stage 8: Bloom's Taxonomy Outcome Evaluation API Client Methods
// ============================================================================

/**
 * Retrieves Bloom's Taxonomy framework metadata, 6 levels, rubrics, and disclaimers.
 * @returns {Promise<Object>} Framework metadata object
 */
export async function fetchBloomsFramework() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/framework`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to fetch Bloom\'s framework metadata');
  }
  return data;
}

/**
 * Triggers Bloom's Taxonomy classification and quality evaluation on a syllabus document.
 * @param {string} docId - Unique document identifier
 * @returns {Promise<Object>} Bloom's evaluation results
 */
export async function analyzeBlooms(docId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({ doc_id: docId }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Bloom's evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Compares Course Outcome Bloom's cognitive distributions between two syllabus versions.
 * @param {string} baseDocId - Baseline syllabus document ID
 * @param {string} targetDocId - Target syllabus document ID
 * @param {string} [baseLabel] - Optional human-readable baseline label
 * @param {string} [targetLabel] - Optional human-readable target label
 * @returns {Promise<Object>} Comparative Bloom's evaluation result
 */
export async function compareBlooms(baseDocId, targetDocId, baseLabel = 'Baseline Syllabus', targetLabel = 'Target Syllabus') {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/compare`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({
      base_doc_id: baseDocId,
      target_doc_id: targetDocId,
      base_label: baseLabel,
      target_label: targetLabel,
    }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Bloom's comparative evaluation failed with status ${response.status}`);
  }
  return data;
}

/**
 * Retrieves a cached Bloom's evaluation by analysis ID or document ID.
 * @param {string} idOrDocId - Analysis ID or Document ID
 * @returns {Promise<Object>} Bloom's analysis object
 */
export async function fetchBloomsAnalysis(idOrDocId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/analysis/${encodeURIComponent(idOrDocId)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to fetch Bloom's analysis with status ${response.status}`);
  }
  return data;
}

/**
 * Retrieves a cached Bloom's comparison by comparison ID.
 * @param {string} compId - Unique comparison identifier
 * @returns {Promise<Object>} Comparative Bloom's result
 */
export async function fetchBloomsComparison(compId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/comparison/${encodeURIComponent(compId)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to fetch Bloom's comparison with status ${response.status}`);
  }
  return data;
}

/**
 * Updates the review status, faculty notes, and optional overridden Bloom's level for a Course Outcome.
 * @param {string} idOrDocId - Analysis ID or Document ID
 * @param {string} outcomeId - Course Outcome ID (e.g. 'CO1')
 * @param {string} newStatus - 'Verified', 'Needs Faculty Review', 'Under Review', 'Disputed'
 * @param {string} [notes] - Optional explanatory review notes
 * @param {string} [overriddenLevel] - Optional faculty overridden level (e.g. 'Apply', 'Create')
 * @param {string} [subjectCode] - Subject code to uniquely identify outcome
 * @returns {Promise<Object>} Updated analysis object
 */
export async function updateBloomsReview(idOrDocId, outcomeId, newStatus, notes = '', overriddenLevel = null, subjectCode = '') {
  const response = await authorizedFetch(
    `${API_BASE_URL}/api/blooms/review/${encodeURIComponent(idOrDocId)}/${encodeURIComponent(outcomeId)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: JSON.stringify({
        status: newStatus,
        notes: notes,
        overridden_level: overriddenLevel,
        subject_code: subjectCode,
      }),
    }
  );

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to update Bloom's outcome review with status ${response.status}`);
  }
  return data;
}

/**
 * Lists all previous Bloom's analyses.
 * @returns {Promise<Object>} List of analyses
 */
export async function listBloomsAnalyses() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/blooms/list`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to list Bloom\'s analyses');
  }
  return data;
}

// ============================================================================
// Stage 9: Integrated Curriculum Analytics Dashboard API Client Methods
// ============================================================================

/**
 * Retrieves the consolidated Stage 5-8 curriculum analytics overview for a
 * baseline and target syllabus pair from existing persisted module stores.
 * @param {string} baseDocId - Baseline syllabus document ID
 * @param {string} targetDocId - Target syllabus document ID
 * @returns {Promise<Object>} Consolidated overview payload
 */
export async function fetchIntegratedOverview(baseDocId, targetDocId) {
  const params = new URLSearchParams({
    base_doc_id: baseDocId,
    target_doc_id: targetDocId,
  });
  const response = await authorizedFetch(`${API_BASE_URL}/api/analytics/overview?${params.toString()}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to load integrated overview (status ${response.status})`);
  }
  return data;
}

/**
 * Executes any unanalyzed Stage 5-8 modules for the selected syllabus pair
 * (or refreshes all if forceRefresh is true) and returns the updated overview.
 * @param {string} baseDocId - Baseline syllabus document ID
 * @param {string} targetDocId - Target syllabus document ID
 * @param {boolean} [forceRefresh=false] - Force re-evaluation of all modules
 * @returns {Promise<Object>} Consolidated overview payload
 */
export async function runIntegratedAnalytics(baseDocId, targetDocId, forceRefresh = false) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/analytics/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({
      base_doc_id: baseDocId,
      target_doc_id: targetDocId,
      force_refresh: forceRefresh,
    }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Integrated analytics execution failed (status ${response.status})`);
  }
  return data;
}

// ============================================================================
// Stage 10: Comprehensive PDF Report Generation & Export API Client Methods
// ============================================================================

/**
 * Generates a comprehensive PDF evaluation report on the backend.
 * @param {Object} payload - Report configuration and module inclusion flags
 * @returns {Promise<Object>} Generated report metadata including download_url
 */
export async function generatePdfReport(payload) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/reports/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `PDF report generation failed (status ${response.status})`);
  }
  return data;
}

/**
 * Downloads a generated PDF report as a genuine application/pdf Blob and triggers file save.
 * @param {string} reportIdOrFilename - Report ID or PDF filename
 * @param {string} [saveAsFilename] - Target filename for browser download
 * @returns {Promise<Blob>} Validated PDF Blob
 */
export async function downloadPdfReport(reportIdOrFilename, saveAsFilename = null) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/reports/download/${encodeURIComponent(reportIdOrFilename)}`, {
    method: 'GET',
    headers: {
      'Accept': 'application/pdf',
    },
  });

  if (!response.ok) {
    let errMsg = `PDF download failed (status ${response.status})`;
    try {
      const errData = await response.json();
      if (errData.detail) errMsg = errData.detail;
    } catch {
      // Ignore JSON parse fallback
    }
    throw new Error(errMsg);
  }

  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/pdf')) {
    throw new Error(`Expected application/pdf response, received ${contentType || 'unknown content type'}.`);
  }

  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = saveAsFilename || (reportIdOrFilename.endsWith('.pdf') ? reportIdOrFilename : `${reportIdOrFilename}.pdf`);
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => window.URL.revokeObjectURL(url), 1000);
  return blob;
}

/**
 * Lists previously generated PDF reports available on the backend.
 * @returns {Promise<Object>} List of report metadata entries
 */
export async function listPdfReports() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/reports/list`, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to list generated reports');
  }
  return data;
}

// ============================================================================
// Authentication & Document Persistence API Services
// ============================================================================

export async function registerUser({ name, email, password, confirmPassword }) {
  const response = await fetch(`${API_BASE_URL}/api/auth/register`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({
      name,
      email,
      password,
      confirm_password: confirmPassword,
    }),
  });

  const data = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg || JSON.stringify(item)).join('; ')
      : data.detail;
    throw new Error(detail || `Registration failed (status ${response.status})`);
  }

  if (data.token) {
    setStoredAuthToken(data.token);
  }
  return data;
}

export async function loginUser({ email, password }) {
  const response = await fetch(`${API_BASE_URL}/api/auth/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    body: JSON.stringify({ email, password }),
  });

  const data = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg || JSON.stringify(item)).join('; ')
      : data.detail;
    throw new Error(detail || `Login failed (status ${response.status})`);
  }

  if (data.token) {
    setStoredAuthToken(data.token);
  }
  return data;
}

export async function fetchCurrentUser() {
  const token = getStoredAuthToken();
  if (!token) {
    throw new Error('No active session token');
  }

  const response = await fetch(`${API_BASE_URL}/api/auth/me`, {
    method: 'GET',
    headers: buildAuthHeaders({ Accept: 'application/json' }),
  });

  const data = await response.json();
  if (!response.ok) {
    clearStoredAuthToken();
    throw new Error(data.detail || `Session expired (status ${response.status})`);
  }
  return data;
}

export async function logoutUser() {
  const token = getStoredAuthToken();
  try {
    if (token) {
      await fetch(`${API_BASE_URL}/api/auth/logout`, {
        method: 'POST',
        headers: buildAuthHeaders({ Accept: 'application/json' }),
      });
    }
  } finally {
    clearStoredAuthToken();
  }
}

export async function listStoredDocuments() {
  const response = await authorizedFetch(`${API_BASE_URL}/api/documents`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Failed to list stored documents (status ${response.status})`);
  }
  return data;
}

export async function fetchStoredDocument(docId) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/documents/${encodeURIComponent(docId)}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Document '${docId}' could not be loaded (status ${response.status})`);
  }
  return data;
}
