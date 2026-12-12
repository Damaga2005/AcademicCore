# AerospaceLab — matriz del corte «maniobras» (2026-12-06)

> **Sincronización 2026-12-11 (capa 70).** Esta matriz documenta su corte de origen y su evidencia no cambia; el estado vigente del laboratorio (Oleadas 0–6, puertas NO CERTIFICADO 14 + 51, matriz de 35 requisitos) está en `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 y en `AEROSPACE_SPEC_RECONCILIACION.md`.


> **Qué es.** Segundo corte de motor del laboratorio aeroespacial, tras «AE transfers»
> ([`AEROSPACE_AE_TRANSFERS_MATRIX.md`](AEROSPACE_AE_TRANSFERS_MATRIX.md)). Añade cambio de plano,
> maniobra combinada, transferencia de un impulso tangente, bielíptica, escape, esfera de influencia y
> propulsión de primer orden (ecuación del cohete, empuje, Isp, cohete por etapas). Con esto la laguna
> L3 de `AEROSPACE_LAB.md` §2.8 queda **cubierta en su enumeración** (Hohmann, bielíptica, cambio de
> plano, Δv total) y L10 **en parte** (ecuación del cohete sí; balance de Δv de lanzamiento con pérdidas
> de gravedad y arrastre no). **No** es una fase cerrada ni certificada: la CI de GitHub no se ha
> ejecutado.
>
> **Actualización 2026-12-06 (corte «huecos»).** Se cierran los huecos que dejaba este corte: un impulso
> tangente hacia dentro (rA > rB), reparto óptimo del cambio de plano en la Hohmann, presupuesto de Δv de
> lanzamiento (rotación terrestre y pérdidas dadas como datos), caso publicado de bielíptica (parcial y no
> oficial), revisión de `abs()` en `orbital` y `satcom` (sin usos de `abs()` de Python; `kepler.py` y
> `orbits.py` pasan a `copy_abs`, comprobado por AST en `test_orbital_modules_no_bare_abs_or_dangerous_imports`),
> traza E0 (`domain/execution/maneuvers.py`), sección «Transferencia» en la interfaz y banco de ejercicios
> (`application/aero_exercises.py`). Elipses, apagado, Kepler, perturbaciones, Lambert, tobera y Barrowman
> van en su propia matriz:
> [`AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md`](AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md).
>
> Versión propia `MANEUVERS_VERSION = "ae-maneuvers/2"` (/2: bielíptica con velocidades de cada elipse, `dv3_signed`, modo canónico y vistas en km/s, horas y días; `apsis_maneuver`/`ApsisManeuver`; vistas de `OneTangentBurn` (a en km y AU, años, km/s) y de `CircularOrbit` (v_esc, Δv a escape, aceleración μ/r²); `ManeuverPropellant`; `HohmannPlaneChange.dv_total_km_s`; en `rocket.py`, `ideal_rocket` y `hover_burn`); `ENGINE_VERSION = "f16-orbital/1"` no cambia.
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
| `tests/test_aero_maniobras.py` | 51 pruebas de dominio |
| `src/academic_core/domain/execution/maneuvers.py` | Traza E0 de 14 tipos de problema (entradas de enunciado) con reproducción |
| `src/academic_core/application/aero_exercises.py` | Banco de 9 ejercicios originales: resuelve con el motor (y E0) y corrige respuestas |
| `src/academic_core/ui/aerospace.py` | Sección «Transferencia» de `OrbitPanel` (Hohmann y bielíptica con las entradas de enunciado) |
| `tests/test_aero_e0_ui_ejercicios.py` | 38 pruebas: E0, interfaz y ejercicios |
| `tests/test_aero_validacion_bieliptica_publicada.py` | Ejemplo publicado de bielíptica (parcial, no oficial) |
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
| AM-13c | Cohete ideal con gasto constante (empuje, aceleraciones inicial/final, Δv o propulsante, duración, g0 del enunciado); vuelo estacionario | `rocket.ideal_rocket`, `rocket.hover_burn`, `problems.cohete_ideal`, `problems.propulsante_suspension` | Masa en seco, Isp, g0 > 0; propulsante o Δv (uno); gasto o duración (uno); t ≥ 0 | `tests/test_aero_cohete_ideal_y_equilibrio.py` | Tsiolkovsky en float; ida y vuelta Δv ↔ propulsante; RK4 de dm/dt = −m·g/c. **Oficial** TU Delft AE1102 diap. 9-10: 28/28 | pasa | hecho en su alcance |
| AM-14c | Maniobra con propulsante (Δv de ápside o Hohmann → Tsiolkovsky); Hohmann con órbita 2 como subida | `problems.maniobra_con_propulsante`, `maneuvers.ManeuverPropellant`, `hohmann_alrededor(raise_2=…)` | Isp o c (uno); r2 = r1 + subida > 0; maniobra 'apside' o 'hohmann' | `tests/test_aero_maniobra_propulsante.py` | Tsiolkovsky en float; raise_2 = r2 explícito. **Oficial** TU Delft AE2104 diap. 10, Q8-Q9: 12/12 (Q9a a_GEO `xfail`) | pasa | hecho en su alcance |
| AM-05 | Maniobra combinada (ley de cosenos) | `combined_burn`, `apsis_maneuver`, `problems.maniobra_en_apside` | Ángulo en [0°, 180°]; velocidades ≥ 0 | `test_combined_burn_limits` | 2º camino: construcción vectorial; v = h/r; reduce a Hohmann y a cambio de plano. **Oficial** TU Delft AE1102 diap. 13-14 y 22 (Q1, Q3 combinada, Q4-Q7, retirada): 7/7 | pasa | hecho en su alcance |
| AM-06 | Ángulo entre planos orbitales desde (i, Ω) | `plane_change_angle`, `problems.angulo_cambio_de_plano` | i ∈ [0°, 180°] | `test_plane_angle_special_cases_and_float_oracle` (mismo plano, solo i, ecuatorial con Ω distinto, 20 aleatorios) | **publicada** 4.23; **float** con otra parametrización de la normal; 2º camino: atan2(\|a×b\|, a·b) y trigonometría esférica | 1/1 | hecho |
| AM-07 | Hohmann con cambio de plano combinado en la segunda maniobra | `hohmann_with_plane_change`, `problems.hohmann_con_cambio_de_plano` | Todo el giro en r2 | `test_hohmann_with_plane_change_reduces_and_grows` (Δi = 0 ⇒ Hohmann; monotonía; combinar < separar) | **publicada** 4.22: 2 coinciden, 1 discrepa (suma de redondeos); **oficial** TU Delft AE1102 ene-2012 C7-C8 (519 km → GEO por 23 h 56 min, Δi = 30°): ΔV1 = 2.3646 y ΔV2 = 1.8518 km/s frente a 2.36 y 1.852, **2/2 coinciden** (`AEROSPACE_VALIDACION_OFICIAL_TUDELFT_AE1102_EXAMENES.md`) | 4/5 | **OFICIAL** |
| AM-16 | Reparto óptimo del cambio de plano entre las dos maniobras de la Hohmann | `hohmann_optimal_plane_split`, `problems.hohmann_reparto_optimo_plano` | Malla de 64 pasos + bisección sobre la pendiente analítica hasta 1E-35 | `test_optimal_plane_split_properties` (no peor que «todo en r1»/«todo en r2»; vecinos peores; Δi = 0) | **float** (barrido denso independiente); 2º camino: pendiente nula en el mínimo interior | pasa | hecho; **sin cifra publicada** |
| AM-17 | Presupuesto de Δv de lanzamiento: rotación terrestre por latitud y acimut, pérdidas dadas | `launch_budget`, `problems.presupuesto_lanzamiento` | Pérdidas de gravedad, arrastre y guiado **como datos** (no se simulan); cos i = cos φ·sin β | `test_launch_budget` (acimut 90° ⇒ Δv = v_orb − v_sitio e i = latitud; 270° ⇒ suma e i = 180° − latitud; pérdidas sumadas; polo ⇒ v_sitio = 0) | **float**; 2º camino: componentes norte/este | pasa | hecho en su alcance; **sin cifra publicada**; aquí las pérdidas son datos (ahora se pueden **calcular** con `gravity_turn`, AS-25 de la matriz de estado) |
| AM-08 | Un impulso tangente: e, ν, φ, velocidades, Δv, E, tiempo de vuelo; ángulo de fase de salida | `one_tangent_burn`, `OneTangentBurn.departure_phase_angle_*`, `problems.un_impulso_tangente`, `fase_salida_un_impulso` | Hacia fuera: salida en el pericentro (rA < rB). Hacia dentro: salida en el apocentro (rA > rB), Δv como módulos; la elipse debe llegar a rB | `test_one_tangent_*` (reduce a Hohmann con a = (rA+rB)/2, dominio), `test_one_tangent_inward_reduces_to_hohmann_and_rk4`, `test_phase_angle_identity` | **publicada** 4.20 (13), 5.1 (4 coinciden, 1 discrepa), 5.2 (1); **RK4** (r, ν, φ y v a la llegada, rel. 1e-7); 2º camino: r(ν) = rB, h conservado, E por otra fórmula, ν desde E, Δv_B vectorial ; **oficial** TU Delft AE1102 diap. 31 (`departure_dv`): V, a, e, θ y 1.29 años coinciden; T en s y días, `xfail` (+0.024 %) | 18/19 + 6/8 | hecho en su alcance |
| AM-09 | Bielíptica | `bielliptic_transfer`, `problems.transferencia_bieliptica` | rb ≥ max(r1, r2); r1 ≠ r2 | `test_bielliptic_*` (rb = r2 ⇒ Hohmann + media vuelta; umbrales de la literatura R = 11,5 y 16 lejos de 11,94/15,58; inválidos) | 2º camino: v en ápsides por momento angular. **Ejemplo publicado no oficial** (Wikipedia, 15 cifras coinciden con μ elegido por el test: **parcial**) ; **oficial** ASU MAE 462 L9 en canónicas: 19/19 | 15/15 parcial + 19/19 oficial | hecho en su alcance |
| AM-10 | Exceso hiperbólico desde la velocidad de apagado | `hyperbolic_excess`, `problems.exceso_hiperbolico` | v > v_esc | `test_hyperbolic_excess_domain_and_energy` | **publicada** 4.29; 2º camino: energía = V∞²/2 | 1/1 | hecho |
| AM-11 | Esfera de influencia (Laplace) | `sphere_of_influence`, `problems.esfera_de_influencia` | m_p < m_s | `test_sphere_of_influence_exact_scalings` (2D ⇒ 2R; 32 m_p ⇒ 4R) | **publicada** 4.30 (discrepa por lectura estricta); 2º camino: (R/D)⁵ = (m_p/m_s)² | 0/1 | hecho; la única cifra publicada discrepa por los ceros finales |
| AM-12 | Empuje e impulso específico | `thrust`, `specific_impulse`, `problems.empuje`, `impulso_especifico` | Flujo estacionario; g0 = 9,80665 m/s² | `test_thrust_and_isp` | **publicada** 1.1, 1.6; 2º camino de empuje: solo **coherencia** | 2/2 | hecho |
| AM-13 | Ecuación del cohete: Δv, encendido por tiempo, propulsante para un Δv, duración para un Δv | `tsiolkovsky`, `burn_for_time`, `propellant_for_delta_v`, `burn_time_for_delta_v` y sus entradas | Sin gravedad ni arrastre; c constante | `test_tsiolkovsky_additivity_and_inverses`, `test_rocket_invalid` | **publicada** 1.2, 1.3 (2), 1.4; propiedad exacta: aditividad del logaritmo e inversas; 2º camino: exp/ln | 4/4 | hecho |
| AM-14 | Cohete por etapas | `multistage`, `problems.cohete_multietapa` (Isp o c por etapa; δ, ε, sensibilidades de la carga) | Etapas en serie | `test_multistage_single_stage_equals_tsiolkovsky`, `test_aero_etapas_dimensionado.py` (diferencias finitas de la carga) | **oficial** UMD ENAE 483 L02 (Atlas V): 13/13; **publicada** 1.12 (5); 2º camino: masas y suma de Δv | 13/13 + 5/5 | hecho |
| AM-14d | Dimensionado por etapas desde Δv, c y δ; reparto de mínima masa | `stage_sizing`, `optimal_stage_split`, `problems.dimensionar_etapas` | δ fija por etapa; óptimo interior (δ > 0) | `test_aero_etapas_dimensionado.py` (barrido por fuerza bruta en 3 etapas, rechazos) | **oficial** UMD ENAE 483 L03 (1)-(2): 18/18; 2º camino: las masas reproducen los Δv con `multistage` | 18/18 | hecho |
| AM-18 | Traza E0 de transferencias y maniobras | `domain/execution/maneuvers.py` (`explain_maneuver`, `replay_maneuver`), `ExplainService.explain_maneuver` y su replayer | 25 tipos fijos (los 14 de maniobras y `state`, `propagate`, `sun-sync`, `molniya`, `gravity-turn`, `sun`, `look-angles`, `ground-track`, `coverage`, `eclipse`, `upper-atmosphere`); entradas de texto; sin `getattr`/`eval`; las comprobaciones son las del propio motor | `test_aero_e0_ui_ejercicios.py`: resultado = entrada del motor, un CHECK por `Check`, replay EQUIVALENT, ida y vuelta JSON, ERROR sin RESULT si falla una comprobación o el enunciado; `test_e0_execution_trace` (política E0) | — | pasa | hecho |
| AM-19 | Interfaz: sección «Transferencia» | `OrbitPanel.compute_transfer`, `solve_transfer` | Órbitas circulares terrestres; Hohmann y, con apocentro, bielíptica | `test_ui_transfer_*` (valores = motor; error marcado); `test_transfer_view_geometry_comes_from_engine_radii` (circunferencias y semielipses = radios del motor; se pinta algo; error ⇒ vista vacía) | — | pasa | hecho; vista `TransferView` a escala (Hohmann arriba, bielíptica abajo) |
| AM-20 | Ejercicios de maniobras | `application/aero_exercises.py` | 9 ejercicios **originales** (no oficiales); respuesta aceptada si error relativo ≤ 0,5 % | `test_exercise_*` (oráculo float vis-viva, todos verificados, tolerancia, entradas inválidas); `test_exercise_evidence_*` (evidencia F9 → `MasteryService.apply_evidence`: acierto sube α, fallo sube β; sin conceptos o sin respuesta no actualiza; motor sin verificar ⇒ sin veredicto) | **float** | pasa | hecho; expuesto como `AcademicApp.aero_exercises`; `evidence()` alimenta la maestría; panel «Ejercicios» en la página aeroespacial (`test_ui_exercise_panel_uses_service`; la columna izquierda pasa a desplazarse en vertical). Banco persistente (migración 036, `AeroExercisesRepository`): ejercicios propios por alumno, guardados solo si el motor los resuelve y verifica, e historial de intentos (`test_aero_banco_ejercicios.py`). Formulario «Ejercicio propio» en el panel (alta con validación del motor, borrado solo de los propios, intentos registrados para el alumno local; `test_ui_own_exercise_form_saves_checks_and_deletes`). `ExerciseService` (biblioteca de ecuaciones de circuitos) y `KnowledgeService` (extracción desde documentos) no son el sitio: no se tocan |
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
| Solución oficial de bielíptica | regla 11 | solo el ejemplo de Wikipedia (parcial). Búsqueda del corte «lo no demostrado»: el PDF de spacerl.com respondió 503 y después cortó la conexión; Sanfoundry, 403; los apuntes AOE4134 de Virginia Tech no traen ejemplo |
| ~~Formulario de alta de ejercicios propios en la interfaz~~ | §13 | **cerrado** en el séptimo corte (formulario en el panel «Ejercicios») |
| Mutante superviviente del GMST: 360,98564736629 → 360,9856473663 (1E-11 °/día) | — | equivalente en la práctica: < 4E-7° a menos de unos 110 años de J2000, por debajo de la precisión impresa de Meeus (y la forma 12.3 de Meeus difiere de la 12.4 en ~10⁻⁶° por sus coeficientes, así que tampoco sirve de oráculo) |

Cerrados en el corte «lo no demostrado»: pérdidas calculadas (`gravity_turn`), vista gráfica de la
transferencia, evidencia de maestría de los ejercicios.

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

Historial: la primera entrega de este corte dio `48 passed` (dominio) y `46 passed, 6 xfailed`
(Braeunig). Corte «huecos»:

```
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_aero_maniobras.py \
  tests/test_aero_estado_lambert_propulsion.py tests/test_aero_e0_ui_ejercicios.py \
  tests/test_aero_validacion_bieliptica_publicada.py
```
`51 passed`, `62 passed`, `38 passed`, `17 passed` (fichero a fichero).

Relacionados: ver `CHANGELOG.md` (corte «huecos»). **Suite completa: no ejecutada. CI de GitHub: no
ejecutada.**
