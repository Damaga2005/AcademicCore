# MathLab: supremo/ínfimo y cotas racionales — diseño

Estado: **aprobado por el usuario en su variante amplia** (2026-11-19). Inventario de origen:
`docs/labs/MATHLAB-HUECOS-TEORICOS.md` §3, filas 1-2. Este documento es el spec; la
implementación se planeará en `writing-plans` tras la revisión del usuario.

## 1. Objetivo y alcance

Cerrar dos huecos del syllabus T1 que el inventario registró «sin implementar»:

1. **Supremo e ínfimo** (`sup_inf`): conjuntos finitos de valores exactos, intervalos
   (abiertos, cerrados, seminfinitos) y sucesiones monótonas dadas por expresión. Devuelve
   `sup`, `inf`, si se alcanzan (`max`/`min`) y la demostración.
2. **Cotas racionales** (`cotas`): justificar desigualdades como `2√2 < π` o `e < 3` sin
   calculadora, encajando cada lado entre fracciones exactas y comparando los intervalos.

**En alcance:** `Fraction` puro en el dominio; constantes √q (q racional positivo), π, e, φ,
γ y ln(q) (q racional positivo); sucesiones `{f(n)}` y uniones finitas de los conjuntos
anteriores; trazas con `latex=` explícito; verificación por segundo camino; gates de
registro, muestra canónica, UI y arquitectura.

**Fuera de alcance:** constantes fuera de la lista; γ derivado en el motor (se
declara de literatura); conjuntos definidos por predicados arbitrarios; demostradores
generales; análisis complejo de cotas; cambios en `symbolic/` (prohibido por
`test_mathlab_arch.py`). No se crearán ejercicios oficiales: no existen para estos ids.

## 2. Arquitectura y archivos

| Archivo | Responsabilidad |
|---|---|
| `src/.../mathlab/cotas_racionales.py` | Enclosures `(lo, hi, lo_strict, hi_strict)` sobre `Fraction`; lemmas: raíz racional, π, e, φ, ln(q), γ declarado; comparación de intervalos |
| `src/.../mathlab/sup_inf.py` | Clasificación de conjuntos (finito / intervalo / sucesión / unión); cálculo de sup e inf; determinación de alcance |
| `src/.../mathlab/calculadoras_cotas_sup_inf.py` | Registro de `cotas` y `sup_inf`; `Trace`, `V.Seal`, `_finalizar`, `@con_discrepancia` |
| `src/.../mathlab/__init__.py` | Import de efectos secundarios del módulo nuevo |
| `src/.../mathlab/pulido.py` (`MUESTRAS`) | Muestra canónica por operación (obligatorio) |
| `src/.../ui/math_lab.py` (`BLOQUES`) | `cotas` y `sup_inf` en «0 · Aritmética y álgebra» |
| `docs/labs/MATH_LAB.md` §8.2 | Filas nuevas en el catálogo de calculadoras |
| `docs/labs/COVERAGE_CATALOG.md` | M-00/M-02: estado y entradas nuevas |
| `docs/labs/MATHLAB_VALIDACION_OFICIAL.md` | Gap de regla 11 declarado para los dos ids nuevos |
| `docs/gates/GATE-MATH-LAB-CERTIFICATION.md` | Recuento 125 → 127 y fecha |

Restricción arquitectónica: los módulos de dominio solo usan stdlib y módulos de `mathlab`
(`mvexpr`, `verify`, `trace`, `dominio`); ni Qt, ni IO, ni librerías externas, aleatoriedad
ni otros labs (`test_mathlab_arch.py`, `test_mathlab_ml0.py`).

## 3. Modelo de datos y reglas exactas

### 3.1 Enclosure

```
Enclosure = (lo: Fraction, hi: Fraction, lo_strict: bool, hi_strict: bool)
```

Todas las cotas son **válidas y rigurosas**: un valor `x` satisface
`(lo < x o lo ≤ x) y (x < hi o x ≤ hi)` según los flags. El ancho se controla con el
parámetro de precisión `Orden` (por defecto 6; `nivel=detallado` permite 12). Ningún float
interviene en el cálculo de las cotas.

### 3.2 Lemmas derivados (todos con `Fraction` y prueba en la traza)

- **√q con q = a/b**: `√(a/b) = √(ab)/b`; si `m² ≤ ab < (m+1)²`, entonces `m/b ≤ √(a/b) < (m+1)/b`, afinable por bisección exacta (`raices._biseca` como patrón).
- **π**: por defecto Arquímedes `223/71 < π < 22/7`; en precisión alta, fórmula de Machin
  `π = 16·atan(1/5) − 4·atan(1/239)` con series alternada y cota de resto geométrica.
- **e**: `e = Σ_{n≥0} 1/n!`; cota inferior por suma parcial `s_N`, superior por
  `s_N + 1/(N!)·(N+1)/N` (cola geométrica). Caso `e < 3` sale de `n! ≥ 2^(n−1)`.
- **φ**: `(1+√5)/2`, con el enclosure de √5.
- **ln(q) para q racional > 0**: `ln q = 2·Σ_{k≥0} ((q−1)/(q+1))^(2k+1)/(2k+1)`,
  con `x=(q−1)/(q+1)`, `|x|<1`; resto acotado por geometría. Cubre `ln 2`.
- **γ**: `5772156649/10^10 < γ < 577215665/10^8`. Es una **cota de literatura declarada**:
  `cotas` emite un `aviso` y el sello indica «cota de literatura, no derivada por el motor».
  No se finge una derivación.

### 3.3 Decisión de una desigualdad

Dados `A op B` con `op ∈ {<, ≤, >, ≥, =, ≠}`:

