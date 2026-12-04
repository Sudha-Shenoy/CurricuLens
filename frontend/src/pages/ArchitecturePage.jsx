import React from 'react';
import {
  ArrowLeft,
  ArrowRight,
  User,
  Monitor,
  Server,
  FileText,
  GitCompare,
  Cpu,
  BarChart3,
  FileDown,
  Database,
  Layers,
  Code2,
  ShieldCheck,
  Workflow,
} from 'lucide-react';

const ARCH_PIPELINE_NODES = [
  { label: 'User', sub: 'Faculty / BoS Reviewer', icon: User, tone: 'slate' },
  { label: 'React Frontend', sub: 'Vite + Recharts UI', icon: Monitor, tone: 'blue' },
  { label: 'FastAPI Backend', sub: 'Python REST APIs', icon: Server, tone: 'indigo' },
  { label: 'PDF Extraction & Structuring', sub: 'PyMuPDF + Parser', icon: FileText, tone: 'sky' },
  { label: 'Semantic Comparison', sub: 'all-MiniLM-L6-v2', icon: GitCompare, tone: 'teal' },
  { label: "CRI / PCRA / Bloom's Engines", sub: 'Evaluation Logic', icon: Cpu, tone: 'purple' },
  { label: 'Integrated Analytics', sub: 'Cross-Module Synthesis', icon: BarChart3, tone: 'blue' },
  { label: 'PDF Report Generation', sub: 'ReportLab Vector PDF', icon: FileDown, tone: 'emerald' },
];

const TECH_STACK_GROUPS = [
  {
    category: 'Frontend',
    icon: Monitor,
    tone: 'blue',
    items: [
      { name: 'React (v18.3)', detail: 'Component-driven UI, workspace state synchronization, and client-side view navigation' },
      { name: 'Vite (v5.3)', detail: 'Fast development server and optimized production asset bundler' },
      { name: 'JavaScript (ES Modules / JSX)', detail: 'Interactive dashboard views, API client integration, and state persistence' },
      { name: 'Recharts', detail: 'Responsive radar charts and bar charts across CRI, PCRA, Bloom’s, and Integrated views' },
      { name: 'Lucide React', detail: 'Consistent iconography across workspaces and navigation' },
    ],
  },
  {
    category: 'Backend',
    icon: Server,
    tone: 'indigo',
    items: [
      { name: 'Python', detail: 'Core backend runtime powering text processing, evaluation rules, and NLP pipelines' },
      { name: 'FastAPI', detail: 'Modular REST API routing, Pydantic request/response validation, and OpenAPI schema' },
      { name: 'REST APIs (Uvicorn ASGI)', detail: 'Endpoints across auth, upload, structuring, compare, CRI, PCRA, Bloom’s, analytics, and reports' },
    ],
  },
  {
    category: 'PDF Processing',
    icon: FileText,
    tone: 'teal',
    items: [
      { name: 'PyMuPDF (pymupdf)', detail: 'PDF format/encryption verification, page-by-page text extraction, and scanned-PDF OCR checks' },
      { name: 'ReportLab', detail: 'Multi-page academic audit PDF generation with dynamic TOC, tables, callouts, and vector bar charts' },
    ],
  },
  {
    category: 'Data Processing & Intelligence',
    icon: Cpu,
    tone: 'purple',
    items: [
      { name: 'Sentence Transformers', detail: 'Dense sentence embedding model runner (with deterministic offline cache support)' },
      { name: 'all-MiniLM-L6-v2', detail: 'Pretrained transformer model encoding syllabus topics and titles into dense vectors' },
      { name: 'Cosine Similarity & NumPy', detail: 'Vector similarity scoring classifying unchanged, modified, added, removed, and review topics' },
      { name: 'Rule-Based & NLP-Assisted Logic', detail: 'Weighted CRI rubric, deterministic PCRA risk scoring, and contextual Bloom’s verb-object classification' },
    ],
  },
  {
    category: 'Storage',
    icon: Database,
    tone: 'amber',
    items: [
      { name: 'Local JSON-Based Persistence', detail: 'Structured file stores under backend/data/ (sessions, comparisons, cri, pcra, blooms, reports, auth)' },
      { name: 'Browser localStorage', detail: 'Stores active session bearer token and workspace document selection IDs across refreshes' },
    ],
  },
];

