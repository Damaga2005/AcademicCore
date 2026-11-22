# Design System 2026 — AcademicCore

Estado: **especificación vigente, implementada en `ui/theme.py`, `ui/workspace.py`, `ui/lab_view.py`, `ui/shell.py`, `ui/icons.py` y `ui/motion.py`**. Revisión 2026-11-21 (fase 6 del subproyecto «sistema visual y shell»): acento, radios, tipografía, bordes, navegación e iconos pasan a los valores del spec v3, `docs/superpowers/specs/2026-11-20-academiccore-sistema-visual-shell-diseno.md` (en adelante, **spec v3**), que están implementados en `ui/theme.py`. Entradas: `UX-AUDIT-2026.md`, `INFORMATION-ARCHITECTURE-2026.md`, `AUDITORIA-FIDELIDAD-MAQUETAS-2026-11-20.md`.
Sustituye a `DESIGN.md` («Apple workbench»), que queda como puntero a este documento. **Fuente de verdad de los valores: `ui/theme.py`** (`Tokens`, `LIGHT`, `DARK`, `stylesheet`); los tests `test_theme_contrast.py` (80 pares del Anexo A del spec v3) y `test_theme_no_hex.py` lo vigilan. Si este documento y el código difieren, es un defecto de este documento.

## 0. Carácter

> **Estación de trabajo de ingeniería, calmada y precisa.** Un instrumento: legible de un vistazo, denso donde el trabajo lo pide, sin ornamento.

| Debe sentirse | No debe sentirse |
|---|---|
| Windows 11 moderno (Fluent en proporciones y foco) | Windows 95, demo de Qt, formulario empresarial |
| Preciso, calmado, contemporáneo | SaaS genérico, clon de ChatGPT, clon de macOS, glassmorphism |
| Software académico profesional | Juguete o «dashboard de marketing» |

**Rasgos distintivos** (lo que lo hace propio y no genérico):
1. **Neutros fríos y claros** (`#F8F9FA` de fondo, cabeceras de panel `#F4F5F7`) con **un único acento azul acero** (`#3F72A7` / `#82A8CF` en oscuro) — sobrio, de instrumento; ni azul Apple saturado ni púrpura SaaS. *(Antes: neutros cálidos y acento cian `#0A6A7C`; cambiado en 2026-11-20 para seguir las maquetas aprobadas, spec v3 §4.1.)*
2. **Cifras como protagonistas:** valores y unidades en cifras tabulares, con más peso visual que las etiquetas.
3. **Jerarquía por espacio, tono y tipografía; bordes finos solo donde delimitan.** Los paneles llevan un hairline de 1 px y una banda de cabecera tonal (maquetas); campos de entrada y foco llevan borde de control. Nada de rejillas ni marcos dobles.
4. **Honestidad visual:** cada estado del sistema tiene causa real (ver IA §8).

**Nota sobre el dato externo.** Se consultó la base de `ui-ux-pro-max` (`--design-system`, densidad 7 / movimiento 2 / varianza 3). Su recomendación de estilo/tipografía es de web (landing, GSAP, Google Fonts) y **no se adopta**; solo sirvió para confirmar la familia cian/teal como tono «ops/instrumento» y las reglas de foco visible y contraste. La paleta de entonces se verificó calculando la razón de contraste WCAG de cada par. *(Nota histórica: el acento cian se sustituyó el 2026-11-20; la verificación vigente es §3.5.)*

---

## 1. Realidades de Qt que condicionan el sistema

El diseño se especifica para lo que **PySide6/QSS puede cumplir**; lo que no, tiene un mecanismo explícito.

| Capacidad deseada | QSS | Mecanismo acordado |
|---|---|---|
| Colores, radios, padding, bordes, fuentes | ✔ | Hoja de estilo generada desde tokens |
| Sombras suaves | ✘ (`box-shadow` no existe) | `QGraphicsDropShadowEffect` **solo** en popovers/paleta (widgets sin marco); diálogos usan la sombra nativa de la ventana. En el resto, elevación **tonal** |
| Anillo de foco con separación (offset) | ✘ | Proxy de estilo/`FocusRing` pintado a medida; mínimo: borde de 2 px en acento |
| Transiciones CSS | ✘ | `QPropertyAnimation` con tokens de duración/curva |
| Iconos vectoriales teñibles | parcial | SVG con `QSvgRenderer`/`QIcon`, coloreado por token |
| Tabular figures / features OpenType | ✘ en QSS | `QFont.setFeature("tnum", 1)` (Qt ≥ 6.7) en widgets numéricos |
| Fuentes en px con DPI | ✔ (px lógicos) | Todo en **px lógicos**; Qt 6 escala por `devicePixelRatio` (125/150/200 %) |
| Tema claro/oscuro | ✔ | Dos instancias de `Tokens`; QSS regenerado en vivo |

Regla: **nada de `*{ font-size }` global** (bloquea la escala); el tamaño lo fija el rol (`objectName`/propiedad `role`) o `QFont` desde tokens.

