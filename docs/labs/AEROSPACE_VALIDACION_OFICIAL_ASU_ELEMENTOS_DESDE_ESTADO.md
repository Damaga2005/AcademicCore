# AerospaceLab — validación oficial: elementos desde (r, v) (ASU MAE 462, lección 6)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 6», ejemplo
«Finding Orbital Elements», con la solución impresa. Descargada el 2026-12-08 de
<https://control.asu.edu/Classes/MAE462/462Lecture06.pdf>.

- **Enunciado:** r = (6524.8, 6862.8, 6448.3) km y v = (4.901, 5.534, −1.976) km/s en ECI.
- **Test:** `tests/test_aero_validacion_oficial_asu_elementos_desde_estado.py`.
- **Tests de dominio:** `tests/test_aero_cohete_ideal_y_equilibrio.py` (canónico ≡ SI escalado; rechazos).
- **Tolerancia:** una unidad del último dígito impreso.

**Supuesto declarado.** El problema no da μ. Se usa μ = 398 600 km³/s², la convención del curso (lección 10). La
solución escribe «1 TU = 806.3 s» pero convierte con 806.8 s (√(ER³/μ) = 806.81 s). El motor fija las unidades
canónicas por DU y μ. Con 806.3 s no se reproducirían e, a, ω ni f (`test_tu_impreso_no_reproduce`).

**Motor nuevo:** `elementos_orbitales(mu=<SI>, du=…)` da el resultado en unidades canónicas (DU, TU = √(DU³/μ));
vista `GeneralElements.p`; `LAMBERT_VERSION = "ae-lambert/4"`.

| Magnitud | Oficial | Entrada | Resultado |
|---|---|---|---|
| h (ER²/TU) | (−.9767, .882, .049) | `elementos_orbitales(du=…)` | coincide (3) |
| n | (−.882, −.9767, 0) | ídem | coincide (3) |
| e vector | (−.315, −.385, .668) | ídem y `elementos_desde_estado` | coincide (3 + 3) |
| e | .8328 | ídem y `elementos_desde_estado` | coincide (2) |
| energía (canónica) | −.088 | `elementos_orbitales(du=…)` | coincide |
| a | 5.664 ER | ídem | coincide (5.6631) |
| p | 1.735 ER | ídem | coincide |
| i, Ω, ω, f | 87.9°, 227.9°, 53.4°, 92.3° | ídem y `elementos_desde_estado` | coincide (4 + 4) |

**Total.** En alcance 25, coinciden 25, discrepan 0, no soportados 0. Excluidos 3: r' y v' canónicos (pasos de
conversión) y «Ω = ±132.10°» (antes de resolver el cuadrante).

**Qué no prueba.** Es un solo estado, no circular ni ecuatorial. AS-11c (casos circular y ecuatorial: u, l) sigue
como ORACULO.
