# SPDX-License-Identifier: MIT
# Pasos en LaTeX: inventario y cobertura (catálogo canónico)

Fecha de creación: 2026-11-18 (Fase 2, tanda 1). Última actualización: 2026-11-18 (tanda D1: defectos del motor y datos obligatorios). Diseño: `docs/superpowers/specs/2026-11-17-academiccore-latex-perf-polish-design.md`.

> **Nota 2026-12-22 (Física).** El paso a paso que se ve en pantalla se arma además con datos, fórmulas, sustituciones y resultados en LaTeX (`physics/guia.py`, `physics/sustituciones.py`; `docs/labs/PHYSICS_LAB.md` §9.409–§9.418). Los recuentos de abajo son los de sus fechas y no se han vuelto a medir.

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
| 1 | `Step`/`Trace` | `mathlab/trace.py` | **1936 llamadas a la traza en 76 ficheros** de `mathlab/` (recuento corregido en MathLab-B: el «95 en 28 ficheros» de la tanda 1 era un error del grep) más 35 `PasoResolucion` en `procedimiento_limites.py`. Incluye pasos de prosa | `ui/math_lab.py` (`PasosPanel` → `LatexStepsView` desde MathLab-A) | — (es el común) | **64 puntos con `latex=`**: 6 en MathLab-A (`derivar`, `gradiente`) y 58 en MathLab-B (`integrar`, `primitiva`, `impropia`, `limite`; §6). El resto de operaciones, pendiente |
| 2 | `Step`/`Trace` (física) | `mathlab/trace.py` | 268 llamadas en 37 ficheros de `physics/` (266 hasta Física-B3; D1 añade los pasos de RL y bimetálico). En ejecución (Física-A): las 198 operaciones del catálogo, con su muestra canónica, emiten **194 pasos, todos de tipo «método»** (uno por operación; 4 no emiten ninguno) | `ui/physics_lab.py` (`VisorTrazaFisica` → `LatexStepsView` desde Física-A) | — (es el común) | **138 de 268 llamadas con `latex=`**: mecánica de la partícula (§7) y electromagnetismo completo: electrostática, capacidad y corriente continua (§8), magnetismo e inducción (§9), electromagnetismo canónico, motor general y medios (§10) y los pasos nuevos de RL y bimetálico (§11). El resto, pendiente |
| 3 | `symbolic.steps.Step`/`StepLog` | `symbolic/steps.py` (no editable) | 71 `add` en `symbolic/`; también lo usan `mathlab/{calculators,trig,impropia,derive_mv,multiple}.py`, `circuits/pasos.py`, `execution/{symbolic,uncertainty}.py` | a través de MathLab y otros | `desde_symbolic` (con LaTeX de `mathlab/latex_pasos_symbolic.py`) | `latex_pasos_symbolic` traduce las formas de texto de E0.1. **Verificado** para los pasos de derivación y de simplificación (corpus de 38 funciones más 3 gradientes). Los de integración y ecuaciones **no están verificados**. Las copias de pasos E0.1 en `calculators.py` (integrales) y en `trig`, `impropia` y `multiple` siguen sin `latex=` |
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
| Pasos Física | `ui/physics_lab.py:VisorTrazaFisica` | `LatexStepsView` perezosa con `con_datos` (desde Física-A) | **Conectada**. Casilla «Fórmulas». Junto a la fórmula siguen los datos y resultados en texto. `paso_html` se conserva como función pública |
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
| Productores con `latex=` explícito | 64 puntos de MathLab (`derivar`, `gradiente`, `integrar`, `primitiva`, `impropia`, `limite`) más el adaptador de E0.1; 138 de Física (mecánica y electromagnetismo) |
| Productores en respaldo de texto | el resto: ≈ 1870 llamadas de MathLab (muchas de prosa, sin clasificar todavía), 130 de Física y los demás modelos |
| Vistas con LaTeX | 2 de 7 (pasos de MathLab y de Física) |
| Empaquetado `.exe` con QWebEngine | no verificado (lo prueba el usuario en Windows) |

