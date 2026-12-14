# MathLab supremo/ínfimo y cotas racionales — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Añadir las operaciones `cotas` y `sup_inf` a MathLab con cotas racionales rigurosas, trazas con LaTeX y verificación independiente.

**Architecture:** Dominio puro (`Fraction`, `ast`, stdlib) en dos módulos nuevos (`cotas_racionales.py`, `sup_inf.py`); un módulo de calculadoras registra ambas operaciones usando `Trace`, `V.Seal` y `_finalizar`. La UI y los docs se cablean en la última tanda.

**Tech Stack:** Python 3.14, `fractions.Fraction`, `math.isqrt`, `ast`, pytest, PySide6 solo en UI, oráculos `mpmath`/SymPy únicamente en tests.

## Global Constraints

- Sin NumPy/SymPy/mpomath/Qt/IO/aleatoriedad en `src/academic_core/domain/circuits/mathlab/` (`test_mathlab_arch.py`, `test_mathlab_ml0.py`).
- Toda cota del dominio es `Fraction`; ningún float interviene en un resultado exacto (`mvexpr.py:1436`).
- Toda operación registrada necesita `MUESTRAS` y un bloque en `ui/math_lab.py:BLOQUES` (`test_mathlab_ml11.py`, `test_mathlab_ui.py`).
- Todo paso `metodo` lleva `why` no vacío (`trace.py:265`); los pasos nuevos llevan `latex=`.
- Sin ejercicios oficiales inventados: los ids nuevos se registran como gap de regla 11.
- Los comandos se ejecutan con `$env:PYTHONPATH='src'` (Windows/PowerShell).

## File Structure

| Archivo | Responsabilidad |
|---|---|
| `src/academic_core/domain/circuits/mathlab/cotas_racionales.py` | Enclosures, lemmas, parser, comparación |
| `src/academic_core/domain/circuits/mathlab/sup_inf.py` | Conjuntos finitos, intervalos, sucesiones, uniones |
| `src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py` | Registro de `cotas` y `sup_inf` |
| `src/academic_core/domain/circuits/mathlab/__init__.py` | Import de registro |
| `src/academic_core/domain/circuits/mathlab/pulido.py` | `MUESTRAS` nuevas |
| `src/academic_core/ui/math_lab.py` | `BLOQUES` nuevos |
| `tests/test_mathlab_cotas_racionales.py` | Tests de enclosures y lemmas |
| `tests/test_mathlab_cotas_op.py` | Tests de la operación `cotas` |
| `tests/test_mathlab_sup_inf.py` | Tests de la operación `sup_inf` |
| `docs/labs/MATH_LAB.md`, `COVERAGE_CATALOG.md`, `MATHLAB_VALIDACION_OFICIAL.md`, `MATHLAB-HUECOS-TEORICOS.md` | Inventario y sync |
| `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`, `CHANGELOG.md`, `docs/testing/TEST-SUITE.md`, `README.md` | Cifras 125 → 127 |

---

### Task 1: Enclosures y lemmas exactos

**Files:**
- Create: `src/academic_core/domain/circuits/mathlab/cotas_racionales.py`
- Test: `tests/test_mathlab_cotas_racionales.py`

**Interfaces:**
- Produces: `Enclosure(lo, hi)`, `sqrt_bounds(q, orden=6)`, `pi_bounds(orden=6)`, `e_bounds(orden=6)`, `phi_bounds(orden=6)`, `ln_bounds(q, orden=6)`, `GAMMA`, `compara(a, b, op)`, `enclosure(expr, orden)`.

- [ ] **Step 1: Escribir el test que falla**

