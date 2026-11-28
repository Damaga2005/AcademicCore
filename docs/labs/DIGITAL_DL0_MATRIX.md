# Diseño Digital, fase DL-0 (cimientos): matriz de trazabilidad

Fecha: 2026-11-27. Rama: `claude/determined-goldberg-40feca` (sale de `main` en `ea5d761`).
Alcance de DL-0 según `DIGITAL_DESIGN_LAB.md` §19: «Estructura de módulos, `BoolExpr`, lector de
expresiones con errores en español, tabla de verdad, minitérminos/maxitérminos, canónicas, DRC
básico». **Estado (2026-11-27): DL-0 hecha en su alcance, no certificada.** Todas las filas de §2
están hechas o declaradas no aplicables con motivo; la CI de GitHub no se ha ejecutado (solo corre
en `push` a `main` o en un PR contra `main`) y la suite completa del repositorio tampoco. La regla
11 tiene 20 casos que coinciden y 6 «sin soporte» que pertenecen a DL-2 (§4).

## 1. Comprobaciones ejecutadas (local, Linux, Python 3.13, sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl0_boolean.py tests/test_dl0_drc.py -q -p no:cacheprovider` | 154 passed (primera entrega) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_*.py -q -p no:cacheprovider` (con `test_dl0_cierre.py` y la validación oficial) | 207 passed (cierre de huecos, 2026-11-27) |
| `ruff check src/academic_core/domain/digital tests/test_dl0_*.py` | sin hallazgos |
| Regresión: `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_*f8q*.py tests/test_digital*.py tests/test_architecture.py tests/test_mathlab_arch.py tests/test_dl0_*.py tests/test_e0*.py -q -p no:cacheprovider` | 1124 passed, 3 skipped (los 3 guardianes «F8-Q intacto» frente a `0cf3554`, omitidos por clon superficial) |
| Mutación manual (no versionada): `→` cambiado por OR en `truth._mask`; XNOR sin invertir | ambas mutaciones hacen fallar pruebas (oráculo F8-Q y digest); código restaurado → 154 passed |

No se ha ejecutado la suite completa del repositorio ni la CI de GitHub.

## 2. Matriz

Estado: **hecho** = implementado y probado en los casos nombrados; **parcial** = falta una parte
declarada; **hueco** = no hecho; **n/a** = no aplicable, con motivo.

