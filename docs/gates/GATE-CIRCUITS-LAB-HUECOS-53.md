# Gate — Circuitos, ola 53: los huecos que quedaban (2026-11-14)

**Estado: hecha en su alcance, con huecos nombrados (§9).** Local, Linux, Python 3.13, PySide6 6.12, sin pantalla
(`offscreen`). **No es CI**: la CI de GitHub no se ha ejecutado.

Petición: «Haz todos los huecos que quedan». Se tomó como lista la de los gates de las olas 47–52 (lo anotado como
no hecho, sin clasificar o sin verificar). Lo que no se pudo hacer, y por qué, está en §9.

## 1. Qué se hizo

| # | Hueco | Antes | Ahora | Pruebas |
|---|---|---|---|---|
| 1 | MP4 de la animación (§6.12, opcional) | no hecho | **hecho** con `ffmpeg` externo | `test_circuits_ci7_ola53_exporta_mp4.py` (20) |
| 2 | Etiquetas sin solapar con *halo* (§6.9) | no hecho | **hecho** (voraz + exhaustivo en grupos pequeños) | `test_circuits_ci7_ola53_etiquetas_sin_solape.py` (29) |
| 3 | Cruce con salto (§6.9, opcional) | sin clasificar | **hecho**, apagado por defecto | `test_circuits_ci7_ola53_saltos_en_cruces.py` (14) |
| 4 | `Quantity.format(figures)` ignoraba `figures` | anotado | **corregido** (el valor por defecto sigue exacto) | `test_circuits_quantity_format_cifras.py` (19) |
| 5 | Violación de segmento al cerrar (previa a la ola 50) | sin investigar | **causa hallada y corregida** | `test_circuits_ola53_portapapeles_al_salir.py` (5) |
| 6 | La comparación `M0 \| Mx` seguía al último paso | anotado | **sigue al paso actual** | `test_circuits_ci7_ola50_lado_a_lado.py` (+5, 106) |
| 7 | Pan arrastrando en la comparación | sin probar | **probado** en los dos sentidos | ídem |
| 8 | Optimizador (§8.7.1) | con código, sin verificar | **verificado** con `fc` (el caso del spec) | `test_circuits_ola53_optimizador.py` (8) |
| 9 | Correlación `LOT`/`DEV` (§7.5) | con código, sin verificar | **verificado** lo que faltaba | `test_circuits_ola53_lot_dev.py` (7) |
| 10 | Tabla de materiales editable (Varshni, §9) | con código, sin verificar | **verificado** | `test_circuits_ola53_tabla_materiales.py` (6) |
| 11 | 2-3 cifras por defecto y forma exacta (§5.2.4) | sin clasificar | **hecho en el panel de cálculos** | `test_circuits_ola53_cifras_y_forma_exacta.py` (19) |
| 12 | BJT: modelo T, `ro` con VA, `rbb′` (§9.4.2) | sin código en el dibujo | **hecho** | `test_circuits_ola53_bjt_pequena_senal_opcionales.py` (17) |
| 13 | β(IC) con caída a alta inyección (§9.4.1) | sin clasificar | **hecho** en `calc_bjt_q` | `test_circuits_ola53_beta_ic.py` (15) |
| 14 | TR-SS-7 «simplificar opcional» (§6.6.2) | sin clasificar | **en parte**: serie/paralelo sí; Miller y reflexión no | `test_circuits_ola53_tr_ss_7.py` (8) |

## 2. Detalle y oráculos

### 2.1 MP4 (`ui/exporta_pasos.py`)

- H.264 `yuv420p` a 25 fps. Cada paso se repite los fotogramas que cubren su duración (mínimo uno), así que la
  duración queda redondeada a 40 ms. Se escribe en un `.parcial.mp4` y se renombra al acabar: un fallo no deja un
  fichero a medias ni rompe uno anterior.
- Sin `ffmpeg` falla con un mensaje claro y no escribe nada. Tamaños impares se rehúsan (`yuv420p` los exige pares).
- **Oráculos**: un lector propio de cajas ISO BMFF (sin `ffmpeg`) para códec, tamaño y la duración de cada
  fotograma; con `sin_perdida=True` (`libx264rgb -qp 0`) cada fotograma decodificado es **idéntico** al paso dibujado
  aparte. El decodificador es también `ffmpeg`: independiente del código de esta ola, no del códec.
