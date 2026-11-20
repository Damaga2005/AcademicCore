# Auditoría de fidelidad: maquetas ↔ spec A ↔ app real

> **Fecha:** 2026-11-20. **Alcance:** las 5 maquetas aportadas por el usuario
> (Lab BJT, calendario mensual, amplificador, comparador 4 bits, planificación
> semanal), el spec
> `docs/superpowers/specs/2026-11-20-academiccore-sistema-visual-shell-diseno.md`,
> `docs/ux/DESIGN-SYSTEM-2026.md` y la app en `HEAD 9aa96472`.
> **No se ha modificado código.** Esto es un diagnóstico, no una corrección.

## 0. Veredicto

**Con el spec tal como está, el resultado NO será fiel a las maquetas.** El spec
reestiliza el shell actual (rail plano de 5 áreas + barra de secciones + acento
cian + paneles sin borde), pero los cuatro rasgos que hacen reconocibles las
maquetas son otros: **rail jerárquico**, **cabecera de página con título y
acciones**, **paneles con borde y barra de cabecera** y **acento azul acero**.
Ninguno está adoptado. Además la app tiene 17 defectos visuales actuales (§3) que
el spec no recoge.

## 1. Evidencia y método

- Capturas de la app real a 1440×900 con
  `QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR=C:/Windows/Fonts`, base de datos
  vacía (`ACORE_DATA_DIR` temporal) y `QSettings` aislado en un INI temporal
  (`QSettings.setDefaultFormat(IniFormat)` + `setPath`), para no tocar el
  registro del usuario.
  - **Tema claro:** las 20 claves de `routes.LEGACY` (todas las rutas).
  - **Tema oscuro:** 12 rutas (home, lab, logic, simulation, engineering,
    exercises, planning, settings, signals, aerospace, documents, sessions).
- **Hallazgos de método:**
  1. Sin `QT_QPA_FONTDIR`, el render *offscreen* pinta cuadros (tofu) en lugar
     de texto: el criterio 6 del spec no es reproducible tal como está escrito.
  2. `apply_theme(app, "dark")` antes de crear la ventana **no basta**: la
     ventana vuelve a aplicar el tema guardado en `QSettings`. Para capturar el
     oscuro hay que usar `save_mode("dark")` sobre un `QSettings` aislado.
- Causas de D1, D2 y D6 confirmadas con sonda de geometría o render aislado
  (§3).
- Colores de maqueta muestreados con PIL sobre el JPG (aproximados: compresión
  JPEG y fondo fotográfico). Contraste calculado con la fórmula WCAG 2.x.
- **No verificado:** DPI físico, render en ventana real (no *offscreen*),
  8 rutas en oscuro, comportamiento con datos reales (asignaturas,
  ejecuciones, gráficas con datos en todos los labs).

## 2. Inventario de rasgos de las maquetas y estado

Leyenda: **Spec** = ¿lo adopta el spec A? · **App** = ¿lo tiene hoy?

