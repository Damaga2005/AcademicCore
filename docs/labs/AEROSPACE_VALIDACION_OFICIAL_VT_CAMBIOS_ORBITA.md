# AerospaceLab — validación oficial: impulso tangencial y ecuación del cohete (Virginia Tech AOE 4134, cap. 6)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics*, apuntes «6. Changing Orbits», pp. 3-5 y 21-22. Descargados el
2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/6ChangingOrbits.pdf>.

**Tolerancia.** Una unidad del último dígito impreso.

## Impulso tangencial (AM-08)

- **Test:** `tests/test_aero_validacion_oficial_vt_impulso.py`.
- **Entrada pública:** `problems.impulso_tangencial`. Motor: `orbit_state.tangential_impulse`.
- **Unidades:** canónicas, con μ = 1 DU³/TU².

| Ejemplo | En alcance | Coinciden | Discrepan (`xfail` estricto) |
|---|---:|---:|---:|
| ej1: circular de r = 1 DU, +20 % de Vc | 7 | 6 | 1 (a: errata «1.7557»; su Δa = 0.7857 implica 1.7857) |
| ej2+: a = 1, e = 0.1, +0.1 DU/TU en el periapsis | 8 | 5 | 3 (a y ra: arrastran En = −0.3845 redondeada; h: errata 0.9·1.2055 ≠ 1.08450) |
| ej2−: ídem, −0.1 DU/TU | 7 | 6 | 1 (h: imprime 0.8256, que es el valor de a) |
| **Total** | **22** | **17** | **5** |

No hay casos no soportados ni excluidos.

**Tests de dominio** (`tests/test_aero_impulso_tangencial.py`):
- comparación con `orbita_desde_apagado` a 90° (Braeunig 4.26-4.27, otra formulación);
- impulso en el apoapsis y Δv = 0;
- órbita no elíptica;
- entradas inválidas;
- fallo cerrado.

## Ecuación del cohete (AM-13)

- **Test:** `tests/test_aero_validacion_oficial_vt_cohete.py`.
- **Entrada pública:** `problems.propulsante_desde_masa_inicial`. Motor: `rocket.propellant_from_initial_mass`.
- **Enunciado:** m0 = 136 kg, ΔV = 7905.4 m/s e Isp = 400 s.
- **g0:** el motor usa la gravedad estándar, 9.80665 m/s²; la solución impresa usa 9.8066.

| Caso | Oficial | Motor | Resultado |
|---|---|---|---|
| m_fuel | 117.87 kg | 117.874 kg | coincide |
| Fracción de combustible | 0.87 | 0.8667 | coincide |
| m0/mf | 7.5030 | 7.50310 | coincide |

## Comprobaciones adicionales y alcance

**Mutaciones.** 6 de 6 muertas en el impulso tangencial y el cohete.

**Alcance.** Coinciden estos valores con nombre. Eso no prueba la corrección general.
