# SPDX-License-Identifier: MIT
# Pasos en LaTeX: inventario y cobertura (catálogo canónico)

Fecha de creación: 2026-11-18 (Fase 2, tanda 1). Última actualización: 2026-11-18 (tanda MathLab-A). Diseño: `docs/superpowers/specs/2026-11-17-academiccore-latex-perf-polish-design.md`.

Este fichero es la fuente de verdad del alcance de la Fase 2. Un ítem sin clasificar o sin test es un gap, no un éxito.

## 1. Modelo común

El modelo común es `academic_core.domain.circuits.mathlab.trace.Step`, que ya comparten MathLab y Física. En la tanda 1 gana el campo `latex: str = ""`: la fórmula del paso escrita por el productor, en LaTeX para KaTeX.

- `latex` vacío significa **«no migrado»**. La vista muestra entonces el «antes/después» en texto plano (sin convertidor automático) y el paso cuenta como gap (`LatexStepsView.sin_latex`).
- El resto de modelos se convierte al común con adaptadores de `domain/circuits/pasos_comunes.py`. Los adaptadores no inventan LaTeX: dejan `latex=""` salvo que el modelo de origen ya lo traiga.

**Restricción de arquitectura:** `tests/test_mathlab_arch.py::test_el_motor_e01_se_amplia_pero_no_se_reescribe` prohíbe editar `domain/circuits/symbolic/`. Por eso los productores de `symbolic.steps.Step` no pueden emitir el modelo común directamente. Para ellos el adaptador es **permanente**, y su LaTeX solo puede añadirse fuera de `symbolic/`, en el adaptador o en el llamador. Esto limita la decisión «unificar en un modelo»: la unificación es completa en la vista y en la serialización, pero no en el origen de esos pasos.

## 2. Inventario de modelos de paso

Conteos por `grep` del 2026-11-18. Son aproximados (cuentan llamadas sintácticas, no pasos emitidos en ejecución) y se precisarán al migrar cada lab.

| # | Modelo | Definición | Productores (aprox.) | Vista(s) actual(es) | Adaptador al común | Estado LaTeX |
|:-:|:---|:---|:---|:---|:---|:---|
| 1 | `Step`/`Trace` | `mathlab/trace.py` | 95 llamadas `.add(`/atajos en 28 ficheros de `mathlab/` | `ui/math_lab.py` (`PasosPanel` → `LatexStepsView` desde MathLab-A) | — (es el común) | **6 puntos migrados** (tanda MathLab-A): `derive_mv._translate`, `derivada.constante`, `derivada.reglas_propias`, `derivada.producto_cadena`, `gradiente.por_variable` y `calculators._presentable`. Es decir, las operaciones `derivar` y `gradiente`. El resto, pendiente (§5) |
| 2 | `Step`/`Trace` (física) | `mathlab/trace.py` | 266 llamadas en 37 ficheros de `physics/` | `ui/physics_lab.py` (`VisorTrazaFisica`, `paso_html` propio) | — (es el común) | 0 migrados |
| 3 | `symbolic.steps.Step`/`StepLog` | `symbolic/steps.py` (no editable) | 71 `add` en `symbolic/`; también lo usan `mathlab/{calculators,trig,impropia,derive_mv,multiple}.py`, `circuits/pasos.py`, `execution/{symbolic,uncertainty}.py` | a través de MathLab y otros | `desde_symbolic` (con LaTeX de `mathlab/latex_e01.py`) | `latex_e01` traduce las formas de texto de E0.1. **Verificado** para los pasos de derivación y de simplificación (corpus de 38 funciones más 3 gradientes). Los de integración y ecuaciones **no están verificados**. Las copias de pasos E0.1 en `calculators.py` (integrales) y en `trig`, `impropia` y `multiple` siguen sin `latex=` |
| 4 | `Paso` (circuitos) | `circuits/circuits/pasos.py` | 20 construcciones `Paso(` en 7 ficheros | `TransformPage` (`ui/schematic.py`), `ui/circuits.py`, exportación `ui/exporta_pasos.py` | `desde_paso_circuito` | 0 migrados |
| 5 | `PasoE` (tutor) | `circuits/tutor/explicable.py` | 4 construcciones en 2 ficheros | `ui/circuits_tutor.py` | `desde_paso_tutor` | 0 migrados |
| 6 | `LocusStep` | `circuits/control/locus.py` | 12 construcciones | `ui/control.py` (`panel_pasos`, texto mono) | `desde_locus` | 0 migrados |
| 7 | Listas de `str` (`pasos=`) | varios | 25 en `circuits/`, 10 en `mathlab/`, 2 en `exercises/`, 1 en `control/`, 1 en `tutor/` | p. ej. `ui/ci9_lab.py` (texto plano) | `desde_textos` | 0 migrados |
| 8 | `AnalysisStep` (**dos clases** con el mismo nombre) | `electronics/procedures/__init__.py` y `circuits/structural/planning.py` | 28 en 2 ficheros | ninguna en `ui/` (comprobado con grep, 2026-11-18) | — | **Excluido** (confirmado por el usuario el 2026-11-18). Las dos describen un procedimiento o plan: una descripción y un **identificador** de ecuación o ley (`equation`, `law`, `equation_reference`), sin antes/después calculado que tipografiar. Si algún día una vista muestra la ecuación referenciada, será una mejora de presentación aparte, no un productor de pasos |
| 9 | `ExecutionTrace`, `DigitalTrace`, `SweepTrace` | `execution/model.py`, `digital/trace.py`, `lab/model.py` | — | `ui/virtual_lab.py` y otros | — | **Excluido** (confirmado por el usuario el 2026-11-18): son registros de ejecución o simulación (valores por instante, señal o punto de barrido), que se muestran como tablas o gráficas, no desarrollos paso a paso |

