# Gate: CI-4 ola 14 — `.param`, bloques de serie, biblioteca con procedencia, informe DOCX/PDF y rendimiento (§7.2, §7.3, §7.8, §7.9, §7.12)

Fecha: 2026-11-03 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.2 («Parámetros», «Jerarquía»),
§7.3, §7.8 («dispositivo fuera de límites tras el OP»), §7.9, §7.12, §21.2.2 (CI-4) ·
Rama: `claude/laughing-darwin-jxez4q` · Commits: `e0aaec4`, `39bc65f`, `b37b0da`,
`896b11a`, `7a8a233` (+ el de documentación).

Parte de la lista de huecos de `GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md` §4.3 («Lo que queda
de §7, por eso CI-4 no se cierra») y trabaja cada uno. **CI-4 no se cierra aquí**: §21.3 (b)
(ejercicios reales) sigue sin material en el repositorio y no se ha ejecutado CI.

## 1. Matriz: ítem → implementación → supuestos → pruebas → evidencia independiente → resultado → hueco

| Ítem de §7 (hueco de §4.3) | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Resultado local | Estado / hueco |
|---|---|---|---|---|---|---|
| §7.2 `.param` globales | `Circuit.parametros` (almacenamiento `*@param`), `circuits/parametros.py` (`fija_parametro`, `reemplaza_parametros`, `desde_linea`/`a_linea`), botón «Parámetros…» | evaluador `spice_expr` (sin `eval`, `Decimal` 50 cifras, lista blanca); nombres sin distinguir mayúsculas; un nombre, un valor | `test_circuits_ci4_parametros.py` (42), `_parametros_ui.py` (4) | ngspice 42 evalúa por su cuenta el netlist exportado (`_parametros_ngspice.py`, 2) | pasan | hecho |
| §7.2 valor por expresión `{Rf/Ri}` | `metadata["expr"]`; `S.set_value` acepta `{…}`; el valor es siempre el evaluado | solo el **valor** de R, C, L, V, I, E, G, H, F, T; unidad base del tipo | idem | idem; recálculo contra `Decimal` escrito a mano (47000/2 + 4700 = 28200) | pasan | hecho; **no** en parámetros de modelo de D/Q/M/J |
| §7.2 `.param` por instancia (`params:`) | `parameters["params"]` del `X`; `entorno_instancia`; `aplanar` evalúa cada instancia con su entorno; doble clic en el bloque | la instancia solo da nombres que la hoja declara; defectos de la hoja evaluables con los globales | idem + UI | fórmula del divisor con `Fraction` en la prueba; ngspice con `.subckt … params:` y tres instancias distintas | pasan | hecho |
| Falla cerrado | `entorno` lanza con todos los motivos; borrar un parámetro en uso dice quién lo usa; `circuits/1` recalcula desde la expresión | — | ciclos, nombre sin definir, reservado, repetido, `sin`, `1/0`, borrar en uso, JSON con `params` roto | mutaciones (§2) | pasan | hecho |
| `circuits/1` | `SchematicDoc.parametros` («params») y `EsquemaEntry.expr`, solo cuando existen | digests de los esquemas sin parámetros, sin cambios | ida y vuelta, digest | — | pasan | hecho |
| SPICE (hueco de CI-5) | exporta `.param`, `{expr}`, `params:`; números en decimal llano (`expr_ngspice`); importa `.param` y expresiones de R/C/L/V/I | I/G/F con el signo del convenio canónico | `test_spice_*` en `_parametros.py` | ngspice 42 | pasan | hecho; **al importar** los `params:` de `.subckt` siguen ignorados con aviso |
| §7.2 bloques de serie | `circuits/bloques_serie.py`: `etapa_ec`, `par_diferencial`, `espejo_corriente`, `sallen_key_pb`; botón «Bloques de serie…»; `anade_a_biblioteca` no pisa una hoja del alumno | **modelos docentes**: Ebers-Moll `Is = 1e-14 A`, `βF = 100`, `βR = 1`, `Vt = kT/q` a 27 °C, sin Early ni capacidades; op-amp ideal; R y C de aula | `test_circuits_ci4_bloques_serie.py` (14), UI (1) | Sallen-Key: `H(jω)` contra la fórmula cerrada en 4 frecuencias (≤ 1e-9 relativo); espejo: `Iout/Iref = β/(β+2)` (≤ 1e-9); par: simetría y cola `α·I/2`; EC: bisección escalar propia (≤ 1e-6); ngspice 42 para EC (con `params:`), espejo y par (≤ 1e-6 relativo) | pasan | hecho; pequeña señal de la EC y del par **no** probada aquí |
| §7.3 biblioteca `circuit-library/1` | `circuits/biblioteca_componentes.py` (`LibItem`, `ComponentLibrary`, `SERIE_AULA`, `componente_de`), migración 025, servicio `importar/exportar_componentes`, botones «Componentes…» e «Importar componentes…» | de serie **solo «Genéricos de aula»** (13 piezas, no físicas); «hoja de datos» exige `datasheet_ref`; JSON importado ≤ 1 MB, ≤ 2000 piezas, campos cerrados | `test_circuits_ci4_biblioteca_componentes.py` (30) | — (la regla se prueba con casos que la violan; no hay oráculo externo de «procedencia») | pasan | hecho; **piezas comerciales con nombre: no** (no hay hojas verificadas en el repositorio y §7.3 prohíbe inventarlas); asistente con banco de caracterización y `.lib` de fabricante: no |
| §7.8 fuera de límites tras el OP | `fuera_de_limites` (Vmax entre pines, Imax de rama o terminal, Pmax absorbida); en «Punto Q…» | límites en `metadata["limits"]` (de la pieza de biblioteca) | idem | `P = V²/R`, `I = V/R` calculados en la prueba; lo no evaluable sale `DRC_LIMITE_NO_COMPROBADO` | pasan | hecho |
| §7.9 informe DOCX | `documents/render_docx.py` (stdlib, bytes deterministas) y `informe_practica_docx` | sin imágenes (el AST no trae los bytes); fórmulas como texto | `test_circuits_ci4_informe_docx_pdf.py` | lo leen **dos** lectores que no son el escritor: `docx_adapter` del repositorio y `python-docx` 1.2 | pasan | hecho; no abierto en Word ni LibreOffice (no están) |
| §7.9 informe PDF | `ui/informe_pdf.py` (`QTextDocument` + `QPdfWriter`, A4); «Exportar…» del informe con filtro Word/PDF | sin `pdflatex`; tipografía de Qt | idem | texto extraído con `pypdf` y tamaño A4 | pasan | hecho |
| §7.12 rendimiento | `ui/schematic.py`: índice por ref (el bucle de pines era O(N²)), cachés por revisión del layout, minimapa en pixmap, nivel de detalle `LOD_U = 10 px` (sin etiquetas ni puntos de pin, sprites, `drawLines`) | medida en `grab()` sin pantalla, software, sin GPU | `test_circuits_ci4_rendimiento.py` (6 de corrección + 2 `perf`) | — (medida propia; ver §3) | ver §3 | **parcial**: 5 000 ≥ 30 fps en todas las medidas; 60 fps a 2 000 en la rejilla del gate, **no estable** en la rejilla densa |

