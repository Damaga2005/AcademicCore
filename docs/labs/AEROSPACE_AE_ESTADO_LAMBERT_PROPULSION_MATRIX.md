# AerospaceLab — matriz del corte «estado orbital, Lambert y propulsión» (2026-12-06)

> **Sincronización 2026-12-11 (capa 70).** Esta matriz documenta su corte de origen y su evidencia no cambia; el estado vigente del laboratorio (Oleadas 0–6, puertas NO CERTIFICADO 14 + 51, matriz de 35 requisitos) está en `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 y en `AEROSPACE_SPEC_RECONCILIACION.md`.


> **Qué es.** Tercer corte de motor del laboratorio aeroespacial (corte «huecos»), tras «AE transfers» y
> «AE maniobras». Añade el estado orbital (elipses, apagado, Kepler en el tiempo, hipérbolas,
> perturbaciones), el problema de Lambert con salida, aproximación y sobrevuelo, y la propulsión de
> tobera, cámara, sólidos, atmósfera estándar y Barrowman. Se hace para resolver **todos** los problemas
> de Braeunig con cifra impresa (catálogo:
> [`AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`](AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md)). **No** es una
> fase cerrada ni certificada: la CI de GitHub no se ha ejecutado y la suite completa tampoco.
>
> Versiones propias: `ORBIT_STATE_VERSION = "ae-orbit-state/4"` (parábola: `parabolic_time`, `parabolic_anomaly_after`; /4: `gravity_equilibrium`, vistas M y n en `HyperbolicTime`/`HyperbolicPropagation`, `Ellipse.period_min`), `LAMBERT_VERSION = "ae-lambert/4"` (casos especiales: `elements_from_state_general`; /4: vista `GeneralElements.p`), `STATE_VECTOR_VERSION = "ae-state-vector/3"` (`state_after_true_anomaly_change`), `PATCHED_MISSION_VERSION = "ae-patched-mission/1"`, `CANONICAL_TRIP_VERSION = "ae-canonical-trip/1"` (`tangent_transfer`, `hohmann_round_trip`), `RADIUS_CROSSING_VERSION = "ae-radius-crossing/1"` (`radius_crossing`), `INTERCEPT_VERSION = "ae-intercept/1"` (`interception`);
> `ENGINE_VERSION = "f16-orbital/1"` no cambia.

## Archivos

| Archivo | Contenido |
|---|---|
| `src/academic_core/domain/circuits/orbital/orbit_state.py` | Elipse por ápsides, perigeo o (a, e); órbita desde el apagado; fecha juliana (Meeus) y GMST (IAU 1982); orientación del lanzamiento; Kepler en el tiempo y su serie de baja precisión; estado en una anomalía (elipse o hipérbola); hipérbola desde (r, v, φ); tiempo hiperbólico; nodos de intersección; tasas J2 y lunisolares; arrastre por vuelta |
| `src/academic_core/domain/circuits/orbital/lambert.py` | Vectores; elementos desde (r, v); Lambert por iteración en p (bisección); salida hiperbólica; aproximación con distancia de paso (convenio de Braeunig); sobrevuelo plano |
| `src/academic_core/domain/circuits/orbital/rocket.py` | Velocidad de salida de tobera, garganta, salida adaptada, tobera fija por garganta (`throat_nozzle`: c*, ṁ, Me desde pe o desde Ae, Ae/At, ue, FV y F a pa con `thrust`, Isp con `specific_impulse`), ascenso vertical de cohete sonda (`vertical_ascent`), grano sólido con regresión dada (`solid_grain`), cámara (L*, cono), combustión de sólido (ley de Saint-Robert), densidad ideal de mezcla, atmósfera estándar 1976 (0–86 km), Barrowman |
| `src/academic_core/domain/circuits/orbital/problems.py` | Entradas de enunciado de todo lo anterior (`elipse_*`, `orbita_desde_apagado`, `orientacion_lanzamiento`, `tiempo_entre_anomalias`, `anomalia_tras`, `estado_en_anomalia`, `perturbaciones_*`, `arrastre`, `nodos_interseccion`, `hiperbola_desde_estado`, `estado_en_hiperbola`, `tiempo_hiperbolico`, `velocidad_salida_tobera`, `condiciones_garganta`, `salida_tobera`, `tobera_garganta`, `ascenso_vertical`, `grano_solido`, `camara_combustion`, `combustion_solido`, `densidad_propulsante`, `centro_de_presiones`, `atmosfera_estandar`, `lambert`, `elementos_desde_estado`, `elementos_transferencia_lambert`, `salida_hiperbolica_lambert`, `aproximacion_lambert`, `sobrevuelo_plano`) |
| `src/academic_core/domain/circuits/orbital/statement.py` | Unidades `mm`, `cm`, `AU` (con 1 AU fijada por el enunciado), `day(s)`, `atm`, `g/ml`, `g/cm^3`, `kg/m^3` |
| `src/academic_core/domain/circuits/orbital/__init__.py` | Reexporta los módulos nuevos (162 nombres en `__all__`, todos resolubles) |
| `tests/test_aero_estado_lambert_propulsion.py` | 62 pruebas de dominio con oráculos independientes |
| `src/academic_core/domain/circuits/orbital/state_vector.py` | (corte «lo no demostrado») Elementos → (r, v) (COE2RV, con casos circular/ecuatorial) y propagación de (r, v) con variables universales y Stumpff |
| `src/academic_core/domain/circuits/orbital/orbit_design.py` | Inclinación sol-síncrona, inclinación crítica, diseño Molniya (J2 secular) |
| `src/academic_core/domain/circuits/orbital/ascent.py` | Giro gravitatorio 2D con atmósfera 1976: pérdidas de gravedad y arrastre **calculadas** |
| `tests/test_aero_estado_vectorial.py`, `tests/test_aero_diseno_orbitas.py`, `tests/test_aero_ascenso_giro.py` | 17, 13 y 7 pruebas |
| `tests/test_aero_diagnostico_braeunig.py` | 9 pruebas de **diagnóstico** (no validación) de las discrepancias de Braeunig |

## Matriz

Evidencia independiente: **publicada** (cifra de Braeunig resuelta por el motor; detalle en el catálogo),
**RK4** (integración numérica float del problema de dos cuerpos), **float** (cálculo independiente en
`math`), **tabla** (valores publicados ajenos al motor), **2º camino** (comprobación interna del motor).

| Id | Alcance | Implementación | Hipótesis / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| AS-01 | Elipse por ápsides, perigeo o (a, e) | `ellipse_from_*` | 0 ≤ e < 1; ra ≥ rp; v_p entre circular y escape | `test_ellipse_*` | **publicada** 4.4–4.7 (4.5-Ra discrepa por redondeo); **float** vis-viva y momento angular | hecho |
| AS-02 | Órbita desde el apagado (ζ cenital) | `burnout_orbit` | 0 < ζ < 180°; v < v_esc; e > 0 (circular exacta: `UNSUPPORTED`) | `test_burnout_*` | **publicada** 4.8–4.11; **RK4** (rp, ra en una vuelta, rel. 1e-6); **float** ν; 2º camino: ecuación 4.26 y 4.27 | hecho |
| AS-03 | Fecha juliana y GMST | `julian_date`, `gmst_deg` | Gregoriano (≥ 1583); UT | `test_julian_date_*`, `test_gmst_published_examples` | **tabla**: Meeus ej. 7.a, 12.a, 12.b | hecho; mutante superviviente 360,98564736629 → 360,9856473663 (1E-11 °/día): < 4E-7° a menos de ~110 años de J2000, por debajo de la precisión de Meeus; ningún oráculo accesible lo distingue (equivalente en la práctica) |
| AS-04 | Orientación i, u, ω, Δλ, λ₁, Ω del lanzamiento | `launch_orientation` | Tierra esférica; sin rotación en el instante | `test_launch_orientation_float_vectors` | **publicada** 4.12 (Ω discrepa ~1 s de GMST); **float** normal r × t | hecho |
| AS-04b | Acimut de lanzamiento (ascendente y descendente) y θ = Ω + Δλ para una inclinación | `launch_azimuth`, `problems.acimut_lanzamiento` | Tierra esférica sin rotación; 0° < i < 90°; i ≥ |φ| | `test_acimut_lanzamiento_dominio`, `test_aero_validacion_oficial_asu_lanzamiento.py` | **oficial** ASU MAE 462 L9 diap. 19: 3/4 coinciden, θ₁ xfail (β redondeado en la fuente); ida y vuelta con AS-04 | hecho (oficial) |
| AS-05 | Kepler en el tiempo (tiempo entre anomalías, propagación, serie) | `time_between_true_anomalies`, `propagate_true_anomaly`, `true_anomaly_series` | 0 ≤ e < 1 | `test_kepler_*`, `test_true_anomaly_series_is_low_accuracy_only` | **publicada** 4.13, 4.14; **RK4** (ν tras 1 200 s, 1e-9); aditividad e ida y vuelta | hecho; el vector (r, v) en el tiempo, en AS-21 |
| AS-06 | Estado en una anomalía (elipse o hipérbola) | `state_at_true_anomaly` | Dentro de las asíntotas en hipérbola | `test_state_at_true_anomaly_identities` | **publicada** 4.15, 4.27 (r discrepa por redondeo); **float** perifocal | hecho |
| AS-07 | Hipérbola desde (r, v, φ) y tiempo hiperbólico | `hyperbola_from_state`, `hyperbolic_time` | Energía > 0 | `test_hyperbola_*`, `test_hyperbolic_time_rk4_and_additivity` | **publicada** 4.26, 4.28; **RK4** (ν tras t, 1e-8); **float** energía y b = h/V∞ | hecho |
| AS-08 | Nodos de intersección | `intersection_nodes` | Planos distintos | `test_intersection_nodes_*` | **publicada** 4.24; **float** (en ambos planos, antípodas) | hecho |
| AS-09 | Tasas J2 y lunisolares | `j2_rates`, `lunisolar_rates` | Secular; n en rev/día solar (Braeunig usa 1 436 min: 4.16-ΩSun discrepa) | `test_j2_*`, `test_lunisolar_*` | **publicada** 4.16, 4.17; **float** Vallado; inclinaciones polar y crítica | hecho |
| AS-10 | Arrastre por vuelta y vida estimada | `drag_decay` | Órbita circular; ρ y H **dados** | `test_drag_decay_scaling_and_lifetime` | **publicada** 4.18 (**parcial**: ρ, H y área del test); **float** | hecho en su alcance |
| AS-11 | Elementos desde (r, v) | `elements_from_state` | No circular ni ecuatorial (`UNSUPPORTED`); no parabólica | `test_elements_from_state_*` | **publicada** 5.5 (e, i, ν0 discrepan por v1 redondeado en la fuente); **float** ida y vuelta desde elementos (3 órbitas); **oficial** ASU MAE 462 L6 (e, ê, i, Ω, ω, f; con `elementos_orbitales(du=…)` también h, n, a, p y energía canónicos): 25/25 | hecho; elementos → estado en AS-20 |
| AS-12 | Lambert por iteración en p | `lambert_p_iteration` | Directa, < 1 vuelta, Δν ≠ 0, 180° | `test_lambert_*` | **publicada** 5.3, 5.4; **RK4** (r1, v1 → r2 en 207 días, 1e-9); 2º camino: vis-viva en ambos extremos, h conservado, f ġ − ḟ g = 1 | hecho |
| AS-13 | Salida hiperbólica, aproximación con distancia de paso, sobrevuelo plano | `hyperbolic_departure`, `miss_distance_approach`, `planar_flyby` | Cónicas acopladas; sobrevuelo en el plano | `test_hyperbolic_departure_energy`, `test_miss_distance_approach_identities`, `test_planar_flyby_*` | **publicada** 5.6, 5.7, 5.8; **float** \|V∞\| conservado y giro | hecho |
| AS-14 | Tobera fija por garganta: c*, ṁ, Me, Ae/At, ue, FV y F a pa | `throat_nozzle`, `problems.tobera_garganta` | Isentrópica, gas ideal, k y M constantes, garganta sónica, sin separación | `test_aero_tobera_garganta.py` (diferencial con las entradas previas, float, adaptada, vacío, rechazos) | **oficial** MIT 16.50 HWK 3(a): 7/10 coinciden, 3 `xfail` (errata de ue1; 1 atm = 1.013E5 Pa en la solución); TU Delft AE2203 cap. 3 ej. 1-2: 12/15, 3 `xfail` (errata del ej. 2); 2º camino ṁ = ρ*a*At, ue = Me·a_e, FV = Cf·Pc·At | hecho; un solo problema oficial |
| AS-14b | Garganta desde el caudal y salida adaptada a una altitud | `exhaust_velocity`, `throat_conditions`, `nozzle_exit` | Isentrópica, gas ideal, k y M constantes | `test_exhaust_velocity_limits`, `test_throat_and_exit_isentropic_float` | **publicada** 1.5, 1.7, 1.8 (**parciales**: Tc, M, k de gráficas); **float** relaciones presión–Mach y área–Mach | hecho; sin caso oficial |
| AM-12 / AM-13e | Empuje con término de presión e Isp de una tobera dada; cohete sonda vertical | `throat_nozzle` (modo Ae, R dada), `thrust`, `specific_impulse`, `vertical_ascent`; `problems.tobera_garganta`, `ascenso_vertical` | Tobera isentrópica (rama supersónica); vertical, g constante, sin arrastre, c = ue | `test_aero_tobera_garganta.py` (ida y vuelta área↔presión, R ≡ M, Isp coherentes, RK4 del ascenso, rechazos) | **oficial** MIT Unified P6 (2004): 10/12 coinciden, 2 `xfail` (g = 9.8 en la solución); 2º camino h = ∫v dt (forma con mf) | hecho; un solo problema oficial; las entradas directas `empuje`/`impulso_especifico` (AM-12b) siguen solo con Braeunig |
| AM-13f | Ascenso vertical por T/W, Isp, Δv ideal o velocidad de apagado; pérdida por gravedad, aceleraciones, culminación e impacto | `problems.ascenso_vertical(isp=, g0=, thrust_to_weight=, thrust=, burn_time=, ideal_delta_v=, dry_mass=, burnout_speed=)`, `rocket.vertical_ascent_for_burnout_speed` | Vertical, g constante, sin arrastre; T/W con la g local | `test_aero_ascenso_cobertura_ext.py` (RK4 float, ida y vuelta, rechazos; mutación) | **oficial** TU Delft AE1102 ene-2011 P4 (6/6) y ene-2012 D (4/8; D3 con nota «answers were wrong» y D6-D8 sin −g·tb²/2: xfail) | OFICIAL |
| AS-15 | Cámara de combustión | `combustion_chamber` | Cilindro + cono de semiángulo θ; L*, Lc dados | `test_combustion_chamber_volume_float` | **publicada** 1.9 (**parcial**); **float** volumen | hecho |
| AS-16 | Grano sólido con regresión dada: ṁ = ρ·r·S y espesor r·tb | `solid_grain`, `problems.grano_solido` | r y S constantes; grano frontal S = πD²/4 | `test_aero_tobera_garganta.py` (área ≡ diámetro, completo, rechazos) | **oficial** TU Delft AE2203 cap. 5.2: 2/2 | hecho; dos ejemplos |
| AS-16b | Combustión de sólido (Saint-Robert) y densidad de mezcla | `solid_burn`, `mixture_density` | r = a·Pcⁿ (mm/s, Pc en Pa); fracciones que suman 1 | `test_solid_burn_and_mixture` | **publicada** 1.10, 1.11 (**parcial**) | hecho; sin caso oficial |
| AS-17 | Atmósfera estándar 1976 | `standard_atmosphere` | 0–86 km; R* = 8 314,32 | `test_standard_atmosphere_*` | **tabla**: 7 cotas de la norma (rel. 2e-6); **oficial**: tabla I impresa de la norma (NASA-TM-X-74335, págs. 53-67), 30 altitudes × (T, P, ρ): **88/90 coinciden** (tol. último dígito); ρ a 84 y 85.5 km, xfail (1.3 y 1.2 unidades; la tabla oscila ±3E-5 en la banda de 80-86 km). T = TM impresa entre 80 y 86 km (la norma deja la corrección M/M0 al usuario) (`AEROSPACE_VALIDACION_OFICIAL_US76_BAJA.md`) | **OFICIAL** |
| AS-17b | Atmósfera 1976 entre 86 y 1000 km | `us76_upper.upper_atmosphere`, `problems.atmosfera_superior`, E0 `upper-atmosphere` | Ecuaciones de difusión de la norma (N₂, O, O₂, Ar, He, H); gas de fondo y M(H) según lecturas documentadas; Simpson 0,05/0,1/0,5 km | `test_aero_atmosfera_superior.py` | **oficial** (tablas I y VIII de la norma): 84/88 coinciden, 4 discrepan (P, 5 cifras, xfail estricto); **scipy DOP853** sobre la eq. (6) despejada de otra forma (12 cotas, 2e-6); mutación 8/8; 2º camino: paso doble (Richardson) y ρ = PM/(R*T) | hecho; el ascenso sigue con vacío por encima de 86 km (`AEROSPACE_VALIDACION_OFICIAL_US76.md`) |
| AS-18 | Barrowman | `barrowman` | Subsónico; ojiva cónica/ojival/parabólica; 3, 4 o 6 aletas | `test_barrowman_scaling_and_nose_only`, `test_barrowman_transicion_forma_original`, `test_barrowman_sin_transicion_y_pulgadas`, `test_aero_validacion_oficial_umn_barrowman.py` | **oficial** UMN AEM 1905 (8/8, sin transición, 4 aletas cónica); publicada 3.1; homotecia exacta | hecho (oficial) |
| AS-20 | Elementos → (r, v) | `state_from_elements`, `problems.estado_desde_elementos` | p o a; elipse, parábola (con p), hipérbola dentro de las asíntotas; circular inclinada (u), elíptica ecuatorial (ϖ), circular ecuatorial (λ), retrógrada ecuatorial | `test_state_from_elements_*` | **float/otro código**: ida y vuelta con `elements_from_state` (BMW) en 4 elipses y 1 hipérbola (1e-12); geometría r ⟂ h, z = 0, nodo en u = 0; 2º camino: \|r\| por la ecuación de la órbita, \|h\|, dirección de h, energía | hecho; **sin examen oficial**. Caso **publicado** (2026-12-08, orbital-mechanics.space E0): (r, v) → elementos 16/16 coinciden; la vuelta con los elementos **redondeados** impresos discrepa en 7 cifras (`xfail` estricto: la página usa los valores sin redondear; `AEROSPACE_VALIDACION_OFICIAL_ORBITAL_MECHANICS_SPACE.md`). Vallado ej. 2-6 sigue sin contar (enunciado no encontrado impreso) |
| AS-21 | Propagación de (r, v) en el tiempo | `propagate_state`, `problems.propagar_estado` | Dos cuerpos; variables universales (elipse, casi parábola, hipérbola, hacia atrás); Newton en χ con presupuesto de 200 | `test_propagate_*`, `test_stumpff_*` | **RK4** float: 4 casos fijos (1e-7) y **batería aleatoria de 25 órbitas** con semilla fija (2e-6); **otro camino**: ν de `propagate_true_anomaly` (1e-25); periodo completo e ida y vuelta (1e-20 m); 2º camino: energía, h, f·ġ − ḟ·g = 1 | hecho; **oficial** con un solo valor: ASU MAE 462 L10, |r_t(t2)| = 10 520 km tras 30 min (`propagar_estado`). Caso **publicado** (2026-12-08, orbital-mechanics.space E5): r, v, χ, r0, v_r0, r_p coinciden (10/11); α discrepa en la 16.ª cifra (float64 de la fuente, `xfail` estricto). E3/E4: Kepler hiperbólico y (r, v, ν) → ν con χ (`AEROSPACE_VALIDACION_OFICIAL_ORBITAL_MECHANICS_SPACE.md`) |
| AS-22 | Inclinación sol-síncrona | `sun_synchronous_inclination`, `problems.orbita_sol_sincrona` | J2 secular; año del enunciado; no existe si \|cos i\| > 1 (`UNSUPPORTED`) | `test_sun_synchronous_*` | **float** (6 órbitas, 1e-12); umbral de existencia (a·0,999 sí, a·1,001 no); monotonía; 2º camino: Ω̇ de `j2_rates` = 360°/año | hecho; **sin caso oficial** |
| AS-23 | Inclinación crítica y Molniya | `critical_inclination`, `molniya_design`, `problems.orbita_molniya` | J2 secular; periodo y perigeo dados | `test_critical_inclination`, `test_molniya_*` | **float** a, e, ra, Ω̇ (prógrada y retrógrada); 2º camino: T, rp + ra = 2a, ω̇ de `j2_rates` = 0 | hecho; **sin caso oficial** |
| AS-24 | E0 de los nuevos motores | `maneuvers.py`: tipos `state`, `propagate`, `sun-sync`, `molniya`, `gravity-turn` | — | `test_aero_e0_ui_ejercicios.py` (mismos tests que los 14 tipos previos) | — | hecho |
| AS-25 | Pérdidas de lanzamiento calculadas | `gravity_turn` (una etapa, sin rotación) y `multistage_ascent` (`ae-ascent/3`), `problems.ascenso_giro_gravitatorio`, `ascenso_varias_etapas` | Plano en cartesianas inerciales, Tierra esférica; rotación con ω·cos φ (exacta en el ecuador, aproximada en otra latitud); etapas en serie sin pausas; giro gravitatorio respecto del aire tras un desvío instantáneo; atmósfera 1976 hasta 86 km, `us76_upper` de 86 a 1000 km (ascent/3) y vacío encima; Cd constante; RK4 de 0,5 s | `test_gravity_turn_*`, `test_multistage_*`, `test_kick_jump_only_with_rotation` | **scipy DOP853** en polares (una etapa) y en **cartesianas escritas aparte** (dos etapas, con y sin rotación; 2e-5); Δv ideal float de dos etapas; tendencias (rotación aporta ω·R, latitud 60° la mitad, guiado > 0 solo con rotación); 2º camino: ∫T/m = Σ Isp·g0·ln (1e-9), \|v_f\| − \|v_0\| = ideal − pérdidas + salto del desvío (1e-9) y paso mitad (1e-5) | hecho en el **modelo**; pérdida de guiado calculada (no 0 con rotación); no describe un lanzador real; **sin caso oficial** |
| AS-25b | Guiado programado de tangente lineal | `LinearTangentGuidance`, `multistage_ascent(guidance=)`, `ascenso_varias_etapas(guided_from_stage=, pitch_start=, pitch_end=)` | Desde la etapa indicada (≥ 2) hasta el apagado, tan φ lineal en t; φ sobre la horizontal local; programa fijo (no lazo cerrado, sin objetivo de órbita) | `test_linear_tangent_guidance_*` | **scipy DOP853** con la ley escrita aparte (v, h a 2e-5 y γ a 2e-5 rad, con rotación y atmósfera); balance de Δv del motor (1e-9) | hecho en el **modelo**; sin caso oficial |
| AS-25c | Guiado con objetivo de órbita | `target_linear_tangent` (`TargetedAscent`) | Disparo sobre φ₀, φ₁ (Newton + Broyden, paso ≤ 0,2 rad) hasta altitud y γ de apagado; tolerancias 10 m y 1E-5 rad; guiado previo al vuelo (el re-guiado en vuelo es AS-25d); fallo cerrado MAX_ITERATIONS/DIVERGED/SINGULAR | `test_targeted_linear_tangent_*` | **scipy** con los φ hallados y su propia integración: 300 km a 50 m y γ a 1E-4 rad; objetivo inalcanzable → error | hecho en el **modelo**; sin caso oficial |
| AS-25d | Re-guiado en vuelo (lazo cerrado) | `closed_loop_linear_tangent` (`ClosedLoopAscent`); `_integrate` admite estado inicial y parada | Vehículo «real» con empuje e Isp × factor (mismo gasto); el guía re-planifica φ₀, φ₁ con el modelo nominal desde el estado real en los instantes dados; sin ruido de medida; no es PEG | `test_closed_loop_reguidance_against_thrust_error_and_scipy`, `test_closed_loop_invalid_update_times` | empuje −3 %: lazo abierto falla ~51 km y 0,029 rad; con 3 re-guiados, 89 m y 0,0018 rad; **scipy** con las leyes por tramos elegidas y el empuje real reproduce el apagado (20 m, 2E-5 rad, v a 2E-5) | hecho en el **modelo**; sin caso oficial |
| AS-25e | Re-guiado con más perturbaciones, periódico y con estimación de empuje por acelerómetro | `closed_loop_linear_tangent(..., isp_factor=, cd_factor=, payload_delta_kg=, update_period_s=, freeze_before_s=, estimate_thrust=, sample_dt_s=)`; `_estimate_stage`, `_apply_estimate` | La ley se normaliza con los tiempos **nominales** (antes usaba el apagado real, que el guía no conoce); si la etapa guiada real empieza antes que la nominal, la primera ley se extrapola hacia atrás; con `estimate_thrust` dos lecturas ideales de a = T/m en la etapa en curso dan v_e (pendiente de 1/a) y T con la masa nominal de la etapa ⇒ gasto y apagado estimados; sin ruido de medida; masa de la carga real desconocida para el guía; solo la etapa en curso se estima | `test_closed_loop_isp_error_needs_thrust_estimation`, `test_closed_loop_periodic_reguidance_other_disturbances` (Cd × 1,5; empuje + 4 %), `test_closed_loop_new_options_validation`; el caso de AS-25d (empuje − 3 %) da lo mismo que antes (89 m) | **scipy DOP853** rehace el vuelo del vehículo real con las leyes por tramos del motor (20 m, 2E-5 rad); el apagado estimado coincide con el real calculado aparte (1E-6 s). Medido (sin corregir → re-guiado cada 40 s): Isp − 3 %: 11,6 km → **sin estimación no llega** (−1,3 km, 0,021 rad: sin verificar) → con estimación 0,77 m; Isp + 3 % con estimación: 11,2 km → 1,4 m; empuje − 5 %: 92 km → sin estimación 666 m y 0,0062 rad (sin verificar) → con estimación 0,12 m; empuje + 4 %: 56 km → 91 m; Cd × 1,5: 14,7 km → 1,4 m; carga + 150 kg: 3,1 km → 134 m sin estimación, pero **con estimación empeora** (10 m y 0,0032 rad: sin verificar), porque la masa nominal supuesta infravalora el gasto y retrasa el apagado previsto; la estimación sirve para errores de empuje/Isp, no de masa. Los valores medidos salen de un script de exploración; en tests quedan Isp − 3 % (con y sin estimación), Cd × 1,5 y empuje + 4 % | hecho en los casos medidos; **sin caso oficial**; no es PEG (no hay predicción de velocidad a apagar ni ruido de navegación); demuestra solo esos perfiles |
| AS-25f | Navegación con sesgo y límite de observabilidad del acelerómetro | `closed_loop_linear_tangent(..., nav_radial_error_m=, nav_speed_error_m_s=)`, `_nav_state`; `_estimate_stage` usa el intervalo real entre lecturas (antes dividía por el nominal y dejaba un sesgo relativo de 1E-10 en v_e) | Sesgo fijo en el estado que usa el guía (el vuelo real sigue con el estado verdadero); sin ruido aleatorio | `test_closed_loop_navigation_bias_passes_to_burnout_altitude`, `test_nav_state_bias_geometry`, `test_thrust_and_mass_errors_are_indistinguishable_with_accelerometer_only` | **Demostración analítica en test**: con v_e igual, empuje × k y masa de etapa / k dan a(t) idéntica (1E-40) y el estimador devuelve lo mismo aunque los apagados reales difieran: un error de masa **no es observable** con solo el acelerómetro (por eso empeora el caso de carga + 150 kg de AS-25e). Medido: sesgo 100 m y 1 m/s → −111 m y 4E-5 rad; 1000 m y 10 m/s → −1111 m y 4E-4 rad (el sesgo radial pasa casi 1:1 a la altitud) | hecho; cerrar errores de masa exigiría otro sensor o medir la masa (fuera de alcance); sin ruido aleatorio ni filtro de navegación; sin caso oficial |
| AS-19 | Fallo cerrado, arquitectura, regresión `copy_abs` | módulos nuevos y `orbits.py`, `kepler.py` | Sin `abs()`, `eval`, Qt ni red | `test_fail_closed_*`, `test_orbital_modules_no_bare_abs_or_dangerous_imports`, `test_copy_abs_negative_paths_still_converge` | — | hecho |

### Mutación manual (corte «huecos»)

8 defectos introducidos uno a uno (factor de vis-viva, C del apagado, coeficiente lunisolar, tasa del
GMST, factor de ojiva ojival, R* de la atmósfera, factor de la inyección hiperbólica, criterio de parada
de Lambert); **7 detectados**. Superviviente: la 11.ª cifra de la tasa del GMST (360,98564736629 →
…663), por debajo de la precisión de los ejemplos de Meeus. No es una campaña exhaustiva.

### Mutación manual (corte «lo no demostrado»)

Sobre los módulos nuevos, 15 defectos uno a uno: `state_vector` 8 (fila de la matriz de rotación, serie
de Stumpff ×2, derivada de Newton, v perifocal, ġ con r0, tolerancia de Newton, signo de la 3.ª columna),
`orbit_design` 3 (factor 3/2, sin² i = 3/4, ra), `ascent` 4 (½ del arrastre, término v²/r, techo de la
atmósfera, paso de RK4). **14 detectados**; el no detectado (3.ª columna de la matriz) era un **mutante
equivalente**: esa columna solo multiplicaba la componente z perifocal, que es 0. Se eliminó ese código
muerto. No es una campaña exhaustiva.

## Huecos (no hechos)

| Hueco | Laguna |
|---|---|
| Caso oficial con enunciado completo de elementos → estado, propagación, sol-síncrona, Molniya o giro gravitatorio (regla 11) | — |
| Guiado activo distinto del giro gravitatorio; lanzamiento fuera del plano este | L4, L10 |
| Hipérbolas en `ClassicalElements` | L12 |
| Lambert de más de una vuelta o retrógrado; sobrevuelo 3D | — |
| Interfaz de estado orbital, Lambert y propulsión (la E0 sí los cubre) | §17 |

## Lo que no se puede demostrar

Ninguna batería de pruebas demuestra la corrección general del motor: cubre los casos que ejecuta. Lo que
hay es evidencia acumulada e independiente (cifras publicadas, RK4, scipy, tablas, identidades, mutación).
Tampoco se demuestra que el modelo describa la realidad: dos cuerpos, J2 secular de primer orden,
impulsos instantáneos, atmósfera estándar y un ascenso sin rotación ni guiado son aproximaciones con error
propio que estas pruebas no miden.

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_estado_lambert_propulsion.py
```
`62 passed`. Suite completa y CI de GitHub: **no ejecutadas**.

