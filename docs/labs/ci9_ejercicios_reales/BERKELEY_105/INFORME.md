# Informe · BERKELEY_105 · UC Berkeley EE 105

Fecha: 2026-12-08 · Colección: BERKELEY_105 · 10 casos intentados (máximo permitido).

## Recuento

| Estado | Nº | Casos |
|---|---|---|
| En alcance (intentados) | 10 | BERKELEY-105-01 … BERKELEY-105-10 |
| Coincide | 2 | 06, 09 |
| Discrepa | 0 | — |
| Parcial | 5 | 01, 02, 05, 08, 10 |
| No soportado | 3 | 03, 04, 07 |
| Excluido (fuera de los 10) | — | ver abajo |

Revisión del 2026-12-10: 09 pasa a coincide (`calc_bjt_desde_gm`) y 06 tiene por fin prueba con su id
(`tests/test_circuits_berkeley_105_oficial.py`). Solo 06 y 09 cuentan como resueltos por el motor. Este
conjunto valida únicamente esos ejercicios, no el motor en general.

## Fuentes usadas

- `FINAL.pdf` y `FINAL_solution.pdf` (preguntas 3 y 4; las soluciones de las preguntas 1, 2,
  5 y 6 están escaneadas como imagen y no se pudieron leer).
- `H4.pdf` y `H4_Q2_solution.pdf` (solo la pregunta 2 tiene solución publicada).

Descargadas con `curl.exe` desde `https://people.eecs.berkeley.edu/~boser/courses/105/assignments/`.

## Qué queda pendiente

- **FINAL preguntas 1, 2, 5 y 6**: su solución está en imágenes escaneadas de
  `FINAL_solution.pdf` (págs. 1-2 y 5-6), sin capa de texto; haría falta OCR o visión.
- **H4 preguntas 1, 3, 4 y 5**: el curso no publicó solución (solo la de H4 Q2).
- **H1-H3, H5-H14, MT1 y MT2**: sin solución publicada; no trabajados.
- **H4 Q2(a)**: fila nominal 0 %/0 %; es la definición del punto de trabajo y no se contó.
- **Dentro de los casos 08 y 10** (no suman al recuento): el valor de `IC` de la pregunta 3
  y el diseño de `W`/`IDD` y `VBias,min` de la pregunta 4 no se obtienen con el motor; solo se
  comprobaron sus parámetros de pequeña señal.

## Carencias del motor detectadas (no se implementan aquí)

1. **Sin diseño inverso.** `calc_rc_tau` y `calc_filtro_rc` exigen `R` (no lo despejan de
   `τ` y `C`); no hay calculadora que pase de `gm` a `IC` ni de `gm`/`fB` a `W` o `ID` del MOS.
   Los casos 08, 09 y 10 no pueden resolverse de verdad por eso.
2. **BJT sin efecto Early en la corriente.** `calc_espejo` usa `VA` solo para `Rout`, y el
   modelo Ebers-Moll del solver DC no tiene parámetro `VA`; el 6,6 % oficial del caso 07 no
   se produce.
3. **BJT sin temperatura.** El modelo usa `Is`, `Bf`, `Br`, `Nf`, `Nr`, `Vt` y `polarity`
   fijos; las líneas `.temp` del netlist se ignoran (el `Vt` sigue siendo el de 300 K). Los
   casos 03 y 04 quedan sin soporte, y sus respuestas oficiales son cualitativas.
4. **Sin modelo MOS de ancho de banda/cascodo para diseño.** `calc_gbw_etapa` es híbrido-π
   de BJT; con el drenador cargado por `RL = 2 kΩ` da `fH ≈ 420 MHz`, no los 800 MHz del
   enunciado, que usa el `Cgd` visto por el nodo cascodo.
5. **`Vt = 25 mV` del examen no se puede pasar al modelo BJT.** El motor usa `kT/q` a 300 K
   = 25,8649 mV (3,4 % de diferencia, dentro del 5 % del curso pero no exacta).
6. **Sin calculadora de corriente de referencia frente a la alimentación.** La corriente de
   `RB` en el espejo (y su cambio del 23 % al pasar de 5 V a 6 V) solo sale con el solver DC,
   y para ello hay que darle `RB` y `VB`, que el enunciado no publica.

## Comprobaciones ejecutadas

- Llamadas públicas a las calculadoras (`calc_espejo`, `calc_impedancia`, `calc_bjt_modelos`,
  `calc_mos_ps`) con los argumentos de cada caso del `CATALOGO.md`.
- `parse_spice` + `resuelve_dc_completo` sobre las 8 redes de `redes/` (nominales y
  variantes de los casos 01, 02 y 05), leyendo `I(Q1:C)`, `I(Q2:C)` y `V(3)`.
- Comprobación de que `.temp 240` no cambia `Vt` ni `Is` del modelo BJT.

No se ejecutó la suite completa de tests. No se editó código del motor ni nada fuera de
`docs/labs/ci9_ejercicios_reales/BERKELEY_105/`.