## 5. Tanda MathLab-A (2026-11-18): qué incluye y qué no

**Generador** `mathlab/latex_expr.py` (y `mvexpr.latex` delega en él). Usa la notación castellana de `mvexpr.pretty`, `\frac` y paréntesis solo donde hacen falta. Sustituye al antiguo estilo `"latex"` de `mvexpr._print`, que no tenía llamadores y generaba LaTeX que KaTeX rechaza (`\arcsen`, `\lfloor(x)` sin cerrar).

**Pasos de E0.1** `mathlab/latex_pasos_symbolic.py`: convierte el texto de E0.1 nodo a nodo, sin plegar, así que `2 x^{2 - 1}` se ve tal como lo escribió la regla. Las plantillas de regla (`u'·v + u·v'`, …) están en una tabla escrita a mano. Lo que no reconoce se queda sin LaTeX, no se adivina.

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

## 6. Tanda MathLab-B (2026-11-18): integrales y límites

**Operaciones:** `integrar` (indefinidas, definidas, paramétricas, a trozos y con valor absoluto), `primitiva` (fracciones simples, cambio de variable), `impropia` y `limite`.

**Productores con `latex=` (58 puntos):** `calculators.py` (7: método de integración, las dos copias de pasos E0.1, comprobación derivando, Barrow paramétrico y cuadratura), `impropia.py` (2), `integracion.py` (4: comprobada, partes, cambio, especial), `multiple.py` (4: primitiva, Barrow ×2, trozos), `primitivas.py` (15: división, factorización, descomposición y primitiva de las fracciones simples), `limites_termino_principal.py` (2) y `procedimiento_limites.py` (24). `latex_pasos_symbolic` lee además los textos de integración de E0.1: `∫… dx`, linealidad, cambio de variable, partes y Barrow `F(b) − F(a)`.

**Clasificación por regla** (cerrada en los tests: una regla nueva sin clasificar falla):

- *Fórmula* (con LaTeX): las de arriba.
- *Prosa* (sin LaTeX por diseño): sellos de verificación, cuadraturas, nombres de método, objetivos, «sin exacta», el sistema de coeficientes, la clasificación de la indeterminación y, en límites, los pasos de **plantilla** (abajo).
- *Pendiente* (fórmula sin LaTeX, gap declarado): `fracciones.factorizacion_extension` y `fracciones.descomposicion_extension` (coeficientes en una extensión algebraica), `taylor.desarrollos`, `limite.principal` (formato interno del término principal) y las reescrituras del núcleo de límites que el corpus no ejercita: `limite.potencias`, `por_ln`, `signo_fijo`, `junta_ln`, `reescritura`, `puiseux`, `caso`, `logaritmo`, `dominio`, `moivre`, `stirling`, `stirling_resto` y `lgamma`.

**Hallazgo previo, no corregido (fuera del alcance de la Fase 2):** varios pasos pedagógicos de límites son **plantillas genéricas** y no el cálculo del motor:
- `conjugado.*` escribe «(√A − B)(√A + B) = A − B²», «[expr] · (Conjugado / Conjugado)» y «Límite tras cancelar el factor común»;
- `taylor.simplificacion` pone siempre «o(x³)»;
- `acotada.*` usa una cota «M» genérica.

El valor es correcto (lo da el motor exacto y el método solo se muestra si coincide), pero esos pasos no enseñan el desarrollo real. Se han dejado como prosa, **sin LaTeX**, para no darles apariencia de cálculo. Corregirlos es trabajo del contenido de MathLab, no de esta fase.

**Otro defecto previo visto de paso:** `primitivas.py`, el «por qué» de `fracciones.primitiva` en `_fracciones_extension_externa`, contiene una palabra en coreano («그대로»). No se ha tocado.

Evidencia (local, 2026-11-18):

