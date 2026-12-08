# AerospaceLab — validación oficial: parábola (ecuación de Barker), Virginia Tech AOE 4134

**Fuente.** Virginia Tech, Aerospace and Ocean Engineering, AOE 4134 *Astromechanics*, apuntes «8.0
Recovering the Time», pp. 3-6. Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/8IntroducingTime.pdf>. El PDF no trae autor ni año.

**Test.** `tests/test_aero_validacion_oficial_vt_parabola.py`.

**Entradas públicas.** `problems.tiempo_parabolico` y `problems.anomalia_tras_parabola`. Motor:
`orbit_state.parabolic_time` y `orbit_state.parabolic_anomaly_after`, versión `ae-orbit-state/3`.

**Tolerancia.** Una unidad del último dígito impreso.

**Unidades.** Canónicas, con μ = 1 AU³/TU². El motor no convierte nada en unidades canónicas.
No se pueden mezclar con unidades SI: si se mezclan, el motor responde INVALID.

## Recuento

| Concepto | Casos |
|---|---:|
| En alcance | 11 |
| Resueltos por el motor y coincidentes | 6 |
| Discrepantes | 0 |
| No soportados | 5 |
| Excluidos | 0 |

## Casos

| Caso | Enunciado | Oficial | Motor | Resultado |
|---|---|---|---|---|
| ej1 ν2 | r_p = 1 AU, r = 1.524 AU | 71.80° | 71.79994° | coincide |
| ej1 φ2 | ídem | 35.90° | 35.89997° | coincide |
| ej1 V2 | ídem | 1.1456 AU/TU | 1.145572 | coincide |
| ej1 t − τ | ídem | 1.2025 TU | 1.202528 | coincide |
| ej2 ν | t − τ = 1.2025 TU, p = 2 AU | 71.80° | 71.79895° | coincide |
| ej2 r | ídem | 1.524 AU | 1.523981 | coincide |
| ej1 ΔV1, Vc2, ΔV2, ΔV total | — | 0.4142 / 0.8100 / 0.6820 / 1.0962 AU/TU | — | no soportado |
| ej1 TOF en días | — | 69.90 días | — | no soportado: TU_Sun no figura en el enunciado |

## Notas

- **El radio de Marte.** El valor r = 1.524 AU lo adopta la solución impresa. El test lo
  transcribe como dato, no lo deduce.
- **El perigeo del ejemplo 2.** El enunciado da p = 2 AU y el test transcribe r_p = 1 AU,
  porque p = 2 r_p es la definición de la parábola.
- **Tests de dominio** (`tests/test_aero_parabola_barker.py`, 20 tests):
  - cuadratura scipy de dt = r²/h dν;
  - brentq sobre Barker;
  - límite e → 1⁺ de `hyperbolic_time`;
  - simetría;
  - R grande sin cancelación;
  - dominio;
  - fallo cerrado.
- **Mutaciones:** 10 de 11 muertas. La que sobrevive, `r < rp → r < 0`, es equivalente: `acos` ya
  rechaza |x| > 1 con INVALID.
- **Hueco detectado, sin corregir.** `propagate_from_radius_speed_anomaly` no admite la parábola
  exacta (α = 0): Newton no converge y falla cerrado. La parábola se resuelve con estas
  entradas propias.
- **Alcance.** Coinciden estos 6 valores con nombre. Eso no prueba la corrección general.