---

## 2. Tokens de fundamentos

### 2.1 Tipografía

**Familia de interfaz:** `FONT_STACK` = `"Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", sans-serif` (sistema Windows 11, sin empaquetar fuentes). En la máquina de medida del spec v3, `QFontInfo` resolvió «Segoe UI»; fuera de Windows la resuelve el sistema (en el contenedor Linux de verificación, Inter).
**Monoespaciada (solo texto de máquina: netlists, digests, código):** `MONO_STACK` = `"Cascadia Mono", Consolas, "Courier New", monospace`.

Tokens de `Tokens` (spec v3 §4.2), iguales en los dos temas:

| Token | px | Peso | Interlineado | Uso |
|---|---|---|---|---|
| `font_display` | 28 | 600 | 36 | Saludo de Inicio |
| `font_title` | 22 | 600 | 30 | Título de página (`PageHeader`) |
| `font_section` | 16 | 600 | 24 | Título de estado vacío, grupos de Ajustes, marca |
| `font_body` | 14 | 400 (600 activo/primario) | 20 | Rail, botones, pestañas, campos, título de panel |
| `font_secondary` | 13 | 400 | 18 | Clave-valor, etiquetas de campo, tablas |
| `font_caption` | 12 | 400/600 | 16 | Miga, pill (600), insignia (600), leyenda |
| `font_metric` | 18 | 600 + `tnum` | — | Cifra de `Metric` (13/600 en clave-valor) |
| mono | 13 | 400 | 18 | Solo netlist, digest y código |

Reglas: dos pesos por pantalla (400 y 600); **nada bajo 12 px**; el título de panel va en 400 (desviación D-6 del spec v3: la cabecera ya se distingue por su fondo). Sin `* { font-size }` global: el QSS fija `QWidget { font-size: font_body }` y los roles lo especializan.
*(Antes: Display 40, Title 28, Section 20; reducidos para la densidad de las maquetas.)*

### 2.2 Espaciado

Escala única: **`4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 80`** (`Tokens.space`, `space_1 … space_9`). Prohibidos los valores fuera de escala.

| Uso | Token |
|---|---|
| Separación icono–texto | 6 (botones de cabecera) · 8 |
| Padding interno de control | 0×12 en botones; 7×11 en campos |
| Entre campos de un formulario | 8 (Compact) · 12 (Standard); etiqueta a 4 de su campo |
| Padding de panel | 12 (Compact) · 16 (Standard) |
| Entre paneles | 8 (Compact) · 16 (Standard) |
| Margen de página | 12 (del rail al primer panel y al borde derecho); `PageHeader` 12 arriba y 12 hasta el primer panel |
| Aire editorial (Home, estados vacíos) | 48–80 |

Densidad **por página** (propiedad `density` del contenedor, decisión cerrada; spec v3 §4.3):
- **Compact:** Circuitos, Análisis, Laboratorio, Lógica digital, Aeroespacial, Señales, Ejercicios, Sesiones, Plan, Dominio, Matemáticas y Física. Controles de 28 (`control_compact`), filas de tabla de 28, hueco entre paneles 8, padding de panel 12.
- **Standard:** Inicio, las 4 páginas de asignatura, Biblioteca, Documentos y Ajustes. Controles de 32 (`control_standard`), filas de 36, hueco 16, padding de panel 16.
- `PageHeader`, top bar y rail son iguales en las dos densidades (botones de cabecera: 32).

### 2.3 Forma y elevación

Radios (`Tokens`): `radius_sm` 4 (checkbox, insignia de atajo) · `radius_md` **6** (botón, campo, panel, pestaña de contenido, `Metric`) · `radius_lg` **8** (selección del rail, popover) · `radius_xl` **12** (diálogo, paleta) · `radius_full` 999 (pill, insignia). *(Antes: 4/8/12/16; reducidos según las maquetas, ≈ 5 px medidos → 6.)*
Grosores: hairline 1 px (borde de panel, divisores, guía del rail); foco 2 px.

**Materialidad** — `Background → Surface → Elevated → Popover → Dialog`:

| Capa | Función | Cómo se separa (prioridad) |
|---|---|---|
| **Background** | Lienzo de la app | Tono base |
| **Surface** | Cards, paneles, tablas | 1º tono (más claro/oscuro que el fondo), 2º espacio; sin borde |
| **Elevated** | Controles y regiones que se apoyan sobre una superficie (campos, pistas de segmentados, cabeceras de tabla, hover) | Tono; el campo lleva borde de control (§2.5) |
| **Popover** | Menús, combos abiertos, tooltips, paleta Ctrl+K | Tono + sombra suave (`QGraphicsDropShadowEffect`, 0/8/24 px, 12–18 %) |
| **Dialog** | Modales | Tono + sombra nativa de ventana + velo sobre la app (opacidad 32 %) |
| **Disabled** | Controles no disponibles | Tono apagado + texto atenuado (exento de contraste) |

