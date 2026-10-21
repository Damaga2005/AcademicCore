# Gate: CI-2 — el barrido con rupturas y el caso de la red-L

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.6 (punto 7: la
característica de transferencia `vo(vi)`), §11.6d (la red-L) · Código:
`src/academic_core/domain/engineering/circuits/tramos.py`,
`…/circuits/examenes.py` · Pruebas:
`tests/test_circuits_ci2_barrido.py` (7), `tests/test_circuits_ci2_examenes.py` (4).

Los seis **casos de examen ausentes** que el gate de cierre dejó nombrados se
atacan aquí: dos entran ✓ y los otros cuatro se quedan **nombrados** con el
motivo exacto ✓.

## 1. Veredicto

| Caso ausente | Estado | Qué se hizo |
|---|---|---|
| Adaptación stub/doble-stub/**red-L** | ✅ **la red-L entra** | El motor de RF (`rf/matching.lc_match` ✓) ya existía; faltaba el **caso de examen** con el ejemplo verificado del spec (§11.6d ✓) → `E-RF-04` ✓ |
| Final CCE 2023-24 P2: `vo(vi)` por diodos (barrido con rupturas) | ✅ **el motor entra** (el enunciado sigue sin transcribir) | `circuits/tramos.py::barrido_caracteristica` ✓: el barrido con detección de rupturas que pide §4.6 ✓ |
| MOS con carga activa y par diferencial | ⏸ | modelos de **CI-9** ✓ |
| Filtros activos Sallen-Key y Wien | ⏸ | modelos de **CI-9** ✓ |
| Respuesta en frecuencia con ruido gráfico | ⏸ | dibujo de **CI-4/CI-7** ✓ |
| Rectificador con rizado y THD | ⏸ | el THD es un **análisis nuevo** ✓ |

## 2. El barrido con rupturas (§4.6, punto 7)

El spec lo pide así: «**barrido en `vi` con detección de puntos de ruptura** […]
Salida: tabla `intervalo de vi → estado de cada elemento → vo(vi)`».

`barrido_caracteristica(circuito, modelos, ref_entrada, ref_salida, valores)`
hace ✓:

1. para cada valor de la fuente, resuelve el **estado a tramos** con
   `solve_piecewise` ✓ (el motor ya existente ✓) y lee la salida ✓;
2. detecta los **puntos de ruptura** —donde el estado de un diodo cambia ✓— y
   los **localiza por bisección** ✓ (60 iteraciones ✓ → precisión de `1e-19`
   ✓);
3. devuelve la tabla `intervalo de vi → estado → vo(vi)` ✓
   (`SolucionBarrido.intervalos` ✓).

**Ejemplo verificado** (generador de corriente `I1`, diodo `D1` con `Vγ = 0,7 V`
en paralelo con `R1 = 1 kΩ` ✓):

| `vi` | `vo` | corriente del diodo | estado |
|---|---|---|---|
| −1 mA | −1 V | 0 | OFF ✓ |
| 0 | 0 | 0 | OFF ✓ |
| 0,5 mA | 0,5 V | 0 | OFF ✓ |
| 2 mA | **0,7 V** | **1,3 mA** | ON ✓ |

Y la **ruptura** en `vi = 0,7 mA` ✓ — que es exactamente donde la corriente
del diodo cruza cero ✓ (`vo = Vγ` ✓ → la resistencia se lleva toda la
corriente ✓ → `vi = Vγ/R` ✓).

**Lo que se declara**: el spec pide el punto de ruptura **simbólico** (el valor
de `vi` donde la condición pasa a igualdad ✓); aquí se localiza **numéricamente**
✓, con la tolerancia de la bisección ✓, y el propio resultado lo dice ✓.

## 3. El caso de examen de la red-L

El motor `rf/matching.lc_match` (F8) ya resolvía la red-L ✓; faltaba el
**caso** ✓. El spec §11.6d tiene un ejemplo numérico verificado ✓
(`Z_L = 15 − j10 Ω`, `Z₀ = 50 Ω` → `X_t = ±22,91 Ω` ✓) y el caso nuevo
`E-RF-04` lo ejecuta ✓: el motor da `22,91 Ω` ✓ (con la tolerancia del
spec ✓, 1e-2 ✓).

## 4. Lo que sigue nombrado

La lista `AUSENTES` de `circuits/examenes.py` ✓ sigue nombrando los cuatro
casos que necesitan motores de otras fases ✓ (CI-9, CI-4/CI-7, CI-10.1 y el
THD ✓), y ahora dice **qué falta exactamente** en cada uno ✓ — incluido que el
barrido con rupturas **ya existe** ✓ y lo que falta es transcribir el
enunciado del examen ✓ (no se inventa un examen que no está ✗).

## 5. Las pruebas

`tests/test_circuits_ci2_barrido.py` (7) ✓ con oráculos **a mano** ✓:
`vo = 0,7 V` con 2 mA ✓, la corriente del diodo `1,3 mA` ✓, la ruptura en
`0,7 mA = Vγ/R` ✓, el estado OFF/ON según el signo ✓ y la tabla de intervalos ✓.
`tests/test_circuits_ci2_examenes.py` ✓ sigue verde con el caso nuevo ✓
(23 casos dorados ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci2_barrido.py` (nuevo) | 7 |
| `tests/ -k circuits` | 1300 |
