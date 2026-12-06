# AerospaceLab — matriz del corte «estado orbital, Lambert y propulsión» (2026-12-06)

> **Qué es.** Tercer corte de motor del laboratorio aeroespacial (corte «huecos»), tras «AE transfers» y
> «AE maniobras». Añade el estado orbital (elipses, apagado, Kepler en el tiempo, hipérbolas,
> perturbaciones), el problema de Lambert con salida, aproximación y sobrevuelo, y la propulsión de
> tobera, cámara, sólidos, atmósfera estándar y Barrowman. Se hace para resolver **todos** los problemas
> de Braeunig con cifra impresa (catálogo:
> [`AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`](AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md)). **No** es una
> fase cerrada ni certificada: la CI de GitHub no se ha ejecutado y la suite completa tampoco.
>
> Versiones propias: `ORBIT_STATE_VERSION = "ae-orbit-state/1"`, `LAMBERT_VERSION = "ae-lambert/1"`;
> `ENGINE_VERSION = "f16-orbital/1"` no cambia.

## Archivos

| Archivo | Contenido |
|---|---|
| `src/academic_core/domain/circuits/orbital/orbit_state.py` | Elipse por ápsides, perigeo o (a, e); órbita desde el apagado; fecha juliana (Meeus) y GMST (IAU 1982); orientación del lanzamiento; Kepler en el tiempo y su serie de baja precisión; estado en una anomalía (elipse o hipérbola); hipérbola desde (r, v, φ); tiempo hiperbólico; nodos de intersección; tasas J2 y lunisolares; arrastre por vuelta |
| `src/academic_core/domain/circuits/orbital/lambert.py` | Vectores; elementos desde (r, v); Lambert por iteración en p (bisección); salida hiperbólica; aproximación con distancia de paso (convenio de Braeunig); sobrevuelo plano |
| `src/academic_core/domain/circuits/orbital/rocket.py` | Velocidad de salida de tobera, garganta, salida adaptada, cámara (L*, cono), combustión de sólido (ley de Saint-Robert), densidad ideal de mezcla, atmósfera estándar 1976 (0–86 km), Barrowman |
| `src/academic_core/domain/circuits/orbital/problems.py` | Entradas de enunciado de todo lo anterior (`elipse_*`, `orbita_desde_apagado`, `orientacion_lanzamiento`, `tiempo_entre_anomalias`, `anomalia_tras`, `estado_en_anomalia`, `perturbaciones_*`, `arrastre`, `nodos_interseccion`, `hiperbola_desde_estado`, `estado_en_hiperbola`, `tiempo_hiperbolico`, `velocidad_salida_tobera`, `condiciones_garganta`, `salida_tobera`, `camara_combustion`, `combustion_solido`, `densidad_propulsante`, `centro_de_presiones`, `atmosfera_estandar`, `lambert`, `elementos_desde_estado`, `elementos_transferencia_lambert`, `salida_hiperbolica_lambert`, `aproximacion_lambert`, `sobrevuelo_plano`) |
| `src/academic_core/domain/circuits/orbital/statement.py` | Unidades `mm`, `cm`, `AU` (con 1 AU fijada por el enunciado), `day(s)`, `atm`, `g/ml`, `g/cm^3`, `kg/m^3` |
| `src/academic_core/domain/circuits/orbital/__init__.py` | Reexporta los módulos nuevos (148 nombres en `__all__`, todos resolubles) |
| `tests/test_aero_estado_lambert_propulsion.py` | 62 pruebas de dominio con oráculos independientes |

## Matriz

Evidencia independiente: **publicada** (cifra de Braeunig resuelta por el motor; detalle en el catálogo),
**RK4** (integración numérica float del problema de dos cuerpos), **float** (cálculo independiente en
`math`), **tabla** (valores publicados ajenos al motor), **2º camino** (comprobación interna del motor).