En **modo claro** el cuerpo de panel (`card` `#FFFFFF`) sobre el fondo (`ground` `#F8F9FA`) apenas contrasta, así que **cada panel lleva un hairline** (`#E3E5E8`) y una **banda de cabecera** `card_header` (`#F4F5F7`, 32 px) con divisor inferior; los bloques clave-valor y `Metric` son un «pozo» `inset` (`#F1F2F5`). En **modo oscuro** la elevación es **más claridad** (`ground #111111 → card #1A1A1A → card_header/field #202020 → popover #262626`).

### 2.4 Movimiento

| Token | Duración | Uso |
|---|---|---|
| `motion-instant` | 0 ms | Reduce-motion; cambios de valor |
| `motion-fast` | 100 ms | Hover, pressed, foco, tooltip |
| `motion-base` | 140 ms | Cambio de estado, aparición/desaparición de popover, pill |
| `motion-slow` | 180 ms | Panel lateral, cambio de sección, diálogo |

Curvas: entrada `OutCubic`, salida `InCubic` (**salida ≈ 70 % de la entrada**). Prohibido: rebotes, zoom > 2 %, animación permanente, parpadeo. Único elemento con animación continua permitida: el indicador de progreso *indeterminado* mientras existe una ejecución real.
**Reduce motion:** si Windows tiene desactivados los efectos de animación (`SPI_GETCLIENTAREAANIMATION`), todas las duraciones pasan a `motion-instant`.
Movimiento permitido solo si comunica estado o relación espacial (ver §6).

### 2.5 Iconografía

**Lucide 1.69.0** (licencia ISC; decisión cerrada en el spec v3 §5, anotada en `THIRD_PARTY_NOTICES.md`): 32 SVG sin modificar en `src/academic_core/resources/icons/lucide/`, con `SHA256SUMS`. `ui/icons.py` los pinta con `QSvgRenderer` sustituyendo `currentColor` por el token, trazo 1,5 px, tamaños 16 (botones, paneles) y 18 (rail), caché por (nombre, color, tamaño). Los colores: `secondary` en reposo, `ink` activo, deshabilitado según la paleta. **Nunca emoji** ni símbolos tipográficos como icono (D17; `test_visual_shell_5c.py` lo comprueba en Señales, Matemáticas y Física). Todo botón solo-icono (`IconButton`) exige nombre accesible y tooltip; un botón con texto e icono usa `workspace.button_icon`, que repinta al cambiar de tema. Inventario y nombres: spec v3 §5; test `test_icons_present.py`.

## 3. Color

### 3.1 Un solo acento

**Azul acero.** Un único acento por modo; el resto es neutro. Se gasta en: relleno primario, subrayado de la pestaña activa, foco, marcador del ítem activo del rail, enlaces (`accent_text`). Nunca en decoración. El texto seleccionado **nunca va en `accent`** sobre `accent_soft` (4,38:1 en claro, no pasa): va en `ink` 600 o en `accent_text`.

### 3.2 Tema claro

Valores de `LIGHT` en `ui/theme.py` (spec v3 §4.1). Nombres de token del código.

| Token | Valor | Uso |
|---|---|---|
| `ground` (= `sidebar`) | `#F8F9FA` | Fondo de app, rail y top bar |
| `card` | `#FFFFFF` | Cuerpo de panel |
| `card_header` | `#F4F5F7` | Banda de cabecera de panel |
| `inset` | `#F1F2F5` | Bloque clave-valor, `Metric` |
| `field` | `#F4F5F7` | Fondo de campos (con borde) |
| `control` / `control_hover` / `control_pressed` | `#E3E6EC` / `#D8DCE4` / `#CDD2DB` | Botón secundario, chip |
| `hover` / `pressed` | `#EDEFF2` / `#E0E3E8` | Filas, rail, `IconButton` |
| `hairline` | `#E3E5E8` | Borde de panel, divisores, guía del rail |
| `ink` | `#111111` | Texto |
| `secondary` | `#54585D` | Texto secundario, iconos en reposo |
| `tertiary` | `#A3A3A0` | Solo deshabilitado |
| `border_control` | `#84888D` | Borde de campos (no texto, ≥ 3:1) |
| `accent` / `accent_hover` | `#3F72A7` / `#2F5A88` | Relleno primario, foco, subrayado, marcador |
| `accent_ink` | `#FFFFFF` | Texto sobre `accent` |
| `accent_text` | `#2F5A88` | Enlaces, pestaña activa, botón subtle |
| `accent_soft` (= `selection`) | `#E1E8F1` | Selección del rail y de listas |
| `badge_bg` | `#DDE3EA` | Insignia neutra del rail |
| `disabled_bg` | `#ECEDEF` | Fondo deshabilitado |
| `popover` | `#FFFFFF` | Menús, paleta |
| `shadow` | `rgba(17,17,17,0.12)` | Solo popovers y paleta |

`scrim` (velo de diálogo) sigue sin token propio (hueco ya registrado).

