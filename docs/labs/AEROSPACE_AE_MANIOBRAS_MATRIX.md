# AerospaceLab — matriz del corte «maniobras» (2026-12-06)

> **Qué es.** Segundo corte de motor del laboratorio aeroespacial, tras «AE transfers»
> ([`AEROSPACE_AE_TRANSFERS_MATRIX.md`](AEROSPACE_AE_TRANSFERS_MATRIX.md)). Añade cambio de plano,
> maniobra combinada, transferencia de un impulso tangente, bielíptica, escape, esfera de influencia y
> propulsión de primer orden (ecuación del cohete, empuje, Isp, cohete por etapas). Con esto la laguna
> L3 de `AEROSPACE_LAB.md` §2.8 queda **cubierta en su enumeración** (Hohmann, bielíptica, cambio de
> plano, Δv total) y L10 **en parte** (ecuación del cohete sí; balance de Δv de lanzamiento con pérdidas
> de gravedad y arrastre no). **No** es una fase cerrada ni certificada: la CI de GitHub no se ha
> ejecutado y no hay traza E0, interfaz ni ejercicios.
>
> Versión propia `MANEUVERS_VERSION = "ae-maneuvers/1"`; `ENGINE_VERSION = "f16-orbital/1"` no cambia.
> Sin número de fase AE-n por el mismo motivo que el corte anterior (el spec del repositorio solo tiene
> §0–§2).

## Archivos

| Archivo | Contenido |
|---|---|
| `src/academic_core/domain/circuits/orbital/maneuvers.py` | Órbita circular (radio o periodo), cambio de plano, maniobra combinada, ángulo entre planos, Hohmann con cambio de plano, un impulso tangente (y ángulo de fase), bielíptica, exceso hiperbólico, esfera de influencia |
| `src/academic_core/domain/circuits/orbital/rocket.py` | Empuje, impulso específico, Tsiolkovsky, encendido por tiempo, propulsante para un Δv, duración para un Δv, cohete por etapas; `G0_STANDARD = 9.80665` |
| `src/academic_core/domain/circuits/orbital/problems.py` | Entradas de enunciado nuevas: `orbita_circular`, `cambio_de_plano`, `hohmann_con_cambio_de_plano`, `angulo_cambio_de_plano`, `un_impulso_tangente`, `fase_salida_un_impulso`, `transferencia_bieliptica`, `exceso_hiperbolico`, `esfera_de_influencia`, `empuje`, `impulso_especifico`, `delta_v_cohete`, `delta_v_encendido`, `propulsante_necesario`, `duracion_encendido`, `cohete_multietapa`. `hohmann_alrededor` admite además la órbita por periodo (`period_1`/`period_2`) |
| `src/academic_core/domain/circuits/orbital/statement.py` | Unidades nuevas: `min`, `h`, `kg`, `t`, `kg/s`, `N`, `kN`, `MN`, `Pa`, `N/m^2`, `kPa`, `MPa`, `m^2`, `rad/s`, `deg/s`, `deg/day` |
| `src/academic_core/domain/circuits/orbital/transfers.py` | Solo cambia `acos`/`asin`: la comprobación de dominio usa `ctx.abs` (antes `abs()` de Python, que redondea a 28 dígitos) |
| `tests/test_aero_maniobras.py` | 48 pruebas de dominio |
| `tests/test_aero_validacion_oficial_braeunig.py` | Validación con problemas resueltos publicados (regla 11) |
| `docs/labs/AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md` | Catálogo de esa validación |

## Matriz

Leyenda de la columna «Evidencia independiente» como en el corte anterior: **publicada** (cifra impresa de
una solución, resuelta por el motor), **RK4** (integración numérica en float sin las fórmulas cerradas),
**float** (cálculo vectorial independiente en `math`), **2º camino** (comprobación interna con otra
fórmula; las de solo **coherencia** se marcan).

