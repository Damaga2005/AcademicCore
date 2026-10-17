# Gate: CI-3 ola 3 — Pulido del dibujo dinámico (los seis límites)

Fecha: 2026-10-15 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.8–§6.10 (capas,
resaltado y animación paso a paso) · Código:
`src/academic_core/domain/engineering/circuits/dibujo.py` (`Sustitucion`,
`Paso`, `pregunta`, `pasos`) y `src/academic_core/ui/schematic.py`
(`SchematicView` con morph y capas; `TransformPage` con ritmo por paso y
modos tutor/examen).

La ola 2 dejó **seis límites honestos** escritos (§3 de
`GATE-CIRCUITS-LAB-CI3-2.md`). Esta ola los cierra uno a uno, y por el
camino encuentra y arregla un séptimo defecto real (estados intermedios
parciales).

> **Port sobre el núcleo de lienzo.** Como la ola 2, esta trae la UI
> reimplementada sobre el núcleo compartido `ui/canvas/`: el morph, las
> capas y la recolocación viven en la `SchematicView` cliente, que sigue
> siendo de **solo lectura** para la vista «Transformar». El dominio
> (`dibujo.py`) viaja sin cambios.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Morphing entre pasos | ✅ | el elemento sustituido se funde (opacidad con `smoothstep`), el nuevo aparece con halo y un conector punteado los une con la regla; `SchematicView.start_morph`/`_anim_tick` |
| Duración y *easing* por paso | ✅ | cada `Paso` trae `duracion_ms` (700 ms base, +250 por ref) y `easing` («ease-in-out»); la reproducción usa el ritmo del propio paso dividido por la velocidad |
| Reglas finas TR-xx | ✅ | cada `Sustitucion` lleva su id de las tablas §6.5/§6.6 (`TR-DC-*`, `TR-SS-*`, `TR-TR-*`, `TR-TH-*`, `TR-2P-*`, `TR-PW-*`); el `Paso` lo expone y la familia del modo queda de respaldo |
| Modos tutor y examen | ✅ | tutor: pregunta la sustitución (opción múltiple derivada del paso) antes de revelarla; examen: solo el resultado, lista plegada; `dibujo.pregunta` |
| Capas L3/L4/L7/L8/L9/L11 | ✅ | datos reales por paso: resultados DC y potencia (resolviendo el propio estado), región e hipótesis del diodo, puertos Thévenin/2P, convenio fasorial |
| Fantasmas/lo nuevo en su hueco | ✅ | `Paso.origen`/`destinos`; la vista recoloca lo nuevo en la posición del elemento sustituido (§6.9) |
| Estados intermedios COMPLETOS | ✅ (extra) | cada paso dibuja el circuito entero con las sustituciones hechas, no solo lo ya procesado |
| Secuencia verificada | ✅ | sigue cerrándose en `transformacion().circuito` (`to_storage`), o denuncia |
| Movimiento reducido | ✅ | `ACORE_REDUCED_MOTION` hace el morph instantáneo y desactiva Reproducir |

**20 pruebas nuevas** en `tests/test_circuits_ci3_ui_ola3.py` (dominio +
UI). Sin regresiones: `test_circuits_ci3.py` (30),
`test_circuits_ci3_ui.py` (24), `test_circuits_ci4*.py`,
`test_schematic_editor.py`, `test_ux_engineering.py`,
`test_ui_engineering.py`, `test_architecture.py` y el resto de la suite de
circuitos.

## 2. Los seis límites, uno a uno

