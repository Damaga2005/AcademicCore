# Gate: CI-7 ola 9 — la regla de Mason en la vista (CI-CT-15)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («diagrama de
bloques») y §13.3.2 (CI-CT-15) · Código:
`src/academic_core/application/engineering.py`, `src/academic_core/ui/mason.py`
(nuevo), `src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci7_mason.py` (6).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La regla de Mason se enseña | ✅ | `ui/mason.py`: los caminos directos, los lazos y `T = Σ P_k·Δ_k / Δ` ✅ |
| El dominio **no se toca** | ✅ | `circuits.diagrama_bloques.mason_terminos` ya enumeraba los términos ✅ |
| Conectado | ✅ | el botón «Regla de Mason…» del panel de ingeniería ✅ |
| Con **segundo camino** | ✅ | `verifica_mason` contrasta Mason con Cramer en varios `s` reales ✅ |

## 2. El hallazgo

El dominio **ya tenía** la enumeración literal de Mason ✅ (`mason_terminos` ✅:
caminos ✅, lazos ✅, cofactores ✅, `Δ` ✅ y el numerador ✅, con `verifica_mason` ✅
como segundo camino contra Cramer ✅) — pero **ninguna vista la enseñaba** ✅, y el
spec daba el **CI-CT-15** (Mason orientado a control ✅) por pendiente en
CI-12.1 ✅.  Esta ola no escribe un motor nuevo ✅: **conecta el que hay** ✅.

## 3. Lo que se ve

La tabla de **caminos directos** ✅ (sus nudos ✅, su ganancia ✅ y su cofactor
`Δ_k` ✅), la de **lazos** ✅ (sus nudos y su ganancia ✅) y el resultado
`Δ`, `numerador` y `T` ✅.

El oráculo del test es el **segundo camino del propio dominio** ✅:
`verifica_mason` contrasta la función de Mason con la de Cramer en varios `s`
reales ✅, con aritmética exacta ✅ — si no coincidieran, no se enseñaría ✅.

## 4. Lo que queda de CI-7

- Los instrumentos: **generador**, **analizador de espectro** y **trazador** ✅.
- Los gráficos: **lugar de raíces**, **diagrama polo-cero**, **diagrama de ojo**,
  **espectro** y **parámetros S** ✅ — el núcleo ya los soporta ✅.
- Las **asíntotas superpuestas** del Bode ✅ (las tiene que dar el servicio ✅).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_mason.py` (nuevo) | 6 |
| `tests/ -k circuits` | 1377 |