const DATA_FLOW_STEPS = [
  {
    step: 1,
    title: 'PDF Upload',
    endpoint: 'POST /api/upload-multiple',
    desc: (
      <>
        Validates <code>.pdf</code> extension, <code>%PDF-</code> signature, encryption status, and 15 MB per-file / 50 MB batch limits.
      </>
    ),
  },
  {
    step: 2,
    title: 'Text Extraction',
    endpoint: 'pdf_service.py (PyMuPDF)',
    desc: 'Extracts layout-preserving text page-by-page, records character counts, and flags image-only PDFs requiring OCR.',
  },
  {
    step: 3,
    title: 'Academic Structure Identification',
    endpoint: 'POST /api/structure/multiple (syllabus_parser.py)',
    desc: 'Parses university metadata, subject codes, credits, modular units, atomic topics, Course Objectives, and Course Outcomes with page provenance.',
  },
  {
    step: 4,
    title: 'Semantic Analysis',
    endpoint: 'POST /api/compare (semantic_matcher.py + syllabus_comparison.py)',
    desc: (
      <>
        Aligns equivalent subjects across versions and compares topics using <code>all-MiniLM-L6-v2</code> embeddings and cosine similarity thresholds.
      </>
    ),
  },
  {
    step: 5,
    title: "CRI, PCRA & Bloom's Evaluation",
    endpoint: '/api/cri/* • /api/pcra/* • /api/blooms/*',
    desc: 'Computes 6-dimension weighted readiness scores, scans structural/pedagogical risk lifecycles, and classifies CO cognitive levels (L1–L6).',
  },
  {
    step: 6,
    title: 'Integrated Analytics',
    endpoint: 'GET /api/analytics/overview (analytics_service.py)',
    desc: 'Synthesizes cross-module metrics and version deltas while surfacing exact missing-analysis states without fabricating numbers.',
  },
  {
    step: 7,
    title: 'PDF Report Generation',
    endpoint: 'POST /api/reports/generate (report_service.py)',
    desc: 'Compiles persisted evaluation records and ReportLab vector charts into a downloadable audit PDF under backend/data/reports/.',
  },
];

