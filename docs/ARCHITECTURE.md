# CurricuLens — Architectural Specification

## 1. Project Overview
**CurricuLens** (AI-Powered Curriculum Intelligence & Syllabus Evaluation System) is an educational intelligence platform engineered to bridge the analytical gap between academic syllabus design, modern industry readiness standards, and regulatory accreditation frameworks (e.g., Bloom's Revised Taxonomy, Outcome-Based Education / OBE).

## 2. Architectural Blueprint

```
                     ┌──────────────────────────────────────────────┐
                     │          CurricuLens Web Application         │
                     │          (React.js + Vite + Recharts)        │
                     └──────────────────────┬───────────────────────┘
                                            │ HTTP / JSON REST
                                            ▼
                     ┌──────────────────────────────────────────────┐
                     │           CurricuLens FastAPI Backend        │
                     │                 (Uvicorn ASGI)               │
                     └──────┬───────────────┬────────────────┬──────┘
                            │               │                │
            ┌───────────────▼┐      ┌───────▼────────┐     ┌─▼──────────────┐
            │ Document Ingestion     │ Intelligence   │     │ Persistence    │
            │ & Preprocessing        │ & NLP Engine   │     │ Layer          │
            ├────────────────┤      ├────────────────┤     ├────────────────┤
            │ • PyMuPDF /    │      │ • Sentence-    │     │ • Lightweight  │
            │   fitz text    │      │   Transformers │     │   Local JSON / │
            │ • Structural   │      │ • Scikit-learn │     │   State Store  │
            │   chunking     │      │ • Semantic     │     │ • (Optional    │
            │ • Heading &    │      │   Similarity   │     │   MongoDB      │
            │   unit parser  │      │ • Bloom's Map  │     │   Atlas)       │
            └────────────────┘      └────────────────┘     └────────────────┘
```

## 3. Modular System Decomposition

### Frontend Layer (`/frontend`)
- **Technology**: React 18, Vite 5, Recharts, Lucide React, Modern CSS3 variables.
- **Color Palette**:
  - Primary Dark: Deep Navy (`#0B192C`, `#1E3E62`)
  - Accent / Tech Blue: (`#0066FF`, `#3B82F6`)
  - Neutral Backgrounds: Crisp White (`#FFFFFF`), Soft Cloud Slate (`#F8FAFC`, `#F0F5FF`)
  - Border & Dividers: Slate Grey (`#E2E8F0`)
- **Key Modules**:
  1. **Landing & Overview**: Project identity, mission statement, system status monitor.
  2. **Curriculum Ingestion View**: Drag-and-drop syllabus PDF upload with real-time extraction logs.
  3. **Version Comparison Matrix**: Side-by-side delta visualization between curriculum revisions (e.g., R2020 vs R2024).
  4. **Readiness & Risk Radar**: Multi-metric evaluation (Emerging Tech Alignment, Industry Gap, Redundancy Factor).
  5. **Pedagogical Taxonomy Inspector**: Bloom's Taxonomy distribution analysis of Course Learning Objectives (COs/LOs).

### Backend Layer (`/backend`)
- **Technology**: Python 3.14 / 3.11+, FastAPI, Uvicorn.
- **Directory Structure**:
  - `app/routes/`: Route controllers exposing clean REST endpoints.
  - `app/services/`: Pure business logic and decoupled domain processors.
  - `app/models/`: Pydantic request/response schemas.
  - `app/utils/`: Common file parsing, sanitization, and helper functions.
  - `app/config.py`: Environment-driven configuration and CORS management.

## 4. MVP Phasing (Three-Day Schedule)
- **Day 1**: Environment setup, document ingestion pipeline, structural syllabus parsing (PyMuPDF).
- **Day 2**: NLP & semantic embedding analysis, version diffing algorithm, Bloom's cognitive taxonomy mapping.
- **Day 3**: Evaluation scoring engine, Recharts dashboard visualizations, comprehensive testing & presentation packaging.