| Id | Elemento del alcance (§) | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL0-01 | Estructura de módulos en `domain/digital/` (D17, §23.5), sin tocar F8-Q | `domain/digital/{__init__,drc}.py`, `domain/digital/boolean/{expr,parse,truth,canonical}.py` | `test_paquete_digital_puro_y_sin_float`, `test_architecture.py` | AST: sin float, sin `application`/`ui`/Qt | hecho |
| DL0-02 | `BoolExpr` inmutable y *hashable*, And/Or/Xor n-arios aplanados y ordenados (§4.1) | `boolean/expr.py` | §1 de `test_dl0_boolean.py` (7 pruebas) | — | hecho |
| DL0-03 | Operadores Not, And, Or, Xor, Xnor, Nand, Nor, Implies, Iff (§4.1) | `boolean/expr.py` | tablas frente a oráculos (DL0-09) | F8-Q, `eval` | hecho |
| DL0-04 | Conservar la notación de origen del usuario para mostrarla igual (§4.1) | `parse_con_notacion`, `Notacion`, `to_text(notacion=…)` | `test_notacion_*` de `test_dl0_cierre.py` (8 + propiedad 150 × 4) | ida y vuelta por el lector | hecho para los **símbolos** de cada operador (primer símbolo usado; la yuxtaposición cuenta). Límite declarado: el orden de los operandos es el canónico del árbol, no el que tecleó el usuario; la barra sobre una subexpresión se escribe `(…)'` |
| DL0-05 | Lector: todas las notaciones de la tabla de §4.2 | `boolean/parse.py` | `test_notaciones_*`, `test_otras_notaciones`, `test_constantes_y_agrupacion`, `test_yuxtaposicion_y_subindices` | — | hecho, con una decisión documentada: `V/F/H/L` como constantes solo con `letras_constantes=True` (chocan con `F(A,B)=` y con variables de esas letras). Barra combinada por letra (no hay barra larga en texto plano) |
| DL0-06 | Precedencia NOT > AND > XOR > OR (§4.2); → y ↔ por debajo | `boolean/parse.py` | `test_precedencia` (11 casos) | — | hecho |
| DL0-07 | Errores con posición y mensaje en español, nunca excepción cruda (§4.2) | `BoolParseError` (`AC-VAL-001`) | `test_errores_con_posicion` (21), `test_mensajes_sin_ingles`, `test_fuzz_solo_lanza_boolparseerror` (3000 textos, semilla fija) | fuzz | hecho en lo probado |
| DL0-08 | Entradas hostiles (§18 «Seguridad») | topes `MAX_TEXT=4096`, `MAX_DEPTH=100` (lector), `MAX_EXPR_DEPTH=400`, `MAX_EXPR_NODES` (árbol), 20 variables | `test_entradas_hostiles_fallan_con_error_seguro`, `test_profundidad_maxima_al_construir_no_desborda_la_pila` | — | hecho en lo probado. Defecto encontrado y corregido: 200 paréntesis desbordaban la pila (`RecursionError`); tope bajado a 100 y red de seguridad |
| DL0-09 | Tabla de verdad desde expresión (§5.1) | `boolean/truth.py` (máscaras de bits) | `test_tabla_coincide_con_evaluacion_recursiva_y_eval_de_python` (300 expresiones, 5 variables), `test_tabla_coincide_con_el_motor_certificado_f8q` (60 expresiones, 4 variables) | **motor F8-Q certificado** simulando el circuito equivalente; `eval` de Python; evaluación recursiva | hecho en las expresiones generadas |
| DL0-10 | Orden binario (MSB a la izquierda) y Gray (§5.1) | `TruthTable.rows`, `gray_order` | `test_convenio_de_filas_msb_a_la_izquierda`, `test_column_mask_por_definicion`, `test_orden_gray` | definición | hecho |
| DL0-11 | Salidas múltiples, `X` (indiferentes), tabla incompleta (§5.1) | `truth_table({…})`, `truth_table_from_indices` | `test_salidas_multiples_y_columnas_intermedias`, `test_indiferentes_y_tabla_desde_indices` | — | hecho |
| DL0-12 | Columnas intermedias (§5.1) | `intermediate_columns` | `test_salidas_multiples_y_columnas_intermedias` | — | hecho |
| DL0-13 | Tabla desde circuito dibujado (§5.1; criterio 4 de §18.2) | `domain/digital/circuit_expr.py`, `DigitalDesign.funcion()` / `.tabla_de_verdad()` | `test_tabla_desde_circuito_*`, `test_criterio_4_*`, `test_todas_las_puertas_y_salidas` | **motor F8-Q** simulando 80 diseños aleatorios fila a fila | hecho en los diseños generados y el sumador completo. Falla cerrada si el DRC da errores |
| DL0-14 | Exportar tabla (§5.1) | `to_markdown`, `to_csv`, `to_latex` | `test_exportacion_csv_y_latex`, `test_indiferentes_y_tabla_desde_indices` | — | hecho para texto (Markdown, CSV, LaTeX). La exportación a **imagen** es de DL-10 según §19 («PNG/SVG/PDF») y no se cuenta en DL-0 |
| DL0-15 | Tope 20 variables con aviso (§4.10) | `MAX_VARIABLES` | `test_tope_de_20_variables` (paridad de 20 variables: 2¹⁹ unos) | definición de paridad | hecho |
| DL0-16 | Minitérminos, maxitérminos, `mᵢ = Mᵢ'` (§5.2) | `minterm`, `maxterm` | `test_minterm_y_maxterm_por_definicion_e_identidad_m_igual_M_negado` (n = 1..4, todos los índices) | evaluación recursiva | hecho (exhaustivo para n ≤ 4) |
| DL0-17 | SOP y POS canónicas (§5.2) | `sop_canonica`, `pos_canonica` | `test_canonicas_equivalen_a_la_expresion` (200), `test_canonicas_casos_limite` | evaluación recursiva | hecho en lo probado |
| DL0-18 | Notación Σm/ΠM y conversión entre ellas (§5.1, §5.2) | `sigma_texto`, `pi_texto`, `sigma_a_pi`, `parse_function` | `test_textos_sigma_pi_y_complemento`, `test_parse_function_*` | — | hecho |
| DL0-19 | Lectura de `Σm(…)`, `ΠM(…)`, `+d(…)`, cabecera `F(A,B,C)=` (§4.2) | `parse_function` | `test_parse_function_sigma_pi_y_cabecera`, `test_parse_function_errores` (9), ajuste de posición | — | hecho |
| DL0-20 | Pasos «tabla → función» (§5.2) | `tabla_a_funcion_pasos` | `test_tabla_a_funcion_pasos` | cada paso verificado al construirse | hecho |
| DL0-21 | Expansión a canónica con pasos (§5.2) | `expandir_a_canonica` (SOP, `X + X'`), `expandir_a_canonica_pos` (POS, `X·X'`) | `test_expandir_a_canonica_*` (150), `test_expandir_pos_*` (150) | cada paso verificado | hecho desde cualquier forma: desde el cierre de 2026-11-28 una expresión que no es SOP/POS se lleva a ella con las leyes de DL-1 (definiciones, De Morgan, distributiva; cada paso verificado) y solo si se supera el tope se recurre a la tabla, y se dice (`test_canonica_desde_cualquier_forma_con_pasos_de_dl1`, 120 expresiones × SOP/POS) |
| DL0-22 | Ninguna demostración sin verificar (§18.2 criterio 2) | `_verified` → `StepVerificationError` (`AC-INT-001`) | `test_la_verificacion_de_pasos_falla_cerrada` | — | hecho. La verificación detectó un defecto real durante el desarrollo (un minitérmino suelto se comparaba con F) |
| DL0-23 | Digest reproducible (§18.2 criterio 6) | `TruthTable.digest` (`dl-truth-table/1`), `canonical.digest_pasos` (`dl-steps/1`), `Simplificacion.digest` | `test_digest_determinista_y_sensible`, `test_digest_de_pasos_reproducible_y_sensible` | — | hecho para tablas y, desde el cierre de 2026-11-28, para trazas de pasos |
| DL0-24 | Ida y vuelta texto ↔ árbol (§18.1) | `to_text` | `test_parse_de_to_text_es_identidad` (400 × 4 variantes), fuzz | — | hecho en lo probado. Defecto encontrado y corregido: `O·R`, `N·O·T` yuxtapuestos se imprimían como palabra clave |
| DL0-25 | Doradas de libro: semisumador, sumador completo, mux 2:1, decodificador 2:4 (§18.1) | — | `test_semisumador_y_sumador_completo`, `test_multiplexor_2_a_1_y_decodificador_2_a_4` | definición aritmética con enteros | hecho (no son regla 11: no hay fuente oficial citada) |
| DL0-26 | DRC básico (§6.4) | `domain/digital/drc.py`, `DigitalDesign.drc()` | `test_dl0_drc.py` (22), DRC-10 en `test_dl0_cierre.py` | tabla de verdad por puerta (DRC-10) | hecho: las 8 reglas aplicables de §6.4 y DRC-11; DRC-02 y DRC-08 no aplicables al formato (ver §3) |
| DL0-27 | Validación contra soluciones oficiales (AGENTS.md regla 11) | entradas públicas de `boolean` | `tests/test_dl0_validacion_oficial_mit6004.py` (30) | respuesta oficial evaluada por el lector y por un oráculo de Python | hecho: los 20 casos de DL-0 coinciden; los 6 que pedían la SOP mínima se resolvieron con DL-1/DL-2 y coinciden (catálogo actual: 63 en el alcance, 62 coinciden, 1 discrepa por un error de la solución oficial). Solo tutoriales resueltos, ningún examen. Ver §4 |
| DL0-29 | Vista de la tabla de verdad (§5.1): filas numeradas, Σm y ΠM a la vez, orden binario/Gray, columnas intermedias, resaltar unos o ceros, **editar la salida con un clic**, exportar, tabla del circuito del editor | `ui/digital_truth_view.py` (pestaña «Tabla de verdad»), `digital_lab.tabla`, `funcion_desde_valores` | `tests/test_dl0_ui_tabla.py` (4) | — | hecho en el cierre de 2026-11-28; la exportación copia al portapapeles (CSV, Markdown, LaTeX); a imagen es DL-10 |
| DL0-28 | Ninguna prueba F8-Q cambia (§18.2 criterio 8) | F8-Q sin tocar | `tests/test_f8q*.py`, guardianes `0cf3554` (`tests/f8q_intacto.py`) | — | hecho en local (§5) |

