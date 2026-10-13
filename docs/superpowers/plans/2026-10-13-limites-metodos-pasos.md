# Resolución Completa de Límites Paso a Paso Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a comprehensive, mathematically rigorous step-by-step limits solver in MathLab covering all canonical methods (0 × acotado, L'Hôpital, infinitésimos equivalentes, desarrollos de Taylor/Maclaurin, factorización, conjugados, número e, indeterminaciones algebraicas), saving the full procedural steps for display and establishing an extensible foundation for multivariable ($n$-variable) limits.

**Architecture:** 
1. Build `limites_metodos.py` containing a robust analytical step engine: structured data models (`PasoResolucion`, `ProcedimientoLimite`, `MetodoResolucion`), an indetermination classifier, and dedicated pedagogical solvers for each classical calculus technique.
2. Integrate with `limite.py` and MathLab's `Trace` so that `Limite` carries the procedure in `procedimiento: tuple[str, ...]` and all steps are recorded as versioned `Trace` items (`regla`, `metodo`, `hipotesis`, `cambio`).
3. Expose an extensible multivariable context (`ContextoLimite`) supporting single-variable limits as well as directional/path limits ($n$ variables).

**Tech Stack:** Python 3.11+, SymPy (oracle/verification in tests), pytest, MathLab `mvexpr`, `derive_mv`, `trace`.

**Spec:** Documented in this plan and aligned with MathLab ML-0/ML-2 contracts.

## Global Constraints
- Pure Python and internal exact engines (`mvexpr`, `derive_mv`), no external runtime dependencies for calculation (SymPy only as test oracle).
- Full compatibility with existing `Limite` and `Trace` contracts.
- Every method must justify its choice ("por qué este método") adhering to MathLab §5.5b.
- Zero placeholder code; exhaustive implementations with complete step formatting.

---

### Task 1: Data Model for Step-by-Step Resolution (`limites_metodos.py`)

**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Test: `tests/test_mathlab_limites_pasos.py`

**Interfaces:**
- Produces:
  - `PasoResolucion(titulo: str, antes: str, despues: str, justificacion: str, regla: str = "")`
  - `ProcedimientoLimite(metodo: str, indeterminacion: str, pasos: tuple[PasoResolucion, ...], valor: str, expr: mx.Expr | None)`
  - `ContextoLimite(vars: tuple[str, ...], punto: dict[str, str], lado: str = "", camino: str = "")`
  - Métodos `.texto()`, `.como_lineas()`, y `.a_trace(trace: Trace)`

- [ ] **Step 1: Write failing test for data models and formatting**
  Verify dataclass initialization, line formatting, and conversion to `Trace`.
- [ ] **Step 2: Implement dataclasses and helper formatting methods in `limites_metodos.py`**
- [ ] **Step 3: Run pytest and verify green**

---

### Task 2: Indetermination Classifier and Reduction Rules

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Test: `tests/test_mathlab_limites_pasos.py`

**Interfaces:**
- Produces:
  - `clasificar_indeterminacion(expr: mx.Expr, var: str, punto: str, lado: int) -> tuple[str, str]` (clasifica "0/0", "∞/∞", "∞ - ∞", "0·∞", "1^∞", "0^0", "∞^0", "0_acotada", "determinada")
  - `reducir_indeterminacion(expr: mx.Expr, var: str, punto: str, tipo: str) -> tuple[mx.Expr, list[PasoResolucion]]` (convierte $0\cdot\infty \to 0/(1/\infty)$, $1^\infty \to e^{g(f-1)}$, etc.)

- [ ] **Step 1: Write test for classification of all 7 indetermination types + 0 x acotada**
- [ ] **Step 2: Implement robust classification using `mvexpr` limit tendencies**
- [ ] **Step 3: Implement reduction transforms with detailed step annotations**
- [ ] **Step 4: Run pytest and verify green**

---

### Task 3: Solvers: 0 × Acotado (Sandwich), Factorización y Conjugados

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Test: `tests/test_mathlab_limites_pasos.py`

**Interfaces:**
- Produces:
  - `resolver_cero_por_acotada(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`
  - `resolver_factorizacion(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`
  - `resolver_conjugado(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`
  - `resolver_grados_infinito(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`

