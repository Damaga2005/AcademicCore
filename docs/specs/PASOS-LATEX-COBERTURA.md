# SPDX-License-Identifier: MIT
# Pasos en LaTeX: inventario y cobertura (catálogo canónico)

Fecha de creación: 2026-11-18 (Fase 2, tanda 1). Diseño: `docs/superpowers/specs/2026-11-17-academiccore-latex-perf-polish-design.md`.

Este fichero es la fuente de verdad del alcance de la Fase 2. Un ítem sin clasificar o sin test es un gap, no un éxito.

## 1. Modelo común

El modelo común es `academic_core.domain.circuits.mathlab.trace.Step`, que ya comparten MathLab y Física. En la tanda 1 gana el campo `latex: str = ""`: la fórmula del paso escrita por el productor, en LaTeX para KaTeX.

- `latex` vacío significa **«no migrado»**. La vista usa entonces el respaldo de texto (`latex_de_respaldo`, que envuelve el texto en `\text{}`, sin tipografía matemática) y el paso cuenta como gap.
- El resto de modelos se convierte al común con adaptadores de `domain/circuits/pasos_comunes.py`. Los adaptadores no inventan LaTeX: dejan `latex=""` salvo que el modelo de origen ya lo traiga.

**Restricción de arquitectura:** `tests/test_mathlab_arch.py::test_el_motor_e01_se_amplia_pero_no_se_reescribe` prohíbe editar `domain/circuits/symbolic/`. Por eso los productores de `symbolic.steps.Step` no pueden emitir el modelo común directamente. Para ellos el adaptador es **permanente**, y su LaTeX solo puede añadirse fuera de `symbolic/`, en el adaptador o en el llamador. Esto limita la decisión «unificar en un modelo»: la unificación es completa en la vista y en la serialización, pero no en el origen de esos pasos.

## 2. Inventario de modelos de paso

Conteos por `grep` del 2026-11-18. Son aproximados (cuentan llamadas sintácticas, no pasos emitidos en ejecución) y se precisarán al migrar cada lab.

| # | Modelo | Definición | Productores (aprox.) | Vista(s) actual(es) | Adaptador al común | Estado LaTeX |
|:-:|:---|:---|:---|:---|:---|:---|
| 1 | `Step`/`Trace` | `mathlab/trace.py` | 95 llamadas `.add(`/atajos en 28 ficheros de `mathlab/` | `ui/math_lab.py` (`PasosPanel`, `paso_html`) | — (es el común) | 0 migrados |
| 2 | `Step`/`Trace` (física) | `mathlab/trace.py` | 266 llamadas en 37 ficheros de `physics/` | `ui/physics_lab.py` (`VisorTrazaFisica`, `paso_html` propio) | — (es el común) | 0 migrados |
| 3 | `symbolic.steps.Step`/`StepLog` | `symbolic/steps.py` (no editable) | 71 `add` en `symbolic/`; también lo usan `mathlab/{calculators,trig,impropia,derive_mv,multiple}.py`, `circuits/pasos.py`, `execution/{symbolic,uncertainty}.py` | a través de MathLab y otros | `desde_symbolic` | 0 migrados; adaptador permanente |
| 4 | `Paso` (circuitos) | `circuits/circuits/pasos.py` | 20 construcciones `Paso(` en 7 ficheros | `TransformPage` (`ui/schematic.py`), `ui/circuits.py`, exportación `ui/exporta_pasos.py` | `desde_paso_circuito` | 0 migrados |
| 5 | `PasoE` (tutor) | `circuits/tutor/explicable.py` | 4 construcciones en 2 ficheros | `ui/circuits_tutor.py` | `desde_paso_tutor` | 0 migrados |
| 6 | `LocusStep` | `circuits/control/locus.py` | 12 construcciones | `ui/control.py` (`panel_pasos`, texto mono) | `desde_locus` | 0 migrados |
| 7 | Listas de `str` (`pasos=`) | varios | 25 en `circuits/`, 10 en `mathlab/`, 2 en `exercises/`, 1 en `control/`, 1 en `tutor/` | p. ej. `ui/ci9_lab.py` (texto plano) | `desde_textos` | 0 migrados |
| 8 | `AnalysisStep` | `electronics/procedures/` | 28 en 2 ficheros | por localizar | — | **Propuesto excluir**: describe un procedimiento (qué ecuación aplicar), no un paso calculado con antes/después. Pendiente de confirmar por el usuario |
| 9 | `ExecutionTrace`, `DigitalTrace`, `SweepTrace` | `execution/model.py`, `digital/trace.py`, `lab/model.py` | — | `ui/virtual_lab.py` y otros | — | **Propuesto excluir**: son trazas de ejecución o simulación, no desarrollos paso a paso. Pendiente de confirmar |

## 3. Vistas y exportaciones

| Vista | Fichero | Tecnología actual | LaTeX |
|:---|:---|:---|:---|
| Pasos MathLab | `ui/math_lab.py:PasosPanel` | `QTextBrowser`/HTML | Pendiente (tanda MathLab) |
| Pasos Física | `ui/physics_lab.py:VisorTrazaFisica` | HTML | Pendiente |
| Transformaciones de circuito | `ui/schematic.py:TransformPage` | lienzo Qt | Pendiente |
| Exportación SVG/PDF/GIF/MP4 | `ui/exporta_pasos.py` | lienzo Qt, sin navegador | Pendiente: necesita rasterizar KaTeX fuera de pantalla o un camino propio |
| Lugar de las raíces | `ui/control.py:panel_pasos` | `QTextEdit` mono | Pendiente |
| Tutor | `ui/circuits_tutor.py` | por revisar | Pendiente |
| CI-9 y listas de texto | `ui/ci9_lab.py` | texto plano | Pendiente |
| Vista común | `ui/latex_view.py` | QWebEngine + KaTeX offline, con respaldo a texto | Tanda 1 |

## 4. Recuentos (actualizar en cada tanda)

| Concepto | Valor |
|:---|:---|
| Modelos en alcance | 7 (filas 1-7) |
| Modelos excluidos (propuestos, pendientes de confirmar) | 2 (filas 8-9) |
| Productores con `latex=` explícito | 0 |
| Productores en respaldo de texto | todos (≈ 490 puntos sintácticos, aproximado) |
| Vistas con LaTeX | 0 de 7 (la vista común existe desde la tanda 1, pero no hay ninguna conectada) |
| Empaquetado `.exe` con QWebEngine | no verificado (lo prueba el usuario en Windows) |
