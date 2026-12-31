# AcademicCore

<div align="center">

[![CI](https://github.com/Damaga2005/AcademicCore/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Damaga2005/AcademicCore/actions/workflows/ci.yml)
[![Python 3.11–3.14](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776AB.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Engine Index](https://img.shields.io/badge/engine-1%2C355%20modules%20%7C%2012%2C518%20entries-0052CC.svg?style=flat-square)](src/academic_core/resources/engine_index.json)
[![Test Suite](https://img.shields.io/badge/tests-2%2C068%20files%20%7C%20CI%2030%2F30%20green-2ea44f.svg?style=flat-square&logo=pytest&logoColor=white)](docs/testing/CI.md)
[![Exact Core](https://img.shields.io/badge/arithmetic-Fraction%20%2B%20Decimal%20core-8A2BE2.svg?style=flat-square)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-informational.svg?style=flat-square)](LICENSE)

**Deterministic engineering & science simulation platform, 6 university laboratories, multi-part exam solver, and native Qt/QML desktop workspace.**  
*Exact circuit physics, digital logic synthesis, signals & communications, symbolic mathematics, physics, aerospace mechanics, and academic assessment — zero LLM authority over calculations.*

---

[The 6 Laboratories](#the-6-engineering--science-laboratories) •
[Multi-Part Exam Solver](#unified-multi-part-exam-solver--cpu-vision) •
[Desktop App (QML)](#native-desktop-application-qt--qml) •
[Academic & Assessment Core](#academic-curriculum-assessment--mastery-core) •
[Architecture](#architecture) •
[Code Examples](#hands-on-code-examples) •
[Verification & Limits](#verification-ci--known-limits) •
[Quickstart](#quickstart)

---

</div>

> [!IMPORTANT]
> **Deterministic Sovereignty & Fail-Closed Design**:
> Every numerical, symbolic, logical, and physical result in AcademicCore is computed by deterministic domain engines with independent second-path checks (`verificado` / `solo_numerico` / `discrepa`). Optional local AI (Ollama on `127.0.0.1`) is strictly an assistive reader/explainer — never the mathematical authority. When data are missing, singular, or outside an engine's proven domain, the engine **fails closed** instead of guessing.

---

## At a Glance (Measured from Repository)

| Dimension | Measured Value | Canonical Reference |
|---|---|---|
| **Domain & service engine modules** | **1,355 modules** (`7,860` functions, `1,972` objects, `1,597` actions, `1,089` properties = **12,518 callable entries**) | [`engine_index.json`](src/academic_core/resources/engine_index.json) |
| **Engineering & science laboratories** | **6 integrated labs**: Circuits, Digital Logic, Signals & Systems, MathLab, Physics, Aerospace | [`docs/labs/`](docs/labs/) |
| **Unified exam solver** | **> 320 bidirectional laws**, N-part chaining (ES / CA / EN), CPU schematic/table OCR, LaTeX/PDF/Word export | [`exam_solver.py`](src/academic_core/application/exam_solver.py) |
| **Desktop interface (Qt 6 / QML)** | **305 QML files**, **117 Python QML bridges**, **419 application modules**, **42 SQLite migrations** | [`ESTADO_APP_QML.md`](docs/ux/ESTADO_APP_QML.md) |
| **Automated test suite** | **2,068 `tests/test_*.py` files** (including 90 QML UI suites and official-exam Rule-11 validations) | [`docs/testing/TEST-SUITE.md`](docs/testing/TEST-SUITE.md) |
| **Latest verified GitHub Actions CI** | **30 / 30 checks green** (run [`53019551916`](https://github.com/Damaga2005/AcademicCore/actions/runs/53019551916) on `17aae41a`, merged in `cc15be9f`: 24 `test` shards + 4 `slow` shards + `package` + Windows `release`) | [`docs/testing/CI.md`](docs/testing/CI.md) |

---

## The 6 Engineering & Science Laboratories

Each laboratory has its own deterministic domain engine, step-by-step pedagogical traces, independent verification oracles, dedicated QML screens, and access to every public engine entry point through **«Más cálculos»** (`engine_index.json`).

### 1. Circuits & Electronics Lab (`CircuitsLab`)
Exact Modified Nodal Analysis (MNA) and electronics simulation built on `fractions.Fraction` and high-precision `Decimal` (50–80 digits), cross-checked against KCL/KVL/Tellegen invariants and `ngspice 47` (external oracle):
- **Linear DC & Systematic Analysis**: Exact rational MNA, nodal/supernode, mesh/supermesh, Millman, superposition, source transformations, reciprocity, and Thévenin/Norton equivalents (including dependent sources $E, F, G, H$ and ideal op-amps).
- **AC Steady-State & Frequency Domain**: Complex phasors ($e^{+j\omega t}$), complex power $S = P + jQ$, power-factor correction, resonance, two-port networks ($Z, Y, H, G, ABCD, S$), Bode plots, and active/passive filter synthesis (Sallen-Key, MFB, Tow-Thomas, KHN, Fliege, GIC).
- **Transients & Laplace**: Symbolic $H(s)$ (Bareiss / DP), partial fractions, RC/RL/RLC 1st & 2nd order, switching events, piecewise-linear waves, periodic steady state (shooting), and fast float solver (`mna.rapido`) with cancel/resume (`sim_control.py`).
- **Semiconductors, Analog, RF & Power**: Shockley diodes, Ebers-Moll & Gummel-Poon BJTs, MOSFET Level-1 / EKV & JFET piecewise-region solvers, small-signal linearization ($g_m, r_\pi, r_o$), noise/bandgap/PLL/ADC-DAC, Smith chart & RF matching, DC-DC converters, 3-phase rectifiers, SPWM, and REBT cable voltage drop (`calc_caida_cable`).
- **Interactive UI**: Schematic editor (`BenchCanvas.qml` / `SchematicView`), step-by-step circuit mode transformations (DC / AC / small-signal / Laplace), virtual lab with probes, and 200+ calculators.

### 2. Digital Logic & Computer Architecture Lab (`DigitalLogicLab`)
Full digital design stack from gate-level Boolean algebra to RTL, CMOS physics, timing, and educational CPU execution — with **3,315 cataloged ES/EN templates** (DL1–DL23):
- **Combinational & Boolean Core**: Truth tables, canonical SOP/POS, Karnaugh maps, Quine-McCluskey + Petrick exact minimization, BDDs, multilevel factoring, and static/dynamic hazard analysis (Eichelberger ternary simulation & inertial/transport delay bounds).
- **Sequential & FSM Engine**: Latches and flip-flops (SR, D, JK, T), Mealy/Moore state minimization, synchronous/asynchronous counters, ASM charts, race & oscillation detection, and formal verification hooks (Espresso / Yosys / ABC / Coq certificates where installed).
- **Timing, CMOS & Hardware**: Static timing analysis (setup/hold/skew/recovery/removal), metastability & MTBF synchronizers, exact-`Decimal` CMOS logic families (VTC, noise margins, dynamic/static power, pull-up sizing, pass-transistor loops), MSI synthesis (MUX/DEC/ROM/PLA/k-LUT), DRAM refresh, SRAM/memory expansion, and Altera DE2 board exercises.
- **Systems, DSP-HW & Coding**: Educational CPU assembler/simulator verified against an independent ISA interpreter, cache/AMAT & virtual memory (TLB / x86-64 / Sv32 / Sv39), pipelines, clock gating, scan/BIST LFSR+MISR, CORDIC, SAR ADC, UART/SPI/I2C, Hamming(7,4), SECDED(8,4), and CRC LFSR.
- **Visual & OCR Tools**: Gate/schematic editor, waveform timing viewer, VCD export, and truth-table / schematic image readers.

### 3. Signals, Systems & Communications Lab (`SignalsLab`)
Certified discrete/continuous signal processing and communications engine guarded by `tools/signals_cert_gate.py` (SG-25) and UI data-flow audits:
- **Transforms & Spectral Analysis**: Continuous/discrete Fourier series & transforms, FFT/DFT with windowing, STFT spectrograms, Laplace & Z-transform (poles, zeros, ROC, interactive Z-plane pole-zero sculpting), and multi-level DWT wavelets.
- **LTI Systems & Filter Design**: Convolution, correlation (DFT-flip matched filtering, delay estimation), impulse/step responses, group delay, FIR/IIR design (Butterworth, Chebyshev, elliptic, Parks-McClellan), biquad cascades, and C (CMSIS-DSP / standard) / Python / MATLAB code export.
- **Sampling, Modulation & Digital Comms**: Nyquist/aliasing/ZOH reconstruction, AM/FM/PM/SSB, FDM multiplexing, BPSK/QPSK/$M$-QAM/256-QAM/16-APSK constellations, Gray coding, exact decision boundaries, EVM, BER curves, OFDM waveforms, and DAS microphone array beamforming.
- **Audio & Visualization**: Interactive plots, real-time spectrograms, audio playback/WAV analysis, and SVG vector export.

### 4. Exact Mathematics Lab (`MathLab`)
Pure exact symbolic engine (`131+` registered operations, zero `eval`, independent second-path verification seals) plus advanced exam-chaining solvers:
- **Calculus & Analysis**: Symbolic differentiation, gradients, Jacobians, limits, Taylor/Laurent series, rational primitives over $\mathbb{Q}(\sqrt{k})$, integration by parts / Euler substitutions, improper integrals, supremum/infimum with exact `Fraction` enclosures, and bounded tail summation for non-closed-form series.
- **Differential Equations & Integral Transforms**: Higher-order ODEs, symbolic Laplace / inverse Laplace / Fourier transforms, and vector calculus (divergence, curl, parameterized & implicit line/surface integrals, Gauss divergence theorem).
- **Linear Algebra, Discrete Math & Probability**: Matrix operations, exact Gaussian elimination, eigenvalues/diagonalization, finite groups ($\mathbb{Z}_n, \mathbb{Z}_n^*, S_n, D_n, A_n$, subgroups/quotients), bounded proof-certificate checker, and probability distributions / concentration inequalities (weak law of large numbers).
- **Step-by-Step LaTeX**: Offline KaTeX step rendering and live linked 2D/3D plots.

### 5. Physics Lab (`PhysicsLab`)
Structured multi-domain physics engine with strict no-silent-defaults contracts (verified by AST ablation gates across 7 domains) and multi-path verification:
- **Mechanics & Fluids**: 1D/2D/3D kinematics (projectile motion, friction, collisions), rigid-body rotational dynamics, gravitation, oscillations, and open control-volume balances.
- **Electromagnetism & Waves**: Electrostatics, magnetostatics, Maxwell boundary conditions, plane electromagnetic waves in media ($\lambda, k, \eta, \langle S \rangle, \theta_B, \theta_c$), transmission/reflection, and waveguides.
- **Optics, Thermodynamics & Modern Physics**: 3D/aspheric/conic optical ray tracing, tolerance budgets, thermodynamic cycles, heat transfer (1D/2D explicit simulation), quantum wells / $N$-level systems, nuclear/molecular spectroscopy, and experimental regression / GUM uncertainty.

### 6. Aerospace & Orbital Mechanics Lab (`AerospaceLab`)
High-precision astrodynamics, spaceflight, and satellite communications engine with traceable spec & provenance registries (`AEROSPACE_SPEC_MATRIX.json`, `AEROSPACE_PROVENANCE_REGISTRY.json`):
- **Orbital Mechanics & Trajectories**: Keplerian elements, state-vector conversions, Hohmann & bi-elliptic transfers, plane-change maneuvers, CR3BP halo orbits (Richardson initial guess), Lambert problem, perturbations, and calendar/ephemeris dates.
- **Mission Analysis & Satellite Links**: Ground-track & pass visibility, elevation/slant range, RF link budgets (EIRP, FSPL, $G/T$, $C/N_0$, atmospheric/rain attenuation per ITU models), thermal & solar-panel power budgets, AP-8/AE-8 trapped radiation belts, and GNSS/INS strapdown navigation.
- **3D Visualization**: GPU-accelerated `QtQuick3D` Earth & orbit viewer (`AcScene3D.qml`) with packaged Earth landmask.

---

## Unified Multi-Part Exam Solver & CPU Vision

Available programmatically via `solve_exam(text, domain="auto")` and visually in **«Resolver examen completo»** (`ExamSolver.qml`):

- **N-Part Statement Parser** (`statement_parts.py`): Splits multi-part exams (`a)..z)`, `1)..99)`, Roman numerals `i)..xii)`, `Apartado/Apartat`) in **Spanish, Catalan, and English**, carrying solved quantities forward across parts and respecting local *override* hypotheses.
- **Bidirectional Deductive Chain** (`deductive_chain.py`): Over **320 bidirectional physical & engineering laws** spanning all 6 labs (up to 32 inference rounds with minimal proof-tree pruning, bounded numerical inversion, and fail-closed residual verification), backed by a symbolic subsystem solver (`exam_symbolic_chain.py`) for simultaneous $2\times 2 \dots 4\times 4$ equations.
- **CPU-First Vision & OCR Pipeline** (`exam_pdf_vision.py`, `schematic_graph_reader.py`):
  - Multi-tier CPU OCR (`tessdata_fast` `spa`/`cat`/`eng`) + raster/vector figure cropping for scanned exam PDFs and photos.
  - OpenCV schematic graph reader (wire/node tracing separating non-connected crossings, 15 IEEE/IEC symbol templates, Chamfer matching, lighting flattening, Hough deskew $\pm 45^\circ$, 3D perspective rectification, and optional ONNX YOLOv8 weights) + interactive netlist/table editor in QML.
- **Multi-Format Export** (`exam_export.py`): Offline export of complete step-by-step solutions to **LaTeX (`.tex`), A4 PDF, Word (`.docx`), HTML, Markdown, JSON, CSV, Python, and Marp slides**, plus one-click archiving into the subject Library or Project workspace and interactive unit-aware self-checking (`checkUserAnswer`).

---

## Native Desktop Application (Qt / QML)

- **Default Entry Point**: `python -m academic_core` launches the native Qt 6 / QML desktop workspace (`ShellView(QQuickView)` with Direct3D 11 / OpenGL hardware acceleration, minimal HiDPI splash, collapsible sidebar, `Ctrl+K` global command palette, and Light / Dark / High-Contrast / Color-Blind themes). Legacy Qt Widgets shell remains available via `--widgets`.
- **Interactive Visualizations**: Real-time plots with cursors/zoom (`AcPlot.qml`), digital timing diagrams (`AcTiming.qml`), spectrograms (`AcSpectrogram.qml`), schematic editor (`BenchCanvas.qml`), and GPU 3D scenes (`AcScene3D.qml`).
- **Windows Standalone Installer**: Built and smoke-tested automatically in CI (`release` job: PyInstaller + Inno Setup → `AcademicCore-1.0.0-Setup.exe`).

---

## Academic Curriculum, Assessment & Mastery Core

Beyond the 6 labs, AcademicCore provides a complete local-first university study and assessment platform backed by SQLite 3 + FTS5 + SHA-256 Content-Addressable Storage (42 forward-only migrations):

- **Curriculum Hierarchy**: `University → Degree → Academic Year → Term → Subject → Topic → Section` with prerequisite DAG validation, calendar/deadlines, projects, error notebook, and exact `Decimal` gradebook formulas (`evaluate_grade_formula`).
- **Authoring & Document Engine**: Canonical Document AST with native MathML/OMML Word equations (`math_tex.py`, `math_mathml.py`, `math_omml.py`, `omml.py`), bidirectional Markdown/HTML/DOCX/PDF export, and transactional undo/redo.
- **Neutral Question Bank, Correction, Mastery & Adaptive Practice (D6 / D7 / F9 / F10 / F11)**:
  - Versioned `d6-question-bank/1` schema (7 question types, canonical SHA-256 digests).
  - Deterministic `f9-correct/1` grading engine with frozen attempt snapshots and crash-resilient exam timers.
  - Exact-`Decimal` Beta-Binomial mastery model (`f10-beta/1`) and deterministic `LLM=OFF` adaptive study planner (`f11-adaptive/1`).

---

## Architecture

```mermaid
graph TD
    subgraph Desktop & CLI Layer
        QML["Qt 6 / QML App (305 QML files, 117 bridges)"]
        WIDGETS["Legacy Qt Widgets Fallback (--widgets)"]
        EXAM_UI["ExamSolver.qml + Guided Netlist Editor"]
    end

    subgraph Application Services (419 modules)
        APP["AcademicApp Facade"]
        EXAM["Unified Exam Solver (320+ laws, N-part, CPU OCR)"]
        ACAD["Academic / Library / Projects / Calendar / Mastery"]
        EXPORT["Exporters (LaTeX, PDF, DOCX, HTML, VCD, Code)"]
    end

    subgraph 6 Deterministic Domain Engines (1,355 indexed modules)
        CIRC["CircuitsLab (Exact MNA, AC, NL, RF, Power)"]
        DIG["DigitalLogicLab (Boolean, FSM, CMOS, Timing, CPU)"]
        SIG["SignalsLab (FFT, LTI, Filters, Comms, OFDM)"]
        MATH["MathLab (Exact CAS, ODEs, Vector Calc, Groups)"]
        PHYS["PhysicsLab (Mechanics, EM, Optics, Thermo, Quantum)"]
        AERO["AerospaceLab (Orbits, Transfers, RF Link, RadBelt)"]
    end

    subgraph Infrastructure & Oracles
        DB[("SQLite 3 + FTS5 + CAS SHA-256")]
        CV["OpenCV + Tesseract CPU Vision (+ optional ONNX / Ollama)"]
        EXT["External Oracles (ngspice, Espresso, Yosys, ABC, Coq)"]
    end

    QML & WIDGETS & EXAM_UI --> APP & EXAM
    APP --> ACAD & EXPORT
    EXAM --> CIRC & DIG & SIG & MATH & PHYS & AERO
    ACAD --> DB
    EXAM --> CV
    CIRC & DIG -. optional / external .- EXT
```

---

## Hands-On Code Examples

### 1. Solve a Multi-Part Exam Across Labs

```python
from academic_core.application.exam_solver import solve_exam

sol = solve_exam(
    "Un divisor de tensión con Vin = 12 V, R1 = 2 kohm y R2 = 4 kohm.\n"
    "a) Calcula Vth y Rth.\n"
    "b) Calcula la potencia máxima transferible a una carga adaptada.",
    domain="circuits",
)
for part in sol.parts:
    print(part.label, "->", [(q.name, q.value, q.unit) for q in part.answers])
```

### 2. Exact Rational MNA Circuit Solver (`Fraction`, Zero Float)

```python
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.units import parse_quantity as q

c = Circuit("divider")
c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))

res = solve_linear_dc(c)
print("V(n2) =", res.node_voltages["n2"])  # Exact Fraction(8, 1) V
```

### 3. Signals & Systems Spectrum + Digital Logic CMOS

```python
from decimal import Decimal
from academic_core.domain.digital.cmos import FAMILIAS, margenes_ruido
from academic_core.domain.signals.harmonic_selection import modulated_rect_harmonic_selector

nm = margenes_ruido(FAMILIAS["CMOS_5V"])
print(f"CMOS 5V margins: NM_H={nm.nm_h} V, NM_L={nm.nm_l} V")

sel = modulated_rect_harmonic_selector([10.0, 30.0, 50.0], keep_hz=10.0)
print(f"Filter Tr={sel.Tr_s} s, fh={sel.fh_hz} Hz")
```

---

## Verification, CI & Known Limits

AcademicCore follows strict **evidence-before-claims** rules ([`AGENTS.md`](AGENTS.md)):

- **Verified GitHub Actions CI**: Run [`53019551916`](https://github.com/Damaga2005/AcademicCore/actions/runs/53019551916) (commit `17aae41a`, merged into `main` in `cc15be9f`) passed **30 / 30 checks** across `ubuntu-24.04` and `windows-2025` × Python `3.12` and `3.13`:
  - **24 / 24** sharded `test` jobs (`pytest -m "not external and not slow and not perf"` × 6 shards + serial `perf` on Linux Python 3.13 + `tools/signals_cert_gate.py`).
  - **4 / 4** LPT-balanced `slow` jobs (`pytest -m "slow and not external"`).
  - **`package`** (`sdist` + `wheel`) and **`release`** (Windows PyInstaller + Inno Setup + offscreen smoke test).
- **Official-Exam Validation (Rule 11)**: Named exercises from official university exams (ETSETB-UPC, MIT OCW, EHU, GATE, ITU, NPTEL, etc.) are executed directly through the public engine entry points and tracked in lab validation catalogues (`docs/labs/*_VALIDACION_OFICIAL*.md`). Passing named exercises validates those exercises, not universal correctness over every unseen free-form statement.
- **Explicit Known Limits (Not Hidden)**:
  - `external` tests (requiring live `ngspice`, `Stirling`, `Java`, `pandoc`, `Yosys`/`ABC`/`Espresso`) are excluded from the CI gate by policy ([`docs/testing/STRATEGY.md`](docs/testing/STRATEGY.md)).
  - Two pre-existing nonlinear `perf` targets in `tests/test_circuits_ci6_perf.py` (`test_transitorio_10000_pasos_50_nodos_no_lineal`: ~5.4 s > 2.0 s; `test_ac_200_puntos_100_nodos_no_lineal`: ~0.35 s > 0.30 s on CI VMs) are marked `xfail(strict=False)` with their original thresholds untouched pending vectorization of `rapido_no_lineal.py`.
  - Free-hand handwritten schematics with severe 3D foreshortening or text fully intersecting symbol bodies still require either optional ONNX YOLOv8 weights (`%LOCALAPPDATA%\AcademicCore\models\schematic_symbols.onnx`) or a quick edit in the guided netlist editor; open-ended proofs outside the cataloged theorems/SymPy identities fail closed.

---

## Quickstart

### End Users (Windows)
Download `AcademicCore-1.0.0-Setup.exe` (or build via the `release` CI artifact), install, and launch from the Start Menu. User data is stored in `%LOCALAPPDATA%\AcademicCore`.

### Developers

```powershell
git clone https://github.com/Damaga2005/AcademicCore.git
cd AcademicCore
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-lock.txt
pip install -e . --no-deps

# Launch the native QML desktop app (or add --widgets for the legacy Qt Widgets UI)
python -m academic_core
```

### Running Targeted Checks

```powershell
$env:PYTHONPATH='src'; $env:QT_QPA_PLATFORM='offscreen'
python -m compileall -q src
python -m pytest tests/test_architecture.py -q
python -m pytest tests/test_exam_solver_all_labs.py -q
python tools/signals_cert_gate.py
```

---

## License

AcademicCore is open-source software licensed under the [MIT License](LICENSE). Third-party attributions are listed in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
