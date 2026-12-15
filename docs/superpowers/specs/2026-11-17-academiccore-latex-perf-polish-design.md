# SPDX-License-Identifier: MIT
# Diseño: pasos LaTeX, mensaje de borrado, medición de arranque y pulido visual

Fecha: 2026-11-17. Estado: aprobado por el usuario; Fases 0 y 1 se implementan en esta tanda.

## Contexto y decisiones del usuario

Auditoría de solo lectura previa (evidencia en el informe de la sesión):

- `Step` no tiene campo LaTeX (`domain/circuits/mathlab/trace.py:115-160`); los pasos son strings.
- `mvexpr.latex()` existe (`mathlab/mvexpr.py:1889`) pero no se usa en ningún sitio; `paso_html` sólo escapa texto (`ui/math_lab.py:188-207`). No hay motor matemático en dependencias (sólo PySide6).
- Borrar un proyecto no vacío mostraba un mensaje de validación genérico: `IntegrityError` hereda de `ValueError` (`infrastructure/repositories.py:16`) y caía en la rama genérica de `ValueError` de `errors.py` (hoy corregido; ver Fase 1).
- Arranque medido: ~15,9 s a primera ventana, ~18-24 s CPU, ~266 MB; doble `apply_saved_theme`; sonda HTTP `Stirling.detect()` con timeout 10 s; ~14 paneles eager; las calculadoras están diferidas (`_PaginaDiferida`), por lo que no explican el coste.
- Presentación: tokens sólo de color; tamaños/radios en QSS literales; chevron del rail usa paleta Qt; splash con hex fijos; lista de recursos como texto plano.
- Regla 11: existe catálogo y 39 ficheros `*_motor`, pero el propio catálogo registra unsupported, discrepancias, un fallo preexistente y sin CI remoto. No se afirma corrección general.

Decisiones confirmadas en Q&A:

1. **LaTeX**: fórmulas compuestas en pantalla (tipografiadas), no código fuente.
2. **Renderizador**: QWebEngine + KaTeX embebido offline.
3. **Origen LaTeX**: modificar el dominio para que los pasos emitan LaTeX (esquema `Step`).
4. **Presentación**: pulido conservador (tokens, chevron/splash, lista estructurada), sin rediseño de layout.
5. **Optimización**: **sólo medir** (instrumentación con `perf_counter`), sin cambiar comportamiento.
6. **Verificación**: targeted + perf + regla 11, con resultados exactos.

## Fases y criterios de aceptación

### Fase 0 — Instrumentación de arranque (esta tanda)

- Módulo `src/academic_core/startup_profile.py` con flag `ACORE_STARTUP_PROFILE`; cuando está desactivado, `mark()` es no-op y no hay salida.
- Checkpoints: `app.main`,Settings, QApplication, SingleInstance, splash, `AcademicApp` (incluido el check de migraciones), tema #1 y #2, `AcademicMainWindow`, `ensure_demo`, `_refresh_tree`, `_refresh_detail`, `_init_shell`, sonda `Stirling.detect()`, primera ventana.
- Salida por `stderr` con tiempos relativos y deltas, sin datos sensibles.
- Tests unitarios del activado/desactivado. Documentación del comando en `docs/testing/TEST-SUITE.md` y entrada en `CHANGELOG.md`.
- Criterio: con el flag OFF, ningún cambio observable; con el flag ON, desglose reproducible. **Sin umbrales ni optimización.**

### Fase 1 — Mensaje de borrado (esta tanda)

- Rama explícita para `IntegrityError` en `to_ui_error` antes de la rama `ValueError`, con código `AC-ACD-003` (ya registrado) y mensaje claro; sin filtrar `str(exc)` (contiene nombre/counts).
- Test de regresión en `tests/test_f15_app.py`; documentación del significado del código en `docs/specs/ERROR-CODES.md`.
- Criterio: el diálogo deja de aconsejar corregir un campo y explica que el elemento tiene contenido dependiente. No se expone borrado en cascada en la UI (decisión separada).

### Fase 2 — Pasos LaTeX (pendiente)