Corte «lo no demostrado» (2026-12-07):

```
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider tests/test_aero_estado_vectorial.py \
  tests/test_aero_diseno_orbitas.py tests/test_aero_ascenso_giro.py tests/test_aero_diagnostico_braeunig.py \
  tests/test_aero_e0_ui_ejercicios.py
```
`17 passed`, `13 passed`, `7 passed`, `9 passed`, `52 passed` (fichero a fichero). Relacionados: `993 passed, 3 skipped, 28 xfailed` (24 ficheros aero, F16, satcom, arquitectura, producto, UX, E0 y E01–E04, docs contra motor y `ci_r_sin_referencias`; código de salida 0).
Suite completa y CI de GitHub: **no ejecutadas**.

## Anexo 2026-12-10 (extensiones ORACULO fuera del inventario)

| Capacidad | Motor | Evidencia |
|---|---|---|
| Equilibrio químico TP/adiabático (datos NASA-7) | `orbital/equilibrium.py` | tests/test_aero_equilibrio.py (vs scipy SLSQP) |
| Contorno bell Huzel-Rao + área-Mach | `orbital/nozzle_contour.py` | tests/test_aero_tobera_fem.py |
| Tobera cónica CF/divergencia/fricción y óptimo | `orbital/advanced_orbit.py` | id. |
| Bajo empuje (Edelbaum + espiral) | id. | tests/test_aero_avanzado_orbita.py |
