# Motor Avanzado de Matrices y Teoremas en $\mathbb{R}^n$ Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar en MathLab un motor completo, pedagógico y robusto para operaciones matriciales avanzadas en dimensión arbitraria, teoremas estructurales de álgebra lineal (Rouché-Capelli paramétrico, Cayley-Hamilton, Diagonalización & Espectral, Rango-Nulidad, Gershgorin) y teoremas de cálculo en $\mathbb{R}^n$ (Schwarz, Función Implícita, Función Inversa, Cauchy, Weierstrass, TVM en $\mathbb{R}^n$), con demostración paso a paso, 0 excepciones no controladas y registro en el contrato de MathLab.

**Architecture:** Módulos desacoplados en `src/academic_core/domain/engineering/mathlab/`:
1. `matrices_avanzadas.py`: aritmética matricial arbitraria, potencias, adjuntos, Cramer, Gram-Schmidt y QR sobre cuerpos exactos y reales.
2. `teoremas_lineales.py`: teoremas de álgebra lineal con discusión paramétrica, polinomio característico (Faddeev-LeVerrier), autovalores/autovectores y descomposición espectral.
3. `teoremas_calculo.py`: teoremas clásicos y multivariables en $\mathbb{R}^n$ usando `derive_mv` y `mvexpr`.
4. `calculators.py`: integración y despacho con sello de verificación §5.3.

**Tech Stack:** Python 3.10+, `Fraction`, motor de expresiones `mvexpr`, diferenciador multivariable `derive_mv`, álgebra lineal base `lineal.py`, sistema de trazas `trace.py` y contrato `contract.py`. SymPy utilizado únicamente como oráculo de testing en `tests/`.

**Spec:** `docs/superpowers/specs/2026-10-13-matrices-y-teoremas-design.md`

## Global Constraints

- 0 excepciones no controladas: validación previa exhaustiva, casos singulares/degenerados devuelven resultado tipado con certificación explicada.
- Dimensión general $n$ / $m \times n$: todas las operaciones deben funcionar para matrices y vectores de dimensión arbitraria.
- Pure Python & MathLab internal engines: sin dependencias externas en tiempo de ejecución (SymPy solo en tests).
- Doble vía de verificación obligatoria con sello `V.Seal` (§5.3).
- Registro paso a paso estructurado con justificaciones pedagógicas (`why`).

---

### Task 1: `matrices_avanzadas.py` - Operaciones Matriciales Analíticas

**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/matrices_avanzadas.py`
- Test: `tests/test_mathlab_matrices_avanzadas.py`

**Interfaces:**
- Consumes: `lineal.py` (`Cuerpo`, `Racionales`, `cuerpo`, `matriz`, `texto_matriz`, `producto`), `trace.py` (`Trace`).
- Produces:
  - `PasoMatricial(titulo: str, antes: str, despues: str, justificacion: str, regla: str)`
  - `ResultadoMatricial(operacion: str, resultado: object, pasos: tuple[PasoMatricial, ...], dimensiones: tuple[int, int], invertible: bool = True, mensaje: str = "")`
  - `multiplicar_matrices(A, B, K=None, paso_a_paso=True) -> ResultadoMatricial`
  - `potencia_matriz(A, k: int, K=None, paso_a_paso=True) -> ResultadoMatricial`
  - `transpuesta(A) -> list[list]`
  - `traza(A, K=None) -> object`
  - `menor_complementario(A, fila: int, col: int) -> list[list]`
  - `cofactor(A, fila: int, col: int, K=None) -> object`
  - `matriz_adjunta(A, K=None, paso_a_paso=True) -> ResultadoMatricial`
  - `inversa_por_adjunta(A, K=None, paso_a_paso=True) -> ResultadoMatricial`
  - `regla_cramer(A, b, K=None, paso_a_paso=True) -> ResultadoMatricial`
  - `gram_schmidt(vectores: list[list], normalizar=False, K=None) -> ResultadoMatricial`
  - `descomposicion_qr(A, K=None) -> ResultadoMatricial`

- [x] **Step 1: Write the failing test for `matrices_avanzadas`**

Create `tests/test_mathlab_matrices_avanzadas.py`:
```python
# SPDX-License-Identifier: MIT
import pytest
from fractions import Fraction
from academic_core.domain.engineering.mathlab.matrices_avanzadas import (
    multiplicar_matrices,
    potencia_matriz,
    transpuesta,
    traza,
    matriz_adjunta,
    inversa_por_adjunta,
    regla_cramer,
    gram_schmidt,
    descomposicion_qr,
)

