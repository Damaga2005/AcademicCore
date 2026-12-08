# Informe · CA_EXTRA · PLL, convertidores, ruido y estabilidad

Fecha: 2026-12-07 · Colección: CA_EXTRA · Fuentes en `C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf\CA_EXTRA` · Detalle caso por caso en `CATALOGO.md`.

## Recuento

Casos intentados: **14** (el máximo pedido era 15).

| Estado | Nº | Casos |
|---|---:|---|
| coincide | **1** | CA-EXTRA-05 |
| discrepa | 0 | — |
| parcial | 2 | CA-EXTRA-07, CA-EXTRA-10 |
| no soportado | 8 | CA-EXTRA-01, 02, 03, 04, 06, 08, 09, 14 |
| excluido | 3 | CA-EXTRA-11, 12, 13 |

En alcance (enunciado y respuesta oficial transcribibles): **11**; de ellos el motor produce alguna magnitud comparada en **3** (05, 07, 10) y en **1** la respuesta coincide.
Solo «coincide» cuenta como resuelto: un conjunto que coincide valida solo esos ejercicios, no al motor en general.

Por tema: PLL 7 casos (1 coincide, 1 parcial, 5 no soportados), convertidores 3 (1 parcial, 2 no soportados), ruido 3 (3 excluidos), estabilidad 1 (no soportado).

## Qué se hizo

- Se leyeron los siete PDF. Tienen solución oficial `pll_solucion_uc3m.pdf` (para los 4 problemas de `pll_problemas_uc3m.pdf`), `pll_unr.pdf` (ejemplos intercalados), `convertidores_unr.pdf` y `estabilidad_unr.pdf`. No la tienen `ruido_uva.pdf` ni `ruido_unr.pdf`.
- Los PDF son texto + figuras rasterizadas; el enunciado y los datos se transcribieron solo cuando están en texto. Ningún caso necesitó netlist.
- Se llamó al motor solo en los casos en que produce la magnitud pedida:
  - CA-EXTRA-05: `calc_pll(kd="1", ko="6283.185307179586", tau="0.0006366197723675814", n="1", simula=True, detector="triangular")` → fn = 499,9999999999999587 Hz, ζ = 0,2499999999999999983. Oficial: ξ = 0,25. **Coincide.**
  - CA-EXTRA-07: `calc_pll(kd="1", ko="28200", tau="1e-3", n="1", theta_max="1.5707963267948966", simula=True, detector="triangular")` → hold = 44296,4564156160841200 rad/s = 7049,9999999999999137 Hz. Oficial: 44296 1/s = 7050 Hz. Coincide esa parte; el rango de captura no lo produce el motor → **parcial**.
  - CA-EXTRA-10: `calc_adc(n="12", vfs="10 V", fin="1 kHz")` → LSB = 2,44140625 mV, SQNR = 74,00 dB, fs_min = 2000 Hz. Oficial: LSB = 2,442 mV, fs ≥ 2 kHz. Coinciden ambos; Vref = 10,002442 V y fclock > 26,46 kHz no los produce el motor → **parcial**.
- En los tres casos el propio motor devolvió sello «verificado» (simulación RK4 del lazo y segundo camino de N recompuesto).

## Casos no soportados (el motor no produce la magnitud)

- **PLL (01-04, 06):** `calc_pll` solo modela un lazo único de segundo orden con filtro RC de retardo. No hay síntesis de frecuencia con divisores, mezcladores y contadores programables, ni diseño de filtros polo-cero (PI) a partir de ωn y ζ, ni tiempo de captura ni tiempo de transición de un sintetizador.
- **Convertidores (08, 09):** `calc_dac`/`calc_adc` parten de N, Vref o Vfs dados; no existe el diseño inverso (N de bits a partir de resolución/exactitud, Vref del fondo de escala, fclock del SAR).
- **Estabilidad (14):** `solve_estabilidad` hace análisis directo de una T(s) dada; el ejercicio pide crear β(s) para ubicar los polos. No hay síntesis de compensación.

## Excluidos

- CA-EXTRA-11, 12 y 13 (ruido, UVa y UNR): los documentos son prácticas de problemas sin solución publicada; no hay respuesta oficial que contrastar. El problema 12 además pide una gráfica.

## Carencias del motor (anotadas, no implementadas aquí)

- PLL: no modela sintetizadores con divisor de doble módulo ni filtros polo-cero (solo RC); no da rango de captura, error de fase estático ni tiempo de captura.
- Convertidores: faltan las síntesis inversas (bits↔resolución, Vref↔fondo de escala, reloj del SAR).
- Estabilidad: falta la síntesis de la red de compensación para una ubicación de polos objetivo.
- Ruido: nada que anotar como carencia del motor, porque el material no trae respuestas oficiales; el cálculo del ruido de una red existe (`ruido_circuito.analiza_ruido`, `calc_ruido`) y podría usarse si se consiguen versiones resueltas.

## Qué queda pendiente

- Conseguir versiones resueltas de `ruido_uva.pdf` y `ruido_unr.pdf` para poder catalogar el tema de ruido con respuestas oficiales.
- Revisar la errata de factor 100 en las τ1, τ2 oficiales del Ejercicio 4 de UC3M (ver CA-EXTRA-04).
- Si se implementan los modelos de PLL con filtro polo-cero y la síntesis de divisores, volver a intentar los casos 01-04 y 06.

## Material

`docs/labs/ci9_ejercicios_reales/CA_EXTRA/` contiene `CATALOGO.md`, `INFORME.md` y `redes/` (vacío, con `LEEME.md`). No se editó código del motor ni nada fuera de esta carpeta, y no se ejecutó la suite completa de tests; solo comandos dirigidos (extracción de texto de los PDF y ejecución de las tres calculadoras de la API pública).
