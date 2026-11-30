# Diseño Digital, fase DL-4 (comprobación): matriz de trazabilidad

Fecha: 2026-11-28. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Equivalencia circuito↔expresión/circuito↔circuito
(tabla + BDD + SAT), contraejemplos, banco de pruebas, aserciones, sellos. Cubre R3». Detalle en
§11.1–§11.4, §7.2 (bancos de prueba) y §7.6 (testabilidad).

**Estado: DL-4 hecha en su alcance, no certificada (sin CI de GitHub).** Quedan fuera porque
dependen de otras fases: aserciones **temporales** y estímulos con tiempo (reloj, pulso, rampa:
motor con retardos DL-5 y secuencial DL-8), marcar el primer fallo **sobre la forma de onda** y
cargar el contraejemplo resaltando la red en el **esquema** (DL-7), el oráculo externo
ABC/Espresso (DL-10) y bucles de oscilación, estados inalcanzables y puntos muertos de FSM
(§7.6, DL-5/DL-8).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl4_equivalencia.py -q -p no:cacheprovider` | 19 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl4_ui_comprobacion.py -q -p no:cacheprovider` | 3 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 103 passed, 1 xfailed (W17-P10-C) |
| `ruff check` sobre los ficheros nuevos | sin hallazgos |
| Mutaciones manuales | 7 de 7 detectadas (§3) |
| Regresión dirigida, 42 ficheros (DL-0 a DL-4, F8-Q, E0, arquitectura, UI de Lógica digital; `-n 4`, offscreen) | 1757 passed, **1 failed**, 1 xfailed (5 min). El fallo: `test_paquete_digital_puro_y_sin_float` (la cobertura de la ATPG y la actividad del CDCL usaban `float`); corregido con `Fraction` y enteros, y repetidos ese fichero y los de DL-4: 154 passed |

## 2. Matriz