## 3. DRC (DL0-26)

| Regla §6.4 | Estado |
|---|---|
| DRC-01 pin sin conectar | hecha |
| DRC-02 salida de puerta sin uso | **n/a** en DL-0: `digital-design/1` no tiene bloques de salida, toda puerta final es salida. Sustituta: DRC-02b «entrada sin uso». **Aplicable desde DL-3** cuando el diseño tiene salidas explícitas (`DIGITAL_DL3_MATRIX.md`) |
| DRC-03 dos salidas en una red | hecha como «dos fuentes en el mismo pin» (solo posible en un JSON editado a mano) |
| DRC-04 bucle combinacional | hecha (Tarjan iterativo; prueba con 5000 puertas) |
| DRC-05 entrada sin estímulo | hecha |
| DRC-06 fan-out > N | hecha (N = 8 configurable) |
| DRC-07 nombre no válido | hecha, y referencias a elementos inexistentes |
| DRC-08 buses | **n/a** en DL-0: no hay buses. **Hecha en DL-3** (`domain/digital/esquema.py`: anchuras de buses, separadores y uniones) |
| DRC-09 entradas repetidas | hecha |
| DRC-10 lógica redundante | hecha: patrón estructural «x y NOT(x)» y, por tabla de verdad de cada puerta, salidas constantes y puertas que equivalen a una entrada (o su negación) |
| DRC-11 (extra) pin fuera de rango, tipo desconocido, aridad > 8 | hecha. Defecto encontrado: el DRC aceptaba AND de 99 entradas (las admite F8-Q, no `digital-design/1`) |