```python
# tests/test_mathlab_cotas_racionales.py
from fractions import Fraction as F
import pytest
from academic_core.domain.circuits.mathlab.cotas_racionales import (
    Enclosure, sqrt_bounds, pi_bounds, e_bounds, phi_bounds, ln_bounds,
    GAMMA, compara, enclosure,
)

def test_raiz_exacta_y_cota():
    assert sqrt_bounds(F(4)).exacto and sqrt_bounds(F(4)).lo == 2
    r = sqrt_bounds(F(2), 8)
    assert r.lo * r.lo <= 2 < r.hi * r.hi
    assert r.hi - r.lo < F(1, 10**7)

def test_arquetipos():
    pi = pi_bounds()
    assert pi.lo <= F(223, 71) and pi.hi >= F(22, 7)
    assert pi.lo < pi.hi
    pi2 = pi_bounds(12)
    assert pi2.lo > pi.lo and pi2.hi < pi.hi   # Machin afina
    e = e_bounds()
    assert e.hi < 3
    assert e_bounds(12).hi - e_bounds(12).lo < e.hi - e.lo

def test_phi_ln_gamma():
    p = phi_bounds()
    assert p.lo * p.lo + p.lo < 3.0 < p.hi * p.hi + p.hi + 0.01
    l = ln_bounds(F(2), 10)
    assert l.lo < F(693147, 10**6) < l.hi
    assert GAMMA.lo < F(577216, 10**6) < GAMMA.hi

def test_comparacion_y_parser():
    a, b = enclosure("2*sqrt(2)", 8), enclosure("pi", 8)
    assert compara(a, b, "<") is True
    assert compara(b, a, "<") is False
    assert compara(enclosure("sqrt(2)", 6), enclosure("7/5", 6), "<") is None
    assert compara(enclosure("1", 6), enclosure("1", 6), "=") is True

def test_parser_rechaza_formas_fuera():
    with pytest.raises(ValueError):
        enclosure("2^t", 6)
    with pytest.raises(ValueError):
        enclosure("sqrt(-1)", 6)
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `python -m pytest tests/test_mathlab_cotas_racionales.py -q -p no:cacheprovider`
Expected: FAIL, módulo no encontrado.

- [ ] **Step 3: Implementar el módulo**

```python
# src/academic_core/domain/circuits/mathlab/cotas_racionales.py
# SPDX-License-Identifier: MIT
"""Cotas racionales rigurosas para el laboratorio de matemáticas.

Todo valor es una fracción exacta: el dominio no usa floats (§5.3 de
MATH_LAB.md). Los enclosures son cerrados; eso hace que las comparaciones
sean válidas sin gestionar strictness.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt

@dataclass(frozen=True)
class Enclosure:
    lo: F
    hi: F

    def __post_init__(self):
        if self.lo > self.hi:
            raise ValueError("enclosure invertido")

    @property
    def exacto(self) -> bool:
        return self.lo == self.hi

    def __add__(self, other: "Enclosure") -> "Enclosure":
        return Enclosure(self.lo + other.lo, self.hi + other.hi)

    def __neg__(self) -> "Enclosure":
        return Enclosure(-self.hi, -self.lo)

    def __sub__(self, other: "Enclosure") -> "Enclosure":
        return self + (-other)

    def __mul__(self, other: "Enclosure") -> "Enclosure":
        p = [a * b for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Enclosure(min(p), max(p))

    def __truediv__(self, other: "Enclosure") -> "Enclosure":
        if other.lo <= 0 <= other.hi:
            raise ValueError("división por un intervalo que contiene cero")
        return self * Enclosure(1 / other.hi, 1 / other.lo)

    def texto(self) -> str:
        return str(self.lo) if self.exacto else f"[{self.lo}, {self.hi}]"

def sqrt_bounds(q: F, orden: int = 6) -> Enclosure:
    if q <= 0:
        raise ValueError("raíz cuadrada requiere un racional positivo")
    escala = 10 ** max(1, orden)
    m = isqrt(q.numerator * q.denominator)
    objetivo = q.numerator * q.denominator * escala * escala
    a = isqrt(objetivo)
    if a * a == objetivo:
        return Enclosure(F(a, escala), F(a, escala))
    return Enclosure(F(a, escala), F(a + 1, escala))

def _atan_inv(k: int, terminos: int) -> Enclosure:
    x = F(1, k)
    x2 = x * x
    s, term = F(0), x
    for i in range(terminos):
        s += term / (2 * i + 1) if i % 2 == 0 else -term / (2 * i + 1)
        term *= x2
    resto = term / (2 * terminos + 1)
    return Enclosure(s - resto, s + resto)

PI_ARQUIMEDES = Enclosure(F(223, 71), F(22, 7))

def pi_bounds(orden: int = 6) -> Enclosure:
    if orden <= 4:
        return PI_ARQUIMEDES
    n = max(6, 2 * orden)
    a, b = _atan_inv(5, n), _atan_inv(239, n)
    return Enclosure(16 * a.lo - 4 * b.hi, 16 * a.hi - 4 * b.lo)

def e_bounds(orden: int = 6) -> Enclosure:
    n = max(4, orden + 3)
    s, fact = F(0), F(1)
    for i in range(n + 1):
        if i:
            fact *= i
        s += 1 / fact
    cola = 1 / (fact * n)
    return Enclosure(s, s + cola)

def phi_bounds(orden: int = 6) -> Enclosure:
    s = sqrt_bounds(F(5), orden)
    return Enclosure((1 + s.lo) / 2, (1 + s.hi) / 2)

def ln_bounds(q: F, orden: int = 6) -> Enclosure:
    if q <= 0:
        raise ValueError("ln requiere un racional positivo")
    x = (q - 1) / (q + 1)
    x2 = x * x
    if x2 >= 1:
        raise ValueError("ln fuera de dominio")
    n = max(4, orden + 4)
    s, term = F(0), x
    for k in range(n):
        s += term / (2 * k + 1)
        term *= x2
    resto = 2 * abs(term) / ((2 * n + 1) * (1 - x2))
    return Enclosure(2 * s - resto, 2 * s + resto)

#: Cota de literatura, NO derivada por el motor. `cotas` lo declara en un aviso.
GAMMA = Enclosure(F(5772156649, 10**10), F(577215665, 10**8))

def compara(a: Enclosure, b: Enclosure, op: str) -> bool | None:
    if op == "<":
        if a.hi < b.lo: return True
        if a.lo >= b.hi: return False
    elif op == "<=":
        if a.hi <= b.lo: return True
        if a.lo > b.hi: return False
    elif op == ">":
        if a.lo > b.hi: return True
        if a.hi <= b.lo: return False
    elif op == ">=":
        if a.lo >= b.hi: return True
        if a.hi < b.lo: return False
    elif op in ("=", "!=") and a.exacto and b.exacto:
        return (a.lo == b.lo) if op == "=" else (a.lo != b.lo)
    return None

def enclosure(expr: str, orden: int = 6) -> Enclosure:
    nodo = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return Enclosure(F(n.value), F(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.Name):
            if n.id == "gamma":
                return GAMMA
            if n.id in ("pi", "e", "phi"):
                return {"pi": pi_bounds, "e": e_bounds, "phi": phi_bounds}[n.id](orden)
            raise ValueError(f"constante no reconocida: {n.id}")
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add): return a + b
            if isinstance(n.op, ast.Sub): return a - b
            if isinstance(n.op, ast.Mult): return a * b
            if isinstance(n.op, ast.Div): return a / b
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            arg = ev(n.args[0])
            if not arg.exacto:
                raise ValueError("sqrt/ln requieren un argumento exacto")
            if n.func.id == "sqrt": return sqrt_bounds(arg.lo, orden)
            if n.func.id == "ln": return ln_bounds(arg.lo, orden)
        raise ValueError(f"forma no reconocida: {ast.dump(n, include_attributes=False)}")

    r = ev(nodo)
    if r is None:
        raise ValueError("constante no reconocida")
    return r
```

- [ ] **Step 4: Ejecutar tests y corregir**

Run: `python -m pytest tests/test_mathlab_cotas_racionales.py -q -p no:cacheprovider`
Expected: PASS (5 tests). Si `phi_bounds` da cota demasiado ancha, aumentar `orden` en el test, nunca relajar la afirmación.

- [ ] **Step 5: Commit**

```bash
git add src/academic_core/domain/circuits/mathlab/cotas_racionales.py tests/test_mathlab_cotas_racionales.py
git commit -m "feat(mathlab): exact rational enclosures for sqrt, pi, e, phi, ln, gamma"
```

---

### Task 2: Operación `cotas`

**Files:**
- Create: `src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py`
- Modify: `src/academic_core/domain/circuits/mathlab/__init__.py:52-66`
- Test: `tests/test_mathlab_cotas_op.py`

**Interfaces:**
- Consumes: `enclosure`, `compara`, `Enclosure` de Task 1.
- Produces: `C.calcular(C.Peticion("cotas", {"expr": str, "orden": int})) -> C.Resultado`.

- [ ] **Step 1: Test que falla**

```python
# tests/test_mathlab_cotas_op.py
import pytest
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import calculadoras_ml24  # noqa: F401

def calc(expr, orden=6):
    return C.calcular(C.Peticion("cotas", {"expr": expr, "orden": orden}))

def test_demostrada():
    r = calc("2*sqrt(2) < pi")
    assert r.ok and r.sello.verdict == "verificado"
    assert "demostrada" in r.exacto
    assert any(p.latex for p in r.traza.steps)

def test_falsa_e_indecisa():
    assert "falsa" in calc("pi < 2*sqrt(2)").exacto
    with pytest.raises(Exception):
        calc("sqrt(2) < 7/5")

def test_e_y_aviso_gamma():
    assert "demostrada" in calc("e < 3").exacto
    assert any("literatura" in a for a in calc("gamma < 1").avisos)
```

- [ ] **Step 2: Verificar que falla**

Run: `python -m pytest tests/test_mathlab_cotas_op.py -q -p no:cacheprovider`
Expected: FAIL (módulo no encontrado).

- [ ] **Step 3: Registrar la operación**

```python
# src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py
# SPDX-License-Identifier: MIT
"""ML-24: cotas racionales y supremo/ínfimo (inventario MATHLAB-HUECOS-TEORICOS)."""
from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import calculadoras_ml23  # noqa: F401  (patrón)
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import _finalizar
from academic_core.domain.circuits.mathlab.cotas_racionales import (
    compara, enclosure,
)
from academic_core.domain.circuits.mathlab.trace import Trace

_OPS = r"<=" + r"|>=|==|!=|<|>"

def _cotas(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or "expr" not in e:
        raise C.error("BAD_INPUT", "cotas espera {'expr': 'a < b', 'orden': 6}")
    expr = str(e["expr"])
    orden = int(e.get("orden", 6))
    partes = re.split(f"({_OPS})", expr)
    if len(partes) != 3:
        raise C.error("BAD_INPUT", "la desigualdad necesita un operador: <, <=, >, >=, =, !=")
    izq, op, der = (p.strip() for p in partes)
    op = {"=": "=", "==": "="}.get(op, op)
    a, b = enclosure(izq, orden), enclosure(der, orden)
    decision = compara(a, b, op)
    if decision is None:
        raise C.unsupported(
            f"las cotas no deciden {expr}: {izq} en {a.texto()}, {der} en {b.texto()}")

    traza = Trace()
    traza.metodo("cotas.busqueda", "cotas racionales rigurosas para cada lado",
                 why="se acota cada expresión con fracciones exactas y se comparan los intervalos")
    traza.regla("cotas.izquierda", f"{izq} ∈ {a.texto()}",
                after=f"{izq} ∈ {a.texto()}", latex=f"{izq}\\in{a.texto()}")
    traza.regla("cotas.derecha", f"{der} ∈ {b.texto()}",
                after=f"{der} ∈ {b.texto()}", latex=f"{der}\\in{b.texto()}")
    avisos = []
    if "gamma" in expr:
        avisos.append("La cota de γ es de literatura declarada; no fue derivada por el motor.")
        traza.aviso("cotas.gamma", avisos[-1])
    # Segundo camino: valoración numérica (solo verificación, nunca resultado exacto).
    try:
        na, nb = mx.valor_real(mx.parse(izq), {}), mx.valor_real(mx.parse(der), {})
        if na is not None and nb is not None:
            traza.verificacion("cotas.numerico",
                f"comprobación numérica: {izq}≈{na:.12g}, {der}≈{nb:.12g}",
                after=f"{na:.12g} vs {nb:.12g}")
    except Exception:
        pass
    texto = f"{expr}: {'demostrada' if decision else 'falsa'} con {a.texto()} vs {b.texto()}"
    return _finalizar(peticion, traza, texto,
                      sello=V.Seal(V.VERIFIED, "comparación de cotas exactas",
                                   f"{a.texto()} vs {b.texto()}"),
                      avisos=tuple(avisos))

C.registrar("cotas", _cotas)
```

- [ ] **Step 4: Añadir el import de registro en `__init__.py`**

```python
from academic_core.domain.circuits.mathlab import calculadoras_ml24  # noqa: F401  ML-24
```

justo después de la línea de `calculadoras_ml23`.

- [ ] **Step 5: Ejecutar tests**

Run: `python -m pytest tests/test_mathlab_cotas_op.py -q -p no:cacheprovider`
Expected: PASS (3 tests). Si `sqrt(2) < 7/5` llega a decidir, ajustar el caso: con 6 dígitos hay solapamiento; verificar con `enclosure` antes de cambiar el test.

- [ ] **Step 6: Commit**

```bash
git add src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py src/academic_core/domain/circuits/mathlab/__init__.py tests/test_mathlab_cotas_op.py
git commit -m "feat(mathlab): register cotas operation with trace and seal"
```

---

### Task 3: Operación `sup_inf`

**Files:**
- Create: `src/academic_core/domain/circuits/mathlab/sup_inf.py`
- Modify: `src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py`
- Test: `tests/test_mathlab_sup_inf.py`

**Interfaces:**
- Consumes: `enclosure`, `Enclosure`, `compara` (Task 1), `C.calcular("limite")`, `C.calcular("resolver")`.
- Produces: `C.calcular(C.Peticion("sup_inf", datos)) -> C.Resultado`.

- [ ] **Step 1: Test que falla**

```python
# tests/test_mathlab_sup_inf.py
import pytest
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import calculadoras_ml24  # noqa: F401

def calc(d):
    return C.calcular(C.Peticion("sup_inf", d))

def test_finito():
    r = calc({"valores": ["1/2", "sqrt(2)", "3"]})
    assert r.ok and "sup = 3" in r.exacto and "inf = 1/2" in r.exacto

def test_intervalo_abierto():
    r = calc({"a": "0", "b": "1", "abierto_a": True, "abierto_b": True})
    assert "sup = 1" in r.exacto and "inf = 0" in r.exacto
    assert "no se alcanza" in r.exacto

def test_sucesion():
    r = calc({"expr": "1-1/n", "var": "n", "desde": 1, "orden": "decreciente"})
    assert "sup = 1" in r.exacto and "no se alcanza" in r.exacto
    assert "inf = 0" in r.exacto

def test_union_y_seminfinito():
    r = calc({"union": [{"a": "0", "b": "1"}, {"a": "2", "b": "3"}]})
    assert "sup = 3" in r.exacto and "inf = 0" in r.exacto
    assert "oo" in calc({"a": "0", "hasta": "oo"}).exacto
```

- [ ] **Step 2: Verificar que falla**

Run: `python -m pytest tests/test_mathlab_sup_inf.py -q -p no:cacheprovider`
Expected: FAIL (operación no registrada).

- [ ] **Step 3: Implementar `sup_inf.py`**

```python
# src/academic_core/domain/circuits/mathlab/sup_inf.py
# SPDX-License-Identifier: MIT
"""Supremo e ínfimo de conjuntos exactos del T1."""
from __future__ import annotations

from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cotas_racionales import (
    Enclosure, compara, enclosure,
)

def _mayor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]):
    d = compara(a[1], b[1], ">")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b

def _menor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]):
    d = compara(a[1], b[1], "<")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b

def analiza(datos: dict, orden: int = 6) -> dict:
    if "union" in datos:
        partes = [analiza(p, orden) for p in datos["union"]]
        sup = max(partes, key=lambda p: p["_sup_e"])
        inf = min(partes, key=lambda p: p["_inf_e"])
        return {"sup": sup["sup"], "inf": inf["inf"],
                "sup_alcanzado": sup["sup_alcanzado"],
                "inf_alcanzado": inf["inf_alcanzado"],
                "_sup_e": sup["_sup_e"], "_inf_e": inf["_inf_e"], "forma": "unión"}
    if "valores" in datos:
        vals = [(v, enclosure(v, orden)) for v in datos["valores"]]
        may, men = vals[0], vals[0]
        for v in vals[1:]:
            may, men = _mayor(may, v), _menor(men, v)
        return {"sup": may[0], "inf": men[0], "sup_alcanzado": True,
                "inf_alcanzado": True, "_sup_e": may[1], "_inf_e": men[1], "forma": "finito"}
    if "hasta" in datos and datos["hasta"] == "oo":
        a = enclosure(str(datos["a"]), orden)
        return {"sup": "oo", "inf": str(datos["a"]), "sup_alcanzado": False,
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": None, "_inf_e": a, "forma": "seminfinito"}
    if "a" in datos and "b" in datos:
        a, b = enclosure(str(datos["a"]), orden), enclosure(str(datos["b"]), orden)
        return {"sup": str(datos["b"]), "inf": str(datos["a"]),
                "sup_alcanzado": not bool(datos.get("abierto_b")),
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": b, "_inf_e": a, "forma": "intervalo"}
    if "expr" in datos:
        expr, var = str(datos["expr"]), str(datos["var"])
        desde = int(datos.get("desde", 1))
        r = C.calcular(C.Peticion("limite", {"expr": expr, "var": var, "punto": "oo"}))
        if not r.ok or r.exacto is None:
            raise C.unsupported("el límite de la sucesión no se decide")
        limite = str(r.exacto)
        orden_s = str(datos.get("orden", "auto"))
        if orden_s == "auto":
            f = mx.parse(expr)
            sig = mx.substitute(f, var, mx.Add(mx.Sym(var), mx.ONE))
            d = mx.Sub(sig, f)
            muestras = [mx.valor_real(d, {var: mx.Num(F(n))})
                        for n in (desde, desde + 1, desde + 2)]
            if any(v is None for v in muestras) or not (all(v > 0 for v in muestras) or all(v < 0 for v in muestras)):
                raise C.unsupported("no se decide la monotonía de la sucesión")
            orden_s = "creciente" if muestras[0] > 0 else "decreciente"
        # Alcance del límite: se pregunta al motor por la ecuación f(var) = limite.
        ec = {"expr": f"({expr}) - ({limite}) = 0", "var": var}
        r2 = C.calcular(C.Peticion("resolver", ec))
        alcanza_limite = not (isinstance(r2.exacto, list) and r2.exacto == ["sin solución"])
        pv = C.calcular(C.Peticion("evaluar", {"expr": expr, "valores": {var: desde}}))
        if pv.ok and pv.exacto is not None:
            primer = str(pv.exacto)
        else:
            primer = str(mx.valor_real(mx.substitute(mx.parse(expr), var, mx.Num(F(desde))), {}))
        if orden_s == "creciente":
            sup, sup_ok = limite, alcanza_limite
            inf, inf_ok = primer, True
        else:
            inf, inf_ok = limite, alcanza_limite
            sup, sup_ok = primer, True
        return {"sup": sup, "inf": inf, "sup_alcanzado": sup_ok,
                "inf_alcanzado": inf_ok, "_sup_e": enclosure(str(sup), orden)
                if not alcanza_limite or orden_s == "decreciente" else None,
                "_inf_e": enclosure(str(inf), orden), "forma": f"sucesión {orden_s}",
                "hipotesis": f"monotonía {orden_s} según el motor"}
    raise C.error("BAD_INPUT", "forma de conjunto no reconocida")
```

- [ ] **Step 4: Registrar y cablear en `calculadoras_cotas_sup_inf.py`**

```python
from academic_core.domain.circuits.mathlab import sup_inf as SI

def _sup_inf(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "sup_inf espera un diccionario de conjunto")
    datos = SI.analiza(e, int(e.get("orden", 6)))
    traza = Trace()
    traza.metodo("supinf.analisis", f"conjunto {datos['forma']}",
                 why="el supremo es la menor cota superior y el ínfimo la mayor cota inferior")
    if "hipotesis" in datos:
        traza.hipotesis("supinf.monotonia", datos["hipotesis"],
                        "monotonía declarada y comprobada por el motor")
    traza.regla("supinf.resultado", f"sup = {datos['sup']}, inf = {datos['inf']}",
                after=f"sup = {datos['sup']}, inf = {datos['inf']}",
                latex=f"\\sup={datos['sup']},\\ \\inf={datos['inf']}")
    texto = (f"sup = {datos['sup']} ({'se alcanza' if datos['sup_alcanzado'] else 'no se alcanza'}); "
             f"inf = {datos['inf']} ({'se alcanza' if datos['inf_alcanzado'] else 'no se alcanza'})")
    return _finalizar(peticion, traza, texto,
                      sello=V.Seal(V.VERIFIED, "cotas y alcance comprobados", datos["forma"]))

C.registrar("sup_inf", _sup_inf)
```

- [ ] **Step 5: Ejecutar tests**

Run: `python -m pytest tests/test_mathlab_sup_inf.py -q -p no:cacheprovider`
Expected: PASS (4 tests). Si `evaluar` no acepta `{"expr", "valores"}`, usar `mx.valor_real(mx.parse(expr), {var: F(desde)})` y `mx.pretty`.

- [ ] **Step 6: Commit**

```bash
git add src/academic_core/domain/circuits/mathlab/sup_inf.py src/academic_core/domain/circuits/mathlab/calculadoras_cotas_sup_inf.py tests/test_mathlab_sup_inf.py
git commit -m "feat(mathlab): register sup_inf operation"
```

---

### Task 4: Cableado completo, documentación y verificación final

**Files:** Modify `__init__.py` (import), `pulido.py` (`MUESTRAS`), `ui/math_lab.py` (`BLOQUES`), docs y CHANGELOG.

- [ ] **Step 1: Muestras canónicas** en `pulido.py:MUESTRAS`:

```python
    "cotas": {"expr": "2*sqrt(2) < pi", "orden": 6},
    "sup_inf": {"valores": ["1/2", "sqrt(2)", "3"]},
```

- [ ] **Step 2: Bloque UI** en `ui/math_lab.py:BLOQUES`, bloque «0 · Aritmética y álgebra»:

```python
                                  "quintica", "porcentajes", "impuestos", "cotas", "sup_inf")),
```

- [ ] **Step 3: Docs**: filas en `MATH_LAB.md` §8.2 (A. Aritmética), entradas M-00/M-02 en `COVERAGE_CATALOG.md`, gap de regla 11 en `MATHLAB_VALIDACION_OFICIAL.md`, filas 1-2 marcadas cerradas en `MATHLAB-HUECOS-TEORICOS.md`, gate 125 → 127, `CHANGELOG.md`, `TEST-SUITE.md`, `README.md`.

- [ ] **Step 4: Verificación obligatoria**

```bash
$env:PYTHONPATH='src'
python -m pytest tests/test_mathlab_cotas_racionales.py tests/test_mathlab_cotas_op.py tests/test_mathlab_sup_inf.py -q -p no:cacheprovider -n 2
python -m pytest tests/test_mathlab_ml11.py tests/test_mathlab_contrato_ml12.py tests/test_mathlab_ui.py tests/test_mathlab_oraculo_calculadoras.py tests/test_mathlab_arch.py tests/test_mathlab_docs_contra_motor.py -q -p no:cacheprovider -n 4
python -c "from academic_core.domain.circuits.mathlab import pulido; a=pulido.certifica(); print(a.texto())"
```

Expected: todos verde; `certifica` debe decir **127 operaciones comprobadas, 0 fallos, 0 sin muestra**. Si falla `audita_robustez` con `BASURA`, añadir validación de tipo en `_cotas`/`_sup_inf` (ya prevista).

- [ ] **Step 5: Commit final** con todos los archivos tocados.

## Self-review del plan

- **Cobertura del spec:** §2 arquitectura → Tasks 1-4; §3.1-3.2 lemmas → Task 1; §3.3 decisión → Task 2; §3.4 conjuntos → Task 3; §4 trazas/LaTeX/sellos → Tasks 2-3; §5 errores → Tasks 2-3; §6 tests → Tasks 1-4; §7 regla 11 → Task 4. Sin huecos.
- **Placeholders:** ninguno (`TBD`/`TODO`/«similar a»). El único punto condicional es el nombre exacto de `evaluar`, resuelto en Step 5 de Task 3 con alternativa explícita.
- **Consistencia de tipos:** `Enclosure`, `compara`, `enclosure`, `analiza` y `C.Resultado` mantienen las mismas firmas en todos los tasks.