| Evidencia | Test | Resultado |
|:---|:---|:---|
| Integrales: 33 indefinidas, 12 definidas, 7 impropias y 7 primitivas por método. Todas las reglas clasificadas; las de fórmula con LaTeX y las de prosa sin él | `tests/test_mathlab_latex_pasos_integral.py` (10) | pasan |
| Oráculo de integrales: `∫f = F` derivando `F` con sympy; definidas con la cuadratura de sympy; `[F]_a^b` calculado por sympy; límites de Barrow impropio con la primitiva del paso anterior | ídem | 0 falsas; 183 pares comprobados y 32 no comprobables (dos integrales a la vez, `F(…)`, asignaciones, funciones especiales) |
| Plantillas de E0.1 (`u'·v + u·v'`, …, `u·v − ∫v du`), escritas a mano en el test | ídem | pasan |
| Límites: 28 casos, con lados (`0⁺`, `0⁻`), ±∞, factorización, grados, infinitésimos, número e, L'Hôpital, Taylor y respaldo | `tests/test_mathlab_latex_pasos_limite.py` (7) | pasan |
| Oráculo de límites: cada `\lim` recalculado por sympy; `A ∼ B` con `lim A/B = 1`; `→ 0/0` con los límites de numerador y denominador | ídem | 0 falsos; 53 comprobados y 2 no comprobables |
| El lado del límite: bilateral sin superíndice y lateral con el suyo (también llamando a un método sin el orquestador) | ídem | pasan |
| Mutaciones (solo LaTeX): 9/9 en integrales y 10/10 en límites | manual | detectadas |

**Defectos de los propios oráculos corregidos al construirlos:** sympy lee `F(1)` como función sin definir y `[F]_a^b` mal; un trozo `k·∫f du` no tiene valor; la variable ligada de `\lim` no se puede sustituir antes de calcularlo; la normalización ponía `\cdot` tras `\lim_{…}`. En todos los casos el test falló de forma visible (ninguno se saltó en silencio) y se corrigió el oráculo, no el motor.


## 7. Tanda Física-A (2026-11-18): mecánica de la partícula

**Forma de un paso de Física.** Cada operación emite un solo paso «método»: la ley (en `label`), los datos (`before`) y los resultados (`after`). Su LaTeX es una ecuación por línea (`gathered`): **símbolo = fórmula = fórmula con los números ≈ resultado unidad**. La forma simbólica y la sustituida salen de **una sola plantilla** (`physics/latex_fisica.py`, función `ec`), así que no pueden contradecirse. Los números van a 4 cifras significativas; si el resultado o un dato sustituido está redondeado, se escribe `\approx` y no `=`. Las ramas sin fórmula (p. ej. «la escalera desliza», «región prohibida») se escriben como conclusión con `\Longrightarrow` y `\text{…}`.

**Alcance (38 llamadas `traza.add`, 31 operaciones):** `cinematica.py` (6), `dinamica.py` (8), `momento_cinetico.py` (3), `energia.py` (9), `oscilaciones.py` (3), `cinematica_elemental.py` (6) y 3 de `clasica_motor.py` (cinemática 3D, rampa con rozamiento, pozo polinómico).
- *Corrección (Física-B1):* esta sección decía «`energia.py` (8 de 9)» y dejaba fuera `energia.inductor.corrent`; esa regla está en `induccio_magnetica.py`, no en `energia.py`. `energia.py` quedó migrado entero (9) y el total de 38 era correcto.
- **Fuera de esta tanda:** de `clasica_motor.py`, `colision.teorema_koenig`, `solido_rigido.rodadura_rampa` y `termodinamica.ciclo_carnot`.
- **Pendiente:** las otras 228 llamadas de `physics/` (electromagnetismo, ondas, óptica, termodinámica, sólido rígido, colisiones, sistemas de partículas, física moderna…).

**Defectos previos del motor vistos de paso (fuera del alcance de la Fase 2). Los tres, corregidos en la tanda D1 (§11):**
- `cruce_rio_relativo` con `v_barca ≤ v_río` lanza `TypeError`: el `after` formatea `t2_min` (que es `None`) con `:.3g`. El LaTeX de esa rama se prueba llamando a `_latex_rio` directamente.
- `calculadora_moviment_circular_mcu_mcua` (radio ≤ 0) y `calculadora_dinamica_newton_general` (masa ≤ 0) hacen `return error(...)` en vez de `raise`: devuelven la excepción como si fuera el resultado.
- `calculadora_energia_pozo_potencial_general` clasifica la «estabilidad» y calcula ω con `U''(x)` en el punto pedido, aunque ese punto no sea de equilibrio. El LaTeX escribe exactamente lo que hace el motor («U''(x) > 0 ⟹ estable»), sin corregirlo.