def test_multiplicar_matrices_compatible():
    A = [[1, 2], [3, 4]]
    B = [[2, 0], [1, 2]]
    res = multiplicar_matrices(A, B)
    assert res.resultado == [[Fraction(4), Fraction(4)], [Fraction(10), Fraction(8)]]
    assert len(res.pasos) > 0

def test_multiplicar_matrices_incompatible():
    A = [[1, 2]]
    B = [[1, 2]]
    res = multiplicar_matrices(A, B)
    assert res.resultado is None
    assert "DIMENSION_MISMATCH" in res.mensaje

def test_potencia_matriz():
    A = [[1, 1], [0, 1]]
    res0 = potencia_matriz(A, 0)
    assert res0.resultado == [[Fraction(1), Fraction(0)], [Fraction(0), Fraction(1)]]
    res3 = potencia_matriz(A, 3)
    assert res3.resultado == [[Fraction(1), Fraction(3)], [Fraction(0), Fraction(1)]]
    res_neg = potencia_matriz(A, -1)
    assert res_neg.resultado == [[Fraction(1), Fraction(-1)], [Fraction(0), Fraction(1)]]

def test_traza_y_transpuesta():
    A = [[1, 2, 3], [4, 5, 6]]
    assert transpuesta(A) == [[1, 4], [2, 5], [3, 6]]
    sq = [[2, 3], [4, 7]]
    assert traza(sq) == Fraction(9)

def test_matriz_adjunta_e_inversa():
    A = [[1, 2], [3, 4]]
    adj = matriz_adjunta(A)
    assert adj.resultado == [[Fraction(4), Fraction(-2)], [Fraction(-3), Fraction(1)]]
    inv = inversa_por_adjunta(A)
    assert inv.resultado == [[Fraction(-2), Fraction(1)], [Fraction(3, 2), Fraction(-1, 2)]]

def test_inversa_singular():
    A = [[1, 2], [2, 4]]
    inv = inversa_por_adjunta(A)
    assert inv.resultado is None
    assert not inv.invertible
    assert "SINGULAR" in inv.mensaje

def test_regla_cramer():
    A = [[2, 1], [1, -1]]
    b = [5, 1]
    res = regla_cramer(A, b)
    assert res.resultado == [Fraction(2), Fraction(1)]

def test_gram_schmidt_y_qr():
    v = [[1, 1, 0], [1, 0, 1], [0, 1, 1]]
    gs = gram_schmidt(v, normalizar=False)
    assert len(gs.resultado) == 3
    qr = descomposicion_qr([[1, 1], [1, 0], [0, 1]])
    assert qr.resultado is not None
```

- [x] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mathlab_matrices_avanzadas.py -v`
Expected: FAIL (ModuleNotFoundError: No module named 'academic_core.domain.engineering.mathlab.matrices_avanzadas')

- [x] **Step 3: Implement `matrices_avanzadas.py`**

Create `src/academic_core/domain/engineering/mathlab/matrices_avanzadas.py` implementing all data models and functions:
- Robust input normalization using `lineal.cuerpo` (default `Racionales()`).
- Error handling with explicit error messages and zero unhandled exceptions.
- Generation of detailed `PasoMatricial` for each algebraic step.
- Orthonormalization in Gram-Schmidt and QR with verification of $Q^T Q = I$ and $Q R = A$.

- [x] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mathlab_matrices_avanzadas.py -v`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add src/academic_core/domain/engineering/mathlab/matrices_avanzadas.py tests/test_mathlab_matrices_avanzadas.py
git commit -m "feat(mathlab): add advanced matrix operations with steps and 0 unhandled exceptions"
```

---

### Task 2: `teoremas_lineales.py` - Teoremas Estructurales de Álgebra Lineal

