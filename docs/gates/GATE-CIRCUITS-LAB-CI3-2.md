# Gate: CI-3 ola 2 — Dibujo dinámico paso a paso (UI)

Fecha: 2026-10-15 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.8–§6.10 (capas,
resaltado y animación paso a paso) · Código: `src/academic_core/domain/
engineering/circuits/dibujo.py` (`Paso`, `_Colector`, `pasos`) y
`src/academic_core/ui/schematic.py` (`TransformPage`, `SchematicView`
con capas/resaltado/fantasmas/`read_only`) + `src/academic_core/ui/engineering.py`
(vista «Transformar»).

La ola 1 entregaba el circuito **final** y la lista de sustituciones;
faltaban los estados intermedios que hacen posible reproducir la
transformación fotograma a fotograma. Esta ola los añade en el dominio y
sobre ellos monta el recorrido.

> **Port sobre el núcleo de lienzo.** Esta ola se escribió originalmente
> sobre la `SchematicView` anterior. Se trae a esta rama **reimplementando
> la UI sobre el núcleo compartido `ui/canvas/`** (viewport, selección,
> enrutado): la vista «Transformar» es un cliente que **solo dibuja**
> (`read_only`) y que reutiliza `SchematicView` con `set_layers` y
> `set_highlight`. El dominio (`dibujo.py`) viaja sin cambios.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Secuencia verificada | ✔ | `pasos()` cierra en el estado que certifica el motor (`transformacion().circuito`); si no, denuncia en vez de dibujar |
| Estados completos y reversibles | ✔ | cada `Paso` lleva su `Circuit`; retroceder es dibujar el anterior, sin re-calcular |
| Paso 0 = original | ✔ | `pasos()[0].circuito` es idéntico al de partida (`to_storage`) |
| Una sustitución por paso | ✔ | título, regla (`M*`), motivo y `resaltado((ref, rol))` por paso |
| Rol sin depender del color | ✔ | `removed` además en trazo discontinuo; cada paso trae `descripcion` textual |
| Degeneración dicha | ✔ | si el modo no aplica, cierra con «No aplicable» y el `motivo_no` del motor |
| Navegación | ✔ | Anterior/Siguiente, deslizador, Reproducir/pausa con velocidad (0,5/1/2×) y flechas del teclado |
| Capas (§6.8.1) | ✔ | L0 Esquema, L1 Valores, L2 Redes, L5 Sustituciones, L6 Fantasmas; nombre desconocido se ignora |
| Resaltado «esto sustituye a aquello» | ✔ | cambiado/nuevo en color; lo que desaparece se dibuja en tenue y discontinuo (fantasma) |
| Movimiento reducido | ✔ | `ACORE_REDUCED_MOTION` desactiva Reproducir; los pasos siguen navegables a mano |
| Vista de solo lectura | ✔ | el lienzo del modo no edita (clic no selecciona); pan y zoom siguen |

**24 pruebas** en `tests/test_circuits_ci3_ui.py` (dominio + UI). Sin
regresiones: `test_circuits_ci3.py` (30), `test_circuits_ci4*.py`,
`test_schematic_editor.py`, `test_ux_engineering.py`,
`test_ui_engineering.py` y `test_architecture.py`, verdes.

## 2. Decisiones

| # | Punto |
|---|---|
| 1 | El paso a paso es **testigo**, no segundo motor: un `_Colector` fotografía el circuito que el propio modo ya construye; la verificación final (`to_storage` del último paso = resultado certificado) convierte cualquier deriva en error ruidoso. |
| 2 | Modos sin cambio de topología (fasores, dos puertos) cierran con un paso «Resultado» que transporta sus `datos` (matriz, convenio), para que la UI no muestre solo el original. |
| 3 | Si el camino didáctico no llega exacto (p. ej. continua renombra a `_dc`, o pequeña señal pega nudos flotantes), se añade un paso «Resultado» con el estado certificado en lugar de forzar coincidencia. |
| 4 | El resaltado reutiliza el concepto de selección del lienzo, pero separado (`highlights`); los elementos que desaparecen no están en el circuito, así que se dibujan como `ghosts` con su posición previa. |
| 5 | La vista «Transformar» pide sus entradas con «Transformar…» (no al cambiar de combo), para no lanzar diálogos al refrescar por un cambio de circuito. |
| 6 | La UI es un **cliente** del núcleo: `read_only` corta la edición (clic/tecla) sin tocar pan, zoom ni minimapa; las capas y los fantasmas son atributos de `SchematicView`, no un lienzo aparte. |

## 3. Límites honestos

1. **Sin interpolación (morphing).** La animación avanza de estado
   completo en estado completo; no interpola geometría. Es, de hecho, la
   versión accesible: no hay movimiento que reducir más allá de no
   auto-reproducir.
2. **Capas parciales.** Se implementan L0/L1/L2/L5/L6; L3 (resultados),
   L4 (región), L7 (hipótesis), L8–L12 quedan para cuando sus datos
   existan en el paso (hoy viven en `datos`/leyenda, no como capa).
3. **Una velocidad de trazo por paso** (0,5/1/2×); sin duración por paso
   ni *easing* (el spec §6.10 los prevé, sin efecto didáctico claro aún).
4. **Modos tutor/examen** (§6.10) no: solo manual/auto. La reproducción
   no evalúa ni pregunta.
5. **Reglas finas TR-xx** no: el `regla` es la familia del modo (`M1`,
   `M2a`, …), no el identificador de cada regla de la tabla §6.5/§6.6.
6. **Fantasmas de la misma referencia** cuando el componente cambia de
   sitio no se reposicionan: se dibujan donde estaban en el paso anterior.

## 4. Adaptaciones al port

- El test `test_canvas_read_only_no_deja_editar` comprobaba
  `canvas.selection == set()`. Con el núcleo compartido la selección es
  `academic_core.ui.canvas.Selection` (un `frozenset` tipado, inmutable,
  con `__bool__`), así que la aserción pasa a `not canvas.selection`: el
  significado («el clic no selecciona nada») es el mismo.
- El lienzo de la vista «Transformar» es `read_only`: el `mousePressEvent`
  ignora el botón izquierdo y el `keyPressEvent` traduce las flechas a la
  señal `navegar` (−1/+1 pasos). Pan y zoom (botón central, rueda) no se
  ven afectados.

## Erratas (auditoría 2026-10-17)

- `tests/test_circuits_ci3.py` tiene 26 pruebas, no 30.
