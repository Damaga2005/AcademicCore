# Gate: CI-9 ola 7 — materiales optoelectrónicos y LED (§9.7)

Fecha: 2026-10-22 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.4 «conmutación y
opto» ✓), §9.7 (dispositivos optoelectrónicos ✓: heterouniones ✓ y LED ✓) · Código:
`src/academic_core/domain/engineering/circuits/optoelectronica.py` (nuevo ✓),
`src/academic_core/application/engineering.py`, `src/academic_core/ui/optoelectronica.py`
(nuevo ✓), `src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_optoelectronica.py` (17).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Heterounión**: `ΔEc`, `ΔEv` por la regla de Anderson ✓ | ✅ | 0,33 eV ✓ y 0,044 eV ✓ (AlGaAs/GaAs ✓) |
| **`Vbi`** de la unión ✓ | ✅ | 1,728 V ✓ (homounión: 0,72 V ✓) |
| La **comprobación de rango** que pide el §9.7 ✓ (`ΔEc+ΔEv=ΔEg` ✓) | ✅ | residuo **exactamente 0** ✓ |
| **LED**: `λ[µm] = 1,24/Eg[eV]` ✓ | ✅ | Si 1,107 µm ✓ GaAs 0,871 µm ✓ GaN 0,459 µm ✓ |
| **Eficiencias** cuántica interna y externa ✓ | ✅ | 0,9091 ✓ y 0,2273 ✓ |
| **I-V del diodo** y **resistencia limitadora** ✓ | ✅ / declarado | `R = (Vs−V_F)/I_F` ✓ (la I-V, por el motor del diodo ✓) |
| **Potencia óptica** ✓ | ✅ | 6,47 mW ✓ con 20 mA ✓ |
| La UI lo enseña sin recalcular ✓ | ✅ | `HeterounionPanel` ✓ + `LedPanel` ✓ + dos botones ✓ |

## 2. El hueco declarado (y por qué no se duplica nada)

Se buscó antes de escribir ✓: el laboratorio **no tenía** optoelectrónica ✗
(`calc_dispositivos.py` llega al JFET y a la térmica ✓; `optoelectronica` no
existía en ningún paquete ✓). Tampoco hay constantes físicas en el dominio ✗
(las de Planck, la luz y la carga sólo aparecían dentro de calculadoras del
catálogo CI-8 ✓). Por eso:

- las **constantes** entran con su valor **exacto** de CODATA 2018 ✓
  (`H_PLANCK`, `C_LUZ`, `Q_ELECTRON`, `K_BOLTZMANN` ✓) — las tres primeras son
  exactas por definición del SI ✓ — y `hc/q` se **deriva** ✓
  (`LAMBDA_UM_EV = 1,239841984…` ✓);
- el **1,24** del libro **no** se escribe a mano ✓: se comprueba que es esa
  constante redondeada a tres cifras ✓ (desviación **1,3e-4** ✓, declarada ✓);
- la **I-V del diodo** no se reimplementa ✗: la resuelve el motor certificado
  del diodo ✓ (CI-9 ola 3 ✓) con la `R` limitadora que sale de esta cuenta ✓.

## 3. Los oráculos (a mano, contra el libro)

| Magnitud | Fórmula | Oráculo | Medido |
|---|---|---|---|
| λ del Si | `hc/(q·Eg)` | 1,1070 µm ✓ | 1,1070 µm ✓ |
| λ del GaAs | idem | 0,8707 µm ✓ | 0,8707 µm ✓ |
| λ del GaN (azul) | idem | 0,4592 µm ✓ | 0,4592 µm ✓ |
| ΔEc (AlGaAs/GaAs) | `|χ1 − χ2|` | 0,33 eV ✓ | 0,33 eV ✓ |
| ΔEv | `|(χ1+Eg1) − (χ2+Eg2)|` | 0,044 eV ✓ | 0,044 eV ✓ |
| ΔEg | `|Eg1 − Eg2|` | 0,374 eV ✓ | 0,374 eV ✓ |
| `ΔEc+ΔEv−ΔEg` | la comprobación del §9.7 ✓ | 0 ✓ | **0** ✓ |
| `Vbi` (homounión) | `Eg − δ1 − δ2` | 0,72 V ✓ | 0,72 V ✓ |
| `Vbi` (heterounión) | `Eg1 − (χ1−χ2) − δ1 − δ2` | 1,728 V ✓ | 1,728 V ✓ |
| `η_int` | `τ_nr/(τ_r+τ_nr)` | 0,9091 ✓ | 0,9091 ✓ |
| `η_ext` | `η_int·extracción` | 0,2273 ✓ | 0,2273 ✓ |
| `P` | `η_ext·(I_F/q)·Eg` | 6,47 mW ✓ | 6,47 mW ✓ |
| `R` | `(Vs−V_F)/I_F` | 150 Ω ✓ | 150 Ω ✓ |

## 4. Las decisiones de signo (y la comprobación que las cierra)

La regla de Anderson da los saltos **con signo** ✓ y el signo depende del orden
de los materiales ✓ — lo que hace fácil equivocarse ✓ (la primera versión daba
`ΔEc = −0,33` ✓ y `ΔEv = 0,704` ✗: se vio en el humo ✓). Por eso el módulo:

- da los saltos en **magnitud** ✓ (`|χ1−χ2|` ✓, `|(χ1+Eg1)−(χ2+Eg2)|` ✓),
  declarando la convención en el resultado ✓;
- **rechaza** el par de materiales que **no reparte el gap** entre las dos
  bandas ✓ (si los dos saltos van en el mismo sentido, `ΔEc+ΔEv ≠ ΔEg` ✓ →
  `EntradaInvalida` ✓): el spec pide «comprobación de rango» ✓ y aquí es una
  puerta, no un número que se imprime ✓;
- el potencial interno usa el desnivel **con signo** ✓ (`χ1−χ2` ✓), porque ahí
  sí importa qué material es el de tipo p ✓: en la homounión se reduce a
  `Eg − δ1 − δ2` ✓ (la prueba lo fija ✓).

## 5. Lo que sigue de §9.7

- Los **fotodetectores** (fotodiodo PIN/APD ✓: responsividad ✓, corriente de
  oscuridad ✓, ruido shot y térmico ✓, NEP ✓, `ISC`/`VOC` ✓) y la **célula
  solar** (I-V ✓, factor de forma ✓, eficiencia ✓).
- Los **láseres** (condición de umbral ✓, balance de portadores y fotones ✓,
  `i_th` ✓, eficiencia diferencial ✓, cavidad de Fabry-Pérot ✓).

Y de CI-9 en general: **CI-9.8** (realimentación ✓), **CI-9.9** (filtros y
osciladores ✓), **CI-9.10** (ruido, referencias, PLL, convertidores ✓) y
**CI-9.11** (el catálogo CI-AN ✓), más el resto de **CI-9.7** (Ri/Ro/Ai por dos
caminos ✓, Miller ✓, cortes ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_optoelectronica.py` (nuevo) | 17 |
| `tests/ -k circuits` | **1470** |

Medido: `pytest tests/ -k circuits` → 1470 ✓ (1453 en el commit anterior ✓ +
17 nuevas ✓).
