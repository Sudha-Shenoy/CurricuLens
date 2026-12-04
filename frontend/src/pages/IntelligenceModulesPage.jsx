import React from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Award,
  ShieldAlert,
  GraduationCap,
  Info,
  CheckCircle2,
  AlertTriangle,
  BookOpen,
  Target,
  Layers,
  BarChart2,
  TrendingUp,
  ShieldCheck,
  Calculator,
  Sparkles,
} from 'lucide-react';

const CRI_DIMENSIONS = [
  {
    name: 'Structural Completeness',
    weight: 20,
    color: '#2563EB',
    icon: BookOpen,
    plainDesc:
      'Checks whether each subject clearly lists course codes, titles, credits, teaching hours, Course Objectives, and modular units.',
  },
  {
    name: 'Learning Outcome Coverage',
    weight: 20,
    color: '#0D9488',
    icon: Target,
    plainDesc:
      'Checks whether every unit maps cleanly to clear, measurable Course Outcomes (what students should know or do).',
  },
  {
    name: 'Topic Coverage & Distribution',
    weight: 20,
    color: '#4F46E5',
    icon: Layers,
    plainDesc:
      'Checks whether syllabus topics are evenly distributed across units rather than overcrowded or sparse.',
  },
  {
    name: 'Theory-Practical Balance',
    weight: 15,
    color: '#0284C7',
    icon: BarChart2,
    plainDesc:
      'Checks whether technical courses include dedicated laboratory subjects or integrated hands-on practical work.',
  },
  {
    name: 'Curriculum Progression & Coherence',
    weight: 15,
    color: '#7C3AED',
    icon: TrendingUp,
    plainDesc:
      'Checks whether topics progress logically from foundational concepts to intermediate methods and applied problems.',
  },
  {
    name: 'Assessment Alignment',
    weight: 10,
    color: '#059669',
    icon: ShieldCheck,
    plainDesc:
      'Checks whether internal (CIE) and end-semester (SEE) evaluation marks and schemes are explicitly specified.',
  },
];

const PCRA_CATEGORIES = [
  {
    title: 'Learning Outcome Risk',
    plainDesc: 'Flags missing, sparse, or vague Course Outcomes that make student attainment hard to measure.',
  },
  {
    title: 'Topic Coverage & Distribution Risk',
    plainDesc: 'Flags units with very few topics or uneven teaching pacing across the syllabus.',
  },
  {
    title: 'Theory-Practical Exposure Risk',
    plainDesc: 'Flags technical courses taught as pure theory without corresponding practical lab sessions.',
  },
  {
    title: 'Assessment Alignment Risk',
    plainDesc: 'Flags unclear marks splits or missing assessment blueprint/rubric guidance for faculty.',
  },
  {
    title: 'Redundancy Risk',
    plainDesc: 'Flags topics repeated unnecessarily across multiple subjects within the same semester.',
  },
  {
    title: 'Curriculum Progression Risk',
    plainDesc: 'Flags missing foundational computer science or core prerequisite topics in the curriculum.',
  },
];

const BLOOMS_LEVELS = [
  {
    level: 'L6',
    name: 'Create',
    tier: 'HOTS',
    meaning: 'Develop something new',
    verbs: 'Design, Build, Formulate, Architect',
    color: '#7C3AED',
    bg: '#F5F3FF',
    border: '#DDD6FE',
    widthPct: 48,
  },
  {
    level: 'L5',
    name: 'Evaluate',
    tier: 'HOTS',
    meaning: 'Make judgments based on criteria',
    verbs: 'Assess, Justify, Critique, Validate',
    color: '#DC2626',
    bg: '#FEF2F2',
    border: '#FECACA',
    widthPct: 58,
  },
  {
    level: 'L4',
    name: 'Analyze',
    tier: 'HOTS',
    meaning: 'Examine and break down information',
    verbs: 'Compare, Differentiate, Examine, Debug',
    color: '#D97706',
    bg: '#FFFBEB',
    border: '#FDE68A',
    widthPct: 68,
  },
  {
    level: 'L3',
    name: 'Apply',
    tier: 'HOTS',
    meaning: 'Use knowledge to solve problems',
    verbs: 'Implement, Solve, Construct, Execute',
    color: '#059669',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    widthPct: 78,
  },
  {
    level: 'L2',
    name: 'Understand',
    tier: 'LOTS',
    meaning: 'Explain concepts',
    verbs: 'Explain, Summarize, Describe, Classify',
    color: '#0284C7',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    widthPct: 89,
  },
  {
    level: 'L1',
    name: 'Remember',
    tier: 'LOTS',
    meaning: 'Recall facts',
    verbs: 'List, Define, Recall, Identify',
    color: '#475569',
    bg: '#F8FAFC',
    border: '#CBD5E1',
    widthPct: 100,
  },
];