- `hi(A) < lo(B)` (con strictness correcta) → **demostrada**;
- `lo(A) > hi(B)` (o solapamiento inverso según `op`) → **falsa**;
- en otro caso → `UnsupportedError("UNSUPPORTED: las cotas no deciden …")` con el intervalo
  calculado en el mensaje. Nunca se afirma un resultado no demostrado.

### 3.4 Conjuntos para `sup_inf`

| Forma | Entrada | sup / inf | Alcance |
|---|---|---|---|
| Finito | `{"valores": [...]}` | máx / mín exacto | siempre alcanzados |
| Intervalo | `{"a": expr, "b": expr, "abierto_a": bool, "abierto_b": bool}` | extremo correspondiente | según flags |
| Seminfinito | `{"a": expr, "hasta": "oo"}` o `{"desde":"oo", ...}` | `oo` / extremo | según caso |
| Sucesión | `{"expr": "...", "var": "n", "desde": 1, "orden": "creciente"|"decreciente"|"auto"}` | límite calculado por `C.calcular("limite", …)` | se comprueba resolviendo `f(n)=limite` |
| Unión | `{"union": [formas]}` | máx/mín de los supremos e ínfimos | según la forma componente |

La monotonicidad «auto» se decide comparando `f(n+1)−f(n)` con 0 por el motor; si no se
decide, `UNSUPPORTED`. La pertenencia del límite se comprueba con `resolver` sobre la
ecuación `f(n) = limite` restringida a naturales; si no se decide, se reporta como
«no se decide si se alcanza», no como falso.

## 4. Trazas, sellos y LaTeX

Cada lemma emite `trace.regla(...)` con las fracciones exactas; `trace.metodo(...)` con `why`
obligatorio; un `trace.verificacion(...)` final describe el segundo camino. Los pasos llevan
`latex=` explícito (convención de `PASOS-LATEX-COBERTURA.md`). El sello es `VERIFIED` cuando
la comparación de intervalos y el segundo camino coinciden, `NUMERIC_ONLY` solo si el usuario
pide precisión que depende de la cota de literatura de γ, y `DISCREPANT` si el segundo camino
discrepa. `Resultado.exacto` contiene la cadena de desigualdades legible; `exacto_expr` vacío
porque el objeto es una demostración, no una expresión algebraica.

Segundo camino: en `cotas`, evaluación numérica con `mx.valor_real` (usado solo para verificar
según `mvexpr.py:1436`) comparada con el enclosure; en `sup_inf`, comprobación de que el
candidato es cota y de que cualquier ε racional permite acercarse (para el no alcanzado).

## 5. Entrada pública y errores

`C.calcular(C.Peticion("cotas", {"expr": "2*sqrt(2) < pi"}))`
`C.calcular(C.Peticion("sup_inf", {"valores": ["1/2", "sqrt(2)", "3"]}))`

Errores: `BAD_INPUT` (forma no reconocida, radio negativo, q ≤ 0 en ln), `UNSUPPORTED`
(cotas no deciden, monotonicidad indecisa, γ fuera de la cota declarada, expresión no reconocida),
`DISCREPANT` solo por desacuerdo del segundo camino. Todo mensaje en español y con motivo,
según `mvexpr.py:1925`.

## 6. Pruebas y evidencia (matriz)

| Elemento | Implementación | Supuestos/dominio | Test | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| √q | `cotas_racionales.py` | q racional > 0 | casos exactos + 200 aleatorios deterministas | oráculo `mpmath` en tests | Pendiente |
| π | Arquímedes + Machin | — | `223/71 < π < 22/7`, cota alta vs `mpmath` | `mpmath` en tests | Pendiente |
| e | series + cola | N ≥ 1 | `e < 3`, `2.71828 < e < 2.71829` | `mpmath` en tests | Pendiente |
| φ, ln q, γ | lemmas declarados | q > 0; γ literatura | `φ²=φ+1`, `ln2<1`, aviso de γ | oráculo en tests | Pendiente |
| Decisión | comparación de intervalos | desigualdades del §3.3 | verdadera, falsa, indecisa | tabla de casos a mano | Pendiente |
| sup/inf finito e intervalo | `sup_inf.py` | extremos exactos | abierto/cerrado, seminfinito, unión |otas en tests | Pendiente |
| sup/inf sucesión | límite + alcance | monótona decidible | `{1−1/n}` → sup 1 no alcanzado, inf 0 | SymPy en tests | Pendiente |
| Registro/muestra/UI | ml24, `MUESTRAS`, `BLOQUES` | — | `test_mathlab_ml11`, `_ml12`, `_ui`, `_oraculo`, `_arch` | ejecución local | Pendiente |
| Docs | §8.2, catálogo, gate, CHANGELOG | — | `test_mathlab_docs_contra_motor`, diff review | — | Pendiente |

Comandos previstos: `pytest tests/test_mathlab_cotas* tests/test_mathlab_sup_inf* tests/test_mathlab_ml11.py tests/test_mathlab_contrato_ml12.py tests/test_mathlab_ui.py tests/test_mathlab_oraculo_calculadoras.py tests/test_mathlab_arch.py -q -n 4`, y `pulido.certifica()` (127 operaciones). No se ejecutará suite completa ni CI.

## 7. Regla 11 y límites

No existen ejercicios con solución oficial para `cotas` ni `sup_inf`: se registrará como
**gap declarado** en `MATHLAB_VALIDACION_OFICIAL.md`, sin inventarlos. γ no se deriva en el
motor: su cota se declara con procedencia y aviso. La precisión alta de π y ln(q) aumenta el
coste; se medirá con el perfilador opt-in `ACORE_STARTUP_PROFILE` solo si afecta al arranque.
No se afirma corrección general: los tests validan los casos nombrados y los aleatorios
deterministas.
