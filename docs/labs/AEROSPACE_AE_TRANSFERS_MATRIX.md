# AerospaceLab — matriz del corte «transferencias» (2026-12-06)

> **Sincronización 2026-12-11 (capa 70).** Esta matriz documenta su corte de origen y su evidencia no cambia; el estado vigente del laboratorio (Oleadas 0–6, puertas NO CERTIFICADO 14 + 51, matriz de 35 requisitos) está en `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 y en `AEROSPACE_SPEC_RECONCILIACION.md`.


> **Qué es.** Primer corte de motor del laboratorio aeroespacial: transferencias de Hohmann y vuelo
> interplanetario de primer orden. Cierra **en parte** la laguna L3 de `AEROSPACE_LAB.md` §2.8
> (Hohmann sí; bielíptica, cambio de plano y Δv combinado no) y añade contenido interplanetario que
> la lista L1..L30 no nombraba. **No** es una fase cerrada ni certificada: la CI de GitHub no se ha
> ejecutado y no hay traza E0, interfaz ni ejercicios para este contenido.
>
> **Por qué no tiene número de fase AE-n.** `AEROSPACE_LAB.md` remite a §3–§24 (fases AE-R, AE-0…AE-9,
> decisiones D1–D18), pero el fichero del repositorio solo contiene §0–§2 desde que se añadió
> (433 líneas en toda su historia). No se inventa una numeración: este corte se identifica como
> «AE transfers» (`TRANSFERS_VERSION = "ae-transfers/1"`) hasta que la especificación completa esté en
> el repositorio.
>
> **Dónde vive el código.** En el paquete existente `domain/circuits/orbital/`, no en el
> `domain/aerospace/` que propone el spec: esa migración es la fase AE-R, cuyo detalle (§20) no está en
> el repositorio. Los módulos nuevos solo importan `math`, `control.errors` y el propio `orbital`, como
> el resto del paquete, así que moverlos después es mecánico.

## Archivos

| Archivo | Contenido |
|---|---|
| `src/academic_core/domain/circuits/orbital/statement.py` | Datos de enunciado «valor unidad» → SI. Conjunto cerrado de unidades; la UA no tiene valor por defecto |
| `src/academic_core/domain/circuits/orbital/transfers.py` | Hohmann alrededor de un cuerpo; `Check`, `compare`, `require_verified`; `acos`/`asin` por `atan2` |
| `src/academic_core/domain/circuits/orbital/interplanetary.py` | Hohmann interplanetaria (cónicas acopladas), periodo sinódico, fechas de salida/llegada, ida y vuelta, asistencia gravitatoria |
| `src/academic_core/domain/circuits/orbital/problems.py` | Entradas públicas de enunciado (`hohmann_alrededor`, `hohmann_interplanetario`, `periodo_sinodico`, `fechas_hohmann`, `ida_y_vuelta`, `asistencia_gravitatoria`) que fallan cerradas |
| `src/academic_core/domain/circuits/orbital/__init__.py` | Reexporta lo nuevo (solo se añade; `ENGINE_VERSION = "f16-orbital/1"` no cambia) |
| `tests/test_aero_transfers.py` | 49 pruebas de dominio |
| `tests/test_aero_validacion_oficial_tudelft.py` | Validación oficial (regla 11): 60 apartados en alcance |
| `docs/labs/AEROSPACE_VALIDACION_OFICIAL.md` | Catálogo de la validación oficial |

## Matriz

Leyenda de la columna «Evidencia independiente»:
- **oficial**: cifra de una solución publicada, resuelta por el motor;
- **RK4**: integración numérica en float de las ecuaciones de dos cuerpos, sin las fórmulas cerradas
  (comparte el modelo de dos cuerpos, no las fórmulas);
- **2º camino**: comprobación interna con otra fórmula. Algunas son solo de **coherencia** (mismo modelo,
  misma relación reordenada) y así se marcan.

| Id | Alcance | Implementación | Hipótesis / dominio | Pruebas | Evidencia independiente | Resultado 2026-12-06 | Estado |
|---|---|---|---|---|---|---|---|
| AT-01 | Datos de enunciado con unidad (m, km, AU con UA dada, km³/s², m/s, km/s, rad, deg, s, day) | `statement.parse*` | Conjunto cerrado; AU exige `au`; rechaza unidad cruzada, desconocida, no finita, signo inválido | `test_statement_*` (6 + 2 + 8 parametrizadas + rechazos) | — (conversión) | pasa | hecho |
| AT-02 | Hohmann entre órbitas circulares coplanarias de un cuerpo: a, e, v_c, v_T, Δv1, Δv2, Δv total, T_H; subida y bajada | `transfers.hohmann_transfer`, `problems.hohmann_alrededor` | Dos cuerpos, circulares coplanarias, impulsivas; r1 ≠ r2; entradas Decimal finitas > 0 | `test_hohmann_*` (normal LEO→GEO, simetría subida/bajada, metamórfica de escala, 6 inválidos, entrada por altitud o radio) | **RK4** (llega a r2 a 180° con v_T(r2), rel. 1e-7); 2º camino: v en ápsides por h/r, energía −μ/2a; T_H = medio periodo (coherencia) | pasa | hecho; caso de órbita terrestre añadido después con Braeunig 4.19 (corte «maniobras», AM-03) |
| AT-03 | Hohmann interplanetaria: V∞ en salida y llegada, v circular de aparcamiento, v en el pericentro de la hipérbola, Δv por planeta y total | `interplanetary.interplanetary_hohmann`, `problems.hohmann_interplanetario` | Planetas en órbitas circulares coplanarias; cónicas acopladas; maniobra impulsiva en el pericentro; aparcamiento circular | `test_interplanetary_*`, `test_hyperbol*` | **oficial** Q1 (12 cifras), Q2 (12 cifras); 2º camino: V0 por elementos de la hipérbola (e = 1 + r0·V∞²/μ); V∞ = Δv heliocéntrico (coherencia) | 24/24 coinciden | hecho en su alcance |
| AT-04 | Periodo orbital circular y periodo sinódico | `interplanetary.synodic_period`, `synodic_period_s`, `problems.periodo_sinodico` | Órbitas circulares; T1 ≠ T2 | `test_synodic_*` (simetría, iguales rechazados, órbitas cercanas) | **oficial** Q3 (8 cifras); 2º camino: \|n1 − n2\|·T_syn = 2π | 8/8 coinciden | hecho en su alcance |
| AT-05 | Época de salida y de llegada de una Hohmann desde posiciones en t0 | `interplanetary.hohmann_phasing`, `problems.fechas_hohmann` | Circulares coplanarias, mismo sentido; se devuelve la solución directa de la fórmula (puede ser negativa); otras ventanas t1 + k·T_syn | `test_phasing_*` (+2π en θ2 ⇒ +T_syn; destino interior; unidad de ángulo inválida) | **oficial** Q4 (4 cifras); parcial Ej40: 2 coinciden y 4 discrepan (`xfail` estricto, diagnóstico en el catálogo); 2º camino: propagar y comprobar θ_nave(t2) ≡ θ2(t2) | 4/4 en alcance; parciales 2 + 4 xfail | hecho en su alcance; **sin calendario** (Q4 «about October 28, 2009» no soportado) |
| AT-06 | Ida y vuelta con dos Hohmann: estancia t_stay(N), N mínimo con estancia ≥ 0, tiempo total | `interplanetary.round_trip`, `RoundTrip.stay_s`, `problems.ida_y_vuelta` | Circulares coplanarias; N entero (vueltas extra de la Tierra); destino interior o exterior | `test_round_trip_*` (4 destinos, N vecino negativo, N no entero, órbitas iguales) | **oficial** Q6, Q7 (10 cifras); 2º camino: ángulo Tierra = ángulo nave + 2πN (**coherencia**: es la ecuación de definición) y N vecino con estancia negativa | 10/10 coinciden | hecho en su alcance |
| AT-07 | Asistencia gravitatoria simétrica: a, e, θ_lim, ΔΨ, V_planeta, V antes y después, ΔE | `interplanetary.gravity_assist`, `problems.asistencia_gravitatoria` | Hipérbola simétrica respecto de V_planeta; planeta en órbita circular; coplanario; sin maniobra; pericentro ≥ radio del planeta (si se da) | `test_gravity_assist_*` (límites, monotonía del giro) | **oficial** Q8 (6 cifras) y ejemplo de Marte (8 cifras); **RK4** del giro (integra la hipérbola, abs 1e-3 rad); 2º camino: ΔΨ = 2·asin(1/e), V por construcción vectorial, ΔE = 2·V_p·V∞·sin(ΔΨ/2) | 14/14 coinciden | hecho en su alcance |
| AT-08 | Verificación por segundo camino en el resultado y fallo cerrado | `Check`, `compare`, `require_verified`, `verified` | Tolerancia relativa interna 1e-30 (50 dígitos) | `test_fail_closed_*`, `test_require_verified_and_empty_checks`, `test_every_problem_verified_by_second_path` | — | pasa | hecho |
| AT-09 | Arquitectura y determinismo | módulos nuevos | Sin Qt, red, ficheros ni `eval` | `test_new_modules_no_dangerous_or_ui_imports`, `test_determinism_same_inputs_same_outputs`; `tests/test_architecture.py` y `tests/test_f16_orbital.py` sin cambios | — | pasa | hecho |

### Evidencia de que las pruebas detectan errores (mutación manual)

Se introdujeron 8 defectos, uno cada vez, y se ejecutaron los dos ficheros de pruebas; los 8 hicieron
fallar al menos una prueba. Los defectos: T_H con 2π en vez de π; la hipérbola sin el factor 2 en 2μ/r0;
el signo de V antes en la asistencia; N+1 → N en la estancia; quitar π en la fórmula de la época de
salida; `day` = 86 164 s; año de 365 d; el signo de e en la asistencia. No es una campaña de mutación
exhaustiva.

## Huecos de este corte (no hechos)

| Hueco | Laguna del spec | Nota |
|---|---|---|
| Transferencia bielíptica | L3 | **hecho en el corte «maniobras»** (`AEROSPACE_AE_MANIOBRAS_MATRIX.md`, AM-09), sin caso publicado |
| Cambio de plano simple y maniobra combinada (ley de cosenos) | L3 | **hecho en el corte «maniobras»** (AM-04 a AM-07), validado con Braeunig 4.21–4.23 |
| Ecuación del cohete (Tsiolkovsky) y presupuesto de Δv de lanzamiento | L10 | ecuación del cohete **hecha en el corte «maniobras»** (AM-12 a AM-14); el presupuesto de lanzamiento con pérdidas sigue sin implementar |
| Transferencias rápidas (tipo I) y C3 | — | el mazo de TU Delft las trata; sin implementar |
| Esfera de influencia | — | **hecho en el corte «maniobras»** (AM-11) |
| Fechas de calendario (época → fecha) | — | Q4 c/d «fecha» no soportados |
| Órbitas no circulares o no coplanarias de los planetas | — | fuera del modelo de primer orden |
| Traza paso a paso (E0) de las transferencias | §15.2 | sin implementar |
| Interfaz «Aeroespacial» para transferencias | §17 | sin implementar |
| Ejercicios, generador y corrector | §13–§15 | sin implementar |
| Caso oficial de Hohmann alrededor de la Tierra | regla 11 | **añadido** con Braeunig 4.19 (6 cifras coinciden, 2 discrepan por sumas de redondeos; `AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`) |
| Precisión de `decimal_sqrt`, trigonometría y `abs()` | — | defecto encontrado en este corte: `abs()` y el menos unario de Python redondean con el contexto global (28 dígitos), no con el del motor; los módulos nuevos usan `ctx.abs`/`ctx.minus` (y desde el corte «maniobras» también `acos`/`asin`). revisado (2026-12-07) por escaneo de la forma `-ctx.…(…)`: corregidos 18 usos en `satcom`, ninguno en `orbital`; guardia `tests/test_aero_precision_menos_unario.py` (textual, no cubre `-variable` en general) |

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_transfers.py
```
`49 passed`.

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_tudelft.py -rxX
```
`66 passed, 4 xfailed`.

La suite completa (`-m "not external"`) se lanzó al cerrar el corte, pero se detuvo por límite de
tiempo del entorno hacia el 36 % de la recolección, sin fallos ni errores hasta ese punto.
**No hay resultado de la suite completa**: el 64 % restante no se ha ejecutado tras este corte.
Se ejecutaron aparte, y pasan, `test_f16_orbital`, `test_f8p5_satcom`, `test_architecture`,
`test_product_aerospace`, `test_circuits_ci_r_sin_referencias`, `test_mathlab_docs_contra_motor` y
`test_mathlab_validacion_oficial`. **CI de GitHub: no ejecutada.**

## Anexo 2026-12-10 (extensiones ORACULO fuera del inventario)

| Capacidad | Motor | Evidencia |
|---|---|---|
| SGP4 near-Earth y deep-space (TLE) | `orbital/sgp4.py` | vs python-sgp4 (<5e-6 km/30d near; <2.5e-3 km/30d deep) |
| Fuerzas combinables + RK4 general | `orbital/advanced_orbit.py` (PerturbedAcceleration) | tests/test_aero_avanzado_orbita.py |
| CW/LVDT, rendezvous, Pc con STM, OD, Walker | id. | tests/test_aero_avanzado2_orbita.py |
| MoC planar/axisimétrico + streamlines | `orbital/moc_nozzle.py` | tests/test_aero_moc_sol.py, test_aero_moc_axi.py, test_aero_moc_stream.py |