Evidencia (local, 2026-11-18):

| Evidencia | Test | Resultado |
|:---|:---|:---|
| Inventario cerrado: las 38 reglas se leen del código fuente (AST) y el corpus (31 muestras canónicas más 36 entradas de ramas) las emite **todas**. Todo paso con esas reglas lleva LaTeX | `tests/test_fisica_latex_pasos_mecanica.py` (6) | pasan |
| KaTeX real (node, con las opciones de `render.js`) acepta todos los LaTeX | ídem | 0 errores |
| Oráculo independiente: en cada línea, sympy (`parse_latex`) evalúa la fórmula con los números escritos y la compara con el resultado del motor. Tolerancia relativa 3·10⁻³ (redondeo a 4 cifras). Si hay cancelación (resultado pequeño frente a los datos), la tolerancia se toma sobre la escala de los datos y el oráculo es más débil. Un error de evaluación hace fallar | ídem | 0 falsas; **239 líneas comprobadas** con el oráculo de entonces. Con el oráculo revisado en Física-B1 (abajo): **244 líneas, 3 trozos sensibles al redondeo** |
| Rama «no se puede llegar enfrente» del río (el motor falla antes, ver arriba) | ídem | pasa |
| Mutaciones (solo LaTeX): 23 cambios en plantillas (coeficientes, signos, funciones, exponentes, producto vectorial, formato de números) | manual | **23/23 detectadas** (tras los dos arreglos de abajo); repetidas con el oráculo revisado en Física-B1: **23/23** |
| Visor: sin QtWebEngine cae a texto con la fuente y los datos; perezoso; `con_datos` no cambia MathLab; con Chromium real, 1 fórmula y 0 errores y la casilla «Fórmulas» funciona | `tests/test_fisica_latex_visor.py` (4) | pasan (Chromium real, sin saltos) |

**Defectos del propio oráculo corregidos al construirlo:** (1) la energía `E` se leía como el número e; (2) la escala de los datos para la tolerancia de cancelación tomaba «7778» de «0.7778» dentro de `\frac{…}`, lo que aflojaba la tolerancia: la mutación arcsen→arccos sobrevivía y así se descubrió; (3) la muestra del oscilador forzado está en resonancia (φ_Z = 0): una mutación de signo en φ_Z sobrevivía, así que se añadió un caso fuera de resonancia. En todos los casos se corrigió el oráculo o el corpus, no el motor.

**Lo que no prueba:** que la ley escrita sea la adecuada al problema ni que el motor acierte (eso es la regla 11). De las 31 operaciones, 9 aparecen por nombre en los tests de exámenes y problemas de Física del repositorio (`grep` en `test_physics_problemas_upc.py`, `test_physics_examenes_*.py`, `test_physics_motores_resuelven_examenes.py` y `test_physics_bloques_bachillerato_pau.py`); en esta tanda **no se ha auditado** la trazabilidad de esas fuentes. Tampoco se ha verificado el `.exe` en Windows.

## 8. Tanda Física-B1 (2026-11-18): electrostática, capacidad y corriente continua

**Alcance (29 llamadas `traza.add`, 21 operaciones):** `electrostatica.py` (7: cambio de base, dipolo, superposición de cargas, energía de ensamblado, distribuciones canónicas, conductores conectados, ruptura dieléctrica), `capacitat.py` (6) y `corrent_continu.py` (16: deriva, tres resistencias, batería real, máxima potencia, serie, paralelo, dos divisores, escalera infinita, Kirchhoff, carga y descarga RC, amperímetro y voltímetro).
- **Pendiente de Física-B:** `camp_magnetic`, `fonts_camp_magnetic`, `induccio_magnetica` (que incluye `energia.inductor.corrent`), `electromagnetisme_canonico`, `electromagnetisme_motor` y `medis_dielectrics_magnetics`.

