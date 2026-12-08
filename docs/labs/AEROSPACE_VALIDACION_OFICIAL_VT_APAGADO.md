# AerospaceLab — validación oficial: órbita desde el apagado (Virginia Tech AOE 4134, cap. 5)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «5. Orbit Characteristics», pp. 8-10.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/5OrbitCharacteristics.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_vt_apagado.py`, que incluye los tests de dominio.
- **Entrada pública:** `problems.orbita_desde_apagado` con `flight_path_angle`, en SI y en modo canónico.
- **Tolerancia:** una unidad del último dígito impreso.

**Enunciado:** V = 3 km/s y φ = 30° desde la superficie, con μ = 3.9860×10⁵ km³/s² y R = 6378.1363 km. La forma
canónica usa r = 1 DU y 1 DU/TU = 7.9054 km/s.

| Forma | En alcance | Coinciden | Discrepan (`xfail` estricto) |
|---|---:|---:|---:|
| km y s: En, h, e, a, r_max, r_min, h_alt | 7 | 3 | 4 (a sale de En redondeada; r_max, r_min y h_alt, de a y e redondeadas) |
| canónica: V, En, h, e, a, r_max (DU), r_max (km) | 7 | 6 | 1 (6509.5 = 1.0206 redondeado × 6378.1363) |
| **Total** | **14** | **9** | **5** |

**Diagnóstico y cotas.** Los diagnósticos se reproducen en `test_diagnosticos`, y `test_discrepancias_acotadas` limita
cada discrepancia (≤ 0.2 km). **Recuento:** 0 no soportados y 0 excluidos.

**Evidencia independiente:**
- φ = 30° equivale a γ = 60°;
- metamórfico canónico = SI escalado, con √(μ/R) como referencia;
- rechazos de entradas;
- las comprobaciones internas existentes, raíces de Braeunig 4.26 y e por 4.27.

**Mutaciones.** 5 de 5 muertas.

**Alcance.** La validación cubre solo este ejemplo con nombre (reglas 1-2).