**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/teoremas_lineales.py`
- Test: `tests/test_mathlab_teoremas_lineales.py`

**Interfaces:**
- Consumes: `lineal.py`, `matrices_avanzadas.py`, `polynomials.py`, `trace.py`.
- Produces:
  - `HipotesisTeorema(enunciado: str, cumplida: bool, detalle: str)`
  - `ResultadoTeorema(teorema: str, hipotesis: tuple[HipotesisTeorema, ...], tesis: str, pasos: tuple[PasoMatricial, ...], datos: dict[str, object], sello: str = "verificado")`
  - `teorema_rouche_capelli(A, b, parametros: list[str] | None = None, K=None) -> ResultadoTeorema`
  - `teorema_cayley_hamilton(A, K=None) -> ResultadoTeorema`
  - `teorema_diagonalizacion(A, K=None) -> ResultadoTeorema`
  - `teorema_espectral(A, K=None) -> ResultadoTeorema`
  - `teorema_rango_nulidad(A, K=None) -> ResultadoTeorema`
  - `teorema_gershgorin(A) -> ResultadoTeorema`

- [x] **Step 1: Write the failing test for `teoremas_lineales`**

Create `tests/test_mathlab_teoremas_lineales.py`:
```python
# SPDX-License-Identifier: MIT
import pytest
from fractions import Fraction
from academic_core.domain.engineering.mathlab.teoremas_lineales import (
    teorema_rouche_capelli,
    teorema_cayley_hamilton,
    teorema_diagonalizacion,
    teorema_espectral,
    teorema_rango_nulidad,
    teorema_gershgorin,
)

def test_rouche_capelli_scd():
    A = [[1, 1], [1, -1]]
    b = [4, 2]
    res = teorema_rouche_capelli(A, b)
    assert res.datos["tipo"] == "compatible determinado"
    assert res.datos["rango_a"] == 2
    assert res.datos["solucion"] == [Fraction(3), Fraction(1)]

def test_rouche_capelli_sci():
    A = [[1, 2], [2, 4]]
    b = [3, 6]
    res = teorema_rouche_capelli(A, b)
    assert res.datos["tipo"] == "compatible indeterminado"
    assert res.datos["grados_libertad"] == 1

def test_rouche_capelli_incompatible():
    A = [[1, 2], [2, 4]]
    b = [3, 7]
    res = teorema_rouche_capelli(A, b)
    assert res.datos["tipo"] == "incompatible"

def test_cayley_hamilton():
    A = [[1, 2], [3, 4]]
    res = teorema_cayley_hamilton(A)
    assert res.datos["p_A"] == [[Fraction(0), Fraction(0)], [Fraction(0), Fraction(0)]]
    assert "lambda^2" in res.datos["polinomio_texto"]

def test_diagonalizacion_y_espectral():
    A = [[2, 1], [1, 2]] # Simetrica real
    res_diag = teorema_diagonalizacion(A)
    assert res_diag.datos["es_diagonalizable"] is True
    assert set(res_diag.datos["autovalores"]) == {Fraction(1), Fraction(3)}
    
    res_esp = teorema_espectral(A)
    assert res_esp.datos["es_simetrica"] is True
    assert res_esp.datos["base_ortonormal"] is not None

def test_diagonalizacion_deficiente():
    # Matriz con bloque de Jordan: autovalor 2 con ma=2, mg=1
    A = [[2, 1], [0, 2]]
    res = teorema_diagonalizacion(A)
    assert res.datos["es_diagonalizable"] is False
    assert res.datos["defecto"] == {Fraction(2): 1}

def test_rango_nulidad():
    A = [[1, 2, 3], [2, 4, 6]]
    res = teorema_rango_nulidad(A)
    assert res.datos["rango"] == 1
    assert res.datos["nulidad"] == 2
    assert res.datos["dimension_dominio"] == 3

def test_gershgorin():
    A = [[4, 1, 1], [0, 2, 1], [1, 0, 5]]
    res = teorema_gershgorin(A)
    assert len(res.datos["circulos"]) == 3
    # circulo 0: centro 4, radio 2
    assert res.datos["circulos"][0] == {"centro": Fraction(4), "radio": Fraction(2)}
