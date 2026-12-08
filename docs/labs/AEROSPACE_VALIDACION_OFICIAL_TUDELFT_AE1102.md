# AerospaceLab — validación oficial: maniobras y transferencias (TU Delft AE1102, diapositivas 7-8)

**Fuente.** TU Delft OpenCourseWare, AE1102 *Introduction to Aerospace Engineering*, «Lecture slides» de los temas
7-8. Descargadas el 2026-12-08 de <https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-7-8.pdf>.

- **Enunciados:** están en imágenes. Se leyeron renderizadas (p. 11-15, 21-23 y 30-32 del PDF).
- **Respuestas oficiales:** en las notas al pie («Answers (DID YOU TRY FIRST?)»).
- **Constantes de las diapositivas:** μ_Tierra = 398 600.44 km³/s², R = 6378.137 km, μ_Sol = 1.3271 × 10¹¹ km³/s²,
  1 AU = 149.6 × 10⁶ km.
- **Test:** `tests/test_aero_validacion_oficial_tudelft_ae1102.py`.
- **Tests de dominio:** `tests/test_aero_maniobra_apside.py`.
- **Tolerancia:** una unidad del último dígito impreso.

**Motor nuevo:**
- `problems.maniobra_en_apside` / `maneuvers.apsis_maneuver`: maniobra en el ápside común de dos órbitas
  (circulares o elípticas), coplanaria o con Δi. El motor detecta el ápside común; si no hay ninguno o hay dos, es
  UNSUPPORTED.
- `un_impulso_tangente(departure_dv=…)`: la elipse sale del Δv tangencial de salida.
- Vistas nuevas:
  - `OneTangentBurn`: a en km y AU, años, km/s;
  - `CircularOrbit`: v_esc y Δv a la parábola;
  - `HohmannTransfer`: r1 en km y a en AU.

| Diapositiva | Ítem | En alcance | Coinciden | `xfail` | Excluidos |
|---|---|---:|---:|---:|---:|
| 11, E1: de circular a parabólica | AM-02 | 3 | 3 | 0 | 0 |
| 12-13, E2 y Q2: cambio de plano simple | AM-04 | 3 | 3 | 0 | 0 |
| 13-14, Q1, Q3 (combinada) y Q4-Q7 | AM-05, AM-05b | 6 | 6 | 0 | 1 (Q8) |
| 21, LEO → GEO | AM-03 | 10 | 7 | 3 (V_final, ΔV_B, total) | 0 |
| 22, L1-L3 (Hohmann) y L5 (retirada) | AM-03, AM-05b | 4 | 4 | 0 | 1 (L4) |
| 30, Hohmann Tierra → Júpiter | AT-02 | 8 | 7 | 1 (T en s) | 0 |
| 31, salida tangente con 11 km/s | AM-08 | 9 | 7 | 2 (T en s y días) | 0 |
| **Total** | | **43** | **37** | **6** | **2** |

**Diagnóstico** (`test_diagnosticos`):
- **Diap. 21.** La propia diapositiva dice «VERIFY NUMBERS!».
  - V_final,c = 3.324 km/s frente a √(μ/r) = 3.0747.
  - ΔV_B = 3.324 − 1.596 y el total = 2.459 + 1.728 arrastran el error.
- **Tiempos de vuelo de las diap. 30 y 31.** No se reproducen con las constantes impresas: +0.013 % y +0.024 %.
  - En la 31, con a y e redondeados sale 40 611 623 s, que tampoco lo reproduce.
  - Los redondeos a días o años de la diap. 30 y los años de la 31 sí coinciden.

**Excluidos.** Q8 («identical») y L4 («ΔV1 + ΔV2 = ΔV3») son comparaciones que exigirían sumar salidas del motor en
el test.

**Evidencia independiente:**
- `maniobra_en_apside` coincide con el primer y el segundo impulso de Hohmann (otra función) y con el cambio de
  plano simple;
- la ley de cosenos se contrasta en float, y el signo de Δi es simétrico;
- radios y altitudes son equivalentes;
- `departure_dv` reproduce el tiempo de `a_transfer`, y hacia dentro resta y sale en el apocentro;
- rechazos: no hay ápside común, hay dos (ambiguo), misma órbita, pericentro > apocentro, datos incompletos o
  mezclados, escape, Δv > v_c, elipse que no llega.

**Mutaciones:** mueren 12 de 13. El superviviente es equivalente: `1/a ≤ 0` frente a `< 0`. Una parábola exacta no
se alcanza con datos decimales.

**Alcance.** La validación cubre solo estas preguntas (reglas 1-2). AM-07 (Hohmann con el cambio de plano en el
apogeo) no está en estas diapositivas y sigue como publicada.
