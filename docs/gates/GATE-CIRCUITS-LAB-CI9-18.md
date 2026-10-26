# Gate: CI-9 ola 18 — rechazo de banda y paso todo (§10.11)

Fecha: 2026-10-23 · Código: `circuits/filtros.py`,
`circuits/filtros_topologias.py` (`todo-1`, KHN) · Pruebas:
`tests/test_circuits_ci9_filtros_ceros.py` (las de rechazo y paso todo).

Cierra el límite F10 de `GATE-CIRCUITS-LAB-CI9-16.md`.

## 1. Matriz

| # | Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|---|
| R1 | Rechazo de banda | `s → B·s/(s² + ω0²)` sobre ceros y polos; `ω0² = ωp1·ωp2` (bordes de paso), `B = ωp2 − ωp1`, `Ωs = min B·f/\|f0² − f²\|` en fs1 y fs2; bordes `fp1 < fs1 < fs2 < fp2` | Ceros y polos frente a `scipy.signal.lp2bs_zpk` (Butterworth, Chebyshev II, elíptico); `\|H(jω0)\| ≤ 1e-30` | Hecho |
| R2 | Secciones notch | KHN con numerador `s² + ωz²` (cero en `±jω0` o el transformado) | MNA de cada etapa y de la cascada | Hecho |
| R3 | Rechazo ancho (`Q < 1`) | KHN en el régimen `b = ½`; si faltan biquads para los ceros, dos polos reales se juntan en un biquad sobreamortiguado | Prueba con 100 Hz–9 kHz: hay un KHN con `Q < 1` y todo verifica | Hecho |
| R4 | Orden del rechazo | No se optimizan los bordes de paso (scipy `buttord` sí lo hace para rechazo de banda) | Orden comprobado contra la fórmula calculada a mano en la prueba, no contra scipy | Declarado |
| R5 | Paso todo | `D(−s)/D(s)` con los polos del paso bajo (Butterworth, Chebyshev I o Bessel) escalado a `fp`; `n` obligatorio; `H(0) = 1` | `\|H\| − 1 ≤ 1e-25` en 5 frecuencias (prueba) y ≤ 1e-30 en 60 (dominio); ceros espejo; retardo en continua = 2·`Σ Re(−1/p)` frente a los polos de `scipy.signal.besselap` | Hecho |
| R6 | Paso todo de primer orden | `todo-1`: `H = (1 − s·R3·C)/(1 + s·R3·C)` con R1 = R2 | MNA | Hecho |
| R7 | Paso todo con Chebyshev II o elíptico | Rechazado: sus ceros no tienen sentido en un paso todo | Prueba | Declarado |

## 2. Cifras (local, Python 3.13)

| Caso | Etapas | Resultado |
|---|---|---|
| Butterworth, rechazo 600/900/1100/1650 Hz, `Ap = 1`, `As = 40` | 4 KHN notch (prototipo 4, orden 8) | Ap 1 dB, As 51,7445 dB, ajuste 0,8104, MNA cascada 2,1e-46 |
| Elíptico, mismo pliego | 3 KHN (prototipo 3) | Ap 1 dB, As 40,1618 dB |
| Bessel paso todo, `n = 4`, `fp = 1 kHz` | 2 KHN | retardo en continua 672,88 µs (el doble que el paso bajo) |

## 3. Límites declarados

- El orden del rechazo de banda puede ser mayor que el de
  `scipy.signal.buttord`, que desplaza los bordes de paso para minimizarlo.
- El paso todo no tiene especificación de retardo de entrada: se fija con
  `n` y `fp`; un diseño por retardo objetivo no se ofrece.

## Comprobaciones ejecutadas (olas 17–20, local, Linux, Python 3.13, sin ngspice)

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros*.py tests/test_ux_engineering.py tests/test_architecture.py -n 4` (código final) | 174 pasan |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa, antes de añadir la fila de desviación por GBW) | 13 218 pasan, 0 fallos, 139 saltadas, 1 xfail |

Las pruebas `external` (ngspice real) y CI no se han ejecutado.