### 3.3 Tema oscuro

Valores de `DARK` en `ui/theme.py`.

| Token | Valor |
|---|---|
| `ground` (= `sidebar`) / `card` / `card_header` / `inset` / `field` | `#111111` / `#1A1A1A` / `#202020` / `#1E1F22` / `#202020` |
| `control` / `control_hover` / `control_pressed` | `#2A2D32` / `#33373D` / `#34373D` |
| `hover` / `pressed` | `#26282C` / `#303338` |
| `hairline` / `border_control` | `#2E2E2E` / `#6A6A6A` |
| `ink` / `secondary` / `tertiary` | `#F5F5F5` / `#A0A0A0` / `#5A5A5A` |
| `accent` / `accent_hover` / `accent_text` | `#82A8CF` / `#9DBBDA` / `#9DBBDA` |
| `accent_ink` | `#0A1A1F` |
| `accent_soft` (= `selection`) / `badge_bg` | `#1E2A36` / `#2A2D32` |
| `disabled_bg` / `popover` | `#1E1E1E` / `#262626` |
| `shadow` | `rgba(0,0,0,0.55)` |

### 3.4 Semántica (cuarentena de estado)

Color de estado **solo** en pills, validación y cifras; nunca decorativo ni como única señal (siempre texto). La pill usa el mapa S-01 de `apply_status_style` (texto corto fijo, detalle en el tooltip).

| Estado | Claro: texto / fondo | Oscuro: texto / fondo |
|---|---|---|
| Success | `#166534` / `#E6F4EA` | `#6FD08C` / `#17301F` |
| Warning | `#8A5300` / `#FFF1D6` | `#F2B84B` / `#3A2A0B` |
| Error | `#B42318` / `#FDE8E6` | `#FF8A80` / `#3D1917` |
| Info / Running | `#2F5A88` / `#E1E8F1` | `#9DBBDA` / `#1E2A36` |
| Idle / Ready | `#5C5C5A` / `#ECECE9` | `#A0A0A0` / `#262626` |

*(Info/Running sigue al nuevo acento; los demás no cambian.)*

### 3.5 Contraste verificado (calculado, WCAG 2.x)

La tabla completa son los **80 pares del Anexo A del spec v3**, comprobados para `LIGHT` y `DARK` por `tests/test_theme_contrast.py`. Pares principales, recalculados el 2026-11-21 con los valores de `theme.py` (fórmula WCAG 2.x):

| Par | Claro | Oscuro | Umbral |
|---|---|---|---|
| `ink` sobre `ground` / `card` / `card_header` | 17,91 / 18,88 / 17,31 | 17,32 / 15,96 / 14,94 | 4,5 |
| `secondary` sobre `ground` / `card` / `inset` | 6,80 / 7,16 / 6,40 | 7,22 / 6,66 / 6,30 | 4,5 |
| `accent_ink` sobre `accent` (botón primario) | 5,03 | 7,16 | 4,5 |
| `accent_text` sobre `card` / `accent_soft` | 7,15 / 5,79 | 8,75 / 7,33 | 4,5 |
| `ink` sobre `accent_soft` / `control` | 15,30 / 15,10 | 13,38 / 12,67 | 4,5 |
| `border_control` sobre `field` | 3,27 | 3,01 | 3,0 (no texto) |
| Foco (`accent`) sobre `ground` | 4,77 | 7,60 | 3,0 |
| Semántica (texto sobre su fondo) | 5,59–6,28 | 5,79–7,74 | 4,5 |
| Series 1–6 sobre `card` | 5,02–6,48 | 6,65–9,18 | 3,0 (gráfico) |

`tertiary` y los separadores decorativos están exentos por norma; **no** se usan para información.

### 3.6 Color de datos (visualización)

Serie categórica de 6 tonos, todos ≥ 5:1 sobre su superficie; **nunca el color como único canal** (etiqueta directa, patrón de trazo o marca).

| # | Claro | Oscuro |
|---|---|---|
| 1 | `#3F72A7` | `#82A8CF` |
| 2 | `#B45309` | `#F2A03D` |
| 3 | `#6D4AAE` | `#B79CF0` |
| 4 | `#B4234A` | `#F27A9A` |
| 5 | `#2F7D32` | `#6FD08C` |
| 6 | `#52616B` | `#9FB0BA` |

La serie 1 = `accent`. En código: `Tokens.series` y `theme.live.seriesN`, leídos al pintar. Ejes y rejilla: `hairline`/`secondary`; fondo de gráfica `card`. Disparo (trigger) = línea discontinua en acento + etiqueta de texto. Ninguna gráfica lleva `QColor(r, g, b)` ni `rgba(<int>…)` literal (las de Señales pasaron a tokens en la fase 5c, D11); la única escala calculada es el mapa térmico secuencial del espectrograma, porque el sistema no tiene token secuencial.

---

## 4. Componentes

Notación: alto · padding · radio · estados. Todos los estados existen en ambos temas: **default, hover, pressed, focus, disabled** (+ selected/error donde aplica).

