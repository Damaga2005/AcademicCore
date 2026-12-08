# AerospaceLab — validación oficial: tobera fija (MIT 16.50, HWK 3(a))

**Fuente.** MIT OpenCourseWare, 16.50 *Introduction to Propulsion Systems*, Spring 2012. Enunciado «HWK no. 3 — A
two-position nozzle» y solución «Homework 3: Two-Position Nozzle», descargados el 2026-12-08 de
<https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/resources/mit16_50s12_hw3/> y
<https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/resources/mit16_50s12_sol3/>.

- **Enunciado (a):** Pc = 70 atm, Tc = 3300 K, γ = 1.2, M = 18 g/mol, At = 0.1 m²; campana interior con
  pe1/pa0 = 0.4; FV1 = ṁ·ue1 + pe1·Ae1, F0 = FV1 − pa·Ae1.
- **Supuesto declarado:** pa0 (presión en tierra) se transcribe como «1 atm»; el enunciado no da su valor.
- **Test:** `tests/test_aero_validacion_oficial_mit_1650_tobera.py`.
- **Tests de dominio:** `tests/test_aero_tobera_garganta.py`. Incluyen:
  - diferencial frente a `velocidad_salida_tobera` y `salida_tobera`;
  - oráculo float;
  - tobera adaptada, vacío y monotonía;
  - rechazos;
  - regresión de mutación de `velocidad_salida_tobera` con Pe = Pc.
- **Tolerancia:** una unidad del último dígito impreso.

**Motor nuevo:** `problems.tobera_garganta(chamber_pressure, chamber_temperature, k, molar_mass, throat_area,
exit_pressure | exit_to_ambient_ratio, ambient_pressure=None)` → `rocket.throat_nozzle` (`ThroatNozzle`). Calcula:
- Γ, R, c* = √(R·Tc)/Γ y ṁ = Pc·At/c*;
- Me, Ae/At, Ae y ue;
- FV, y F a pa si se da pa.

Comprobaciones internas: ṁ = ρ*·a*·At, ue = Me·√(k·R·Te) y FV = Cf,v·Pc·At.

| Cantidad | Oficial | Motor | Resultado |
|---|---:|---:|---|
| Γ | 0.6485 | 0.648531 | coincide |
| R (J/kg/K) | 461.9 | 461.915 | coincide |
| c* (m/s) | 1903.7 | 1903.737 | coincide |
| ṁ (kg/s) | 372.5 | 372.570 | coincide |
| Me1 | 3.695 | 3.69465 | coincide |
| Ae1/At | 18.234 | 18.2341 | coincide |
| Ae1 (m²) | 1.8234 | 1.82341 | coincide |
| ue1 (m/s) | 3241 | 3249.24 | `xfail`: errata (su propia FV1 exige ≈ 3249) |
| FV1 (N) | 1.2842E6 | 1.28447E6 | `xfail`: la solución usa 1 atm = 1.013E5 Pa |
| F0 (N) | 1.0995E6 | 1.09972E6 | `xfail`: ídem |

**Recuento:**
- 10 cantidades en alcance: 7 coinciden y 3 son `xfail` con cota.
- 2 no soportadas:
  - (b): v en el ascenso con pa(t);
  - (c)-(d): optimización de la transición.

**Diagnósticos (no cuentan como casos):**
- `test_ue_oficial_incoherente_con_su_fv`: con solo valores oficiales, (FV1 − pe1·Ae1)/ṁ ≈ 3249 m/s.
- `test_convencion_de_la_fuente`: con presiones en Pa según 1 atm = 1.013E5 Pa, el motor reproduce FV1 y F0.

**Qué no prueba:**
- Valida solo esta tobera y estos números.
- No cubre las entradas `condiciones_garganta` (Pt, Tt, At desde el caudal) ni `salida_tobera` adaptada a una
  altitud. Siguen en AS-14b (parcial, Braeunig).
