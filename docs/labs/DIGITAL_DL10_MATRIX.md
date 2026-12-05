# Diseño Digital, fase DL-10 (importar/exportar): matriz de trazabilidad

Fecha: 2026-12-05 (primera vuelta). Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «BLIF, CSV, PLA, VCD, PNG/SVG/PDF, informes;
oráculos externos opcionales».

**Estado: en curso (parcial), sin CI.** En esta vuelta entran los formatos de texto: BLIF
(leer y escribir, con conversión al diseño del editor), PLA de Espresso (leer y escribir) y
la tabla de verdad en CSV (leer; escribir ya existía). Faltan la imagen del esquema
(PNG/SVG/PDF), los informes, los oráculos externos y la pestaña de la interfaz (§4). El
pipeline «Diseño Digital» de GitHub sigue sin arrancar por la facturación de la cuenta: todo
lo de abajo es local.

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando (con `PYTHONPATH=src`, `-p no:cacheprovider`) | Resultado |
|---|---|
| `pytest tests/test_dl10_intercambio.py tests/test_dl10_validacion_oficial.py tests/test_dl_pipeline_lista.py -p no:randomly` | 127 passed (3,7 s) |
| Puerta del catálogo: `pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py tests/test_dl10_validacion_oficial.py` | 491 passed, 10 xfailed (464 en el alcance, 454 coinciden, 10 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, `-n 4`) | 3370 passed, 10 xfailed, 1 warning (27 min; §5) |

## 2. Inventario de alcance → implementación → pruebas