```

- [x] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mathlab_teoremas_lineales.py -v`
Expected: FAIL (ModuleNotFoundError: No module named 'academic_core.domain.engineering.mathlab.teoremas_lineales')

- [x] **Step 3: Implement `teoremas_lineales.py`**

Create `src/academic_core/domain/engineering/mathlab/teoremas_lineales.py`:
- Implement Faddeev-LeVerrier algorithm for exact characteristic polynomial of $n \times n$ matrices over $\mathbb{Q}$.
- Implement evaluation of polynomial on matrix $p(A)$ to verify Cayley-Hamilton.
- Implement eigenvalue solver finding rational roots of $p(\lambda)$ and computing eigenspaces $\ker(A - \lambda I)$ via `lineal.nucleo`.
- Implement Rouché-Capelli classification with parametric branch support.
- Implement Spectral Theorem for symmetric matrices using Gram-Schmidt.
- Implement Sylvester's Rank-Nullity Theorem verifying $\text{rg}(A) + \text{nulidad}(A) = n$.
- Implement Gershgorin disc calculation.

- [x] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mathlab_teoremas_lineales.py -v`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add src/academic_core/domain/engineering/mathlab/teoremas_lineales.py tests/test_mathlab_teoremas_lineales.py
git commit -m "feat(mathlab): add linear algebra theorems (Rouche-Capelli, Cayley-Hamilton, Spectral, Sylvester, Gershgorin)"
```

---

### Task 3: `teoremas_calculo.py` - Teoremas Fundamentales de Cálculo en $\mathbb{R}^n$

**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/teoremas_calculo.py`
- Test: `tests/test_mathlab_teoremas_calculo.py`

**Interfaces:**
- Consumes: `mvexpr.py`, `derive_mv.py`, `teoremas_lineales.py` (`ResultadoTeorema`, `HipotesisTeorema`), `trace.py`.
- Produces:
  - `teorema_schwarz(expr: str | mx.Expr, var_i: str, var_j: str) -> ResultadoTeorema`
  - `matriz_hessiana(expr: str | mx.Expr, variables: tuple[str, ...]) -> tuple[list[list[mx.Expr]], ResultadoTeorema]`
  - `teorema_funcion_implicita(F_expr: str | mx.Expr, variables: tuple[str, ...], var_dependiente: str, punto: dict[str, float | Fraction]) -> ResultadoTeorema`
  - `teorema_funcion_inversa(F_exprs: list[str | mx.Expr], variables: tuple[str, ...], punto: dict[str, float | Fraction]) -> ResultadoTeorema`
  - `teorema_cauchy(f_expr: str | mx.Expr, g_expr: str | mx.Expr, a: float | Fraction, b: float | Fraction, var: str = "x") -> ResultadoTeorema`
  - `teorema_weierstrass(f_expr: str | mx.Expr, variables: tuple[str, ...], dominio: dict[str, tuple[float, float]]) -> ResultadoTeorema`
  - `teorema_valor_medio_rn(f_expr: str | mx.Expr, variables: tuple[str, ...], punto_a: dict[str, float | Fraction], punto_b: dict[str, float | Fraction]) -> ResultadoTeorema`

- [x] **Step 1: Write the failing test for `teoremas_calculo`**

Create `tests/test_mathlab_teoremas_calculo.py`:
```python
# SPDX-License-Identifier: MIT
import pytest
from fractions import Fraction
from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab.teoremas_calculo import (
    teorema_schwarz,
    matriz_hessiana,
    teorema_funcion_implicita,
    teorema_funcion_inversa,
    teorema_cauchy,
    teorema_weierstrass,
    teorema_valor_medio_rn,
)

def test_teorema_schwarz_simetria():
    # f(x, y) = x^3*y^2 + sin(x*y)
    res = teorema_schwarz("x^3*y^2 + x*y", "x", "y")
    assert res.datos["simetricas"] is True
    assert res.sello == "verificado"

def test_matriz_hessiana():
    hess, res = matriz_hessiana("x^2 + 3*x*y + y^2", ("x", "y"))
    assert len(hess) == 2
    assert res.datos["simetrica"] is True

