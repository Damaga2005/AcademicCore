# AerospaceLab — validación oficial: exámenes TU Delft AE1102 (enero 2011 y enero 2012, parte espacial)

**Fuente.** TU Delft OpenCourseWare, *Introduction to Aerospace Engineering II* (AE1102), pestaña de exámenes.
PDF descargados el 2026-12-08 de <https://ocw.tudelft.nl/wp-content/uploads/> y extraídos con `pdftotext -layout`:
- `Exam_AE1102_Jan2011.pdf` (enunciado) y `Answers_AE1102_Jan2011.pdf` (respuestas oficiales), preguntas 3 y 4.
- `Exam_AE1102_Jan2012_incl_answers.pdf` (31-ene-2012, tipo test con la respuesta oficial marcada), «Space» C y D.
  Constantes de la hoja del examen: μ = 398601.3 km³/s², Re = 6378 km, g0 = 9.81 m/s².

Otros ficheros de la misma serie (`Solutions_*`, `Answers_AE1102_Apr2011`, `Exam_AE1102_Jan2013_incl_answers`) dieron
404. `Exam_AE1102_Apr2012_incl_answers.pdf` es una copia de las respuestas de enero de 2011; abril de 2011 no tiene
respuestas publicadas. No se usan.

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_tudelft_ae1102_examenes.py`.
- Tests de dominio: `tests/test_aero_ascenso_cobertura_ext.py`. Cubren:
  - el ascenso vertical frente a una integración RK4 en float;
  - la distancia mínima frente a un barrido de la órbita en 3D (fuerza bruta con sección áurea);
  - la maniobra combinada frente a la construcción vectorial;
  - los rechazos.

**Tolerancia.** Una unidad de la última cifra impresa en la respuesta oficial. El periodo de C5 («1 hour 35 minutes»)
pasa por el analizador de unidades del motor y se compara con tolerancia de 1 min.

**Motor nuevo:**
- `ascenso_vertical` acepta:
  - `isp` + `g0`;
  - `thrust_to_weight` (con la g local), `thrust` o `burn_time` como caudal;
  - `ideal_delta_v` (mf = m0·e^(−Δv/c));
  - `dry_mass`;
  - `dry_mass` + `burnout_speed` + `burn_time`: dimensionado con la pérdida por gravedad
    (`rocket.vertical_ascent_for_burnout_speed`).
- Vistas nuevas de `VerticalAscent`:
  - empuje, masa final, Δv ideal;
  - pérdida g·tb, aceleraciones al despegue y al apagado;
  - tiempo y altura hasta la culminación;
  - velocidad de impacto √(2·g·h_max).
- `cobertura(mu=…)`: periodo y paso más largo (`max_pass_fraction`, `max_pass_percent`, `max_pass_time_s`, cénit con la
  Tierra sin rotar). Segundo camino: 2λ/n.
- `distancia_minima_estacion` (`ground.minimum_range`): λ = max(0, |φ| − ι), con ι = i o 180° − i. Segundo camino:
  vectores en el meridiano común.
- `maniobra_combinada(speed_1, speed_2, angle)` y su vista `dv_km_s`.
- `ApsisManeuver.speed_change_km_s`: v2 − v1 con signo.
- `CircularOrbit.altitude_km` cuando se da `body_radius` con el periodo.
- `statement.parse` admite «23 h 56 min» sin segundos.

| Bloque | Casos | Coinciden | Discrepan (xfail) |
|---|---:|---:|---:|
| Ene-2011 P3 (ISS 350 km: Vc, T, Tvis, a, e, ΔV, Vesc, ΔV de escape) | 8 | 8 | 0 |
| Ene-2011 P4 (cohete vertical: Mprop, T, a0, abo, tculm, Hgain) | 6 | 6 | 0 |
| Ene-2012 C1-C8 (eclipse, contacto 0° y 20°, dmin, T, hGEO, Hohmann, maniobra combinada; C7-C8 también desde las órbitas) | 11 | 11 | 0 |
| Ene-2012 D1-D8 (Marte: F, mf, tb, pérdida, vbo, hbo, hmax, vimp) | 8 | 4 | 4 |
| **Total** | **33** | **29** | **4** |

**Discrepancias** (xfail estricto, acotadas en `test_discrepancias_acotadas`):
- **D3** (368.7 s): la hoja oficial anota «(These answers were wrong)». El motor da 368.83 s.
- **D6** (520.2 km): la respuesta marcada omite el término −g·tb²/2 en la altura de apagado. Sin él sale 520 km
  (`test_diagnostico_d6`); el motor da 268.8 km. La fórmula del motor se contrasta con RK4 en los tests de dominio.
- **D7** (1136 km) y **D8** (2900 m/s) heredan ese error: 1136 = 520.2 + v²/2g. El motor da 884.9 km y 2559 m/s.

**No soportado (1):** C9, la tasa de datos del enlace. El examen no da la ganancia de emisión, la temperatura de ruido ni
el Eb/N0 requerido.

**Ítems:**
- AM-07 pasa a OFICIAL: C7-C8 desde las órbitas dan ΔV1 = 2.3646 y ΔV2 = 1.8518 km/s, frente a 2.36 y 1.852. La
  discrepancia de AE2104 S10 Q7e (ΔV2, por la R impresa) sigue catalogada en su fichero.
- AM-13f (nuevo, OFICIAL): ascenso vertical por T/W, Isp, Δv ideal o velocidad de apagado. Tiene 4 xfail.
- TV-07 pasa a OFICIAL: C2, C3 y P3c.
- TV-25 (nuevo, OFICIAL): distancia mínima estación-órbita (C4).

**Qué no prueba:**
- Solo estas preguntas.
- El paso más largo supone un paso por el cénit con la Tierra sin rotar, como el enunciado.
- La distancia mínima supone un cuerpo esférico y un nodo libre.
- D6-D8 no validan la altura de apagado. La evidencia de esa fórmula es el RK4 (dominio) y MIT Unified P6 (AM-13e).