| Elemento | Implementación | Supuestos / dominio | Pruebas | Evidencia independiente | Estado |
|---|---|---|---|---|---|
| BLIF: leer `.model`, `.inputs`, `.outputs`, `.clock`, `.end`, `#`, `\` | `formatos/blif.py` (`leer_blif`) | especificación de Berkeley de 2005; `.input`/`.output` en singular tolerados; E/S deducidas si no se declaran | `test_blif_continuacion_comentarios_y_constantes`, casos oficiales `BLIF-1-SIMPLE` | ejemplos de la especificación (regla 11) | hecho |
| BLIF: `.names` (ON, OFF, constantes) | `Nodo`, `leer_blif`, `evaluar` | cubierta ON **o** OFF (mezclar = error); hasta 16 entradas por puerta | diferencial en todas las combinaciones (`test_blif_importado_coincide_con_el_evaluador_blif`, 180 redes aleatorias), `BLIF-2-SOP/CERO/UNO` | dos evaluadores (cubiertas tal cual frente al simulador del editor) y la respuesta impresa | hecho |
| BLIF: `.latch` re/fe/ah/al, inicial 0/1/2/3, sin reloj | `Latch`; `blif_a_diseno` → DFF/DLATCH | 2 y 3 → «X»; sin tipo o `NIL` → DFF ascendente con reloj nuevo (la especificación deja abierto el reloj global: se avisa); `as` no se admite | `test_latch_sin_reloj_y_tipos`, `BLIF-4-FF`, diferencial secuencial (32 diseños, 18 pasos cada uno) con control negativo (17 de 20 flancos cambiados se notan) | evaluador BLIF paso a paso frente a `evaluar_secuencial` (motor ampliado) | hecho (limitado: ver §3) |
| BLIF: `.subckt` (jerarquía) | `_aplanar` | prefijo `instanciaK/`; tope de 8 niveles y 5000 nodos al aplanar; formales sin conectar = error | `test_blif_subcircuitos_anidados`, `test_blif_limites` (profundidad y explosión exponencial), `BLIF-3-EXDC` | tabla exhaustiva frente a la función a mano | hecho |
| BLIF: `.exdc` | `RedBLIF.exdc` | solo salidas primarias en función de entradas primarias; el diseño no tiene indiferentes: se ignora con aviso al importar | `BLIF-3-EXDC`, `test_exdc_se_ignora_con_aviso` | respuesta impresa | hecho |
| BLIF: comprobaciones (un conductor, nada sin definir, sin ciclos combinacionales) | `_comprobar`, `_orden` | «all feedback loops … through a generic-latch» | `test_blif_falla_cerrado` (22 entradas malas) | — | hecho |
| BLIF: no admitidos (`.gate`, `.mlatch`, `.search`, kiss, tiempos) | `NO_ADMITIDAS` | error explícito | `test_blif_falla_cerrado` | — | fuera (declarado) |
| BLIF → diseño del editor | `application/digital_intercambio.blif_a_diseno` | SOP: NOT por literal (compartido), AND por cubo, OR; árboles de ≤ 8; OFF → NOR/NOT; nombres saneados con aviso; Q realimentado directo → AND(Q, Q) | diferencial exhaustivo (arriba), `test_arbol_para_mas_de_ocho_literales` | evaluador BLIF | hecho |
| Diseño → BLIF | `diseno_a_blif` | puertas → cubiertas; DFF/DLATCH → `.latch`; TFF/JK → `.latch` con su siguiente estado; salidas por un `.names` buffer; entradas que solo son reloj → `.clock` | `test_diseno_blif_diseno_es_equivalente` (100 diseños: miter + evaluador BLIF), `test_secuencial_exportado_sigue_al_simulador`, control negativo `test_equivalencia_detecta_una_puerta_cambiada` | `equivalencia_de_circuitos` y evaluador BLIF | hecho |
| Diseño → BLIF: lo que no se expresa | `diseno_a_blif` | falla cerrado: tres estados, drenador abierto, pull-up, SR, PRE'/CLR', pines sueltos | `test_exportar_falla_cerrado` (5 casos) | — | hecho |
| PLA: leer (`.i .o .ilb .ob .type .phase .p .e`, símbolos 0–4, `~`, `\|`) | `formatos/pla.py` (`leer_pla`) | espresso(5) v2.3; f, fd, fr, fdr, r, dr; ON ∩ OFF y DC ∩ OFF = error; `fdr` sin especificar = error; hasta 16 entradas | `test_pla_semantica_de_cada_tipo` (8), `test_pla_falla_cerrado` (17), `test_pla_limites`, `test_pla_espresso5_ejemplo1_sumador` | tabla de espresso(5) transcrita a mano; suma entera | hecho |
| PLA: escribir (mintérminos o cubos de `espresso`) | `escribir_pla` | `fd` (el ON puede usar indiferentes) o `fr` (sin indiferentes al minimizar, para que la tabla releída sea la misma) | `test_pla_ida_y_vuelta_exacta` (160 tablas), `test_pla_minimizado_es_mas_corto` | ida y vuelta exacta | hecho |
| PLA: `.mv`, `.label`, `.pair`, `.symbolic`, `.kiss` | — | error explícito | `test_pla_falla_cerrado` | — | fuera (declarado) |
| CSV de tabla de verdad: leer | `formatos/tabla_csv.py` (`leer_tabla_csv`) | formato de `TruthTable.to_csv`; filas en cualquier orden (Gray incluido); 2^n filas, cada combinación una vez | `test_csv_ida_y_vuelta_exacta` (60 tablas, en orden binario y Gray), `test_csv_falla_cerrado` (11) | ida y vuelta exacta | hecho |
| CSV: escribir | `TruthTable.to_csv` (existía) | — | (anteriores) | — | hecho (antes de DL-10) |
| VCD | `digital2/vcd.py`, `digital_lab.exportar_vcd` | adelantado en DL-5 | `test_dl5_vcd.py` | ver la matriz de DL-5 | hecho (antes de DL-10) |
| Entradas hostiles | los tres lectores | límites de tamaño, filas, cubos, entradas, nodos, profundidad | `test_texto_hostil_solo_da_errores_de_validacion` (1200 mutaciones de BLIF y PLA válidos y 600 lecturas de texto aleatorio: solo `ValidationError`) | — | hecho (muestras, no exhaustivo) |
| Imagen del esquema (PNG/SVG/PDF) | — | — | — | — | **pendiente** |
| Informes (Markdown/LaTeX/PDF) | — | — | — | — | **pendiente** |
| Oráculos externos opcionales (ABC, Espresso, SIS, Yosys) | — | no están instalados en el entorno | — | — | **pendiente** |
| Pestaña «Importar / Exportar» de la interfaz | — | — | — | — | **pendiente** |
| Logisim `.circ` (decisión D6: «después», DL-10+) | — | — | — | — | **pendiente** (fuera de esta vuelta) |

## 3. Evidencia independiente y sus límites (qué **no** está demostrado)

- Casos oficiales: los 6 ejemplos resueltos de la especificación de BLIF coinciden. Son
  ejemplos de un formato, no exámenes: validan esos seis textos, no el lector entero. De
  espresso(5) no entra ningún caso (sin resultado aparte de la entrada, o multivaluados).
- Diferencial: el evaluador de `formatos/blif.py` y el simulador del editor no comparten
  código, pero los dos los escribimos nosotros y leen la misma especificación. Las redes y
  diseños son aleatorios con semilla fija (hasta 5 entradas y 15 puertas): la coincidencia
  vale para esas instancias.
- **No se ha ejecutado ninguna herramienta externa** (SIS, ABC, Espresso, Yosys): que
  nuestros BLIF y PLA los acepten esas herramientas no está comprobado.
- Secuencial: el paso a paso del BLIF que usa la prueba es un modelo propio (retardo 0, los
  biestables de flanco capturan el valor de antes del instante, latches transparentes sin
  lazos por ellos). Los datos y el reloj nunca cambian en el mismo paso. Las carreras con
  retardo, los lazos por latches transparentes y la semántica del reloj global no se prueban.
- Hostiles: mutaciones aleatorias con semilla fija, no un *fuzzer* guiado por cobertura.

## 4. Pendiente (DL-10)

- Imagen del esquema: SVG (con el mismo dibujo que el lienzo), PNG y PDF.
- Informes del laboratorio (tabla, expresiones, mapas, equivalencia) en Markdown/LaTeX/PDF.
- Oráculos externos opcionales (detección de ABC/Espresso/Yosys y degradación sin ellos).
- Pestaña de la interfaz para importar y exportar.
- CI: el pipeline no arranca (facturación de la cuenta).

## 5. Suite amplia

Orden de `digital.yml` con `QT_QPA_PLATFORM=offscreen PYTHONPATH=src -o addopts="" -n 4`:
**3370 passed, 10 xfailed, 1 warning** en 1635 s (local; no es CI). Los 10 xfailed son las
discrepancias catalogadas; el aviso es el desbordamiento esperado de `numpy` al convertir a
float16 en `test_dl6_ieee754.py`. La suite corrió antes de un último retoque de
`test_exportar_falla_cerrado` (importaciones), que se volvió a ejecutar aparte: 118 passed.