| Id | Alcance | Implementación | Hipótesis / dominio | Pruebas | Evidencia independiente | Resultado 2026-12-06 | Estado |
|---|---|---|---|---|---|---|---|
| AM-01 | Unidades nuevas de enunciado | `statement.parse` | Conjunto cerrado; rechaza unidad cruzada o desconocida (`atm`, `yr`, `deg/h`…) | `test_statement_new_units*` (11 + 1 + 7 rechazos) | — | pasa | hecho |
| AM-02 | Órbita circular: v, T, v_esc; radio desde el periodo | `circular_orbit`, `circular_orbit_from_period`, `problems.orbita_circular` | Dos cuerpos; r, μ > 0; un solo dato de órbita (radio, altitud o periodo) | `test_circular_orbit_*`, `test_orbit_given_two_ways_rejected` | **publicada** 4.1, 4.2, 4.25 (3 coinciden), 4.3 (discrepa por lectura estricta); 2º camino: v·T = 2πr, energías | 3/4 | hecho |
| AM-03 | Hohmann alrededor de la Tierra (caso que faltaba en el corte anterior) | `hohmann_alrededor` con `period_2` | Como AT-02 | (las de AT-02) | **publicada** 4.19: 6 coinciden, 2 discrepan (sumas de redondeos) | 6/8 | hecho en su alcance |
| AM-04 | Cambio de plano simple a módulo constante | `plane_change`, `problems.cambio_de_plano` | Impulsivo; 0 ≤ \|Δi\| ≤ 180° | `test_plane_change_limits_and_sign`, `test_plane_change_float_vectors` | **publicada** 4.21 (2); **float** (20 casos aleatorios); 2º camino: construcción vectorial | 2/2 | hecho |
| AM-05 | Maniobra combinada (ley de cosenos) | `combined_burn` | Ángulo en [0°, 180°]; velocidades ≥ 0 | `test_combined_burn_limits` | 2º camino: construcción vectorial | pasa | hecho |
| AM-06 | Ángulo entre planos orbitales desde (i, Ω) | `plane_change_angle`, `problems.angulo_cambio_de_plano` | i ∈ [0°, 180°] | `test_plane_angle_special_cases_and_float_oracle` (mismo plano, solo i, ecuatorial con Ω distinto, 20 aleatorios) | **publicada** 4.23; **float** con otra parametrización de la normal; 2º camino: atan2(\|a×b\|, a·b) y trigonometría esférica | 1/1 | hecho |
| AM-07 | Hohmann con cambio de plano combinado en la segunda maniobra | `hohmann_with_plane_change`, `problems.hohmann_con_cambio_de_plano` | Todo el giro en r2 | `test_hohmann_with_plane_change_reduces_and_grows` (Δi = 0 ⇒ Hohmann; monotonía; combinar < separar) | **publicada** 4.22: 2 coinciden, 1 discrepa (suma de redondeos) | 2/3 | hecho en su alcance; **no** optimiza el reparto del giro entre las dos maniobras |
| AM-08 | Un impulso tangente: e, ν, φ, velocidades, Δv, E, tiempo de vuelo; ángulo de fase de salida | `one_tangent_burn`, `OneTangentBurn.departure_phase_angle_*`, `problems.un_impulso_tangente`, `fase_salida_un_impulso` | Salida en el pericentro con rA < rB (rB < rA: `UNSUPPORTED`); la elipse debe llegar a rB | `test_one_tangent_*` (reduce a Hohmann con a = (rA+rB)/2, dominio), `test_phase_angle_identity` | **publicada** 4.20 (13), 5.1 (4 coinciden, 1 discrepa), 5.2 (1); **RK4** (r, ν, φ y v a la llegada, rel. 1e-7); 2º camino: r(ν) = rB, h conservado, E por otra fórmula, ν desde E, Δv_B vectorial | 18/19 | hecho en su alcance |
| AM-09 | Bielíptica | `bielliptic_transfer`, `problems.transferencia_bieliptica` | rb ≥ max(r1, r2); r1 ≠ r2 | `test_bielliptic_*` (rb = r2 ⇒ Hohmann + media vuelta; umbrales de la literatura R = 11,5 y 16 lejos de 11,94/15,58; inválidos) | 2º camino: v en ápsides por momento angular. **Sin caso publicado** | pasa | hecho; **sin validación con solución publicada** |
| AM-10 | Exceso hiperbólico desde la velocidad de apagado | `hyperbolic_excess`, `problems.exceso_hiperbolico` | v > v_esc | `test_hyperbolic_excess_domain_and_energy` | **publicada** 4.29; 2º camino: energía = V∞²/2 | 1/1 | hecho |
| AM-11 | Esfera de influencia (Laplace) | `sphere_of_influence`, `problems.esfera_de_influencia` | m_p < m_s | `test_sphere_of_influence_exact_scalings` (2D ⇒ 2R; 32 m_p ⇒ 4R) | **publicada** 4.30 (discrepa por lectura estricta); 2º camino: (R/D)⁵ = (m_p/m_s)² | 0/1 | hecho; la única cifra publicada discrepa por los ceros finales |
| AM-12 | Empuje e impulso específico | `thrust`, `specific_impulse`, `problems.empuje`, `impulso_especifico` | Flujo estacionario; g0 = 9,80665 m/s² | `test_thrust_and_isp` | **publicada** 1.1, 1.6; 2º camino de empuje: solo **coherencia** | 2/2 | hecho |
| AM-13 | Ecuación del cohete: Δv, encendido por tiempo, propulsante para un Δv, duración para un Δv | `tsiolkovsky`, `burn_for_time`, `propellant_for_delta_v`, `burn_time_for_delta_v` y sus entradas | Sin gravedad ni arrastre; c constante | `test_tsiolkovsky_additivity_and_inverses`, `test_rocket_invalid` | **publicada** 1.2, 1.3 (2), 1.4; propiedad exacta: aditividad del logaritmo e inversas; 2º camino: exp/ln | 4/4 | hecho |
| AM-14 | Cohete por etapas | `multistage`, `problems.cohete_multietapa` | Etapas en serie; Isp por etapa | `test_multistage_single_stage_equals_tsiolkovsky` | **publicada** 1.12 (5); 2º camino: masas (real) y suma de Δv (**coherencia**) | 5/5 | hecho |
| AM-15 | Fallo cerrado, arquitectura, determinismo | módulos nuevos | Sin Qt, red, ficheros, `eval` ni `abs()` | `test_fail_closed_when_a_check_does_not_hold` (7 entradas), `test_new_modules_no_dangerous_or_ui_imports`, `test_determinism`, `test_every_problem_verified_by_second_path` | — | pasa | hecho |

