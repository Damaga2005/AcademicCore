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
| Pasos LaTeX | `trace.py`, convertidor, `latex_view.py`, KaTeX offline | Offline, sin eval, sin red | tests de Step/serialización y UI | `mvexpr.latex()` y catálogo 125 operaciones | Pendiente |
| Presentación | `theme.py`, `shell.py`, `startup.py`, `main_window.py` | Tokens conservadores | suite UX existente | auditoría de gaps en `docs/ux/` | Pendiente |
| Regla 11 | sin cambios de motor | — | `*_motor` | `CIRCUITS_VALIDACION_OFICIAL.md` | Pendiente de ejecutar |

## Riesgos y límites

- QWebEngine aumenta memoria/RSS: se medirá y reportará; no se afirmará que la Fase 2 no empeora el arranque.
- Assets KaTeX añaden volumen al repo; licencia MIT, sin CDN.
- Fidelidad LaTeX no uniforme en los 125 productores; se documentarán fallbacks.
- La auditoría inicial no ejecutó tests ni CI; los resultados se reportarán sólo cuando se ejecuten.
- Los gaps preexistentes de regla 11 (unsupported, discrepancias, fallo conocido) no se ocultan ni se reescriben para pasar.
