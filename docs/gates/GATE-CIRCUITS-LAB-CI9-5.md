# Gate: CI-9 ola 5 — la conmutación por control de carga (CI-9.4)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.4 «conmutación y
opto» ✓), §9.2.2 (conmutación por control de carga ✓), §9.4.1 (conmutación del BJT ✓) ·
Código: `src/academic_core/domain/engineering/circuits/control_carga.py` (nuevo ✓),
`src/academic_core/application/engineering.py`, `src/academic_core/ui/conmutacion.py`
(nuevo ✓), `src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_conmutacion.py` (13).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La ecuación de control de carga `dQ/dt = −Q/τ_F − I_R` resuelta **exactamente** | ✅ | `control_carga.py` ✓ |
| El **tiempo de almacenamiento** `t_s = τ_F·ln(1 + I_F/I_R)` | ✅ | 13,86 ns ✓ |
| El **tiempo de caída** `t_f = ln(2)·R·C_j` (convención del 50 % ✓) | ✅ | 346,6 ps ✓ |
| La solución **paso a paso** (§9.2.2 lo pide ✓) | ✅ | nueve puntos con la carga y la corriente ✓ |
| El **segundo camino** (§4.12 ✓) con el motor de transitorios | ✅ | desviación de 3,1e-15 s ✓ |
| La UI lo enseña sin recalcular | ✅ | `ConmutacionPanel` ✓ + el botón «Conmutación…» ✓ |

## 2. Lo que se comprobó (el oráculo es la conmutación del libro)

Con un diodo de silicio típico (`I_F = 1 mA`, `I_R = 1 mA`, `τ_F = 20 ns`,
`R = 50 Ω`, `C_j = 10 pF`):

- el **tiempo de almacenamiento** sale **13,86 ns** ✓ — el oráculo
  `τ_F·ln(1 + I_F/I_R) = 20 ns·ln 2` ✓ (coincide ✓);
- el **tiempo de caída** sale **346,6 ps** ✓ — el oráculo `ln(2)·50·10 pF` ✓
  (coincide ✓);
- la **solución exacta** cumple la ecuación de control de carga ✓ (se
  comprueba con diferencias finitas ✓) y va de `Q₀ = I_F·τ_F = 20 pC` ✓ hasta
  cero ✓, con la corriente yendo de `I_F − I_R` ✓ a `−I_R` ✓.

## 3. El segundo camino (y cómo se hizo)

La ecuación de control de carga **es** la de un condensador con una fuente de
corriente ✓, así que el **motor de transitorios certificado**
(`mna.transient` ✓) la resuelve sin saber nada de diodos ✓:

- el circuito equivalente usa `C₀ = Q₀` F (la carga como tensión ✓, con 1 V
  iniciales ✓) y `R₁ = τ_F/C₀ = 1/I_F` Ω ✓ → las magnitudes del circuito son
  de orden uno ✓ (con un condensador de 1 F el motor de Newton no converge ✗:
  se probó y se midió ✓);
- el motor marcha a **paso fijo** (su modo de verificación ✓) con
  `h = tstop/400` ✓ y un `tstop` de tres cifras ✓ — la convención del §8 ✓
  (si el `tstop` no cae en un múltiplo exacto del paso, queda un paso
  residual degenerado y el motor aborta ✗: se vio y se corrigió ✓);
- el `t_s` del motor difiere del exacto en **3,1e-15 s** ✓ (una parte
  relativa de 2,2e-7 ✓) y la desviación máxima de la carga es **2,5e-7** ✓
  (el error de truncamiento del método TR ✓).

## 4. Limpieza

- La primera versión representaba la carga en un condensador de 1 F ✗ → con
  un capacitor de 2e-11 F el motor de Newton divergía ✗ (se midió ✓) → el
  escalado se rehízo para que las tensiones sean de orden uno ✓.
- El `tstop` con muchas cifras ✗ dejaba un paso residual ✗ y el motor
  terminaba en `DIVERGED` ✗ → ahora se redondea a tres cifras ✓ (§8 ✓).
- Los datos inválidos (una corriente cero ✓, un tiempo de vida negativo ✓,
  una unidad imposible ✓) se **declaran** (`EntradaInvalida` ✓ /
  `INVALID_INPUT` ✓), no se aproximan ✓.

## 5. Lo que sigue de CI-9.4

- Los **tiempos del transistor** (td, tr, ts, tf por control de carga ✓,
  §9.4.1 ✓).
- Los **dispositivos optoelectrónicos** (§9.7 ✓: heterounión ✓, fotodiodo ✓,
  fototransistor ✓, LED ✓, celda solar ✓).

Y de CI-9 en general: **CI-9.8** (realimentación ✓), **CI-9.9** (filtros y
osciladores ✓), **CI-9.10** (ruido, referencias, PLL, convertidores ✓) y
**CI-9.11** (el catálogo CI-AN ✓), más el resto de **CI-9.7** (Ri/Ro/Ai por
dos caminos ✓, Miller ✓, cortes ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_conmutacion.py` (nuevo) | 13 |
| `tests/ -k circuits` | **1441** |

Medido: `pytest tests/ -k circuits` → 1441 ✓ (1428 en el commit anterior ✓ +
13 nuevas ✓).
