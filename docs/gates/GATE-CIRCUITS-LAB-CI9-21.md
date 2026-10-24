# Gate: CI-9 olas 21–26 — los límites restantes de los filtros (§10.11)

Fecha: 2026-10-24 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros.py`, `circuits/filtros_topologias.py`, y nuevos
`circuits/filtros_mna_s.py`, `filtros_sc.py`, `filtros_lc.py`,
`filtros_opamp.py`, `filtros_prueba.py`; servicio
`application/engineering.py` (`filtro`) y diálogo «Filtros…»
(`ui/engineering.py`).

Cierra lo que `GATE-CIRCUITS-LAB-CI9-17.md` a `-20.md` dejaban fuera:
OTA/gm-C, GIC, condensadores conmutados, LC en escalera, op-amp de un solo
polo sin slew rate/offset/ruido, muestreo de bandas sin prueba, orden del
rechazo de banda mayor que el de scipy, paso todo sin retardo objetivo,
peor caso solo lineal y redondeo a la serie E solo al más próximo.

**No cierra CI-9.9**: siguen fuera la verificación independiente de los
osciladores de RF y de cristal (ola 15) y lo marcado en §4.

## 1. Matriz

| Ola | Elemento | Implementación | Evidencia independiente | Estado |
|---|---|---|---|---|
| 21 | OTA (gm-C): `ota-1`, `ota-biquad` (cualquier numerador de grado ≤ 2) | Fuentes `G` ideales + seguidor | MNA de alterna en las seis formas (≤ 1e-40); valores de libro `gm = ω0·C`; sensibilidades `S^ω0_G1 = ½`, `S^Q_G3 = −1`; ngspice | Hecho |
| 21 | GIC de Antoniou: bobina (`gic-pa`, `gic-pbanda`, `gic-notch` con `ωz = ω0`) y FDNR (`gic-pb`) | Cadena Z1…Z5 con dos op-amps | `Z = jωL` y `Z = −1/(ω²D)` medidas en el circuito; MNA; ngspice | Hecho (notch con `ωz ≠ ω0` y paso todo → KHN, declarado) |
| 21 | Polaridad de los op-amps del GIC | La única de las cuatro con polos estables (con macromodelo) | `scipy.linalg.eig` generalizado sobre las mismas matrices | Hecho |
| 21 | MNA en `s` propio (`MnaS`): frecuencias naturales | `det(G + sC)` por DFT y Durand-Kerner | Con op-amp ideal = polos de diseño (≤ 1e-30); contra el motor de alterna en `jω` (≤ 1e-40) | Hecho |
| 21 | Estabilidad con op-amp real por etapa | `MnaS.polos` del macromodelo | Fila de verificación; el FDNR declara su polo en el origen (falla cerrado) | Hecho |
| 22 | Simulador de condensadores conmutados por cargas | Conservación de la carga por fases φ1/φ2 | Integradores inversor/no inversor/con pérdidas derivados a mano (≤ 1e-40); periodicidad y `H(fclk−f) = conj H(f)` | Hecho |
| 22 | Diseño SC exacto en `z` (bilineal predistorsionada) | `D(z) = (1+a)z² − (2+a−bc)z + 1` y numerador por fases | Cada sección = bilineal de su sección continua (≤ 1e-40); polos `z = (K+p)/(K−p)`; diseños completos cumplen Ap y As a fclk = 20 kHz | Hecho |
| 22 | Diseño SC «equivalente» `R = 1/(fclk·C)` (efecto del reloj) | Sustitución sobre el continuo | Error ∝ 1/fclk (razón 8–12 por década); la verificación falla y lo dice | Hecho |
| 22 | Aliasing | Filas «alias en fclk − fs» | Simetría exacta comprobada | Hecho (declarado: hace falta antialiasing) |
| 23 | Escalera LC doblemente terminada (Darlington) | `F·F(−s) = E·E(−s) − K²P·P(−s)`, Cauer con extracción de ceros | Butterworth `2 sin((2k−1)π/2n)` y fórmulas cerradas de Chebyshev (n = 3…7, tres rizados); MNA en las cuatro respuestas; ngspice | Hecho (orden par con ceros y paso todo: no se ofrecen) |
| 24 | Segundo polo del op-amp (`f2`) | Macromodelo con dos RC | Un polo más por op-amp; estabilidad declarada | Hecho |
| 24 | Excursión y slew rate | MNA en `s` de cada etapa, todas las salidas de op-amp | SR de Butterworth 2 = `ω0/√2` (muestreo, ≥ 97 %) | Hecho (muestreado) |
| 24 | Offset (`Vos`, `Ib`) | `s = 0` con fuentes en serie con la entrada `+` | Sallen-Key `Vos + Ib(R1+R2)`, MFB `Vos(1 + R2/R1)` | Hecho (FDNR: no definido, declarado) |
| 24 | Ruido (`en`, `4kTR`) | Superposición en `jω`, trapecios | RC con seguidor: `4kTR·fc·Δatan + en²Δf` (≤ 2 %); densidad a f → 0 (≤ 1e-9) | Hecho (integración numérica) |
| 25 | Prueba exacta de las bandas | Sturm sobre `|H|²` en `x = ω²` con fracciones | Contraejemplos: con `Ap` 0,99 dB cuenta 5 (Chebyshev) y 4 (elíptico) raíces; orden insuficiente detectado | Hecho (margen 1e-20 dB) |
| 25 | Bordes del rechazo de banda optimizados | Máximo de `Ωs` en `f0` | Orden igual a `buttord`/`cheb1ord`/`cheb2ord`/`ellipord` en 12 casos | Hecho (opción) |
| 25 | Paso todo por retardo objetivo | `ωp = τ1/τ0` | `τ(0)` = pedido (≤ 1e-40) | Hecho |
| 26 | Monte Carlo de tolerancias | Sembrado, uniforme o normal | Reproducible; rendimiento 1 sin tolerancias; σ(Δf0/f0) frente a la lineal dentro de ±3/√(2N) | Hecho (muestreo) |
| 26 | Serie E: mejor combinación de vecinos | Búsqueda exhaustiva `2^k`, `k ≤ 12`, por sección | No empeora ninguna sección y mejora alguna | Hecho (no optimiza la especificación entera) |

## 2. Mutaciones (cada una revertida)

Detectadas 29 de 29: ola 21 (8: signo de G3, polaridad del GIC, `tf` del
notch GIC, homogeneidad G, `g4`, `Rg4` del FDNR, estampación de `G` en
`MnaS`, índice de la DFT); ola 22 (7: fases de las ramas, sin muestreo entre
etapas, `bc`, signo de la carga, sin predistorsión, `e` de primer orden,
signo del retardo); ola 23 cubierta por las fórmulas cerradas y el MNA;
olas 24–26 (7: resto de Sturm sin negar, signo del margen, factor de la
uniforme, `B` máximo, factor 2 del retardo, `4kT`, `Ib` en una entrada).
Mutantes equivalentes: ninguno encontrado en estas olas.

## 3. Límites que siguen

- OTA ideal (sin resistencia de salida ni límite de excursión); GIC sin
  resistencia de polarización en el FDNR (el offset queda no definido).
- SC: interruptores ideales, sin inyección de carga ni asentamiento
  incompleto (la GBW no se modela en SC); entrada S/H y un retardo `z⁻¹`
  por etapa.
- LC: sin pérdidas ni transformadores; el elíptico de orden impar puede
  salir en una realización no simétrica (válida).
- Op-amp: sin corriente de ruido, CMRR, PSRR ni resistencia de salida;
  excursión, SR y ruido por muestreo/integración numérica.
- Monte Carlo y serie E óptima: por muestreo y por sección.
- Sturm demuestra la `H(s)` con sus coeficientes de 50 cifras y un margen
  de 1e-20 dB; no cubre el circuito con op-amps reales (eso sigue muestreado).
- Osciladores de RF y de cristal: sin verificación independiente.

## Comprobaciones ejecutadas (local, Linux, Python 3.13, ngspice 42)

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros*.py -m "not external" -n 4` (código final) | 287 passed in 121.21s (0:02:01) |
| `python -m pytest -o addopts="" -m external tests/test_circuits_ngspice_real.py tests/test_circuits_ci9_filtros_ngspice.py` | 13 pasan (5 antiguas + 8 nuevas) |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa, antes del último arreglo) | 13 482 pasan, 1 fallo, 35 saltadas, 1 xfail (23 min) |

El fallo era `test_bessel_en_paso_alto_dice_que_no_alcanza_as` (ola 16): esperaba
dos filas fallidas y la prueba de Sturm añade una tercera que confirma lo
mismo (el Bessel no alcanza As). Se actualizó la lista esperada; después ese
fichero, el de la UI y el de arquitectura pasan (82). La suite completa no
se volvió a ejecutar tras ese cambio de una prueba.

CI no se ha ejecutado.
