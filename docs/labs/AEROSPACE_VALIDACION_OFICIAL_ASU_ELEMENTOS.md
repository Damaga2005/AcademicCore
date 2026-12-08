# AerospaceLab — validación oficial: elementos → (r, v) en ECI (ASU MAE 462, lección 7)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 7: Converting
to/from r, v and orbital elements». Dos ejemplos: «Numerical Example: r and v in ECI» y «Numerical Example:
Targeting», con la solución impresa. Descargada el 2026-12-08 de
<https://control.asu.edu/Classes/MAE462/462Lecture07.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_asu_elementos.py`.
- **Tests de dominio:** `tests/test_aero_estado_canonico.py`.
- **Motor:** `problems.estado_desde_elementos` con modo canónico nuevo (`units="canonical"`, vistas `p`, `h`,
  `r`, `v`, `r_component`, `v_component` y perifocales). Las vistas km fallan cerradas en ese modo.
- **Tolerancia:** una unidad del último dígito impreso.

| Ejemplo | Ítem | En alcance | Coinciden | `xfail` | No soportado |
|---|---|---:|---:|---:|---:|
| ECI: a = 5.64 ER, e = .832, f = 92.335°, i = 87.87°, Ω = 227.9°, ω = 53.39° | AS-20 | 13 | 7 (p, r_ECI y v_ECI) | 6 (r, h, r_PQW, v_PQW) | 0 |
| T: r1 del observador y r2 del blanco | AS-20 | 6 | 3 (r2) | 3 (r1) | 3 (r2 − r1, δ, α) |
| **Total** | | **19** | **10** | **9** | **3** |

**Diagnóstico** (`test_diagnosticos`):
- Los intermedios perifocales de ECI arrastran p = 1.735 redondeado y un error de cálculo en r: 1.7947 frente a
  1.79588 con su propio p. La fuente además pone r en la componente q̂.
- En T, el r1 impreso tiene |r1| = 11.585 ER, incompatible con la ecuación de la órbita del enunciado
  (r = 4.2418 ER en f = 130°).
- Lo que pide el enunciado, r y v en ECI, coincide.

**No soportado.** El motor no tiene una entrada de apuntado relativo (r2 − r1, α, δ) entre dos satélites. Además, la
fuente obtiene esos valores con el r1 erróneo.

**Evidencia independiente:**
- el modo canónico coincide con el SI escalado (DU, √(μ/DU)) con a y con p;
- las vistas km fallan cerradas;
- rechazos: h en canónicas (sola o con a), unidades SI mezcladas, sin tamaño.

**Mutaciones:** mueren 4 de 4. El rechazo de h solo muere con el caso «h + a», que se ha añadido.

**Alcance.** La validación cubre solo estos ejemplos (reglas 1-2).