«En vivo» con posición en el lienzo y botón de arreglo: hecho en DL-3 (`DIGITAL_DL3_MATRIX.md`, DL3-14).

## 4. Regla 11: soluciones oficiales

Catálogo: [`DIGITAL_VALIDACION_OFICIAL.md`](DIGITAL_VALIDACION_OFICIAL.md). Fuente: soluciones de
los tutoriales 3, 4 y 5 de MIT OCW 6.004 (primavera 2009), con huellas SHA-256.

- En DL-0 (2026-11-27): 26 en el alcance, 20 coincidían y 6 «sin soporte» (pedían la SOP
  mínima). Esos 6 se resolvieron con DL-1/DL-2; el catálogo actual (2026-11-28) tiene 63 casos:
  62 coinciden y 1 discrepa (W17-P10-C, error de la solución oficial).
- Comando: `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q
  -p no:cacheprovider` → 30 passed (incluye la sincronía con el catálogo y una prueba del
  oráculo).
- Mutación manual (no versionada): invertir la polaridad de los literales de `minterm` hace
  fallar 13 de las 30 pruebas; restaurado, 30 passed.
- Límites: los esquemas se transcribieron como expresión leyendo el dibujo (lectura propia); no
  hay casos de exámenes; las barras de negación se leyeron sobre imagen. Una coincidencia valida
  solo ese ejercicio.

## 5. Regresión

- Ficheros `tests/test_*f8q*.py`, `tests/test_digital*.py` (incluye UI del editor con PySide6
  6.12 en modo offscreen), `test_architecture.py`, `test_mathlab_arch.py`, `test_e0*.py` y
  `test_dl0_*.py`: **1124 passed, 3 skipped**.
- Las 3 omitidas eran los guardianes que comparan el motor F8-Q con el commit certificado
  `0cf3554`; el clon era superficial. Tras `git fetch --unshallow origin main`:
  `pytest tests/test_e0_execution_trace.py tests/test_e01_explainable_expansion.py
  tests/test_e01r_limitations.py` → **233 passed, 0 skipped**. DL0-28: hecho en local.
- 2026-11-27, tras el cierre de huecos y DL-1: regresión dirigida de 35 ficheros → 1571 passed,
  0 skipped. La suite completa sin `slow` no terminó en 7000 s (sin resultado). CI de GitHub: no
  ejecutada.

## 6. Lo que no está demostrado

- Corrección general del lector o de la tabla: las pruebas cubren las notaciones y casos
  nombrados y las expresiones generadas con semillas fijas (hasta 5 variables en el cruce con
  `eval`, 4 con F8-Q).
- Nada de DL-1 en adelante: leyes, reescritura con traza, Karnaugh, QM, equivalencia BDD/SAT.
- Rendimiento: solo un tope holgado en la tabla de 20 variables.
- UI: DL-0 no añade vista; el editor solo gana `DigitalDesign.drc()`.