## 2. Pruebas de mutación (a mano, `scratchpad/mut.py`: aplica, ejecuta, restaura)

| Mutación | Detectada |
|---|---|
| la instancia no sustituye los defectos de la hoja | sí |
| `reevalua_componentes` no recalcula | sí |
| signo de la I al exportar / al importar | sí / sí |
| borrar un parámetro en uso sin comprobar | sí |
| `circuits/1` no recalcula desde la expresión | sí |
| números `4k7` sin pasar a decimal para ngspice | sí |
| Sallen-Key con C1 a tierra; espejo mal cableado; base cruzada en el par; `rb2` por `rb1` en la EC | sí ×4 |
| `anade_a_biblioteca` pisa una hoja del alumno | sí |
| «hoja de datos» sin referencia aceptada; umbral de límite al doble; «no comprobado» tomado por cumplido; campos extra en el JSON; V absoluta en vez de entre pines | sí ×5 |
| `recolocar` sin subir la revisión; caché de redes eterna; minimapa sin la colocación en la clave | sí ×3 (la última **sobrevivió** a la primera versión de la prueba, que movía la pieza fuera del contorno; se reescribió) |

20 de 20 detectadas con las pruebas finales. Las mutaciones dicen que las pruebas ven esos
fallos; no que no haya otros.