- **Defectos propios cazados al probarlo**: los bytes de un fotograma se leían de una `QImage` temporal ya liberada
  (basura en la primera fila), y una tubería rota con `ffmpeg` daba `BrokenPipeError` en vez del error de `ffmpeg`.
- Mutaciones: 14/14 detectadas.

### 2.2 Etiquetas sin solapar (`ui/canvas/etiquetas.py`, `SchematicView._pinta_etiquetas`)

- Cada pieza pide sitio para «referencia + valor» con 5 o 6 candidatas; la primera es la de siempre, así que si no
  choca nada el dibujo no cambia. Obstáculos: el cuerpo de cada pieza y los nombres de red. Coste: área solapada más
  la que se sale de la vista.
- Método: voraz, repasos hasta que nada se mueve (cada movimiento baja estrictamente el solape total, así que acaba),
  y después búsqueda **exhaustiva** en cada grupo de etiquetas que interactúan, si queda solape y el grupo tiene a lo
  sumo 4096 combinaciones. Índice por celdas para no comparar todo contra todo.
- El texto se pinta con `drawText` (sigue siendo texto en el SVG y el PDF) sobre un trazo de papel (el *halo*).
- **Oráculos**: áreas con `QRectF.intersected` de Qt; un voraz ingenuo escrito en la prueba (sin índice) debe elegir
  lo mismo; en casos pequeños, el resultado iguala el **mínimo por fuerza bruta**. Medido al escribirlo: sin la
  búsqueda exhaustiva, el voraz no daba con el cero en 44 de 300 casos que lo tenían.
- **Tiempo** (sin pantalla, este contenedor): con 400 etiquetas apretadas en 1600×1000, un pintado pasa de 646 ms a
  unos 1030 ms; un repintado de lo mismo (pasar el ratón) usa la caché y queda igual que antes (107 frente a 109 ms
  con 2000 piezas). Ya antes de esta ola ese caso no cumplía los 60 fps de §19.
- Mutaciones: 24/26; las 2 vivas son equivalentes (`w >= 0` frente a `w > 0` da el mismo producto; `max` de
  `(−c, −i)` es el `min` de `(c, i)`).

### 2.3 Saltos en los cruces (`ui/canvas/cruces.py`)

- Un cruce es un punto interior a un tramo horizontal de una red y a uno vertical de **otra**. Una T, un extremo, la
  misma red o dos tramos paralelos encima no lo son. El horizontal salta por encima: hueco de papel y medio círculo.
- Casilla «Saltos en cruces» en la página Transformar (no es una capa: L0–L12 son las de §6.8.1); se aplica al
  lienzo, a la comparación y a lo exportado.
- **Oráculo**: una red de puntos de media rejilla, sin intervalos ni barrido (600 casos aleatorios), y píxeles.

### 2.4 `Quantity.format(figures)` (`domain/circuits/units.py`)

- `figures=None` (por defecto) escribe el valor guardado, como antes; `figures=N` redondea a N cifras (mitad hacia
  arriba). Ninguna de las ~40 llamadas pasaba `figures`, así que ninguna salida cambia.
- **Visto y sin cambiar**: `normalize()` usa la precisión del contexto, así que con más de 28 cifras guardadas
  `format()` ya recortaba a 28. Es solo la vista; hay una prueba que fija ese comportamiento.
- Oráculo: redondeo con enteros propio (4000 casos).

### 2.5 La violación de segmento al cerrar

- **Causa**: `test_portapapeles` (ola 30) dejaba en el portapapeles de Qt un `QMimeData` creado desde Python; al
  cerrar el intérprete, Qt lo destruía con Python ya desmontado. Con ese fichero solo: 139 en 4 de 4 vueltas; con el
  arreglo, 0 en 6 de 6. Reproducido sin pytest con cuatro líneas: un `QMimeData` de Python en el portapapeles,
  y salir.