**Cambios en el generador (`latex_fisica.py`), que afectan también a Física-A:** el argumento numérico de una función va entre paréntesis y pegado a ella (`\cos\left(0.4\right)`). Sin ellos, `\operatorname{sen} 1.1 \cdot \cos 0.4` es ambiguo: sympy lo leía como sen(1.1·cos 0.4), y un lector humano también puede dudar. Lo detectó el oráculo en el cambio de base.

**Oráculo revisado (`tests/fisica_latex_comun.py`, común a todos los bloques de Física).** La tolerancia de Física-A (3·10⁻³ relativo, y con «cancelación» la escala del mayor número escrito) fallaba con constantes grandes: con k ≈ 9·10⁹ casi todas las líneas de electrostática caían en la tolerancia de cancelación, que entonces no comprobaba casi nada (90 trozos). La nueva tolerancia sale de una **cota del error de redondeo**: cada número escrito (no los exponentes ni los ±1 de las restas) se perturba en 5·10⁻⁴ relativo, de uno en uno, y se suman los cambios del resultado; se admite el doble de esa cota más el redondeo del valor final. Una cancelación solo agranda la tolerancia donde de verdad la hay. «Sensible al redondeo» = tolerancia admitida por encima del 5 % del valor.

**Defectos previos del motor vistos de paso, no corregidos:** ninguno nuevo en este bloque.

Evidencia (local, 2026-11-18):

| Evidencia | Test | Resultado |
|:---|:---|:---|
| Inventario cerrado: las 29 reglas se leen del código (AST); el corpus (21 muestras canónicas más 42 entradas de ramas: las 9 combinaciones del cambio de base, las regiones del dipolo, las 6 geometrías de distribución con sus casos, las 4 de condensador, los modos de resistencias, RC e instrumentos) las emite todas, y todas llevan LaTeX | `tests/test_fisica_latex_pasos_electricidad.py` (4) | pasan |
| KaTeX real (node) acepta todos los LaTeX | ídem | 0 errores |
| Oráculo independiente (sympy, tolerancia por cota de redondeo) | ídem | 0 falsas; **195 líneas comprobadas**, 7 trozos sensibles al redondeo (p. ej. el potencial del dipolo en su plano de simetría, que vale 0) |
| Mutaciones (solo LaTeX): 18 cambios en plantillas (coeficientes, signos, exponentes, funciones, fórmulas de dos ramas) | manual | **18/18 detectadas** tras añadir un caso: quitar «− I_g» en el shunt sobrevivía con la muestra (I_g = 50 µA frente a I_max = 0,1 A pesa un 0,05 %); con I_max = 200 µA se detecta |

**Lo que no prueba:** que la ley escrita sea la adecuada ni que el motor acierte (regla 11, no auditada en este bloque). Tampoco el `.exe` en Windows.

## 9. Tanda Física-B2 (2026-11-18): campo magnético, sus fuentes e inducción

**Alcance (43 llamadas `traza.add`, 21 operaciones):** `camp_magnetic.py` (13: Lorentz vectorial y escalar sobre carga e hilo, órbita de ciclotrón, selector de Wien, Thomson ×2, espectrómetro, ciclotrón, dipolo magnético, Hall ×2), `fonts_camp_magnetic.py` (17: Biot-Savart ×2, espira, Helmholtz, segmento, hilo infinito, espira cuadrada, polígono, fuerza entre hilos, balanza, Ampère ×3, solenoide, Curie, ferromagnetismo, Meissner) e `induccio_magnetica.py` (13: Faraday, varilla, generador, bobina giratoria, tres autoinducciones, inductancia mutua, energía del inductor, densidad de energía, RL ×2, cuanto de flujo).
- **Pendiente de Física-B (bloque B3):** `electromagnetisme_canonico`, `electromagnetisme_motor` y `medis_dielectrics_magnetics`.
- El paso de Meissner no tiene números: su LaTeX es la conclusión (χ_m = −1, K_m = 0, B = 0).