> Revisión 2026-11-21: §4.1–4.8 y §4.11 (vacío) describen el código actual. §4.9 (diálogos), §4.10 (tooltips), §4.12 (progreso), §4.13 (paleta) y §4.14–4.15 conservan la intención de la versión anterior con los nombres de token actualizados; **no se han vuelto a medir** contra el código en esta revisión.

### 4.1 Botones

| Variante | Aspecto | Uso |
|---|---|---|
| **Primary** | Relleno `accent`, texto `accent_ink` 600; hover/pressed `accent_hover`; foco 2 px `ink` | **Una visible y habilitada por página** (D16; `test_single_primary.py` en las 20 rutas). Vive en el `PageHeader` |
| **Secondary** | Fondo `control`, texto `ink`; hover `control_hover`, pressed `control_pressed` | Acciones alternativas |
| **Subtle** | Sin fondo, texto `accent_text` 600; hover `accent_soft` | Baja jerarquía (preajustes, «Repetir») |
| **Danger** | Relleno `error_ink`, texto `ground` | Destructivas, con confirmación |

Alto 28 (Compact) / 32 (Standard y `PageHeader`); padding 0×12; radio `radius_md` 6; borde transparente de 2 px que pasa a `accent` con foco; deshabilitado `disabled_bg` + `tertiary`. Icono opcional de 16 a la izquierda con 6 px hasta el texto (`button_icon`: 4 de Fusion + 2 de relleno en el lado del texto). El botón de un `EmptyState` es primario solo si la página no tiene una primaria habilitada; si no, secundario (y se recalcula cuando la primaria cambia de habilitación).

### 4.2 Icon buttons

`IconButton` (`ui/workspace.py`): 28×28 (Compact) / 32×32 (Standard y cabeceras), icono 16, `autoRaise`, hover `hover`; el constructor **exige** nombre accesible (lanza `ValueError` si está vacío), que es también el tooltip. `icon_for(boton, nombre, icono)` crea uno que pulsa un botón existente (oculto, dentro de su layout) y copia su habilitación.

### 4.3 Navegación (IA §4)

| Elemento | Especificación (spec v3 §6) |
|---|---|
| **Rail (`NavTree`)** | 224 expandido / 64 plegado (D-1); grupos de 32 con icono 18 + etiqueta 14; subítems de 28 **sin icono**, con guía vertical `hairline` y marcador del activo; seleccionado = `accent_soft` + texto `ink` 600, radio `radius_lg`. Ajustes, Apariencia, Datos y Acerca de anclados abajo; plegado automático por debajo de 1100 px |
| **Barra de secciones** | **Eliminada** (`SectionBar`): las secciones son los subítems del rail |
| **Top bar** | 48 (D-2): marca (ancho del rail) · campo de búsqueda de 320×32 con `Ctrl K` · información de la sesión · chip de contexto (asignatura) |
| **`PageHeader`** | Cada página: fila 1 con la miga (12, tramos clicables, separador `›`) y, a la derecha, `Estado` + pill; fila 2 con el título 22/600 (elidido) y, a la derecha, secundarias → «…» → primaria. Las secundarias que no caben pasan a «…». Subtítulo opcional (solo Señales) |
| **Menú nativo y barra de estado** | Ocultos (D7); sus acciones siguen en la paleta (`Ctrl+K`, filas «comando»), en Ajustes y en el «…» de Circuitos. `F11` y los atajos `Ctrl+1…5`, `Alt+←/→`, `Ctrl+,` se conservan |

### 4.4 Cards y paneles

- **`Panel`** (`ui/workspace.py`): `card`, borde 1 px `hairline`, radio `radius_md`; cabecera `PanelHeader` de 32 en `card_header` con divisor inferior, título 14/400 y `actions` a la derecha (`IconButton`, menús). Padding del cuerpo 12 (Compact) / 16 (Standard). Opcionalmente plegable (estado en QSettings) o maximizable. Hueco entre paneles 8 / 16 según densidad.
- **Listas de temas** (`ListStack`): cuando una página tiene muchas vistas hermanas (Matemáticas, 14; Señales, 12), un `Panel` de 240 con una lista de filas de 28 sustituye a la barra de pestañas; solo la vista visible fija el ancho mínimo.
- **Panel «Árbol académico»** (Aprender): 248, con `plus`/`trash-2` en la cabecera.
- **Panel lateral** (Tutor/Inspector): sin cambios, §4.14.

### 4.5 Tabs y segmented controls

- **Tabs de contenido** (`Tabs`, `role="content-tabs"`): alto 32, padding 0×12, texto 14 `secondary`; activa 14/600 `accent_text` con subrayado de 2 px `accent`; divisor inferior `hairline`; sin fondo de pastilla. Solo la pestaña visible fija el mínimo (`fit_to_current`).
- **Botones de sección** (`role="section"`): solo en el panel «Circuito» de Circuitos (D-7), checked = `accent_soft` + `accent_text`.
- **Segmented**: sin uso actual.

