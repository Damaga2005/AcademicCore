# GATE-CIRCUITS-LAB-CI4-17 — Pintado del lienzo optimizado (§7.12) y decisiones de cierre de CI-4

Fecha: 2026-11-05. Sigue a `GATE-CIRCUITS-LAB-CI4-16.md` §5 (§7.12 **no cumple** en la pantalla
real del usuario: 37,5 ms con 2 000 piezas y 42,5 ms con 5 000). Entorno de esta medida:
contenedor Linux, Intel Xeon a 2,1 GHz (4 CPU), Python 3.13.18, PySide6 6.11.1,
`QT_QPA_PLATFORM=offscreen` (pintado ráster en CPU, sin pantalla ni GPU).

**CI-4 sigue sin cerrarse formalmente.** §7.12 se midió en la pantalla real del usuario y queda
**aceptado con desviación** (2 000 piezas por debajo de 60 fps; §10). Falta la CI de GitHub, que no
se ha ejecutado.

## 1. Decisiones del usuario (2026-11-05)

| Pregunta | Decisión | Efecto |
|---|---|---|
| §21.3 (b) en CI-4: `CI0-CI5-CIERRE` dice «n/a», `CI4-16` dice «falta» | **n/a**: CI-4 es una fase de editor sin asignatura propia que reproducir, igual que CI-3 | Se corrige la fila CI-4 de §21.2.2. `CI4-16` no se reescribe (es histórico) |
| §7.12: 37,5/42,5 ms frente a 16,7/33,3 ms | **Optimizar primero**; no se rebaja el presupuesto | §2 y §3 de este gate. Los umbrales de las pruebas no cambian |
| §7.3: piezas comerciales con nombre (2N3904, 741…) sin hojas de datos con licencia en el repositorio | **Exclusión declarada** | Quedan fuera de CI-4 con su motivo (licencia; §7.3 prohíbe inventar parámetros). El usuario puede importar los `.lib` de su fabricante, que ya está hecho (`importa_lib.py`, CI4-15) |

## 2. Qué se cambió

El perfil de CI4-16 daba unos 25 ms de Python por cuadro dentro de `paintEvent`. Ese tiempo es
trabajo repetido pieza a pieza y red a red en cada cuadro aunque no haya cambiado nada. Lo que se
quitó es solo de la vista general (`u < LOD_U`); la vista de detalle no cambia.

| Cambio | Dónde | Por qué da el mismo dibujo |
|---|---|---|
| Cables normales precalculados por escala (`_lineas_vista_general`), en px sin el pan, pintados con `translate(pan)` | `ui/schematic.py` | `gx·u` trasladado por el pan da el mismo `gx·u + pan` en coma flotante que `to_px` |
| Sin red bajo el cursor, todos los cables normales van de una vez y solo se recorren tierra y buses | ídem | El cable de una red no sale de la caja de sus pines, así que lo que antes se descartaba por estar fuera de la vista lo recorta ahora el pintor. Con red caliente se usa el camino de antes |
| Piezas sin selección, resalte, animación ni bloque: el sprite de tinta sin más cálculo (`_piezas_vista` cacheado con los pines) | ídem | Es el mismo sprite en el mismo punto (`(x·u + pan) − w/2`) |
| Puntos de pin: a esta escala solo se recorren el pin bajo el cursor y el del cable a medias (si son a la vez los dos, se recorre todo) | ídem | Los demás pines ya no se pintaban a esta escala |
| Sprite de tierra pedido una vez por cuadro; contorno del minimapa cacheado con los pines | ídem | Mismo valor |
| `SpatialIndex.extent()` (unión cacheada) y `query_set()` (las claves de `query` como conjunto, sin ordenar y sin comprobar las celdas interiores) | `ui/canvas/spatial.py` | Si todo el índice cabe en la vista, el culling no tiene nada que quitar. Toda caja que toca una celda interior corta a la consulta |

