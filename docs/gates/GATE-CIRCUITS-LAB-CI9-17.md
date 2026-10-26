# Gate: CI-9 ola 17 — Chebyshev II, elíptico y biquad de estado (§10.11)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.11 · Código:
`circuits/filtros_aprox.py` (nuevo), `circuits/filtros_topologias.py`
(nuevo), `circuits/filtros.py` (reescrito sobre ceros y polos) · Pruebas:
`tests/test_circuits_ci9_filtros_ceros.py` (57, compartido con la ola 18).

Cierra estos límites declarados en `GATE-CIRCUITS-LAB-CI9-16.md`: F11
(Chebyshev II, elíptico) y F12 en lo que toca al biquad de estado (KHN,
Tow-Thomas). **No** cierra OTA/gm-C, GIC, condensadores conmutados ni LC en
escalera, que quedaron fuera del alcance acordado.

## 1. Matriz

| # | Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|---|
| G1 | Funciones elípticas en Decimal | `ellipk`, `cde`, `sne`, `acde`, `asne` por Landen descendente; `acos`, `cos`, `sin` y `ln` complejos | `K(k)` frente a `mpmath` a 60 cifras para `k` = 0,1; 0,5; 0,9; 0,999999 (≤ 1e-45 relativo) | Hecho |
| G2 | Elíptico (Cauer) | Orfanidis (2006): `k1 = εp/εs`, orden `⌈K(k)K'(k1)/(K'(k)K(k1))⌉`, ecuación del grado para el orden entero, ceros `j/(k·cd(ui))`, polos `j·cd(ui − jv0)` | Polos y ceros frente a `scipy.signal.ellipap` (≤ 1e-9 relativo; medido ~1e-16); orden frente a `ellipord` en 4 especificaciones; `As` exacto (1e-25) en `Ωs` efectivo y `Ap` exacto en `fp` | Hecho |
| G3 | Chebyshev II | Polos `1/p` del Chebyshev I de rizado `1/√(10^(As/10)−1)` y ceros `±j/cos θk`, escalados por `Ωs` | Frente a `cheb2ap` escalado; orden frente a `cheb2ord`; `As` exacto en `fs`, `Ap` real ≤ pedido | Hecho |
| G4 | Ceros en las transformaciones | Paso alto, paso banda y rechazo transforman también los ceros (y añaden los del origen o de `±jω0`) | Frente a `lp2hp_zpk`, `lp2bp_zpk`, `lp2bs_zpk` en 5 casos × 4 respuestas | Hecho |
| G5 | Emparejamiento polo-cero | Los pares de ceros del eje `jω` van a los biquads de `Q` más alto con la frecuencia más cercana; los ceros del origen se reparten (≤ 2 por biquad) | Prueba de la propiedad en un elíptico de orden 6; mutante «el más lejano» detectado | Hecho |
| G6 | KHN con sumador | Numerador `n2·s² + n1·s + n0` cualquiera con los signos compatibles; `k = 1`, `b = 1/(2Q)` para `Q ≥ 1`; `b = ½`, `√k = (1 − √(1−Q²))/Q` para `Q < 1` | MNA de cada etapa (notch, paso todo, paso bajo, alto y banda) | Hecho |
| G7 | Tow-Thomas | Paso bajo y paso banda; `R2 = Q·R` | MNA; sensibilidades del libro (`S^Q_R2 = 1`, `S^ω0_R6 = ½`) | Hecho |
| G8 | Selección de topología | `Q ≤ 10` Sallen-Key; `10 < Q ≤ 50` la que diga `alta_q` (`mfb` por defecto, `khn`, `tow-thomas`); `Q > 50` biquad de estado; notch y paso todo por KHN | Pruebas por cada valor de `alta_q`; antes `Q > 50` se rechazaba | Hecho |
| G9 | Tope de `Q` | 500 (antes 50) | Prueba de rechazo con una banda del 0,01 % | Declarado |
| G10 | Fase y retardo analíticos | `arg H = Σ arg(jω−z) − Σ arg(jω−p)` y `τ = Σ_p (−σ)/(σ² + (ω−β)²) − Σ_z …`; ya no hay desenrollado numérico | Contra la derivada numérica de la fase de `H(jω)` (en el dominio) y contra `numpy.unwrap` de `scipy.signal.freqs_zpk` (en las pruebas) | Hecho |
| G11 | Comprobación muestreada de las bandas | 40 puntos logarítmicos por banda: máx. de atenuación en paso ≤ Ap, mín. en rechazo ≥ As | Es evidencia en los puntos, no una prueba; se dice en el texto de la verificación | Hecho (declarado como muestreo) |
| G12 | Raíces del numerador | Durand-Kerner sobre el numerador escalado | Fila de verificación propia | Hecho |

## 2. Cifras medidas (local, Python 3.13; `Ap = 1 dB`, `As = 40 dB`, `fp = 1 kHz`, `fs = 2 kHz`, `C = 10 nF`)

| Caso | n | Etapas | Ap real | As real | MNA cascada |
|---|---:|---|---|---|---|
| Chebyshev II | 5 | RC + 2 KHN (notch) | 0,319344 dB | 40 dB (exacto) | 6,8e-49 |
| Elíptico | 4 | 2 KHN (notch) | 1 dB | 40,000734 dB; `Ωs` efectivo 1,51548 | 8,5e-50 |
| Elíptico, `n = 6` | 6 | 3 KHN | 1 dB | 42,1036 dB; `Ωs` efectivo 1,09887 | 3,4e-48 |

El elíptico de orden 4 frente al Butterworth de orden 8 (ola 13) para la
misma especificación es lo esperable de la aproximación.

## 3. Mutaciones

Detectadas (cada una revertida): netlist KHN con `Ra` y `Rb` cruzadas;
Tow-Thomas realimentando desde `V2` en vez de `V3`; ceros de Chebyshev II
con `sin` en vez de `cos`; `v0` del elíptico cambiado; emparejamiento con el
cero más lejano; signo de `gB` en la `H(s)` del KHN; retardo analítico con
`ω + β`. **Equivalente** (no detectable, y no es un error): tomar la otra
raíz `√k = (1 + √(1−Q²))/Q` en el KHN con `Q < 1`, que también cumple la
ecuación de `Q` (las dos raíces son inversas) y da un circuito igual de
válido.

## 4. Límites declarados

- OTA/gm-C, GIC, condensadores conmutados y LC en escalera: no se ofrecen.
- El KHN no forma numeradores que pidan sumar salidas con signos opuestos
  (haría falta otro inversor); con las cinco respuestas no se da, y si se
  diera se rechaza con el motivo.
- Las tolerancias del contraste con scipy son de coma flotante (1e-9
  relativo); scipy no puede confirmar más cifras.
- El muestreo de bandas no garantiza nada entre puntos.

## Comprobaciones ejecutadas (olas 17–20, local, Linux, Python 3.13, sin ngspice)

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros*.py tests/test_ux_engineering.py tests/test_architecture.py -n 4` (código final) | 174 pasan |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa, antes de añadir la fila de desviación por GBW) | 13 218 pasan, 0 fallos, 139 saltadas, 1 xfail |

Las pruebas `external` (ngspice real) y CI no se han ejecutado.
