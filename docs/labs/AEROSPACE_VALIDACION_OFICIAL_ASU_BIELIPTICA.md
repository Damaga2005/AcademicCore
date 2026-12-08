# AerospaceLab — validación oficial: bielíptica en unidades canónicas (ASU MAE 462, lección 9)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9:
Bi-elliptics and Out-of-Plane Maneuvers», «Numerical Example» (bielíptica), con la solución impresa. Descargada el
2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture09.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_asu_bieliptica.py`.
- **Tests de dominio:** `tests/test_aero_bieliptica_canonica.py`.
- **Motor:** `problems.transferencia_bieliptica` con modo canónico nuevo (`ae-maneuvers/2`):
  - DU = radio del cuerpo, altitudes en km y r* en DU;
  - velocidades de cada elipse y Δv3 con signo;
  - Δv en km/s y tiempo en horas y días con la TU del enunciado.
- **Comparación con Hohmann:** `problems.hohmann_alrededor` en SI con μ = 398 600 km³/s², el valor del curso. El
  ejemplo no lo imprime en SI.
- **Datos:** altitudes de 191 km y 376 310 km. r* = 80 ER es una elección de diseño de la solución y se transcribe.
  Unidades del curso (lección 6): 1 ER = 6378.14 km y 1 TU = 806.8 s.
- **Tolerancia:** una unidad del último dígito impreso.

| Bloque | En alcance | Coinciden |
|---|---:|---:|
| r_i, r_f | 2 | 2 |
| Elipse 1: a1, v_i, v1p, v1a, Δv1 | 5 | 5 |
| Elipse 2: a2, v_f, v2p, v2a, Δv2, Δv3 = −.009 | 6 | 6 |
| Total .4938 ER/TU = 3.9 km/s | 2 | 2 |
| Tiempo 2650 TU = 593.9 h = 24.75 días | 3 | 3 |
| Hohmann 4.0 km/s | 1 | 1 |
| **Total** | **19** | **19** |

No hay `xfail`, excluidos ni no soportados.

**Evidencia independiente:**
- el modo canónico coincide con el SI escalado (μ = DU³/TU²) en Δv, velocidades, a, tiempo y horas;
- dar los radios en DU equivale a dar las altitudes;
- la suma de maniobras y el signo de Δv3 se comprueban, también hacia dentro;
- las vistas km/s y horas fallan cerradas sin TU o en SI;
- rechazos: falta de radio, r y altitud a la vez o ninguno, unidades SI mezcladas, periodo, TU nula, r* < r2.

**Mutaciones:** mueren 10 de 12. Los dos supervivientes eran comprobaciones redundantes, porque la validación
siguiente ya rechaza lo mismo. Se han eliminado; tras la limpieza no quedan supervivientes.

**Alcance.** La validación cubre solo este ejemplo (reglas 1-2). El caso de Wikipedia
(`test_aero_validacion_bieliptica_publicada.py`) sigue clasificado como publicado, no oficial.
