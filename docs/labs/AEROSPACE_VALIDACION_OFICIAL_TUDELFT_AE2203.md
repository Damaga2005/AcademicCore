# AerospaceLab — validación oficial: ejemplos de los apuntes TU Delft AE2203 *Rocket propulsion*

**Fuente.** Zandbergen, B. T. C. (2011). *Rocket propulsion: Lecture Notes for AE2203, 2011/2012*. Delft University of
Technology.
- Repositorio TU Delft, licencia CC0: «Reader_rocket_propulsion_incl_errata.pdf».
- Descargado el 2026-12-08 de
  <https://pure.tudelft.nl/ws/portalfiles/portal/247200505/Reader_rocket_propulsion_incl_errata.pdf>.
- Texto extraído con `pdftotext`.

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_tudelft_ae2203.py`.
- Tests de dominio: `tests/test_aero_tobera_garganta.py`.
- Tolerancia: una unidad del último dígito impreso.

**Motor nuevo:**
- `tobera_garganta(exit_area_ratio=…)`.
- Vistas `pressure_ratio`, `exit_temperature_k`, `exit_diameter_m`, `pressure_thrust_n/kn`, `momentum_thrust_kn` y
  `thrust_kn`.
- `grano_solido(burn_rate, density, burn_area | end_burning_diameter, burn_time)` → `rocket.solid_grain`.
- Unidades nuevas del lector de enunciados: `bar`, `mm/s` y `cm/s`.

| Caso | Cantidad | Oficial | Motor | Resultado |
|---|---|---:|---:|---|
| Cap. 3, ej. 1 | ve (m/s) | 732 | 732.36 | coincide |
| | Te (K) | 316 | 315.69 | coincide |
| | Γ | 0.6847 | 0.68473 | coincide |
| | R (J/kg/K) | 415.7 | 415.72 | coincide |
| | ṁ (kg/s) | 75.1 | 75.094 | coincide |
| | Ae/At | 1.346 | 1.3457 | coincide |
| | De (m) | 0.414 | 0.41393 | coincide |
| | F (kN) | 55.0 | 54.995 | coincide |
| Cap. 3, ej. 2 (Ae/At = 2) | De (m) | 0.50 | 0.5046 | coincide |
| | pc/pe | 10.65 | 10.646 | coincide |
| | pe (Pa) | 0.469E5 | 46 966 | coincide |
| | Fp (kN) | −10.61 | −10.607 | coincide |
| | ve (m/s) | 943.5 | 845.43 | `xfail`: errata |
| | Fm (kN) | 70.86 | 63.49 | `xfail`: errata |
| | F (kN) | 60.51 | 52.88 | `xfail`: errata |
| Cap. 5.2 | espesor (m), r = 2 cm/s, 100 s | 2 | 2.00 | coincide |
| | ṁ (kg/s), grano frontal | 10.1 | 10.053 | coincide |

**Recuento:**
- 17 en alcance: 14 coinciden y 3 son `xfail` con cota.
- 1 no soportado: el diámetro mínimo del cohete, 4 m, que depende de la geometría de la figura 15.

**Errata del ejemplo 2, demostrada:**
- Con el pc/pe = 10.65 que dan los propios apuntes, su fórmula de ve del ejemplo 1 da 845.4 m/s, no 943.5.
- Afirman que 60.51 kN es «slightly more than» los 55.0 kN de la tobera adaptada. Es imposible: con pa fijo, el
  empuje es máximo con pe = pa (`test_adaptada_da_el_maximo`).

**Ítems:**
- **AS-16, OFICIAL:** grano con regresión dada. **AS-16b** (Saint-Robert y densidad de mezcla) sigue PARCIAL.
- **AS-14 y AM-12:** estos casos son evidencia oficial adicional. El fichero de referencia del inventario sigue
  siendo el de MIT.

**Qué no prueba:**
- Solo estos ejemplos.
- No hay caso oficial de la ley de Saint-Robert ni de la densidad de mezcla.