| # | Rasgo de las maquetas | Spec | App | Comentario |
|---|---|---|---|---|
| M1 | Marca con logotipo («A») + nombre arriba a la izquierda | No | Solo texto | Falta un isotipo; requiere decisión de marca |
| M2 | Buscador **centrado** en la top bar, ~280 px, con «Ctrl K» | Parcial | A la derecha, 220 px | DS §4.3 pide 280 px; spec no fija posición |
| M3 | Campana/avatar a la derecha | Excluido | No | Correcto excluirlos (sin cuentas; F4.2) |
| M4 | **Rail jerárquico**: grupos (Home, Learn, Practice, Engineering) con chevron y subítems con icono e indentación con guía vertical | **No** | No: 5 áreas planas + SectionBar horizontal | **Rasgo más visible de las maquetas.** No requiere cambiar rutas: es presentación de `ROUTES` |
| M5 | Grupo inferior separado (Settings, Appearance, Data, About) | No | Solo «Ajustes» | |
| M6 | Selección del rail = pastilla a todo el ancho | Implícito | **Ancho irregular** (ver D2) | |
| M7 | Contadores en el rail («3 deadlines», «Badges») | No | No | Solo si hay dato real (principio de honestidad) |
| M8 | **Sin barra de secciones**: la navegación vive en el rail | **No** (mantiene SectionBar) | SectionBar | Choca con M4 |
| M9 | **Cabecera de página**: miga pequeña + título grande (~22 px, 600) + acciones a la derecha (secundarias con icono + 1 primaria) + pill de estado | **No** | Miga en la top bar, sin título, acciones en fila bajo las pestañas | Falta componente `PageHeader` |
| M10 | **Panel con borde 1 px y barra de cabecera** (título 13–14 px + iconos ⛶ ⧉ 🗑 ⤢ / «…» / ⌄) separada por divisor | Parcial (spec pide borde `divider`) | Sin borde, sin cabecera, sin acciones | **Contradicción no resuelta**: DS §4.4 dice «sin borde por defecto» |
| M11 | Separación entre paneles densa (~8 px), radio ~6 px | No | 16–24 px, radio 12 | Las maquetas son *Compact*; el spec no fija densidad |
| M12 | Pestañas de contenido con **subrayado** de acento (DC OP / Analysis) | No (no está en la lista de componentes) | Pastilla rellena (Captura / Editor de circuito) | DS §4.5 ya define tabs subrayadas; no implementadas |
| M13 | Pestañas tipo carpeta/segmentado (THIS MONTH / THIS WEEK) | No | No | Subproyecto C |
| M14 | Bloques clave-valor con borde, etiqueta izq./valor dcha., valor coloreado por estado | Parcial (`KeyValueList`) | `Metric` grande sobre gris; KV sin borde | |
| M15 | Iconos en todos los ítems del rail y en botones de acción | No (iconos «abiertos» en DS §9) | Solo 5 iconos de área, botones solo texto | Sin decidir Fluent vs Lucide no se puede cumplir M4/M9/M10 |
| M16 | **Acento azul acero** (primario `≈#578ABF`), selección del rail gris pizarra | **No** (cian `#0A6A7C`) | Cian | Ver §4: el azul de la maqueta **no pasa AA** con texto blanco (≈3,6:1) |
| M17 | Fondo gris frío claro (`≈#F9F9F9`), paneles blancos | Cálido `#F7F7F5` | Cálido | Diferencia leve |
| M18 | Gráficas: leyenda arriba a la derecha, doble eje, rejilla fina | Fuera (B) | Parcial | |
| M19 | Pill de estado global en la cabecera | Sí, si hay sello real | «LISTO» en la toolbar | Correcto no copiar «DETERMINISTIC CORE VERIFIED» |
| M20 | Eventos de calendario en tonos pastel por categoría | Fuera (C) | No | Hará falta un token `series_soft` |

**Recuento (20 rasgos):** adoptados por el spec 2 (M3 excluido a propósito,
M19); parciales 4 (M2, M6, M10, M14); fuera de alcance declarado 3 (M13, M18,
M20); **no adoptados 11**.

## 3. Defectos actuales de la app (observados en las capturas)