### 4.6 Campos (inputs)

Selectores: `QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit`. Fondo `field`, borde 1 px `border_control` (3:1), radio `radius_md`, padding 7×11 (foco: borde 2 px `accent`, padding 6×10); deshabilitado `disabled_bg` + `tertiary`. **Etiqueta encima del campo** (13 `secondary`, rol `key`, con `setBuddy`), 4 de hueco (D8; comprobado en Lógica digital y Aeroespacial por `test_single_primary.py`). Unidades como etiqueta a la derecha del campo. Combos con textos largos: `AdjustToMinimumContentsLengthWithIcon` para que el ancho lo ponga el panel.

### 4.7 Tablas

Cabecera en `field`, 13/600 `secondary`, divisor inferior `hairline`; filas 28 (Compact) / 36 (Standard); sin cebra; selección `accent_soft` con texto `ink`; rejilla `hairline`. Cifras alineadas a la derecha con `tnum` donde la tabla las tiene. Cabeceras elididas (`Nom…`) cuando no caben, nunca cortadas.

### 4.8 Badges y estado

- **Pill de estado** (`QLabel[role="pill"]`): alto **24 fijo**, radio 12, padding 0×10, 12/600; política `Fixed` en vertical y `Maximum` en horizontal (D1, D5, D6). Colores de §3.4 por `state`. Vive en el `PageHeader`, precedida de la etiqueta `Estado`; su texto lo fija `apply_status_style` (mapa S-01), con el detalle largo en el tooltip.
- **Insignia del rail**: alto 20, `badge_bg`, 12/600.

### 4.9 Diálogos
Estructura obligatoria: **Título** (18/600, `DialogTitle`) · **Contexto** (Secondary, una línea: qué y sobre qué) · **Contenido mínimo** · **Acciones**.
Ancho 400 (confirmación) / 480 (formulario) / 640 (contenido rico); padding 24; radio `radius_xl`; velo `scrim` (sin token, ver §3.2); aparición `motion-slow`.
Acciones alineadas a la derecha; **primaria a la izquierda del grupo** (convención de Windows: afirmativa primero), secundaria a continuación; una sola primaria; destructiva con texto explícito (*Eliminar asignatura*), nunca «OK/Yes».
Comportamiento: foco inicial en el primer campo o en la acción segura; `Esc` cancela; `Enter` activa la primaria salvo en áreas de texto; **el botón por defecto de un diálogo destructivo es Cancelar**; errores en línea junto al campo. No se usan `QMessageBox` genéricos cuando un diálogo contextual aporte más.

### 4.10 Tooltips
Popover pequeño: `popover`, radio `radius_md`, Caption 12, padding 6×10, máx. 280 px, retardo 500 ms, `motion-fast`. **Nunca** único portador de información esencial (sintaxis, unidades → van en helper text).

### 4.11 Estados vacío, error, carga
| Estado | Estructura |
|---|---|
| **Vacío** | `EmptyState`: icono 24 `secondary` (opcional) · título 16/600 · texto 13 `secondary`, ambos con ajuste de línea y alto reservado (D12) · ancho máx. 360 · un botón (primario solo si la página no tiene primaria habilitada, §4.1); padding vertical 32 |
| **Error** | Icono de error · problema en una frase · acción de recuperación · detalle técnico colapsable (código `UiError`); solo mensajes UI-safe |
| **Cargando** | Esqueleto o progreso ligado a la tarea real; indeterminado solo si no hay porcentaje; sin *spinners* decorativos |
| **Offline** | Badge + explicación de qué se degrada (backend opcional no disponible) |

### 4.12 Progreso
Lineal de 4 px, pista `field`, relleno `accent`, radio `radius_full`; determinado cuando el motor informa avance; indeterminado (animación 1.2 s) solo durante una ejecución real; texto de estado asociado.

### 4.13 Command / search (Ctrl+K)
Popover centrado 640 px, `popover`, radio `radius_xl`, sombra suave. Campo grande (Body-large 16) sin borde; grupos con cabecera Caption; filas 40 px con icono + título + ruta secundaria; selección `accent_soft`; filas de tipo ruta y de tipo **comando** («Pantalla completa», «Información de la sesión», «Módulos de circuitos…»); recientes al abrir; atajos visibles a la derecha; `↑/↓` navega, `Enter` abre el **seleccionado**, `Esc` cierra; estado vacío con sugerencias.

### 4.14 Paneles laterales
Tutor / Inspector / Actividad (IA §4.4): 360 px, cabecera con título + cerrar, contenido desplazable, `Esc` cierra; el panel Tutor muestra el estado *verified / unverified / rejected* como badge y nunca contenido no verificado como respuesta.

### 4.15 Otros
- **Checkbox/radio/switch:** radio `radius_sm`, marcado en `accent`.
- **Scrollbars:** 8 px, aparecen al pasar el ratón (auto-ocultas), sin flechas, pulgar `secondary`.
- **Menús:** `popover`, selección `accent_soft`, radio `radius_md`, atajo a la derecha en Caption.
- **Separadores:** `hairline` 1 px o espacio; preferir espacio.