| Id | Alcance | Implementación | Hipótesis / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| AS-01 | Elipse por ápsides, perigeo o (a, e) | `ellipse_from_*` | 0 ≤ e < 1; ra ≥ rp; v_p entre circular y escape | `test_ellipse_*` | **publicada** 4.4–4.7 (4.5-Ra discrepa por redondeo); **float** vis-viva y momento angular | hecho |
| AS-02 | Órbita desde el apagado (ζ cenital) | `burnout_orbit` | 0 < ζ < 180°; v < v_esc; e > 0 (circular exacta: `UNSUPPORTED`) | `test_burnout_*` | **publicada** 4.8–4.11; **RK4** (rp, ra en una vuelta, rel. 1e-6); **float** ν; 2º camino: ecuación 4.26 y 4.27 | hecho |
| AS-03 | Fecha juliana y GMST | `julian_date`, `gmst_deg` | Gregoriano (≥ 1583); UT | `test_julian_date_*`, `test_gmst_published_examples` | **tabla**: Meeus ej. 7.a, 12.a, 12.b | hecho; mutación de la 11.ª cifra de la tasa **no detectada** (Meeus da 10⁻⁶°) |
| AS-04 | Orientación i, u, ω, Δλ, λ₁, Ω del lanzamiento | `launch_orientation` | Tierra esférica; sin rotación en el instante | `test_launch_orientation_float_vectors` | **publicada** 4.12 (Ω discrepa ~1 s de GMST); **float** normal r × t | hecho |
| AS-05 | Kepler en el tiempo (tiempo entre anomalías, propagación, serie) | `time_between_true_anomalies`, `propagate_true_anomaly`, `true_anomaly_series` | 0 ≤ e < 1 | `test_kepler_*`, `test_true_anomaly_series_is_low_accuracy_only` | **publicada** 4.13, 4.14; **RK4** (ν tras 1 200 s, 1e-9); aditividad e ida y vuelta | hecho; no da el vector (r, v) en el tiempo |
| AS-06 | Estado en una anomalía (elipse o hipérbola) | `state_at_true_anomaly` | Dentro de las asíntotas en hipérbola | `test_state_at_true_anomaly_identities` | **publicada** 4.15, 4.27 (r discrepa por redondeo); **float** perifocal | hecho |
| AS-07 | Hipérbola desde (r, v, φ) y tiempo hiperbólico | `hyperbola_from_state`, `hyperbolic_time` | Energía > 0 | `test_hyperbola_*`, `test_hyperbolic_time_rk4_and_additivity` | **publicada** 4.26, 4.28; **RK4** (ν tras t, 1e-8); **float** energía y b = h/V∞ | hecho |
| AS-08 | Nodos de intersección | `intersection_nodes` | Planos distintos | `test_intersection_nodes_*` | **publicada** 4.24; **float** (en ambos planos, antípodas) | hecho |
| AS-09 | Tasas J2 y lunisolares | `j2_rates`, `lunisolar_rates` | Secular; n en rev/día solar (Braeunig usa 1 436 min: 4.16-ΩSun discrepa) | `test_j2_*`, `test_lunisolar_*` | **publicada** 4.16, 4.17; **float** Vallado; inclinaciones polar y crítica | hecho |
| AS-10 | Arrastre por vuelta y vida estimada | `drag_decay` | Órbita circular; ρ y H **dados** | `test_drag_decay_scaling_and_lifetime` | **publicada** 4.18 (**parcial**: ρ, H y área del test); **float** | hecho en su alcance |
| AS-11 | Elementos desde (r, v) | `elements_from_state` | No circular ni ecuatorial (`UNSUPPORTED`); no parabólica | `test_elements_from_state_*` | **publicada** 5.5 (e, i, ν0 discrepan por v1 redondeado en la fuente); **float** ida y vuelta desde elementos (3 órbitas) | hecho; **no** hay elementos → estado |
| AS-12 | Lambert por iteración en p | `lambert_p_iteration` | Directa, < 1 vuelta, Δν ≠ 0, 180° | `test_lambert_*` | **publicada** 5.3, 5.4; **RK4** (r1, v1 → r2 en 207 días, 1e-9); 2º camino: vis-viva en ambos extremos, h conservado, f ġ − ḟ g = 1 | hecho |
| AS-13 | Salida hiperbólica, aproximación con distancia de paso, sobrevuelo plano | `hyperbolic_departure`, `miss_distance_approach`, `planar_flyby` | Cónicas acopladas; sobrevuelo en el plano | `test_hyperbolic_departure_energy`, `test_miss_distance_approach_identities`, `test_planar_flyby_*` | **publicada** 5.6, 5.7, 5.8; **float** \|V∞\| conservado y giro | hecho |
| AS-14 | Tobera: Ve, garganta, salida adaptada | `exhaust_velocity`, `throat_conditions`, `nozzle_exit` | Isentrópica, gas ideal, k y M constantes | `test_exhaust_velocity_limits`, `test_throat_and_exit_isentropic_float` | **publicada** 1.5, 1.7, 1.8 (**parciales**: Tc, M, k de gráficas); **float** relaciones presión–Mach y área–Mach | hecho |
| AS-15 | Cámara de combustión | `combustion_chamber` | Cilindro + cono de semiángulo θ; L*, Lc dados | `test_combustion_chamber_volume_float` | **publicada** 1.9 (**parcial**); **float** volumen | hecho |
| AS-16 | Combustión de sólido y densidad de mezcla | `solid_burn`, `mixture_density` | r = a·Pcⁿ (mm/s, Pc en Pa); fracciones que suman 1 | `test_solid_burn_and_mixture` | **publicada** 1.10, 1.11 (**parcial**) | hecho |
| AS-17 | Atmósfera estándar 1976 | `standard_atmosphere` | 0–86 km; R* = 8 314,32 | `test_standard_atmosphere_*` | **tabla**: 7 cotas de la norma (rel. 2e-6) | hecho; corregida la R* durante el corte |
| AS-18 | Barrowman | `barrowman` | Subsónico; ojiva cónica/ojival/parabólica; 3, 4 o 6 aletas | `test_barrowman_scaling_and_nose_only` | **publicada** 3.1; homotecia exacta | hecho |
| AS-19 | Fallo cerrado, arquitectura, regresión `copy_abs` | módulos nuevos y `orbits.py`, `kepler.py` | Sin `abs()`, `eval`, Qt ni red | `test_fail_closed_*`, `test_orbital_modules_no_bare_abs_or_dangerous_imports`, `test_copy_abs_negative_paths_still_converge` | — | hecho |

### Mutación manual (corte «huecos»)

8 defectos introducidos uno a uno (factor de vis-viva, C del apagado, coeficiente lunisolar, tasa del
GMST, factor de ojiva ojival, R* de la atmósfera, factor de la inyección hiperbólica, criterio de parada
de Lambert); **7 detectados**. Superviviente: la 11.ª cifra de la tasa del GMST (360,98564736629 →
…663), por debajo de la precisión de los ejemplos de Meeus. No es una campaña exhaustiva.

## Huecos (no hechos)

| Hueco | Laguna |
|---|---|
| Elementos → vector de estado; propagación del vector (r, v) en el tiempo | L1, L2 |
| Diseño sol-síncrono, Molniya, densidad atmosférica por encima de 86 km | L4 |
| Hipérbolas en `ClassicalElements` | L12 |
| Lambert de más de una vuelta o retrógrado; sobrevuelo 3D | — |
| Traza E0 e interfaz de estado orbital, Lambert y propulsión (la E0 de maniobras cubre `burnout`, `kepler-time`, `hyperbola`, `hyperbolic-time`, `lambert`) | §15.2, §17 |

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_estado_lambert_propulsion.py
```
`62 passed`. Suite completa y CI de GitHub: **no ejecutadas**.