export default function IntelligenceModulesPage({
  onNavigateOverview,
  onOpenModuleWorkspace,
}) {
  return (
    <div className="subpage-container">
      {/* Page Header + Back to Overview */}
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
          <Sparkles size={15} />
          <span>Analytical Concepts Explained</span>
        </div>
        <h1 className="subpage-title">Curriculum Intelligence Modules</h1>
        <p className="subpage-subtitle">
          A clear, non-technical guide to the three analytical lenses CurricuLens uses to evaluate syllabus completeness, risk exposure, and learning outcomes—before jumping into the live dashboards.
        </p>

        {/* Quick Reader Terminology Strip */}
        <div className="glossary-strip">
          <div className="glossary-pill">
            <strong>Course Outcomes (COs):</strong> Short statements describing what a student should be able to do after completing a course.
          </div>
          <div className="glossary-pill">
            <strong>LOTS vs. HOTS:</strong> Foundational recall/understanding (LOTS) versus applied, analytical, evaluative, and creative thinking (HOTS).
          </div>
        </div>
      </section>

      <div className="intel-modules-stack">
        {/* SECTION A: Curriculum Readiness Index (CRI) */}
        <article className="intel-card" aria-labelledby="cri-module-heading">
          <div className="intel-card-header">
            <div className="intel-card-title-group">
              <div className="card-icon-wrapper blue">
                <Award size={22} />
              </div>
              <div>
                <span className="module-tag">Module A • Weighted Structural Evaluation</span>
                <h2 id="cri-module-heading" className="intel-card-title">
                  Curriculum Readiness Index (CRI)
                </h2>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onOpenModuleWorkspace('cri')}
            >
              <span>Open CRI Dashboard in Workspace</span>
              <ArrowRight size={15} />
            </button>
          </div>

          <div className="intel-intro-grid">
            <div className="intel-explain-box">
              <h3>What is Curriculum Readiness?</h3>
              <p>
                Curriculum readiness measures how well-structured, complete, and instruction-ready a written syllabus document is before classes start—checking everything from clear topic organization to balanced theory and laboratory exposure.
              </p>
            </div>
            <div className="intel-explain-box">
              <h3>Why Institutions Evaluate It</h3>
              <p>
                When departments revise an academic regulation (for example moving from a 2024 scheme to a 2026 scheme), CRI gives faculty committees a transparent 0–100 checklist so missing objectives, weak lab balance, or uneven modules are spotted early.
              </p>
            </div>
          </div>

          {/* 6-Dimension Visual Weight Bar */}
          <div className="cri-visual-section">
            <div className="cri-visual-header">
              <h3>Six Weighted Dimensions (Total = 100%)</h3>
              <span className="cri-formula-pill">
                Weighted Readiness Score = Sum of (Dimension Score × Dimension Weight)
              </span>
            </div>

            <div
              className="cri-stacked-bar"
              role="img"
              aria-label="Six CRI dimensions totaling 100 percent weight"
            >
              {CRI_DIMENSIONS.map((dim) => (
                <div
                  key={dim.name}
                  className="cri-stacked-segment"
                  style={{ width: `${dim.weight}%`, backgroundColor: dim.color }}
                  title={`${dim.name}: ${dim.weight}%`}
                >
                  <span>{dim.weight}%</span>
                </div>
              ))}
            </div>

            <div className="cri-dimensions-grid">
              {CRI_DIMENSIONS.map((dim, idx) => {
                const DimIcon = dim.icon;
                return (
                  <div key={dim.name} className="cri-dimension-item">
                    <div className="cri-dim-top">
                      <span className="cri-dim-name">
                        <DimIcon size={15} style={{ color: dim.color }} />
                        <span>
                          {idx + 1}. {dim.name}
                        </span>
                      </span>
                      <span
                        className="cri-dim-weight"
                        style={{ color: dim.color, borderColor: `${dim.color}40`, backgroundColor: `${dim.color}12` }}
                      >
                        {dim.weight}%
                      </span>
                    </div>
                    <div className="cri-dim-track">
                      <div
                        className="cri-dim-fill"
                        style={{ width: `${dim.weight * 3.5}%`, backgroundColor: dim.color }}
                      />
                    </div>
                    <p className="cri-dim-desc">{dim.plainDesc}</p>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="intel-disclaimer-box amber">
            <Info size={18} />
            <div>
              <strong>Important Disclosure:</strong> CRI is a project-specific heuristic index built for structured syllabus review—it is <strong>not</strong> an official VTU, NBA, or NAAC accreditation score.
            </div>
          </div>
        </article>

        {/* SECTION B: Predictive Curriculum Risk Assessment (PCRA) */}
        <article className="intel-card" aria-labelledby="pcra-module-heading">
          <div className="intel-card-header">
            <div className="intel-card-title-group">
              <div className="card-icon-wrapper amber">
                <ShieldAlert size={22} />
              </div>
              <div>
                <span className="module-tag">Module B • Early Warning &amp; Lifecycle Tracking</span>
                <h2 id="pcra-module-heading" className="intel-card-title">
                  Predictive Curriculum Risk Assessment (PCRA)
                </h2>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onOpenModuleWorkspace('pcra')}
            >
              <span>Open PCRA Risk Dashboard in Workspace</span>
              <ArrowRight size={15} />
            </button>
          </div>

          <div className="intel-intro-grid">
            <div className="intel-explain-box">
              <h3>What Does Curriculum Risk Mean?</h3>
              <p>
                A curriculum risk is any weakness in syllabus design that could hurt student learning—such as a practical subject having zero lab sessions, too few topics in a unit, or duplicated material across two courses.
              </p>
            </div>
            <div className="intel-explain-box">
              <h3>Why Early Identification Helps</h3>
              <p>
                Detecting these patterns during syllabus drafting lets faculty remediate gaps before semesters begin, and track across versions whether an older risk was resolved or carried over.
              </p>
            </div>
          </div>

          {/* 6 Risk Categories Grid */}
          <div className="pcra-subblock">
            <h3>Six Curriculum Risk Categories</h3>
            <div className="pcra-categories-grid">
              {PCRA_CATEGORIES.map((cat, idx) => (
                <div key={cat.title} className="pcra-category-pill-card">
                  <span className="pcra-cat-num">{idx + 1}</span>
                  <div>
                    <h4>{cat.title}</h4>
                    <p>{cat.plainDesc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Risk Score Formula + Illustrative Example */}
          <div className="pcra-formula-showcase">
            <div className="pcra-formula-panel">
              <div className="formula-panel-header">
                <Calculator size={18} />
                <h3>How Each Risk Score Is Calculated</h3>
              </div>
              <div className="formula-display-box">
                <code>Risk Score = Likelihood × Impact × 4</code>
              </div>
              <p className="formula-explain-text">
                Both <strong>Likelihood</strong> (how likely the issue is to affect teaching/learning) and <strong>Impact</strong> (how serious the effect would be) are rated from <strong>1 (lowest) to 5 (highest)</strong>. Multiplying by 4 scales scores neatly onto a <strong>4 to 100</strong> scale:
              </p>
              <div className="severity-scale-strip">
                <span className="sev-badge low">Low: 4–34</span>
                <span className="sev-badge medium">Medium: 35–59</span>
                <span className="sev-badge high">High: 60–79</span>
                <span className="sev-badge critical">Critical: 80–100</span>
              </div>
            </div>

            <div className="pcra-example-panel">
              <div className="formula-panel-header">
                <CheckCircle2 size={18} />
                <h3>Simple Illustrative Example</h3>
              </div>
              <p className="example-scenario">
                Suppose a hands-on technical subject like <em>Database Management Systems</em> is listed as theory-only with no dedicated laboratory hours:
              </p>
              <ul className="example-calc-steps">
                <li>
                  <span>Likelihood score:</span>
                  <strong>3 / 5</strong> (moderate likelihood students miss practical skills)
                </li>
                <li>
                  <span>Impact score:</span>
                  <strong>3 / 5</strong> (meaningful impact on applied competence)
                </li>
                <li>
                  <span>Calculation:</span>
                  <strong>3 × 3 × 4 = 36 points</strong>
                </li>
              </ul>
              <div className="example-result-badge">
                Result: 36 pts → <strong>Medium Risk</strong> (Flagged for Lab/Integrated Review)
              </div>
            </div>
          </div>

          <div className="intel-disclaimer-box amber">
            <AlertTriangle size={18} />
            <div>
              <strong>Advisory Prototype Disclosure:</strong> PCRA is a deterministic rule-based advisory prototype for faculty prioritization and is <strong>not</strong> a scientifically validated statistical prediction model.
            </div>
          </div>
        </article>

        {/* SECTION C: Revised Bloom's Taxonomy */}
        <article className="intel-card" aria-labelledby="blooms-module-heading">
          <div className="intel-card-header">
            <div className="intel-card-title-group">
              <div className="card-icon-wrapper purple">
                <GraduationCap size={22} />
              </div>
              <div>
                <span className="module-tag">Module C • Cognitive Rigor Evaluation</span>
                <h2 id="blooms-module-heading" className="intel-card-title">
                  Revised Bloom&apos;s Taxonomy
                </h2>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onOpenModuleWorkspace('blooms')}
            >
              <span>Open Bloom&apos;s Taxonomy Dashboard in Workspace</span>
              <ArrowRight size={15} />
            </button>
          </div>

          <div className="intel-intro-grid">
            <div className="intel-explain-box">
              <h3>LOTS vs. HOTS in Simple Terms</h3>
              <p>
                <strong>LOTS (Lower-Order Thinking Skills, L1–L2)</strong> cover foundational memory and explanation—knowing facts and describing concepts.{' '}
                <strong>HOTS (Higher-Order Thinking Skills, L3–L6)</strong> go further: applying knowledge, analyzing trade-offs, evaluating solutions, and creating systems.
              </p>
            </div>
            <div className="intel-explain-box">
              <h3>How CurricuLens Analyzes Course Outcomes</h3>
              <p>
                For every Course Outcome sentence (e.g., <em>&ldquo;Design and implement relational database schemas&rdquo;</em>), CurricuLens examines the action verb alongside its technical context to suggest a level from L1 to L6, while flagging vague or compound statements for review.
              </p>
            </div>
          </div>

          {/* Visual Six-Level Pyramid Diagram */}
          <div className="blooms-pyramid-section">
            <div className="blooms-tier-legend">
              <span className="tier-pill hots">HOTS: Higher-Order Thinking (L3 – L6)</span>
              <span className="tier-pill lots">LOTS: Lower-Order Thinking (L1 – L2)</span>
            </div>

            <div className="blooms-pyramid-stack" aria-label="Six-level Revised Bloom's Taxonomy cognitive pyramid">
              {BLOOMS_LEVELS.map((lvl) => (
                <div key={lvl.level} className="blooms-pyramid-row">
                  <div
                    className="blooms-pyramid-tier"
                    style={{
                      width: `${lvl.widthPct}%`,
                      backgroundColor: lvl.bg,
                      borderColor: lvl.border,
                    }}
                  >
                    <div className="blooms-tier-left">
                      <span
                        className="blooms-level-badge"
                        style={{ backgroundColor: lvl.color }}
                      >
                        {lvl.level}
                      </span>
                      <div className="blooms-tier-titles">
                        <strong>{lvl.name}</strong>
                        <span>{lvl.meaning}</span>
                      </div>
                    </div>
                    <div className="blooms-tier-right">
                      <span className={`tier-tag ${lvl.tier.toLowerCase()}`}>{lvl.tier}</span>
                      <span className="blooms-verbs-hint">{lvl.verbs}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="intel-disclaimer-box blue">
            <Info size={18} />
            <div>
              <strong>Human-in-the-Loop Validation Notice:</strong> Bloom&apos;s Taxonomy classification in CurricuLens is NLP-assisted and requires departmental faculty review and validation (especially where official source syllabi already declare cognitive tags).
            </div>
          </div>
        </article>
      </div>

      {/* Bottom Return CTA */}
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
