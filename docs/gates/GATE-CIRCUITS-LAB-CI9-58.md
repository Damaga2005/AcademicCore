# Gate: CI-9 — nº 2 y 4, Hartley y Pierce con GP frente a un shooting propio

Fecha: 2026-10-31 · Rama: `claude/ci9-54-shooting-log0`. Sigue a CI9-56 §7 y CI9-57. Linux, Python 3.13, ngspice 42, scipy 1.18.
**Todo local, no es CI.** Medidas con scripts (`tests/circuits_familia_limpio.py`, `circuits_hartley_gp_umbral.py`,
`circuits_pierce_gp_umbral.py`, `circuits_pierce_gp_ngspice.py`), no pruebas del repositorio. El shooting (`circuits_shooting`:
`hartley_gp`, `pierce_gp`) está escrito a partir de los netlists de ngspice, sin código del dominio.

| Pendiente | Estado |
|---|---|
| Nº 2 y 4 de la familia | **Umbral del shooting medido; la discrepancia con el dominio es truncación** (§1). Contraste con ngspice: no hecho |
| Nº 0 | **Sin medida posible**: el dominio no da umbral (inestable en todo el barrido, K = 12) y ngspice aborta (CI9-53) |
| Hartley con GP | **Contrastado con el shooting: −1,4·10⁻⁵** (§2). Contra ngspice sigue sin poderse (aborta) |
| Pierce con GP | **Contrastado con el shooting: −7,5·10⁻⁶ (K = 6), −7,0·10⁻⁶ (K = 10)**; contraste con ngspice **poco preciso** (§3) |
| Umbral de ngspice (no σ en un punto) en nº 6–8, causa del nº 7 | Ver §4: en curso al escribir esto |
| Validación independiente de K = 6; K = 12 | Ver §5 |
| Ítem 12 (TR, Early, alta inyección, XTF, PTF, XCJC < 1, sustrato) | **No hecho** (§6) |

## 1. Nº 2 y 4 (Colpitts con un modo que cruza cero a unos 23–37 kHz)

Umbral de CE (F). Shooting con constantes CODATA frente al dominio con K armónicos:

| Nº | Shooting | K | Dominio | Dominio / shooting − 1 |
|---|---|---|---|---|
| 2 | 5,598405063·10⁻⁸ | 6 | 5,594063647·10⁻⁸ | −7,8·10⁻⁴ |
| 2 | | 10 | 5,598143627·10⁻⁸ | −4,7·10⁻⁵ |
| 2 | | 14 | 5,598399942·10⁻⁸ | **−9·10⁻⁷** |
| 4 | 3,187377347·10⁻⁸ | 12 | 3,185330233·10⁻⁸ | −6,4·10⁻⁴ |
| 4 | | 16 | 3,187193142·10⁻⁸ | **−5,8·10⁻⁵** |

La diferencia cae con K: es la truncación (el dominio declara que su truncación mueve el umbral hasta 10⁻³), y
con K = 14 (nº 2) coincide con el shooting a 10⁻⁶. El nº 4 baja 11 veces entre K = 12 y 16 y no se midió más
allá (K = 20 no es válido: el motor admite K + 4 ≤ 20). En el shooting el modo que cruza cero es un **par complejo**
(nº 2: 23,3 kHz de envolvente; el modo real queda en −5 200 1/s); el dominio imprime «modo real» en su fila de
CI9-53: **esa etiqueta no se ha reconciliado** con el shooting y no se investigó.

Sin contraste con ngspice para los nº 2 y 4 (el protocolo limpio con el modo complejo debería poder usarse; no se ha ejecutado).

## 2. Hartley con GP (10 µH / 5 µH / 1 nF / M 2 µH, R 1 kΩ, 0,1 mA, β 10⁵, GP de CI9-54)

Shooting (Radau 10⁻¹⁰, monodromía, secante, 425 s): **8,664657106·10⁻⁹ F**. Dominio K = 12: 8,664537757·10⁻⁹ F →
**dominio / shooting − 1 = −1,38·10⁻⁵**. Frecuencia de la envolvente 41,6 kHz.

Validez del oráculo: sus ecuaciones se escribieron desde el netlist; se compararon con ngspice (que aborta tras ~7 ciclos
con el `.model` GP) en los primeros 3–5 ciclos de un transitorio estable (CE = 5 nF) desde el mismo estado: tras el
arranque (la base interna no admite `ic`) la diferencia de `v_b` es del **orden del 1 % del pico a pico**
(5·10⁻⁴ V sobre 0,07 V; 400 ppc), y mayor en el primer ciclo (0,013 V). Eso confirma que las ecuaciones son del
orden correcto; **no valida el oráculo a 10⁻⁴**, y esa diferencia puede ser deriva de fase, no se separó.
El umbral del dominio con K = 3 y 6 falla cerrado (CI9-55 §3) y no se usa.

## 3. Pierce con GP (nº 6: C1 95,09 pF, C2 81,03 pF, 50,37 µA, GP de CI9-54, VCB ≈ 9,9 V)

| | CE crítica (F) | Dominio / shooting − 1 |
|---|---|---|
| Shooting | 4,3920035058·10⁻⁸ | — |
| Dominio K = 6 | 4,39197076·10⁻⁸ | −7,5·10⁻⁶ |
| Dominio K = 10 | 4,39197252·10⁻⁸ | −7,0·10⁻⁶ |

Frecuencia de la envolvente 3,22 kHz. **Contra ngspice** (`.model` GP completo; el Pierce sí simula sin abortar), 100 ppc,
σ en 1/s:

| CE/umbral del shooting | σ shooting | σ ngspice | Diferencia | residuo del ajuste |
|---|---|---|---|---|
| 0,98 | −265,2 | −258,4 | +6,8 | 0,061 |
| 1,02 | +254,8 | +221,2 | −33,6 | 0,078 |

Interpolando σ de ngspice, su umbral queda en 1,0016 veces el del shooting (a 100 ppc, **dos puntos, residuos del
ajuste 0,06–0,08 frente a 0,01–0,02 en los Colpitts, sin afinar el paso**). Es consistente con σ del mismo signo y
orden, pero **no basta para afirmar un acuerdo mejor que ~2·10⁻³** con ngspice.