- Dominio: `Step` gana campo `latex: str` con valor por defecto derivado por un convertidor local a partir de la notación existente; los productores pueden pasar `latex=` explícito para alta fidelidad. Serialización versionada de forma compatible.
- UI: assets KaTeX vendeados offline y `ui/latex_view.py` con `QWebEngineView` renderizando `$…$` sin red; `PasosPanel` usa esta vista con conmutador texto/LaTeX. El resultado usa `mx.latex()` cuando haya expresión disponible.
- Cobertura honesta: los 125 productores seguirán emitiendo strings; el convertidor por defecto cubre todos con fidelidad parcial. Se reportará qué operaciones quedan en fallback. **No se afirmará que las 125 están perfectamente tipografiadas.**

#### Fase 2 — Gaps detectados en la revisión del 2026-11-18 (sólo lectura, sin ejecutar código)

Revisión del diseño contra el código; ninguno de estos puntos está resuelto todavía.

1. **Prosa y fórmula mezcladas en `before`/`after`.** Ejemplos: `mathlab/bases.py:83` (`f"dígito {DIGITOS[r]}, sigue {cociente}"`), `bases.py:206` (`f"2^{32 - prefijo} direcciones"`). Un convertidor heurístico no separa ambas de forma fiable. Requisito: el convertidor por defecto envuelve en `\text{}` todo lo que no reconozca como expresión, y la alta fidelidad exige `latex=` explícito del productor, priorizando los que tienen `Expr` de `mvexpr` disponible (usar `mx.latex()`, `mvexpr.py:1889`).
2. **Inventario por productor.** Catálogo que clasifique cada productor como `latex-explicito` / `convertido` / `fallback-texto`, con un test que falle si aparece un productor sin clasificar (regla 3 y 7 de `AGENTS.md`). Recuentos separados en el informe.
3. **Vistas de pasos fuera del alcance actual.** `ui/physics_lab.py:140` (`paso_html` propio, sólo escapa texto) y `ui/exporta_pasos.py` (SVG/PDF/GIF/MP4 dibujados con el lienzo Qt, no QWebEngine). Decidir si entran en la Fase 2; si no, documentarlas explícitamente como pendientes.
4. **Empaquetado Windows.** `packaging/windows/academicore.spec` no contempla QWebEngine: incluir `QtWebEngineProcess`, recursos/locales de WebEngine y los assets KaTeX (JS, CSS, fuentes), y verificar el `.exe` y el instalador, no sólo el entorno de desarrollo.
5. **Licencias y SBOM.** Añadir KaTeX (MIT) y sus fuentes a `THIRD_PARTY_NOTICES.md` y `sbom.json`.
6. **Fallback sin QWebEngine.** Si el módulo no está disponible o el proceso falla (headless, CI, sandbox de Chromium, sin GPU), `PasosPanel` debe degradar a la vista de texto actual con aviso, no romperse. Tests de ese camino.
7. **Casos límite del render.** Tests con LaTeX inválido (KaTeX con `throwOnError: false`: se muestra el error, no se oculta), caracteres especiales (`%`, `#`, `_`, `&`, `{`, `}`, `\`), cadenas cerca de `MAX_TEXT` y pasos vacíos. Escapado correcto al inyectar en el HTML (sin inyección de script).
8. **Serialización.** `Step.from_pairs` ignora claves desconocidas (`trace.py:180`) y `from_text` sólo exige versión mayor igual, así que subir `TRACE_VERSION` a `1.2` es compatible. Añadir tests de ida y vuelta 1.1→1.2 y de lectura de trazas 1.2 por el lector 1.1.
9. **Coste de arranque y memoria.** Medir con `ACORE_STARTUP_PROFILE` antes y después; cargar QWebEngine de forma diferida (al abrir el primer panel de pasos) y reportar el delta de tiempo y RSS sin relajar umbrales.

#### Fase 2 — Decisiones del usuario (2026-11-18)

Respuestas a las preguntas de continuación; sustituyen a lo que contradigan más arriba:

- **Alcance:** LaTeX en **todos los labs que muestran pasos y en las exportaciones** (SVG/PDF/GIF/MP4), no sólo en `PasosPanel` de MathLab.
- **Fidelidad:** `latex=` **explícito en todos los productores**. El convertidor automático queda sólo como red de seguridad para pasos aún no migrados, contado como gap.
- **Empaquetado:** se actualiza `academicore.spec` y la guía; el usuario genera y prueba el `.exe` en Windows. Hasta recibir su resultado, el empaquetado queda **no verificado**.
- **Ritmo:** tandas pequeñas, con informe y visto bueno entre tandas.
- **Modelo:** **unificar** los modelos de paso en un único `Step` común con `latex`, en lugar de añadir el campo a cada uno. Riesgo asumido: toca dominio y serialización de varios labs; cada migración debe mantener verdes los tests existentes y la validación de regla 11 del lab afectado, y conservar la lectura de trazas antiguas.
- **Orden:** tanda 1 = infraestructura (modelo común, vista KaTeX offline, fallback, serialización); después **MathLab → Física → resto** (simbólico, lugar de las raíces, transformaciones/exportación, tutor, electrónica, listas de texto).

#### Fase 2 — Estado de los 9 gaps tras la tanda 1 (2026-11-18)

| Gap | Estado |
|:---|:---|
| 1. Prosa y fórmula mezcladas | Pendiente: lo resuelve el `latex=` explícito por productor (tandas MathLab, Física…). El respaldo es texto plano, no un convertidor. |
| 2. Inventario por productor | Hecho a nivel de modelo (`docs/specs/PASOS-LATEX-COBERTURA.md`). Falta el test que falle ante un productor sin clasificar: llega con la primera tanda de migración. |
| 3. PhysicsLab y exportación | En alcance por decisión del usuario; pendientes. La exportación necesita un camino sin navegador o rasterizar KaTeX. |
| 4. Empaquetado Windows | `academicore.spec` actualizado; **no verificado** (lo prueba el usuario o el job `release` de CI). |
| 5. Licencias y SBOM | Hecho. |
| 6. Respaldo sin QWebEngine | Hecho y probado (6 caminos de caída a texto). |
| 7. Casos límite del render | Hecho: inválido, `% # _ & { }`, `trust:false`, HTML en el texto, documento grande. |
| 8. Serialización | Hecho: 1.2, ida y vuelta, y compatibilidad 1.1↔1.2 contra el lector 1.1 congelado. |
| 9. Coste de arranque y memoria | Medido (ver `docs/testing/TEST-SUITE.md`): sin efecto concluyente en el arranque; la primera vista LaTeX suma ~190 MB al proceso más los procesos Chromium. |

#### Fase 2 — Inventario inicial de modelos de paso (grep, 2026-11-18; aproximado, a confirmar en la tanda 1)

No hay un único modelo de paso: hay al menos seis, y el «125 productores» de arriba sólo describía MathLab.

| Modelo | Fichero | Productores (aprox.) | Vista(s) |
|:---|:---|:---|:---|
| `Step`/`Trace` | `mathlab/trace.py` | ~96 llamadas `add()` en `mathlab/` | `ui/math_lab.py` (`PasosPanel`) |
| `Step`/`Trace` (física) | usa `mathlab/trace.py` | ~266 llamadas `add()` en `physics/` (42 ficheros) | `ui/physics_lab.py` |
| `Step`/`StepLog` | `symbolic/steps.py` | por inventariar | por inventariar |
| `LocusStep` | `control/locus.py` | por inventariar | `ui/control.py` (`panel_pasos`, texto mono) |
| `Paso` | `circuits/pasos.py` | por inventariar | `TransformPage` (`ui/schematic.py`), exportación `ui/exporta_pasos.py` |
| `PasoE` | `tutor/explicable.py` | por inventariar | `ui/circuits_tutor.py` |
| `AnalysisStep` | `electronics/procedures/` | por inventariar | por inventariar |
| `pasos` como `str` sueltos | p. ej. CI-9 | ~54 `pasos=` fuera de MathLab | `ui/ci9_lab.py` (texto plano) |

Implicación: el alcance elegido supone del orden de **cientos de puntos de emisión** y varias vistas con tecnologías distintas (QTextEdit, lienzo Qt, exportadores). No se afirmará cobertura total hasta que el inventario de la tanda 1 esté cerrado y cada punto tenga clasificación y test.

### Fase 3 — Presentación conservadora (pendiente)

- Tokens de spacing/tipografía en `theme.py`; chevron del rail y splash usando tokens; lista de recursos con `Panel`/`Metric`. Sin cambios de layout ni nuevos iconos.

### Fase 4 — Verificación (pendiente hasta terminar Fases 2-3)

- Tests targeted de los módulos tocados; test perf de arranque sin relajar umbrales; comando documentado de validación regla 11.
- Reporte con comandos y resultados exactos, separando local/CI, pass/fail/xfail/unsupported. No se ejecutará la suite completa ni CI remoto en esta tanda.

## Matriz de trazabilidad

| Ítem | Implementación | Supuestos / dominio | Tests | Evidencia independiente | Estado |
|:---|:---|:---|:---|:---|:---|
| Medición arranque | `startup_profile.py` + checkpoints | Flag env; sin behaviour change | `test_startup_profile.py` (3 tests) | `perf_counter`, medición real documentada en TEST-SUITE §2; ventana visible a 41,98 s en una ejecución | Fase 0: implementada y medida |
| Mensaje borrado | `errors.py:to_ui_error` | `IntegrityError` del repositorio = guard de contenido dependiente; `sqlite3.Error` = almacenamiento | `test_f15_app.py` (9 tests F15-014), `test_f15_error_dialog_ui.py` (1 test) | Traza `ui/circuits.py:660` → `infrastructure/circuits.py:95` → `errors.py`; diálogo real verificado con pytest-qt | Fase 1: implementada y verificada |
| Pasos LaTeX | `trace.py`, `latex_expr.py`, `latex_pasos_symbolic.py`, `physics/latex_fisica.py`, `latex_view.py`, KaTeX offline | Offline, sin eval, sin red | `test_pasos_latex_modelo.py` (20), `test_latex_view.py` (21), `test_mathlab_latex_expr.py` (45), `test_mathlab_latex_pasos_derivada.py` (5), `test_mathlab_latex_pasos_integral.py` (10), `test_mathlab_latex_pasos_limite.py` (7), `test_mathlab_latex_panel.py` (4), `test_fisica_latex_pasos_mecanica.py` (6), `test_fisica_latex_pasos_electricidad.py` (4), `test_fisica_latex_pasos_magnetismo.py` (4), `test_fisica_latex_pasos_em_general.py` (4), `test_fisica_latex_visor.py` (4) | lector 1.1 congelado; KaTeX real en Chromium y en node; oráculo sympy (`parse_latex`) con equivalencia numérica e igualdades derivadas; mutaciones 9/9, 7/7, 7/7, 5/5 23/23 (Física-A), 18/18 (Física-B1), 21/21 (Física-B2) y 22/22 (Física-B3) | Tandas 1, MathLab-A, MathLab-B, Física-A y Física-B (B1-B3) hechas: `derivar`, `gradiente`, `integrar`, `primitiva`, `impropia` y `limite` con LaTeX (64 puntos de emisión de ≈ 1936 llamadas a la traza de MathLab, recuento corregido); Física: mecánica y electromagnetismo (138 de 268 llamadas desde D1, que añade los pasos de RL y bimetálico); vistas de pasos de MathLab y Física conectadas (2 de 7). Resto de MathLab, de Física y demás, pendiente. Regla 11 sin ejercicios oficiales de derivadas. Ver `docs/specs/PASOS-LATEX-COBERTURA.md` |
| Presentación | `theme.py`, `shell.py`, `startup.py`, `main_window.py` | Tokens conservadores | suite UX existente | auditoría de gaps en `docs/ux/` | Pendiente |
| Regla 11 | sin cambios de motor | — | `*_motor` | `CIRCUITS_VALIDACION_OFICIAL.md` | Pendiente de ejecutar |

## Riesgos y límites

- QWebEngine aumenta memoria/RSS: se medirá y reportará; no se afirmará que la Fase 2 no empeora el arranque.
- Assets KaTeX añaden volumen al repo; licencia MIT, sin CDN.
- Fidelidad LaTeX no uniforme en los 125 productores; se documentarán fallbacks.
- La auditoría inicial no ejecutó tests ni CI; los resultados se reportarán sólo cuando se ejecuten.
- Los gaps preexistentes de regla 11 (unsupported, discrepancias, fallo conocido) no se ocultan ni se reescriben para pasar.
