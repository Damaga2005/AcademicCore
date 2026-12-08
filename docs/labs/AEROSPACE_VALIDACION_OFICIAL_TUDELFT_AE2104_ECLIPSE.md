# AerospaceLab — validación oficial: eclipse máximo 2D (TU Delft AE2104, diapositivas 10, Q1 y Q4)

> **Estado 2026-12-08.** TV-19 pasa de PARCIAL a **OFICIAL**: **9/9 cifras coinciden**, 0 discrepan, 0 no soportadas
> y 0 parciales.
>
> La Q4d («difference in eclipse length») la calcula ahora el motor con `comparar_eclipse`. Antes era una resta en
> el test, lo que contraviene la regla 11.
>
> Ejecutado en local; **sin CI de GitHub**. Valida solo estas preguntas (reglas 1-2).

## Fuente

- **Curso:** TU Delft OpenCourseWare, AE2104 «Flight and Orbital Mechanics».
- **Diapositivas:** «Slides 10» (Eclipse), pregunta 1 (diap. 8) y pregunta 4 (diap. 22).
- **Respuestas:** impresas bajo cada pregunta.
- **Descarga:** <https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_10.pdf>.

## Casos (`tests/test_aero_validacion_oficial_tudelft_ae2104_eclipse.py`)

μ = 398600.4415 km³/s², situación 2D (β = 0). Tolerancia: una unidad del último dígito impreso.

| Caso | Entrada pública | Oficial | Motor |
|---|---|---:|---:|
| Q1a T (s), 800 km | `orbita_circular` | 6052.4 | 6052.414 |
| Q1b T_ecl (min) | `fraccion_eclipse(...).duration_min` | 35.1 | 35.133 |
| Q1c a (km), 23h56m4s | `orbita_circular(period=)` | 42164.14 | 42164.140 |
| Q1d T_ecl (min) | `fraccion_eclipse(period=)` | 69.4 | 69.414 |
| Q4a T (s), a = 7178.137 km | `orbita_circular(r=)` | 6052.4 | 6052.414 |
| Q4a T (min) | `.period_min` | 100.87 | 100.874 |
| Q4b T_ecl, R = 6356.753 km | `comparar_eclipse(...).first` | 34.93 | 34.926 |
| Q4c T_ecl, R = 6378.137 km | `comparar_eclipse(...).second` | 35.13 | 35.133 |
| Q4d diferencia (min) | `comparar_eclipse(...).difference_min` | 0.20 | 0.2072 |

**Q4d.** La fuente resta las cifras ya redondeadas (35.13 − 34.93). El motor da 0.2072:
- está dentro de la tolerancia de una unidad (0.01);
- con 2 decimales redondearía a 0.21, y `test_q4d_redondeo_documentado` lo fija.

**Transcripción.** Q4 da el semieje mayor de una órbita circular, así que se transcribe como su radio, `r`.

## Motor

- **Vista:** `EclipseFraction.duration_min`.
- **Entrada pública:** `comparar_eclipse(body_radius_1, body_radius_2, mu, beta, r | period)` → `EclipseComparison`.
  - Da las dos duraciones y la diferencia (2.º − 1.º).
  - **Segundo camino con β = 0:** ΔT = (asin(R2/r) − asin(R1/r))·T/π.

## Evidencia independiente y mutaciones

`test_comparar_eclipse_dominio`, en `tests/test_aero_tierra_visibilidad.py`:
- comprueba la antisimetría;
- comprueba que con radios iguales la diferencia es 0;
- con β = 20°, iguala el resultado a dos `fraccion_eclipse` y lo contrasta en float;
- contrasta en float el caso β = 0;
- comprueba los rechazos.

Mutaciones:
- **Mueren 4 de 5:** orden de la resta, factor de minutos (×2) y orden de las asin.
- **Equivalente:** quitar la guarda de R2. Con ella fuera, `eclipse_fraction` rechaza igualmente la altitud negativa.

## Qué no prueba

- La sombra cónica y la penumbra (TV-11).
- β ≠ 0 frente a una fuente oficial.
- Órbitas elípticas.