---

## 5. Patrones de composición

| Patrón | Regla |
|---|---|
| **Página** | `PageHeader` (miga, título 22, pill, acciones) + paneles; margen 12; Ajustes en columna de 720 máx.; **una página propia por ruta** (20 rutas, 20 widgets) |
| **Workspace de ingeniería** | 3 zonas: parámetros (izq., 320) · visualización (centro, flexible) · resultados (der./abajo); herramientas en barra superior; historial/replay en panel lateral |
| **Formulario** | Etiqueta arriba, una columna, 16 entre campos, acciones al pie; validación en línea |
| **Home** | Composición editorial: una acción primaria (*Continuar*), datos reales, **sin cuadrícula de cards** |
| **Resultado de ejecución** | Cabecera con estado + digest; cifras con unidad como elemento principal; visualización; detalle técnico colapsado |

---

## 6. Movimiento funcional (catálogo)

| Situación | Efecto | Token |
|---|---|---|
| Hover / pressed / foco | Cambio de overlay | fast |
| Aparición / desaparición de popover, tooltip, paleta | Fade + desplazamiento vertical 4 px | base |
| Cambio de sección | Fade cruzado del contenido (sin deslizar el rail) | slow |
| Panel lateral | Deslizamiento horizontal + fade | slow |
| Diálogo | Fade + escala 0.98→1 (solo si el diálogo es ventana sin relayout; si no, solo fade) | slow |
| Cambio de estado (pill) | Cross-fade de color/etiqueta | base |
| Ejecución | Progreso real; aparición del resultado con fade | base |
Todo con `reduce-motion` → `instant`.

---

## 7. Accesibilidad (requisitos del sistema)

1. **Foco visible siempre**: anillo de 2 px `accent` (3:1 mínimo) en todo control, ítem de lista, pestaña y celda. Prohibido `outline: 0` sin sustituto (corrige S-02).
2. Objetivo mínimo de puntero 32×32 px.
3. Orden de tabulación = orden visual; `F6` cicla regiones.
4. Toda información transmitida por color lleva texto o icono.
5. Todos los controles solo-icono y paneles llevan `accessibleName`/`accessibleDescription`.
6. Contraste según §3.5 verificable por script en CI de diseño (tabla de pares como test).
7. Respeta *reduce motion* y el modo oscuro/claro del sistema.

## 8. Implementación (contrato para el Prompt 4)

- **Extender, no reemplazar, `theme.py`:** desde la fase 1 del sistema visual (2026-11-20) `Tokens` incluye tipografía (`font_*`), radios (`radius_*`), espaciado (`space`), alturas de control (`control_compact`/`control_standard`) y movimiento (`motion_*`, iguales a `ui/motion.py`). Algunos tamaños del QSS siguen literales (p. ej. 13 px en cabeceras de tabla, 8 px en `KeyValueGrid`). Se mantiene `apply_status_style` y el mecanismo de regenerar QSS.
- **Los nombres de token canónicos son los del código** (`ground`, `card`, `card_header`, `inset`, `field`, `control`, `hairline`, `ink`, `secondary`, `tertiary`, `accent*`, `*_bg/_ink`…), los que usa este documento desde la revisión 2026-11-21. Equivalencia con los nombres de la primera versión: `bg→ground`, `surface→card`, `elevated→field`, `divider→hairline`, `text→ink`, `text-secondary→secondary`, `text-disabled→tertiary`, `accent-on→accent_ink`, `accent-soft→accent_soft`.
- Componentes reutilizables nuevos (en `ui/`): `StatusPill`, `Section/Panel`, `ResultView`, `EmptyState`, `Notice`/`ContextDialog`, `CommandPalette`, `NavTree` (sustituye a `NavRail`), `Segmented`, `FocusRing`, `run_task()`.
- Se elimina `* { font-size }`; los roles se asignan por propiedad `role` (`display|title|section|body|secondary|caption|numeric`).
- Colores de datos y de `OrbitView`/`WaveformWidget` leen `current_tokens()`.
- Tests: contraste de pares (§3.5) y ausencia de hex fuera de `theme.py`.
- `DESIGN.md` es un puntero a este documento (fase 6, 2026-11-21).

## 9. Decisiones y puntos abiertos

