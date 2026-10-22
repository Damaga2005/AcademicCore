# Gate: CI-9 ola 10 — la realimentación negativa (§10.7)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.8 «realimentación
y estabilidad» ✓) y §10.7 (realimentación ✓: cuatro topologías ✓, `Af = A/(1+Aβ)` ✓,
desensibilización ✓, reducción de distorsión y ruido ✓, impedancias ✓ y ancho de
banda ✓) · Código: `src/academic_core/domain/engineering/circuits/realimentacion.py`
(nuevo ✓), `src/academic_core/application/engineering.py`,
`src/academic_core/ui/realimentacion.py` (nuevo ✓), `src/academic_core/ui/engineering.py`
· Pruebas: `tests/test_circuits_ci9_realimentacion.py` (15).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Cuatro topologías** clasificadas por muestreo y mezcla ✓ | ✅ | las cuatro combinaciones ✓ |
| **Justificación del recorrido del lazo** ✓ | ✅ | tensión ⇔ paralelo; corriente ⇔ serie ✓ |
| **`T = Aβ`** y **`Af = A/(1+T)`** ✓ | ✅ | `T = 1000` ✓, `Af = 99,9001` ✓ |
| **Error frente a `1/β`** ✓ | ✅ | 0,0999 % ✓ (el spec dice 0,1 % ✓) |
| **Desensibilización** `1/(1+T)` ✓ | ✅ | 9,990e-4 ✓ |
| **Distorsión y ruido interno** por el mismo factor ✓ | ✅ | mismo `1/(1+T)` ✓ |
| **Impedancias** `×(1+T)` / `÷(1+T)` por topología ✓ | ✅ | 4/4 contra el oráculo ✓ |
| **Ancho de banda** `×(1+T)` ✓ | ✅ | 10 kHz → 10,01 MHz ✓ |
| La UI lo enseña sin recalcular ✓ | ✅ | `RealimentacionPanel` ✓ + botón «Realimentación…» ✓ |

## 2. Los oráculos (a mano)

Con `A = 10⁵` ✓, `β = 0,01` ✓, `Ri = 10 kΩ` ✓, `Ro = 1 kΩ` ✓ y `BW = 10 kHz` ✓:

| Magnitud | Fórmula | Oráculo | Medido |
|---|---|---|---|
| `T` | `Aβ` | 1000 ✓ | 1000 ✓ |
| `Af` | `A/(1+T)` | 99,90 ✓ | 99,90009990 ✓ |
| `1/β` | — | 100 ✓ | 100 ✓ |
| error | `\|Af − 1/β\|/\|1/β\|` | 0,1 % ✓ | 0,0999 % ✓ |
| `1/(1+T)` | — | 1/1001 = 9,990e-4 ✓ | 9,990e-4 ✓ |
| `Rif` (serie-paralelo) | `Ri·(1+T)` | 10,01 MΩ ✓ | 10 010 000 Ω ✓ |
| `Rof` (serie-paralelo) | `Ro/(1+T)` | 0,999 Ω ✓ | 0,999000999 Ω ✓ |
| `BWf` | `BW·(1+T)` | 10,01 MHz ✓ | 10 010 000 Hz ✓ |

Las cuatro topologías con el mismo lazo (`1+T = 1001` ✓):

| Topología | `Rif` ✓ | `Rof` ✓ |
|---|---|---|
| serie-paralelo (tensión-tensión) | `Ri·1001` = 10 010 000 Ω | `Ro/1001` = 0,999 Ω |
| paralelo-paralelo (transresistencia) | `Ri/1001` = 9,99 Ω | `Ro/1001` = 0,999 Ω |
| serie-serie (transconductancia) | `Ri·1001` = 10 010 000 Ω | `Ro·1001` = 1 001 000 Ω |
| paralelo-serie (corriente-corriente) | `Ri/1001` = 9,99 Ω | `Ro·1001` = 1 001 000 Ω |

## 3. Por qué el nombre del temario lleva el muestreo «al revés»

«serie-**paralelo**» ✓ = mezcla **serie** ✓ en la entrada y muestreo de **tensión**
✓ en la salida ✓: la tensión se toma **en paralelo** con la carga ✓. «serie-serie»
✓ = la **corriente** se toma **en serie** con ella ✓. El clasificador traduce
`muestreo` (`tension`/`corriente` ✓) a esa forma de conexión ✓ — es la única
conversión de nombres del módulo ✓ y está documentada en el código ✓.

## 4. Qué se declara fuera de esta ola

- **Construir `A′` con la carga de β** ✓ y **contrastarlo contra el MNA del
  circuito completo** ✓ (tolerancia 5 % por la carga de β ✓ o 1e-9 en exacto ✓):
  necesita resolver la red ✓ y va en su propia ola ✓.
- El **flujograma con la regla de Mason** ✓ y la **fórmula de Blackman** ✓
  (`Z = Z0·(1+Tsc)/(1+Toc)` ✓): dependen de la red resuelta ✓.
- **§10.8** (Routh ✓, LGR ✓, márgenes ✓, compensación ✓): el motor `control/` ya
  los tiene certificados ✓ (CI-12.1/CI-12.2 ✓) y se conectan en la ola siguiente ✓.

## 5. Guardas

- `Aβ > 0` ✓ (realimentación negativa ✓): con `Aβ ≤ 0` ✓ → `EntradaInvalida` ✓.
- `A = 0` o `β = 0` → `EntradaInvalida` ✓ (no hay lazo ✓).
- Mezcla o muestreo desconocidos → `EntradaInvalida` ✓.
- Impedancias o BW ≤ 0 → `EntradaInvalida` ✓; omitidos → `None` ✓ (no se inventan ✓).

## 6. Pruebas

`tests/test_circuits_ci9_realimentacion.py`: **15/15** ✓ — clasificación (3) ✓,
ecuaciones y ejemplo (3) ✓, guardas (1) ✓, impedancias y BW (4) ✓, servicio (2) ✓,
UI (3) ✓.
