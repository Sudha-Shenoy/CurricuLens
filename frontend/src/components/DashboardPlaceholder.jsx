import React from 'react';
import {
  FileCode,
  GitCompare,
  TrendingUp,
  BrainCircuit,
  BarChart3,
  AlertTriangle,
  UploadCloud,
  CheckCircle,
} from 'lucide-react';
import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
} from 'recharts';

const sampleRadarData = [
  { metric: 'Cloud & DevOps', score: 85 },
  { metric: 'AI/ML Readiness', score: 92 },
  { metric: 'Cybersecurity', score: 68 },
  { metric: 'Software Arch.', score: 88 },
  { metric: 'Data Systems', score: 79 },
  { metric: 'Math & Logic', score: 74 },
];

const bloomsTaxonomyData = [
  { level: 'Remember', percentage: 15, fill: '#94A3B8' },
  { level: 'Understand', percentage: 25, fill: '#64748B' },
  { level: 'Apply', percentage: 30, fill: '#3B82F6' },
  { level: 'Analyze', percentage: 18, fill: '#2563EB' },
  { level: 'Evaluate', percentage: 8, fill: '#1D4ED8' },
  { level: 'Create', percentage: 4, fill: '#0066FF' },
];

export default function DashboardPlaceholder() {
  return (
    <section id="dashboard-preview" className="dashboard-section">
      <div className="section-header">
        <div className="section-pill">System Preview</div>
        <h2 className="section-title">Curriculum Evaluation Dashboard</h2>
        <p className="section-subtitle">
          Modular analytical architecture for syllabus intelligence and compliance monitoring.
        </p>
      </div>

      {/* Grid of Analytical Intelligence Modules */}
      <div className="modules-grid" id="modules">
        <div className="module-card">
          <div className="card-top">
            <div className="card-icon-wrapper blue">
              <FileCode size={20} />
            </div>
            <span className="module-tag">Module 1 • Ingestion</span>
          </div>
          <h3 className="card-title">Syllabus PDF Ingestion & Normalizer</h3>
          <p className="card-desc">
            Extracts course objectives, module units, credit allocations, and textbook citations from raw university syllabus PDFs using PyMuPDF.
          </p>
          <div className="card-footer-status">
            <a
              href="#syllabus-upload-section"
              className="btn btn-primary btn-sm"
              style={{ width: '100%', justifyContent: 'center' }}
            >
              <UploadCloud size={16} />
              <span>Launch Ingestion Pipeline</span>
            </a>
          </div>
        </div>

        <div className="module-card">
          <div className="card-top">
            <div className="card-icon-wrapper teal">
              <GitCompare size={20} />
            </div>
            <span className="module-tag">Module 2 • Versioning</span>
          </div>
          <h3 className="card-title">Curriculum Version Diff Engine</h3>
          <p className="card-desc">
            Computes semantic revision deltas between historical academic regulations (e.g., R2020 vs R2024), detecting modified and deprecated topics.
          </p>
          <div className="card-stats-row">
            <div className="stat-item">
              <span className="stat-label">Added Units</span>
              <span className="stat-value text-green">+4 Topics</span>
            </div>
            <div className="stat-item">
              <span className="stat-label">Deprecated</span>
              <span className="stat-value text-amber">-2 Topics</span>
            </div>
            <div className="stat-item">
              <span className="stat-label">Overlap Index</span>
              <span className="stat-value">84%</span>
            </div>
          </div>
        </div>

        <div className="module-card">
          <div className="card-top">
            <div className="card-icon-wrapper indigo">
              <TrendingUp size={20} />
            </div>
            <span className="module-tag">Module 3 • Industry Fit</span>
          </div>
          <h3 className="card-title">Readiness & Risk Radar</h3>
          <p className="card-desc">
            Measures curriculum industry alignment, identifying skill obsolescence and high-risk gaps against modern technology stacks.
          </p>
          <div className="chart-container">
            <ResponsiveContainer width="100%" height={160}>
              <RadarChart data={sampleRadarData}>
                <PolarGrid stroke="#E2E8F0" />
                <PolarAngleAxis dataKey="metric" tick={{ fontSize: 10, fill: '#64748B' }} />
                <Radar name="Readiness" dataKey="score" stroke="#0066FF" fill="#0066FF" fillOpacity={0.25} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="module-card">
          <div className="card-top">
            <div className="card-icon-wrapper purple">
              <BrainCircuit size={20} />
            </div>
            <span className="module-tag">Module 4 • OBE Pedagogy</span>
          </div>
          <h3 className="card-title">Bloom&apos;s Taxonomy Classifier</h3>
          <p className="card-desc">
            Analyzes Course Learning Outcomes (COs) to assess cognitive depth distribution across Lower-Order (LOTS) and Higher-Order Thinking Skills (HOTS).
          </p>
          <div className="chart-container">
            <ResponsiveContainer width="100%" height={160}>
              <BarChart data={bloomsTaxonomyData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="level" tick={{ fontSize: 9, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 9, fill: '#64748B' }} unit="%" />
                <Tooltip />
                <Bar dataKey="percentage" radius={[4, 4, 0, 0]}>
                  {bloomsTaxonomyData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* System Architecture Anchor Section */}
      <div id="architecture" className="architecture-section">
        <div className="section-header" style={{ marginTop: 48 }}>
          <div className="section-pill">Technical Stack &amp; Data Flow</div>
          <h2 className="section-title">System Architecture</h2>
          <p className="section-subtitle">
            End-to-end deterministic parsing, dense semantic alignment, quantitative rubric evaluation, and archival PDF reporting.
          </p>
        </div>

        <div className="architecture-grid">
          <div className="architecture-step-card">
            <span className="arch-step-badge">Layer 1 • Ingestion</span>
            <h3 className="arch-step-title">PDF Extraction &amp; Structuring</h3>
            <p className="arch-step-desc">
              PyMuPDF extracts layout-preserving syllabus text, subject codes, credit schemes, unit syllabi, and Course Outcomes with page provenance.
            </p>
          </div>
          <div className="architecture-step-card">
            <span className="arch-step-badge">Layer 2 • Semantics</span>
            <h3 className="arch-step-title">Subject Crosswalk &amp; Embeddings</h3>
            <p className="arch-step-desc">
              Canonical code normalization and dense transformer embeddings (all-MiniLM-L6-v2) align courses and measure topic-level evolution.
            </p>
          </div>
          <div className="architecture-step-card">
            <span className="arch-step-badge">Layer 3 • Intelligence</span>
            <h3 className="arch-step-title">CRI, PCRA &amp; Bloom&apos;s Engines</h3>
            <p className="arch-step-desc">
              Evaluates 6-dimension curriculum readiness, scans structural/pedagogical risk lifecycles, and classifies L1–L6 cognitive depth.
            </p>
          </div>
          <div className="architecture-step-card">
            <span className="arch-step-badge">Layer 4 • Reporting</span>
            <h3 className="arch-step-title">Integrated Analytics &amp; Export</h3>
            <p className="arch-step-desc">
              Consolidates persisted JSON evaluations across modules and generates multi-page vector-charted academic audit PDFs via ReportLab.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