**Defecto previo hallado y corregido:** `recolocar` no movía la pieza en el índice espacial. Una
pieza traída desde fuera de la vista no se pintaba en su sitio nuevo (el culling la buscaba en el
viejo) y el clic sobre ella no la encontraba. Ahora `recolocar` llama a `_index.move`. La prueba de
regresión es `test_recolocar_mueve_la_pieza_en_el_indice`, que falla con el código anterior.

**Oráculo de las pruebas:** `SchematicView._ATAJOS_712 = False` pinta por el camino general de
antes (red a red con `to_px`, pieza a pieza y `query` ordenado). Las pruebas exigen la misma imagen
píxel a píxel por los dos caminos.

## 3. Evidencia

### 3.1 Tiempos en este contenedor (no son los de la pantalla del usuario)

Mediana de `grab()` a 1400×900 con el circuito de la prueba de §7.12 (`_rejilla`, `fit=True`):

| Piezas | Antes | Después | Mejora | Presupuesto |
|---|---|---|---|---|
| 2 000 | 15,5–15,9 ms | 5,5–5,8 ms (una tanda dio 8,6) | ×2,7–2,8 | 16,7 ms |
| 5 000 | 17,5–17,7 ms | 6,6–6,9 ms | ×2,6 | 33,3 ms |

Comandos: `pytest -m perf tests/test_circuits_ci4_rendimiento.py -s` (la prueba
`test_pintado_completo_dentro_de_presupuesto`, que imprime la mediana) y un guion de panorámica de
±3 px fuera del repositorio.

**Estimación, no medida:** si la máquina del usuario escala igual (×2,6–2,8), quedaría en unos
13,6 ms con 2 000 piezas y unos 16,5 ms con 5 000, dentro del presupuesto. Eso es una suposición:
la proporción entre Python y llamadas a Qt puede ser otra en Windows. Hasta medirlo allí, §7.12
**no está verificado**.

### 3.2 El dibujo no cambia

| Comprobación | Resultado |
|---|---|
| 24 imágenes de referencia pintadas **antes** del cambio: rejilla de 2 000 y 5 000 en vista general, desplazada, con selección y con cursor; circuito con buses, tierra, giros y espejo a zoom 0,3/0,5/1/2 con bus caliente, red caliente y selección | 24/24 idénticas píxel a píxel después |
| `test_atajos_dan_la_misma_imagen_que_el_camino_general`: 10 escenarios (reposo, selección, resaltes de los cuatro tipos y uno vacío, animación a medias, red caliente, bus caliente, tierra bajo el cursor, cable a medias, solo cable, dos pines de una red con nombre) × 3 zooms/pan | 30/30 pasan |
| `test_atajos_con_la_rejilla_de_la_medida` (2 000 piezas, desplazada) | pasa |
| `test_cachés_de_pintado_no_cambian_el_dibujo` (cachés llenas a otra escala, luego desplazar, cursor, selección y mover; contra un lienzo nuevo) y `..._con_otro_circuito` | pasan |
| `test_query_set_es_query_sin_orden`: 300 consultas sobre 400 cajas, con bordes exactos de celda, contra la fuerza bruta | pasa |
| `test_extent_se_renueva`, `test_culling_solo_se_salta_cuando_todo_cabe` | pasan |

### 3.3 Mutaciones (a mano: aplicar, ejecutar, restaurar)

Un guion aplica cada mutación, ejecuta `test_circuits_ci4_rendimiento.py`, `test_circuits_ci3_ui.py`
y `test_circuits_ci3_ui_ola3.py`, y restaura el fuente. Al final se comprueba que los fuentes
coinciden con la copia previa, y coinciden.