## 3. Medida de §7.12

`grab()` sin pantalla, 1400×900, rejilla de resistencias, mediana de 9, carga media < 1 en 4
núcleos. «Vista general» es el ajuste a ventana, que en estos tamaños queda en el zoom mínimo
(0,3; `u` = 6 px) con 1 025 (paso 6) o 1 755–2 379 (paso 4) piezas visibles.

| Caso | Antes (esta máquina) | Después |
|---|---|---|
| 2 000, paso 6, vista general | 168 ms | 11,5–14 ms |
| 2 000, paso 6, zoom ×8 | 30 ms | 5 ms |
| 5 000, paso 6, vista general | 320 ms | 13,7–17,5 ms |
| 5 000, paso 6, zoom ×8 | 69 ms | 7,5 ms |
| 2 000, paso 4 (1 755 visibles) | — | 14,2 ms y 21,5 ms en dos pasadas |
| 5 000, paso 4 (2 379 visibles) | — | 19,7–20,2 ms |
| 5 000, durante un arrastre (sin recorte) | — | 26,7–28,5 ms |

Conclusión acotada: con este protocolo, 5 000 piezas quedan por debajo de 33,3 ms (≥ 30 fps)
en todos los casos medidos; 2 000 piezas, por debajo de 16,7 ms en la rejilla del gate pero
**no** de forma estable en la rejilla densa. No es la tasa de una pantalla real con GPU.
La prueba `perf` pasó 15 veces seguidas; en una ejecución anterior el fichero dio un fallo que
no se registró (probablemente la medida de tiempo) y no se ha reproducido.

## 4. Comandos y resultados (locales; CI no consultada)

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q tests/test_circuits_ci4_parametros.py tests/test_circuits_ci4_parametros_ui.py tests/test_circuits_ci4_bloques_serie.py tests/test_circuits_ci4_biblioteca_componentes.py tests/test_circuits_ci4_informe_docx_pdf.py tests/test_circuits_ci4_rendimiento.py
```

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q tests/test_circuits_ci4_parametros_ngspice.py tests/test_circuits_ci4_bloques_serie_ngspice.py
```

* Batería CI-4/CI-5/CI-0/CI-R/persistencia/migración/punto Q (36 ficheros): **835 pasan, 2
  omitidas** antes del último bloque; las de UI, 198 pasan, 2 omitidas tras el de rendimiento.
* Contraste con ngspice 42 (instalado en el contenedor con `apt`): 5 pasan.
* Suite completa sin `slow/perf/external/integration`: ver el resultado anotado en §6.
* Entorno: Python 3.13.18, PySide6 6.11.1, pytest-qt, `libegl1` instalado para que Qt cargue.

## 5. Lo que no se ha probado o no se ha hecho

> **Actualización (2026-11-03, `GATE-CIRCUITS-LAB-CI4-15.md`)**: el asistente con banco, la importación de `.lib`, `.param` en modelos, `params:` al importar, LTspice 26.1.1 y LibreOffice 24.2 quedan hechos o contrastados allí. Siguen sin hacer: piezas comerciales de serie, Word, PSpice, GPU real, §21.3 (b) y CI. La lista de abajo es la de la fecha de este gate.

* Piezas comerciales con nombre en la biblioteca (2N3904, 741…): **no** se incluyen.
* Asistente de nuevo componente con banco de caracterización; importar `.lib`/`.sub` de fabricante.
* `.param` en parámetros de modelo de semiconductores; `params:` al **importar** SPICE.
* Word, LibreOffice, LTspice y PSpice reales: no están en el entorno.
* Rendimiento con pantalla y GPU reales; 60 fps estables a 2 000 piezas densas.
* §21.3 (b) de CI-4: ejercicios reales en la UI; y CI de GitHub.

## 6. Suite completa

Pruebas (locales, 2026-11-03): los 231 ficheros `tests/test_*` de Circuitos, motores eléctricos, esquema, lienzo, documentos, DOCX, arquitectura, migraciones, SPICE y reproducibilidad con `-m 'not slow and not perf and not external and not integration'`: **5 017 pasan, 5 omitidas, 0 fallan** (43 min). La suite completa se lanzó y se detuvo al 21 % (≈3,5 h estimadas) sin fallos hasta ahí: **no** hay resultado de la suite entera ni de CI.