- **También en la aplicación**: copiar una gráfica («Copiar al portapapeles») y cerrar daba 139 (plataformas
  `offscreen` y `minimal`). Arreglo en `ui/plot.py`: al salir del bucle (`aboutToQuit`), si el portapapeles aún tiene
  lo copiado allí, se vuelve a poner **solo la imagen** con `setImage` (dato creado por Qt). Se pierde el texto CSV de
  esa copia al cerrar; la imagen queda. Si otra aplicación copió algo después, no se toca.
- **No cubierto**: salir sin bucle de eventos (un guion, las pruebas): sigue fallando; por eso la prueba vacía el
  portapapeles a mano. **No probado en X11, Windows ni macOS**: instalar `libxcb-cursor0` para probar X11 bajo Xvfb lo
  denegó el clasificador de permisos de la sesión, y no se intentó por otro camino.
- Otras pruebas que usan el portapapeles de otros laboratorios (`test_mathlab_ui.py`…) usan `setText`, que no falla
  (comprobado en el guion mínimo). No se han tocado.
- Antes de encontrarlo, la búsqueda por cuartos sí tropezó con un fallo intermitente sin explicar: una vez,
  `test_tamanos_impares_se_rehusan[alto]` falló con las cuatro baterías corriendo a la vez; no se repitió en 16
  vueltas. Probable choque de `tmp_path` entre procesos de pytest; no demostrado.

### 2.6 La comparación `M0 | Mx`

- La derecha muestra el paso actual de la página (en el paso 0, el último, para que haya algo que comparar) y la
  correspondencia de los pasos hasta él. El título dice «paso i de n». Cambiar de paso no mueve la vista.
- Pan arrastrando con el botón central, en los dos lienzos: sincronizado (antes solo se probaba la rueda).

### 2.7 Verificación de opcionales con código

- **Optimizador**: `|fc − f_obj|` con la `fc` del motor de alterna (`metricas.fc`), uno y dos parámetros, objetivo
  inalcanzable y entradas malas. Oráculo: la fórmula de la RC. Observación: `metricas.fc` es el cruce a −3,000 dB
  (lo que dice §8.6), no el de media potencia (−3,0103 dB): en una RC queda un 0,24 % por debajo de `1/(2πRC)`.
  Se deja así; la prueba usa la misma definición.
- **LOT/DEV**: grupos distintos independientes, cotas exactas con la ley uniforme (el LOT se cancela en la
  diferencia), `dev = 0` da piezas iguales, mezcla con variables independientes. Estadístico (Fisher 99 %) y con
  semillas fijas: evidencia, no demostración.
- **Tabla de materiales**: una tabla propia manda (contra la fórmula en coma flotante) y la de Sze no cambia.

### 2.8 §5.2.4: cifras y forma exacta (`application/ci9_lab.py`, `ui/ci9_lab.py`)

- La tabla del panel de cálculos enseña 3 cifras por defecto (selector 2, 3 o todas), con `≈` si redondea; el valor
  completo queda en el tooltip de la celda. La casilla «Forma exacta» añade `(= p/q)` cuando el valor es un racional
  no entero. `CalculoView.filas` no cambia (sigue completo).
- **Cambio de una prueba existente**: `test_el_boton_de_ruido_analiza_el_circuito_guardado` leía la celda como
  número; ahora lee el tooltip.
- **Alcance**: solo ese panel. El resto de vistas de resultados no cambia.

### 2.9 BJT en pequeña señal (`circuits/dibujo.py`)

- `modelo_bjt="T"`: `re = α/gm` de base a emisor y `gm·v_be` de colector a base. Es el mismo circuito visto desde
  fuera: pasa la misma comprobación en alterna y da los mismos fasores en todos los nudos.
- `va={"Q1": "50 V"}`: `ro = VA/IC` entre colector y emisor; `rbb={"Q1": "200 ohm"}`: `rbb′` en serie con la base.
  Van como opciones de la transformación porque el Ebers-Moll del motor exige sus siete parámetros y rehúsa el
  circuito si la pieza trae otro. El punto Q es el del motor, **sin Early**; `ro` se añade después, como en los libros.
  Con `ro` o `rbb′` la comprobación en alterna se hace sobre el incremental **sin** ellos, y las hipótesis del paso lo
  dicen.
