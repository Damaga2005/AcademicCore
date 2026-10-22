# Gate: CI-9 ola 9 — los láseres de semiconductor (§9.7)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.4 «conmutación y
opto» ✓), §9.7 (láseres ✓: umbral ✓, balance de portadores y fotones ✓,
`i_th` ✓, eficiencia diferencial ✓ y cavidad de Fabry-Pérot ✓) · Código:
`src/academic_core/domain/engineering/circuits/optoelectronica.py` (ampliado ✓),
`src/academic_core/application/engineering.py`, `src/academic_core/ui/optoelectronica.py`,
`src/academic_core/ui/engineering.py` · Pruebas: `tests/test_circuits_ci9_laser.py` (14).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Cavidad de Fabry-Pérot**: `λ = 2nL/m` ✓ | ✅ | 1,000 µm ✓ |
| **Separación modal** `Δλ = λ²/(2nL)` ✓ | ✅ | 0,476 nm ✓ |
| **Condición de umbral** (ganancia = pérdidas) ✓ | ✅ | `g_th = 159,94 cm⁻¹` ✓ |
| **Balance de portadores** → `i_th` ✓ | ✅ | **15,76 mA** ✓ |
| **Balance de fotones** → eficiencia diferencial ✓ | ✅ | `η_d = 0,6333` ✓ |
| **Pendiente** `dP/dI = η_d·(hc/λ)/q` ✓ | ✅ | 0,785 W/A ✓ |
| **L-I** `P = dP/dI·(I − i_th)` ✓ y el corte bajo umbral ✓ | ✅ | 66,1 mW con 100 mA ✓ y 0 ✓ |
| La UI lo enseña sin recalcular ✓ | ✅ | `LaserPanel` ✓ + botón «Láser…» ✓ |

## 2. Los oráculos (a mano)

Con `n = 3,5`, `L = 300 µm`, `m = 2100`, `R1 = R2 = 0,32`, `α_i = 10 cm⁻¹`,
`Γ = 0,3`, `a = 2,5e-16 cm²`, `N_tr = 1e18 cm⁻³`, `τ = 2 ns`, `η_i = 0,8`,
`w = 2 µm`, `d = 0,2 µm` e `I = 100 mA`:

| Magnitud | Fórmula | Oráculo | Medido |
|---|---|---|---|
| `λ` | `2nL/m` | 1,000 µm ✓ | 1,0000 µm ✓ |
| `Δλ` | `λ²/(2nL)` | 0,476 nm ✓ | 0,4762 nm ✓ |
| `α_m` | `ln(1/(R1R2))/(2L)` | 37,98 cm⁻¹ ✓ | 37,9811 ✓ |
| `g_th` | `(α_i + α_m)/Γ` | 159,94 cm⁻¹ ✓ | 159,9371 ✓ |
| `N_th` | `N_tr + g_th/a` | 1,640e18 cm⁻³ ✓ | 1,6397e18 ✓ |
| `i_th` | `q·V·N_th/τ` | ≈15,8 mA ✓ | 15,763 mA ✓ |
| `η_d` | `η_i·α_m/(α_i+α_m)` | 0,633 ✓ | 0,6333 ✓ |
| `dP/dI` | `η_d·(hc/λ)/q` | 0,785 W/A ✓ | 0,7852 ✓ |
| `P` | `dP/dI·(I − i_th)` | ≈66 mW ✓ | 66,14 mW ✓ |

## 3. Las dos ecuaciones de balance (y qué se resuelve de ellas)

El spec pide «ecuación de balance de portadores y fotones» ✓. Se escriben y se
resuelven **en régimen estacionario** ✓, que es lo que da las magnitudes del
temario ✓:

```
dN/dt = η_i·I/(q·V) − N/τ − v_g·g·S = 0      (portadores ✓)
dS/dt = Γ·v_g·g·S − S/τ_p + Γ·β·N/τ  = 0      (fotones ✓)
```

- **En el umbral** la densidad de fotones tiende a cero ✓ (`S → 0` ✓) y el
  balance de portadores queda `η_i·I/(q·V) = N/τ` ✓ → `i_th = q·V·N_th/τ` ✓,
  que es exactamente la cuenta del módulo ✓.
- **Por encima del umbral** la ganancia queda **fijada** (`g = g_th` ✓) y el
  exceso de corriente se va en fotones ✓: de ahí la **eficiencia diferencial**
  `η_d = η_i·α_m/(α_i + α_m)` ✓ y la pendiente ✓ (un fotón por electrón útil ✓).

**Declarado**: la solución **transitoria** del sistema (`dN/dt`, `dS/dt` ✗) —las
oscilaciones de relajación ✓— **no** se integra ✗: el motor que hay es el de
circuitos ✓ y estos son balances de semiconductores ✓; lo que el §9.7 pide
(umbral, `i_th`, eficiencia y cavidad ✓) sale del régimen estacionario ✓.

## 4. Lo declarado de las unidades

- La **cavidad**, la **anchura** y el **espesor** entran como longitudes ✓ y el
  servicio las lleva a **µm** ✓.
- `α_i` va en **cm⁻¹** ✓, `a` en **cm²** ✓, `N_tr` en **cm⁻³** ✓ y `τ` en
  segundos ✓ — todos como **números** ✓ con la unidad en la etiqueta ✓: el
  registro de unidades del núcleo no tiene esas magnitudes ✗ y no se le añaden
  dimensiones ✗ (misma decisión que en la ola 8 ✓).
- El **volumen activo** sale en cm³ ✓ y `V·N` es **adimensional** ✓ (el número
  de portadores ✓): por eso `i_th = q·(V·N)/τ` ✓ no necesita factores ✗.
- La propagación del error de `λ` a `Δλ` es despreciable ✗ (las dos son
  exactas ✓).

## 5. §9.7 cerrado

Con esta ola quedan hechos **los cinco bloques** del §9.7 ✓:

| Bloque | Ola | Estado |
|---|---|---|
| Heterouniones (`ΔEc`, `ΔEv`, `Vbi`) ✓ | 7 | ✅ |
| LED (`λ`, eficiencias, `R` limitadora ✓) | 7 | ✅ |
| Fotodetectores (responsividad, ruido, NEP ✓) | 8 | ✅ |
| Célula solar (I-V, FF, η ✓) | 8 | ✅ |
| Láseres (umbral, `i_th`, `η_d`, Fabry-Pérot ✓) | 9 | ✅ |

## 6. Lo que sigue de CI-9

- **CI-9.7** en su parte de etapas: `Ri`/`Ro`/`Ai` **por dos caminos** ✓,
  Miller ✓ y los cortes de la respuesta ✓.
- **CI-9.8** (realimentación ✓), **CI-9.9** (filtros y osciladores ✓),
  **CI-9.10** (ruido, referencias, PLL, convertidores ✓) y **CI-9.11** (el
  catálogo CI-AN ✓).

## 7. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_laser.py` (nuevo) | 14 |
| `tests/ -k circuits` | **1497** |

Medido: `pytest tests/ -k circuits` → 1497 ✓ (1483 en el commit anterior ✓ +
14 nuevas ✓).