- [ ] **Step 1: Write tests for 0 x acotada (`x*sin(1/x)`, `(cos x)/x`), factorizacion (`(x^3-8)/(x-2)`), conjugado (`sqrt(x+1)-1)/x`, `sqrt(x^2+1)-x`), y grados (`(3x^2+1)/(2x^2-5)` en oo)**
- [ ] **Step 2: Implement `resolver_cero_por_acotada` con identificación de funciones acotadas y desigualdades del emparedado**
- [ ] **Step 3: Implement `resolver_factorizacion` cancelando $(x - a)$ en polinomios**
- [ ] **Step 4: Implement `resolver_conjugado` para raíces cuadradas y cúbicas**
- [ ] **Step 5: Implement `resolver_grados_infinito` comparando grados y coeficientes líderes**
- [ ] **Step 6: Run pytest and verify green**

---

### Task 4: Solvers: Infinitésimos Equivalentes y Regla del Número $e$

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Test: `tests/test_mathlab_limites_pasos.py`

**Interfaces:**
- Produces:
  - `resolver_infinitesimos(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`
  - `resolver_numero_e(expr: mx.Expr, var: str, punto: str, lado: int) -> ProcedimientoLimite | None`

- [ ] **Step 1: Write tests for infinitésimos (`sin(x)/x`, `(1-cos(x))/x^2`, `(exp(x)-1)/x`, `ln(1+3x)/x`, `tan(2x)/sin(5x)`) y número e (`(1+1/x)^x`, `(1+2/x)^(3x)`, `(cos x)^(1/x^2)`)**
- [ ] **Step 2: Implement tabla canónica de infinitésimos cuando $u(x) \to 0$ y reemplazo estricto en factores multiplicativos/divisores**
- [ ] **Step 3: Implement resolución de $1^\infty$ mediante $e^{\lim g(f-1)}$ con pasos completos**
- [ ] **Step 4: Run pytest and verify green**

---

### Task 5: Solvers: Regla de L'Hôpital y Desarrollos de Taylor

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Test: `tests/test_mathlab_limites_pasos.py`

**Interfaces:**
- Produces:
  - `resolver_lhopital(expr: mx.Expr, var: str, punto: str, lado: int, max_iter: int = 3) -> ProcedimientoLimite | None`
  - `resolver_taylor(expr: mx.Expr, var: str, punto: str, lado: int, orden_max: int = 6) -> ProcedimientoLimite | None`

- [ ] **Step 1: Write tests for L'Hôpital (derivadas sucesivas paso a paso, ej. `(exp(x)-1-x)/x^2`, `(x-sin x)/x^3`) y Taylor para cancelaciones (`(tan x - sin x)/x^3`, `(asin x - x)/x^3`)**
- [ ] **Step 2: Implement `resolver_lhopital` usando `derive_mv.differentiate`, comprobando hipótesis y formateando cada derivada**
- [ ] **Step 3: Implement `resolver_taylor` con desarrollo de órdenes $o(x^n)$, sustitución y simplificación de términos cancelados**
- [ ] **Step 4: Run pytest and verify green**

---

### Task 6: Master Solver, Multivariable Foundation & Integration with `limite.py`

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/limites_metodos.py`
- Modify: `src/academic_core/domain/engineering/mathlab/limite.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_limites_pasos.py`
- Test: `tests/test_mathlab_limite.py`

**Interfaces:**
- `resolver_limite_completo(expr: mx.Expr, var: str, punto: str, lado: str = "", contexto: ContextoLimite | None = None) -> ProcedimientoLimite`
- `Limite` en `limite.py` actualizado con campos `procedimiento: tuple[str, ...] = ()` y `metodo: str = ""`
- `limite(...)` registra en `trace` la resolución pedagógica completa y puebla `Limite.procedimiento`
- Base multivariable: `ContextoLimite` y función `resolver_limite_camino(expr, vars, punto, camino)` para alimentar a `varias.py`

- [ ] **Step 1: Connect master resolver in `limites_metodos.py` to prioritize methods (0 x acotada -> infinitésimos -> L'Hôpital / Taylor / Factorización / Conjugado -> ordenes)**
- [ ] **Step 2: Update `Limite` dataclass in `limite.py` and enrich `_limite(...)` to populate `procedimiento` and record rich `Trace` steps**
- [ ] **Step 3: Expose multivariable path foundation (`resolver_limite_camino`)**
- [ ] **Step 4: Run full existing test suite (`tests/test_mathlab_limite.py`, `tests/test_mathlab_tres_fronteras.py`) to ensure zero regressions**
- [ ] **Step 5: Run all new tests in `tests/test_mathlab_limites_pasos.py` against SymPy oracle**
