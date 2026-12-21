# Diseño Digital, fase DL-2 (Karnaugh, Quine-McCluskey y síntesis): matriz de trazabilidad

Fecha: 2026-11-27. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Mapas 2–6 variables, Quine-McCluskey + Petrick,
multisalida, `X`, síntesis a puertas, NAND/NOR, comparación con álgebra». Detalle en §4.8–§4.10,
§5.3, §5.4 y §5.6.

**Estado: DL-2 hecha en su alcance, no certificada (sin CI de GitHub).** El 2026-11-28 se
cerraron los huecos que no dependen de otras fases (DL2-23 a DL2-30): Espresso, AOI/OAI,
multiplexor, decodificador + OR, ROM, factorización multinivel, mapas multisalida en paralelo y
grupos con el ratón. Siguen fuera porque dependen de fases posteriores: **dibujar** el
multiplexor, el decodificador o la ROM como bloques del editor (componentes MSI, DL-9), el
mapeo a LUT de k entradas (lógica programable, fase de §22) y el oráculo externo
ABC/Espresso (DL-10).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl2_karnaugh_qm.py tests/test_dl2_cierre.py -q -p no:cacheprovider` | 59 + 14 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl2_ui_karnaugh.py -q -p no:cacheprovider` | 8 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 72 passed, **1 xfailed** (W17-P10-C, discrepancia con la solución oficial; ver §3) |
| `ruff check` sobre los ficheros nuevos y tocados de DL-2 | sin hallazgos |
| Mutaciones manuales (no versionadas) | 6 de 6 detectadas (§4) |
| Regresión dirigida, 37 ficheros (los 35 de DL-1 más `test_dl2_*`; `-n 4`, offscreen) | **1666 passed**, 0 failed, 0 skipped, 1 xfailed (W17-P10-C) (4 min). Una primera pasada había dado 1 fallo, `test_ux_shell.py::test_theme_pairs_meet_contrast_and_no_stray_hex` (colores hexadecimales en la vista nueva), corregido usando los colores del tema |
| Suite completa | no ejecutada en esta fase (la de DL-1 no terminó en 7000 s en esta máquina) |

## 2. Matriz

