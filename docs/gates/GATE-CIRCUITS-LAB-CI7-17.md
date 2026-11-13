# Gate: CI-7 ola 17 — la sonda del osciloscopio y la C del voltímetro cargan (§8.10)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.10 · Gate previo `GATE-CIRCUITS-LAB-CI7-15.md` §4 (fila «capacidad de entrada del
multímetro, sonda ×1 de ≈ 100 pF, BW del generador y del osciloscopio: no modelados»).

## 1. Veredicto

**Hecho en parte, CI-7 sigue sin cierre formal.**

- **Sonda real del osciloscopio**: `realismo.con_sonda` añade `R ∥ C` entre las puntas de
  cada canal. Para la ×1 son 1 MΩ ∥ 100 pF (el «≈ 100 pF» del §8.10) y para la ×10,
  10 MΩ ∥ 15 pF. Son los mismos valores típicos (no normativos) que ya usaba
  `circuits.instrumentos.OSCILOSCOPIO`, y una prueba lo comprueba. La ×10 se modela ya
  compensada vista desde el circuito.
- **Voltímetro con capacidad de entrada** opcional (`c_entrada`, `c_voltimetro`). **No hay
  valor por defecto**: depende del aparato y el spec no da ninguno.
- `carga_instrumentos(..., multimetro=, sonda=, c_voltimetro=)`: un canal es una sonda física.
- `compara_lecturas` compara ahora también las **medidas** (`vmax`…) y, en AC, el **módulo**
  del fasor (clave `|m|`).
- Vista: combo «Sonda» en el osciloscopio (ideal / ×1 / ×10). La página corre ideal y cargado
  y enseña la desviación en la etiqueta de la sonda.
- **Sin hacer**: el ancho de banda del generador y del osciloscopio (el canal no filtra la
  traza) y la inductancia de la sonda y su masa.

## 2. Evidencia

`tests/test_circuits_ci7_ola17_sonda.py`: **26** pruebas.

| Qué | Oráculo independiente | Resultado |
|---|---|---|
| OP: ×1 sobre R_th = 1 MΩ | `Fraction(1, 2)` (C abierto) | a 7 cifras (es la precisión de la lectura OP) |
| AC: ×1 a 1 kHz y 100 kHz; ×10 a 1 kHz y 1 MHz | `H = Z_p/(R + Z_p)` con `mpmath` a 60 cifras | parte real e imaginaria < 1e-40 |
| AC: voltímetro 10 MΩ ∥ 100 pF | ídem | < 1e-40 |
| transitorio: escalón por 1 MΩ sobre la ×1 | `0,5·(1 − e^{−t/τ})`, τ = 50 µs | error máx. medido 3,3e-7; la prueba pide < 1e-5 (tolerancia del integrador TR con `reltol = 1e-5`) |
| comparación AC por módulo | `1/√(4 + x²)`, x = ωR_pC_p | < 1e-40 |
| construcción: R y C entre las dos puntas (también flotante), refs libres, original intacto, rechazos | valores fijos | — |
| página: combo, transitorio con ×1 baja `vmax`, sin carga una sola corrida | signo de la desviación | — |

Mutaciones a mano: **10** en `realismo.py` (valor de C, pin del condensador a masa, refs, sonda
con varios canales, multímetro apagado, C del voltímetro perdida, módulo del fasor, valor de una
medida, validación de C ≤ 0). Las 10 se detectan, pero la del pin a masa solo la detectaba una
prueba de otro fichero: se añadió una prueba directa con la sonda flotante.

Un primer intento de oráculo AC era erróneo por mi parte (tomaba `Quantity.value` de «1 kHz»
como 1 Hz), y otro (`x` calculado fuera de `workdps`, a 15 cifras). Los dos se corrigieron en la
prueba, no en el código.

## 3. Lo que queda abierto

- Ancho de banda del generador y del osciloscopio, sin modelar.
- Inductancia de la sonda y del cable de masa, sin modelar.
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 16, 17 y 18: **18 759 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`,
`perf` ni `external` (detalle en `docs/testing/TEST-SUITE.md`). Antes de lanzarla, la batería de
CI-7 y del laboratorio dio 1 fallo propio: la prueba de la página de la ola 15 esperaba una sola
fila de comparación y ahora también sale la medida `vdc`. Se actualizó esa prueba (comportamiento
buscado, no regresión).

> **Nota posterior (2026-11-13):** el ancho de banda del generador y del osciloscopio se hizo en
> `GATE-CIRCUITS-LAB-CI7-19.md`.
