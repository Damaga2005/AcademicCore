# AerospaceLab — validación con problemas resueltos oficiales (regla 11)

> **Estado 2026-12-06.** Primer catálogo oficial del laboratorio aeroespacial. Cubre **solo** el corte
> de transferencias (`domain/circuits/orbital/{statement,transfers,interplanetary,problems}.py`; matriz en
> [`AEROSPACE_AE_TRANSFERS_MATRIX.md`](AEROSPACE_AE_TRANSFERS_MATRIX.md)). Ejecutado en local (Linux,
> Python 3.13); **la CI de GitHub no se ha ejecutado**. Una coincidencia valida solo el apartado nombrado,
> no la corrección general del motor (reglas 1-2).
>
> **2026-12-07.** Añadida al final la parte espacial de tres exámenes AE2104 (2010-2012): 51 apartados
> coinciden, 6 discrepan (`xfail` estricto), 26 no soportados. Motor nuevo: perturbaciones, repetición
> sol-síncrona, secuencias de cambio de plano, fase coorbital y salida tangente.
>
> **2026-12-08.** Fechas de calendario: el motor (`orbital/calendar_dates.py`, `ae-calendar/1`) convierte
> t0 + Δt en fecha. P4c-fecha y P4d-fecha pasan de no soportados a coincidentes; las dos fechas del ejemplo
> de la diapositiva 40 (parcial) discrepan por la misma causa que sus días.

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
| Fechas de calendario que coinciden (desde 2026-12-08) | **2** (P4c, P4d) |
| Discrepan | **0** |
| No soportados (no numéricos) | **10** (12 hasta el 2026-12-07) |
| Parciales (datos tomados de otra diapositiva; no cuentan como resueltos) | 8 cifras: 4 coinciden, 4 discrepan (`xfail` estricto); 2 fechas: discrepan (`xfail` estricto) |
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

**Fechas de calendario** (`test_official_date_case`; t0 = «January 1, 2010» transcrito del enunciado;
tolerancia un día: una unidad del último campo impreso, el día, y la solución escribe «about»):

| Id | Fecha oficial | Motor (UT) | Tolerancia | Resultado |
|---|---|---|---|---|
| Q4c-fecha | about October 28, 2009 | 2009-10-28 12:32:22 | 1 día | coincide |
| Q4d-fecha | about June 26, 2040 | 2040-06-26 11:19:38 | 1 día | coincide |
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
| Ej40-t1-fecha | April 1, 2001 | 2001-04-04 04:45:47 | 1 día | discrepa (xfail estricto) |
| Ej40-t2-fecha | Dec 16, 2001 | 2001-12-18 12:09:01 | 1 día | discrepa (xfail estricto) |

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
- Mecánica orbital de órbitas terrestres: desde el 2026-12-07 tienen caso oficial (exámenes AE2104, sección
  final) la Hohmann LEO → LEO, el cambio de plano y sus secuencias, el radio GEO, los coeficientes de J2
  (norte-sur) y J2,2 (este-oeste), la repetición sol-síncrona, el eclipse cilíndrico con β = 0 y la fase
  coorbital. Siguen **sin caso oficial**: propagación, elementos ↔ vector de estado, tasas J2 seculares,
  huella y visibilidad.
- La traza paso a paso (E0), la interfaz y los ejercicios del laboratorio: no existen para este corte.

