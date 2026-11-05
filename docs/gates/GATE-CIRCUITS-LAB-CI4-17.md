# GATE-CIRCUITS-LAB-CI4-17 — Pintado del lienzo optimizado (§7.12) y decisiones de cierre de CI-4

Fecha: 2026-11-05. Sigue a `GATE-CIRCUITS-LAB-CI4-16.md` §5 (§7.12 **no cumple** en la pantalla
real del usuario: 37,5 ms con 2 000 piezas y 42,5 ms con 5 000). Entorno de esta medida:
contenedor Linux, Intel Xeon a 2,1 GHz (4 CPU), Python 3.13.18, PySide6 6.11.1,
`QT_QPA_PLATFORM=offscreen` (pintado ráster en CPU, sin pantalla ni GPU).

**CI-4 sigue sin cerrarse formalmente.** Lo que falta (§5) es medir §7.12 en la pantalla real
del usuario y la CI de GitHub, que no se ha ejecutado.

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
2. La CI de GitHub en verde para la rama.

## 6. Lo que no está probado

- §7.12 en una pantalla real después de la optimización; la cifra de §3.1 es de un contenedor sin pantalla.
- La vista de detalle (`u ≥ LOD_U`) no se ha optimizado. Sus tiempos con muchas piezas a la vez a
  la vista no se han medido.
- Un circuito de 2 000 piezas con todas seleccionadas, o con una animación en curso, va por el
  camino general, que tiene el coste de antes.
- Otras GPU, pantallas, sistemas y versiones de Qt.
