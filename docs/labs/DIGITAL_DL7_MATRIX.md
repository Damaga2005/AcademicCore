# Diseño Digital, fase DL-7 (paso a paso general): matriz de trazabilidad

Fecha: 2026-11-30. Rama: `claude/determined-goldberg-40feca`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Integración con trazas E0, resaltado causal sobre el
esquema, simulación con retroceso, modo estudio. Cubre R4». Requisitos de §7.3 (paso a paso de
simulación, retroceso, puntos de parada, tabla de estado) y §12 (explicación desde la traza,
tres niveles, explicación sobre el esquema, modos didácticos, honestidad).

**Estado: DL-7 hecha en su alcance, no certificada (sin CI de GitHub).** Primer corte (simulación
del motor ampliado) y cierre del mismo día: trazas E0 de la tabla de verdad, las canónicas,
Karnaugh, Quine-McCluskey y las 38 calculadoras; «Muéstrame por qué» en cada pestaña con
resultados; reproducción animada; PDF; resaltado con color propio en el esquema y del subtérmino
en el álgebra. Tercera vuelta (mismo día): trazas E0 de la comprobación de DL-4 (equivalencia,
banco de pruebas, aserciones, ATPG) con «Muéstrame por qué» en esas pestañas, traza E0 de la
simplificación algebraica de DL-1 (`digital.boolean-simplify`) y contraejemplo de la
equivalencia cargado en el esquema, las tres cosas que DL-1 y DL-4 dejaron para DL-7. Lo que
sigue fuera está en §4. El motor F8-Q no se toca (`git diff` de `src/academic_core/domain/circuits/`
vacío).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl7_paso_a_paso.py -p no:cacheprovider` | 71 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl7_cierre.py -p no:cacheprovider` (cierre) | 81 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` (cierre) | 320 passed, 2 xfailed (las 2 discrepancias de siempre) |
| Mutaciones del cierre (`digital_logica.py`, `digital_calc.py`, fachadas, pestañas, editor) | 21 de 21 detectadas tras añadir pruebas (§3) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos (quedan los avisos antiguos de `logic_analyzer.py`) |
| Mutaciones manuales (`pasos.py`, registro del motor, E0, fachada) | 16 de 17 detectadas; la restante es equivalente (§3) |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl7_comprobacion.py -p no:cacheprovider` (tercera vuelta) | 24 passed |
| Mutaciones de la tercera vuelta (`digital_verif.py`, `digital_logica.py` álgebra, fachada, pestañas, analizador, editor) | 31 de 31 detectadas tras añadir pruebas (§3) |
| Suite amplia (laboratorio digital, E0, F8-Q, interfaz) | ver §5 |

## 2. Matriz

