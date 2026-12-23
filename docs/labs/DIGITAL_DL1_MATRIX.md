# Diseño Digital, fase DL-1 (álgebra con pasos): matriz de trazabilidad

Fecha: 2026-11-27. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Catálogo de leyes, motor de reescritura con traza,
estrategias, verificación de cada paso, modo asistido, vista de pasos en UI. Cubre R6 y R7».
Detalle en §4.3–§4.7, §4.10 y el Anexo A.

**Estado: DL-1 hecha en su alcance, no certificada.** El certificado de mínimo, los objetivos
NAND/NOR/puertas/fan-in, los indiferentes y la multisalida llegaron con DL-2
(`DIGITAL_DL2_MATRIX.md`). La explicación E0 `digital.boolean-simplify` se hizo en DL-7 (`DIGITAL_DL7_MATRIX.md`, DL7-21). No
se ha ejecutado la CI de GitHub.

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 6.12 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl1_algebra.py -q -p no:cacheprovider` | 72 passed (~60 s; la métrica de 3 variables simplifica las 254 funciones) |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl1_ui_algebra.py tests/test_single_primary.py tests/test_digital_editor.py -q -p no:cacheprovider` | 59 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider` | 35 passed (11 casos DL-1) |
| `ruff check` sobre los ficheros nuevos | sin hallazgos |
| Mutaciones manuales (no versionadas) | ley falsa en el catálogo (`adyacencia_or` → `B`): la importación falla con `LawCatalogError`. Metavariable ligada aceptada sin comparar: 25 de 72 pruebas fallan. Quitar la poda de grupos en `_emparejar_ac`: 72 passed, **mutante equivalente** (en un nodo aplanado ningún hijo tiene el tipo del padre, así que un grupo nunca casa con un subpatrón que no sea metavariable) |
| Regresión dirigida, 35 ficheros: `test_dl*`, `test_digital*`, `test_*f8q*`, `test_architecture`, `test_mathlab_arch`, `test_mathlab_contrato_ml12`, `test_e0*`, `test_single_primary`, `test_circuits_ci_r_sin_referencias`, `test_mathlab_docs_contra_motor` y todo fichero que cite `logic_analyzer`, `digital_design`, `domain.digital` o `digital-logic` (`-n 4`, offscreen) | **1571 passed**, 0 failed, 0 skipped (3 min 50 s) |
| Suite completa (`-m "not slow and not external"`, `-n 4`) | **no concluyó**: cortada por el tope de 7000 s de esta máquina (4 núcleos), sin resumen. No hay resultado de suite completa |

## 2. Matriz

| Id | Elemento (§) | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL1-01 | Catálogo de leyes como datos (Anexo A): id, nombre, patrón, reemplazo, familia, dirección, dual | `boolean/laws.py` (37 leyes) | `test_catalogo_cubre_las_familias_de_4_3` | — | hecho: todas las familias de la tabla de §4.3 (identidad, nulo, idempotencia, complemento, involución, distributiva, absorción, absorción generalizada, adyacencia, De Morgan n-aria, consenso, XOR, implicación/equivalencia, NAND/NOR). Conmutativa y asociativa: implícitas en el árbol, sin paso propio (declarado) |
| DL1-02 | Autovalidación al cargar, y de los duales | `_validar_catalogo` (falla la importación) | `test_el_catalogo_rechaza_una_ley_falsa_al_cargar`, `test_cada_ley_es_valida_con_un_oraculo_independiente`, `test_leyes_narias_validas`, `test_dualidad_de_las_leyes_and_or` | evaluador de Python propio de la prueba | hecho |
| DL1-03 | Shannon `F = A·F(1) + A'·F(0)` | `rewrite.expansion_shannon` | `test_shannon` | `evaluate` | hecho (ley sintética verificada en cada uso; no entra en el emparejador) |
| DL1-04 | Emparejamiento con metavariables (incluido `A := A·B'` de §4.6) | `laws.emparejar`, `coincidencias`, `coincidencia_en` | §2 de `test_dl1_algebra.py` (6) | `evaluate` sobre 250+ coincidencias | hecho; tope `MAX_ARGS_MATCH = 9` operandos por nodo para emparejar un nodo entero. **Defecto arreglado en DL-13 corte 5**: en sumas o productos de más de 12 operandos no se probaba ningún subconjunto, y la reducción no absorbía ni combinaba nada (p. ej. `Σm(0..12)` de 4 variables acababa en 49 términos). Ahora se prueban los subconjuntos que cumplen una condición necesaria del patrón (`laws._indices`), comprobado frente a la enumeración completa (`test_dl13_algebra_grande.py`) |
| DL1-05 | Motor de reescritura con traza: ley, antes/después, subtérmino, sustitución, coste, comprobación (§4.6) | `rewrite.PasoAlgebra`, `paso`, `formatear_paso` | `test_formato_del_paso_4_6`, `test_un_paso_falso_no_se_construye` | — | hecho. Subrayado del subtérmino solo cuando el texto es contiguo y un término completo |
| DL1-06 | Verificación de cada paso; nunca una demostración falsa (§4.4.6, §18.2 crit. 2) | `paso` (global + local, tabla) → `StepVerificationError` | `test_todos_los_pasos_verificados_propiedad` (120 expr. × SOP/POS, 500+ pasos) | `evaluate` | hecho. Durante el desarrollo detectó un defecto real (adyacencia no reencontrada tras duplicar) |
| DL1-07 | Estrategia por fases (§4.4): normalización, aplanado, expansión, reducción por prioridades, verificación | `simplify.simplificar` | `test_ejemplos_dorados` (12), `test_determinista`, `test_constantes_triviales` | — | hecho para SOP y POS |
| DL1-08 | Ejemplo de aceptación §4.7 | — | `test_aceptacion_4_7` | — | hecho: llega a `AB + AC + BC` por otra secuencia válida (duplicar ABC, adyacencia, absorción, consenso + absorción) |
| DL1-09 | Comprobación de mínimo (§4.4.5) | — | `test_metrica_*` | buscador de cubiertas de primos por fuerza bruta (solo en la prueba) | **hecho en DL-2**: `simplify._certificar` compara con el mínimo certificado de Quine-McCluskey (`DIGITAL_DL2_MATRIX.md`, DL2-18). Medido: 254/254 funciones de 3 variables y 38/40 de una muestra de 4 variables llegan al mínimo (33/40 antes del arreglo de DL-13 corte 5: las 5 funciones de 13–14 mintérminos no se reducían); QM confirma las mismas cifras |
| DL1-10 | Salir de un mínimo local (§4.4.5: añadir consenso y absorber) | `_Motor.consenso_y_absorcion` | incluido en la métrica | — | hecho para consenso + absorción y consenso + adyacencia; no garantiza el mínimo |
| DL1-11 | Modos: SOP mínima, POS mínima, solo NAND, solo NOR, mín. literales, mín. puertas, fan-in, libre | `OBJETIVOS = sop, pos`; el resto se rechaza con motivo | `test_limites_y_objetivos` | — | SOP y POS; «libre» es el modo asistido; NAND/NOR/puertas/fan-in **no son reescritura algebraica**: están en la síntesis de DL-2 (`synth.sintetizar`, criterios de coste de `qm`) |
| DL1-12 | Modo asistido (§4.5): leyes aplicables en un subtérmino, comprobar el paso del alumno, contraejemplo | `rewrite.leyes_aplicables`, `comprobar_paso` | §5 de `test_dl1_algebra.py` (3), `test_leyes_aplicables_en_un_subtermino` | — | hecho, incluida la ley aplicada al revés y «equivalente pero no es esa ley» |
| DL1-13 | Límites (§4.10): tope de pasos, resultado parcial, determinismo, «mínima» solo con certificado | `max_pasos=500`, `max_terminos=256`, `parcial`, `AVISO_MINIMO` | `test_limites_y_objetivos`, `test_determinista` | — | hecho; más de 20 variables se rechaza (sin tabla no hay verificación; BDD/SAT en DL-4) |
| DL1-14 | Traza con el contrato de MATH_LAB §5.9 (ML-12) | `rewrite.a_traza`, `resultado_contrato` (operación `digital.boolean-simplify`) | `test_resultado_honra_el_contrato_de_mathlab`, `test_contrato_sello_discrepa_y_sin_pasos` | `mathlab.contract.validar_forma` | hecho (sello ✔ solo si original ≡ final; ✘ si no) |
| DL1-15 | Vista de pasos en UI | `ui/digital_boolean_view.py` (pestaña «Álgebra» de Lógica digital), `application/digital_lab.py` | `tests/test_dl1_ui_algebra.py` (7) | — | hecho: entrada, objetivo, lista navegable, detalle §4.6, «Comprueba tu paso», nombres accesibles. Sin resaltado gráfico sobre el esquema (§12.3, DL-7) ni exportación de la demostración (§12.4, DL-7) |
| DL1-16 | Pasos con la notación del alumno | `formatear_paso(notacion=…)`, `digital_lab.reducir` | `test_fachada_reducir_con_la_notacion_del_alumno` | — | hecho (símbolos; orden canónico) |
| DL1-17 | Indiferentes en la reducción (§4.8) y multisalida (§4.9) | — | — | — | **hechos**: multisalida con QM (DL2-08); indiferentes también en la reducción algebraica desde el cierre de 2026-11-28 (`simplify.simplificar_funcion`: se eligen donde reducen según el mínimo de QM, la traza dice cuáles se tomaron como 1 y como 0 y avisa de que vale solo en las filas especificadas; la pestaña «Álgebra» acepta `Σm(…) + d(…)`). Pruebas: `test_indiferentes_*` de `tests/test_dl_cierre_dl0_dl1.py` |
| DL1-18 | Regla 11: ejercicios oficiales de simplificación | `simplificar` | `test_dl1_simplificacion_coincide_con_la_respuesta_oficial` (11) | respuesta oficial por el lector y por oráculo de Python | hecho: 11/11 coinciden **exactamente** con la respuesta oficial (MIT OCW 6.004; `DIGITAL_VALIDACION_OFICIAL.md`) |

## 3. Lo que no está demostrado

- Que `simplificar` llegue al mínimo en general: solo la medida de §2 (DL1-09).
- Corrección del emparejador fuera de lo generado: las propiedades usan semillas fijas y
  expresiones de 3–4 variables.
- Rendimiento con muchas variables: el tope de 9 operandos por nodo limita la búsqueda; la
  métrica de 4 variables tarda ~0,15 s por función en esta máquina.
- La UI en Windows/macOS y en pantalla real (solo offscreen).