| ID | Página(s) | Defecto | Causa | Evidencia |
|---|---|---|---|---|
| D1 | Laboratorio, Sesiones | La fila de herramientas ocupa ~230–276 px de alto y la pill «LISTO» se estira como una cápsula gris vertical | `LabKit` hace `root.addWidget(splitter)` **sin factor de estiramiento** (`lab_view.py:719`); el espacio libre se reparte con la fila del toolbar y el `QLabel` (política vertical *Preferred*) lo absorbe | **Confirmado en Lab** con sonda: toolbar 276 px, splitter 440 px. En Sesiones (`practice.py:322-327`) mismo síntoma; causa no sondeada |
| D2 | Shell | La pastilla de selección del rail tiene ancho distinto por ítem (Inicio ≈97 px, Circuitos ≈198 px) | `shell.py:111` llama a `setSizePolicy` con la **misma** política que ya tenía: no hace nada | Lectura de código + capturas |
| D3 | Todas las páginas de Aprender con árbol académico | Botón primario «Crear asignatura…» recortado («asigna») y «Añadir…» cortado | Panel de contexto de ~248 px para tres botones | Capturas claro y oscuro |
| D4 | Circuitos | Dos filas de ~20 botones; la segunda se corta a la derecha y aparece scroll horizontal | Sin agrupación ni menú de desbordamiento | Capturas |
| D5 | Análisis, Señales | Spinboxes con decimales con aspecto nativo, estrechos y sin padding | El QSS estiliza `QSpinBox` pero no `QDoubleSpinBox` (63 apariciones en `ui/`) | Capturas + `grep` |
| D6 | Lógica digital, Aeroespacial, Lab | Pills «EN ESPERA» / «Sin ejecución todavía» con esquinas rectas | `border-radius: 12px` con una altura menor que 24 px: Qt deja de redondear. La pill no tiene `min-height` (DS §4.8 pide alto 24) | **Confirmado** con render aislado: 18 y 22 px salen rectas, 24 y 28 px redondas. Sonda Lab: pill de 18 px |
| D7 | Global | Menú nativo «Ver / Ir» encima del shell y barra de estado con la ruta completa de la BD | No existen en las maquetas | Capturas |
| D8 | Lógica digital, Aeroespacial, Análisis | Etiquetas a la izquierda del campo; en Lab, arriba | Incumple DS §5 («etiqueta arriba») | Capturas |
| D9 | Todos los workspaces | La miga repite lo que dice la SectionBar y no hay título de página | Ver M9 | Capturas |
| D10 | Matemáticas, Física | El contenido es más ancho que la vista: scroll horizontal, botones cortados («Sigui…», «Carg…») y subpestañas truncadas | Anchos mínimos acumulados | Capturas a 1440 px |
| D11 | Señales y Sistemas | Va por libre: título en color acento, botones con iconos de tipo emoji, informe en texto enriquecido con rojos fijos y gráfica con **fondo blanco también en tema oscuro** y colores fijos | Mezcla tokens con estilos locales: `setStyleSheet` propio del título (`signals_lab.py:164`), `color:red` literal (`signals_lab.py:499,531`), `QColor` RGB fijos (`signals_plots.py:61-70,299-313`). No he localizado de dónde sale el fondo blanco de la gráfica de muestreo | Capturas claro/oscuro. **Es la página más alejada del sistema** |
| D12 | Sesiones | El título del estado vacío se parte en dos líneas y la segunda pisa la descripción | Altura fija o sin `wordWrap` coherente | Captura |
| D13 | Documentos | Columna con 14 botones secundarios iguales en el editor, sin jerarquía | Sin agrupar ni usar menú | Captura |
| D14 | Aeroespacial | Scroll horizontal dentro del panel Ejecuciones; «Vista de la órbita» vacía sin `EmptyState` | — | Capturas claro/oscuro |

| D15 | Circuitos, Aeroespacial, Matemáticas, Física | Ancho mínimo de página mayor que el disponible (1176 px a 1440×900 con el rail actual de 216): Circuitos **5424 px**; Aeroespacial **5424 px**, que no son suyos: `OrbitPanel` mide 645 px, pero vive dentro del `QStackedWidget` de `EngineeringPanel` (`circuits.py:107-114`) y un `QStackedWidget` toma el mínimo del hijo más grande; Matemáticas 1224; Física 1180 | 71 botones visibles en Circuitos; 14 pestañas en Matemáticas; Circuitos y Aeroespacial comparten contenedor (`main_window.py:408`, `:489-490`) | `minimumSizeHint()` en las 20 rutas con `QT_QPA_FONTDIR`. **Corrección:** una primera medida sin las fuentes de Windows dio 9374/2260/2079/1765 px (Lógica incluida); era errónea. Lógica mide 1115 y cabe |
| D16 | Biblioteca, Documentos, Sesiones, Plan, Circuitos, Análisis, Lab | **Dos botones primarios a la vez** (incumple «una primaria por vista», DS §4.1) | El `EmptyState` o un panel repiten la acción primaria de la barra | Inventario de botones con `class="primary"` visibles |
| D17 | Física, Señales | Emoji en botones («⚡ Calcular», «🔊 Escuchar…», «⏹ Detener…») y mayúsculas de título en inglés («Analizar Muestreo y Aliasing») | Texto local | Inventario. DS §2.5 prohíbe los emoji |