| Id | Requisito | Implementación | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| DL7-01 | Fuente de verdad: el propio motor, ejecutado una vez | `Simulador(registrar=True)`: `EventoMotor` por evento procesado (causa = secuencia del evento durante cuyo proceso se programó, entradas con que se calculó, instante de programación) y `Anulacion` por cambio pendiente anulado; `pasos.historia` | `test_historia_frente_a_traza_tabla_de_verdad_y_retardos` (40 circuitos al azar), `test_registrar_no_altera_ventana_ni_tres_estados` (10) | otra ejecución **sin** registro da el mismo digest `digital-trace/2` | hecho |
| DL7-02 | Por qué cambió cada red (causa) | `Paso.causa`, `Paso.entradas`, `Paso.programado` | la misma prueba: causa anterior y que cambia una entrada de la puerta; entradas = estado tras la causa; instante = programación + tplh/tphl (inercial y transporte) | tabla de verdad escrita en la prueba (sin `valores.py`) para entradas 0/1; semántica de retardos declarada en `motor.py` | hecho |
| DL7-03 | Tabla de estado de todas las redes en cada instante (§7.3) | `Historia.estado(pos)` con puntos guardados cada 256 eventos; `Historia.tabla()` | prueba aleatoria; `test_estado_con_puntos_guardados_largos` (1 400 eventos, una red que cambia antes del primer punto) | la traza `digital-trace/2` que guarda el motor por su cuenta (`valor_en`) | hecho |
| DL7-04 | Avanzar, retroceder, instante, cambio, flanco, puntos de parada (§7.3) | `Reproductor`: `siguiente`, `anterior`, `siguiente_instante`, `instante_anterior`, `hasta_cambio`, `cambio_anterior`, `hasta_flanco`, `continuar` con `paradas`, `ir` | `test_avanzar_y_retroceder_reponen_el_mismo_estado`, `test_instantes_cambios_flancos_y_paradas` (incluye U → 1 que no es flanco y no quedarse en el paso actual) | estados guardados al avanzar frente a los repuestos al retroceder | hecho |
| DL7-05 | Tres niveles de detalle (§12.2) | `explicar(h, i, nivel)`: resumen, paso, detallado (modelo, retardos, resolución con varios conductores y pull-up, puertas que se reevalúan, cambios anulados) | `test_niveles_de_explicacion`, `test_impulso_filtrado_se_explica_y_no_llega`, `test_resolucion_con_varios_conductores_y_pull_up` | textos esperados escritos a mano a partir del modelo (no del motor) | hecho |
| DL7-06 | Plantillas, sin modelo generativo (§12.5) | `pasos.explicar` y `exportar` solo formatean campos del registro | revisión del código; las pruebas comparan textos exactos | — | hecho |
| DL7-07 | Camino causal sobre el esquema (§12.3) | `camino_causal` (de la causa raíz al paso); `digital_lab.resaltado` traduce a ids del esquema; `DigitalEditorView.resaltar` lo pinta con el color de aviso del tema (halo en los elementos y en los cables entre ellos), aparte de la selección | `test_camino_causal_hasta_el_estimulo`, `test_fachada_paso_a_paso`, `test_resaltado_con_color_propio` (píxeles del color; no toca la selección; `[]` lo quita) | instantes de la cadena crecientes | hecho |
| DL7-08 | Modo estudio (§12.4) | `Estudio`: oculta el siguiente cambio (por defecto solo de puertas), corrige, cuenta y explica; con o sin entradas a la vista | `test_estudio_corrige_y_cuenta`, pestaña | respuesta correcta = `Paso.despues` del registro | hecho |
| DL7-09 | Exportar la demostración (§12.4) | `exportar(h, "markdown"/"latex"/"html")`; PDF con `ui/informe_pdf.html_a_pdf` (Qt, A4) | `test_exportar_markdown_y_latex`, `test_pdf_de_la_demostracion` | texto del PDF leído con `pypdf` (fijado en `requirements-lock.txt`) | hecho (la tipografía es la de Qt) |
| DL7-10 | Integración E0 (§12.1, `digital.simulate`) | `execution/digital2.py`: INPUT (digest `digital-circuit/2`, horizonte), VALUE (circuito), STEP por cambio con `refs` a su causa, RESULT (digest de la traza), 4 CHECK; `reproducir` + `replay` | `test_traza_e0_comprueba_y_se_reproduce`, `test_traza_e0_falla_cerrado_si_la_historia_no_cuadra`, `test_traza_e0_falla_cerrado_si_la_historia_no_repone_la_traza`, `test_traza_e0_error_del_motor` | reproducción desde las entradas: `EQUIVALENT`; las comprobaciones fallan si se falsea la historia | hecho |
| DL7-11 | Circuito ampliado serializable | `circuito_a_json` / `circuito_desde_json` / `circuito_digest` (`digital-circuit/2`) | `test_circuito_ida_y_vuelta` | mismo digest de traza tras la ida y vuelta | hecho |
| DL7-12 | Pestaña «Paso a paso» | `ui/digital_step_view.py` en la página del laboratorio (`logic_analyzer.py`) | `test_pestana_paso_a_paso` (offscreen) | — | hecho |
| DL7-14 | Reproducir animado con velocidad (§12.4) | `QTimer` en la pestaña: «Reproducir»/«Pausa», 50–5000 ms por evento; desde el final vuelve a empezar; no en modo estudio | `test_reproduccion_animada` | — | hecho |
| DL7-15 | E0 `digital.truth-table` y `digital.canonical` (§12.1) | `execution/digital_logica.py`: un STEP por fila con lo que vale cada subexpresión; pasos filas → minitérminos → suma y maxitérminos; reproducción | `test_tabla_y_canonicas_frente_a_eval_de_python` (25 SOP al azar), `test_traza_falla_cerrado_si_el_motor_mintiera`, `test_errores_y_casos_limite` | `eval` de Python en la prueba; dentro de la traza, evaluación recursiva fila a fila frente a la tabla por máscaras | hecho (dada por índices, la verificación queda en `NONE`: no hay expresión que comprobar) |
| DL7-16 | E0 `digital.kmap` y `digital.quine-mccluskey` (§12.1) | grupos de la solución 1 con la variable que se elimina; tabulación, primos, esenciales, Petrick | `test_karnaugh_y_qm_frente_a_fuerza_bruta` (20 funciones × SOP/POS), `test_comprobaciones_de_mapa_qm_y_canonica_fallan_cerrado`, `test_la_traza_del_mapa_da_la_solucion_1_de_la_pestana` | fuerza bruta de los 3ⁿ cubos (en la traza hasta n = 8 y otra en la prueba); `eval` de la solución | hecho (convenio clásico: también cuentan los primos hechos solo de indiferentes) |
| DL7-17 | E0 `digital.calc.*` (§12.1) | `execution/digital_calc.py`: pasos, avisos, valor y la verificación por otro método de cada calculadora; valores como JSON (no cambian de tipo); diseño por digest | `test_todas_las_calculadoras_tienen_traza_e0_reproducible` (las 38), `test_calculo_tipos_errores_y_diseno`, `test_calculo_sello_discrepa_sin_segundo_camino_y_otro_diseno` | el segundo camino de DL-6, registrado tal cual | hecho |
| DL7-18 | «Muéstrame por qué» en cualquier resultado (§12.2) | `digital_lab.por_que` y `digital_calc.por_que`; botones en «Tabla de verdad» (fila seleccionada o toda, y Σm/ΠM), «Karnaugh y síntesis», «Calculadoras» y «Temporización» (abre «Paso a paso» en el último cambio de una salida) | `test_por_que_de_la_fachada`, `test_muestrame_por_que_en_las_pestanas`, `test_muestrame_por_que_en_calculadoras`, `test_por_que_desde_temporizacion_abre_el_paso_a_paso`, `test_por_que_va_al_ultimo_cambio_de_una_salida_no_al_final` | — | hecho en esas pestañas; en las de DL-4 y en «Álgebra», DL7-20 a DL7-22 |
| DL7-20 | E0 de la comprobación de DL-4 (`digital.equivalence`, `digital.testbench`, `digital.assertion`, `digital.atpg`) y «Muéstrame por qué» en «Equivalencia», «Banco de pruebas», «Aserciones» y «Testabilidad» | `execution/digital_verif.py` anota lo que dijo el motor (método, contraejemplo, primera red distinta; cada vector con esperado y obtenido; P·Q'; vectores de ATPG con sus fallos, redundantes, no concluyentes); `digital_lab.por_que_comprobacion`; reproducción desde las entradas (diseños y textos de más de 200 caracteres por digest) | `test_equivalencia_texto_en_los_tres_metodos_y_reproduccion`, `test_el_contraejemplo_es_el_de_menor_indice_en_expresiones_aleatorias` (30 pares × tabla/BDD/SAT), `test_equivalencia_con_indiferentes_y_circuitos`, `test_banco_exhaustivo_csv_y_aleatorio`, `test_asercion_y_atpg`, `test_atpg_con_redundante_y_disenos_aleatorios`, cuatro `test_*_falseado_falla`, `test_mas_variables_…`, `test_no_concluyente_…`, `test_motor_que_rechaza_…`, `test_textos_largos_van_por_digest`, `test_botones_de_la_ui` | evaluador de puertas propio (`evaluar_plano`, sin expresiones ni F8-Q; comprobado contra las dos en 40 diseños aleatorios) para circuitos, banco e inyección de fallos; evaluación recursiva fila a fila (n ≤ 12) para el veredicto, el contraejemplo **de menor índice** y los redundantes | hecho (más de 12 variables o un bloque sin evaluador propio: `NOT_APPLICABLE`, nunca PASS) |
| DL7-21 | E0 `digital.boolean-simplify` (lo que DL-1 dejó para DL-7) y «Muéstrame por qué» en «Álgebra» | `digital_logica.explicar_simplificacion`: un STEP por ley (antes → después, enunciado, sustitución, subtérmino), avisos de mínimo e indiferentes; `resolver_simplificacion` es ahora la única entrada de la reducción (la pestaña la usa también) | `test_simplificacion_e0_en_expresiones_y_funciones` (21 casos × SOP/POS, la misma reducción que la pestaña), `test_simplificacion_falseada_falla`, `test_simplificacion_con_muchas_variables_…`, `test_boton_por_que_del_algebra` | cadena de pasos de la partida al resultado; cada paso **y su subtérmino** equivalentes por evaluación recursiva (el motor construye cada paso comparando tablas); el resultado da la función en las filas especificadas | hecho (n > 12: `NOT_APPLICABLE`); la minimalidad sigue siendo el certificado de Quine-McCluskey de DL-2, registrado como aviso, no como CHECK |
| DL7-22 | Contraejemplo de la equivalencia en el esquema (lo que DL-4 dejó para DL-7, §11.2) | `digital_lab.contraejemplo_en_esquema`; botón «Ver en el esquema» (solo si difiere y se compara el circuito del editor): pone las entradas del contraejemplo en el modo en vivo y resalta la salida comparada o, con dos diseños, las redes comunes que valen distinto | `test_contraejemplo_en_esquema_de_la_fachada`, `test_ver_contraejemplo_en_el_editor` | las redes resaltadas se comprueban con el evaluador de puertas propio en los dos diseños (difieren las resaltadas y solo ellas) | hecho (el segundo diseño no se dibuja: solo se resalta el del editor) |
| DL7-23 | Pulsador temporizado en el modo en vivo (lo que DL-3 dejó para DL-7) | `DigitalEditorView.pulsar`: Mayús + clic en una entrada la cambia y vuelve sola a su valor anterior tras `PULSO_MS` (400 ms); un segundo pulso mientras dura no se acumula | `test_pulsador_temporizado` (llamada directa y clic de ratón con Mayús frente a clic normal) | los valores en vivo los da `DigitalDesign.evaluar` de DL-3 | hecho (duración fija en el código, no configurable desde la interfaz) |
| DL7-19 | Subtérmino resaltado en el álgebra (§12.3) | `PasoVista.pos_sub` (búsqueda de término completo de DL-1) y etiqueta con el subtérmino en el color de aviso | `test_subtermino_resaltado_en_el_algebra` | la posición recorta exactamente el subtérmino | hecho (sin circuito asociado en el álgebra: §4) |
| DL7-13 | Regla 11 | los tres cronogramas oficiales de Purdue ECE 270, recorridos con `preparar_paso_a_paso` y el estado de `Historia.tabla` (filas `-PASOS`) | `test_dl5_casos_oficiales_con_retardos_riesgos_y_tres_estados` | respuestas oficiales (cronogramas dibujados) | 3 coinciden (mismos ejercicios que las filas `-ONDA`, por otra entrada pública); en el cierre, 6 de canónicas y 2 de tabla por las trazas E0 (filas `-E0`): coinciden |

## 3. Mutaciones (manuales, `-x` sobre `tests/test_dl7_paso_a_paso.py`)

17 mutantes: causa a `None`, punto guardado con `antes`, fin de instante con `<`, instante
anterior con `<=`, búsqueda hacia atrás que incluye el paso actual, flanco sin mirar el valor
anterior, corrección con `antes`, camino sin invertir, estudio con estímulos, motor sin causa,
entradas leídas de los valores iniciales, sin instante de programación, las dos comprobaciones
E0 anuladas, reproducción sin comparar el digest del circuito y resaltado con el id del motor.
En la primera pasada sobrevivieron 4: tres se mataron con pruebas nuevas (una red que cambia
antes del primer punto guardado; `cambio_anterior` desde un paso de la misma red; flanco tras
U → 1) y una con la prueba que falsea un `despues`. Queda 1 **equivalente**: tomar todas las
anulaciones en lugar de las posteriores al arranque (las del arranque tienen `por = None` y esa
clave nunca se consulta).

Cierre (`-x` sobre `tests/test_dl7_cierre.py`): 21 mutantes (valor de cada subexpresión,
evaluación fila a fila anulada, orden de bits, comprobación de grupos y de primos anuladas,
fuerza bruta sin máximos, partición anulada, solución equivocada, reproducción de otra operación,
fila de «por qué», último cambio de salida, reiniciar la animación, color del halo, fila de la
tabla, sello de la calculadora, pasos, nombres de campo, tipos JSON, digest del diseño, posición
del subtérmino y recorte del resaltado). En la primera pasada sobrevivieron 8; todos se mataron
con pruebas nuevas (comprobaciones falseadas a propósito, varias soluciones mínimas, un circuito
cuyo último evento no es de salida, otro diseño). **21 de 21.**

Tercera vuelta (`-x` sobre `tests/test_dl7_comprobacion.py`): 28 mutantes (puertas NAND y XOR
del evaluador, fallo sin inyectar, salida sin leer su fuente, filas indiferentes contadas, primera
fila sin comparar, contraejemplo sin evaluar, F8-Q sin contrastar, veredicto sin recontar,
aserción sin Q, detección y redundancia de ATPG anuladas, enumeración sin límite, clases sin
comprobar, digest del diseño sin mirar, indiferentes perdidos, textos largos sin digest, cadena de
pasos, equivalencia de pasos y de subtérminos, función del resultado, límite del álgebra,
objetivo en la reproducción, redes distintas, entradas del contraejemplo, botón y resaltado). En
la primera pasada sobrevivieron 2 (una aserción que se cumple sin mirar sus comprobaciones; un
diseño movido con la misma función); se mataron con pruebas nuevas. Con el pulsador (Mayús +
clic anulado, no volver al valor anterior, pulsos acumulados), **31 de 31.**

## 4. Lo que no cubre (huecos declarados)

- **`digital.fsm-synthesis`**: es de DL-8 (secuencial), que no existe todavía.
- **Oráculos de DL-4**: comparten con el motor el diseño plano (`datos_planos`) y el analizador
  de expresiones; un error en esas dos piezas afectaría a los dos. La enumeración llega a 12
  variables; más allá, la traza da `NOT_APPLICABLE` (verificación `NONE` si no queda otra
  comprobación). La «primera red distinta» de dos diseños se registra, no se recomprueba.
- **Contraejemplo en el esquema**: solo se dibuja el circuito del editor; con dos diseños, el
  segundo no se abre.
- **Pulsador**: su duración (400 ms) no se elige desde la interfaz.
- **Resaltado en el circuito desde el álgebra**: el álgebra no tiene circuito asociado; el
  subtérmino se resalta solo en la expresión.
- **Causas con varios conductores**: la causa es la del conductor que cambió; la resolución se
  explica con los aportes de todos, sin una causa por conductor.
- **Ciclos delta del motor certificado**: esta fase usa el motor ampliado; el E0 de F8-Q
  (`digital.logic-analyzer`, con causalidad delta) sigue como estaba.
- **Tamaños**: el paso a paso admite 20 000 eventos; la traza de simulación detalla 512 cambios,
  la de la tabla 64 filas, la de una calculadora 400 pasos (lo demás, con aviso); la fuerza bruta
  de primos llega a 8 variables (más, `NOT_APPLICABLE`).
- **PDF**: tipografía de Qt; algunos signos se extraen con `pypdf` como glifos privados (el texto
  se ve bien en el PDF, comprobado solo por extracción de palabras, no a ojo).
- **Sin CI**: nada de esto está certificado.

## 5. Suite amplia

Tercera vuelta (2026-11-30): `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest
tests/test_dl*.py tests/test_e0*.py tests/test_e01*.py tests/test_f8q*.py tests/test_ui.py
tests/test_ux_shell.py tests/test_ux_engineering.py tests/test_product_navigation.py -p
no:cacheprovider`: **2311 passed, 2 xfailed (las 2 discrepancias de siempre), 0 failed**. Incluye
la validación oficial (sin casos nuevos en esta vuelta) y, respecto al cierre, también
`test_ux_engineering.py`.

Cierre:

`QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl*.py tests/test_e0*.py
tests/test_e01*.py tests/test_f8q*.py tests/test_ui.py tests/test_ux_shell.py
tests/test_product_navigation.py -p no:cacheprovider` (cierre, 2026-11-30): **2253 passed,
2 xfailed (las 2 discrepancias de siempre), 0 failed**. Algunos ficheros de E0.1 entran dos
veces por el solapamiento de los patrones; el recuento incluye esas repeticiones.

Dos fallos de ejecuciones anteriores, ya arreglados y anteriores a DL-7:

- `test_ux_shell.py::test_theme_pairs_meet_contrast_and_no_stray_hex`: `ui/digital_onda5.py`
  (DL-5) usaba colores hex fijos; ahora usa los tokens del tema.
- `test_e01_explainable_expansion.py::test_e01_z01_identical_across_processes_and_hash_seeds`:
  fallaba solo después de las pruebas del laboratorio. Causa encontrada: un auxiliar de
  `tests/test_dl6_numeros.py` (DL-6) ponía `getcontext().prec = 80` para todo el proceso y el
  digest de `explain_derivative` dentro del proceso cambiaba. Se reproduce con esos dos ficheros
  solos; ahora usa `localcontext` y pasan juntos.