def test_teorema_funcion_implicita():
    # F(x, y) = x^2 + y^2 - 25 en punto (3, 4)
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", {"x": 3, "y": 4})
    assert res.datos["aplicable"] is True
    # dy/dx(3, 4) = - (2*x)/(2*y) = -3/4
    assert res.datos["derivadas_implicitas"]["x"] == Fraction(-3, 4)

def test_teorema_funcion_implicita_singular():
    # En (5, 0), dF/dy = 2*y = 0 -> No aplicable para despejar y
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", {"x": 5, "y": 0})
    assert res.datos["aplicable"] is False

def test_teorema_funcion_inversa():
    # F(x, y) = (e^x*cos(y), e^x*sin(y)) en (0, 0)
    res = teorema_funcion_inversa(["exp(x)*cos(y)", "exp(x)*sin(y)"], ("x", "y"), {"x": 0, "y": 0})
    assert res.datos["invertible_local"] is True
    assert res.datos["det_jacobiano"] != 0

def test_teorema_cauchy():
    # f(x) = x^2, g(x) = x en [1, 3]
    res = teorema_cauchy("x^2", "x", 1, 3)
    assert res.datos["aplicable"] is True
    assert Fraction(res.datos["c"]).limit_denominator() == Fraction(2)

def test_teorema_weierstrass():
    # f(x, y) = x^2 + y^2 en [-1, 2] x [-1, 2]
    res = teorema_weierstrass("x^2 + y^2", ("x", "y"), {"x": (-1, 2), "y": (-1, 2)})
    assert res.datos["minimo"]["valor"] == 0
    assert res.datos["maximo"]["valor"] == 8

def test_teorema_valor_medio_rn():
    # f(x, y) = x^2 + y^2 de (0, 0) a (2, 2)
    res = teorema_valor_medio_rn("x^2 + y^2", ("x", "y"), {"x": 0, "y": 0}, {"x": 2, "y": 2})
    assert res.datos["aplicable"] is True
    assert 0 < res.datos["t"] < 1
```

- [x] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mathlab_teoremas_calculo.py -v`
Expected: FAIL (ModuleNotFoundError: No module named 'academic_core.domain.engineering.mathlab.teoremas_calculo')

- [x] **Step 3: Implement `teoremas_calculo.py`**

Create `src/academic_core/domain/engineering/mathlab/teoremas_calculo.py`:
- Implement `teorema_schwarz` with explicit computation of $f_{x_i x_j}$ and $f_{x_j x_i}$ using `derive_mv.differentiate`, verification of equality, and construction of Hessian matrix.
- Implement `teorema_funcion_implicita` checking $F(P_0) = 0$, $C^1$ continuity, and non-zero partial Jacobian $\frac{\partial F}{\partial y}(P_0)$, returning implicit gradient.
- Implement `teorema_funcion_inversa` computing full Jacobian matrix $J_F$, checking $\det(J_F(P_0)) \neq 0$, and deriving $J_{F^{-1}} = (J_F)^{-1}$.
- Implement `teorema_cauchy` checking hypotheses and solving for $c \in (a, b)$.
- Implement `teorema_weierstrass` searching critical points inside domain and along boundaries of compact box.
- Implement `teorema_valor_medio_rn` parameterizing segment $\vec{r}(t)$ and finding intermediate point $\vec{c}$.

- [x] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mathlab_teoremas_calculo.py -v`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add src/academic_core/domain/engineering/mathlab/teoremas_calculo.py tests/test_mathlab_teoremas_calculo.py
git commit -m "feat(mathlab): add multivariable and classical calculus theorems in R^n (Schwarz, TFI, Inverse, Cauchy, Weierstrass, TVM)"
```

---

### Task 4: MathLab Integration & Calculator Registration

