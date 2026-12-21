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
| Pierce con GP | **Contrastado con el shooting: −7,5·10⁻⁶ (K = 6), −7,0·10⁻⁶ (K = 10); con ngspice (400 ppc): ≈ 1,2·10⁻⁴** (§3) |
| Umbral de ngspice (no σ en un punto) en nº 6–8, causa del nº 7 | Ver §4: en curso al escribir esto |
| Validación independiente de K = 6; K = 12 | Ver §5 |
| Ítem 12 (TR, Early, alta inyección, XTF, PTF, XCJC < 1, sustrato) | **1 de 7: XTF/ITF (con VTF = ∞) hecho y contrastado en un circuito** (§6). Los otros seis: no hechos (§7) |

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

**Contra ngspice** (`circuits_familia_limpio.py barrido 2|4`, 400 ppc, protocolo limpio). Solo valen los CE **por debajo**
del umbral: con k ≥ 1,01 la perturbación crece (σ ≈ +1,8·10³ 1/s) hasta la zona no lineal dentro de la ventana de
20 000 ciclos y el ajuste falla (nº 4: residuo 1,0; en el nº 2 el ajuste ni converge y el script se detuvo). σ en 1/s:

| Nº | k | σ shooting | σ ngspice | Diferencia | residuo |
|---|---|---|---|---|---|
| 2 | 0,98 | −1900,0 | −1906,5 | −6,5 | 0,031 |
| 2 | 0,99 | −942,7 | −946,4 | −3,7 | 0,022 |
| 4 | 0,98 | −3741,0 | −3746,0 | −4,9 | 0,050 |
| 4 | 0,99 | −1860,5 | −1857,3 | +3,1 | 0,033 |

Con la pendiente de σ (≈ 1·10⁵ y 1,9·10⁵ 1/s por unidad relativa de CE) esas diferencias equivalen a un umbral de ngspice a
≲ 7·10⁻⁵ (nº 2) y ≲ 3·10⁻⁵ (nº 4) del del shooting, **extrapolando desde el lado estable solo** (dos puntos, sin el lado
inestable): evidencia más débil que la de los nº 6–8.  El dominio frente al shooting queda en la tabla de arriba (truncación).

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
ajuste 0,06–0,08 frente a 0,01–0,02 en los Colpitts, sin afinar el paso**): insuficiente para afirmar nada mejor
que ~2·10⁻³.

A 400 ppc (`circuits_pierce_gp_ngspice.py 4.3920035e-8 400 0,99 1,0 1,01`), diferencia ngspice − shooting en 1/s:

| CE/umbral | σ shooting | σ ngspice | Diferencia | residuo |
|---|---|---|---|---|
| 0,99 | −131,25 | −128,10 | +3,14 | 0,057 |
| 1,00 | 0 | +1,68 | +1,68 | 0,025 |
| 1,01 | +128,64 | +129,62 | +0,98 | 0,006 |

Con la pendiente de σ del shooting (≈ 1,3·10⁴ 1/s por unidad relativa de CE) el umbral de ngspice queda ≈ 1,3·10⁻⁴
**por debajo** del del shooting y el del dominio (K = 6) a **≈ +1,2·10⁻⁴ del de ngspice**. La diferencia baja con el
paso (100 → 400 ppc), el signo es coherente en los tres CE, pero los residuos de 0,057 en 0,99 y 0,025 en 1,00 son
mayores que los de los Colpitts: **acuerdo del orden de 10⁻⁴, no mejor**, y a 400 ppc no se probó que haya
convergido.

## 4. Umbral de ngspice en los nº 6, 7 y 8 (400 ppc, protocolo limpio, varios CE)

`circuits_familia_limpio.py barrido <n>`: σ de ngspice − σ del shooting (constantes de ngspice) en CE = k·umbral,
k = 0,98; 0,99; 1,01; 1,02; 20 000 ciclos. Diferencia en 1/s (residuo del ajuste entre paréntesis):