| # | Límite (ola 2) | Qué se hizo |
|---|---|---|
| 1 | Sin interpolación (morphing) | `SchematicView.start_morph` guarda un estado de animación (parte saliente, refs entrantes, conector, etiqueta) y un `QTimer` avanza la opacidad con curva `smoothstep`. El elemento que desaparece se pinta en tenue y discontinuo; el nuevo entra con halo y se dibuja un conector punteado con la regla. No es *tweening* por vértice: es un fundido + conector + halo, que es lo que pide el texto de §6.10 (el original se desvanece, el nuevo aparece con halo, un conector une origen y destino). |
| 2 | Capas parciales (L3/L4/L7/L8–L12) | L3 Resultados (V de nodo) y L9 Potencia se calculan **resolviendo el propio paso** con el motor DC (`_dc_resumen`), así que solo aparecen cuando el estado es una red lineal DC (continua, diodo por tramos, Thévenin). L4 Región e L7 Hipótesis salen del estado supuesto del diodo; una hipótesis que falla cierra en «No aplicable» con ⚠. L8 Puertos marca los polos de Thévenin y del cuadripolo; L11 Fase muestra el convenio fasorial. Wired en `SchematicView` y con casilla en `TransformPage`. |
| 3 | Una velocidad de trazo por paso | `Paso.duracion_ms` y `Paso.easing`; el intervalo de la reproducción es `duracion_ms / factor` (0,5×/1×/2×). |
| 4 | Modos tutor/examen | `TransformPage` gana un selector Manual/Automática/Tutor/Examen. Tutor usa `dibujo.pregunta(paso)` (enunciado + opciones con la correcta entre distractores) y no revela el paso hasta responder. Examen pliega la lista de pasos y muestra solo el resultado. |
| 5 | Reglas finas TR-xx | `Sustitucion.regla` (nuevo campo) con el id de cada regla; `Paso.regla = s.regla or familia`. Se declara en los nueve modos. |
| 6 | Fantasmas de la misma referencia | `Sustitucion.destinos` (nuevo campo) lista las refs nuevas; `Paso.origen`/`destinos`; `TransformPage._recolocar` coloca cada destino en la posición que tenía el elemento sustituido. |

## 3. Hallazgo extra: los estados intermedios estaban a medias

Al montar el morph y la recolocación afloró un defecto de la ola 2: en
`a_pequena_senal` y `_a_fuentes` (transitorio/conmutación) el testigo
fotografiaba solo los componentes **ya procesados** (`nuevos` empezaba
vacío y se iba rellenando), así que un paso intermedio podía dibujar un
circuito al que le faltaban ramas enteras. Se corrigen ambos para partir
del circuito **completo** y sustituir **en su sitio** (`nuevos =
list(circuito.components)` + `_sustituye`); ahora cada paso es un estado
completo, como los modos que ya lo hacían (continua, media banda, diodo por
tramos). Se cubre con una prueba que comprueba que el paso intermedio
conserva todas las refs.

## 4. Límites honestos que quedan

1. **L10 Ruido (solo M11) y L12 Anotaciones.** No se implementan como capa
   porque no tienen fuente de datos todavía: L10 necesita el modo de ruido
   (M11, que no existe en `dibujo.py`), y L12 es la herramienta de
   anotaciones del usuario (§7), una pieza de edición que no es de este
   encargo. **No se añaden casillas que no hacen nada**; ambas quedan
   declaradas y documentadas para cuando llegue su modo/herramienta.
2. **El morph es un fundido, no una interpolación geométrica** del símbolo
   (sin *tweening* por vértice); para lo que pide §6.10 es suficiente y es
   además la versión accesible.
3. **L3/L9 solo en estados DC lineales**: en modos de alterna o pequeña
   señal el paso no es una red DC y la capa no muestra nada (honesto: no se
   inventan tensiones).
4. El redibujado de un paso nuevo **recoloca** lo nuevo en el hueco, pero no
   evita solapes con el resto (no hay empaquetado automático).

## 5. Pruebas

`tests/test_circuits_ci3_ui_ola3.py` (20): reglas finas por modo, destinos
por paso (incluido el colapso de Thévenin), duración/curva, capas L3/L4/L7/
L8/L11 (y su ausencia cuando no aplica), la pregunta del tutor, el morph
(funde y termina), la recolocación en el hueco, el ritmo por paso, y los
modos tutor/examen sobre el panel real.

Verde: `test_circuits_ci3.py` (30), `test_circuits_ci3_ui.py` (24),
`test_circuits_ci4*.py`, `test_schematic_editor.py`,
`test_ux_engineering.py`, `test_ui_engineering.py`, `test_architecture.py`
y la suite de circuitos completa.

## 6. Adaptaciones al port

- La `SchematicView` cliente siguió el cambio de nombres del núcleo
  (`self.style`, `self.selection.has(ref)`, `self.viewport`); el morph y
  las capas se apoyan en esos mismos nombres.
- La opacidad del morph se restablece a `1.0` **también** en la rama de
  bloques (que hace `continue`) para que un bloque nunca herede una
  opacidad parcial; es una mejora inocua sobre el original.

## Erratas (auditoría 2026-10-17)

- `tests/test_circuits_ci3.py` tiene 26 pruebas, no 30.
