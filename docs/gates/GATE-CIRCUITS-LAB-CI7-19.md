# Gate: CI-7 ola 19 — ancho de banda finito del osciloscopio y del generador (§8.10)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec `docs/labs/CIRCUITS_LAB.md` §8.10
(«BW finito» del osciloscopio, «BW opc.» del generador) · Gate previo `GATE-CIRCUITS-LAB-CI7-17.md` §3.

## 1. Veredicto

**Hecho, CI-7 sigue sin cierre formal** (CI de GitHub no ejecutada).

- **Osciloscopio**: `circuits/ancho_banda.filtra_canal` pasa la traza por un **polo** con
  f₋₃dB = BW. Es exacto para la señal que la traza representa: entre muestras la señal es una
  recta y la respuesta de un polo a una rampa tiene solución cerrada. Condición inicial
  declarada: el canal en régimen al empezar la ventana. En la vista hay un combo de BW (sin
  límite, 100 MHz, 20 MHz, 1 MHz, 10 kHz, 1 kHz), y la etiqueta da el tiempo de subida
  (τ·ln 9 ≈ 0,35/BW) y avisa de que **las medidas son de la señal sin filtrar**.
- **Generador**: `realismo.con_ancho_banda` mete un RC interno (R_BW = 1 kΩ,
  C = 1/(2π·R_BW·BW)) seguido de un búfer ideal (fuente E de ganancia 1), así que no cambia la
  impedancia de salida. Va después de Rout, y lo resuelve el motor de siempre. En la vista hay un
  combo de BW en el generador.

Límites:
- un solo polo: sin la respuesta gaussiana o de Bessel de un canal real ni su retardo de grupo;
- el modo X-Y no aplica el BW.

## 2. Evidencia

`tests/test_circuits_ci7_ola19_ancho_banda.py`: **22** pruebas.

| Qué | Oráculo | Resultado |
|---|---|---|
| τ y tiempo de subida | `mpmath` | < 1e-45 |
| escalón con paso irregular (incluido un tramo en rampa de 1 ns) | solución cerrada | < 1e-30 |
| rampa | `s·(t − τ + τ·e^{−t/τ})` | < 1e-30 |
| senoide a 2·BW en régimen | \|H\| = 1/√5 | < 2e-3 (el pico entre muestras se pierde: declarado) |
| generador en AC a 100 Hz–1 MHz | `1/(1 + j f/BW)` a 60 cifras | < 1e-40 |
| generador con Rout = 50 Ω y carga de 50 Ω | divisor × polo | < 1e-40 (el búfer no cambia Rout) |
| generador en transitorio (escalón) | `1 − e^{−t/τ}` | < 1e-4 (integrador) |
| la página a 1 kHz con BW = 1 kHz | cae 1/√2 | < 1e-40 |
| rechazos y construcción | — | — |

Mutaciones a mano: **11** (fórmula del filtro ×2, τ, tiempo de subida, tiempos iguales, BW no
finito, C del generador, control del búfer, pin del condensador, vista sin filtro, página sin
BW): **11 detectadas**.

Tres primeros fallos de prueba eran míos: un `mpf` fuera de `workdps`, una división con
28 cifras y `QComboBox.findData`, que no encuentra un `Decimal` guardado como objeto Python. Se
corrigieron en la prueba.

## 3. Lo que queda abierto

- Respuesta de canal real (más de un polo), retardo de grupo y BW en el modo X-Y.
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, tras las olas 19–21; local, no CI)

**18 810 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf` ni `external`. Los 13
ficheros que leen la documentación, repetidos después de editarla: 875 pasan. Detalle en
`docs/testing/TEST-SUITE.md`.
