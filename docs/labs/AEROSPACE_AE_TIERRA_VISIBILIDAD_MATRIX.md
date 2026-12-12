# AerospaceLab: matriz del corte «tierra–satélite» (BL-AE-6, 2026-12-07)

> **Sincronización 2026-12-11 (capa 70).** Esta matriz documenta su corte de origen y su evidencia no cambia; el estado vigente del laboratorio (Oleadas 0–6, puertas NO CERTIFICADO 14 + 51, matriz de 35 requisitos) está en `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 y en `AEROSPACE_SPEC_RECONCILIACION.md`.


> **Qué es.** Quinto corte de motor del laboratorio aeroespacial. Cubre:
>
> - L5, huella en tierra;
> - L6, elevación, acimut, alcance y ventanas de visibilidad;
> - L7, Doppler;
> - L8, eclipses con sombra cilíndrica y cónica (penumbra);
> - la cobertura de una estación y la posición aparente del Sol.
>
> **No** es una fase cerrada ni certificada: no se han ejecutado la CI de GitHub ni la suite completa.
>
> Versión propia: `GROUND_VERSION = "ae-ground/1"`.

## Archivos

| Archivo | Contenido |
|---|---|
| `src/academic_core/domain/circuits/orbital/ground.py` | `sun_position` (Meeus cap. 25), `site_position` y `geodetic_from_ecef` (elipsoide a, f), `ground_track`, `look_angles` (SEZ, ρ̇), `doppler_shift`, `visibility_windows`, `coverage`, `eclipse_state`, `eclipse_fraction` |
| `src/academic_core/domain/circuits/orbital/problems.py` | `posicion_sol`, `angulos_observacion`, `traza_en_tierra`, `cobertura`, `fraccion_eclipse`, `ventanas_visibilidad` |
| `src/academic_core/domain/execution/maneuvers.py` | Tipos E0 `sun`, `look-angles`, `ground-track`, `coverage`, `eclipse` |
| `tests/test_aero_tierra_visibilidad.py` | 25 pruebas que pasan y 1 xfail estricto |

## Matriz

| Id | Alcance | Implementación | Hipótesis / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|---|
| TV-01 | Posición aparente del Sol | `sun_position` | Meeus cap. 25, baja precisión (~0,01°); JDE; equinoccio de la fecha | `test_official_meeus_25a_*`, `test_sun_properties` | **publicada** (fuente secundaria, ver abajo): δ coincide; α discrepa en 1,5E-5° (xfail estricto). Equinoccio y solsticio de 2000 a la precisión del método. 2º camino: vector desde (λ, ε) = vector desde (α, δ) | hecho; 1/2 cifras publicadas coinciden |
| TV-02 | Estación en el elipsoide e inversa geodésica | `site_position`, `geodetic_from_ecef` | 0 ≤ f < 1; \|φ\| ≤ 90°; iteración de punto fijo hasta 1E-40, presupuesto de 100 | `test_site_position_reference_points`, `test_geodetic_roundtrip` (5 puntos: polo, antimeridiano, GEO) | **float**: ecuador = (a, 0, 0), polo = b, esfera; ida y vuelta 1e-12° y 1 µm; **oficial**: EPSG/OGP Nota Guía 7-2 (nov-2009) §2.2.1, X, Y, Z → φ, λ, h y §2.2.3 φ, λ, h → XO, YO, ZO: **coinciden** (`AEROSPACE_VALIDACION_OFICIAL_EPSG_GN7_2.md`) | **OFICIAL** |
| TV-26 | Coordenadas topocéntricas U, V, W (este, norte, normal al elipsoide) y su inversa | `ground.topocentric`, `ground.from_topocentric`, `problems.topocentricas`, `problems.desde_topocentricas`, `problems.geocentricas`/`geodesicas` (con 1/f) | Elipsoide de revolución; origen por geocéntricas o geográficas | `tests/test_aero_topocentricas.py` (base local float por gradientes, ida y vuelta, rechazos; mutación) | **oficial** EPSG GN 7-2 §2.2.2-§2.2.3: 21/23 coinciden; λO (9836, la nota trunca) y λ de la inversa de 9837 (11 decimales con datos al mm), xfail | **OFICIAL** |
| TV-03 | Huella (subpunto) | `ground_track` | ECI → ECEF por el GMST; sin precesión, nutación ni movimiento del polo | `test_ground_track_rotates_by_gmst` | **tabla**: GMST de Meeus 12.a | hecho |
| TV-04 | Ángulos de observación y ρ̇ | `look_angles` | Sin refracción; acimut desde el norte hacia el este; ρ̇ con ω×r | `test_look_angles_*`, `test_range_rate_matches_finite_difference_and_doppler` | **float**: matriz ENU escrita aparte (3 satélites, 1e-9°); cenit (90°, alcance = h); acimut 0 al norte; diferencias finitas de ρ con `propagate_state` (2 mm/s) | hecho |
| TV-05 | Doppler | `doppler_shift` | Primer orden, −f·ρ̇/c | ídem | **float** | hecho |
| TV-06 | Ventanas de visibilidad | `visibility_windows` | Dos cuerpos; barrido de paso fijo y bisección hasta 1E-6 s; un paso más corto que el barrido puede perderse; máximo 100 000 muestras | `test_visibility_windows_against_analytic_circular_orbit`, `test_visibility_invalid` | **float**: órbita circular analítica + barrido de 0,5 s (12 h, todos los cruces a 0,05 s); 2º camino: elevación = máscara en cada cruce | hecho |
| TV-07 | Cobertura y paso más largo (cénit, Tierra sin rotar) | `coverage`, `problems.cobertura(mu=…)` (`max_pass_percent`, `max_pass_time_s`) | Cuerpo esférico; 0 ≤ ε < 90° | `test_coverage_float_oracle` (5 casos, LEO a GEO), `test_paso_mas_largo` | **float** y distancia geométrica directa; 2º camino: ley de los cosenos y 2λ/n; **oficial** TU Delft AE1102 ene-2012 C2 (12.4 %), C3 (5.4 %, ε = 20°) y ene-2011 P3c (566 s): **3/3 coinciden** | **OFICIAL** |
| TV-25 | Distancia mínima de una estación a una órbita circular inclinada | `ground.minimum_range`, `problems.distancia_minima_estacion` | Cuerpo esférico, nodo libre; λ = max(0, \|φ\| − ι) | `test_distancia_minima_fuerza_bruta` (8 casos, prógradas y retrógradas), rechazos | barrido 3D de la órbita (fuerza bruta + sección áurea); 2º camino: vectores en el meridiano; **oficial** AE1102 ene-2012 C4: 777.27 km frente a 777 km, **coincide** | **OFICIAL** |
| TV-08 | Eclipse: estado y fracción | `eclipse_state`, `eclipse_fraction` | Sombra cilíndrica (sin penumbra); órbita circular; \|β\| ≤ 90° | `test_eclipse_fraction_against_numeric_scan` (5 casos, con β por encima del crítico) | **barrido numérico** de 200 000 puntos (2e-5); 2º camino: f(β = 0) = asin(R/r)/π | hecho |
| TV-11 | Sombra cónica (sol, penumbra, umbra, anular) | `conical_shadow` | Discos uniformes (sin oscurecimiento al limbo); cuerpo esférico sin atmósfera; R☉ = 695 700 km | `test_conical_shadow_regions_and_penumbra_against_strip_integration` (12 posiciones, más el caso anular) | **integración por bandas** en float del disco solar tapado (2e-4); anular contra 1 − b²/a²; 2º camino: semicuerda común desde ambos discos y separación por acos frente a atan2 | hecho |
| TV-09 | E0 | `maneuvers.py` | — | `test_aero_e0_ui_ejercicios.py` | — | hecho |
| TV-12 | Nutación IAU 1980 y oblicuidad | `astrometry.nutation`, `mean_obliquity` (`ae-astrometry/1`), `problems.nutacion` (JDE o «AAAA-MM-DD HH:MM TD»), tipo E0 `nutation` | Serie de 63 términos de Meeus tabla 22.A (> 0,0003″), transcrita de `nutate.pro` (IDL Astronomy Library); no es IAU 2000A | `test_meeus_22a_nutation_through_the_statement_entry`, `test_nutation_*`, `test_mean_obliquity_*` | **caso publicado** Meeus 22.a (fuente secundaria): Δψ y Δε coinciden a 0,0005″; cota de la fórmula corta de 4 términos (0,5″/0,1″) en 41 fechas 1950–2050; periodicidad del nodo lunar | hecho; 1 caso publicado |
| TV-13 | Precesión IAU 1976 de (α, δ) | `astrometry.precess_equatorial`, `problems.precesion`, tipo E0 `precession` | Lieske: ζ, z, θ entre dos equinoccios cualesquiera; ±5 siglos de J2000 (UNSUPPORTED fuera); sin movimiento propio, nutación ni aberración | `test_precession_*` (16 casos) | **p_A de Lieske** (5029,0966″t + 1,11113″t², otra expresión del modelo) en 4 longitudes × 3 intervalos (0,005″); matrices de rotación numpy (1e-10°); ida y vuelta (1e-9″) e invariancia del ángulo entre estrellas (1e-12 rad); 2º camino en el motor: R_z·R_y·R_z frente a A, B, C | hecho; **sin caso oficial** |
| TV-14 | Refracción atmosférica | `astrometry.refraction_from_apparent` (Bennett) y `refraction_from_true` (Sæmundsson), `problems.refraccion`, tipo E0 `refraction` | Factor (P/1010 hPa)(283 K/T); validez [−1°, 90°] (UNSUPPORTED fuera); en el cénit Bennett deja −0,00135′ (sin corregir) | `test_bennett_against_classical_mean_refraction`, `test_refraction_*` | **fórmula clásica** 58,294″ tan z − 0,0668″ tan³ z en 8 alturas ≥ 15° (0,07′); escalado P y T exacto; monotonía; Bennett/Sæmundsson < 0,1′ (h ≥ 0) y < 0,6′ en [−1°, 0°) | hecho; **sin caso oficial**; aplicada en `look_angles` desde TV-17 |
| TV-15 | Ventanas con J2 secular | `ground.propagate_j2_secular`, `visibility_windows(..., body_radius_m=, j2=)`, `problems.ventanas_visibilidad(j2=)` | Dos cuerpos + Ω̇, ω̇ y Ṁ seculares de primer orden; por defecto el estado es **osculador**: se quita el periodo corto de a (primer orden en J2) para fijar n̄ (`initial="mean"` lo toma como medio); e, i y la forma siguen osculadores; Ω̇ y ω̇ con n y p osculadores (elegido porque coincide con el J2 numérico: 0,03 % frente a 0,3 %); solo elípticas | `test_j2_secular_*`, `test_visibility_windows_with_j2_*`, `test_visibility_statement_entry_with_and_without_j2` | **float** con otra formulación (elementos, Kepler por Newton, 3-1-3; 5 cm en 2 días); **scipy DOP853** con la aceleración J2 completa: deriva del nodo a 1 día al 0,1 % y plano 5 veces más cerca que con dos cuerpos; órbita circular analítica con J2 (0,05 s en los cruces); J2 = 0 reproduce los dos cuerpos. Mutación 5/5 | hecho en el **modelo**; frente al J2 completo integrado (scipy, 4 órbitas): posición < 25 km a 6 h y a 1 día (antes ~110–1250 km/día con el estado como medio) y cruces de la máscara < 10 s en 12 h; el resto es periodo corto (~J2·a); mutación de la corrección 2/2; sin caso oficial |
| TV-16 | Ángulos de observación desde el ángulo sidéreo local; latitud en grados y minutos | `look_angles(..., local_sidereal_rad=)` (θ = θ_L − λ), `angulos_observacion(local_sidereal=)`, `statement.parse` («37 deg 12.8 min») | Fecha o ángulo sidéreo local, uno de los dos | `test_vt_aoe4134_look_angle_example_through_the_engine`, `test_look_angles_time_source_and_deg_min_parsing` | **caso de curso con solución**: Virginia Tech AOE 4134 (Lutze), «Satellite Look Angle»: Az = 238,83°, El = 26,48°; el motor da 238,8351° y 26,4781°, que coinciden (tol. 0,0055°: media unidad + redondeo a 4 decimales de x_NED en la solución). La solución imprime ρ_x = −0,8225 (errata) y calcula con −2,8225 | hecho; 2 cifras de curso coinciden |
| TV-17 | Ángulos aparentes: J2000 → verdadero de la fecha, GAST y refracción | `astrometry.mean_j2000_to_true_of_date`; `look_angles(..., apparent=True, delta_t_s=, refraction=(P, T))`; `visibility_windows(..., apparent=, delta_t_s=, refraction=)`; `angulos_observacion(delta_t=, pressure=, temperature=)` | r en ecuador/equinoccio medios J2000; precesión IAU 1976 + nutación IAU 1980; GAST = GMST + Δψ·cos ε; ΔT lo da el enunciado; refracción de Sæmundsson solo con elevación ≥ −1° (si no, sin refractar); sin movimiento del polo ni aberración | `test_true_of_date_against_meeus_23_1_first_order` (15 casos), `test_apparent_look_angles_compose_and_refraction`, `test_look_angles_statement_entry_apparent_and_refraction` | **otra formulación**: precesión en (α, δ) + nutación de primer orden de Meeus ec. 23.1 (0,002″); composición con el ángulo sidéreo local (1E-25 rad); refracción = Sæmundsson exacto | hecho; sin caso oficial (Meeus 12.a aparente no confirmado en fuente accesible) |
| TV-18 | Vista de la huella en la interfaz | `ui/aerospace.py`: panel «Huella en tierra», `GroundTrackView`, `OrbitPanel.solve_ground_track` | Órbita circular con la altitud del panel; dos cuerpos, GMST (sin precesión ni J2 en la vista); proyección equirectangular con cortes en ±180° | `test_ui_ground_track_against_analytic_circular_track` | **float analítico**: lat = asin(sin i sin u), lon = atan2(cos i sin u, cos u) − θ (1E-6°, 37 puntos); latitud máxima = i; ecuatorial → lat 0; entrada inválida → error | hecho |
| TV-19 | Eclipse máximo con datos de enunciado: órbita por altitud, radio o periodo; periodo «23h56m4s» | `problems.fraccion_eclipse(altitude= \| r= \| period=, beta="0 deg")`, `statement.parse` (h m s) | Igual que TV-08 (sombra cilíndrica, 2D con β = 0) | `test_tudelft_ae2104_eclipse_official` (7 casos), `test_time_hms_and_eclipse_orbit_inputs` | **solución oficial**: TU Delft AE2104 slides 10, pregunta 1 (a–d) y pregunta 4 (a–c): T = 6052,4 s; T_ecl = 35,1 min; a_GEO = 42164,14 km; T_ecl GEO = 69,4 min; T_ecl = 34,93 y 35,13 min (R = 6356,753 y 6378,137 km). El motor da 6052,41 s; 35,133; 42164,140; 69,414; 34,926 y 35,133 min; **7/7 coinciden** (tol. media unidad de la última cifra impresa). Mutación (+0,4 % en la duración) detectada . **Q4d** (diferencia 0,20 min) la resuelve ahora el motor con `comparar_eclipse` (0,2072; `test_aero_validacion_oficial_tudelft_ae2104_eclipse.py`, 9/9) | hecho (oficial, 9/9) |
| TV-20 | Propagación numérica con el campo J2 completo en el motor y ventanas con `j2_model="numeric"` | `orbital/j2_numeric.py` (`ae-j2-numeric/1`): `j2_numeric_ephemeris`, `propagate_j2_numeric`; `visibility_windows(..., j2_model=)`; `problems.propagar_estado_j2(model=)`, `ventanas_visibilidad(j2_model=)` | Cowell con −μr/r³ + aceleración J2; RK4 de paso fijo (20 s por defecto); marco inercial con z en el eje (sin precesión del eje); sin otros armónicos, arrastre ni terceros cuerpos; máximo 50 000 pasos | `test_j2_numeric_against_scipy_full_j2` (4 órbitas, e 0,0005–0,1, i 28,5°–98°), `test_j2_numeric_equatorial_circular_exact_solution`, `test_j2_numeric_with_zero_j2_matches_kepler`, `test_visibility_windows_numeric_j2_against_scipy`, `test_j2_numeric_fail_closed_and_entry`, `test_visibility_numeric_j2_unverified_ephemeris_fails_closed` | **scipy DOP853** (rtol 1E-13) con el mismo campo: < 1 m a 1 día en las 4 órbitas; **solución exacta** circular ecuatorial (ω² = μ/r³·(1 + 3/2·J2·(R/r)²)): < 0,5 m a 12 h; J2 = 0 frente a Kepler universal: < 5 cm; cruces de la máscara frente a scipy + brentq: < 0,05 s (el secular: < 10 s). Comprobaciones internas: Richardson (h y h/2) ≤ 1 m, energía del campo J2 y h_z conservados (1E-9). Medido: estimación de Richardson 15,6 / 0,59 / 0,025 m con pasos de 40 / 20 / 10 s frente a errores reales de 9,2 / 0,39 / 0,019 m. Mutación 5/5 | hecho; quita el residuo de periodo corto de TV-15 **para el modelo J2 puro**; sin caso oficial |
| TV-21 | Lugar aparente de una estrella: movimiento propio, precesión, nutación y aberración anual | `astrometry.apparent_place`, `annual_aberration` (Meeus ec. 23.3); `problems.lugar_aparente`; `statement.parse` admite «2h44m11.986s» y «49 deg 13 min 42.48 s»; fechas «2028-11-13.19 TD» | Movimiento propio lineal; precesión IAU 1976; nutación IAU 1980 por rotación; aberración 23.3 con el Sol de Meeus cap. 25; sin paralaje anual, velocidad radial, deflexión ni aberración diurna | `test_meeus_23a_apparent_place_through_the_statement_entry`, `test_aberration_at_ecliptic_pole_is_a_circle_of_radius_kappa` (4 fechas), `test_apparent_place_parsing_and_validation` | **solución publicada**: Meeus 1998, ej. 23.a (datos del ej. 21.b), transcrita en `t/star.t` de Astro-satpass 0.135: α = 2h46m14,390s, δ = +49°21′07,45″; el motor da 2h46m14,3903s y +49°21′07,448″: **coincide** (tol. 0,0005 s y 0,005″). Segundos caminos internos: aberración vectorial u + V/c − (u·V/c)u con la velocidad terrestre (0,0015″) y nutación de primer orden 23.1 (0,0002″). Oráculo clásico: en el polo de la eclíptica el desplazamiento es κ(1 ± e). Mutación 4/4 | hecho en ese caso; fuente secundaria (el libro no se consultó directamente); el lugar medio intermedio de 21.b no está en la fuente transcrita y no se comprueba |
| TV-22 | Cobertura frente a un ejemplo publicado | `problems.cobertura` (TV-07) | Igual que TV-07 | `test_coverage_published_example_us10951305` | **ejemplo publicado**: patente US 10,951,305 B2 (texto en Google Patents), ec. 1, R_e = 6370 km, ε_min = 40°, h = 500 km: λ «around 4.74 degrees»; el motor da 4,7414°: **coincide** (tol. 0,005°). El área «around 872,700 km²» queda **parcial**: el motor da la fracción de esfera (casquete 872 451 km² en un cálculo aparte; la patente parece usar π(R·λ)² = 872 949 km²) | hecho en λ; no es un examen ni un libro de texto |
| TV-10 | Fallo cerrado y arquitectura | `ground.py` | Sin `abs()`, Qt ni red | `test_statement_entries_and_fail_closed`, `test_orbital_modules_no_bare_abs_or_dangerous_imports` | — | hecho |

### Caso publicado (regla 11)

**Fuente.** Meeus, *Astronomical Algorithms*, 2.ª ed., ejemplo 25.a (24.a en la 1.ª ed.): el Sol el
1992-10-13.0 TD (JDE 2448908,5).

**Procedencia de las cifras.** El libro no se ha consultado. Las cifras se toman tal como las transcribe
la documentación del paquete R `oce` (CRAN, `sunDeclinationRightAscension`): «Example 24.a in Meeus
(1991)». El paquete las comprueba con tolerancias de 4E-5 y 3E-5.

**Tolerancia.** La de este repositorio: una unidad del último dígito impreso.

| Caso | Oficial | Motor | Tolerancia | Estado |
|---|---|---|---|---|
| δ | −7,78507° | −7,7850698° | 0,00001 | coincide |
| α | −161,61919° | −161,6191748° | 0,00001 | discrepa (xfail estricto) |

**Diagnóstico de α, no demostrado.** pymeeus imprime para la misma fecha α = 13h 13m 31,4s
(= 198,38083° = −161,61917°), con la que el motor coincide. Pero esa cifra no se atribuye a Meeus, y sin
el libro no se puede decidir cuál es la impresa.

### Mutación manual

Se introdujeron 9 defectos, uno a uno, y los **9 se detectaron**:

- coeficiente de la nutación en λ;
- coeficiente de C;
- z de la estación sin (1 − e²);
- eje sur permutado;
- ρ̇ sin ω×r;
- λ de cobertura sin ε;
- sombra sin la condición de lado nocturno;
- bisección invertida;
- signo de la rotación ECI → ECEF.

No es una campaña exhaustiva.

## Huecos

| Hueco | Laguna |
|---|---|
| Caso oficial de visibilidad (ventanas): buscado (2026-12-07), **no localizado** con respuesta impresa (revisados: diapositivas TU Delft AE2104 tema 10, sin preguntas de visibilidad; tutorial «SatellitePass» de la Univ. de Kiel, que solo da acimut y elevación leídos de gráficas con un modelo de rotación de 24 h y sin todos los datos del nodo, así que no sirve como caso); cobertura: ejemplo publicado en una patente (TV-22, λ coincide; área parcial); eclipse: TU Delft AE2104 (TV-19, 7/7, Q4d parcial); el ejemplo de la misma serie «Permanent sunlight (3)» (diapositivas 32–33: heliosíncrona amanecer-anochecer sin eclipse para δ_sol = ±23,5° y 0°, respuesta 101,5–115,4°) queda **excluido**: el enunciado no da J2 ni la duración del año y la respuesta se lee de una gráfica; con μ y R_e del curso, J2 = 1,08263E-3 y año de 365,25 d, un cálculo float aparte da 101,44–115,36° (0,06° del extremo inferior); no hay entrada del motor para ese intervalo; los ángulos de observación tienen el caso VT AOE 4134 (TV-16) | regla 11 |
| Precesión, nutación y refracción integradas en `look_angles` y en las ventanas (TV-17); falta el movimiento del polo, la aberración y la huella con GAST; oscurecimiento al limbo y atmósfera en la sombra; caso oficial de refracción (la precesión entra en el caso Meeus 23.a de TV-21) | — |
| Teoría de Brouwer completa (periodo corto en e, i, Ω, ω); la propagación numérica con J2 ya está en el motor (TV-20), sin otros armónicos ni arrastre; vista de la huella con J2 o elípticas (la vista circular está hecha, TV-18; J2 secular con a medio, TV-15) | L5, §17 |

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-07)

```
python -m pytest -p no:cacheprovider tests/test_aero_tierra_visibilidad.py
```

Resultado: `25 passed, 1 xfailed`. Tests relacionados: ver `CHANGELOG.md`. Suite completa y CI de GitHub:
**no ejecutadas**.
