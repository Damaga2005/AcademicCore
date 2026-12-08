# AerospaceLab — validación oficial: maniobras (UC San Diego Physics 141, «Maneuvering in Space»)

**Fuente.** UC San Diego, Physics 141 (Winter 2019), lectura «Maneuvering in Space», sección 4.1.5, Examples 4.1.5-1,
4.1.5-2 y 4.1.5-3, con solución analítica impresa. Descargada el 2026-12-08 de
<https://courses.physics.ucsd.edu/2019/Winter/physics141/Assignments/Hohmann2.pdf>.

El texto cita «Example 6-1» y «Chapter 14». Parece adaptado del capítulo 6 de un libro de texto (creo que
*Understanding Space*, de Sellers), pero no puedo confirmarlo. Se cita como material del curso.

- **Test:** `tests/test_aero_validacion_oficial_ucsd_maniobras.py`.
- **Tests de las vistas nuevas:** `tests/test_aero_vistas_maniobras.py`.
- **Tolerancia:** una unidad del último dígito impreso.
- **Datos:** μ = 3.986×10⁵ km³/s². En el ejemplo 2, R⊕ = 6378 km, que la solución usa.

| Ejemplo | Ítem | Entrada pública | En alcance | Coinciden | `xfail` |
|---|---|---|---:|---:|---:|
| ex1: Hohmann 6570 → 42 160 km, energías, V, ΔV y TOF | AT-02 (refuerzo) | `hohmann_alrededor` | 12 | 12 | 0 |
| ex2: cambio de plano simple a 250 km, 28° → 57° | AM-04 | `cambio_de_plano`, `orbita_circular` | 5 | 5 | 0 |
| ex3: cita coplanaria 6570 → 42 160 km, fase inicial 180° | AT-05 (refuerzo) | `fechas_hohmann` | 7 | 5 | 2 (espera en s y min) |
| **Total** | | | **24** | **22** | **2** |

**Excluido:** «315 min 25 s» y «5 hrs 15 min». Son el mismo TOF de 18 925 s en otro formato.

**Diagnóstico.** La espera de la fuente usa ω redondeadas (0.0012 y 0.000073 rad/s) y la fase 1.76:
(1.76 − π)/(0.000073 − 0.0012) = 1225.9 s. El motor da 1240.51 s, una diferencia del 1.2 %. Se reproduce en
`test_diagnosticos`.

**Vistas nuevas del motor.** Solo presentan resultados que el motor ya calcula; el test no hace aritmética.
- `HohmannTransfer`: `transfer_energy_km2_s2`, `energy_1_km2_s2` y `energy_2_km2_s2`.
- `CircularOrbit`: `energy_km2_s2`.
- `PlaneChange`: `delta_i_deg` y `v_km_s`.
- `HohmannPhasing`: `lead_angle_rad`, `phase_at_departure_rad` y `departure_min`.

**Evidencia independiente de esas vistas:**
- energías por vis-viva con las velocidades del propio resultado;
- la fase propagada desde t0 coincide con la fase de salida.

**Mutaciones:** mueren 5 de 6. El `abs` de `delta_i_deg` era redundante, porque `plane_change` ya guarda |Δi|, y se
ha eliminado.

**Alcance.** La validación cubre solo los ejemplos con nombre (reglas 1-2). AM-05 a AM-07 (maniobra combinada) siguen
sin caso oficial.