**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_calculators_avanzados.py`

**Interfaces:**
- Consumes: `matrices_avanzadas.py`, `teoremas_lineales.py`, `teoremas_calculo.py`.
- Produces:
  - Extended `_lineal` and new/extended calculator handlers registered under:
    - `"lineal"` (extended with operations: `multiplicar`, `potencia`, `transpuesta`, `traza`, `adjunta`, `inversa_adjunta`, `cramer`, `gram_schmidt`, `qr`, `rouche_capelli`, `cayley_hamilton`, `diagonalizacion`, `espectral`, `rango_nulidad`, `gershgorin`)
    - `"teorema"` (extended with: `schwarz`, `implicita`, `inversa_funcional`, `cauchy`, `weierstrass`, `valor_medio_rn`)
    - `"matriz"` (alias for matrix operations)

- [x] **Step 1: Write the failing test for calculator integration**

Create `tests/test_mathlab_calculators_avanzados.py`:
```python
# SPDX-License-Identifier: MIT
import pytest
from academic_core.domain.engineering.mathlab import contract as C
from academic_core.domain.engineering.mathlab import calculators

def test_calculadora_lineal_multiplicar():
    pet = C.peticion("lineal", {"calculo": "multiplicar", "matriz": [[1, 2], [3, 4]], "B": [[2, 0], [1, 2]]})
    res = C.calcular(pet)
    assert res.ok
    assert "4" in str(res.resultado)

def test_calculadora_lineal_cramer():
    pet = C.peticion("lineal", {"calculo": "cramer", "matriz": [[2, 1], [1, -1]], "b": [5, 1]})
    res = C.calcular(pet)
    assert res.ok
    assert "2" in str(res.resultado)

def test_calculadora_lineal_rouche_capelli():
    pet = C.peticion("lineal", {"calculo": "rouche_capelli", "matriz": [[1, 1], [1, -1]], "b": [4, 2]})
    res = C.calcular(pet)
    assert res.ok
    assert "compatible determinado" in str(res.resultado)

def test_calculadora_lineal_cayley_hamilton():
    pet = C.peticion("lineal", {"calculo": "cayley_hamilton", "matriz": [[1, 2], [3, 4]]})
    res = C.calcular(pet)
    assert res.ok

def test_calculadora_lineal_diagonalizacion():
    pet = C.peticion("lineal", {"calculo": "diagonalizacion", "matriz": [[2, 1], [1, 2]]})
    res = C.calcular(pet)
    assert res.ok
    assert "diagonalizable" in str(res.resultado)

def test_calculadora_teorema_schwarz():
    pet = C.peticion("teorema", {"teorema": "schwarz", "expr": "x^3*y^2 + x*y", "var1": "x", "var2": "y"})
    res = C.calcular(pet)
    assert res.ok
    assert "Schwarz" in res.traza.metodos[0].texto or "schwarz" in res.traza.metodos[0].regla

def test_calculadora_teorema_implicita():
    pet = C.peticion("teorema", {"teorema": "implicita", "expr": "x^2 + y^2 - 25", "vars": ["x"], "dep": "y", "punto": {"x": 3, "y": 4}})
    res = C.calcular(pet)
    assert res.ok
```

- [x] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mathlab_calculators_avanzados.py -v`
Expected: FAIL (unsupported operations or unknown calculations)

- [x] **Step 3: Modify `calculators.py` to register all operations and theorems**

Update `calculators.py`:
- In `_lineal`: add dispatching for `multiplicar`, `potencia`, `transpuesta`, `traza`, `adjunta`, `inversa_adjunta`, `cramer`, `gram_schmidt`, `qr`, `rouche_capelli`, `cayley_hamilton`, `diagonalizacion`, `espectral`, `rango_nulidad`, `gershgorin`.
- In `_teorema`: add dispatching for `schwarz`, `implicita`, `inversa_funcional`, `cauchy`, `weierstrass`, `valor_medio_rn`.
- Register `"matriz"` as alias to `_lineal`.

- [x] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mathlab_calculators_avanzados.py -v`
Expected: PASS

- [x] **Step 5: Run full test suite to guarantee 0 regressions**

Run: `pytest tests/test_mathlab* -v`
Expected: All tests pass (including limits, lineal, calculators, and new advanced theorems).

- [x] **Step 6: Commit**

```bash
git add src/academic_core/domain/engineering/mathlab/calculators.py tests/test_mathlab_calculators_avanzados.py
git commit -m "feat(mathlab): register advanced matrix operations and multivariable theorems in calculators"
```