| Id | Elemento (§) | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL2-01 | QM: tabulación por número de unos, combinación, marcado ✓, primos (§5.4) | `boolean/qm.py` `_tabular`, `ResultadoQM.tabulacion_texto` | `test_ciclico_clasico_con_petrick_y_dos_soluciones`, `test_primos_de_es_la_forma_lenient` | fuerza bruta de cubos | hecho |
| DL2-02 | Tabla de cobertura, esenciales, dominancia de filas y columnas | `quine_mccluskey` | `test_esenciales_y_dominancia_se_explican` | — | hecho. Dominancia de filas solo con coste aditivo y coste **estrictamente** mayor, para no perder soluciones mínimas empatadas (documentado en el módulo) |
| DL2-03 | Petrick para el núcleo cíclico | `_petrick` | `test_ciclico_clasico_con_petrick_y_dos_soluciones` | — | hecho; tope `MAX_PETRICK = 20000` productos: si se supera, **no certificado** y cobertura voraz verificada (`test_petrick_con_tope_falla_cerrado`) |
| DL2-04 | Todas las soluciones mínimas | `ResultadoQM.soluciones` | `test_qm_todas_las_funciones_de_3_variables_y_todas_sus_soluciones` (256), `..._de_2_variables` (16), muestra de 60 de 4 variables con `X` | oráculo exhaustivo de coberturas con **cualquier** implicante (no solo primos) | hecho: el conjunto de soluciones coincide exactamente con el oráculo en todos esos casos |
| DL2-05 | Coste configurable: literales, términos, puertas, entradas, ponderado, NOT gratis o no | `CRITERIOS`, `coste_de`, `CosteQM.clave` | `test_criterios_de_coste_frente_a_todas_las_coberturas` (5 criterios × 2 modos NOT × 254 funciones) | coste reescrito en la prueba y búsqueda sobre coberturas de hasta 4 implicantes cualesquiera | hecho para dos niveles; las puertas de un literal van directas al segundo nivel |
| DL2-06 | Indiferentes `X` (§4.8): se usan solo donde reducen; se indica cuáles se toman como 1 | `Solucion.indiferentes_a_1`, `explicar_grupo` | muestra de 4 variables con `X`, `test_explicacion_del_grupo_como_en_4_9` | `evaluate` | hecho. La reducción es válida solo en las filas especificadas (las pruebas comprueban esas filas) |
| DL2-07 | POS (agrupar ceros) | `forma="pos"` | `test_pos_es_el_dual_y_coincide_con_la_fuerza_bruta` | oráculo sobre los ceros | hecho |
| DL2-08 | Multisalida (§4.9): términos compartidos, coste con y sin compartir | `qm_multisalida`, `ResultadoMulti` | `test_multisalida_*` (4) | fuerza bruta sobre combinaciones de coberturas con cualquier implicante (25 pares de funciones de 3 variables) | hecho, exacto en el modelo (puertas, entradas) y hasta 4 salidas; si se supera `MAX_COMBINACIONES`, no certificado. Solo SOP; sin mapas paralelos |
| DL2-09 | Karnaugh 2–6 variables, Gray, bordes que se tocan, 5 y 6 apilados con aviso (§5.3) | `boolean/kmap.py` `MapaK` | `test_disposicion_biyectiva_y_adyacencias_de_hamming_1` (n = 2…6), `test_disposicion_como_mit_6004` | propiedad: toda celda vecina en el mapa (con vuelta) difiere en un bit | hecho; columnas = primeras variables, como MIT 6.004 |
| DL2-10 | Grupos de la solución en colores; primos, esenciales | `MapaK.texto`, vista `DigitalKarnaughView._pintar` | `test_vista_resuelve_pinta_y_cambia_de_solucion` | — | hecho |
| DL2-11 | El alumno propone sus grupos: maximales, solapes que sobran, celdas sin cubrir (§5.3) | `revisar_grupos` | `test_revisar_grupos_todos_los_diagnosticos`, `..._de_ceros_en_pos` | — | hecho (tamaño no potencia de 2, no rectángulo, incluye un 0, solo indiferentes, no maximal con el grupo mayor, grupo que sobra, celdas sin cubrir, mínima o no). Los grupos se escriben (`0,1,4,5; 3,7`); dibujarlos con el ratón no está hecho |
| DL2-12 | Paso a paso «Grupo 1: celdas 3, 7, 11, 15 → C·D» con las variables eliminadas | `explicar_grupo`, `explicar_solucion` | `test_explicacion_del_grupo_como_en_4_9` | — | hecho, texto exacto del ejemplo de §5.3 |
| DL2-13 | Síntesis dos niveles AND-OR / OR-AND (§5.6) | `boolean/synth.py` `sintetizar` | `test_sintesis_todas_las_funciones_de_3_variables` (256 × 4 objetivos) | `evaluate` | hecho |
| DL2-14 | Solo NAND / solo NOR con la transformación paso a paso (doble negación + De Morgan) | `sintetizar(objetivo="nand"/"nor")` | `test_pasos_nand_con_doble_negacion_y_de_morgan` | cada paso verificado por tabla en las filas especificadas | hecho; inversor = `NAND(x, x)` / `NOR(x, x)`, sin apilar dos inversores |
| DL2-15 | Fan-in máximo: descomposición en árbol | `_Constructor.ancha` | `test_fan_in_respetado` (k = 2, 3; 5 variables) | `evaluate` | hecho; no se busca el árbol de menor profundidad |
| DL2-16 | Informe: puertas por tipo, literales, niveles, fan-out máximo | `Red.informe`, `Informe` | `test_pasos_nand_...`, UI | — | hecho |
| DL2-17 | La red al editor y al simulador certificado | `Red.a_elementos`, `digital_lab.diseno_de_red`, botón «Abrir en el editor» | `test_redes_sintetizadas_simuladas_con_el_motor_certificado` (≥ 40 redes), `test_digital_logic_synthesis_opens_in_the_circuit_editor` | motor F8-Q (`f8q_table`) y DRC sin errores ni avisos DRC-09/10 | hecho. DRC-09/10 ya no avisan de `NAND(x, x)`/`NOR(x, x)`, que son inversores por diseño |
| DL2-18 | Certificado de mínimo en la reducción algebraica y comparación con álgebra (§4.4.5, §4.10) | `simplify._certificar` (`Simplificacion.minima`, `.minimo`) | `test_simplificar_certifica_las_254_funciones_de_3_variables`, `test_simplificar_muestra_de_4_variables_coincide_con_la_metrica_de_dl1` | el oráculo de fuerza bruta de DL-1 mide 38/40 desde DL-13 corte 5 (antes 33/40); QM dice lo mismo (38 mínimas, 2 no) | hecho: «Mínima» solo con certificado; si no, se da el mínimo de QM |
| DL2-19 | Objetivos NAND/NOR/puertas/fan-in fuera del álgebra | `simplify.OBJETIVOS_DL2` → mensaje que remite a la síntesis | `test_objetivos_de_sintesis_no_van_por_el_algebra` | — | hecho (no son reescritura algebraica) |
| DL2-20 | Pestaña «Karnaugh y síntesis» | `ui/digital_karnaugh_view.py`, fachada `application/digital_lab.py` | `tests/test_dl2_ui_karnaugh.py` (6), `test_single_primary.py` | — | hecho: mapa con colores, soluciones, explicación QM, tus grupos, síntesis con fan-in, multisalida, nombres accesibles |
| DL2-21 | Regla 11 | — | `tests/test_dl0_validacion_oficial_mit6004.py` (sección DL-2) | respuesta oficial leída y evaluada también con un oráculo de Python | 32 casos de DL-2 (25 iniciales y 7 del cierre: multiplexores, PLA y ROM): **31 coinciden, 1 discrepa** (W17-P10-C, ver §3). Total del catálogo: 63 en el alcance, 62 coinciden |
| DL2-22 | Límites (§4.10) | `MAX_VARIABLES_QM = 12`, `MAX_PRIMOS`, `MAX_PETRICK`, `MAX_SALIDAS = 4`, mapas 2–6 | `test_entradas_invalidas`, `test_mapa_rechaza_tamanos_fuera_de_2_a_6`, `test_multisalida_limites` | — | hecho; más allá de 12 variables, Espresso (DL2-23) |
| DL2-23 | Espresso para funciones grandes (§5.5): EXPAND–IRREDUNDANT–REDUCE, verificado, «no certificada» | `boolean/espresso.py` | `test_espresso_*` (3) | `evaluate` en cada fila y comparación con el mínimo de QM | hecho hasta 20 variables (tope de la tabla) y 65 536 unos de partida. Medido con semilla fija: 3 de 120 funciones de 5 variables quedan por encima del mínimo; nunca por debajo. Rendimiento medido: 3000 minitérminos aislados de 16 variables ~18 s |
| DL2-24 | Síntesis AOI/OAI (§5.6) | `sintetizar(objetivo="aoi"/"oai")`: F = (G)' con G la SOP/POS mínima de F' | `test_aoi_oai_todas_las_funciones_de_3_variables` (256 × 2), `test_aoi_simulada_con_el_motor_certificado` | `evaluate` y F8-Q | hecho con puertas AND/OR + NOR/NAND final (la celda AOI como componente no existe en el editor) |
| DL2-25 | Mapeo a multiplexor por Shannon, con variables de selección elegibles (§5.6, §22) | `boolean/techmap.py` `a_multiplexor` | `test_multiplexor_*` (2) | `evaluate` | hecho: entradas de datos 0, 1, literal o SOP mínima, verificadas. Dibujar el MUX en el editor: DL-9 |
| DL2-26 | Decodificador + OR (o NOR de los ceros si son menos) | `a_decodificador` | `test_decodificador_or_o_nor_segun_lo_mas_corto` (256) | `evaluate` | hecho; el bloque dibujable es DL-9 |
| DL2-27 | ROM (tabla → memoria) | `a_rom` | `test_rom_contenido` | — | hecho (contenido por dirección, varias salidas; indiferentes grabados como 0, avisado). LUT de k entradas: fase de lógica programable |
| DL2-28 | Factorización multinivel: división algebraica, núcleos, subexpresiones comunes, coste dos niveles frente a multinivel (§5.6) | `boolean/multinivel.py` (`dividir`, `kernels`, `factorizar`, `extraer_comunes`) | `test_division_*`, `test_factorizar_*` (80 funciones), `test_extraer_comunes_entre_salidas` | tabla (sustituyendo los nodos) | hecho; heurística, no garantiza la factorización mínima (se dice) |
| DL2-29 | Mapas de salida múltiple en paralelo con los términos compartidos marcados (§5.3) | `digital_lab._mapas_paralelos`, `MapaK.texto(letras=…)` | `test_sintesis_aoi_y_mapas_paralelos` | — | hecho como mapas de texto en la subpestaña «Multisalida» (misma letra = mismo término; mayúscula = compartido) |
| DL2-30 | El alumno dibuja sus grupos con el ratón (§5.3) | `DigitalKarnaughView.anadir_seleccion` | `test_grupos_con_el_raton_y_otras_realizaciones` | — | hecho: selecciona celdas del mapa y «Añadir selección como grupo»; la revisión es la de DL2-11 |

