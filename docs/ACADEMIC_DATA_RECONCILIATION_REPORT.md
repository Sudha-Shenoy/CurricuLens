# CurricuLens — Source-Based Academic Data Audit & Reconciliation Report

**Audit Scope:** Original VTU MCA 1st Semester 2024 Scheme (`test_data/1st sem mca 2024.pdf`) and 2026 Scheme (`test_data/1st sem mca 2026.pdf`) vs. persisted document stores, analytical pipelines (Semantic Comparison, CRI, PCRA, Bloom's Taxonomy Evaluation, Integrated Analytics), UI outputs, and exported PDF report.  
**Reconciled Official PDF Report:** `backend/data/reports/CurricuLens_Report_20261203_201729_6e01e9.pdf` (16 pages, 47,950 bytes, Report ID `rep_20261203_201729_6e01e9`).  
**Academic Integrity Policy:** No numbers were manually edited to force consistency, no formulas or thresholds in CRI, PCRA, Semantic Similarity, or Bloom's Taxonomy scoring were altered, and no Course Outcomes were fabricated. All corrections originate from fixing deterministic PDF parsing defects and recomputing stored documents and downstream analytics from source text.

---

## 1. Independent Source PDF Inventory

### 1.1 Overall Inventory Summary

| Inventory Metric | 2024 Scheme (`1st sem mca 2024.pdf`) | 2026 Scheme (`1st sem mca 2026.pdf`) | Delta (2024 -> 2026) |
|---|---:|---:|---:|
| Total PDF Pages | 23 | 30 | +7 |
| Subjects | 6 | 7 | +1 |
| Academic Units | 27 | 29 | +2 |
| Extracted Topics (Uniform Rule) | **268** | **340** | **+72** |
| Course Outcomes (COs) | **25** | **32** | **+7** |

### 1.2 Subject-Wise Source Distribution — 2024 Scheme (`doc_2024_test`)

| Code | Subject Title | Credits | Units | Unit Topic Distribution (U1..Un) | Total Topics | Total COs | Start Page |
|---|---|---:|---:|---|---:|---:|---:|
| `MMC101` | Programming and Problem Solving in C | 4 | 5 | `18, 10, 16, 9, 4` | 57 | 5 | p. 1 |
| `MMC102` | Discrete Mathematics and Graph Theory | 3 | 5 | `4, 7, 10, 7, 7` | 35 | 4 | p. 7 |
| `MMC103` | Database Management Systems (DBMS) | 3 | 5 | `30, 28, 11, 10, 7` | 86 | 3 | p. 10 |
| `MMC104` | Operating Systems | 3 | 5 | `12, 9, 6, 8, 4` | 39 | 3 | p. 13 |
| `MMC105` | Web Technologies | 3 | 5 | `14, 11, 2, 8, 6` | 41 | 4 | p. 16 |
| `MMCL106` | DBMS and Web Technologies Laboratory | 2 | 2 | `5, 5` | 10 | 6 | p. 18 |
| **Total** | **6 Subjects (5 Theory + 1 Lab)** | **18** | **27** | — | **268** | **25** | — |

### 1.3 Subject-Wise Source Distribution — 2026 Scheme (`doc_2026_test`)

| Code | Subject Title | Credits | Units | Unit Topic Distribution (U1..Un) | Total Topics | Total COs | Start Page |
|---|---|---:|---:|---|---:|---:|---:|
| `1MMC102` | DATABASE MANAGEMENT SYSTEM | 3 | 5 | `9, 17, 10, 7, 8` | 51 | 5 | p. 1 |
| `1MMC103` | Introduction to AI and Applications | 3 | 5 | `8, 8, 7, 15, 9` | 47 | 5 | p. 3 |
| `1MMC104` | Data Structures and Algorithms | 3 | 5 | `13, 9, 11, 8, 9` | 50 | 4 | p. 6 |
| `1MMC105` | Operating System and Shell Scripting | 4 | 5 | `13, 18, 24, 17, 15` | 87 | 5 | p. 9 |
| `1MMC106` | JAVA PROGRAMMING | 4 | 5 | `14, 18, 22, 20, 7` | 81 | 5 | p. 15 |
| `1MMCL107` | Data Structures and Algorithms Laboratory | 1 | 2 | `6, 6` | 12 | 4 | p. 19 |
| `1MMCL108` | WEB PROGRAMMING LAB | 1 | 2 | `6, 6` | 12 | 4 | p. 25 |
| **Total** | **7 Subjects (3 Theory + 2 IPCC + 2 Lab)** | **19** | **29** | — | **340** | **32** | — |

---

## 2. Root-Cause Diagnosis: `320` vs `328` (and Historical `369` / `204`) Topic Discrepancies

Inspection of previously stored JSON snapshots (`doc_484244d6.json`, `doc_ff65d86f.json`, `doc_a113d484.json`, `doc_2026_test.json`) and raw PDF text dumps revealed four parser-level root causes affecting both syllabi:

1. **Why `369` differed (`doc_484244d6.json`):** Older topic tokenization split inside unspaced hyphens (`Three-schema`, `Alpha-Beta`), inflating topic counts inside technical hyphenated compounds.
2. **Why `328` vs `320` differed (`doc_ff65d86f.json` vs `doc_2026_test.json`):**
   - Tightening hyphen splitting from `[-–—]` to spaced `\s+[-–—]\s+` eliminated **9** textbook chapter-note fragments leaked inside `1MMC105` (`grep and sed)`, `and Chapter 18 (awk`, `An Advanced Filter).`, `Branching with if)`, `Looping with while and until)`, `Branching with case)`, `Looping with for)`, `and Chapter 35 (Arrays).`, `and Chapter 36 (Exotica).`), while dropping 1 `1MMC104` Unit 4 string (`328 - 9 + 1` reverse delta = `-8`, i.e., `320` vs `328`).
   - However, **both `320` and `328`** remained inaccurate relative to the actual source PDFs:
     - Lab courses `1MMCL107` and `1MMCL108` scraped administrative `Note:` examination instructions (`3` bullets) and Textbook/Reference citations (`5–7` book items) as syllabus "topics", inflating lab counts from `12` & `12` (`6 Part-A + 6 Part-B`) to `20` & `21`.
     - `1MMCL108` simultaneously missed Part-A Experiment 5 (`Develop a User Login and Shopping Cart Simulation...`) because the textbook stop-pattern `r"Reference"` lacked word boundaries and matched substring `"preference"` inside `"user preferences"`.
     - `1MMC105` still leaked textbook citation remnants (`pp. 4-57)`, `Chapter 21...`).
3. **Why baseline 2024 showed `204` (`doc_2024_test`) instead of `268`:**
   - `MMC103` (DBMS) Units 4 and 5 used unspaced hyphens (`Transaction Concept- Transaction State-...`) and run-on clauses exceeding the old `80`-character topic length cap; items over 80 characters were routed to `subtopics`, leaving `MMC103 Unit 4` with **0 topics** and `MMC103 Unit 5` with **1 topic** (which also triggered two false-positive High-severity Sparse Unit PCRA risks of `64 pts` each).
   - `MMC101` Unit 5 leaked C lab problem text (`for the first 200 units 80 paise...`) and VTU footer marker `@#@#@`.
   - `MMCL106` missed Experiments 1–6 and 9–10 while picking up numbered SQL sub-queries.
4. **Course Outcome (CO) Text Truncation:** `parse_subject_course_outcomes` terminated extraction at the first newline character `\n`, truncating 18 of 32 2026 CO statements mid-sentence (e.g., dropping `"arrays"` in `1MMC105 CO4` and `"SQL"` in `1MMCL108 CO3`) and truncating 2024 `MMC102 CO4` before `"Transportation etc"`.

### Uniform Deterministic Extraction Rule Applied (`backend/app/services/syllabus_parser.py`)

Both PDFs now pass through one identical parsing pipeline:
- Strip page markers (`<<<PAGE_X>>>`, `@#@#@`, VTU date stamps like `17082026`), `Number of Hours` boilerplate, and inline textbook references (`Textbook N`, `Chapter ...`, `pp. ...`).
- Rejoin PDF line-wrap hyphenation while preserving compound terms (`Client-Server`, `B-Trees`, `Validation-Based`), split on semicolons, periods, commas (outside parenthetical lists), and spaced dashes (`\s+[-–—]\s+` or `[-–—]\s+`), deduplicate per unit, and allow full technical phrases up to 160 characters as primary topics.
- Terminate theory-unit parsing cleanly before `PRACTICAL COMPONENTS` / `Sl. NO Experiments`; parse laboratory units strictly inside Experiments `PART-A` and `PART-B` while stopping at exam `Note:` blocks and textbook/reference headers (`\bReference\s*books?\b` word boundary).
- Join multi-line wrapped Course Outcome descriptions verbatim without truncation.

---

## 3. Bloom's Taxonomy Reconciliation & Course Outcome Audit

### 3.1 Resolution of the 2024 `Total = 26` Anomaly (`L1–L6 = 0/6/12/2/2/4` -> `0/6/12/2/1/4`)

- Prior summary tables reported 2024 cognitive counts of `0 / 6 / 12 / 2 / 2 / 4` (summing to **26** outcomes), conflicting with the verified source count of **25** Course Outcomes (`MMC101: 5`, `MMC102: 4`, `MMC103: 3`, `MMC104: 3`, `MMC105: 4`, `MMCL106: 6`).
- Full re-evaluation of every individual 2024 CO confirms **`Evaluate (L5) = 1`** (`MMCL106 CO6`), not `2`. The verified 2024 cognitive distribution is **`0 / 6 / 12 / 2 / 1 / 4 = 25`**:
  - **Remember (L1):** `0` (`0.0%`)
  - **Understand (L2):** `6` (`24.0%`)
  - **Apply (L3):** `12` (`48.0%`)
  - **Analyze (L4):** `2` (`8.0%`)
  - **Evaluate (L5):** `1` (`4.0%`)
  - **Create (L6):** `4` (`16.0%`)
  - **LOTS (L1–L2):** `6 / 25` (**24.0%**) | **HOTS (L3–L6):** `19 / 25` (**76.0%**) | **Average Cognitive Level:** **L3.40** | **Average Quality Score:** **86.2 / 100**

*(Note on Source PDF Annotations: The 2024 PDF prints author-entered `L`-level tags next to theory COs — e.g., `MMC101 CO1` `"Demonstrate knowledge on C Programming constructs"` is tagged `L5` in the source PDF. CurricuLens classifies cognitive levels by linguistic verb + object evidence rather than trusting unverified PDF tags, and flags ambiguous/multi-verb COs for faculty review rather than altering their wording.)*

### 3.2 Subject-Wise Bloom's Summary — 2024 Scheme (Reconciled Sum = 25)

| Code | Subject Title | COs | L1 | L2 | L3 | L4 | L5 | L6 | LOTS (%) | HOTS (%) | Avg Lvl | Avg Qual | Avg Conf | Needs Review |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `MMC101` | Programming and Problem Solving in C | 5 | 0 | 1 | 3 | 0 | 0 | 1 | 1 (20.0%) | 4 (80.0%) | L3.40 | 90.8 | 0.72 | 3 / 5 |
| `MMC102` | Discrete Mathematics and Graph Theory | 4 | 0 | 2 | 2 | 0 | 0 | 0 | 2 (50.0%) | 2 (50.0%) | L2.50 | 77.5 | 0.78 | 1 / 4 |
| `MMC103` | Database Management Systems (DBMS) | 3 | 0 | 1 | 0 | 1 | 0 | 1 | 1 (33.3%) | 2 (66.7%) | L4.00 | 79.6 | 0.71 | 2 / 3 |
| `MMC104` | Operating Systems | 3 | 0 | 1 | 1 | 1 | 0 | 0 | 1 (33.3%) | 2 (66.7%) | L3.00 | 91.7 | 0.86 | 0 / 3 |
| `MMC105` | Web Technologies | 4 | 0 | 1 | 2 | 0 | 0 | 1 | 1 (25.0%) | 3 (75.0%) | L3.50 | 90.7 | 0.82 | 0 / 4 |
| `MMCL106` | DBMS and Web Technologies Laboratory | 6 | 0 | 0 | 4 | 0 | 1 | 1 | 0 (0.0%) | 6 (100.0%) | L3.83 | 85.9 | 0.71 | 4 / 6 |
| **TOTAL** | **All 2024 Subjects** | **25** | **0** | **6** | **12** | **2** | **1** | **4** | **6 (24.0%)** | **19 (76.0%)** | **L3.40** | **86.2** | — | **10 / 25** |

### 3.3 Subject-Wise Bloom's Summary — 2026 Scheme (Reconciled Sum = 32)

| Code | Subject Title | COs | L1 | L2 | L3 | L4 | L5 | L6 | LOTS (%) | HOTS (%) | Avg Lvl | Avg Qual | Avg Conf | Needs Review |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1MMC102` | DATABASE MANAGEMENT SYSTEM | 5 | 0 | 0 | 4 | 0 | 0 | 1 | 0 (0.0%) | 5 (100.0%) | L3.60 | 92.5 | 0.85 | 0 / 5 |
| `1MMC103` | Introduction to AI and Applications | 5 | 0 | 1 | 2 | 2 | 0 | 0 | 1 (20.0%) | 4 (80.0%) | L3.20 | 86.0 | 0.80 | 1 / 5 |
| `1MMC104` | Data Structures and Algorithms | 4 | 0 | 1 | 3 | 0 | 0 | 0 | 1 (25.0%) | 3 (75.0%) | L2.75 | 93.8 | 0.82 | 0 / 4 |
| `1MMC105` | Operating System and Shell Scripting | 5 | 0 | 1 | 3 | 1 | 0 | 0 | 1 (20.0%) | 4 (80.0%) | L3.00 | 93.8 | 0.84 | 0 / 5 |
| `1MMC106` | JAVA PROGRAMMING | 5 | 0 | 1 | 2 | 0 | 0 | 2 | 1 (20.0%) | 4 (80.0%) | L4.00 | 89.8 | 0.76 | 1 / 5 |
| `1MMCL107` | Data Structures and Algorithms Laboratory | 4 | 0 | 0 | 3 | 0 | 0 | 1 | 0 (0.0%) | 4 (100.0%) | L3.75 | 87.2 | 0.79 | 1 / 4 |
| `1MMCL108` | WEB PROGRAMMING LAB | 4 | 0 | 0 | 1 | 0 | 0 | 3 | 0 (0.0%) | 4 (100.0%) | L5.25 | 92.2 | 0.79 | 0 / 4 |
| **TOTAL** | **All 2026 Subjects** | **32** | **0** | **4** | **18** | **3** | **0** | **7** | **4 (12.5%)** | **28 (87.5%)** | **L3.62** | **90.7** | — | **3 / 32** |

### 3.4 Complete Itemized Classification of All 25 Course Outcomes (2024 Scheme)

| Subject | CO | Verbatim Course Outcome Statement | Primary Level | Verb | Conf. | Quality | Status |
|---|---|---|---|---|---:|---:|---|
| `MMC101` | CO1 | Demonstrate knowledge on C Programming constructs | L2 Understand | `demonstrate` | 0.83 | 93.8 | Verified |
| `MMC101` | CO2 | Develop simple applications in C using basic constructs | L3 Apply | `develop` | 0.71 | 93.8 | Verified |
| `MMC101` | CO3 | Design and implement applications using arrays and strings | L6 Create | `design` | 0.68 | 86.2 | Needs Faculty Review |
| `MMC101` | CO4 | Develop and implement modular applications in C using functions | L3 Apply | `develop` | 0.68 | 86.2 | Needs Faculty Review |
| `MMC101` | CO5 | Develop applications in C using structures and pointers | L3 Apply | `develop` | 0.69 | 93.8 | Needs Faculty Review |
| `MMC102` | CO1 | Understand basic concepts of mathematical logic for analyzing propositions and proving theorems and Use sets and its operations algebraically for solving real world problems. | L2 Understand | `understand` | 0.68 | 57.5 | Needs Faculty Review |
| `MMC102` | CO2 | Understand the basics of graph theory and their various properties | L2 Understand | `understand` | 0.83 | 65.0 | Verified |
| `MMC102` | CO3 | Model problems using graphs and to solve these problems algorithmically | L3 Apply | `model` | 0.70 | 93.8 | Verified |
| `MMC102` | CO4 | Apply graph theory concepts to solve real world problems in Computer Networking, Telecommunication Infrastructure, Transportation etc | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `MMC103` | CO1 | Demonstrate the basic elements of a relational database management system | L2 Understand | `demonstrate` | 0.69 | 93.8 | Needs Faculty Review |
| `MMC103` | CO2 | Ability to identify the data models for relevant problems | L4 Analyze | `identify` | 0.76 | 58.8 | Verified |
| `MMC103` | CO3 | Design entity relationship and convert entity relationship diagrams into RDBMS and formulate SQL queries on the respect data | L6 Create | `design` | 0.68 | 86.2 | Needs Faculty Review |
| `MMC104` | CO1 | Describe the elements and various functionalities of the operating system | L2 Understand | `describe` | 0.88 | 87.5 | Verified |
| `MMC104` | CO2 | Apply the techniques of process management and demonstrate process synchronization deadlock handling. | L3 Apply | `apply` | 0.87 | 93.8 | Verified |
| `MMC104` | CO3 | Analyze various memory management strategies and file handling. | L4 Analyze | `analyze` | 0.84 | 93.8 | Verified |
| `MMC105` | CO1 | Explain the fundamental concepts of web technologies | L2 Understand | `explain` | 0.88 | 87.5 | Verified |
| `MMC105` | CO2 | Create the web pages using HTML and CSS | L6 Create | `create` | 0.81 | 93.8 | Verified |
| `MMC105` | CO3 | Implement user interactive web pages | L3 Apply | `implement` | 0.84 | 87.5 | Verified |
| `MMC105` | CO4 | Demonstrate the single window applications using AngularJS | L3 Apply | `demonstrate` | 0.75 | 93.8 | Verified |
| `MMCL106` | CO1 | Create database objects. | L3 Apply | `create` | 0.65 | 73.8 | Needs Faculty Review |
| `MMCL106` | CO2 | Design entity-relationship diagrams to solve given database applications. | L6 Create | `design` | 0.68 | 80.0 | Needs Faculty Review |
| `MMCL106` | CO3 | Implement a database schema for a given problem. | L3 Apply | `implement` | 0.71 | 87.5 | Verified |
| `MMCL106` | CO4 | Formulate SQL queries in Oracle for the given problem. | L3 Apply | `formulate` | 0.69 | 93.8 | Needs Faculty Review |
| `MMCL106` | CO5 | Apply normalization techniques to improve the database design for the given problem. | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `MMCL106` | CO6 | Build database and verify for its appropriate normalization for any given problem | L5 Evaluate | `build` | 0.67 | 86.2 | Needs Faculty Review |

### 3.5 Complete Itemized Classification of All 32 Course Outcomes (2026 Scheme)

| Subject | CO | Verbatim Course Outcome Statement | Primary Level | Verb | Conf. | Quality | Status |
|---|---|---|---|---|---:|---:|---|
| `1MMC102` | CO1 | Apply the basic concepts of Database Management | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `1MMC102` | CO2 | Write SQL, PL/SQL queries for a given problem scenario | L3 Apply | `write` | 0.86 | 93.8 | Verified |
| `1MMC102` | CO3 | Apply NoSQL data modeling concepts | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `1MMC102` | CO4 | Perform CRUD operations using MongoDB. | L3 Apply | `perform` | 0.86 | 93.8 | Verified |
| `1MMC102` | CO5 | Build a database for any given use-case. | L6 Create | `build` | 0.76 | 87.5 | Verified |
| `1MMC103` | CO1 | Explain the fundamental concepts of artificial intelligence, intelligent agents, agent architectures, and the characteristics of problem-solving environments. | L2 Understand | `explain` | 0.88 | 87.5 | Verified |
| `1MMC103` | CO2 | Apply search strategies, optimization techniques, and knowledge representation methods to solve artificial intelligence problems. | L3 Apply | `apply` | 0.89 | 87.5 | Verified |
| `1MMC103` | CO3 | Analyse adversarial search, logical inference, and machine learning approaches for intelligent decision-making in diverse application domains. | L4 Analyze | `analyse` | 0.84 | 87.5 | Verified |
| `1MMC103` | CO4 | Apply explainability, bias mitigation, fairness, ethics, responsible AI principles, and performance measures in the development and assessment of artificial intelligence solutions. | L3 Apply | `apply` | 0.71 | 87.5 | Verified |
| `1MMC103` | CO5 | Analyse and explain the use of Artificial Intelligence techniques in solving real-world problems. | L4 Analyze | `analyse` | 0.68 | 80.0 | Needs Faculty Review |
| `1MMC104` | CO1 | Demonstrate fundamental concepts of different data structures and basic algorithmic analysis. | L2 Understand | `demonstrate` | 0.83 | 93.8 | Verified |
| `1MMC104` | CO2 | Use linear structures like arrays, linked lists, stacks, and queues to manage sequential data. | L3 Apply | `use` | 0.86 | 93.8 | Verified |
| `1MMC104` | CO3 | Develop functions using non-linear structures like trees and graphs alongside their searching and traversal protocols. | L3 Apply | `develop` | 0.71 | 93.8 | Verified |
| `1MMC104` | CO4 | Apply suitable data structures and algorithm techniques to effectively solve real- world computational or engineering problems. | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `1MMC105` | CO1 | Explain the basic concepts of operating systems, including processes, memory, file systems, and resource management | L2 Understand | `explain` | 0.88 | 93.8 | Verified |
| `1MMC105` | CO2 | Analyze CPU scheduling, deadlock handling, memory allocation, and page replacement techniques for solving operating system problems. | L4 Analyze | `analyze` | 0.84 | 93.8 | Verified |
| `1MMC105` | CO3 | Use Linux commands for file management, process management, file permissions, filters, pipes, and input/output redirection. | L3 Apply | `use` | 0.86 | 93.8 | Verified |
| `1MMC105` | CO4 | Develop shell scripts using variables, operators, decision-making statements, loops, functions, arrays, and command-line arguments. | L3 Apply | `develop` | 0.71 | 93.8 | Verified |
| `1MMC105` | CO5 | Apply shell scripting to automate file management, backups, log analysis, and basic system monitoring tasks. | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `1MMC106` | CO1 | Demonstrate object-oriented programming concepts. | L2 Understand | `demonstrate` | 0.69 | 73.8 | Needs Faculty Review |
| `1MMC106` | CO2 | Apply Java constructs to obtain solutions. | L3 Apply | `apply` | 0.89 | 93.8 | Verified |
| `1MMC106` | CO3 | Develop reusable and efficient Java code. | L6 Create | `develop` | 0.73 | 93.8 | Verified |
| `1MMC106` | CO4 | Build a Java based client-server application. | L6 Create | `build` | 0.76 | 93.8 | Verified |
| `1MMC106` | CO5 | Implement Java application using Spring framework. | L3 Apply | `implement` | 0.71 | 93.8 | Verified |
| `1MMCL107` | CO1 | Make use of appropriate data structures and algorithmic techniques to solve complex, real-world computational problems. | L3 Apply | `make` | 0.86 | 93.8 | Verified |
| `1MMCL107` | CO2 | Develop code to perform required operations and validate results. | L3 Apply | `develop` | 0.68 | 80.0 | Needs Faculty Review |
| `1MMCL107` | CO3 | Make use of appropriate programming tools and development environments for implementing, testing, and debugging data structure and algorithm applications. | L3 Apply | `make` | 0.86 | 87.5 | Verified |
| `1MMCL107` | CO4 | Build a technical document consisting of experiment setup, design, implementation, and results with inferences. | L6 Create | `build` | 0.76 | 87.5 | Verified |
| `1MMCL108` | CO1 | Design responsive web pages using HTML5, CSS3, Bootstrap, and JavaScript. | L6 Create | `design` | 0.85 | 93.8 | Verified |
| `1MMCL108` | CO2 | Implement client-side and server-side scripting techniques for form processing. | L3 Apply | `implement` | 0.84 | 87.5 | Verified |
| `1MMCL108` | CO3 | Develop database-driven web applications by performing CRUD operations using SQL. | L6 Create | `develop` | 0.73 | 93.8 | Verified |
| `1MMCL108` | CO4 | Build web applications that interact with NoSQL databases such as MongoDB. | L6 Create | `build` | 0.76 | 93.8 | Verified |

---

## 4. Before-vs-After Reconciliation Across All Downstream Modules

All persisted 2024 and 2026 document records in `backend/data/documents` (124 files total across sessions) and downstream caches (`comparisons`, `cri`, `pcra`, `blooms`, `analytics`) were recomputed using existing unaltered analytical engines:

| Metric / Module | Pre-Audit Stored Value | Reconciled Source Value | Explanation of Shift |
|---|---:|---:|---|
| 2024 Extracted Topics | 204 | **268** | Recovered `MMC103` U4/U5 (`>80`-char compound topics) & `MMCL106` Exp 1–10; removed `MMC101` noise |
| 2026 Extracted Topics | 320 (or 328 / 369) | **340** | Excluded lab exam notes/books (`20->12`, `21->12`), recovered `1MMCL108` Exp 5, fixed over-long topic cutoff |
| Stage 5 Total Topic Records Analyzed | 489 | **559** | `214` aligned (`108` DBMS + `106` OS): `14` unchanged, `21` modified, `291` added, `219` removed, `14` review |
| CRI (2024 -> 2026) | 92.10 -> 95.00 (+2.90) | **92.02 -> 94.92 (+2.90)** | Topic Coverage & Distribution dimension recalculated on `268` vs `340` clean topics |
| PCRA Baseline (2024) Risks & Points | 14 risks (576 pts) | **12 risks (460 pts)** | Eliminated false High Sparse-Unit risks (`MMC103` U4/U5) and noise-driven overlaps; 1 High (`MMC105 U3`), 9 Medium, 2 Low |
| PCRA Target (2026) Confirmed Risks | 4 conf / 5 obs (132 / 168 pts) | **4 conf / 4 obs (132 / 132 pts)** | Removed artificial `1MMCL107 <-> 1MMCL108` exam-note overlap (`0` unconfirmed findings) |
| PCRA Confirmed Reduction & Lifecycle | -77.1% | **-71.3%** | `4` resolved (`168 pts`), `2` persistent (`60 pts`), `6` no longer assessable (`232 pts`), `2` newly detected (`72 pts`) |
| Bloom's 2024 Distribution (`L1..L6`) | `0/6/12/2/2/4` (26 anomaly) | **`0/6/12/2/1/4` (25)** | Corrected `L5 Evaluate` count from `2` to `1` (`MMCL106 CO6`); `24.0%` LOTS / `76.0%` HOTS; Avg `L3.40` |
| Bloom's 2026 Distribution (`L1..L6`) | `0/4/18/3/0/7` (32) | **`0/4/18/3/0/7` (32)** | Preserved `12.5%` LOTS / `87.5%` HOTS; Avg `L3.62`; Quality improved `90.5 -> 90.7` from full CO text |

---

## 5. Verification, Code & Build Evidence

1. **Backend Automated Test Suites (`backend\.venv\Scripts\python.exe`):** All 7 suites passed (`0` failures, `0` skipped assertions):
   - `test_stage5_comprehensive.py`: **19 / 19** scenarios passed
   - `test_stage6_cri.py`: **14 / 14** tests passed
   - `test_stage7_pcra.py`: **18 / 18** tests passed
   - `test_stage8_blooms.py`: **16 / 16** tests passed (including new subject-sum reconciliation checks for `25` and `32` COs)
   - `test_stage9_integrated_analytics.py`: **4 / 4** tests passed
   - `test_stage10_reports.py`: **5 / 5** tests passed
   - `test_stage11_auth_and_persistence.py`: **4 / 4** tests passed
2. **Frontend Production Build (`npm --prefix frontend run build`):** Passed cleanly (`vite build`, 2,115 modules transformed in 30.99s).
3. **Exported PDF Audit Verification:** Inspected all 16 pages of `CurricuLens_Report_20261203_201729_6e01e9.pdf` via PyMuPDF — confirmed matching TOC page numbers (`2–16`), genuine CRI Areas Requiring Attention (`7/7` subjects omit introductory Course Objectives block, `-10.0 pts`), PCRA lifecycle retention (`2/12 base = 16.7%`, `2/4 target = 50.0%`, assessable-scope reduction `-73.7%`, retained severity delta `0.0%`), explicit Source-Declared vs. CurricuLens Bloom's Reconciliation (`2024`: `19/25` source-declared with `8` matches & `11` discrepancies requiring faculty review including `MMC101: L5, L4, L5, L4, L4`; `2026`: `0/32` declared in source PDF), full subject-wise Bloom's tables (`0/6/12/2/1/4` and `0/4/18/3/0/7`), zero internal `Stage X` leaks, and 100% consistent KPI numbers.
4. **Pending Academic Review Flags:** `10 / 25` COs in 2024 and `3 / 32` COs in 2026 remain marked `Needs Faculty Review` (and 14 semantic topic borderlines remain in manual review) for faculty committee confirmation.