## Cómo reproducir

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_tudelft.py -rxX
```

Resultado observado el 2026-12-06: `66 passed, 4 xfailed` (60 casos en alcance, 4 parciales que
coinciden, la comprobación de segundo camino y el recuento; 4 discrepancias parciales como `xfail`
estricto).

Resultado observado el 2026-12-08: `68 passed, 6 xfailed` (se añaden las 2 fechas de P4 que coinciden y
las 2 fechas parciales de la diapositiva 40 como `xfail` estricto). Tests de dominio del calendario:
`python -m pytest -p no:cacheprovider tests/test_aero_calendario.py`.


## Exámenes AE2104 2010-2012, parte espacial (2026-12-07)

Fuente: TU Delft OCW, AE2104 *Flight and Orbital Mechanics* (R. Noomen). Enunciados y soluciones oficiales
de octubre de 2010, enero de 2011 y noviembre de 2012 («Exam_AE2104_…pdf» y «Solutions_AE2104_…pdf»),
descargados el 2026-12-07 y pasados a texto con `pdftotext`. Test:
`tests/test_aero_validacion_oficial_tudelft_examenes.py`. Mismas reglas que el mazo anterior: el test solo
transcribe el enunciado («valor unidad») y la cifra impresa, y la tolerancia es una unidad del último dígito
impreso.

Dos datos se transcriben por definición y no como número del enunciado: la distancia Tierra-Sol de 1 AU
(2011 P4, «planeta X») y δ = 0 de un geoestacionario (2011 P3d, 2012 P4d).

Motor nuevo (puntos de entrada en `orbital/problems.py`):

- `perturbations.py` (`ae-perturbations/1`): coeficiente de a_NS de J2 (−3μJ2R²/r⁴), de a_EW de J2,2
  (−6μJ2,2R²cos δ/r⁴), longitudes de equilibrio λ2,2 + k·90°, y aceleración perturbadora máxima de un tercer
  cuerpo coplanario. Segundo camino: derivada numérica del potencial (P2 por la recurrencia de Bonnet), y una
  malla vectorial de 36 × 36 configuraciones para el tercer cuerpo.
- `orbit_design.repeat_sun_synchronous`: T = k·TE·TES/[j(TES − TE)], a e i. Segundo camino: deriva por
  revolución con Ω̇ de `j2_rates`.
- `mission.py` (`ae-mission/1`): secuencias de giro de plano y Hohmann, fase coorbital y salida
  heliocéntrica tangente con V∞ (a, e, θ de llegada, E, M y tiempo de vuelo).
- Propiedades de presentación en km, km/s, min, % y años (las calcula el motor), y la magnitud
  `gravitational_constant` en `statement.py`.

Defecto encontrado por los tests de dominio antes de publicar: el segundo camino del tercer cuerpo
colocaba mal un cuerpo **interior** (fase π en vez de 0) y daba `verified = False`. Se corrigió y hay
un test para ese caso.

### Recuento

| Categoría | Número |
|---|---|
| En alcance y coinciden (numéricos) | 50 |
| En alcance y coinciden (texto: «lower») | 1 |
| Discrepan (`xfail` estricto) | 6 |
| No soportados (derivaciones, bocetos, cualitativos, sin cifra impresa) | 26 |
| Excluidos (mecánica de vuelo de aviones, P1-P3 de 2010 y P1-P2 de 2011 y 2012) | 3 bloques |

### Apartados que coinciden

| Id | Oficial | Motor | Unidad | Tolerancia | Resultado |
|---|---|---|---|---|---|
| 2010-Q4c-aNS_J2 | -0.0235 | -0.02351747495 | m/s^2 (× sin δ cos δ) | 0.0001 | coincide |
| 2010-Q5d-T | 6027.9 | 6027.900273 | s | 0.1 | coincide |
| 2010-Q5d-a | 7158.74 | 7158.742130 | km | 0.01 | coincide |
| 2010-Q5e-i | 98.53 | 98.52620980 | deg | 0.01 | coincide |
| 2010-Q6c-Vc1 | 7.793 | 7.793152105 | km/s | 0.001 | coincide |
| 2010-Q6c-Vc2 | 7.669 | 7.668558173 | km/s | 0.001 | coincide |
| 2010-Q6d-dV1 | 0.063 | 0.06254391833 | km/s | 0.001 | coincide |
| 2010-Q6d-dV2 | 0.062 | 0.06204192355 | km/s | 0.001 | coincide |
| 2010-Q6d-dVtot | 0.125 | 0.1245858419 | km/s | 0.001 | coincide |
| 2010-Q6e-dV_plano_185 | 3.480 | 3.479644223 | km/s | 0.001 | coincide |
| 2010-Q6f-dV_plano_y_Hohmann | 3.604 | 3.604230065 | km/s | 0.001 | coincide |
| 2010-Q6g-dV_Hohmann_y_plano | 3.549 | 3.548598845 | km/s | 0.001 | coincide |
| 2010-Q7b-TH_s | 9.676E8 | 967589236.1 | s | 1E+5 | coincide |
| 2010-Q7b-TH_yr | 30.66 | 30.66105268 | yr | 0.01 | coincide |
| 2010-Q7c-t1_d | 58.02 | 58.02028458 | días desde 1-1-2010 | 0.01 | coincide |
| 2010-Q7d-t2_d | 11256.9 | 11256.96978 | días desde 1-1-2010 | 0.1 | coincide |
| 2010-Q7d-t2_yr | 30.820 | 30.81990356 | yr desde 1-1-2010 | 0.001 | coincide |
| 2011-Q3a-aGEO | 42164.14 | 42164.14009 | km | 0.01 | coincide |
| 2011-Q3d-aEW_J22 | -5.59E-8 | -5.59009987E-8 | m/s^2 (× sin 2(λ−λ22)) | 1E-10 | coincide |
| 2011-Q3e-equilibrio_mod90 | -14.9 | -14.90000000 | deg | 0.1 | coincide |
| 2011-Q3e-periodo_90 | 90 | 90 | deg | 1 | coincide |
| 2011-Q4c-acc_max | 1.0516E-11 | 1.05157608E-11 | m/s^2 | 1E-15 | coincide |
| 2011-Q6a-a | 3.1 | 3.100000000 | AU | 0.1 | coincide |
| 2011-Q6a-e | 0.6774 | 0.6774193548 | - | 0.0001 | coincide |
| 2011-Q6a-TH_s | 86E6 | 86126734.09 | s | 1E+6 | coincide |
| 2011-Q6a-TH_d | 996.84 | 996.8372001 | días | 0.01 | coincide |
| 2011-Q6a-TH_yr | 2.73 | 2.729191513 | yr | 0.01 | coincide |
| 2011-Q6b-Vsat | 38.575 | 38.57508154 | km/s | 0.001 | coincide |
| 2011-Q6b-VTierra | 29.784 | 29.78420606 | km/s | 0.001 | coincide |
| 2011-Q6b-Vinf | 8.791 | 8.790875480 | km/s | 0.001 | coincide |
| 2011-Q6c-Vhelio | 40.284 | 40.28420606 | km/s | 0.001 | coincide |
| 2011-Q6d-e | 0.8293 | 0.8293531893 | - | 0.0001 | coincide |
| 2011-Q6e-theta | 141.40 | 141.4049627 | deg | 0.01 | coincide |
| 2011-Q6f-dt_s | 0.436E8 | 43670040.21 | s | 1E+5 | coincide |
| 2011-Q6f-dt_yr | 1.38 | 1.383820069 | yr | 0.01 | coincide |
| 2012-Q3c-eclipse_800 | 34.8 | 34.82870051 | % | 0.1 | coincide |
| 2012-Q3c-eclipse_GEO | 4.8 | 4.833604493 | % | 0.1 | coincide |
| 2012-Q4c-aGEO | 42164.140 | 42164.14009 | km | 0.001 | coincide |
| 2012-Q4d-aEW_J22 | -5.59E-11 | -5.59009987E-11 | km/s^2 (× sin 2(λ−λ22)) | 1E-13 | coincide |
| 2012-Q4e-lambda_1 | 75.1 | 75.10000000 | deg | 0.1 | coincide |
| 2012-Q4e-lambda_2 | 165.1 | 165.1000000 | deg | 0.1 | coincide |
| 2012-Q4e-lambda_3 | 255.1 | 255.1000000 | deg | 0.1 | coincide |
| 2012-Q4e-lambda_4 | 345.1 | 345.1000000 | deg | 0.1 | coincide |
| 2012-Q5b-T_s | 5553.6 | 5553.624273 | s | 0.1 | coincide |
| 2012-Q5b-T_min | 92.56 | 92.56040456 | min | 0.01 | coincide |
| 2012-Q5c-Vcirc | 7.669 | 7.668558173 | km/s | 0.001 | coincide |
| 2012-Q5d-shift | 6 | 6.000000000 | deg/rev | 1 | coincide |
| 2012-Q5e-Tt_s | 5461.1 | 5461.063869 | s | 0.1 | coincide |
| 2012-Q5e-Tt_min | 91.02 | 91.01773115 | min | 0.01 | coincide |
| 2012-Q5g-Vapo | 7.625 | 7.625232067 | km/s | 0.001 | coincide |
| 2012-Q5a-sentido | lower | lower | texto | igualdad | coincide |

### Discrepancias (`xfail` estricto contra la cifra impresa)

| Id | Oficial | Motor | Unidad | Diagnóstico |
|---|---|---|---|---|
| 2010-Q7c-t1_s | 5013056.3 | 5012952.588 | s | motor 5012952.6 s (58.0203 d); la cifra oficial son 58.0214 d. Los días impresos (58.02) coinciden; la cifra en segundos no se reproduce (diagnóstico no demostrado: redondeos intermedios de la solución) |
| 2011-Q6d-a_km | 8.7657E8 | 876664494.2 | km | motor 8.76664E8 km con V = 40.284206 km/s; con V redondeada a 40.284 km/s la vis-viva da 8.76568E8 km = 5.8594 AU, la cifra oficial: redondeo intermedio |
| 2011-Q6d-a_AU | 5.859 | 5.860056779 | AU | motor 5.86006 AU; idem (V redondeada a 40.284 km/s) |
| 2011-Q6f-dt_d | 504.86 | 505.4402802 | días | motor 505.44 d (4.36700E7 s); 504.86 d son 4.3620E7 s. La cifra en segundos (0.436E8) y en años (1.38) coinciden con su tolerancia; diagnóstico no demostrado: compatible con a y e redondeados |
| 2012-Q5f-a | 6702.602 | 6702.613600 | km | motor 6702.614 km con T_t = 5461.064 s; 6702.602 km corresponde a T_t ≈ 5461.05 s, que la solución no imprime (ni con su 5461.1 s: daría 6702.643 km). No reproducido |
| 2012-Q5h-dV | 0.088 | 0.08665221106 | km/s | motor 0.0867 km/s; la propia solución escribe 2(7.669 − 7.626), que son 0.086, no 0.088: error aritmético de la solución impresa |

Solo la de 2011 P6d está explicada y comprobada (con V redondeada se reproduce la cifra). La de 2012 P5h es
un error aritmético visible en la propia solución. Las otras tres no se reproducen y su causa no se ha
demostrado.

### No soportados

Las derivaciones y expresiones simbólicas (2010 P4a-b, P5c, P7a; 2011 P3b-c; 2012 P4a-b), los bocetos
(2010 P4d; 2011 P4a-b), las respuestas cualitativas o definiciones (2010 P5a-b, P6a-b, P7e; 2011 P5a-d;
2012 P3a-b, P3d-e y el argumento de P5a), y 2011 P6f-E/M, porque la solución no imprime ni E ni M. Lista
completa en `UNSUPPORTED` del test.

### Lo que no se demuestra

- Corrección general: solo estos 51 apartados.
- La fase coorbital solo se ha validado bajando la órbita. Subirla (objetivo por detrás) solo tiene un
  oráculo en coma flotante.
- La salida tangente solo se ha validado hacia un planeta exterior. Las órbitas hiperbólicas respecto al
  Sol y la salida hacia dentro fallan cerradas (UNSUPPORTED).
- El tercer cuerpo supone órbitas circulares coplanarias. El máximo cerrado se contrasta con una malla de
  10°, que no es una búsqueda continua.

### Cómo reproducir

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_tudelft_examenes.py tests/test_aero_perturbaciones_mision.py -rxX
```
