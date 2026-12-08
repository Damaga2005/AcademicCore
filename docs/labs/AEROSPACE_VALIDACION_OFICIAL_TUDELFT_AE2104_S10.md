# AerospaceLab — validación oficial: maniobras (TU Delft AE2104, diapositivas del tema 10)

**Fuente.** TU Delft OpenCourseWare, AE2104 *Flight and Orbital Mechanics*, «Slides 10» (Maneuvers). Descargadas el
2026-12-08 de <https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_10.pdf>.

- **Enunciados:** en imágenes, leídas renderizadas (diap. 42, 48 del PDF, 49, 58 y 60).
- **Respuestas oficiales:** notas al pie («Answers (DID YOU TRY??)»).
- **Constantes de cada enunciado:** μ = 398 600.4415 km³/s²; R = 6378.137 km (Q6) y R = 6367.137 km (Q7, tal como
  está impreso). Q8 remite a «la hoja siguiente» para los datos; se usan μ y R de Q6 (supuesto declarado).
- **Test:** `tests/test_aero_validacion_oficial_tudelft_ae2104_s10.py`.
- **Tests de dominio:** `tests/test_aero_maniobra_propulsante.py`.
- **Tolerancia:** una unidad del último dígito impreso.

**Motor nuevo:**
- `problems.maniobra_con_propulsante(maneuver="apside"|"hohmann", initial_mass, isp|exhaust_velocity, …)`: Δv de la
  maniobra calculado por el motor y propulsante por Tsiolkovsky (`maneuvers.ManeuverPropellant`).
- `hohmann_alrededor(raise_2=…)`: órbita 2 = órbita 1 + subida (p. ej. «cementerio 250 km más alto»).
- Vistas: `HohmannTransfer.transfer_time_min`, `HohmannPlaneChange.dv_total_km_s`.

| Pregunta | Ítem | En alcance | Coinciden | `xfail` | No soportado |
|---|---|---:|---:|---:|---:|
| Q5: GEO 5° → 0° (a, Vc, ΔV) | AM-02, AM-04 | 3 | 2 | 1 (a) | 0 |
| Q6: Hohmann 185 → 800 km | AM-03 | 9 | 8 | 1 (a) | 0 |
| Q7: 185 km/28.5° → ISS 400 km/55.6° | AM-02, AM-03, AM-04, AM-07 | 7 | 2 | 5 | 1 (Q7d) |
| Q8: fin de vida 1500 km → pericentro 800/500 km | AM-05b, AM-14c | 4 | 4 | 0 | 1 (vida) |
| Q9: GEO → cementerio +250/+500 km | AM-02, AM-03, AM-14c | 9 | 8 | 1 (a) | 0 |
| Q10: reubicación GPS | — | 0 | 0 | 0 | 1 |
| **Total** | | **32** | **24** | **8** | **3** |

**Discrepancias** (`xfail` estricto, con cota en `test_discrepancias_acotadas`):
- **Q5a, a = 42 164.125 km:** el motor da 42 164.140 km con μ y T del enunciado.
- **Q6b, a = 6870.5 km:** (6563.137 + 7178.137)/2 = 6870.637 km exacto.
- **Q7a (7.793, 7.669), Q7c (3.652) y Q7e-ΔV2 (3.579):** con R = 6367.137 km impreso, el motor da 7.800, 7.675,
  3.655 y 3.582 km/s; los oficiales corresponden a R = 6378.137 km. Se transcribe el enunciado tal cual.
- **Q7e-total = 3.579 km/s:** errata aritmética (0.063 + 3.579 = 3.642); el motor da 3.645.
- **Q9a, a_GEO = 42 163 km:** el motor da 42 164.14 km.

**No soportado:** Q7d (suma dog-leg + Hohmann, secuencia de dos maniobras distintas), Q8c/Q8d-vida (la solución
elige a criterio una altitud representativa del arrastre) y Q10 (modelo de fase GPS no reproducible: 53.8 frente a
53.66).

**Qué no prueba.** Valida solo estos 24 valores. AM-07 sigue PUBLICADA: de su caso solo coincide ΔV1, y ΔV2 queda
afectado por la R impresa. Mutantes equivalentes que sobreviven: `r2 ≤ 0` → `< 0` (`hohmann_transfer` rechaza r = 0
aguas abajo) y `ManeuverPropellant.verified` sin la maniobra (las entradas ya exigen `require_verified`).
