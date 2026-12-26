# AcademicCore

<div align="center">

[![Python 3.11+](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776AB.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Tests Passing](https://img.shields.io/badge/tests-ver%20TEST--SUITE-2ea44f.svg?style=flat-square&logo=pytest&logoColor=white)](docs/testing/TEST-SUITE.md)
[![Status](https://img.shields.io/badge/status-D6--D7--F9--F10--F11%20CERTIFIED-0052CC.svg?style=flat-square&logo=academia&logoColor=white)]()
[![Zero-Float Core](https://img.shields.io/badge/arithmetic-zero--float%20core-8A2BE2.svg?style=flat-square)]()
[![Oracle Verified](https://img.shields.io/badge/oracle-ngspice%2047%20verified-E34F26.svg?style=flat-square)]()
[![License](https://img.shields.io/badge/license-MIT-informational.svg?style=flat-square)]()

**A high-precision, deterministic academic engineering, physics simulation, and verification platform.**  
*Bridging exact circuit physics, semiconductor modeling, curriculum governance, and high-integrity assessment.*

---

[Key Capabilities](#key-capabilities--architectural-pillars) •
[Architecture](#architectural-overview) •
[Subsystems](#subsystems-deep-dive) •
[Component Matrix](#supported-components--elements) •
[Phase Ledger](#phase-ledger--certification-status) •
[Code Examples](#hands-on-code-recipes) •
[Quickstart](#developer-quickstart)

---

</div>

> [!IMPORTANT]
> **Deterministic Sovereignty Principle**:  
> AcademicCore operates fully without requiring a Large Language Model (LLM). When a mathematical, physical, or numerical answer exists, it is obtained via deterministic, closed-form, or exact numerical algorithms. AI is utilized strictly as an explanatory, conversational, and pedagogical layer—never as the mathematical or physical authority of the system.

> [!NOTE]
> **Zero-Float Physical Core Invariant**:  
> All physical quantities, circuit equations, conductances, node voltages, and student scores are evaluated using exact rationals (`fractions.Fraction`) or arbitrary-precision `Decimal` (50 to 80 digits). Floating-point conversions are banned from physical calculations and grading arithmetic to prevent IEEE-754 numerical drift, enforced via continuous AST static analysis tripwires.

---

> [!IMPORTANT]
> **Verification scope:** the last *full* suite run recorded in
> `docs/testing/TEST-SUITE.md` is local and non-CI. Phases 0–2 were verified with
> targeted runs (errors, UI/UX, architecture, LaTeX renderers); **no new full-suite
> run or remote CI** is claimed for them. See `CHANGELOG.md` and the phase design
> in `docs/superpowers/specs/2026-11-17-academiccore-latex-perf-polish-design.md`.
> **LaTeX step rendering is partially implemented** (see the capability below and
> `docs/specs/PASOS-LATEX-COBERTURA.md`): 2 of 7 step models are connected to the
> KaTeX view. Visual polish and rule-11 validation remain pending.

---

## Key Capabilities & Architectural Pillars

- **Unified MNA Circuit Solver**: Full Modified Nodal Analysis supporting:
  - **Linear DC**: Exact rational solver (`Fraction`) over arbitrary topologies with machine-zero residuals.
  - **AC Steady-State**: Complex frequency-domain phasors ($e^{+j\omega t}$) supporting inductors, capacitors, and complex power.
  - **Nonlinear DC**: Damped Newton-Raphson solver with Shockley diodes and BJT Ebers-Moll transistors.
  - **Small-Signal AC (F8-J)**: First-order Taylor linearization around frozen DC operating points ($\mathbf{J}(\mathbf{x}_0)$), extracting dynamic transconductance ($g_m$), input resistance ($r_\pi$), and output conductance ($g_o$).
- **Nonlinear Semiconductor Physics**:
  - Full Shockley diode companion models with geometric voltage clamping.
  - Coupled $3 \times 3$ analytical Jacobians for Bipolar Junction Transistors (NPN and PNP) under Ebers-Moll formulation.
  - Provable matrix conservation invariants: $\sum_i J_{ij} = 0$ (KCL conservation) and $\sum_j J_{ij} = 0$ (reference voltage shift invariance).
- **Simulation (Circuits Lab CI-6, closed 2026-12-14 with declared deviations; GitHub CI not run by express user instruction; GP/diode charges, MOS2, substrates, Meyer, XTF/PTF and JFET charges added 2026-12-14/15, merged to main via PR #304)**: OP, DC, AC, transient, noise, Monte Carlo, worst case and parametric analyses through `corre`, each with a second path. It also offers:
  - a float fast engine for large linear circuits;
  - a job queue with cancel and resume;
  - an ideal/lossy transmission line in both engines;
  - periodic steady state by shooting.

  Status and limits are in [`docs/gates/GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`](docs/gates/GATE-CIRCUITS-LAB-CI6-CIERRE-2.md).
- **Physical Law Verification Engine**: Every solved circuit automatically evaluates Kirchhoff's Current Law (KCL), Kirchhoff's Voltage Law (KVL), and Tellegen's power balance theorem ($\sum P = 0$) with residual tolerances down to $10^{-24}\text{ W}$.
- **Industrial Oracle Cross-Validation**: Continuous automated regression against 64-bit `ngspice 47` guarantees relative solution error $< 10^{-4}$ ($0.01\%$) and phase error $< 0.05^\circ$ across canonical benchmark circuits.
- **Durable Assessment & Evaluation Platform (F9)**:
  - Session state-machine lifecycle (`NOT_STARTED` $\to$ `IN_PROGRESS` $\to$ `SUBMITTED`, `EXPIRED`, `CANCELLED`).
  - Strict `Decimal` scoring policy supporting positive marks, partial credit, negative penalties, and pass/fail thresholds.
  - SQLite persistence with crash recovery and countdown timer survival across process restarts.
  - Deterministic pseudo-random seed permutations for student exam shuffling.
  - **Deterministic correction engine** (`f9-correct/1`): all 7 D6 question types — exact-set/bool, `Decimal`+units+tolerance/precision numerics, certified symbolic equivalence, honest `needs_review` for open answers; zero content execution.
  - **Frozen attempt snapshots**: per-session question digests (`d6-question/1`) + immutable per-item evidence rows; later bank edits never rewrite history.
- **Neutral Question Bank & Knowledge Ingestion (D6 + D7)**:
  - Versioned neutral bank schema (`d6-question-bank/1`): 7 question types, closed `answer_spec` contracts, canonical JSON + `sha256(tag‖0x00‖canonical)` digests, strict-core + `x-` extensions, no persistence parallel to the app.
  - Deterministic ingestion into the existing Knowledge Core: concept reuse via `study_concepts`, formula persistence, idempotent (digest), versioned (create/unchanged/update/conflict), one-transaction applies.
- **Mastery Model (F10)**:
  - Beta-Binomial conjugate model over F9 evidence (`f10-beta/1`): `P(mastery)=α/(α+β)` in exact `Decimal`, prior Beta(1,1) configurable, founded Beta variance, topic/subject aggregation from the real D7 hierarchy. LLM = OFF, fully deterministic.
- **Adaptive Engine (F11)**:
  - Deterministic practice planner (`f11-adaptive/1`) over F10 mastery: versioned score (mastery 60 / difficulty 20 / relevance 15 / diversity 5), stable tie-break (score DESC, id ASC), per-concept caps, subject-level prerequisites, idempotent persisted plans. **LLM=OFF complete** — no AI import, no LLM authority anywhere.
- **Academic Management & Knowledge Hierarchy**: 7-tier academic curriculum tree (University $\to$ Degree $\to$ Academic Year $\to$ Term $\to$ Subject $\to$ Topic $\to$ Section) with prerequisite DAG validation and weighted gradebooks.
- **Document & Authoring Engine**: Canonical Document AST with LaTeX math formulas, bidirectional Markdown/HTML roundtrip, native PDF generation, Content-Addressable Storage (CAS SHA-256), and transactional undo/redo commands.
- **Exact Math Laboratory (MathLab)**: 131 registered operations (2026-11-19, `pulido.certifica()`; 125/127/129 were earlier snapshots) over a pure exact CAS (no NumPy, no `eval`), each result with its steps, the reason for the chosen method and an independent second-path seal (`verificado` / `solo_numerico` / `discrepa`). Rational primitives also over ℚ(√k) (x⁴+1, x⁶+1), series without closed form summed with a bounded tail, and a desktop page (*Learn › Math*) with per-block tabs, live formula preview, navigable steps and linked graphs. An oracle test file cross-checks every sub-calculation against NumPy/SymPy or code written in the test. Validation against official solved exercises is **partial and catalogued** in [`MATHLAB_VALIDACION_OFICIAL.md`](docs/labs/MATHLAB_VALIDACION_OFICIAL.md): 14 cases with traceable official answers out of 286 tests in 11 source files; the 7 hand-computed tests found in the audit were repaired and are guarded by AST regression tests. A separate inventory lists theories, operations and theorems the project declares absent in [`MATHLAB-HUECOS-TEORICOS.md`](docs/labs/MATHLAB-HUECOS-TEORICOS.md); its first four gaps were closed on 2026-11-19: supremo/ínfimo and rational bounds with exact `Fraction` enclosures ([`2026-11-19-mathlab-supremo-cotas-diseno.md`](docs/superpowers/specs/2026-11-19-mathlab-supremo-cotas-diseno.md)), and Euler substitutions plus the weak law of large numbers for iid Bernoulli ([`2026-11-19-mathlab-euler-grandes-numeros-diseno.md`](docs/superpowers/specs/2026-11-19-mathlab-euler-grandes-numeros-diseno.md)). Both were later widened to all three Euler forms with rational or irrational surds (selectable via `forma`) and to five iid laws with five concentration bounds in the weak law (n ≤ 2000, Poisson declared partial). Gaps 5 and 6 were then addressed in finite scope: a verified finite-group engine (ℤₙ, ℤₙ*, Sₙ, Dₙ, Aₙ, subgroups/quotients) and a bounded proof-certificate checker (cited textbook proofs remain explicitly labeled as unverified traces). The proof checker now re-derives finite-quantified certificates, and both entry points label the six cited textbook proofs as unverified traces. The inventory's rejection list has been triaged into resolved, mathematically permanent, and bounded-improvement cases. The remaining gaps are still listed in the inventory.
- **LaTeX step rendering (partially implemented)**: a shared `Step.latex` model and an offline KaTeX 0.16.11 view (`ui/latex_view.py`, QWebEngine) typeset step formulas in **MathLab and Physics**, with a text fallback. Coverage is intentionally partial — 64 MathLab producers (derivative/gradient/integral/primitive/improper/limit) and 138 Physics producers emit LaTeX; 2 of 7 step models are connected, the rest remain on text. The canonical inventory, exclusions and remaining gaps are in [`PASOS-LATEX-COBERTURA.md`](docs/specs/PASOS-LATEX-COBERTURA.md); the Windows `.exe` with QWebEngine is not yet verified.
- **Zero Dynamic Code Execution**: Zero usage of `eval`, `exec`, `compile`, or uncontrolled subprocess calls.

---

## Architectural Overview

AcademicCore is structured as a modular monolith adhering to Domain-Driven Design (DDD), clean architecture boundaries, and transactional persistence.

```mermaid
graph TD
    subgraph UI & Application Layer
        APP[AcademicApp Facade]
        CLI[Command Line Interface]
        SRV_ACAD[AcademicService]
        SRV_ENG[CircuitsService]
        SRV_AUTH[AuthoringService]
        SRV_ASSESS[AssessmentService]
    end

    subgraph Core Domain Engines
        ENG_CIRC[Circuit & Topology Model]
        ENG_UNITS[SI Units & Dimensional Metrology]
        ENG_AST[Document AST & LaTeX Engine]
        ENG_EVAL[Assessment & Grading Engine]
        ENG_TREE[Academic Curriculum Hierarchy]
    end

    subgraph High-Precision Solvers
        MNA_LIN[Linear DC Solver\nFraction Exact]
        MNA_AC[AC Phasor Solver\nDecimalComplex]
        MNA_NR[Nonlinear DC Solver\nDamped Newton-Raphson]
        MNA_SS[Small-Signal Linearized AC\nFirst-Order Taylor]
    end

    subgraph Infrastructure & Storage
        DB[(SQLite 3 + FTS5\nacademic.db)]
        CAS[CAS SHA-256\nContent-Addressable Storage]
        SPICE[ngspice 47 Oracle\nSubprocess Sandbox]
    end

    APP --> SRV_ACAD & SRV_ENG & SRV_AUTH & SRV_ASSESS
    SRV_ENG --> ENG_CIRC & ENG_UNITS
    SRV_ASSESS --> ENG_EVAL
    SRV_AUTH --> ENG_AST
    SRV_ACAD --> ENG_TREE

    ENG_CIRC --> MNA_LIN & MNA_AC & MNA_NR & MNA_SS
    MNA_SS --> MNA_NR
    MNA_NR --> SPICE

    SRV_ENG & SRV_ASSESS & SRV_AUTH & SRV_ACAD --> DB
    SRV_AUTH --> CAS
```

---

## Subsystems Deep Dive

### 1. Circuit & Semiconductor Simulation Core (F6, F7, F8-A → F8-J)

The simulation core models electrical networks with metrological rigor, avoiding numerical float degradation:

1. **Constitutive MNA Formulations**:
   - Formulates the system $\mathbf{A} \mathbf{x} = \mathbf{b}$ where $\mathbf{x} = [\mathbf{v}^T, \mathbf{i}_{\text{aux}}^T]^T$.
   - Incorporates auxiliary current unknowns for independent voltage sources ($V$), op-amps ($O$), transformers ($T$), CCVS ($H$), and CCCS ($F$).
2. **AC Frequency-Domain Phasors**:
   - Supports inductive ($Z_L = j\omega L$) and capacitive ($Y_C = j\omega C$) elements.
   - Computes complex apparent power $\mathbf{S} = P + jQ$, power factor, Thévenin/Norton equivalents ($Z_{th}, V_{th}$), and resonant quality factors ($Q$).
   - Computes Bode magnitude (dB) and unwrapped phase responses across arbitrary frequency sweeps.
3. **Nonlinear Semiconductor Modeling (Shockley & Ebers-Moll)**:
   - Solves nonlinear operating points via damped Newton-Raphson with geometric line-search backtracking:
     $$\mathbf{J}(\mathbf{v}^{(k)}) \Delta \mathbf{v}^{(k)} = -\mathbf{f}(\mathbf{v}^{(k)})$$
   - Analytical Ebers-Moll BJT formulation:
     $$I_E = \frac{I_S}{\alpha_F}\left(e^{V_{BE}/V_T} - 1\right) - I_S\left(e^{V_{BC}/V_T} - 1\right)$$
     $$I_C = I_S\left(e^{V_{BE}/V_T} - 1\right) - \frac{I_S}{\alpha_R}\left(e^{V_{BC}/V_T} - 1\right)$$
   - Automatic classification into operational modes: **Active**, **Saturation**, **Cutoff**, and **Reverse Active**.
4. **Small-Signal Linearization (F8-J)**:
   - Evaluates first-order Taylor expansion around frozen DC operating point $\mathbf{x}_0$:
     $$g_m = \left.\frac{\partial I_C}{\partial V_{BE}}\right|_{\mathbf{x}_0}, \quad r_\pi = \left(\left.\frac{\partial I_B}{\partial V_{BE}}\right|_{\mathbf{x}_0}\right)^{-1}, \quad r_o = \left(\left.\frac{\partial I_C}{\partial V_{CE}}\right|_{\mathbf{x}_0}\right)^{-1}$$
   - Seamlessly stitches the linearized dynamic conductances into the high-precision complex AC solver for frequency response sweeps.

---

### 2. Assessment & Evaluation Platform (F9-A → F9-D)

Designed for high-stakes academic testing, certification exams, and automated homework grading:

- **Strict `Decimal` Scoring Policy**: All score weights, penalties, partial credits, and final results are represented as Python `Decimal` objects, completely eliminating rounding errors common in standard LMS systems.
- **Session State Machine**:
  ```text
  [NOT_STARTED] ──> start() ──> [IN_PROGRESS] ──> submit() ──> [SUBMITTED]
                                      │
                                      ├──> timer_expired ──────> [EXPIRED]
                                      └──> cancel() ───────────> [CANCELLED]
  ```
- **Crash Recovery & Timer Survival**:
  - Expiration timestamps (`expires_at`) are stored persistently as ISO-8601 UTC strings in SQLite.
  - If a student's client or server process restarts mid-exam, the session recovers its exact remaining countdown time. If the deadline has elapsed during downtime, the session is atomically transitioned to `EXPIRED`.
- **Flexible Grading Policies**:
  - Configurable partial credit for multi-step numerical exercises.
  - Configurable negative marking penalties for incorrect attempts.
  - Strict minimum score clamping (prevents negative overall marks).
  - Configurable passing thresholds (e.g., `Decimal("5.0")` out of `10.0`).
- **Deterministic Exam Generation**:
  - Deterministic pseudo-random item shuffling and option randomization via seed integers.
  - Allows regenerating the exact exam variant for retroactive academic auditing.

---

### 3. Academic Curriculum & Knowledge Tree (F1, F4)

Organizes educational content into a formal 7-tier hierarchical ontology:

```text
University (Institution)
  └── Degree (e.g., B.S. in Electrical Engineering)
        └── Academic Year (e.g., Year 2 - 2025/2026)
              └── Term (e.g., Fall Semester)
                    └── Subject (e.g., Circuit Theory I)
                          └── Topic (e.g., Bipolar Transistors)
                                └── Section (e.g., Small-Signal Analysis)
```

- **Activity Lifecycle**: Tracks readings, laboratory sessions, assessments, and projects.
- **Prerequisite Graphs**: Enforces Directed Acyclic Graph (DAG) dependencies between subjects and topics.
- **Weighted Gradebook**: Supports weighted scoring scales, optional assignments, and additive GPA calculations.

---

### 4. Content, Document & Authoring Engine (F2, F3, F5)

- **Canonical Document AST**:
  - Rich document tree supporting headers, lists, code blocks, tables, callout blocks, and LaTeX math formulas ($\LaTeX$).
  - 100% fidelity roundtrip between Markdown and HTML.
  - Direct native PDF generation without headless browser dependencies.
- **Content-Addressable Storage (CAS)**:
  - Files and media are deduplicated and indexed by SHA-256 digests.
  - SQLite FTS5 integration enables sub-millisecond full-text search across all authored materials.
- **Transactional Authoring Commands**:
  - 7 verifiable editing commands (`InsertNode`, `DeleteNode`, `UpdateNode`, `MoveNode`, etc.).
  - Full transactional undo/redo stack with document schema validation rules.

---

### 5. Question Bank, Ingestion & Mastery (D6, D7, F9, F10)

- **Neutral Question Bank (D6)**: versioned schema `d6-question-bank/1` with 7 question types, closed `answer_spec` contracts per type, canonical JSON serialization and reproducible `sha256(tag‖0x00‖canonical)` digests. Strict core + explicit `x-` extensions; no persistence parallel to the application.
- **Structured Ingestion (D7)**: deterministic bridge into the existing Knowledge Core. Concept reuse via `study_concepts`, formula persistence, idempotent applies (per-bank and per-question digests), explicit versioning (`create`/`unchanged`/`update`/`conflict`), one-transaction applies with post-commit verification.
- **Formal Assessment (F9)**: deterministic correction engine `f9-correct/1` over all D6 types (exact-set/bool, `Decimal`+units+tolerance/precision, certified symbolic equivalence, honest `needs_review` for open answers). Frozen attempt snapshots (per-question digests) and immutable per-item evidence rows; `GradingPolicy` scoring unchanged.
- **Mastery Model (F10)**: Beta-Binomial conjugate model (`f10-beta/1`) over F9 evidence — `P(mastery)=α/(α+β)` in exact `Decimal`, configurable prior Beta(1,1), founded Beta variance, idempotent applies and reproducible rebuilds, topic/subject aggregation derived from the real D7 hierarchy. Fully deterministic, LLM = OFF.
- **Adaptive Engine (F11)**: deterministic practice planner (`f11-adaptive/1`) over F10 mastery — versioned score (60/20/15/5), mastery→difficulty fit, stable tie-break, per-concept caps, subject-level prerequisites, `exclude_done` repetition control, idempotent plans (`plan_id = plan_digest`, migration 019). **LLM=OFF: complete implementation, not an empty fallback.**

---

## Supported Components & Elements

| Symbol | Name | Operating Domain | Mathematical Model & Stamping Formulation | Reference Report |
|:---:|:---|:---:|:---|:---:|
| **R** | Resistor | DC, AC, NL | Ohm's law: $V = R \cdot I$, conductance stamping $G = 1/R$ | [`GATE-F8B.md`](docs/gates/GATE-F8B.md) |
| **L** | Inductor | AC Phasor | Impedance $Z_L = j\omega L$, reactive power $Q_L = \frac{1}{2}\omega L \vert I\vert^2$ | [`GATE-F8D3.md`](docs/gates/GATE-F8D3.md) |
| **C** | Capacitor | AC Phasor | Admittance $Y_C = j\omega C$, reactive power $Q_C = -\frac{1}{2}\omega C \vert V\vert^2$ | [`GATE-F8D3.md`](docs/gates/GATE-F8D3.md) |
| **V** | Voltage Source | DC, AC, NL | Independent voltage constraint, auxiliary current variable | [`GATE-F8B.md`](docs/gates/GATE-F8B.md) |
| **I** | Current Source | DC, AC, NL | Independent current delivery into nodes | [`GATE-F8B.md`](docs/gates/GATE-F8B.md) |
| **E** | VCVS | DC, AC, NL | Voltage-Controlled Voltage Source ($V_{\text{out}} = \mu \cdot \Delta V_{\text{ctrl}}$) | [`GATE-F8E.md`](docs/gates/GATE-F8E.md) |
| **G** | VCCS | DC, AC, NL | Voltage-Controlled Current Source ($I_{\text{out}} = g_m \cdot \Delta V_{\text{ctrl}}$) | [`GATE-F8E.md`](docs/gates/GATE-F8E.md) |
| **H** | CCVS | DC, AC, NL | Current-Controlled Voltage Source ($V_{\text{out}} = r_m \cdot I_{\text{ctrl}}$) | [`GATE-F8E.md`](docs/gates/GATE-F8E.md) |
| **F** | CCCS | DC, AC, NL | Current-Controlled Current Source ($I_{\text{out}} = \beta \cdot I_{\text{ctrl}}$) | [`GATE-F8E.md`](docs/gates/GATE-F8E.md) |
| **O** | Op-Amp | DC, AC, NL | Ideal operational amplifier (nullor: $V_+ = V_-$, $i_+ = i_- = 0$) | [`GATE-F8F.md`](docs/gates/GATE-F8F.md) |
| **T** | Transformer | DC, AC, NL | Ideal transformer with turns ratio $n$ ($V_1 = n V_2, I_2 = -n I_1$) | [`GATE-F8G.md`](docs/gates/GATE-F8G.md) |
| **D** | Diode | Nonlinear DC / AC | Shockley equation $I_D = I_S(e^{V_D / n V_T} - 1)$, dynamic $g_d$ | [`GATE-F8H.md`](docs/gates/GATE-F8H.md) |
| **Q** | BJT | Nonlinear DC / AC | Ebers-Moll (NPN/PNP), $3\times 3$ analytical Jacobian, dynamic $g_m, r_\pi, r_o$ | [`GATE-F8I.md`](docs/gates/GATE-F8I.md), [`GATE-F8J.md`](docs/gates/GATE-F8J.md) |

---

## Desktop Application (UX 2026)

> **A new interface is being built in Qt Quick / QML on the branch `ui/qml-base`.** Every menu route has a
> QML screen on the real engine and database. `python -m academic_core --qml` opens it; without the option you get the Qt Widgets application described
> below. Done, partial and pending, per lab (2026-12-26): [`docs/ux/ESTADO_APP_QML.md`](docs/ux/ESTADO_APP_QML.md), § 5. The full test suite and CI have not been run on that branch. How it is built and how to continue:
> [`docs/ux/COMO_SE_TRABAJA_QML.md`](docs/ux/COMO_SE_TRABAJA_QML.md) (both in Spanish).

A PySide6 desktop app over the same certified core. The redesign changed how the product is organised and
presented, not what it computes: `domain/`, `engines/` and `infrastructure/` are untouched.

| Area | Screens |
|---|---|
| **Home** | Continue where you left off, deadlines, recent work, tools with real counts |
| **Learn** | Summary · Activities · Grades · Planning · Mastery · Library · Documents · Math |
| **Practice** | Exercises · Sessions (question banks, attempts, tutor) · Plan |
| **Engineering** | Circuits · Analysis · Lab · Digital Logic · Aerospace |
| **Settings** | Appearance (system / light / dark) · Data · About · Diagnostics |

- **Keyboard:** `Ctrl+K` search and jump · `Ctrl+1…4` areas · `Ctrl+,` settings · `Alt+←/→` history · `F11` full screen.
- **Practice loop (F9 → F12):** import a D6 question bank or press *Load sample*; answers are graded by the F9 checker,
  fold into F10 mastery, feed the F11 plan, and the F12 tutor gives hints. The model is off by default; the hint is then
  static and verified. The interface never receives the correct answer, and an LLM is never the academic authority.
- **Windows:** one window per user (a second launch brings the first forward), the window yields to small screens
  (200 % on 1080p), the navigation rail folds under 1100 px, light/dark/system theme, and Windows' *reduce animations*
  setting is honoured. All motion is a single 100–180 ms transition.
- **Errors and dialogs:** every notice goes through one contextual dialog (title, context, primary and secondary action,
  Escape, initial focus); only the safe fields of a `UiError` are shown.

Design and verification live in [`docs/ux/`](docs/ux/): [audit](docs/ux/UX-AUDIT-2026.md),
[information architecture](docs/ux/INFORMATION-ARCHITECTURE-2026.md), [design system](docs/ux/DESIGN-SYSTEM-2026.md),
[final visual review](docs/ux/UX-REVIEW-2026-FINAL.md) and the
[certification gate](docs/gates/GATE-UX-2026-CERTIFICATION.md), which also lists what was **not** verified
(installer execution, physical HiDPI monitors, screen reader) and the open product decision on the interface language.

---

## Phase Ledger & Certification Status

| Phase | Subsystem | Key Deliverables & Scope | Status | Verification Gate |
|:---:|:---|:---|:---:|:---:|
| **F0** | Foundation & Audit | Architecture baseline, modular monolith, 10 ADRs. | **CERTIFIED** | [`MATRIX.md`](docs/migration/MATRIX.md) |
| **F1** | Domain & Identity | 20 domain entities, deterministic IDs, SQLite storage. | **CERTIFIED** | [`MIGRATION-REPORT-F1.md`](docs/migration/MIGRATION-REPORT-F1.md) |
| **F2** | Resource Engine | Content-Addressable Storage (CAS SHA-256), FTS5 indexing. | **CERTIFIED** | [`F2-REPORT.md`](docs/phase-reports/F2-REPORT.md) |
| **F3** | Document Engine | Canonical AST, Markdown/HTML roundtrip, native PDF renderer. | **CERTIFIED** | [`F3-REPORT.md`](docs/phase-reports/F3-REPORT.md) |
| **F4** | Academic Management | Course catalog, tree CRUD, gradebook calculations, facade. | **CERTIFIED** | [`F4-REPORT.md`](docs/phase-reports/F4-REPORT.md) |
| **F5** | Authoring Engine | Structured authoring commands, validation rules, undo/redo. | **CERTIFIED** | [`F5-REPORT.md`](docs/phase-reports/F5-REPORT.md) |
| **F6** | Engineering Foundation | SI units, dimensional quantities, equation parser, netlists. | **CERTIFIED** | [`F6-REPORT.md`](docs/phase-reports/F6-REPORT.md) |
| **F7** | Simulation Runtime | ngspice 47 integration, sandboxed subprocess execution. | **CERTIFIED** | [`F7-B8-HARDENING-REPORT.md`](docs/phase-reports/F7-B8-HARDENING-REPORT.md) |
| **F8-A** | Electronics Knowledge Core | Canonical circuit models, boundary contracts, validation. | **CERTIFIED** | [`GATE-F8A.md`](docs/gates/GATE-F8A.md) |
| **F8-B** | General Linear DC MNA | Exact rational solver (`Fraction`) for $R, V, I, E, G, H, F, O$. | **CERTIFIED** | [`GATE-F8B.md`](docs/gates/GATE-F8B.md) |
| **F8-C** | DC Thévenin & Norton | Exact 1-port equivalent reductions via test-source injection. | **CERTIFIED** | [`GATE-F8C.md`](docs/gates/GATE-F8C.md) |
| **F8-D** | AC Phasor Suite | D1–D8: Phasors, power, frequency sweeps, Bode, resonance $Q$. | **CERTIFIED** | [`GATE-F8D.md`](docs/gates/GATE-F8D.md) |
| **F8-E** | Linear Dependent Sources | VCVS, VCCS, CCVS, CCCS with cyclic dependency detection. | **CERTIFIED** | [`GATE-F8E.md`](docs/gates/GATE-F8E.md) |
| **F8-F** | Ideal Op-Amps | Nullor MNA stamping, singular circuit rank classification. | **CERTIFIED** | [`GATE-F8F.md`](docs/gates/GATE-F8F.md) |
| **F8-G** | Transformers & Two-Port | Ideal transformers and two-port parameter matrices ($Z, Y, H, ABCD$). | **CERTIFIED** | [`GATE-F8G.md`](docs/gates/GATE-F8G.md) |
| **F8-H** | Shockley Diode DC | Damped Newton-Raphson solver, Shockley companion model. | **CERTIFIED** | [`GATE-F8H.md`](docs/gates/GATE-F8H.md) |
| **F8-I** | BJT Ebers-Moll DC | NPN/PNP models, $3\times 3$ analytical Jacobian, ngspice 47 validation. | **CERTIFIED** | [`GATE-F8I.md`](docs/gates/GATE-F8I.md) |
| **F8-J** | Small-Signal Linearized AC | Taylor expansion around DC bias, dynamic $g_m, r_\pi, r_o$, AC sweeps. | **CERTIFIED** | [`GATE-F8J.md`](docs/gates/GATE-F8J.md) |
| **F9-A** | Assessment Audit | Subsystem gap analysis, architectural readiness & contracts. | **CERTIFIED** | [`GATE-F9A.md`](docs/gates/GATE-F9A.md) |
| **F9-B** | Assessment Domain Core | Pure Decimal scoring, grading policies, state machine models. | **CERTIFIED** | [`test_f9b`](tests/test_f9b_domain_assessment.py) |
| **F9-C** | Assessment Orchestration | Session service, lifecycle management, facade integration. | **CERTIFIED** | [`GATE-F9-C.md`](docs/gates/GATE-F9-C.md) |
| **F9-D** | Assessment Persistence | SQLite migration 011, restart survival, countdown recovery. | **CERTIFIED** | [`GATE-F9-D.md`](docs/gates/GATE-F9-D.md) |
| **F9** | Assessment & Evaluation Formal | Correction engine `f9-correct/1` (7 D6 types), frozen snapshots (017), per-item immutable evidence, `GradingPolicy` unchanged. | **CERTIFIED** | [`GATE-F9-CERTIFICATION.md`](docs/gates/GATE-F9-CERTIFICATION.md) |
| **F10** | Mastery & Student Model | Beta-Binomial conjugate model (`f10-beta/1`) over F9 evidence, concept/topic/subject aggregation from D7, idempotent + rebuildable (migration 018). | **CERTIFICADA** | [`GATE-F10-CERTIFICATION.md`](docs/gates/GATE-F10-CERTIFICATION.md) |
| **F11** | Adaptive Learning | Deterministic practice planner (`f11-adaptive/1`): versioned score, stable tie-break, per-concept caps, subject prerequisites, idempotent plans (migration 019). LLM=OFF complete. | **CERTIFICADA** | [`GATE-F11-CERTIFICATION.md`](docs/gates/GATE-F11-CERTIFICATION.md) |
| **F12** | Socratic AI Tutor | LLM proposes structured JSON, F9's `correct_answer` verifies every claim (no second solver), authority chain `verified/unverified/rejected`, LLM=OFF via `NullProvider`, append-only `tutor_turns` (migration 020). | **CERTIFICADA** | [`GATE-F12-CERTIFICATION.md`](docs/gates/GATE-F12-CERTIFICATION.md) |
| **F13** | OneDrive / Cloud Sync | Offline-first cloud sync on top of F13-ext (LWW, no second engine): `MemoryCloudTransport` + `OneDriveFolderTransport` (local folder, atomic tmp+replace), per-resource `sync_status`, migration 021. | **CERTIFICADA** | [`GATE-F13-CERTIFICATION.md`](docs/gates/GATE-F13-CERTIFICATION.md) |
| **F16** | Aerospace / Orbital Mechanics | Deterministic two-body mechanics (`f16-orbital/1`): circular/period/vis-viva/energy/escape/ellipse/Kepler/elements, SI Decimal, E0 trace `physics.orbital`. | **CERTIFICADA** | [`GATE-F16-CERTIFICATION.md`](docs/gates/GATE-F16-CERTIFICATION.md) |
| **F13-ext** | Two-PC Sync | Deterministic LWW sync between two personal computers + sync log (no CRDT). | **CERTIFIED** | [`GATE-F13EXT-CERTIFICATION.md`](docs/gates/GATE-F13EXT-CERTIFICATION.md) |
| **D4** | CI/Build Pipeline | GitHub Actions matrix (Windows/Ubuntu × py3.12/3.13), pinned requirements, no bypasses. | **CERTIFICADA** | [`GATE-D4-CERTIFICATION.md`](docs/gates/GATE-D4-CERTIFICATION.md) |
| **D5** | Global Test Suite | Consolidated regression suite + markers (`arch`/`repro`/`perf`), canonical `TEST-SUITE.md`. | **CERTIFICADA** | [`GATE-D5-CERTIFICATION.md`](docs/gates/GATE-D5-CERTIFICATION.md) |
| **D6** | Neutral Question Bank | Versioned neutral schema (`d6-question-bank/1`), canonical digests, strict validation, no persistence parallel. | **CERTIFICADA** | [`GATE-D6-CERTIFICATION.md`](docs/gates/GATE-D6-CERTIFICATION.md) |
| **D7** | Structured Ingestion | D6→Knowledge Core bridge: idempotent, versioned, one-transaction; concept reuse, formula persistence. | **CERTIFICADA** | [`GATE-D7-CERTIFICATION.md`](docs/gates/GATE-D7-CERTIFICATION.md) |
| **UX 2026** | Product redesign | Shell, Home, engineering and lab workspaces, Practice loop (F9–F12), contextual dialogs, motion, Windows experience. Core untouched; installer and screen-reader checks not executed. | **CERTIFICADO CON LIMITACIONES** | [`GATE-UX-2026-CERTIFICATION.md`](docs/gates/GATE-UX-2026-CERTIFICATION.md) |
| **Math Lab** | Exact math laboratory | ML-0…ML-22 done (all 23 phases of §10): algebra, linear algebra, one/several variables, multiple and vector integrals, series and numerics, ODEs and transforms (Laplace, Fourier, z), boundary problems and 1D heat, probability and statistics (distributions and tables, Bayes, random variables and vectors, confidence intervals, tests, estimators, stochastic processes, BER/ALOHA/fading/ARQ), deterministic signals and systems (pulse library, piecewise and digital convolution, base-signal periodics, energy/power/correlation, DTFT, DFT, echo and inverse), phasors and polarization (phasor-time duality, plane wave and sensors, lossy media exact-vs-approximate, SVD polarization and Jones calculus, Fresnel/Brewster/evanescent, thin-film multilayers), fields and waves (nonuniform charge, regional Gauss, grounding, substitution Maxwell, arbitrary profiles, Coulomb/Biot-Savart with limits, capacitors, Faraday/Lenz, Poynting, Friis), auxiliary physics (U(x) equilibria and oscillations, ideal gas with cycles, Kepler/orbits/visibility, Maxwell-Boltzmann/Planck/Stefan), assisted proofs (fixed point, inequalities, subspaces, invariance, induction), discrete/codes/information (logic, recurrences, complexity, real-time, classical ciphers, finite fields, linear codes, Shamir, RSA/DH, entropy, channel capacity), detection/estimation (correlation/PSD, Neyman-Pearson/ROC, Fisher/CRB, Wiener, LMS), ML (GD, regression, EM, PCA/SVD, backprop nets), RL (absorption, MDP, tabular TD, bandits, REINFORCE), finance (interest, NPV/IRR, bonds, futures, CRR, Black-Scholes, implied vol, Monte Carlo, Markowitz and its efficient frontier), exercises (equivalence-based correction, non-unique answers graded by property, graduated hints, seeded generator whose solution comes from the engine). **2026-10-10:** substitution u = g(x), symbolic Hessian without a point, bounded-tail sums for series without closed form, θ/φ/ρ in curvilinear coordinates, rational primitives with denominators irreducible over ℚ (x⁴+1, x⁶+1) through exact ℚ(√k) partial fractions, readable (non-ASCII) output, a deep oracle cross-check of numerics, vector spaces, curvilinear operators, distributions, proofs, exercises and polish, and the §9 desktop page (`ui/math_lab.py`). **2026-10-10 (second pass):** the integration time budget moved from a module global to a per-thread `ContextVar` (concurrent tabs could previously clobber each other's deadline); θ/φ/ρ aliases unified across `operadores` and `multiple`, including a third mismatch nobody had written down (the spherical radius is `r` in one module and `rho` in the other); `centro_masas` no longer drops those aliases by pre-parsing the density; the step `u(t)` is accepted in the convolved `f`, not only inside `expr`; 18 accumulated pyflakes warnings cleared; and `guias_upc/` (53 course PDFs) finally added to `.gitignore` so it cannot reach a public repository. Certified by executable checks, not promises: `pulido` audits accessibility (every graph described as text; no colour in the model), performance (real timing against a declared ceiling), determinism, **every calculator showing its steps and why that method was chosen**, **no calculator crashing on a malformed request**, and the §8.4 acceptance criteria over **all 125 operations** - see [`GATE-MATH-LAB-CERTIFICATION.md`](docs/gates/GATE-MATH-LAB-CERTIFICATION.md). Exact steps + independent verification seal (`verificado` / `solo_numerico` / `discrepa`). Only unavoidable numeric cases remain (irreducible factors of degree ≥ 5, unrecognised nonlinear first-order ODEs, non-constant segments with exponential tails, non-π/2 phases, cutoff modes, unconfined energies). | **CERTIFICADO CON LIMITACIONES** (125/125 operaciones, 0 fallos) | [`GATE-MATH-LAB-CERTIFICATION.md`](docs/gates/GATE-MATH-LAB-CERTIFICATION.md) · [`MATH_LAB.md`](docs/labs/MATH_LAB.md) |
| **Circuits Lab** | Electronic circuits laboratory | **CI-0 complete (6/6)** (foundations done; `circuits/1` format included; no calculators yet): the common calculator contract (strict unit-checked input, declared convention, result with formula/substitution/steps/**and reason**, `float` forbidden in the domain, second path and validity range, reproducible digest), the nine physical invariants of §20.2 as executable checks (KCL/KVL with relative residual, power balance, device region checked against the numbers, passivity, stability, dimensions, reciprocity, second path) where **"not checked" is a third state** rather than a pass, and an empty report fails instead of certifying, the canonical circuit bank of §20.4 solved by its own exact solver (closed form plus a hand-written Gauss, not the production MNA) and **cross-checked against the production MNA solver** — a bank that only checks itself certifies its own error, and that cross-check is what caught a wrong sign in the shared resistor of the two-mesh canonical, and the Annex A equation catalogue (81 entries: 56 self-validating with test points, 25 documented with reason and owner — π is an engine constant and K/K/W/V/s exist as units since the declared limits were closed; single-letter variables renamed where they collide with units). **CI-1 done**: classify→verify DC pipeline (`resolver_dc`) with 7 step-logged methods (series/parallel, Millman, nodal with supernodes, fundamental-cycle meshes, MNA, superposition, Thevenin/Norton), cost-based method choice with reasons, and crossed second-path seals. Research-notation inputs (`4k7`, `4,7 kΩ`, `1R2`, `2u2F`) read as written. **CI-2/CI-3/CI-8 in waves** (transients and diodes, Laplace and phasors, Bode/synthesis and a 22-case exam seed; the dynamic-drawing domain; 50 calculators with a second path) and **CI-4 olas 1–2**: the editor's domain (history, multi-selection, clipboard, DRC, component library) and the editor UI over a **shared, Qt-free canvas core** (`ui/canvas/`: viewport, spatial index, selection, orthogonal routing, IEC/ANSI styles, rule engine) that `ui/schematic.py` consumes as a client — the panel gains undo/redo, multi-selection, clipboard, live DRC and the IEC/ANSI switch. CI-R (package rename) deliberately deferred with the reason on record. | **EN CURSO** (el recuento «2 de 17 fases» estaba desactualizado: el estado vigente por fase está en [`CIRCUITS_LAB.md`](docs/labs/CIRCUITS_LAB.md), donde constan hechas o cerradas al menos CI-0, CI-1, CI-2 y CI-3; **CI-7 (gráficas e instrumentos) no está cerrada**: tras las olas 29–35 (2026-11-13) su inventario [`CIRCUITS_CI7_MATRIX.md`](docs/labs/CIRCUITS_CI7_MATRIX.md) da 38 filas hechas, 4 parciales, 10 huecos y 3 fuera de alcance, y lo que falta (disparo auto/single, carriles apilados y marcadores de evento, arrastrar polos, enlace traza↔esquema, pendiente en dB/déc, zoom sincronizado v(t)+espectro) está listado allí; la descripción de esta celda se detiene en CI-4 ola 2; CI-6, la simulación, está **cerrada con desviaciones** el 2026-12-14 sin CI de GitHub por instrucción expresa del usuario (ver [`GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`](docs/gates/GATE-CIRCUITS-LAB-CI6-CIERRE-2.md))) | [`GATE-CIRCUITS-LAB-CI0.md`](docs/gates/GATE-CIRCUITS-LAB-CI0.md) · [`GATE-CIRCUITS-LAB-CI1.md`](docs/gates/GATE-CIRCUITS-LAB-CI1.md) · [`GATE-CIRCUITS-LAB-CI4-2.md`](docs/gates/GATE-CIRCUITS-LAB-CI4-2.md) · [`CIRCUITS_LAB.md`](docs/labs/CIRCUITS_LAB.md) |

---

## Hands-On Code Recipes

### Recipe 1: BJT Operating Point & Tellegen Power Balance

```python
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity

# 1. Construct a common-emitter amplifier circuit
circuit = Circuit("common_emitter_bjt")
circuit.add(Component("Vcc", "V", parse_quantity("12 V"), pins={"+": "vcc", "-": "0"}))
circuit.add(Component("R_bias", "R", parse_quantity("220 kohm"), pins={"1": "vcc", "2": "base"}))
circuit.add(Component("R_load", "R", parse_quantity("1 kohm"), pins={"1": "vcc", "2": "collector"}))
circuit.add(Component(
    "Q1", "Q", None,
    pins={"C": "collector", "B": "base", "E": "0"},
    parameters={
        "polarity": "NPN",
        "Is": parse_quantity("1e-14 A"),
        "Bf": parse_quantity("100"),
        "Br": parse_quantity("1"),
        "Vt": parse_quantity("0.02585 V"),
    }
))

# 2. Solve nonlinear DC operating point via Damped Newton-Raphson
solution = solve_nonlinear_dc(circuit)

print(f"Convergence Status : {solution.status.value}")
print(f"Base Voltage       : {solution.node_voltages['base']:.4f} V")
print(f"Collector Voltage  : {solution.node_voltages['collector']:.4f} V")
print(f"BJT Operating Mode : {solution.bjt_operating_mode['Q1']}")

# 3. Verify fundamental physical conservation laws down to 10^-24
conservation = solution.conservation_checks
print(f"KCL & KVL Satisfied: {conservation.passed}")
print(f"Net Power Balance  : {conservation.power_residual} W")
```

---

### Recipe 2: Small-Signal AC Frequency Response (Bode Analysis)

```python
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.ac import solve_ac_mna
from academic_core.domain.circuits.units import parse_quantity
import math

# 1. Construct an RLC low-pass filter
c = Circuit("rlc_filter")
c.add(Component("Vin", "V", parse_quantity("1 V"), pins={"+": "in", "-": "0"}, parameters={"ac_mag": parse_quantity("1 V")}))
c.add(Component("L1", "L", parse_quantity("10 mH"), pins={"1": "in", "2": "out"}))
c.add(Component("C1", "C", parse_quantity("100 nF"), pins={"1": "out", "2": "0"}))
c.add(Component("Rload", "R", parse_quantity("1 kohm"), pins={"1": "out", "2": "0"}))

# 2. Sweep across frequency spectrum (100 Hz to 100 kHz)
freqs = [100, 1000, 5032, 10000, 100000] # 5032 Hz ~ resonant frequency
print("Freq (Hz) | Mag (dB)  | Phase (deg)")
print("----------|-----------|------------")

for f in freqs:
    omega = 2 * math.pi * f
    result = solve_ac_mna(c, omega=omega)
    v_out = result.node_voltages["out"]
    mag_db = 20 * math.log10(abs(v_out))
    phase_deg = math.degrees(math.atan2(v_out.imag, v_out.real))
    print(f"{f:9d} | {mag_db:9.2f} | {phase_deg:10.2f}")
```

---

### Recipe 3: Starting & Auto-Grading an Assessment Session (F9 + F10)

```python
from datetime import datetime, timezone
from decimal import Decimal
from academic_core.application.assessment import AssessmentService
from academic_core.application.correction import CorrectionService
from academic_core.domain.assessment import Assessment, AssessmentItem, GradingPolicy
from academic_core.infrastructure.academic_store import QBankRepository
from academic_core.infrastructure.assessment import AssessmentRepository
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository

# 1. Initialize durable SQLite storage
db = Database("academic.db")
acad = AcademicRepository(db)
repo = AssessmentRepository(db)
qb = QBankRepository(db)
svc = AssessmentService(repo)
corr = CorrectionService(repo, qb)

# 2. Create a graded examination (items reference D6 question ids)
asmt_id = repo.allocate_assessment_id("circuits")
asmt = Assessment(
    stable_id=asmt_id,
    subject_id="subject:circuits-101",
    title="Midterm Exam: Transistor Biasing",
    items=(
        AssessmentItem("i1", "question:circuits:q:00001", "topic:circuits:t01", Decimal("2.5")),
        AssessmentItem("i2", "question:circuits:q:00002", "topic:circuits:t01", Decimal("2.5")),
    ),
    duration_min=45,
    policy=GradingPolicy(),
    attempts_allowed=2,
)
repo.save_assessment(asmt)

# 3. Start a student session (persistent countdown timer)
sess = svc.create_session(asmt, "student_dmartinez", attempt_number=1)
now = datetime.now(timezone.utc)
svc.start_session(sess.stable_id, now)
print(f"Session Started: {sess.stable_id}, Status: {sess.status.value}")

# 4. Freeze the examined D6 questions (requires the bank ingested via D7)
corr.prepare(sess.stable_id, asmt)

# 5. Submit answers -> deterministic correction -> result + evidence (1 tx)
done = corr.submit_with_correction(sess.stable_id, asmt, {
    "i1": {"value": "4.34 mA"},
    "i2": {"selected": [2]},
}, now)
print(f"Final Score : {done.result.total_score} / {done.result.max_possible}")
print(f"Passed      : {done.result.passed}")

# 6. Fold the attempt into the F10 mastery model (idempotent)
from academic_core.application.mastery import MasteryService
from academic_core.infrastructure.academic_store import MasteryRepository, PersonalRepository
m10 = MasteryService(MasteryRepository(db), acad, PersonalRepository(db))
m10.apply_evidence(corr.build_evidence(done.stable_id, asmt))
print(f"Mastery(c1) : {m10.get_mastery('student_dmartinez', 'concept:circuits:c:00001').probability()}")
```

---

### Recipe 4: Building a Deterministic Practice Plan (F11, LLM=OFF)

```python
from academic_core.application.adaptive import AdaptiveService
from academic_core.domain.adaptive import AdaptiveConfig, AdaptiveContext
from academic_core.infrastructure.academic_store import QBankRepository

# 1. Engine over the same certified stores (no AI anywhere)
qb = QBankRepository(db)
mrepo = MasteryRepository(db)
adaptive = AdaptiveService(qb, mrepo, acad,
                            config=AdaptiveConfig())

# 2. Explicit context + versioned configuration
context = AdaptiveContext(
    subject_id="subject:circuits-101",
    exercise_count=5,
    allowed_types=("multiple_choice", "numeric"),
)

# 3. Deterministic plan: eligibility → score → rank → constraints → route
plan = adaptive.build_plan("student_dmartinez", context)
for pick in plan.selections:
    print(f"{pick.candidate.question_id}  score={pick.adaptive_score}"
          f"  codes={','.join(pick.rationale)}")

# 4. Reproducible + idempotent: same inputs → same plan_id, no duplicates
plan2 = adaptive.build_plan("student_dmartinez", context)
assert __import__("academic_core.domain.adaptive", fromlist=["x"]).plan_digest(plan) \
    == __import__("academic_core.domain.adaptive", fromlist=["x"]).plan_digest(plan2)
print(f"Plan persisted once: {len(mrepo.plans_of('student_dmartinez'))} row")
```

---

## Developer Quickstart

### 1. Environment Setup

```bash
# Clone the repository
git clone https://github.com/Damaga2005/AcademicCore.git
cd AcademicCore

# Create and activate Python virtual environment
python -m venv .venv

# On Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# On Linux / macOS:
source .venv/bin/activate

# Install core and development dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 2. Running Test Batteries

```bash
# 1. Run the entire test battery (latest measured count: docs/testing/TEST-SUITE.md, local non-CI)
pytest -q

# 2. Run Semiconductor & Nonlinear DC Suite (Shockley + Ebers-Moll: 143 tests)
pytest tests/test_f8h_nonlinear_dc.py tests/test_f8i_bjt.py tests/test_f8i_nonlinear_bjt.py -v

# 3. Run Small-Signal Linearized AC Suite (F8-J: 23 tests)
pytest tests/test_f8j_small_signal_ac.py -v

# 4. Run Assessment Domain, Orchestration & Persistence Suite (F9-B, F9-C, F9-D: 36 tests)
pytest tests/test_f9b_domain_assessment.py tests/test_f9c_assessment_orchestration.py tests/test_f9d_assessment_persistence.py -v

# 5. Run AC Phasors, Power & Resonance Suite (F8-D1 → F8-D8: 120+ tests)
pytest tests/test_f8d*.py -v

# 6. Run Question Bank / Ingestion / Correction / Mastery / Adaptive suites (D6, D7, F9, F10, F11: 89 tests)
pytest tests/test_d6_question_bank.py tests/test_d7_ingestion.py tests/test_f9_correction.py tests/test_f10_mastery.py tests/test_f11_adaptive.py -v
```

### 3. Running Static Code & Zero-Float Audits

```bash
# Run the AST Zero-Float audit tripwire
pytest tests/test_eng_security.py -k "zero_float"

# Run architectural boundary and dependency isolation checks
pytest tests/test_architecture.py
```

### 4. Launching the Application

**End users (no Python needed):** download `AcademicCore-1.0.0-Setup.exe`,
install, open from the Start Menu. Data lives in `%LOCALAPPDATA%/AcademicCore`
(database, cache, logs, settings). Uninstall from Settings → Apps.

**Developers:**

```bash
# From an installed environment (runtime deps: pip install -r requirements.txt)
python -m academic_core
# or, after `pip install .`:
academic-core

# Optional: print a wall-clock startup breakdown to stderr (no behaviour change)
$env:ACORE_STARTUP_PROFILE='1'   # PowerShell; on POSIX: export ACORE_STARTUP_PROFILE=1
python -m academic_core
```

Product experience: see [Desktop Application (UX 2026)](#desktop-application-ux-2026).
The 15 pages (the Math page is built on first open: the math engine takes seconds to load) remain a hidden page stack (`QTabWidget`) under a navigation rail, so widget
attributes and tests are stable. Ctrl+K global search, splash + one-screen first-run and
the Appearance/Data/About/Diagnostics settings are unchanged in purpose.

F15 capabilities: Dashboard (navigation + version/state), Exercise
resolution (engineering library via `ExerciseService`), Simulation
(circuit OP / sweep / transient via `SimulationService`), Virtual Lab
(F8-N sessions, experiments, stimuli, probes, instruments, measurements,
serialization `f8n-lab/1`, replay). Errors surface as UI-safe `UiError`
values (D2); license is MIT (`LICENSE`, `THIRD_PARTY_NOTICES.md`).
```

---

## Repository Directory Layout

```text
AcademicCore/
├── src/academic_core/
│   ├── domain/
│   │   ├── circuits/                # Physical and circuit domain core
│   │   │   ├── circuit.py           # Canonical circuit model, components & topology
│   │   │   ├── units.py             # SI units, dimensions & exact Quantities
│   │   │   ├── mna/                 # Linear DC, op-amps, transformers & dependent sources
│   │   │   │   ├── diode.py         # Shockley diode companion model (F8-H)
│   │   │   │   ├── bjt.py           # Ebers-Moll BJT & 3x3 analytical Jacobian (F8-I)
│   │   │   │   └── nonlinear.py     # Damped Newton-Raphson nonlinear DC solver
│   │   │   ├── ac/                  # Frequency-domain AC phasors, power & Bode sweeps
│   │   │   │   └── small_signal.py  # Linearized small-signal AC around DC bias (F8-J)
│   │   │   ├── thevenin/            # DC and AC Thévenin / Norton equivalence reductions
│   │   │   ├── symbolic/            # Certified symbolic engine (equivalence, solve, proofs)
│   │   │   └── math/                # Arbitrary-precision Gauss elimination & rank solvers
│   │   ├── assessment/              # Assessment models, sessions & Decimal grading (F9-B/C/D)
│   │   ├── question_bank.py        # D6 neutral versioned question-bank contract
│   │   ├── ingestion.py             # D7 ingestion planner (D6 → Knowledge Core)
│   │   ├── correction.py            # F9 deterministic correction engine (f9-correct/1)
│   │   ├── mastery.py               # F10 Beta-Binomial mastery model (f10-beta/1)
│   │   ├── adaptive.py              # F11 adaptive engine (f11-adaptive/1, LLM=OFF)
│   │   ├── academic.py              # Curriculum hierarchy, subjects, rubrics & gradebook
│   │   └── documents/               # Document AST, LaTeX math & authoring blocks
│   ├── application/                 # Orchestration services & unified facade
│   │   ├── facade.py                # AcademicApp entry point
│   │   ├── assessment.py            # Assessment orchestration service (F9-C)
│   │   ├── correction.py            # F9 attempts, atomic submit & evidence
│   │   ├── mastery.py               # F10 mastery apply/rebuild/aggregate
│   │   ├── adaptive.py              # F11 adaptive engine (LLM=OFF)
│   │   ├── bank_ingest.py           # D7 ingestion service (plan/dry-run/apply)
│   │   ├── authoring.py             # Reversible editing commands & undo/redo
│   │   └── circuits.py              # Circuit simulation orchestration
│   └── infrastructure/              # Storage, external oracles & file systems
│       ├── database.py              # SQLite connection, pragmas & schema management
│       ├── assessment.py            # AssessmentRepository with recovery logic (F9-D)
│       ├── academic_store.py        # F4.1/D7/F10/F11 repositories (QBank, Mastery, …)
│       ├── migrations/              # Forward-only SQL migrations (001 through 031)
│       ├── cas.py                   # Content-Addressable Storage (SHA-256)
│       └── ngspice.py               # Sandboxed ngspice 47 runner & oracle
├── tests/                           # Complete test battery (latest measured count: docs/testing/TEST-SUITE.md)
├── docs/
│   ├── gates/                       # Production gate certification reports (GATE-*)
│   ├── roadmap/                     # Comprehensive architecture roadmap (ROADMAP.md)
│   ├── architecture/                # Subsystem contracts (D6/D7/F9/F10, ERROR-CODES, …)
│   └── adr/                         # Architectural Decision Records (ADR-0001 to ADR-0020)
├── pyproject.toml                   # Project configuration & build metadata
├── CHANGELOG.md                     # Semantic versioning history & phase release notes
└── README.md                        # Project documentation
```

---

## The AcademicCore Manifesto

```text
1. BUILD SMALL, VERIFY COMPLETELY
2. KEEP THE SYSTEM DETERMINISTIC
3. ELIMINATE ARITHMETIC DRIFT (ZERO-FLOAT PHYSICAL CORE)
4. TELLEGEN, KCL, AND KVL ARE INVIOLABLE
5. USE AI FOR PEDAGOGY, NEVER AS PHYSICAL AUTHORITY
6. PROVABLE PROVENANCE AND EXACT REPRODUCIBILITY ALWAYS
```

---

## License

AcademicCore is open-source software licensed under the [MIT License](LICENSE).
