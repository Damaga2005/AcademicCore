# MathLab Euler + grandes números — Implementation Plan

**Goal:** cerrar las filas 3 y 4 de `MATHLAB-HUECOS-TEORICOS.md` con las operaciones
`sustitucion_euler` y `grandes_numeros`.

**Architecture:** dominio puro (`Fraction`, `dataclasses`, motor simbólico propio,
sin NumPy ni Qt); un módulo de calculadoras registra ambos ids; cableado de
muestras, UI y docs.

## Global Constraints

- Windows/PowerShell: `$env:PYTHONPATH='src'` antes de cada comando.
- `pytest-xdist` no está instalado aquí: no usar `-n`; correr en serie.
- No ejecutar la suite completa (petición explícita). Solo tests nuevos + gates.
- Todo resultado se verifica por segundo camino; si falla, `UnsupportedError` /
  `DISCREPANT`, nunca un valor sin comprobar.

## File Structure

| Archivo | Responsabilidad |
|---|---|
| `tests/test_mathlab_euler.py` | 25 tests: tres formas racionales/irracionales, `R(x,√Q)`, formas forzadas desde la calculadora, fallos cerrados |
| `tests/test_mathlab_grandes_numeros.py` | 32 tests: cinco leyes, cinco cotas, enumeración independiente, semilla, presupuesto, Poisson parcial, rechazos |
| `src/.../mathlab/euler.py` | álgebra de Euler + integración + verificación + derivación a ℚ(√a) |
| `src/.../mathlab/euler_torres.py` | forma 1 irracional sobre ℚ(√a) (ML-26) |
| `src/.../mathlab/grandes_numeros.py` | ley débil iid + Chebyshev + recurrencia/convolución + presupuesto (ML-26) |
| `src/.../mathlab/calculadoras_euler_grandes_numeros.py` | registro, trazas y sellos |
| `src/.../mathlab/__init__.py`, `pulido.py` | import y muestras |
| `src/.../ui/math_lab.py` | bloques «2 · Cálculo» y «6 · Probabilidad» |
| docs | spec, HUECOS, MATH_LAB, COVERAGE_CATALOG, gate, TEST-SUITE, CHANGELOG, README, VALIDACION_OFICIAL |

## Tasks

### Task 1: tests (TDD)

- [ ] Escribir `tests/test_mathlab_euler.py` y `tests/test_mathlab_grandes_numeros.py`.
- [ ] Comprobar que fallan por importe ausente.

### Task 2: dominio

- [ ] `euler.py`: `_coefs`, `_forma`, `_sustitucion`, `integra`; verificar con
  `V.numeric_agreement(d_mx, f_mx, samples=16)`.
- [ ] `grandes_numeros.py`: validar entrada; `Fraction` en la comparación del
  caso límite; simulación solo si `muestras·P ≥ 20`.

### Task 3: registro y cableado

- [ ] `calculadoras_euler_grandes_numeros.py`: `C.registrar` para ambos ids, `Trace` y `V.Seal`.
- [ ] Import en `__init__.py`, muestras en `pulido.py`, ids en `BLOQUES`.

### Task 4b: ampliación ML-26

- [ ] `euler_torres.py`: forma 1 con √a irracional sobre ℚ(√a); integrar el
  denominador lineal elevado a potencias y verificar derivando.
- [ ] `euler.py`: derivar a `euler_torres` cuando no hay forma racional y `a>0`.
- [ ] `grandes_numeros.py`: binomial/uniforme discreta, recurrencia hasta
  `n=2000`, presupuesto, semilla de `Peticion`, `con_discrepancia`.

### Task 4c: todos los métodos (ML-27)

- [ ] Formas 2 y 3 con √c/√D irracionales sobre torres; parámetro `forma` en la
  calculadora para hacer seleccionable cualquier variante.
- [ ] Grandes números: cotas Markov/Chebyshev/Cantelli/Hoeffding/Chernoff,
  leyes geométrica y binomial negativa con cola exacta, Poisson parcial con
  sello `solo_numerico` y avisos en `Resultado`.

### Task 4: docs y verificación

- [ ] Cerrar filas 3-4 del inventario; sincronizar §8.2, catálogo, gate,
  TEST-SUITE, CHANGELOG, README y regla 11.
- [ ] Comandos:

```powershell
$env:PYTHONPATH='src'
python -m pytest tests/test_mathlab_euler.py tests/test_mathlab_grandes_numeros.py -q -p no:cacheprovider
python -m pytest tests/test_mathlab_ml11.py tests/test_mathlab_contrato_ml12.py tests/test_mathlab_ui.py tests/test_mathlab_arch.py tests/test_mathlab_oraculo_calculadoras.py -q -p no:cacheprovider
python -m pytest tests/test_mathlab_docs_contra_motor.py -q -p no:cacheprovider
python -c "from academic_core.domain.circuits.mathlab import pulido; a=pulido.certifica(); print(a.comprobadas, len(a.fallos), a.sin_muestra)"
```

- [ ] Resultado esperado (ML-27): 57/57 tests nuevos, 197 gates + 8 docs, `129 0 ()`.

## Self-review

Cubre las dos filas del inventario; sin placeholders; la verificación queda
acotada a los casos nombrados y a los gates ejecutados, no a la suite completa.
