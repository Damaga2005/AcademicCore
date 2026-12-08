# AerospaceLab — validación oficial: intercepción a tiempo fijo con Lambert (ASU MAE 462, lección 10)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 10: Spacecraft
Dynamics», diapositivas 24-28, «Numerical Example of Missile Targeting», con la solución impresa. Descargada el
2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture10.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_asu_intercepcion.py`.
- **Tests de dominio:** `tests/test_aero_intercepcion.py`.
- **Motor:** `orbital/intercept.py` (nuevo, `ae-intercept/1`), entrada `problems.intercepcion`. El motor:
  - propaga el blanco con variables universales;
  - calcula r1, r2, c, s, el tiempo parabólico t_p y la elipse de energía mínima (a_m, t_m);
  - resuelve Lambert por iteración en p;
  - calcula los ángulos de Lagrange α y β, A, B, u1, u2, u_c, v(t1), v(t2) y Δv.

  La vista `time_of_flight_min(a)` evalúa la ecuación de Lagrange en otro a.
- **μ:** 398 600 km³/s², el valor del curso para la Tierra. El ejemplo no lo repite.
- **Tolerancia:** una unidad del último dígito impreso.

| Bloque | En alcance | Coinciden | `xfail` | Excluidos |
|---|---:|---:|---:|---:|
| Geometría: r1, r2, c, s | 4 | 4 | 0 | 0 |
| t_p, a_m, t_m | 3 | 3 | 0 | 0 |
| Tabla a → TOF (9085, 7549, 6794, 6066 km) | 4 | 3 | 1 (TOF de 9085 km) | 3 (los propios a1-a3) |
| a de la solución, A, B | 3 | 2 | 1 (A) | 0 |
| u1, u2, u_c | 9 | 9 | 0 | 0 |
| v(t1), Δv, \|Δv\| | 7 | 4 | 3 (v_x, v_z, \|Δv\|) | 0 |
| **Total** | **30** | **25** | **5** | **3** |

No hay ítems no soportados.

**Diagnóstico** (`test_diagnosticos`):
- **A = .2687.** A ∝ cot(α/2) está mal condicionado cerca de a_m = s/2.
  - Con el a de la solución (6065.8 km) el motor da A = .27024, y con a = 6066 km da .27107.
  - .2687 corresponde a a = 6065.53 km, cuyo TOF es 30.016 min.
  - v_x = 2.1827, v_z = 1.1335 y |Δv| = 4.847 heredan ese A redondeado: con A = .2687, B = 4.508 y los unitarios
    impresos sale (2.1823, 6.5147, 1.1335).
  - El motor da (2.18090, 6.51580, 1.13387) km/s y |Δv| = 4.84543 km/s.
  - El resultado que pide el ejercicio, Δv = (4.64, −.103, −1.40) km/s, coincide componente a componente.
- **TOF(9085 km) = 16.52 min.** La ecuación de Lagrange da 16.496 min; 16.52 corresponde a a ≈ 9061 km.
- **Excluidos.** a1-a3 son pasos de la bisección del curso. Además no siguen su regla: con [a_m, 2s],
  a1 = 15 097 km, no 9085 km.

**Evidencia independiente:**
- v(t1) y v(t2) de Lagrange coinciden con los de la iteración en p (otro código, f y g) en las cuatro ramas
  (Δν ≶ 180°, Δt ≶ t_m);
- la ecuación de tiempo en a reproduce Δt;
- en a_m da t_m;
- el blanco es exactamente `propagar_estado`;
- t_p y t_m coinciden con la fórmula cerrada en float, en la rama corta y en la larga;
- la frontera Δt ≈ t_m se prueba a ±0.5 s.

**Fuera de dominio.** Fallan cerrados:
- con UNSUPPORTED: transferencia hiperbólica o parabólica (Δt ≤ t_p), Δν = 180°;
- con INVALID: a < a_m en la vista, entradas no finitas, vectores mal formados, Δt ≤ 0.

No hay soluciones de varias vueltas.

**Mutaciones:** mueren 9 de 10.
- La frontera t_m y el signo de β_m en la rama larga solo mueren con los tests añadidos.
- Sobrevive un mutante equivalente: «Δt ≤ t_p **o** a ≤ 0» frente a «Δt < t_p **y** a ≤ 0». Para menos de una
  vuelta, las dos condiciones de transferencia no elíptica son equivalentes.

**Alcance.** La validación cubre solo este ejemplo (reglas 1-2).

**AS-21 (propagación de (r, v)).** `test_propagacion_del_blanco_entrada_publica` pasa el blanco del enunciado por la
entrada pública `propagar_estado` (30 min). Da |r_t(t2)| = 10 520.39 km frente a 10 520 km oficial: coincide. Es un
solo valor, porque la fuente no imprime el vector r_t(t2).