| Nº | 0,98 | 0,99 | 1,00 (CI9-57, 400 ppc) | 1,01 | 1,02 |
|---|---|---|---|---|---|
| 6 | +3,26 (0,118) | +0,99 (0,082) | −0,46 (0,026) | −1,37 (0,003) | −122,7 (**0,197**) |
| 7 | −1,89 (0,047) | −0,94 (0,029) | −1,37 (0,011) | −1,76 (0,006) | −102,3 (**0,244**) |
| 8 | +1,85 (0,078) | −0,85 (0,055) | −1,49 (0,017) | −18,9 (0,035) | −393,4 (**0,384**) |

* **k = 1,02 no vale** en ninguno (residuo 0,2–0,38, diferencias de 10²): la perturbación crece hasta la zona no lineal
  dentro de la ventana y el ajuste lineal no aplica. El script imprime un «desplazamiento medio» que **incluye ese
  punto y no debe usarse** (sale 1,6·10⁻³ a 3,8·10⁻³ por ese motivo).
* Con los puntos de |k − 1| ≤ 1 % (excluido el nº 8 en 1,01, diferencia −18,9, residuo 0,035: no se explica y rompe la
  coherencia con sus vecinos), y la pendiente de σ de CI9-56 §1 (1,9·10⁴; 1,7·10⁴; 2,7·10⁴ 1/s por unidad relativa de CE),
  el umbral de ngspice queda desplazado respecto al del shooting en:

| Nº | Desplazamiento relativo (rango de los puntos) | Dominio / umbral de ngspice − 1 |
|---|---|---|
| 6 | −5·10⁻⁵ a +7·10⁻⁵ (signo cambiante) | ≈ −8·10⁻⁵ como máximo |
| 7 | **+5,5·10⁻⁵ a +1,1·10⁻⁴ (siempre el mismo signo)** | **≈ −1·10⁻⁴** |
| 8 | −7·10⁻⁵ a +5,5·10⁻⁵ (signo cambiante) | ≈ −8·10⁻⁵ como máximo |

(El dominio coincide con el shooting a ≤ 1,4·10⁻⁵, CI9-56 §1.)

**Lo probado.** En los nº 6 y 8 la diferencia ngspice − shooting cambia de signo con CE y es del orden de la resolución
del ajuste: el dominio coincide con ngspice a **≲ 10⁻⁴** y no se distingue de ruido. En el nº 7 la diferencia tiene
el **mismo signo (−0,9 a −1,9 1/s) en los cuatro CE y a 100, 200 y 400 ppc y con ngspice 42 y 47**: es un sesgo estable
que equivale a un umbral de ngspice ≈ 1·10⁻⁴ por encima. No se afirma «mejor que 10⁻⁴» en el nº 7.
**Causa del nº 7: no establecida.** Descartadas: el paso (100–400 ppc), la versión de ngspice (42/47) y la VAF
(`1e9`). Quedan sin probar: sesgo del estimador de la envolvente en el ajuste, `reltol`/método de integración,
una diferencia real de modelo en el cristal. El sesgo (≈ 1 % de |σ|) está en el límite de lo que el método resuelve.

## 6. Ítem 12, primer efecto: XTF e ITF (carga de difusión que depende de la corriente)

**Qué se añadió.** `ModeloGP(xtf=, itf=)` en el dominio (`osciladores_rf_gp.py`): la carga de difusión pasa de `TF·ic`
a `TF·ic·(1 + a₁)` y su capacidad de `TF·g` a `TF·g·(1 + a₂)`, con `a₁ = XTF·(ic/(ic + ITF))²` y
`a₂ = a₁·(3 − 2·ic/(ic + ITF))` (sin ITF, `a₁ = a₂ = XTF`), tal como ngspice (`bjtload.c`, VTF = ∞). Entradas que
fallan cerrado: XTF sin TF, ITF sin XTF, valores no positivos; **VTF no se admite** (no hay campo). El oráculo
(`circuits_shooting._arg2`, usado por `colpitts_gp`, `hartley_gp` y `pierce_gp`) y el generador de `.model`
(`circuits_gp_ngspice`) aceptan los mismos campos.

**Pruebas** (`tests/test_circuits_ci9_58_xtf.py`, 14 pasadas, local): validación de entradas; la capacidad del
oráculo es la derivada de la carga (paso complejo) para tres juegos de XTF/ITF; el `arg` del dominio coincide con el del
oráculo; sin XTF el factor es exactamente 0; una mutación de `arg2` (sin el término de la derivada) se detecta.

