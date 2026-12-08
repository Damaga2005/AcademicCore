# AerospaceLab — validación oficial: órbitas y cohetes (TU Delft AE1102, diapositivas 5-6 y 9-10)

**Fuente.** TU Delft OpenCourseWare, AE1102 *Introduction to Aerospace Engineering*, «Lecture slides» de los temas
5-6 (órbitas) y 9-10 (cohetes). Descargadas el 2026-12-08:
- <https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-5-6.pdf>;
- <https://ocw.tudelft.nl/wp-content/uploads/AE1102_Space_Slides-9-10.pdf>.

- **Respuestas oficiales:** las notas al pie («Answers (DID YOU TRY?)»). En 9-10 los enunciados están en imágenes,
  leídas renderizadas (p. 22, 26, 27, 45 y 46 del PDF).
- **Test:** `tests/test_aero_validacion_oficial_tudelft_ae1102_orbitas_cohetes.py`.
- **Tests de dominio:** `tests/test_aero_cohete_ideal_y_equilibrio.py` (con oráculos: simetría, float, RK4).
- **Tolerancia:** una unidad del último dígito impreso.

**Constantes (supuesto declarado).** Donde la pregunta no imprime μ y R, se toman los de la nota de la diap. 57
de la misma serie (Re = 6378.137 km, μ = 398 600.4415 km³/s²). La diap. 30 usa R = 6378 km (lo escribe en su
solución). En 9-10, g0 = 9.81 m/s² (dato de las preguntas 1-2 y nota de la diap. 20).

**Motor nuevo:**
- `problems.cohete_ideal` / `rocket.ideal_rocket`: empuje, aceleraciones inicial y final (en m/s² y en g0), Δv o
  propulsante, gasto o duración, con el g0 del enunciado;
- `problems.propulsante_suspension` / `rocket.hover_burn`: propulsante para mantenerse suspendido;
- `problems.punto_equilibrio_gravitatorio` / `orbit_state.gravity_equilibrium`;
- `orbita_circular(raise_by=…)`, `elipse_por_apsides(period_perigee=…, apogee_above_perigee=…)`,
  `exceso_hiperbolico(speed_above_escape=…)`;
- vistas: `CircularOrbit.gravity_acceleration_m_s2`, `Ellipse.period_min`, M y n en las dos clases hiperbólicas.

| Diapositiva | Ítem | En alcance | Coinciden | `xfail` | Excluidos |
|---|---|---:|---:|---:|---:|
| 5-6/14: aceleración radial (4 altitudes) | AM-02b | 4 | 4 | 0 | 0 |
| 5-6/15: equilibrio Tierra-Sol | AS-34 | 1 | 1 | 0 | 1 (razonamiento) |
| 5-6/30: elipse 300 × 10 000 km | AS-01 | 8 | 8 | 0 | 0 |
| 5-6/35: cementerio GEO + 300 km (T, e) | AM-02b, AS-01 | 2 | 2 | 0 | 0 |
| 5-6/43-45: Kepler elíptico | AS-05 | 9 | 9 | 0 | 0 |
| 5-6/52-54: Kepler hiperbólico | AS-26 | 9 | 9 | 0 | 0 |
| 5-6/57-58: elipse desde v ⊥ r a 800 km | AS-01, AM-02 | 9 | 5 | 4 (ra, hmax) | 0 |
| 5-6/59: V∞ con v = v_esc + Δ | AM-10, AM-02 | 6 | 6 | 0 | 1 (conclusión) |
| 9-10/21, 25, 26: cohete ideal | AM-13c | 20 | 20 | 0 | 0 |
| 9-10/44-45: suspendido sobre la Luna y Marte | AM-13d | 8 | 8 | 0 | 2 (ecuación simbólica) |
| **Total** | | **76** | **72** | **4** | **4** |

**Discrepancias** (`xfail` estricto, con cota): 5-6/57-3 y -4 (ra = 9766 km, hmax = 3388 km) y 58-3 y -4
(64 910 km, 58 532 km). Las respuestas usan e redondeada (8470 × 1.153 = 9765.9; 36 041 × 1.801 = 64 909.8). Con
los datos del enunciado, ra = 2a − rp da 9762.11 y 64 904.24 km.

**Qué no prueba.**
- Valida solo estos 72 valores.
- AS-01b (elipse desde (a, e)) sigue PUBLICADA: ninguna fuente oficial la ejercita.
- AM-12 (empuje con término de presión e Isp desde F y q) sigue PUBLICADA: `cohete_ideal` es otra entrada.
- Mutante equivalente eliminado: la guarda r ≤ 0 de `orbita_circular(raise_by=…)` duplicaba la de
  `circular_orbit`.
