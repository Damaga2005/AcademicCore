# Diseño Digital, fase DL-7 (paso a paso general): matriz de trazabilidad

Fecha: 2026-11-30. Rama: `claude/determined-goldberg-40feca`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Integración con trazas E0, resaltado causal sobre el
esquema, simulación con retroceso, modo estudio. Cubre R4». Requisitos de §7.3 (paso a paso de
simulación, retroceso, puntos de parada, tabla de estado) y §12 (explicación desde la traza,
tres niveles, explicación sobre el esquema, modos didácticos, honestidad).

**Estado: DL-7 hecha en su primer corte (simulación del motor ampliado), no certificada (sin CI de
GitHub).** Las demás operaciones de §12.1 ya tenían pasos propios en sus fases o siguen
pendientes (§4). El motor F8-Q no se toca (`git diff` de `src/academic_core/domain/circuits/`
vacío).

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl7_paso_a_paso.py -p no:cacheprovider` | 71 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` | 312 passed, 2 xfailed (las 2 discrepancias de siempre) |
| `ruff check` sobre los ficheros nuevos y tocados | sin hallazgos (quedan los avisos antiguos de `logic_analyzer.py`) |
| Mutaciones manuales (`pasos.py`, registro del motor, E0, fachada) | 16 de 17 detectadas; la restante es equivalente (§3) |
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
| DL7-07 | Camino causal sobre el esquema (§12.3) | `camino_causal` (de la causa raíz al paso); `digital_lab.resaltado` traduce a ids del esquema; la pestaña lo **selecciona** en el editor | `test_camino_causal_hasta_el_estimulo`, `test_fachada_paso_a_paso`, `test_pestana_paso_a_paso` | instantes de la cadena crecientes | hecho (se resalta con la selección del editor, no con un color propio) |
| DL7-08 | Modo estudio (§12.4) | `Estudio`: oculta el siguiente cambio (por defecto solo de puertas), corrige, cuenta y explica; con o sin entradas a la vista | `test_estudio_corrige_y_cuenta`, pestaña | respuesta correcta = `Paso.despues` del registro | hecho |
| DL7-09 | Exportar la demostración (§12.4) | `exportar(h, "markdown"/"latex")` | `test_exportar_markdown_y_latex` (escapes de LaTeX) | — | hecho (PDF no: §4) |
| DL7-10 | Integración E0 (§12.1, `digital.simulate`) | `execution/digital2.py`: INPUT (digest `digital-circuit/2`, horizonte), VALUE (circuito), STEP por cambio con `refs` a su causa, RESULT (digest de la traza), 4 CHECK; `reproducir` + `replay` | `test_traza_e0_comprueba_y_se_reproduce`, `test_traza_e0_falla_cerrado_si_la_historia_no_cuadra`, `test_traza_e0_falla_cerrado_si_la_historia_no_repone_la_traza`, `test_traza_e0_error_del_motor` | reproducción desde las entradas: `EQUIVALENT`; las comprobaciones fallan si se falsea la historia | hecho |
| DL7-11 | Circuito ampliado serializable | `circuito_a_json` / `circuito_desde_json` / `circuito_digest` (`digital-circuit/2`) | `test_circuito_ida_y_vuelta` | mismo digest de traza tras la ida y vuelta | hecho |
| DL7-12 | Pestaña «Paso a paso» | `ui/digital_step_view.py` en la página del laboratorio (`logic_analyzer.py`) | `test_pestana_paso_a_paso` (offscreen) | — | hecho |
| DL7-13 | Regla 11 | los tres cronogramas oficiales de Purdue ECE 270, recorridos con `preparar_paso_a_paso` y el estado de `Historia.tabla` (filas `-PASOS`) | `test_dl5_casos_oficiales_con_retardos_riesgos_y_tres_estados` | respuestas oficiales (cronogramas dibujados) | 3 coinciden (mismos ejercicios que las filas `-ONDA`, por otra entrada pública) |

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

## 4. Lo que no cubre (huecos declarados)

- **Otras operaciones de §12.1.** `digital.boolean-simplify` tiene pasos y contrato desde DL-1;
  Karnaugh, Quine-McCluskey y las calculadoras tienen pasos propios en DL-2 y DL-6, pero **no**
  como trazas E0. `digital.truth-table` y `digital.canonical` con explicación fila a fila, y
  `digital.fsm-synthesis` (DL-8), no están hechas.
- **Reproducir animado** con velocidad ajustable y «Muéstrame por qué» en cualquier resultado: no.
- **Resaltado**: el camino causal se marca seleccionando sus elementos en el editor; no hay un
  color propio ni se resalta el subtérmino de una expresión algebraica.
- **Exportar a PDF**: no (Markdown y LaTeX sí).
- **Causas con varios conductores**: la causa es la del conductor que cambió; la resolución se
  explica con los aportes de todos, sin una causa por conductor.
- **Ciclos delta del motor certificado**: esta fase usa el motor ampliado; el E0 de F8-Q
  (`digital.logic-analyzer`, con causalidad delta) sigue como estaba.
- **Tamaño**: el paso a paso admite 20 000 eventos (`MAX_PASOS`) y la traza E0 detalla 512 cambios
  (lo demás, con aviso).
- **Sin CI**: nada de esto está certificado.

## 5. Suite amplia

`QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl*.py tests/test_e0*.py
tests/test_e01*.py tests/test_f8q*.py tests/test_ui.py tests/test_ux_shell.py
tests/test_product_navigation.py -p no:cacheprovider` (19 min 33 s): **2162 passed, 2 xfailed,
2 failed**. Ninguna de las dos fallidas viene de DL-7:

- `test_ux_shell.py::test_theme_pairs_meet_contrast_and_no_stray_hex`: fallaba ya en el commit
  anterior; `ui/digital_onda5.py` (DL-5, segunda vuelta) usaba colores hex fijos. **Arreglado**:
  ahora usa los tokens del tema (`success_ink`, `error_ink`, `accent`).
- `test_e01_explainable_expansion.py::test_e01_z01_identical_across_processes_and_hash_seeds`
  (lanza 4 subprocesos con distintas semillas de hash): repetida sola **pasa**. La salida de la
  ejecución larga se truncó y no sé la causa exacta; una sospecha, no comprobada, es el límite de
  300 s por subproceso con la máquina cargada. No toca código de DL-7.

Después del arreglo, `test_dl5_ui_temporizacion.py`, `test_dl5_tres_estados_editor.py` y las dos
pruebas anteriores: 24 passed.
