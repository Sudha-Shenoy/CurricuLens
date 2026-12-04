/**
 * Centralized CurricuLens API Configuration
 *
 * Resolves the backend base URL safely for both local Vite development
 * and production Render deployments without leaking localhost fallbacks
 * into production builds.
 */

const PRODUCTION_API_BASE_URL = 'https://curriculens-backend.onrender.com';

/**
 * Normalize a configured API base URL by removing whitespace, trailing slashes,
 * and an accidental trailing `/api` segment so endpoint builders never produce
 * malformed URLs or duplicate `/api/api/...` paths.
 */
export function normalizeApiBaseUrl(rawUrl) {
  if (typeof rawUrl !== 'string') {
    return '';
  }

  let normalized = rawUrl.trim().replace(/\/+$/, '');
  normalized = normalized.replace(/\/api$/i, '').replace(/\/+$/, '');
  return normalized;
}

/**
 * Resolve the active backend base URL.
 * - Prefers `VITE_API_BASE_URL`, then legacy `VITE_API_URL`.
 * - Falls back to `http://127.0.0.1:8001` only in Vite dev mode (`import.meta.env.DEV`),
 *   so Vite dead-code elimination removes local dev URLs from `dist/` in production.
 * - Falls back to the Render production backend URL in production builds.
 */
export function resolveApiBaseUrl() {
  const configured = normalizeApiBaseUrl(
    import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || ''
  );

  if (configured) {
    return configured;
  }

  if (import.meta.env.DEV) {
    return 'http://127.0.0.1:8001';
  }

  return PRODUCTION_API_BASE_URL;
}

export const API_BASE_URL = resolveApiBaseUrl();

/**
 * Construct an absolute backend request URL from a relative endpoint path.
 * Collapses accidental duplicate slashes and duplicate leading `/api` prefixes.
 */
export function buildApiUrl(path = '') {
  if (!path) {
    return API_BASE_URL;
  }

  if (/^https?:\/\//i.test(path)) {
    return path;
  }

  const normalizedPath = `/${String(path).trim().replace(/^\/+/, '')}`.replace(
    /^\/api\/api(?=\/|$)/i,
    '/api'
  );

  return `${API_BASE_URL}${normalizedPath}`;
}