**Medida en un circuito** (Colpitts base de `test_circuits_ci9_53_gp`: L 10 µH, C1 1 nF, C2 4 nF, R 1 kΩ, 1 mA, β 100;
IS 1e-15, TF 0,4 ns, CJE 20 pF, CJC 8 pF, RB 100, RBM 10, IRB 100 µA; XTF 2, ITF 1 mA):

| | CE crítica (F) |
|---|---|
| Dominio, sin XTF (12 armónicos, CI9-53) | 5,06416852·10⁻⁷ |
| Dominio, XTF 2 / ITF 1 mA (12 armónicos; verificación completa pasa) | 5,20477297·10⁻⁷ (**+2,8 %**) |
| Shooting, XTF 2 / ITF 1 mA (constantes CODATA) | 5,20496195·10⁻⁷ → dominio **−3,6·10⁻⁵** |

σ de ngspice (modelo GP con `XTF=2 ITF=0.001`, `uic`, 100 ppc, 20 000 ciclos) frente al shooting, en 1/s:

| CE/umbral | σ shooting | σ ngspice | Diferencia | residuo |
|---|---|---|---|---|
| 0,99 | −101,57 | −97,91 | +3,66 | 0,075 |
| 1,01 | +99,63 | +100,73 | +1,10 | 0,014 |

Interpolando, el umbral de ngspice queda ≈ 1,4·10⁻⁴ por debajo del del shooting y el del dominio a ≈ +1,0·10⁻⁴ del de
ngspice (100 ppc, dos puntos): del mismo orden que sin XTF en los otros circuitos. Un XTF mal implementado movería
el umbral muy por encima de eso (el efecto es 2,8 %).

**Lo que no se probó.** Un solo circuito y un solo juego (XTF 2, ITF 1 mA). **XTF = 1 sin ITF falla cerrado** en el
dominio (la fila de truncación no se cumple con 12 armónicos): ese caso no está medido. El control sin XTF por el
mismo shooting no terminó (el Newton tardó más de una hora sin salida); para ese circuito base el contraste del
dominio con el shooting sin XTF está en CI9-54 §2 (entre 6·10⁻⁸ y −1,65·10⁻⁵). Sin las cotas rigurosas ni la
validación a 400 ppc con XTF. La rama `vbe ≤ 0` de ngspice (donde la difusión se omite) no se modela aparte: allí
`ic ≈ 0` y la diferencia es despreciable, **no medida**.

## 7. Lo que sigue sin hacerse del ítem 12

TR y corriente inversa, Early (VAF/VAR), alta inyección (IKF/IKR), PTF, XCJC < 1 y capacidad de sustrato. Cada uno
exige lo mismo que XTF/ITF —derivarlo en el núcleo, escribirlo en el oráculo, contrastarlo con ngspice y verificar la
truncación— y varios (Early, IKF, XCJC) añaden acoplamiento entre `vbe` y `vbc` o un tercer puerto de carga, que cambia
la estructura de la matriz de Hill y, con ella, las cotas rigurosas (`cotas_espectro_gp`). Hoy `ModeloGP` no tiene
campos para ellos, así que no se ignoran en silencio: no se pueden especificar.

## 8. Nota de estado posterior (2026-12-16)

Este gate es histórico (2026-10-31) y su tabla no se reescribe; CI-9 sigue sin cierre formal. En el motor general, mejoras posteriores al ítem 12 están en `CHANGELOG.md` y en las adendas de `GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`: `VAF`/`VAR` (Early), alta inyección (`IKF`/`IKR`) y fugas en el Gummel-Poon estático del OP no lineal (2026-12-10/11, contra ngspice, sin ejercicio oficial), cargas GP (`CJE`/`CJC`/`TF`/`TR`) y de diodo (2026-12-14), `CJSW`, `XTF`/`PTF` y diodos de sustrato MOS2 (2026-12-15). `XCJC < 1` no se ha localizado en `mna/` (no implementado). Esta nota no re-verifica el núcleo de osciladores GP de este gate ni convierte el ítem 12 en cerrado en ese alcance; el bloque C-09/CI-9 sigue parcial con límite.
