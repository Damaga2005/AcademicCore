# AerospaceLab — validación oficial: cambio combinado de i y Ω (ASU MAE 462, lección 9)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9: Bi-elliptics
and Out-of-Plane Maneuvers», diapositivas 25-26, «Numerical Example: Combined Change – BOTH i and Ω», con la
solución impresa. Descargada el 2026-12-08 de <https://control.asu.edu/Classes/MAE462/462Lecture09.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_asu_plano.py`.
- **Tests de dominio:** `tests/test_aero_vistas_maniobras.py`.
- **Tolerancia:** una unidad del último dígito impreso.
- **Enunciado:** i = 55°, Ω = 0°, a = 1.8 ER (circular), y se pasa a i = 40°, Ω = 45°. Unidades canónicas,
  μ = 1 ER³/TU².

| Valor | Oficial | Ítem | Entrada pública | Resultado |
|---|---|---|---|---|
| cos θ | .8117 | AM-06 | `angulo_cambio_de_plano` (`cos_angle`) | coincide |
| θ | 35.74° | AM-06 | ídem, y `cambio_de_plano` (`delta_i_deg`) | coincide (2) |
| cos u | −.628 | AS-08b | `nodos_interseccion` (`cos_arg_latitude_1_orbit_1`) | coincide |
| u (punto del encendido) | 128.9° | AS-08b | `nodos_interseccion` (`arg_latitude_1_orbit_1_deg`) | coincide |
| v | .745 ER/TU | AM-04b | `cambio_de_plano(mu="1 DU^3/TU^2", a="1.8 DU", raan_1, raan_2)` | coincide |
| ∆v | .457 ER/TU | AM-04b | ídem | coincide |

**Total.** En alcance 7, coinciden 7, discrepan 0, no soportados 0.

**Excluido.** «f = u − ω = 128.9°» repite u: la solución elige ω = 0 porque la órbita es circular.

## Cambios del motor

- **`cambio_de_plano`:**
  - acepta `raan_1`/`raan_2` (giro = ángulo entre los planos (i, Ω));
  - tiene modo canónico, con radio en DU (`r` o `a`) y resultado `units="canonical"`; `v`/`dv` dan la velocidad
    en las unidades de entrada, y las vistas km/s fallan cerradas.
- **`IntersectionNodes`** guarda los planos y da `arg_latitude_1_orbit_{1,2}` y `cos_arg_latitude_1_orbit_1`.
  Lanza UNSUPPORTED si la órbita es ecuatorial.
- **`PlaneAngle`** da `cos_angle`.

## Evidencia independiente

- u frente a un oráculo en float con rotaciones (30 planos aleatorios), y la simetría al intercambiar las órbitas.
- Con el mismo nodo, el cambio combinado coincide con el simple.
- El modo canónico coincide con el SI escalado por √(μ/DU).
- Rechazos de entradas.

## Mutaciones

Mueren 10 de 11. El superviviente era la rama u < 0, inalcanzable: el nodo 1 tiene latitud > 0, así que u ∈ (0, π).
Se ha eliminado.

## Alcance

La validación cubre solo este ejemplo (reglas 1-2).

**No probado con caso oficial:**
- AM-05 y AM-07 (cambio de plano con cambio de módulo de la velocidad);
- el cambio combinado en órbitas no circulares;
- los ejemplos de geometría de lanzamiento de la misma lección, que el motor no implementa.