**Defecto previo del motor visto de paso (corregido en D1, §11):** `generador_corrent_altern_i_bobina_giratoria` en modo `bobina_giratoria` usa siempre A = π·0,03² e ignora el área de la entrada. El LaTeX escribe el área que usa el motor.

**Dos fallos más del oráculo común, encontrados en este bloque y corregidos (afectan a A y B1):**
1. Un trozo con solo números que sympy no leía **se saltaba en silencio**. Ahora hace fallar el test (regla 6). Los tres bloques pasan con esta regla: ningún trozo numérico queda sin leer.
2. La tolerancia tenía un **suelo absoluto de 10⁻¹²**, enorme frente a valores de Física como 6·10⁻¹⁵ Wb o 10⁻¹⁰ F: esas líneas no se comprobaban de verdad. Lo destapó una mutación (h/2e → h/e sobrevivía). Se quitó el suelo. A cambio, una regla estrecha: si la fórmula vale exactamente 0 y el motor escribió ruido de coma flotante (p. ej. v·cos 90°·T = 8·10⁻¹⁷ m), se acepta solo si |valor| ≤ 10⁻¹² × el mayor número escrito.
Con el oráculo así corregido se repitieron **todas** las mutaciones: Física-A 23/23, Física-B1 18/18 y Física-B2 21/21. Las cifras de B1 escritas en §8 (195 líneas, 18/18) se obtuvieron antes de estos arreglos; con el oráculo actual son **197 líneas** (por el caso añadido del shunt) y **18/18**.

Evidencia (local, 2026-11-18):

| Evidencia | Test | Resultado |
|:---|:---|:---|
| Inventario cerrado: las 43 reglas se leen del código (AST); el corpus (21 muestras canónicas más 32 entradas de ramas) las emite todas, y todas llevan LaTeX | `tests/test_fisica_latex_pasos_magnetismo.py` (4) | pasan |
| KaTeX real (node) acepta todos los LaTeX | ídem | 0 errores |
| Oráculo independiente (sympy, tolerancia por cota de redondeo, sin suelo absoluto) | ídem | 0 falsas; **≥ 112 líneas comprobadas**, 5 trozos sensibles al redondeo |
| Mutaciones (solo LaTeX): 21 cambios | manual | **21/21** tras añadir un solenoide corto (R ≈ L): con la muestra (R ≪ L) quitar el 4 de «L² + 4R²» cambia el campo un 0,7 % y no se distinguía; la otra superviviente (h/e) destapó el suelo de 10⁻¹² |

**Lo que no prueba:** que la ley escrita sea la adecuada ni que el motor acierte (regla 11, no auditada en este bloque). Tampoco el `.exe` en Windows.

## 10. Tanda Física-B3 (2026-11-18): electromagnetismo canónico, motor general y medios

**Alcance (26 llamadas `traza.add`):** `electromagnetisme_canonico.py` (5: cargas puntuales, Lorentz y ciclotrón, hilos, barra móvil, espira giratoria), `electromagnetisme_motor.py` (13) y `medis_dielectrics_magnetics.py` (8). Con esto queda cubierto el **electromagnetismo de Física-B** (98 llamadas en B1-B3).

**Resultados por cuadratura:** en `electromagnetisme_motor.py` varios resultados salen de integración numérica (Simpson): V(r) y U en las distribuciones de Gauss, ΔV entre dos radios, la carga de la superficie cilíndrica comprobada por Simpson, el campo E del arco no uniforme y la superposición de varillas. Se escriben como **dato** («≈ valor», con «cuadratura» o «Simpson» en el símbolo), sin fórmula cerrada inventada, y el oráculo **no** los cuenta como comprobados. Las magnitudes con fórmula cerrada (Q, E(r) por Gauss, V_O del arco, el anillo…) sí llevan plantilla y se comprueban.

**Defectos previos del motor vistos de paso (corregidos en D1, §11):** varias funciones de `electromagnetisme_motor.py` y `electromagnetisme_canonico.py` hacen `return error(...)` en vez de `raise` (el mismo patrón visto en Física-A). Los modos RL y bimetálico de `electromagnetisme_motor.py` no emiten ningún paso (no hay nada que migrar).