### Evidencia de que las pruebas detectan errores (mutación manual)

Se introdujeron 11 defectos, uno cada vez, y se ejecutaron los dos ficheros de pruebas nuevos; los 11
hicieron fallar al menos una prueba:

1. sin el /2 en el seno del cambio de plano;
2. a multiplicado por 1,0001 en la excentricidad del impulso tangente;
3. φ sin el factor e;
4. exponente 0,5 en vez de 0,4 en la esfera de influencia;
5. vc1 en lugar de vc2 en el tercer Δv de la bielíptica;
6. cos Ω en lugar de sin Ω en la normal del plano;
7. g0 = 9,81;
8. c duplicada en la duración del encendido;
9. Pe + Pa en el empuje de presión;
10. `min` = 100 s;
11. E en lugar de M en el tiempo de vuelo.

No es una campaña de mutación exhaustiva.

## Huecos (no hechos)

| Hueco | Laguna | Nota |
|---|---|---|
| Balance de Δv de lanzamiento (pérdidas de gravedad, arrastre, rotación terrestre) | L10 | sin implementar |
| Reparto óptimo del cambio de plano entre las dos maniobras de la Hohmann | L3 | solo «todo en r2» |
| Un impulso tangente desde órbita exterior (rA > rB) | L3 | `UNSUPPORTED` |
| Caso publicado de bielíptica | regla 11 | sin fuente todavía |
| Tobera, cámara y propulsantes (Braeunig 1.5, 1.7–1.11) | — | fuera del alcance de este corte |
| Elipse desde perigeo/apogeo, apagado con ángulo cenital, Kepler en el tiempo (Braeunig 4.4–4.15) | L1, L2, L12 | parte existe en F16 sin entrada de enunciado; no validado |
| Perturbaciones (4.16–4.18), Lambert (5.3–5.5) | L4 | sin implementar |
| Traza E0, interfaz, ejercicios | §15.2, §17, §13 | sin implementar |
| `abs()` de Python en el resto de `orbital` (p. ej. `kepler.py`) y en `satcom` | — | **no revisado** |

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_maniobras.py
```
`48 passed`.

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_braeunig.py -rxX
```
`46 passed, 6 xfailed`.

Tests relacionados con lo tocado (los dos ficheros nuevos, los dos del corte anterior, `test_f16_orbital`,
`test_f8p5_satcom`, `test_architecture`, `test_product_aerospace`, `test_ux_engineering`):

```
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_aero_maniobras.py \
  tests/test_aero_validacion_oficial_braeunig.py tests/test_aero_transfers.py \
  tests/test_aero_validacion_oficial_tudelft.py tests/test_f16_orbital.py tests/test_f8p5_satcom.py \
  tests/test_architecture.py tests/test_product_aerospace.py tests/test_ux_engineering.py
```
`320 passed, 10 xfailed`. **Suite completa: no ejecutada en este corte. CI de GitHub: no ejecutada.**
