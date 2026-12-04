import React, { useCallback } from 'react';
import {
  UploadCloud,
  Sparkles,
  GitCompare,
  Award,
  ShieldAlert,
  GraduationCap,
  FileDown,
  Clock,
  Layers,
  AlertTriangle,
  CheckCircle2,
  FileCheck2,
  ArrowRight,
} from 'lucide-react';
import Hero from '../components/Hero.jsx';
import SyllabusUpload from '../components/SyllabusUpload.jsx';

const WORKFLOW_STEPS = [
  {
    step: 1,
    title: 'Upload Syllabus PDFs',
    desc: 'Upload baseline and revised university syllabus PDFs for secure text extraction.',
    icon: UploadCloud,
    tone: 'blue',
  },
  {
    step: 2,
    title: 'Extract & Structure Content',
    desc: 'Automatically identify subjects, credits, modular units, topics, and Course Outcomes.',
    icon: Sparkles,
    tone: 'indigo',
  },
  {
    step: 3,
    title: 'Compare Syllabus Schemes',
    desc: 'Align equivalent subjects across regulations and detect topic changes using semantic similarity.',
    icon: GitCompare,
    tone: 'teal',
  },
  {
    step: 4,
    title: 'Evaluate Readiness (CRI)',
    desc: 'Score syllabus completeness and structural balance across six Curriculum Readiness Index dimensions.',
    icon: Award,
    tone: 'blue',
  },
  {
    step: 5,
    title: 'Identify Curriculum Risks (PCRA)',
    desc: 'Flag missing outcomes, sparse units, theory-practical gaps, and overlapping topics early.',
    icon: ShieldAlert,
    tone: 'amber',
  },
  {
    step: 6,
    title: "Evaluate Bloom's Taxonomy",
    desc: 'Classify Course Outcomes across L1–L6 cognitive levels and inspect LOTS vs. HOTS distribution.',
    icon: GraduationCap,
    tone: 'purple',
  },
  {
    step: 7,
    title: 'Integrated Analytics & PDF Report',
    desc: 'Review consolidated KPIs in one dashboard and export publication-grade academic PDF reports.',
    icon: FileDown,
    tone: 'emerald',
  },
];

const PRACTICAL_BENEFITS = [
  {
    title: 'Reduces Manual Comparison Effort',
    desc: 'Replaces tedious page-by-page manual cross-checking across syllabus schemes with automated unit and topic mapping.',
    icon: Clock,
  },
  {
    title: 'Detects Added, Modified & Removed Topics',
    desc: 'Clearly distinguishes newly introduced subjects and topics, revised phrasing, cross-unit movements, and phased-out content.',
    icon: Layers,
  },
  {
    title: 'Surfaces Curriculum Gaps & Risks',
    desc: 'Highlights sparse modules, vague or missing learning outcomes, theory-only technical courses, and cross-course topic overlap.',
    icon: AlertTriangle,
  },
  {
    title: 'Supports Course Outcome Evaluation',
    desc: 'Analyzes action verbs and technical scope to summarize Lower-Order vs. Higher-Order Thinking Skills for faculty review.',
    icon: CheckCircle2,
  },
  {
    title: 'Consolidated Academic Review Reports',
    desc: 'Generates multi-page academic audit PDFs with charts, traceability metadata, and executive recommendations ready for committee meetings.',
    icon: FileCheck2,
  },
];

export default function Home({ user, workspaceAction = null }) {
  const scrollToWorkspace = useCallback(() => {
    const el = document.getElementById('syllabus-upload-section');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, []);

  return (
    <div className="overview-page">
      {/* A. Hero Section */}
      <Hero onExplore={scrollToWorkspace} />

      {/* B. How CurricuLens Works */}
      <section className="overview-section" aria-labelledby="how-it-works-heading">
        <div className="section-header compact">
          <div className="section-pill">End-to-End Evaluation Flow</div>
          <h2 id="how-it-works-heading" className="section-title">
            How CurricuLens Works
          </h2>
          <p className="section-subtitle">
            Seven structured steps turn raw university syllabus PDFs into verified comparison analytics and committee-ready PDF reports.
          </p>
        </div>

        <div className="workflow-steps-grid">
          {WORKFLOW_STEPS.map((item, idx) => {
            const StepIcon = item.icon;
            return (
              <div key={item.step} className="workflow-step-card">
                <div className="workflow-step-top">
                  <span className="workflow-step-number">Step {item.step}</span>
                  <div className={`workflow-step-icon ${item.tone}`}>
                    <StepIcon size={18} />
                  </div>
                </div>
                <h3 className="workflow-step-title">{item.title}</h3>
                <p className="workflow-step-desc">{item.desc}</p>
                {idx < WORKFLOW_STEPS.length - 1 && (
                  <span className="workflow-step-connector" aria-hidden="true">
                    <ArrowRight size={14} />
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* C. Why CurricuLens Is Useful */}
      <section className="overview-section" aria-labelledby="why-useful-heading">
        <div className="section-header compact">
          <div className="section-pill">Academic Value</div>
          <h2 id="why-useful-heading" className="section-title">
            Why CurricuLens Is Useful
          </h2>
          <p className="section-subtitle">
            Designed to assist Boards of Studies, IQAC teams, and faculty reviewers with traceable evidence.
          </p>
        </div>

        <div className="benefits-grid">
          {PRACTICAL_BENEFITS.map((benefit) => {
            const BenefitIcon = benefit.icon;
            return (
              <div key={benefit.title} className="benefit-card">
                <div className="benefit-icon-box">
                  <BenefitIcon size={20} />
                </div>
                <div className="benefit-body">
                  <h3 className="benefit-title">{benefit.title}</h3>
                  <p className="benefit-desc">{benefit.desc}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* D. Actual Application Workspace */}
      <section className="overview-workspace-section" aria-label="Curriculum Analysis Workspace">
        <SyllabusUpload user={user} workspaceAction={workspaceAction} />
      </section>
    </div>
  );
}