19 mutaciones:
- sin el arreglo de `recolocar`;
- `query_set` con las celdas interiores mal acotadas, o con el borde sin comprobar;
- `extent` sin invalidar al insertar o al quitar;
- contención en x sin y;
- caché de líneas sin escala, o sin geometría;
- lote total con red caliente;
- camino rápido que ignora selección, resaltes o animación;
- pan cruzado y medio sprite de más en la tierra;
- medio sprite truncado en las piezas;
- traslación desplazada medio píxel;
- caché de piezas sin clave;
- atajo de pines con dos pines vivos;
- caché del contorno sin pines.

Primera tanda: **8 vivas**. El oráculo de entonces era un lienzo nuevo con los mismos atajos, que
no ve un error común a los dos. Se añadieron el camino general como oráculo, más escenarios y
pruebas de `extent` y del culling. Segunda tanda: 4 vivas (tierra sin oráculo, caché de piezas con
un segundo circuito que se ve igual reflejado, orden de dos pines vivos). Se pasó la tierra al
oráculo, se cambió el segundo circuito por condensadores y bobinas giradas y se añadió el escenario
de dos pines de la misma red. Tercera tanda: **0 vivas de 19**.

Límite: las mutaciones son a mano y en número finito. Que una muera prueba que las pruebas la ven,
no que no haya otros defectos.

