# Gate: CI-2 — los límites del MNA simbólico, atacados

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §3 (fase CI-2), §4.11,
§4.12 · Código: `src/academic_core/domain/engineering/circuits/mna_simbolico.py`
· Pruebas: `tests/test_circuits_mna_simbolico_limites.py` (8).

El gate de cierre de CI-2 (`GATE-CIRCUITS-LAB-CI2-CIERRE.md`) dejó **cuatro
límites declarados**. Este gate los **ataca**: dos se cierran, dos se
**justifican con medición** (no se pueden cerrar sin trabajo de otras fases,
y se dice exactamente por qué).

## 1. Veredicto

| Límite declarado | Estado | Qué se hizo |
|---|---|---|
| **La expresión puede no ser mínima** (sin GCD polinómico) | ✅ **cerrado** | La razón se **normaliza**: contenido entero, MCD en `s` (cuando no hay símbolos libres) y forma **mónica** del denominador (con símbolos libres). La misma razón se escribe siempre igual ✓ |
| **El determinante por cofactores es `n!`** | ✅ **mejorado y medido** | La expansión elige la **línea más dispersa** (la matriz del MNA es dispersa ✓). El tope de 8 incógnitas **se mantiene**, y ahora está **medido**: 10 incógnitas = 14 s (inservible) ✓ |
| **No lineales fuera del MNA simbólico** | ⏸ **de otra fase** | El MNA simbólico **ya cubre** el circuito incremental (R, L, C y dependientes ✓); lo que falta es un constructor de circuito incremental **sin excitación de alterna** — hoy vive dentro del análisis de AC → **CI-9** |
| **Sin dibujo del transformador en el simbólico** | ⏸ **de otra fase** | El `T` son **dos incógnitas de rama**: no es una admitancia y el grafo simbólico no puede dibujarlo sin las ecuaciones de rama → **CI-3** |
| **Los 6 casos de examen ausentes** | ⏸ **de otras fases** | Nombrados en `AUSENTES` → CI-13, CI-9, CI-4/CI-7, RF ✓ |

## 2. El límite cerrado: la forma canónica

El límite decía: *«`Z = 10/n1²` puede escribirse `1/(1/10·n1·n1)`; correcta y
evaluable, se declara que no es canónica»*. Ahora la razón se **normaliza** en
tres pasos ✓:

1. **El contenido entero** (siempre ✓): el MCD de los coeficientes se cancela
   en los dos lados a la vez, de modo que la razón no cambia ✓.
2. **El MCD en `s`** (cuando **no hay símbolos libres** ✓): entonces los
   coeficientes son racionales y el MCD es exacto (Euclides sobre `Q[s]` ✓) —
   así un factor `(s+1)` común se cancela ✓. Con símbolos libres el factor
   polinómico en `s` **no** se cancela y se declara ✓ (el MCD multivariable no
   existe en el repo: `mathlab` solo tiene el univariable, y privado ✓).
3. **La forma mónica** del denominador (con símbolos libres ✓): el coeficiente
   principal del denominador a 1 ✓. Es lo que fija la unidad racional que el
   contenido entero no fija ✓ — y lo que hace que `10/n1²` y `1/(1/10·n1²)`
   se escriban **igual** ✓.

El **orden** importa ✓: la forma mónica va **antes** del recorte del monomio
común ✓; al revés, las dos formas acababan en textos distintos (`10/1` frente
a `10/n1²` ✗).

## 3. El límite medido: el determinante

La expansión por cofactores cuesta `n!` ✓. La matriz del MNA es **dispersa**
(cada elemento aporta dos términos ✓), así que ahora la expansión elige la
fila o la columna **más dispersa** ✓ y el coste baja al producto de las
dispersidades ✓.

**Medición** (malla completa de resistencias, todos los valores numéricos ✓):

| nodos | incógnitas | antes | ahora |
|---|---|---|---|
| 4 | 4 | ✓ | 0,01 s ✓ |
| 6 | 6 | ✓ | 0,02 s ✓ |
| 8 | 8 | ✓ | 0,24 s ✓ |
| 10 | 10 | — | **14 s** ✗ |
| 12 | 12 | — | 24 min ✗✗ |

→ El tope de **8 incógnitas se mantiene** ✓, y ahora está **justificado con
medida** ✓: a 10 incógnitas el cálculo tarda 14 s, que en la UI es
inservible ✓. Se declara `LIMIT_EXCEEDED` en vez de colgarse ✓ (que es lo que
ya hacía ✓).

## 4. Lo que queda, y por qué

- **Los no lineales**: el MNA simbólico cubre R, L, C, V, I y las fuentes
  dependientes ✓ — es decir, cubre un circuito **lineal** ✓, y el **modelo
  incremental** de un diodo o un transistor es lineal ✓. Lo que falta no es la
  aritmética ✗: es un constructor de circuito incremental **reutilizable**,
  que hoy vive dentro del análisis de alterna (`ac.small_signal`, F8) y no se
  puede llamar sin excitación de alterna ✓ → trabajo de **CI-9** ✓.
- **El transformador en el dibujo simbólico**: el `T` son dos incógnitas de
  rama ✓; el grafo simbólico (`grafo_simbolico`) se deriva del transformado
  en `s` ✓, donde cada elemento es una admitancia ✓ → para el `T` harían falta
  las ecuaciones de rama → trabajo de **CI-3** ✓.
- **Los 6 casos de examen ausentes**: nombrados ✓ → CI-13 (el barrido con
  rupturas ✓), CI-9 (el MOS en par diferencial ✓, los filtros Sallen-Key y
  Wien ✓), CI-4/CI-7 (el ruido gráfico ✓), RF (la adaptación ✓) y la
  simulación (el THD ✓).

## 5. Las pruebas

`tests/test_circuits_mna_simbolico_limites.py` (8) ✓:

- **El determinante**: contra un **oráculo independiente** — la expansión
  ingenua por la primera fila ✓ — sobre matrices dispersas de tamaño 2 a 6 ✓;
  si los dos no coinciden, se declara ✓.
- **La forma canónica**: las dos escrituras de la misma razón dan el mismo
  texto ✓ y el mismo valor ✓; el contenido entero se cancela ✓; el MCD en `s`
  es `(s+1)` para `(1+s)` y `(1+s)²` ✓ y `1` para dos coprimos ✓.
- **Sin regresión**: el puente y la `H(s)` del no divisor siguen dando su
  razón exacta y contrastada ✓ (74 pruebas previas en verde ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_mna_simbolico_limites.py` (nuevo) | 8 |
| `tests/test_circuits_mna_simbolico.py` + `_dependientes` + `_transformador` + `test_circuits_simbolico.py` | 74 |
| `tests/ -k circuits` | 1283 |