- Diálogo de la página: modelo, VA y `rbb′` por cada BJT.
- **Oráculo**: la ganancia analítica de un emisor común, `−gm·(RC ∥ ro)·rπ/(rπ + rbb′)`, contra el motor de alterna
  sobre el incremental.

### 2.10 β(IC) por tabla (`circuits/calc_dispositivos.py`)

- `calc_bjt_q(..., beta_ic="1 mA: 100, 10 mA: 120, 100 mA: 60")`: β lineal en log IC entre puntos y el extremo fuera
  (con aviso). El punto Q es un punto fijo `IC = IC_Q(β(IC))`: se muestrea en 400 puntos por tramo y se biseca cada
  cambio de signo; **si hay más de un punto Q se rehúsa**. Dos raíces entre dos muestras seguidas no se verían.
- Oráculos: el punto fijo comprobado con `math` en coma flotante; una tabla plana igual que β constante; el
  Ebers-Moll del motor con esa β (sello).

### 2.11 TR-SS-7, en parte

- `simplificar=True` en pequeña señal: asocia R en paralelo y en serie, una por paso, con su regla (`TR-SS-7-P`,
  `TR-SS-7-S`) y su correspondencia (colectiva). Un nudo a tierra de alterna cuenta como tierra (sale `R1 ∥ R2` de la
  base). No se asocian las piezas del modelo del dispositivo (`rπ`, `ro`…). La serie solo quita nudos que en el
  original no tocaban más que resistencias, no de control y no pedidos en `conserva`.
- Una fuente anulada que queda sola en su nudo se quita en el mismo paso (si no, el MNA de alterna lo daba por
  singular; cazado al probar).
- **Miller y la reflexión de impedancias no se hacen**: son aproximaciones que cambian el circuito y necesitan otra
  forma de comprobarlas.
- Oráculos: los fasores de los nudos que quedan, iguales con y sin simplificar; la ganancia contra la fórmula.

## 3. Mutaciones (copia aparte del árbol)

| Pieza | Detectadas |
|---|---|
| MP4 | 14/14 |
| Etiquetas y `Quantity.format` | 24/26 (2 equivalentes) |
| BJT, TR-SS-7, β(IC), §5.2.4, cruces | 28/28 |

## 4. Clasificación del resto del inventario de opcionales

Las filas de `GATE-CIRCUITS-LAB-OPCIONALES-47-49.md` §5 que no estaban hechas:

| Línea de `CIRCUITS_LAB.md` | Opcional | Ahora |
|---|---|---|
| 2557 | `LOT`/`DEV` | verificado (ola 53) |
| 2767 | optimizador | verificado (ola 53) |
| 3002, 3007 | Varshni, Caughey-Thomas | ya probados contra `mpmath` y Sze; tabla editable verificada (ola 53) |
| 2049, 2062 | fantasmas | ya probados: los cuatro `how` (`open`, `short`, `zeroed`, `replaced`) en `test_circuits_ci3_ola6.py` |
| 1813 | E12/E24 en el diseño de filtros | ya probado con un caso a mano (`test_circuits_sintesis_series_e.py`) |
| 4830 | trampas didácticas | **bloqueado**: son del generador de ejercicios de §15.3 (CI-13, sin empezar). Los «trampa» del código son avisos de cálculo, otra cosa |
| 2977, 3083, 3089 | Early, `rbb′`, `ro` con VA | hecho en el dibujo (ola 53); el motor sigue sin Early |
| 3072 | β(IC) con caída (tabla) | hecho en `calc_bjt_q` (ola 53) |
| 2300 | cruce con salto | hecho (ola 53) |
| 3666, 4699 | signo de la ganancia; cifras significativas al corregir | **bloqueado**: son del corrector de §10.24 (CI-13, sin empezar) |
| 1062 | diodos y zener en el transitorio | ya hecho en CI-2 (`transitorio_general.py`, con ruptura del zener) |
| 1224 | «forma exacta» opcional | hecho en el panel de cálculos (ola 53) |
| 2140 | TR-SS-7 | en parte (ola 53): sin Miller ni reflexión |
| 2444 | MP4 | hecho (ola 53) |

