# AerospaceLab — validación oficial: Kepler en el tiempo (ASU MAE 462, lecciones 4 y 5)

**Fuente.** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet). Diapositivas con la
solución impresa, descargadas el 2026-12-08:
- «Lecture 4: The Orbit in Time», <https://control.asu.edu/Classes/MAE462/462Lecture04.pdf>;
- «Lecture 5: Hyperbolic "Orbits" in Time», <https://control.asu.edu/Classes/MAE462/462Lecture05.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_asu_kepler.py`.
- **Tests de dominio:** `tests/test_aero_paso_por_radio.py`.
- **Motor:**
  - `orbital/radius_crossing.py` (`ae-radius-crossing/1`), entrada `problems.paso_por_radio`;
  - vistas `r_m`/`v_m_s`/`r_km`/`v_km_s` de `KeplerTime`, para `problems.anomalia_tras`.
- **Tolerancia:** una unidad del último dígito impreso.

| Ejemplo | Ítem | En alcance | Coinciden | `xfail` |
|---|---|---:|---:|---:|
| L4a: a = 10 000 km, e = 0.5; instantes con r = 14 147 km | AS-33 | 11 | 8 | 3 (E, M1, M2: f redondeado) |
| L4b: a = 25 512 km, e = 0.625; r y v a las 4 h | AS-05 | 6 | 4 | 2 (r, v: f redondeado) |
| L5: Júpiter, V∞ = 10 km/s, e = 1.07; tiempo dentro de 100 000 km | AS-33h | 8 | 2 (a, p) | 6 (errata f = 64.8°) |
| **Total** | | **25** | **14** | **11** |

**Excluidos** (5):
- los cuatro iterados de Newton de L4b, que son artefactos del método;
- la conclusión cualitativa de L5.

**μ⊕ en L4a/L4b.** La lección no lo escribe. Se usa 3.986·10⁵ km³/s², el valor del curso, y lo confirma la n impresa
(6.3135·10⁻⁴ s⁻¹).

## Diagnóstico

Se reproduce en `test_diagnosticos`.

- **L4a y L4b:** la fuente arrastra f redondeado (160° y 2.861 rad).
- **L5, errata de cálculo:** con su propio p = 1.8359·10⁵ km, acos((p/r − 1)/e) = 38.63°, no 64.8°. H, M, t2,
  Δt y los 79 min siguen al 64.8°. Con el ν correcto, Δt = 39.8 min. Por eso AS-33h y AS-26 (hipérbola en el
  tiempo) no suben de estado.

## Evidencia independiente (dominio)

- 25 elipses y 25 hipérbolas aleatorias: Kepler/Newton propio en float recupera r en los tiempos del motor.
- t + t_entrada = T.
- V∞ es equivalente a a.
- Rechazos: r fuera de [r_p, r_a], ápsides exactos, e = 1, e ≤ 0, signo de a incoherente con e, V∞ con una elipse
  y datos dobles.
- Las vistas r y v de `KeplerTime` coinciden con `estado_en_anomalia`.

## Mutaciones

Mueren 14 de 15. Superviviente: el guardia `cos ν < −1`, equivalente porque `acos` ya rechaza con INVALID. Se
mantiene por su mensaje más claro.

## Alcance

La validación cubre solo los ejemplos con nombre (reglas 1-2).
