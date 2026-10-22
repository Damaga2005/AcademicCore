# Gate: CI-9 ola 8 — fotodetectores y célula solar (§9.7)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.4 «conmutación y
opto» ✓), §9.7 (fotodetectores ✓ y célula solar ✓) · Código:
`src/academic_core/domain/engineering/circuits/optoelectronica.py` (ampliado ✓),
`src/academic_core/application/engineering.py`, `src/academic_core/ui/optoelectronica.py`,
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_fotodetectores.py` (13).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Responsividad** `R = η·λ/1,24 A/W` ✓ | ✅ | 0,5485 A/W ✓ (Si a 850 nm ✓) |
| **APD** con ganancia `M` ✓ | ✅ | 54,85 A/W ✓ con `M = 100` ✓ |
| **Fotodiodo en cortocircuito** `ISC = R·P` ✓ | ✅ | 0,548 mA ✓ |
| **Fotodiodo en abierto** `VOC = VT·ln(1+IL/IS)` ✓ | ✅ | 0,3416 V ✓ |
| **Corriente de oscuridad** (declarada ✓) | ✅ | es la `IS` que entra ✓ |
| **Ruido shot** `raiz(2qIB)` ✓ y **térmico** `raiz(4kTB/R)` ✓ | ✅ | 5,66e-10 A ✓ y 4,07e-9 A ✓ |
| **NEP** `i_n/R` ✓ | ✅ | 1,03e-12 W/√Hz ✓ |
| **Célula solar**: I-V ✓, **FF** ✓ y **η** ✓ | ✅ | FF 0,7866 ✓ y η 13,65 % ✓ |
| El **segundo camino** del FF (Green ✓) | ✅ | desviación **9,5e-5** ✓ |
| La UI lo enseña sin recalcular ✓ | ✅ | `FotodetectorPanel` ✓ + `CelulaSolarPanel` ✓ |

## 2. Los oráculos (a mano, contra el libro)

| Magnitud | Fórmula | Oráculo | Medido |
|---|---|---|---|
| `R` (Si, 850 nm, η 0,8) | `η·λ[µm]/1,24` | 0,548 A/W ✓ | 0,5485 A/W ✓ |
| `ISC` con 1 mW | `R·P` | 0,548 mA ✓ | 0,5485 mA ✓ |
| `VOC` con `IS = 1 nA` | `VT·ln(1+IL/IS)` | ≈0,34 V ✓ | 0,3416 V ✓ |
| ruido shot (1 µA, 1 MHz) | `raiz(2qIB)` | 5,66e-10 A ✓ | 5,6607e-10 A ✓ |
| ruido térmico (1 kΩ, 1 MHz) | `raiz(4kTB/R)` | 4,07e-9 A ✓ | 4,0704e-9 A ✓ |
| `NEP` | `i_n/R` | ≈1e-12 W/√Hz ✓ | 1,029e-12 ✓ |
| `VOC` de la célula | `n·VT·ln(1+IL/IS)` | 0,579 V ✓ | 0,5786 V ✓ |
| `P_mpp` | `V_mpp·I_mpp` | 13,7 mW ✓ | 13,653 mW ✓ |
| `FF` | `P_mpp/(ISC·VOC)` | 0,79 ✓ | 0,7866 ✓ |
| `FF` (Green ✓) | `(v_oc − ln(v_oc+0,72))/(v_oc+1)` | 0,787 ✓ | 0,7866 ✓ |
| `η` | `P_mpp/(100 mW/cm²·1 cm²)` | 13,7 % ✓ | 13,65 % ✓ |

## 3. El punto de máxima potencia, sin coma flotante

El MPP es la raíz de `dP/dV = I + V·dI/dV = 0` ✓, una ecuación **trascendente**
✗ — no tiene forma cerrada ✓. Se resuelve por **bisección** en `Decimal` ✓:

- la derivada es **positiva** en `V = 0` ✓ (vale `IL` ✓) y **negativa** en
  `VOC` ✓ (vale `−VOC·IS/(nVT)·exp(VOC/nVT)` ✓): la raíz está dentro del
  intervalo ✓ y la bisección **no puede escaparse** ✗;
- 200 iteraciones como máximo ✓ y se para cuando el intervalo baja de
  `1e-30·V` ✓ (el redondeo del contexto ✓, declarado ✓);
- **sin `float`** ✗: la exponencial es la **certificada** de `control.response`
  ✓ (`_exp` ✓), como en la ola 6 ✓.

El **segundo camino** es la fórmula de **Green** ✓ — empírica ✓, independiente
del MPP ✓ — y coincide con el FF exacto al **9,5e-5** ✓: dos caminos, como pide
el §4.12 ✓. La prueba comprueba además que `P(V_mpp)` supera a sus dos vecinos
✓ (no se queda en un borde ✓).

## 4. Lo declarado

- **La superficie y la irradiancia van como números** ✓ (cm² ✓ y mW/cm² ✓): el
  registro de unidades **no tiene** superficie ni densidad de potencia ✗ y no
  se le inventan dimensiones nuevas ✗ (sería un cambio del núcleo de unidades ✓
  ajeno a esta ola ✓). Se dice en la etiqueta del formulario ✓ y en el
  docstring del servicio ✓.
- **La corriente de oscuridad no se modela** ✗: es la `IS` del diodo que entra
  ✓ (dato del fabricante ✓, declarado ✓).
- **Sin resistencias parásitas** ✓ (`Rs` y `Rsh` ✗): la I-V es la del diodo
  ideal ✓ + la iluminación ✓, declarado en el `ASSUME` de la traza ✓.
- El **voltaje térmico** de la célula es el de **300 K** ✓ (declarado ✓): la
  dependencia con la temperatura del `IS` ✗ no se modela ✗.

## 5. Lo que sigue de §9.7

- Los **láseres**: la condición de umbral ✓ (ganancia = pérdidas ✓), el
  balance de portadores y fotones ✓, `i_th` ✓, la eficiencia diferencial ✓ y
  la cavidad de Fabry-Pérot ✓ (`λ = 2nL/m` ✓ y `Δλ = λ²/(2nL)` ✓).

Y de CI-9 en general: **CI-9.8** (realimentación ✓), **CI-9.9** (filtros y
osciladores ✓), **CI-9.10** (ruido, referencias, PLL, convertidores ✓) y
**CI-9.11** (el catálogo CI-AN ✓), más el resto de **CI-9.7** (Ri/Ro/Ai por dos
caminos ✓, Miller ✓, cortes ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_fotodetectores.py` (nuevo) | 13 |
| `tests/ -k circuits` | **1483** |

Medido: `pytest tests/ -k circuits` → 1483 ✓ (1470 en el commit anterior ✓ +
13 nuevas ✓).