| Decisión | Motivo |
|---|---|
| Acento azul acero (`#3F72A7` / `#82A8CF`) | Sustituye al cian profundo (2026-11-20): las maquetas aprobadas usan un azul apagado; contraste comprobado (§3.5) |
| Segoe UI Variable, sin empaquetar fuentes | Nativo Win11, cero licencias nuevas |
| Hairline en paneles + banda de cabecera; borde de control en campos | Las maquetas delimitan cada panel; en claro, el tono solo no lo separa del fondo |
| Sombra solo en popovers/paleta | Único sitio donde Qt la da bien y aporta jerarquía real |
| Primaria a la izquierda en diálogos | Convención de Windows |
| **Cerrada:** Lucide 1.69.0 (ISC) | Spec v3 §5; 32 SVG vendorizados con sumas |
| **Cerrada:** densidad por página | Spec v3 §4.3 (§2.2 de este documento) |
| Una página propia por ruta; `PageHeader` en cada página | Spec v3 §8.0 y §6.4; la primaria sale de las barras de herramientas |
| **Abierta:** escala de texto del sistema de Windows (Settings › Accessibility) | Qt no la lee; evaluar en el Prompt 11 |

---

## 10. Kit de workspace (Prompt 6)

Implementado en `ui/workspace.py` y usado por Circuits, Aerospace y Digital Logic.

| Componente | Uso | Notas |
|---|---|---|
| `Panel` | Zona titulada de un workspace (Setup, Waveform, Results…) | §4.4: `card`, hairline, radio 6, cabecera `card_header` de 32 con título 14/400; `actions` aloja controles propios de la zona |
| `Metric` | Un valor medido con su unidad | Fondo `inset`, hairline, radio 6; etiqueta 12, cifra 18/600 con `tnum`, unidad 13; nombre accesible «Etiqueta: valor unidad»; `—` cuando no hay valor |
| `PageHeader` | Miga, título, pill y acciones de la página | §4.3; `set_primary` (una), `add_secondary`, `add_transient` (visible solo habilitada, p. ej. «Cancelar»), `set_secondary_shown`, `add_overflow`/`add_overflow_button` |
| `IconButton`, `icon_for`, `button_icon` | Botones con icono | §4.2 y §2.5 |
| `Tabs`, `ListStack`, `fit_to_current` | Vistas hermanas | §4.5 y §4.4 |
| `mirror_action`, `menu_button` | Menús «Texto ▾» y «…» que pulsan botones existentes | Copian habilitación y tooltip; los botones originales siguen existiendo, ocultos |
| `KeyValueList` | Hechos alineados (contexto, topología) | Clave secundaria 13, valor seleccionable |
| `EmptyState` | Estado vacío con siguiente paso | §4.11 |

Modelo de zonas por workspace: **Context** (qué objeto) → **Inputs** → **Tools** (barra superior) → **Visualization** → **Results/Instruments** → **History/Replay**. Los paneles se separan por espacio y tono; los divisores redimensionables (`QSplitter`) solo aparecen donde el usuario reparte espacio entre zonas (Digital Logic).

Casillas (`QCheckBox`/`QListWidget::indicator`): borde `border_control`, marcadas en `accent`.

## 11. Laboratorios (Prompt 7)

Un solo esqueleto para Analysis (Simulation), Lab (Virtual Lab), Digital Logic y Aerospace: **Experiment → Setup → (barra de herramientas) → Visualization → Instruments → Results**. Implementado en `ui/lab_view.py` (`LabKit`, `RunPresenter`, `PlotView`) sobre el kit de workspace.

| Zona | Contenido | Fuente |
|---|---|---|
| Experiment | Qué se estudia (sesión y circuito; en Analysis, el circuito que fija el análisis, solo lectura) | Servicios |
| Setup | Análisis y estímulos/parámetros; un parámetro solo aparece si el análisis lo usa | Entrada del usuario |
| Acciones | En el `PageHeader` de la página (primaria, secundarias, «…») + **estado** en la pill; sin fila de toolbar (D1) | — |
| Visualization | Gráficas de datos reales (osciloscopio, Bode ganancia/fase, barrido); si no hay datos dice «Nothing to plot» | `ScopeData`, `BodeData`, `SweepData` |
| Instruments | Lecturas escalares con unidad (`Metric`) y tabla de mediciones | `Scalar`, `ComplexScalar`, `MeasurementRow` |
| Results | Cabecera del run (id, estado, motor, digest) y el **log máquina** a un clic | `LabRunSummary` |

**Estados** (texto de la pill; el enum `UiState` no cambia): `READY` · `RUNNING…` (experimento en ejecución) · `COMPUTING…` (re-derivar una traza para explicarla) · `SUCCESS` · `WARNING` · `ERROR <código>`. **Paused** y **Offline** no se muestran: los motores no tienen pausa y los laboratorios corren en el motor certificado del proceso, sin dependencia remota.

**Honestidad de datos:** un valor `None` se muestra `—` con su razón en el tooltip (nunca 0); un estado `UNDEFINED` se muestra tal cual; las gráficas descartan puntos ausentes y, en escala logarítmica, x ≤ 0. Los `Decimal` se muestran con 6 cifras significativas y su valor completo en el tooltip. `PlotView` convierte a `float` solo para pintar.

**Plot:** ejes con ticks «redondos» (`nice_ticks`; décadas en log), rejilla `hairline`, series con los colores de datos (§3.6), etiqueta directa de cada serie, descripción accesible («N points; x … y …»).
