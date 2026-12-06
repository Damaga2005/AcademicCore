# AerospaceLab — validación con problemas resueltos oficiales (regla 11)

> **Estado 2026-12-06.** Primer catálogo oficial del laboratorio aeroespacial. Cubre **solo** el corte
> de transferencias (`domain/circuits/orbital/{statement,transfers,interplanetary,problems}.py`; matriz en
> [`AEROSPACE_AE_TRANSFERS_MATRIX.md`](AEROSPACE_AE_TRANSFERS_MATRIX.md)). Ejecutado en local (Linux,
> Python 3.13); **la CI de GitHub no se ha ejecutado**. Una coincidencia valida solo el apartado nombrado,
> no la corrección general del motor (reglas 1-2).

## Fuente

TU Delft OpenCourseWare, **AE2104 *Flight and Orbital Mechanics***, lecture hours 21-24 «Interplanetary
flight», R. Noomen, 25-10-2012:

- enunciados y ejemplos resueltos: `AE2104-Orbital-Mechanics-Slides_11_12.pdf`
  (<https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_11_12.pdf>);
- respuestas oficiales de las preguntas: `Answers-questions-from-footnotes.pdf`
  (<https://ocw.tudelft.nl/wp-content/uploads/Answers-questions-from-footnotes.pdf>).

Descargados el 2026-12-06; texto extraído con `pdftotext -layout`. Los PDF **no** se guardan en el
repositorio (material de terceros): el test transcribe enunciado y cifra oficial y cita la pregunta. Aviso
de la propia web de OCW TU Delft: la plataforma se sustituirá a finales de 2026 y algunas URL pueden
cambiar.

**Por qué esta fuente.** La guía de Telecomunicación Espacial no tiene exámenes ni apuntes en el
repositorio (`AEROSPACE_LAB.md` §0.2). Se buscó un curso universitario público con enunciados **y**
soluciones numéricas impresas. Otras fuentes revisadas y descartadas en esta tanda:

- Braeunig, *Rocket & Space Technology* (problemas resueltos): la web devolvió HTTP 503 dos veces;
- MIT OCW 16.346, *Exercises 04*: los enunciados no traen solución numérica;
- ASU/IIT (M. Peet), lección 20, ejemplo «parking orbit 191.34 km → 35 781 km»: unidades canónicas
  (ER, TU) sin dar el radio terrestre ni μ, y cifras de 3 dígitos; no catalogado;
- TU Delft AE2104 diapositivas 10 y AE1102 diapositivas 7-8: las respuestas están en las notas, pero los
  enunciados están en imágenes que `pdftotext` no extrae; no catalogados.

## Método

- Test: `tests/test_aero_validacion_oficial_tudelft.py`.
- Cada caso **solo transcribe** el enunciado (datos con sus unidades, como texto «valor unidad»:
  `"1.3271E11 km^3/s^2"`, `"0.387 AU"`, `"70 deg"`) y la cifra oficial impresa. El motor hace todas las
  cuentas, incluidas las conversiones de unidad del enunciado y de la respuesta (km, AU, años, días,
  °/día). El test no deriva datos ni opera sobre lo que devuelve el motor.
- **Tolerancia**: una unidad del último dígito impreso de cada cifra oficial (media unidad por el
  redondeo de la cifra impresa y otra media por los redondeos intermedios de la solución, que no se
  conocen). Los enteros (N) se comparan exactos.
- **«yr»**: el mazo no define el año. El motor expresa años julianos (365,25 d). Con esa convención el
  periodo de la Tierra sale 1,000 yr (Q3a), como la cifra oficial; con 365 d saldría 1,001.
- Cada problema se resuelve además por segundo camino dentro del motor (`verified`), y
  `test_every_problem_verified_by_second_path` lo exige.

## Recuento

| Categoría | Apartados |
|---|---|
| En alcance (cifras de enunciados completos) | **60** |
| Resueltos por el motor y coinciden | **60** |
| Discrepan | **0** |
| No soportados (no numéricos) | **12** |
| Parciales (datos tomados de otra diapositiva; no cuentan como resueltos) | 8 cifras: 4 coinciden, 4 discrepan (`xfail` estricto) |
| Excluidos con motivo | 2 ejemplos |

Problemas de los 60 apartados: preguntas 1, 2, 3, 4, 6, 7 y 8 del mazo y el ejemplo de asistencia
gravitatoria en Marte (diapositiva 56), que trae todos sus datos. La pregunta 5 no existe en el mazo.

## Apartados en alcance

| Id | Cifra oficial | Motor | Unidad | Tolerancia | Resultado |
|---|---|---|---|---|---|
| Q1a-a_AU | 0.6935 | 0.6935 | AU | 0.0001 | coincide |
| Q1a-a_km | 103.7E6 | 1.037476e+08 | km | 1E+5 | coincide |
| Q1a-e | 0.442 | 0.4419611 | - | 0.001 | coincide |
| Q1b-T_s | 9.11E6 | 9113079 | s | 1E+4 | coincide |
| Q1b-T_yr | 0.289 | 0.288776 | yr | 0.001 | coincide |
| Q1c-Vinf_Tierra | 7.535 | 7.534807 | km/s | 0.001 | coincide |
| Q1c-Vinf_Mercurio | 9.615 | 9.614588 | km/s | 0.001 | coincide |
| Q1d-Vc_Tierra | 7.613 | 7.61268 | km/s | 0.001 | coincide |
| Q1d-Vc_Mercurio | 2.738 | 2.737619 | km/s | 0.001 | coincide |
| Q1e-dV_Tierra | 5.528 | 5.528063 | km/s | 0.001 | coincide |
| Q1e-dV_Mercurio | 7.627 | 7.627197 | km/s | 0.001 | coincide |
| Q1e-dV_total | 13.155 | 13.15526 | km/s | 0.001 | coincide |
| Q2a-a_AU | 3.360 | 3.36 | AU | 0.001 | coincide |
| Q2a-a_km | 502.7E6 | 5.02656e+08 | km | 1E+5 | coincide |
| Q2a-e | 0.548 | 0.547619 | - | 0.001 | coincide |
| Q2b-T_s | 9.72E7 | 9.718614e+07 | s | 1E+5 | coincide |
| Q2b-T_yr | 3.080 | 3.079643 | yr | 0.001 | coincide |
| Q2c-Vinf_Marte | 5.895 | 5.895403 | km/s | 0.001 | coincide |
| Q2c-Vinf_Jupiter | 4.276 | 4.276345 | km/s | 0.001 | coincide |
| Q2d-Vc_Marte | 3.315 | 3.315271 | km/s | 0.001 | coincide |
| Q2d-Vc_Jupiter | 32.293 | 32.29345 | km/s | 0.001 | coincide |
| Q2e-dV_Marte | 4.217 | 4.21718 | km/s | 0.001 | coincide |
| Q2e-dV_Jupiter | 13.576 | 13.57616 | km/s | 0.001 | coincide |
| Q2e-dV_total | 17.793 | 17.79334 | km/s | 0.001 | coincide |
| Q3a-TE_s | 3.16E7 | 3.155916e+07 | s | 1E+5 | coincide |
| Q3a-TE_yr | 1.000 | 1.000049 | yr | 0.001 | coincide |
| Q3b-TS_s | 9.30E8 | 9.299252e+08 | s | 1E+6 | coincide |
| Q3b-TS_yr | 29.468 | 29.46755 | yr | 0.001 | coincide |
| Q3d-Tsyn | 1.035 | 1.035181 | yr | 0.001 | coincide |
| Q3e-TNEO_s | 3.40E7 | 3.395544e+07 | s | 1E+5 | coincide |
| Q3e-TNEO_yr | 1.076 | 1.075983 | yr | 0.001 | coincide |
| Q3f-Tsyn_NEO | 14.171 | 14.17075 | yr | 0.001 | coincide |
| Q4b-TH_s | 9.68E8 | 9.675892e+08 | s | 1E+6 | coincide |
| Q4b-TH_yr | 30.661 | 30.66105 | yr | 0.001 | coincide |
| Q4c-t1 | -64.5 | -64.47752 | días desde t0 | 0.1 | coincide |
| Q4d-t2 | 11134.5 | 11134.47 | días desde t0 | 0.1 | coincide |
| Q6a-TH_s | 1.908E8 | 1.908209e+08 | s | 1E+5 | coincide |
| Q6a-TH_yr | 6.047 | 6.046749 | yr | 0.001 | coincide |
| Q6d-Tstay_s | 2.963E7 | 2.963346e+07 | s | 1E+4 | coincide |
| Q6d-Tstay_yr | 0.939 | 0.9390275 | yr | 0.001 | coincide |
| Q6d-N | 12 | 12 | - | exacto | coincide |
| Q7a-TH_s | 9.113E6 | 9113079 | s | 1E+3 | coincide |
| Q7a-TH_yr | 0.289 | 0.288776 | yr | 0.001 | coincide |
| Q7d-Tstay_s | 5.779E6 | 5779321 | s | 1E+3 | coincide |
| Q7d-Tstay_yr | 0.183 | 0.1831356 | yr | 0.001 | coincide |
| Q7d-N | -1 | -1 | - | exacto | coincide |
| Q8a-a | -1267000 | -1267000 | km | 1 | coincide |
| Q8a-e | 1.158 | 1.157853 | - | 0.001 | coincide |
| Q8b-VJupiter | 13.061 | 13.06124 | km/s | 0.001 | coincide |
| Q8e-Vsat1 | 6.707 | 6.707059 | km/s | 0.001 | coincide |
| Q8e-Vsat2 | 22.276 | 22.27571 | km/s | 0.001 | coincide |
| Q8f-dE | 225.611 | 225.6113 | km^2/s^2 | 0.001 | coincide |
| EjGA-a | -2677.0 | -2677 | km | 0.1 | coincide |
| EjGA-e | 2.396 | 2.395854 | - | 0.001 | coincide |
| EjGA-theta_lim | 114.67 | 114.6698 | deg | 0.01 | coincide |
| EjGA-bending | 49.34 | 49.33955 | deg | 0.01 | coincide |
| EjGA-VMars | 24.158 | 24.15818 | km/s | 0.001 | coincide |
| EjGA-Vsat1 | 22.780 | 22.7805 | km/s | 0.001 | coincide |
| EjGA-Vsat2 | 26.082 | 26.08226 | km/s | 0.001 | coincide |
| EjGA-dE | 80.667 | 80.66664 | km^2/s^2 | 0.001 | coincide |


## Parciales (no cuentan como resueltos)

- **Ej38** (diapositiva 38, Tierra → Marte): da a = (1 + 1,52)/2 AU, pero no μ del Sol ni la UA. El test
  los toma de las preguntas del mismo mazo.
- **Ej40** (diapositiva 40, fechas Tierra → Marte): da θ_Tierra = 100,46°, θ_Marte = 355,45°,
  a_Marte = 1,52 AU y μ del Sol, pero no la UA (el test usa 149,6·10⁶ km, como las preguntas).

| Id | Cifra oficial | Motor | Unidad | Tolerancia | Resultado |
|---|---|---|---|---|---|
| Ej38-TH_s | 22.3E6 | 2.231779e+07 | s | 1E+5 | coincide |
| Ej38-TH_d | 258.3 | 258.3078 | días | 0.1 | coincide |
| Ej40-TH_d | 258 | 258.3078 | días | 1 | coincide |
| Ej40-nTierra | 0.9856 | 0.9855776 | °/día | 0.0001 | coincide |
| Ej40-TH_yr | 0.709 | 0.7072082 | yr | 0.001 | discrepa (xfail estricto) |
| Ej40-nMarte | 0.5241 | 0.525927 | °/día | 0.0001 | discrepa (xfail estricto) |
| Ej40-t1 | 456 | 458.6985 | días desde t0 | 1 | discrepa (xfail estricto) |
| Ej40-t2 | 715 | 717.0063 | días desde t0 | 1 | discrepa (xfail estricto) |

**Diagnóstico de las 4 discrepancias de Ej40 (no demostrado).** Las cifras impresas son compatibles con
a_Marte ≈ 1,524 AU (la tabla de la diapositiva 6 da 1,524) y no con el 1,52 AU que escribe el ejemplo.
Además, el «0,709 yr» impreso no cuadra con su propio «258 days»: con año juliano son 0,706 yr. El motor
usa el dato del enunciado y **no se ha cambiado** para que coincida. Si algún día coincidiera, el `xfail`
estricto falla y obliga a revisar este catálogo.

## No soportados (no numéricos)

| Apartado | Motivo |
|---|---|
| Q3c | derivación de la fórmula del periodo sinódico |
| Q3g | discusión cualitativa |
| Q4a | derivación de las fórmulas de t1 y t2 |
| Q4c-fecha, Q4d-fecha | fecha de calendario («about October 28, 2009», «about June 26, 2040»): el motor da días desde t0 y no tiene calendario |
| Q4e | respuesta cualitativa |
| Q6b, Q6c, Q7b, Q7c | derivaciones |
| Q8c, Q8d | derivaciones de cos θ_lim = −1/e y ΔΨ = 2θ_lim − π |

## Excluidos

| Ejemplo | Motivo |
|---|---|
| Receta (diapositivas 27-28), Tierra (185 km) → Marte (500 km) | el ejemplo no da la distancia de Marte, ni μ, ni radios, ni la UA. Con los datos de otras diapositivas (Marte a 1,52 AU de la pregunta 2, o 1,524 AU de la tabla de la diapositiva 6) no coincide. Las cifras impresas son compatibles con ~1,5237 AU, que el mazo no da. No se elige un dato para que cuadre |
| Tabla de destinos (diapositiva 29) | sin datos de entrada en la diapositiva |

## Lo que no se demuestra

- Corrección general del motor: solo estos 60 apartados.
- Ninguna parte de la mecánica orbital de órbitas terrestres (Hohmann LEO → GEO, cambio de plano,
  propagación, elementos ↔ vector de estado, J2, huella, visibilidad): **sin caso oficial** todavía.
- La traza paso a paso (E0), la interfaz y los ejercicios del laboratorio: no existen para este corte.

## Cómo reproducir

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_tudelft.py -rxX
```

Resultado observado el 2026-12-06: `66 passed, 4 xfailed` (60 casos en alcance, 4 parciales que
coinciden, la comprobación de segundo camino y el recuento; 4 discrepancias parciales como `xfail`
estricto).