Evidencia (local, 2026-11-18):

| Evidencia | Test | Resultado |
|:---|:---|:---|
| Inventario cerrado: las 26 reglas se leen del código (AST); el corpus (15 muestras canónicas más 23 entradas de ramas) las emite todas, y todas llevan LaTeX | `tests/test_fisica_latex_pasos_em_general.py` (4) | pasan |
| KaTeX real (node) acepta todos los LaTeX | ídem | 0 errores |
| Oráculo independiente (el común, ya corregido en B2) | ídem | 0 falsas; **112 líneas comprobadas**, 4 trozos sensibles al redondeo |
| Mutaciones (solo LaTeX): 22 cambios | manual | **22/22 detectadas** |

**Lo que no prueba:** que la ley escrita sea la adecuada ni que el motor acierte (regla 11, no auditada en este bloque). Tampoco el `.exe` en Windows.

## 11. Tanda D1 (2026-11-18): defectos del motor anotados en §7-§10

No es una tanda de LaTeX: corrige los defectos del motor que §7, §9 y §10 dejaron anotados. La política de datos obligatorios (sin valores por defecto) que empieza en esta tanda está en `docs/specs/FISICA-DATOS-OBLIGATORIOS.md`.

- `return error(...)` / `return unsupported(...)` → `raise` en **todo** `physics/` (58 sitios en 14 ficheros, no solo los anotados). Antes, `calcular` recibía la excepción como resultado y fallaba con `AttributeError`. Un sitio llamaba a `error` con un solo argumento (`ones_electromagnetiques_cw.py`).
- `cruce_rio_relativo` con `v_barca ≤ v_río`: el `after` ya no formatea `None` y dice que no se puede llegar enfrente.
- `calculadora_energia_pozo_potencial_general`: la estabilidad y ω solo se dan si el punto pedido es de equilibrio (|F| ≤ 10⁻⁹ × los términos de U'); si no, `tipo_estabilidad = "no_es_equilibrio"` y el LaTeX escribe `F(x) ≠ 0 ⟹ x no es punto de equilibrio`. Nuevo valor `equilibrios`: las raíces reales de U'(x) = 0, cada una clasificada. La muestra canónica (x = 0,5 en U = 20x²) ahora dice «no es equilibrio» (antes «estable»).
- `generador_corrent_altern_i_bobina_giratoria`, modo `bobina_giratoria`: usa el área de la entrada (`area` o `radi`, obligatoria) y ΔΦ = N·B·A·(1 − cos θ), suponiendo normal ∥ B al empezar (hipótesis declarada). Antes: A = π·0,03² fija y factor 2 a 180°, 1 a cualquier otro ángulo (mal, p. ej., a 60°).
- `calculadora_induccio_i_acoblament_general`, modo RL: tiene nombre (`transitorio_rl`) y emite su paso con LaTeX (τ, I∞, I(t), V_L, V_R, U_L). Antes era la rama `else`: **cualquier tipo desconocido** calculaba un RL con datos inventados.
- `calculadora_poynting_i_medis_general`, modo bimetálico: emite su paso con LaTeX (áreas, conductancias, R_eq, reparto de corriente, E, P) y valida 0 < R1 < R2.

Evidencia (local): el corpus de B3 recorre las 2 reglas nuevas (`N_REGLAS` 26 → 28); oráculo de B3 **127 líneas comprobadas, 0 falsas**; B2 116 (por el caso de 60° de la bobina). Física-A **246 líneas**: la muestra del pozo ya no escribe ω y hay un caso nuevo con todos los coeficientes ≠ 0. Mutaciones de las plantillas y el código nuevos: **12/12**. Dos sobrevivían en el primer intento (el factor antiguo de la bobina, que coincide a 90° y 180°, y un signo de c₁ en el pozo, que en los casos solo valía 0): ahora cada uno tiene su caso. Tests de regresión en `tests/test_fisica_sin_defaults.py`.

