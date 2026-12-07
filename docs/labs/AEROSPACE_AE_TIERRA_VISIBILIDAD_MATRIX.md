# AerospaceLab: matriz del corte «tierra–satélite» (BL-AE-6, 2026-12-07)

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
| TV-02 | Estación en el elipsoide e inversa geodésica | `site_position`, `geodetic_from_ecef` | 0 ≤ f < 1; \|φ\| ≤ 90°; iteración de punto fijo hasta 1E-40, presupuesto de 100 | `test_site_position_reference_points`, `test_geodetic_roundtrip` (5 puntos: polo, antimeridiano, GEO) | **float**: ecuador = (a, 0, 0), polo = b, esfera; ida y vuelta 1e-12° y 1 µm | hecho |
| TV-03 | Huella (subpunto) | `ground_track` | ECI → ECEF por el GMST; sin precesión, nutación ni movimiento del polo | `test_ground_track_rotates_by_gmst` | **tabla**: GMST de Meeus 12.a | hecho |
| TV-04 | Ángulos de observación y ρ̇ | `look_angles` | Sin refracción; acimut desde el norte hacia el este; ρ̇ con ω×r | `test_look_angles_*`, `test_range_rate_matches_finite_difference_and_doppler` | **float**: matriz ENU escrita aparte (3 satélites, 1e-9°); cenit (90°, alcance = h); acimut 0 al norte; diferencias finitas de ρ con `propagate_state` (2 mm/s) | hecho |
| TV-05 | Doppler | `doppler_shift` | Primer orden, −f·ρ̇/c | ídem | **float** | hecho |
| TV-06 | Ventanas de visibilidad | `visibility_windows` | Dos cuerpos; barrido de paso fijo y bisección hasta 1E-6 s; un paso más corto que el barrido puede perderse; máximo 100 000 muestras | `test_visibility_windows_against_analytic_circular_orbit`, `test_visibility_invalid` | **float**: órbita circular analítica + barrido de 0,5 s (12 h, todos los cruces a 0,05 s); 2º camino: elevación = máscara en cada cruce | hecho |
| TV-07 | Cobertura | `coverage` | Cuerpo esférico; 0 ≤ ε < 90° | `test_coverage_float_oracle` (5 casos, LEO a GEO) | **float** y distancia geométrica directa; 2º camino: ley de los cosenos | hecho |
| TV-08 | Eclipse: estado y fracción | `eclipse_state`, `eclipse_fraction` | Sombra cilíndrica (sin penumbra); órbita circular; \|β\| ≤ 90° | `test_eclipse_fraction_against_numeric_scan` (5 casos, con β por encima del crítico) | **barrido numérico** de 200 000 puntos (2e-5); 2º camino: f(β = 0) = asin(R/r)/π | hecho |
| TV-11 | Sombra cónica (sol, penumbra, umbra, anular) | `conical_shadow` | Discos uniformes (sin oscurecimiento al limbo); cuerpo esférico sin atmósfera; R☉ = 695 700 km | `test_conical_shadow_regions_and_penumbra_against_strip_integration` (12 posiciones, más el caso anular) | **integración por bandas** en float del disco solar tapado (2e-4); anular contra 1 − b²/a²; 2º camino: semicuerda común desde ambos discos y separación por acos frente a atan2 | hecho |
| TV-09 | E0 | `maneuvers.py` | — | `test_aero_e0_ui_ejercicios.py` | — | hecho |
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
| Caso oficial de ángulos de observación, visibilidad, cobertura o eclipse | regla 11 |
| Precesión, nutación y movimiento del polo en ECI → ECEF; refracción; oscurecimiento al limbo y atmósfera en la sombra | — |
| Ventanas con J2 o con propagación numérica; vista de la huella en la interfaz | L5, §17 |

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-07)

```
python -m pytest -p no:cacheprovider tests/test_aero_tierra_visibilidad.py
```

Resultado: `25 passed, 1 xfailed`. Tests relacionados: ver `CHANGELOG.md`. Suite completa y CI de GitHub:
**no ejecutadas**.