export default function ArchitecturePage({ onNavigateOverview }) {
  return (
    <div className="subpage-container">
      {/* Top Return Bar */}
      <div className="subpage-topbar">
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={onNavigateOverview}
        >
          <ArrowLeft size={15} />
          <span>Back to Overview</span>
        </button>
      </div>

      <section className="subpage-hero">
        <div className="hero-badge">
          <Layers size={15} />
          <span>Verified Codebase Architecture</span>
        </div>
        <h1 className="subpage-title">System Architecture &amp; Technical Stack</h1>
        <p className="subpage-subtitle">
          How the CurricuLens React client, FastAPI backend services, semantic NLP models, and ReportLab PDF engine work together end to end.
        </p>
      </section>

      {/* A. System Architecture Diagram */}
      <section className="arch-card-section" aria-labelledby="arch-diagram-heading">
        <div className="arch-section-head">
          <span className="module-tag">Section A • Processing Pipeline</span>
          <h2 id="arch-diagram-heading">System Architecture Diagram</h2>
        </div>

        <div className="arch-flow-diagram">
          {ARCH_PIPELINE_NODES.map((node, idx) => {
            const NodeIcon = node.icon;
            return (
              <React.Fragment key={node.label}>
                <div className={`arch-flow-node tone-${node.tone}`}>
                  <div className="arch-node-icon">
                    <NodeIcon size={18} />
                  </div>
                  <div className="arch-node-title">{node.label}</div>
                  <div className="arch-node-sub">{node.sub}</div>
                </div>
                {idx < ARCH_PIPELINE_NODES.length - 1 && (
                  <div className="arch-flow-arrow" aria-hidden="true">
                    <ArrowRight size={16} />
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </section>

      {/* B. Technology Stack */}
      <section className="arch-card-section" aria-labelledby="tech-stack-heading">
        <div className="arch-section-head">
          <span className="module-tag">Section B • Verified Components</span>
          <h2 id="tech-stack-heading">Technology Stack</h2>
        </div>

        <div className="tech-stack-grid">
          {TECH_STACK_GROUPS.map((group) => {
            const GroupIcon = group.icon;
            return (
              <div key={group.category} className="tech-group-card">
                <div className="tech-group-header">
                  <div className={`card-icon-wrapper ${group.tone}`}>
                    <GroupIcon size={19} />
                  </div>
                  <h3>{group.category}</h3>
                </div>
                <ul className="tech-items-list">
                  {group.items.map((item) => (
                    <li key={item.name} className="tech-item-row">
                      <span className="tech-item-name">{item.name}</span>
                      <span className="tech-item-detail">{item.detail}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      </section>

      {/* C. Data Flow */}
      <section className="arch-card-section" aria-labelledby="data-flow-heading">
        <div className="arch-section-head">
          <span className="module-tag">Section C • Document Lifecycle</span>
          <h2 id="data-flow-heading">End-to-End PDF Data Flow</h2>
        </div>

        <div className="data-flow-list">
          {DATA_FLOW_STEPS.map((item) => (
            <div key={item.step} className="data-flow-row">
              <div className="data-flow-step-num">{item.step}</div>
              <div className="data-flow-body">
                <div className="data-flow-top">
                  <h3>{item.title}</h3>
                  <code className="data-flow-endpoint">{item.endpoint}</code>
                </div>
                <p>{item.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* D. Frontend and Backend Responsibilities */}
      <section className="arch-card-section" aria-labelledby="responsibilities-heading">
        <div className="arch-section-head">
          <span className="module-tag">Section D • Separation of Concerns</span>
          <h2 id="responsibilities-heading">Frontend &amp; Backend Responsibilities</h2>
        </div>

        <div className="responsibilities-grid">
          <div className="resp-card">
            <div className="resp-header">
              <div className="card-icon-wrapper blue">
                <Code2 size={20} />
              </div>
              <div>
                <h3>React Frontend (<code>frontend/src/</code>)</h3>
                <p>Interactive workflow presentation, visualizations &amp; session state</p>
              </div>
            </div>
            <ul className="resp-list">
              <li>
                <strong>Session &amp; Auth Guard (<code>App.jsx</code>, <code>AuthPage.jsx</code>):</strong> Verifies active session tokens via <code>/api/auth/me</code> and manages registration, login, and logout.
              </li>
              <li>
                <strong>Multi-Page Navigation (<code>Navbar.jsx</code>, <code>Footer.jsx</code>):</strong> Switches cleanly between Overview, Intelligence Modules, and Architecture views.
              </li>
              <li>
                <strong>Workspace &amp; Comparison (<code>SyllabusUpload.jsx</code>, <code>ComparisonWorkspace.jsx</code>):</strong> Handles multi-PDF upload, structured unit/topic inspection, subject filtering, and manual topic review decisions.
              </li>
              <li>
                <strong>Analytics Dashboards (<code>CurriculumReadinessDashboard.jsx</code>, <code>CurriculumRiskDashboard.jsx</code>, <code>BloomsTaxonomyDashboard.jsx</code>, <code>IntegratedAnalyticsDashboard.jsx</code>):</strong> Renders Recharts visualizations, risk status updates, and faculty Bloom&apos;s review overrides.
              </li>
              <li>
                <strong>Report Export (<code>ReportGenerator.jsx</code>, <code>services/api.js</code>):</strong> Configures included modules and downloads generated PDFs cleanly.
              </li>
            </ul>
          </div>

          <div className="resp-card">
            <div className="resp-header">
              <div className="card-icon-wrapper indigo">
                <Workflow size={20} />
              </div>
              <div>
                <h3>FastAPI Backend (<code>backend/app/</code>)</h3>
                <p>Deterministic extraction, semantic NLP, rubric engines &amp; archival storage</p>
              </div>
            </div>
            <ul className="resp-list">
              <li>
                <strong>Document &amp; Auth Routes (<code>upload.py</code>, <code>structure.py</code>, <code>auth.py</code>, <code>health.py</code>):</strong> Validates uploads, extracts PDF text via <code>pdf_service.py</code>, parses curriculum entities via <code>syllabus_parser.py</code>, invalidates dependent caches on restructure, and handles PBKDF2 authentication.
              </li>
              <li>
                <strong>Semantic Engine (<code>comparison.py</code>, <code>semantic_matcher.py</code>, <code>syllabus_comparison.py</code>):</strong> Performs canonical subject alignment and dense <code>all-MiniLM-L6-v2</code> topic cosine comparisons.
              </li>
              <li>
                <strong>CRI &amp; PCRA Engines (<code>cri.py</code>, <code>cri_service.py</code>, <code>pcra.py</code>, <code>pcra_service.py</code>):</strong> Calculates 6-dimension readiness scores with weight renormalization, scores curriculum risks (<code>L × I × 4</code>), and tracks multi-version risk lifecycles.
              </li>
              <li>
                <strong>Bloom&apos;s &amp; Integrated Analytics (<code>blooms.py</code>, <code>blooms_service.py</code>, <code>analytics.py</code>, <code>analytics_service.py</code>):</strong> Evaluates CO cognitive levels (L1–L6), tracks faculty overrides, and aggregates KPIs across stages.
              </li>
              <li>
                <strong>PDF Reporting &amp; Stores (<code>reports.py</code>, <code>report_service.py</code>, <code>*_store.py</code>):</strong> Builds ReportLab PDFs with verified figures and persists records safely under <code>backend/data/</code>.
              </li>
            </ul>
          </div>
        </div>

        <div className="intel-disclaimer-box blue" style={{ marginTop: 20 }}>
          <ShieldCheck size={18} />
          <div>
            <strong>Architectural Integrity:</strong> All numerical metrics rendered in dashboards and PDF reports originate exclusively from persisted backend evaluations—no static mock figures replace analytical results.
          </div>
        </div>
      </section>

      <div className="subpage-bottom-nav">
        <button
          type="button"
          className="btn btn-secondary"
          onClick={onNavigateOverview}
        >
          <ArrowLeft size={16} />
          <span>Back to Overview &amp; Application Workspace</span>
        </button>
      </div>
    </div>
  );
}