**Tema oscuro:** salvo D11, las 12 rutas capturadas son coherentes (tokens
aplicados, acento cian legible, selección del rail correcta). D1, D3, D4, D6
y D10 se reproducen igual en oscuro.

## 4. Problemas del propio spec

1. **No persigue los rasgos dominantes** (M4, M8, M9, M10, M16). Declara
   «fidelidad sistémica», pero el sistema de las maquetas *es* esa estructura.
2. **Contradicción con DESIGN-SYSTEM-2026 sin resolver:** spec §4.2 pide
   `Panel` con borde `divider`; DS §4.4 dice «sin borde por defecto». Hay que
   decidir y actualizar uno de los dos.
3. **Escalas incompletas:** spec §4.1 define `space_1..6`, `radius_sm/md/lg` y
   roles `display/title/section/body/caption/numeric`; DS define `space-1..9`,
   `r-xl`, `r-full`, `secondary` y `body-large`. El generador perdería tokens.
4. **Faltan componentes que las maquetas usan:** `PageHeader`, `PanelHeader`
   con acciones, `Tabs` subrayadas, `IconButton`, `NavTree` (rail jerárquico),
   `Badge` de contador, leyenda de gráfica.
5. **Iconografía sin decidir** (Fluent vs Lucide, DS §9) y es requisito previo
   de M4, M9, M10 y M15.
6. **Densidad sin decidir:** las maquetas son *Compact* (cuerpo ≈13 px,
   paneles a 8 px); el spec no dice qué modo usan los workspaces.
7. **Criterio de verificación no reproducible:** las capturas *offscreen*
   necesitan `QT_QPA_FONTDIR=C:/Windows/Fonts` (§1).
8. **No hay criterio de fidelidad:** ningún punto de aceptación compara con las
   maquetas. Propuesta: usar la tabla §2 como checklist de aceptación.
9. **Recuentos incoherentes:** el spec habla de «17 pestañas», `routes.py`
   define 20 rutas y su docstring dice «13 pinned pages». Hay que fijar la cifra
   real antes de usarla como criterio de regresión.
10. **Defectos D1–D17 ausentes:** reestilizar sin corregirlos dejaría la app
    lejos de las maquetas aunque los tokens fueran perfectos.

## 5. Decisiones que necesita el usuario

| Decisión | Opción fiel a las maquetas | Coste / riesgo |
|---|---|---|
| Acento | Azul acero **oscurecido para AA** (p. ej. un tono de la familia `#578ABF` con ≥4,5:1 sobre blanco; el de la maqueta da ≈3,6:1) | Reabre DS §3 y la tabla de contraste; cian deja de ser la identidad |
| Navegación | Rail jerárquico con secciones dentro y **sin SectionBar** | Toca `shell.py`/`main_window.py`; las rutas no cambian; anchura 216 px probablemente insuficiente para «Circuitos electrónicos» + subítems |
| Paneles | Borde 1 px + cabecera con acciones | Cambia DS §4.4 |
| Densidad | *Compact* en workspaces, *Standard* en Home/Learn | Aumenta la regresión visual |
| Iconos | Fluent System Icons o Lucide | Añadir licencia a `THIRD_PARTY_NOTICES.md` |

Las maquetas son, además, **inconsistentes entre sí** (selección del rail clara
`≈#E3E6ED` en la 1, gris pizarra oscuro `≈#6C6E83` en la 2 y la 5; títulos de
página en inglés). Hay que elegir una variante canónica.

## 6. Qué no prueba esta auditoría

- Render *offscreen* sin datos; 8 rutas sin revisar en oscuro.
- Los colores de maqueta son muestras de un JPG con fondo fotográfico.
- Causas confirmadas: D1 (en Lab), D2 y D6. El resto son observaciones con
  causa probable.
- No se han ejecutado tests ni CI.