### 3.4 Pruebas ejecutadas (locales; CI no ejecutada)

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen pytest -o addopts="" tests/test_circuits_ci4_rendimiento.py` | 47 pasan, 2 omitidas (las de pantalla real: sin pantalla aquí) |
| `QT_QPA_PLATFORM=offscreen pytest -o addopts="" -m "not slow and not external and not integration"` sobre los 34 ficheros que usan el lienzo, el esquema o el índice espacial, o son de CI-4 o de la UI de CI-3 | 585 pasan, 2 omitidas, 0 fallan |
| `ruff check` de los tres ficheros tocados | ningún aviso nuevo (los 18 que quedan ya estaban antes) |

No se ejecutó la suite completa ni la CI de GitHub, por indicación del usuario.

## 4. Matriz CI-4 tras este gate

| Ítem de §7 | Estado | Evidencia o motivo |
|---|---|---|
| §7.12 rendimiento, 2 000 a 60 fps y 5 000 a ≥ 30 fps | **Optimizado; pendiente de medir en la pantalla real** | §3.1. Aquí cumple, pero eso ya pasaba antes del cambio. La medida que cuenta es la de CI4-16 en la máquina del usuario |
| §7.3 piezas comerciales con nombre | **Excluido** (decisión del usuario, §1) | Licencia: no hay hojas verificadas redistribuibles. Hay alternativa con `.lib` de fabricante y procedencia (CI4-15) |
| §21.3 (b) | **n/a** (decisión del usuario, §1) | Fase de editor, como CI-3 |
| §7.8 «τ ≪ paso», elementos de §7.2 sin motor, galería, importar desde imagen, autoguardado | De otras fases o excluidos | `CI0-CI5-CIERRE` §4.3 (CI-6, CI-9, CI-11, CI-13, D14, CI-15) |
| CI de GitHub | **No ejecutada** | — |

## 5. Para cerrar CI-4

1. En la máquina del usuario, con pantalla:
   `QT_QPA_PLATFORM=windows pytest -o addopts="" -n 0 -m perf tests/test_circuits_ci4_rendimiento.py -s`.
   Las dos pruebas `test_pintado_en_pantalla_real` tienen que pasar (mediana ≤ 16,7 ms con 2 000
   piezas y ≤ 33,3 ms con 5 000). Si no pasan, §7.12 sigue sin cumplirse y CI-4 sigue abierta.
   *Actualizado el 2026-11-06 (§10):* no pasan de forma estable con 2 000 piezas; el usuario acepta
   la desviación y este punto queda resuelto como **aceptado con desviación**.
2. La CI de GitHub en verde para la rama.

## 6. Lo que no está probado

- §7.12 en una pantalla real después de la optimización; la cifra de §3.1 es de un contenedor sin pantalla.
- La vista de detalle (`u ≥ LOD_U`) no se ha optimizado. Sus tiempos con muchas piezas a la vez a
  la vista no se han medido.
- Un circuito de 2 000 piezas con todas seleccionadas, o con una animación en curso, va por el
  camino general, que tiene el coste de antes.
- Otras GPU, pantallas, sistemas y versiones de Qt.

## 7. Segunda iteración (2026-11-05): medida del usuario y escala de pantalla

### 7.1 Medida del usuario con `b464012`

En su máquina (Windows, `QT_QPA_PLATFORM=windows`, `-m perf`): **4 fallan**.

| Prueba | Piezas | Antes (`main`, medido hoy por el usuario) | `b464012` | Tope |
|---|---|---|---|---|
| `test_pintado_en_pantalla_real` | 2 000 | — | 29,7 ms | 16,7 ms |
| `test_pintado_en_pantalla_real` | 5 000 | 105,2 ms | 34,7 ms | 33,3 ms |
| `test_pintado_completo_dentro_de_presupuesto` | 2 000 | 99,7 ms | 28,9 ms | 16,7 ms |
| `test_pintado_completo_dentro_de_presupuesto` | 5 000 | 119,0 ms | 73,3 ms | 33,3 ms |

Sus «antes» de hoy son unas 2,5 veces los de `CI4-16` en la misma máquina (37,5/42,5 ms), así que
las condiciones de hoy no son las de aquel día (no sé cuáles cambiaron). La estimación de §3.1
(«unos 13,6 ms») **era falsa**: suponía que su máquina escalaba como este contenedor.

### 7.2 Causa encontrada: la escala de pantalla

En su máquina, el cuadro de 2 000 piezas tardaba unas cinco veces lo de aquí, cuando antes era unas
2,5. Con 2560×1440, Windows suele tener la escala al 125 o al 150 %, y la hipótesis era que esa
escala pesaba. Se reprodujo aquí con `QT_SCALE_FACTOR` (mismo código, `b464012`):

| Escala | 2 000 piezas | 5 000 piezas |
|---|---|---|
| 100 % | 5,6 ms | 6,7 ms |
| 125 % | 10,0 ms | 11,8 ms |
| 150 % | 13,3 ms | 14,3 ms |
| 200 % | 20,4 ms | 28,1 ms |

El perfil al 150 % pone `drawPixmap` en 6,3 ms por cuadro (1,6 ms al 100 %). Una prueba aislada lo
confirma: con escala, el pintor del widget lleva la escala en su matriz y **cada** `drawPixmap` toma
el camino transformado de Qt, tenga el sprite la resolución que tenga (2 000 sprites: 22 ms al 150 %
frente a 6,5 ms al 100 %). Con la matriz total en la identidad (`setWorldTransform(1/dpr)`), el
mismo dibujo cuesta 4 ms a cualquier escala.

**Sin confirmar:** la escala de la pantalla del usuario. Las dos pruebas `perf` imprimen ahora
`escala …` para que su próxima medida lo diga.

### 7.3 Qué se cambió

| Cambio | Efecto en el dibujo |
|---|---|
| Los sprites se pintan a la resolución real de la pantalla (`_pixmap_de_sprite`, `devicePixelRatio`) y su clave de caché lleva la escala | Al 100 %, ninguno (24/24 imágenes idénticas a las de antes de todo el trabajo). Con escala, el símbolo sale nítido en vez de reescalado, en los dos caminos |
| Las piezas normales y los símbolos de tierra, con escala, se pintan en px físicos con la escala deshecha (`_deshaz_escala`, `_sprite_fisico`). Cada racha de piezas normales seguidas se pinta así y se restaura antes de una pieza especial: el orden de pintado no cambia | La posición se calcula con las mismas operaciones y en el mismo orden que el pintor con su escala (`(punto lógico − medio) · dpr`): muchas caen justo en ,5 y el orden decide el redondeo |
| Probado y descartado: un búfer físico compuesto con un `drawImage` | Componerlo (2,2 ms por búfer) y limpiarlo (0,7 ms) se comía lo ganado |

Tiempos aquí (mediana de tres rondas, alternando versiones; contenedor sin pantalla):

| Escala | Piezas | `b464012` | Ahora |
|---|---|---|---|
| 100 % | 2 000 | 5,6 ms | 6,2 ms (5,2–7,2; ruido) |
| 100 % | 5 000 | 6,7 ms | 6,7 ms |
| 125 % | 2 000 | 10,0 ms | 6,4 ms |
| 125 % | 5 000 | 11,8 ms | 7,8 ms |
| 150 % | 2 000 | 13,3 ms | 7,0 ms |
| 150 % | 5 000 | 14,3 ms | 8,5 ms |
| 200 % | 2 000 | 20,4 ms | 11,5 ms |
| 200 % | 5 000 | 28,1 ms | 13,5 ms |

**Estimación, no medida:** si la pantalla del usuario está al 150 % y su máquina escala como esta,
sus 29,7 ms quedarían en unos 15,6 ms con 2 000 piezas, dentro del tope pero muy justo. Al 125 %
quedarían en unos 19 ms, **fuera** del tope. La estimación de la primera iteración ya falló una vez.

### 7.4 El oráculo con escala

Con escala **fraccionaria**, el camino general no copia el sprite 1:1. Qt redondea por separado
los dos bordes del rectángulo de destino y reescala, así que la pieza sale un px físico más alta y
con otro redondeo de posición (comprobado: una pieza sola mide 11 filas por el camino general y 10
por el rápido). Ahí la igualdad exacta no es posible, y las pruebas exigen:

* **Escala entera (100 %, 200 %): igualdad exacta**. Al 200 % corre la misma rama de px físicos
  (`test_atajos_con_escala_entera_dan_la_misma_imagen`, en un subproceso con `QT_SCALE_FACTOR=2`).
* **Escala fraccionaria (125 %, 150 %, en subproceso; y la que tenga la pantalla, en proceso):**
  lo distinto, como mucho el 1 % de la imagen (medido: 0,01–0,11 % en el circuito de buses y
  0,39 % en la rejilla de 2 000 piezas al 125 %). Los px distintos sin un px del mismo color a
  3 px físicos o menos en la otra imagen, como mucho el 0,01 % (medido: 147 de 1 750 000 al 125 %
  y 6 al 150 %). Son tramos de una línea de bus caliente que la pata del sprite desplazado tapa en
  un camino y no en el otro. Es una cota gruesa, y no prueba la igualdad.

La suite de este fichero pasa entera con `QT_SCALE_FACTOR` = 1, 1,25, 1,5, 1,75 y 2 (50 pasan,
2 omitidas cada vez). Con `b464012`, las comparaciones exactas en proceso **fallaban** al 150 %
(21 pruebas). Esas pruebas usan ahora el criterio de arriba según la escala de la pantalla.

### 7.5 Mutaciones de la segunda iteración

Rama de px físicos, nueve mutaciones:
- escala sin deshacer;
- gemelo con su `dpr`;
- sin restaurar antes de una pieza especial;
- sin restaurar tras el bucle;
- 1,5 fijo en y;
- piezas corridas un px;
- tierra corrida un px;
- sprite a escala 1;
- sprite un px físico más pequeño.

**Mueren 8 de 9.** La superviviente (sprite un px más pequeño) no cambia lo que se ve: el margen del
sprite incluye el grosor de la pluma, el centrado usa el mismo tamaño y los dos caminos usan el
mismo sprite, así que este oráculo no la puede ver. Las 19 de la primera iteración, rehechas sobre
el código nuevo: **0 vivas** (una mutación de la tanda estaba mal escrita y era equivalente; se
sustituyó por una que desplaza la pieza, y muere).

### 7.6 Pruebas ejecutadas (locales; sin CI ni suite completa)

| Comando | Resultado |
|---|---|
| `pytest tests/test_circuits_ci4_rendimiento.py` con `QT_SCALE_FACTOR` = 1 / 1,25 / 1,5 / 1,75 / 2 | 50 pasan, 2 omitidas en cada una |
| Los 34 ficheros del lienzo, el esquema y CI-4 (`-m "not slow and not external and not integration"`) | 588 pasan, 2 omitidas, 0 fallan |
| `ruff check` de los ficheros tocados | ningún aviso nuevo |

### 7.7 Para cerrar CI-4 (sin cambios respecto a §5)

La medida en la pantalla real con las dos pruebas `test_pintado_en_pantalla_real` pasando, y la CI.

## 8. Medida del usuario con `0d9bf92` (2026-11-06)

Máquina del usuario: pantalla 2560×1440 a 300 Hz, **escala 1** (la imprimen las pruebas).

| Ejecución | Prueba | Piezas | Medido | Tope | Resultado |
|---|---|---|---|---|---|
| 1.ª, sin pantalla (`QT_QPA_PLATFORM` sin fijar: la prueba lo pone en `offscreen`) | `test_pintado_completo_dentro_de_presupuesto` | 2 000 | 18,8 ms | 16,7 ms | **falla** |
| ídem | ídem | 5 000 | 25,2 ms | 33,3 ms | pasa |
| ídem | `test_pintado_en_pantalla_real` | — | — | — | omitida (sin pantalla) |
| 2.ª, `QT_QPA_PLATFORM=windows` | `test_pintado_en_pantalla_real` | 2 000 | mediana 12,5 ms (peor 17,8) | 16,7 ms | pasa |
| ídem | ídem | 5 000 | mediana 16,7 ms (peor 21,7) | 33,3 ms | pasa |
| ídem | `test_pintado_completo_dentro_de_presupuesto` | 2 000 | 14,4 ms | 16,7 ms | pasa |
| ídem | ídem | 5 000 | 20,1 ms | 33,3 ms | pasa |

Comando de la 2.ª: `python -m pytest -o addopts="" -n 0 -p no:faulthandler -m perf tests/test_circuits_ci4_rendimiento.py -s -rs` → **4 pasan**.

**Lo que esto dice y lo que no:**

* **§7.12, con la prueba tal como está escrita (mediana de 30 cuadros), se cumple en una ejecución**
  en la pantalla real del usuario, a escala 1. Es la primera medida en pantalla real que lo cumple
  (CI4-16: 37,5/42,5 ms).
* **El margen con 2 000 piezas es estrecho.** El peor cuadro (17,8 ms) supera el tope. La prueba sin
  pantalla dio 18,8 y 14,4 ms en dos ejecuciones seguidas, a un lado y otro del tope. Con una sola
  ejecución no se puede decir que cumpla de forma estable.
* **La hipótesis de la escala (§7.2) no explica este caso:** su pantalla está a escala 1. La rama de px
  físicos de `0d9bf92` no corre a escala 1, y a escala 1 el código pinta lo mismo que `b464012`
  (las 24 imágenes son idénticas; solo cambia que medio sprite se calcula una vez por tipo en vez de
  por pieza). La bajada de 28,9 a 14,4/18,8 ms entre `b464012` y `0d9bf92` en su máquina **no la
  explica el código**: la atribuyo, sin poder comprobarlo, a la variación de la máquina, que ya se vio
  en §7.1 (los «antes» de ese día eran 2,5 veces los de CI4-16).
  La rama de escala sigue siendo útil para pantallas al 125–200 % (§7.3), pero en una pantalla real
  con escala no está medida.
* **El criterio de la prueba es la mediana.** §7.12 dice «2 000 elementos a 60 fps» sin decir si es la
  mediana o el peor cuadro. Con el peor cuadro no se cumple.

**Estado de §7.12:** cumple con la mediana en una ejecución en pantalla real a escala 1; no
verificado de forma estable, ni con el peor cuadro, ni con otras escalas o máquinas. **CI-4 sigue sin
cerrarse**: falta la CI, y decidir si esta evidencia basta para §7.12 (§9).

## 9. Criterio de cierre de §7.12 (decisión del usuario, 2026-11-06)

1. **La mediana** de los 30 cuadros de `test_pintado_en_pantalla_real`, que es lo que la prueba ya
   mide. El peor cuadro se anota, pero no decide.
2. **Cinco ejecuciones seguidas** en la pantalla real del usuario, con las 4 pruebas `perf` pasando
   en todas. Una que falle deja §7.12 sin cumplir.

Con este criterio, las cinco ejecuciones de §10 **no cumplen**: hay algún fallo en todas.

## 10. Cinco ejecuciones seguidas con `6223293` y aceptación del usuario (2026-11-06)

Mismo código que §8 (`6223293` solo cambia documentación). Pantalla real del usuario, 2560×1440 a
300 Hz, escala 1, `QT_QPA_PLATFORM=windows`. Ninguna ejecución salió `skipped`.

Comando: `1..5 | ForEach-Object { python -m pytest -o addopts="" -n 0 -p no:faulthandler -m perf tests/test_circuits_ci4_rendimiento.py -s -rs }`.

| Ejec. | Pantalla real 2 000 (mediana / peor) | Pantalla real 5 000 (mediana / peor) | Vista general 2 000 | Vista general 5 000 | Resumen |
|---|---|---|---|---|---|
| 1 | **18,1** / 29,2 | 21,1 / 24,3 | **19,3** | 17,6 | 2 fallan, 2 pasan |
| 2 | **17,3** / 20,6 | 18,8 / 23,7 | **17,5** | 22,1 | 2 fallan, 2 pasan |
| 3 | 16,6 / 18,7 | 21,6 / 24,8 | **19,2** | 25,6 | 1 falla, 3 pasan |
| 4 | **18,0** / 20,3 | 21,2 / 31,7 | 15,8 | 17,1 | 1 falla, 3 pasan |
| 5 | 14,5 / 19,5 | 18,3 / 27,7 | **27,5** | 23,3 | 1 falla, 3 pasan |

En negrita, lo que supera el tope (16,7 ms con 2 000 piezas, 33,3 ms con 5 000). Todo en ms.

* **5 000 piezas (≥ 30 fps): cumple en las cinco**, en las dos pruebas. Mediana de las cinco
  medianas: 21,1 ms en pantalla real y 22,1 ms en vista general.
* **2 000 piezas (60 fps): no cumple.** Mediana de las cinco medianas: 17,3 ms en pantalla real y
  19,2 ms en vista general. La pantalla real pasa en 2 de 5 y la vista general en 1 de 5.
* Los tiempos son peores que la ejecución suelta de §8 (12,5/14,4 ms) con el mismo código. No se ha
  averiguado por qué; la carga de la máquina es una explicación posible, no comprobada.

**Decisión del usuario (2026-11-06): acepta el rendimiento actual tal como está.** §7.12 queda
**aceptado con desviación**, no cumplido:

* Lo aceptado: con 2 000 piezas el pintado va a unos 17-19 ms por cuadro en mediana (≈ 52-58 fps),
  por debajo de los 60 fps de §7.12/§19.3. Con 5 000 piezas se cumple ≥ 30 fps.
* No se cambian los topes de las pruebas `perf`: siguen en 16,7/33,3 ms y con 2 000 piezas
  **seguirán fallando a menudo** en esta máquina. Ese fallo es la desviación aceptada, no un fallo
  nuevo.
* No está medido con otras escalas de pantalla, otras máquinas ni en la CI.

**CI-4 sigue sin cerrarse formalmente**: falta la CI de GitHub (§5, punto 2).