## 3. Discrepancia con la fuente oficial

W17-P10-C (hoja de 2017, P10.C): la respuesta manuscrita dice `G(A,1,C) == NAND(A,C)`. Con el
enunciado (G = A'C' + AB' + B'C') y B = 1 queda A'C' = NOR(A, C). El motor y el oráculo de
Python coinciden en NOR. Se registra como **discrepa** (prueba `xfail` estricta), sin cambiar
el caso. La conclusión del ejercicio («G es universal») sigue siendo cierta.

Error propio detectado por la regla 11: la primera lectura del esquema de W17-P8 tomaba la
puerta inferior por una OR; la tabla oficial no coincidía y el dibujo es una XOR.

## 4. Mutaciones y regresión

Mutaciones manuales (script en el directorio temporal de la sesión, no versionado; cada una se
aplica, se ejecutan `test_dl2_karnaugh_qm.py` y `test_dl0_validacion_oficial_mit6004.py`, y se
restaura el fichero):

| Mutación | Pruebas que fallan |
|---|---:|
| Dominancia de filas también con empate de coste (`>=`) | 7 (se pierden soluciones mínimas; lo detecta también el caso oficial V17-KMAP) |
| Polaridad de los literales en POS invertida | 9 (incluido el oficial W17-P5-C) |
| Mapa en binario en vez de Gray | 5 |
| NAND: literal simple sin invertir | 7 (la verificación interna de la síntesis falla cerrada; incluido el oficial T05-P2E) |
| Certificado de mínimo solo por literales y con `>=` | 1 |
| Esenciales: no se quitan todas las columnas que cubren | 60 |

Ningún mutante sobrevivió.

Cierre del 2026-11-28 (mismo método; `test_dl2_cierre.py`, `test_dl_cierre_dl0_dl1.py`,
`test_dl0_validacion_oficial_mit6004.py`, `test_dl2_karnaugh_qm.py`):

| Mutación | Pruebas que fallan |
|---|---:|
| Espresso expande aunque toque el OFF | 4 (la verificación interna falla cerrada) |
| Shannon con el bit de selección invertido | 7 (incluidos los oficiales de multiplexor) |
| División algebraica sin resto | 6 |
| AOI con OR final en vez de NOR | 9 |
| Indiferentes del álgebra: todos a 1 | 2 |
| Canónica desde cualquier forma: vuelve a la tabla | 3 |

## 5. Lo que no está demostrado

- Que QM sea correcto fuera de lo probado: exhaustivo en 2 y 3 variables, muestras con semilla
  en 4 (y 5 en la síntesis con fan-in). El argumento de exactitud (solo primos, coberturas
  irredundantes, reducciones seguras) está escrito en `qm.py`, no demostrado formalmente.
- La multisalida es exacta en **su** modelo de coste (puertas, luego entradas, SOP); otros
  modelos (p. ej. contar inversores compartidos) no se han probado más que con `not_gratis`.
- La síntesis NAND/NOR parte de la SOP/POS mínima: no es el mínimo de puertas NAND en general.
- Rendimiento: QM de 4 variables ~0,4 ms por función; 12 variables con muchos primos puede
  tocar los topes (entonces falla cerrado o lo declara no certificado).
- La UI en Windows/macOS y en pantalla real (solo offscreen).
