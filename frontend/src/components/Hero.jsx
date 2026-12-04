import React from 'react';
import { ArrowRight, FileText, CheckCircle2, ShieldCheck, Layers } from 'lucide-react';

export default function Hero({ onExplore }) {
  function handleExploreClick(e) {
    e.preventDefault();
    if (onExplore) {
      onExplore();
      return;
    }
    const workspaceEl = document.getElementById('syllabus-upload-section');
    if (workspaceEl) {
      workspaceEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  return (
    <section id="overview" className="hero-section">
      <div className="hero-badge">
        <Layers size={15} />
        <span>CurricuLens</span>
      </div>

      <h1 className="hero-title">
        AI-Powered Curriculum Intelligence &amp; <br />
        <span className="hero-title-gradient">Syllabus Evaluation System</span>
      </h1>

      <p className="hero-description">
        CurricuLens helps educators, Boards of Studies, and academic departments transform
        raw syllabus PDFs into structured curriculum records—enabling side-by-side semantic
        version comparisons, Curriculum Readiness Index (CRI) scoring, Predictive Curriculum
        Risk Assessment (PCRA), Revised Bloom&apos;s Taxonomy evaluation, and downloadable
        audit PDF reports.
      </p>

      <div className="hero-cta-group">
        <a
          href="#syllabus-upload-section"
          className="btn btn-primary"
          onClick={handleExploreClick}
        >
          <span>Explore / Upload Syllabus</span>
          <ArrowRight size={16} />
        </a>
      </div>

      <div className="hero-metrics-strip">
        <div className="metric-pill">
          <CheckCircle2 size={16} className="metric-icon" />
          <span>Automated Syllabus Structuring</span>
        </div>
        <div className="metric-pill">
          <ShieldCheck size={16} className="metric-icon" />
          <span>Curriculum Risk &amp; Readiness Radar</span>
        </div>
        <div className="metric-pill">
          <FileText size={16} className="metric-icon" />
          <span>Semantic Diffs &amp; Audit Reports</span>
        </div>
      </div>
    </section>
  );
}