## 5. Comandos (local, no CI)

```text
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider \
  tests/test_circuits_ci7_ola53_exporta_mp4.py tests/test_circuits_ci7_ola53_etiquetas_sin_solape.py \
  tests/test_circuits_ci7_ola53_saltos_en_cruces.py tests/test_circuits_quantity_format_cifras.py \
  tests/test_circuits_ola53_portapapeles_al_salir.py tests/test_circuits_ola53_optimizador.py \
  tests/test_circuits_ola53_lot_dev.py tests/test_circuits_ola53_tabla_materiales.py \
  tests/test_circuits_ola53_cifras_y_forma_exacta.py tests/test_circuits_ola53_bjt_pequena_senal_opcionales.py \
  tests/test_circuits_ola53_beta_ic.py tests/test_circuits_ola53_tr_ss_7.py tests/test_circuits_ci7_ola50_lado_a_lado.py
# 167 nuevas + las 106 de la ola 50
```

Batería de regresión: ver §6.

## 6. Batería de regresión (local, no CI)

Los 429 ficheros: todos los `tests/test_circuits*.py` más los `tests/test_*.py` que tocan lo cambiado (`ui.plot`,
`ci9_lab`, `Quantity`, `schematic`, `exporta_pasos`, `dibujo`, `calc_dispositivos`, `sim_parametrico`, `sim_mc`,
`fisica_semiconductores`). Cuatro trozos en paralelo, `-m "not slow and not perf and not external"`, sobre `601fb73`:

- **10 793 pasan, 1 falla, 118 saltadas** (2594 + 2929 + 2700 + 2570); salidas 0, 1, 0, 0. **Ninguna violación de
  segmento al cerrar** (antes, el trozo con `test_circuits_ci7_ola30_exportar.py` salía con 139).
- **El fallo**: `test_circuits_ci7_ola39_enlace.py::test_resalta_red_del_esquema`. **Defecto propio**: el halo hecho
  con `QPainterPath.addText` + `strokePath` dejaba el primer pintado de un glifo distinto de los siguientes (dos
  píxeles en «1 µF»), y esa prueba compara imágenes. Ahora el halo es el mismo `drawText` en color papel, corrido en 8
  direcciones; prueba nueva `test_dos_pintados_seguidos_salen_iguales`.
- **Tras el arreglo** (`6daf239`), los 41 ficheros que pintan o comparan el esquema: **1011 pasan, 0 fallan, 2
  saltadas**, las cuatro salidas 0. Los otros 388 ficheros no se repitieron.

## 7. Lo que no se ha demostrado

- La CI de GitHub; la suite completa fuera de los ficheros de §6; las marcas `slow`, `perf` y `external`.
- El aspecto en una pantalla real (etiquetas, halo, saltos, MP4 en un reproductor).
- El arreglo del portapapeles en X11, Windows y macOS.
- Que el voraz de etiquetas dé el óptimo en grupos de más de 4096 combinaciones.

## 8. Huecos que quedan (nombrados)

- **LTspice**: transistores, fuente de corriente y otros símbolos siguen rehusados. No hay una copia fiable de la
  geometría de sus `.asy` (en los corpus descargados no está `npn.asy`, y un `.asc` con `nmos4` no trae netlist con la
  que contrastar). No se escribe de memoria: un pin mal puesto daría un circuito importado mal sin aviso.
- **Falstad/CircuitJS**: transistores, AO, MOSFET, lógica y el formato XML siguen rehusados. Sin poder ejecutar
  CircuitJS como oráculo (el clasificador denegó compilar o ejecutar ese código descargado), cada nuevo elemento
  dependería solo de leer su código.
- **TR-SS-7**: Miller y reflexión de impedancias.
- **CI-13**: trampas del generador y corrector con signo y cifras (§10.24, §15.3).
- **§5.2.4** solo en el panel de cálculos.
- **Salir sin bucle de eventos** con un dato del portapapeles: sigue fallando (Qt/PySide).