| Id | Elemento (§) | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL4-01 | Equivalencia por tabla exhaustiva (§11.1) | `boolean/equiv.py` `equivalencia(metodo="tabla")` | `test_tabla_bdd_y_sat_coinciden_con_la_busqueda_fila_a_fila` (105 pares de 5 variables) | búsqueda fila a fila con `evaluate` | hecho hasta 20 variables |
| DL4-02 | ROBDD (§11.1, «BDD») | `boolean/bdd.py` (tabla única, `ite` iterativo con caché, recuento, menor solución) | `test_bdd_canonico_y_recuento` (80 expresiones), sumador de 24 entradas | recuento por fuerza bruta | hecho; tope `MAX_NODOS = 500 000` → **no concluyente** |
| DL4-03 | SAT (§11.1, «SAT/DPLL/CDCL») | `boolean/sat.py` (Tseitin, CDCL con literales vigilados, 1UIP, actividad, reinicios Luby) | `test_sat_frente_a_fuerza_bruta` (300 CNF), `test_tseitin_equisatisfacible` (60) | fuerza bruta sobre la CNF y sobre la expresión | hecho; tope de conflictos → **no concluyente** |
| DL4-04 | Contraejemplo **mínimo** (§11.2) | menor índice de fila, el mismo por los tres métodos; comprobado con `evaluate` | mismas pruebas que DL4-01 (la fila coincide con el oráculo en los tres métodos) | búsqueda fila a fila | hecho |
| DL4-05 | Más allá de la tabla (§4.10, §11.1) | `auto`: tabla ≤ 16 variables, BDD después, SAT si el BDD crece | `test_auto_elige_…`, `test_sumador_de_24_bits_…` (acarreo de 12 bits por rizado frente a generación/propagación) | contraejemplo evaluado | hecho; el orden de variables del BDD lo da quien llama o el orden natural (no hay reordenación dinámica) |
| DL4-06 | Fallar cerrado | `equivalentes=None`, sello «⚠ No concluyente» y sello del contrato «sin comprobar» | `test_no_concluyente_nunca_se_convierte_en_equivalente` | — | hecho |
| DL4-07 | Indiferentes y varias salidas | `indiferentes=`, salidas por nombre | `test_indiferentes_y_salidas_multiples` | — | hecho |
| DL4-08 | Circuito ↔ expresión | `digital_lab.comprobar_circuito` | `test_fachada`, vista | — | hecho |
| DL4-09 | Circuito ↔ circuito por miter; dónde divergen (§11.2) | `equivalencia_de_circuitos`: entradas por id, salidas por id u orden (avisado), valores de todas las redes y primera red común distinta | `test_dos_circuitos_…`, `test_circuitos_salidas_por_orden_y_errores` | — | hecho; resaltarla en el esquema: hecho en DL-7 (`DIGITAL_DL7_MATRIX.md`, DL7-22) |
| DL4-10 | Sellos (§11.4) y contrato de MATH_LAB §5.9 | `Equivalencia.sello`, `.resultado_contrato()` | `test_sellos_y_contrato` | `mathlab` `Seal` | hecho: `✔ Verificado (tabla N/N)`, `✔ Equivalente (BDD|SAT)`, `✘ Difiere en la combinación …`, `⚠ No concluyente` |
| DL4-11 | Banco de pruebas (§7.2): vectores con salidas esperadas, ✔/✘, primer fallo | `domain/digital/testbench.py` (`ejecutar_diseno` con **F8-Q**, `ejecutar_expr`) | `test_banco_con_el_motor_certificado` | motor certificado F8-Q | hecho |
| DL4-12 | Estímulos: exhaustivo (≤ 16), aleatorio sembrado, CSV, modelo de referencia | `exhaustivo`, `aleatorio`, `leer_csv`, `con_referencia` | `test_csv_aleatorio_sembrado_y_errores` | — | hecho; reloj, rampa y pulso necesitan tiempo (DL-5) |
| DL4-13 | Aserciones combinacionales («Y = 1 siempre que A = 1 y B = 1») | `comprobar_asercion` → `Asercion` | `test_asercion`, fachada | — | hecho; las temporales son DL-5/DL-8 |
| DL4-14 | Testabilidad (§7.6): entradas que nunca influyen | `testability.soporte` (BDD) | `test_soporte` | — | hecho |
| DL4-15 | Fallos stuck-at y ATPG por miter (§7.6, «por SAT») | `testability.atpg` (tabla, BDD o SAT; simulación de fallos para compactar; redundantes; no concluyentes aparte) | `test_atpg_frente_a_simulacion_exhaustiva_de_fallos` (×3 métodos), `test_fallo_redundante_en_el_termino_de_consenso` | simulación exhaustiva de cada fallo | hecho para combinacional; fallos en el tronco de las entradas (no en cada rama); sin colapso de fallos equivalentes |
| DL4-16 | Pestaña «Comprobación» | `ui/digital_check_view.py`, fachada `digital_lab` (`comprobar*`, `banco_de_pruebas`, `asercion`, `testabilidad`) | `tests/test_dl4_ui_comprobacion.py` (3), `test_single_primary.py` | — | hecho: equivalencia (texto, circuito↔función, circuito↔diseño guardado), banco, aserciones, testabilidad |
| DL4-17 | Regla 11 | `equivalencia` sobre los ejercicios oficiales de equivalencia | `test_dl4_equivalencia_oficial_por_tabla_bdd_y_sat` (10 × 3), `test_dl4_w17_p10_c_…` | respuesta oficial y oráculo de Python | 10 casos `-DL4`: **coinciden por los tres métodos**. En W17-P10-C los tres dan la misma discrepancia. **Sin ejercicio oficial de ATPG** (no se encontró una solución oficial verificable) |

## 3. Mutaciones y regresión

Mutaciones manuales (script temporal no versionado; cada una se aplica, se ejecutan
`test_dl4_equivalencia.py`, `test_dl4_ui_comprobacion.py` y
`test_dl0_validacion_oficial_mit6004.py`, y se restaura):

| Mutación | Pruebas que fallan |
|---|---:|
| BDD: el contraejemplo prueba 1 antes que 0 | 3 |
| BDD: AND construido como `ite(f, 0, g)` | 12 |
| Tseitin: XOR con una cláusula de menos | 3 |
| SAT: el menor modelo fija cada variable a 1 primero | 6 |
| Tabla: solo mira la primera salida | 2 |
| ATPG: la simulación de fallos da todo por detectado | 4 |
| Banco: no compara las salidas | 3 |

Ningún mutante sobrevivió (medido antes de pasar la actividad del CDCL a enteros; las pruebas de SAT frente a fuerza bruta siguen pasando después).

## 4. Lo que no está demostrado

- Corrección general de BDD y SAT: muestras con semilla fija (≤ 8 variables en CNF aleatorias,
  ≤ 5 en expresiones) y un caso grande con estructura (sumador). El CDCL no tiene prueba formal.
- Rendimiento: sin reordenación del BDD, un mal orden de variables puede agotar el tope (se
  declara no concluyente). El SAT es Python puro.
- ATPG solo para fallos stuck-at simples en circuitos combinacionales del editor (≤ 400 fallos).
- La UI en Windows/macOS y en pantalla real (solo offscreen).