## 3. Vistas y exportaciones

| Vista | Fichero | Tecnología actual | LaTeX |
|:---|:---|:---|:---|
| Pasos MathLab | `ui/math_lab.py:PasosPanel` | `LatexStepsView` perezosa (desde MathLab-A) | **Conectada**. Casilla «Fórmulas» para pasar a texto. En modo texto se resalta el trozo afectado y se muestra la fuente LaTeX. La vista web se crea con el primer paso, no al abrir el panel |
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
| Modelos excluidos (confirmados, con motivo) | 2 (filas 8-9) |
| Productores con `latex=` explícito | 6 puntos de MathLab (`derivar`, `gradiente`) más el adaptador de E0.1 |
| Productores en respaldo de texto | el resto (≈ 485 puntos sintácticos, aproximado) |
| Vistas con LaTeX | 1 de 7 (pasos de MathLab) |
| Empaquetado `.exe` con QWebEngine | no verificado (lo prueba el usuario en Windows) |

## 5. Tanda MathLab-A (2026-11-18): qué incluye y qué no

**Generador** `mathlab/latex_expr.py` (y `mvexpr.latex` delega en él). Usa la notación castellana de `mvexpr.pretty`, `\frac` y paréntesis solo donde hacen falta. Sustituye al antiguo estilo `"latex"` de `mvexpr._print`, que no tenía llamadores y generaba LaTeX que KaTeX rechaza (`\arcsen`, `\lfloor(x)` sin cerrar).

**Pasos de E0.1** `mathlab/latex_e01.py`: convierte el texto de E0.1 nodo a nodo, sin plegar, así que `2 x^{2 - 1}` se ve tal como lo escribió la regla. Las plantillas de regla (`u'·v + u·v'`, …) están en una tabla escrita a mano. Lo que no reconoce se queda sin LaTeX, no se adivina.

Evidencia (los tests y sus límites están en la cabecera de cada fichero):

| Evidencia | Test | Resultado local 2026-11-18 |
|:---|:---|:---|
| 37 casos fijos de notación, más los nodos de cálculo | `tests/test_mathlab_latex_expr.py` | pasan |
| Oráculo independiente: 400 árboles aleatorios → LaTeX → `sympy.parsing.latex` (antlr) → mismo valor que `mvexpr.evaluate` | ídem | 0 discrepancias; 396 de 400 comparados; los 4 restantes, sin valor en `mvexpr` (p. ej. división entre 0) |
| KaTeX real (node con el `katex.min.js` de la app) acepta todo lo generado, y rechaza 3 controles inválidos | ídem | pasan |
| `derivar` (38 funciones) y `gradiente` (3): 380 pasos. Los 263 de fórmula llevan LaTeX y los 117 de prosa no. Todas las reglas están clasificadas | `tests/test_mathlab_latex_pasos_derivada.py` | pasan |
| Oráculo: las igualdades de los pasos (`d/dx(f) = g`, `antes = después`) son ciertas al derivar con sympy | ídem | 0 falsas: 210 comprobadas y 26 no comprobables (plantillas con u', v' y las funciones W y erf, que sympy no lee) |
| Mutaciones: 7/7 en el generador y 5/5 en los pasos de derivada | manual (comandos en el informe de la tanda) | detectadas |
| Panel: texto con trozo resaltado sin QtWebEngine; perezosa; Chromium real (1 fórmula, 0 errores) y casilla «Fórmulas» | `tests/test_mathlab_latex_panel.py` | pasan |

**Defecto del propio test encontrado y corregido:** la primera versión de los oráculos convertía los errores de evaluación de sympy en «sin puntos comunes». Como `parse_latex` lee `\pi` como un símbolo libre, 37 de 400 árboles (todos los que tenían π) se saltaban en silencio. Ahora π se sustituye por la constante, y un símbolo desconocido o un error al evaluar hacen **fallar** el test (regla 6). La mutación `\pi → \gamma` sobrevivía antes y ahora se detecta.

**Gaps de esta tanda (no se dan por cerrados):**

- **Regla 11:** en el repositorio no hay ejercicios de derivadas con solución oficial trazable (fuente, edición, número). No se han inventado. Esta tanda no cambia las respuestas del motor, solo añade su LaTeX, pero la validación contra soluciones oficiales queda **pendiente** de fuentes reales.
- Productores de MathLab sin `latex=`: integrales (incluidas las copias de E0.1 en `calculators.py`), límites, simplificar y transformar, álgebra lineal, series, Taylor, EDO, estadística y el resto de calculadoras: ≈ 89 de 95 puntos.
- Pasos de prosa (objetivo, verificación, convenciones): **no llevan fórmula por diseño**. Se cuentan aparte y no como gap.
- El oráculo no lee W, erf, Si, Ci, Ei, Fresnel, la delta ni las plantillas con u', v'. Para esos solo hay casos fijos y KaTeX, sin comprobación semántica independiente.
- El modo texto del panel muestra la fuente LaTeX junto al antes/después; no hay conversión a texto legible.
- `antlr4-python3-runtime==4.11.1` se añade a `requirements-test-oracles.txt` (lo instala la CI). Sin él, las pruebas de oráculo se saltan con `importorskip`, igual que el resto de oráculos de MathLab. **CI remoto no ejecutado.**

