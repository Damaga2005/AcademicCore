# Diseño: sistema visual y shell de AcademicCore (subproyecto A) — v3

> **Fecha:** 2026-11-20. **Estado:** APROBADO por el usuario (2026-11-20) /
> EN IMPLEMENTACIÓN: fases 0–4 hechas, 5a implementada (regresión amplia repetida en Linux sin fallos atribuidos a 5a, con 4 tests sin terminar y fallos previos abiertos), 5b, 5c y 5d implementadas y verificadas en Linux con sus tests y la regresión §11.2; fase 6 (documentación) hecha; fase 7 (verificación §11) hecha en Linux, **no certificada**: falta Windows, CI y la comparación lado a lado con las maquetas (ver «Registro de implementación» al final). Sustituye a v1 (`9aa96472`) y v2 (sin commit).
> **Objetivo:** máxima fidelidad a las cinco maquetas aportadas por el usuario,
> sin copiar datos inventados y sin bajar de los mínimos de accesibilidad.
> **Regla de lectura:** cada valor de este documento es normativo. Si un valor
> no está aquí, **no se inventa**: se añade antes a este spec con su motivo.
> Las desviaciones respecto a la maqueta están todas en §3.3, cada una con su
> causa.
>
> Evidencia: `docs/ux/AUDITORIA-FIDELIDAD-MAQUETAS-2026-11-20.md` (rasgos
> M1–M20, defectos D1–D17).

## 1. Alcance

**Dentro:** tokens, QSS, iconos, componentes compartidos, shell (rail,
top bar, cabecera de página), maquetación de las 20 rutas y corrección de
D1–D17.

**Fuera:**
- Subproyecto B: lienzo de esquema, Bode de doble eje, paneles «Recipe».
- Subproyecto C: calendario mensual/semanal y planificación visual.
- Motores, dominio, rutas nuevas, migraciones, contratos D6/F8/F9.
- DPI físico (S-08).

**Invariantes**, que ningún paso puede romper:
1. `routes.ROUTES` no cambia: 20 rutas, mismos `id`, `label` y `target`.
2. Atajos: `Ctrl+K`, `Ctrl+1…5`, `Alt+←`, `Alt+→`, `Ctrl+,`, `F11`.
3. Mapa S-01 de `apply_status_style` (`COMPUTING`, `NEEDS REVIEW`, `ERROR` +
   tooltip) y el enum `UiState`, sin cambios.
4. Ningún texto, número, insignia ni estado que no venga de un servicio o de
   un resultado del motor. Nada de `DETERMINISTIC CORE VERIFIED`, «Recipe»,
   fechas, valores ni `SUCCESS` de las maquetas.
5. **Una página propia por ruta** (§8.0): las 20 rutas resuelven a 20 widgets
   de página distintos. Ningún módulo comparte contenedor con otro.
6. Todas las acciones que existen hoy siguen siendo alcanzables (§8.3 reparte
   las 70 de Circuitos; §6.6, las del menú nativo).

## 2. Variante canónica

Las maquetas se contradicen. Manda esta tabla:

| Aspecto | Maquetas | Canónico |
|---|---|---|
| Selección en el rail | Clara `≈#DAE3EC` (1, 3, 4) / pizarra oscura `≈#6C6E83` (2, 5) | **Clara**: `accent_soft` + texto `ink` 600 |
| Iconos en subítems del rail | Sí en Activities…Plan; no en Summary ni en Engineering | **Sin icono** en subítems; guía vertical + marcador del activo (Engineering de la maqueta 1) |
| Idioma | Inglés | Español, en mayúscula de frase («Analizar muestreo y aliasing») |
| Prefijo de la pill | «Status: …» | Etiqueta `Estado` (Secondary 12) **a la izquierda** de la pill; el texto de la pill no cambia (S-01) |
| Campana y avatar | Presentes | **No**: la app no tiene cuentas |

## 3. Medidas

### 3.1 Método

- Maqueta 1 (`1.jpg`, 1024×559). Pantalla de la maqueta: x 115–922,
  y 38–507 (**807×469 px**), localizada por perfil de luminancia.
- **Escala k = 1,225 px lógicos por px de maqueta**: la mayúscula de las
  etiquetas del rail mide 8,0 px de maqueta, y una fuente de 14 px tiene una
  mayúscula de ≈ 9,8 px (0,7 em). La maqueta equivale a una ventana de
  ≈ 989×575 px lógicos con cuerpo de 14 px.
- Las medidas se tomaron con zoom ×3 y perfiles de píxel. Error estimado
  ±1 px de maqueta (±1,2 px lógicos) por la compresión JPEG.

### 3.2 Tabla de medidas

| Elemento | Maqueta (px) | × k | **Spec (px lógicos)** |
|---|---|---|---|
| Ancho del rail | 130,5 | 160 | **224** (D-1) |
| Alto de la top bar | 32 | 39 | **48** (D-2) |
| Campo de búsqueda (ancho × alto) | 262 × 20,7 | 321 × 25 | **320 × 32** |
| Alto de ítem de grupo del rail | 20 | 24,5 | **32** (D-3) |
| Paso entre subítems del rail | 18,7 | 23 | **28** (D-3) |
| Hueco extra antes de cada grupo | 6,3 | 7,7 | **8** |
| Mayúscula de las etiquetas del rail | 8,0 | 9,8 | **14 px** de fuente |
| Mayúscula del título de página | 12,3 | 15,1 | **22 px**, 600 |
| Mayúscula del título de panel | 8,3 | 10,2 | **14 px**, 400 |
| Mayúscula del texto clave-valor | 7,3 | 8,9 | **13 px** |
| Mayúscula del texto de la pill | 6,7 | 8,2 | **12 px**, 600 |
| Mayúscula del texto de las pestañas | 8,7 | 10,7 | **14 px** (D-4) |
| De la top bar a la mayúscula de la miga | 12,3 | 15 | Padding superior de `PageHeader` **12** |
| De la mayúscula de la miga a la del título | 19,4 | 24 | Línea de miga 20 + línea de título 30, hueco 0 |
| Del pie del título al primer panel | 10,3 | 12,6 | **12** |
| Del rail al primer panel / margen derecho | 9,5 / 8,7 | 11,6 / 10,7 | **12 / 12** |
| Hueco entre paneles | 8,3 | 10,2 | **8** |
| Alto de botón | 17,7 | 21,6 | **32** (D-3) |
| Radio de botón y de panel | ≈4 | ≈5 | **6** |
| Alto de cabecera de panel | 21,7 | 26,5 | **32** (D-3) |
| Alto de pestaña | 18 | 22 | **32** (D-3) |
| Paso de fila clave-valor | 13 | 16 | **22** (D-3) |
| Alto de la pill de estado | 14 | 17 | **24** (D-5) |
| Alto de insignia del rail | 13,3 | 16 | **20** |

### 3.3 Desviaciones justificadas

| ID | Desviación | Motivo |
|---|---|---|
| D-1 | Rail de 224 en lugar de 160 | «Circuitos electrónicos» mide **136 px** a 14/600 en Segoe UI (medido con `QFontMetrics`). 8+8+16+8+136+8+16+8+8 = 216, redondeado a la rejilla de 4 → 224 |
| D-2 | Top bar de 48 en lugar de 39 | Campo de 32 (objetivo mínimo de puntero, DS §7.2) + 8 + 8 |
| D-3 | Controles de 28–32 en lugar de 22–25 | DS §7.2: objetivo de puntero ≥ 32 (28 en Compact). La maqueta queda por debajo |
| D-4 | Pestañas de 14 en lugar de 15 | Un solo tamaño de cuerpo; la diferencia queda dentro del error de medida |
| D-5 | Pill de 24 en lugar de 17 | Qt deja de redondear si el radio supera la mitad del alto (comprobado: 18 y 22 px salen rectas, 24 y 28 redondas) |
| D-6 | Título de panel en 400 | La maqueta no usa negrita en las cabeceras; DS limita a dos pesos (400/600), y la cabecera ya se distingue por su fondo |
| D-7 | Circuitos: las cinco vistas del panel «Circuito» siguen siendo los botones de sección sobre un `QStackedWidget`, no `Tabs` (§8.3) | Nueve ficheros de test usan `view_stack` y siete los `btn_view_*`; el aspecto es el de pestañas. Se revisa con el subproyecto B (lienzo) |
| D-8 | Circuitos: «Archivo ▾» (CI-15 §18) en la cabecera de «Circuito», junto a Editar, Biblioteca y Versiones | No está en la tabla de §8.3, pero sus 20 entradas deben seguir alcanzables (invariante 6) |
| D-9 | Señales: el `PageHeader` lleva miga, título y subtítulo, sin primaria ni secundarias; cada práctica conserva su propia acción primaria (y sus «Escuchar…»/«Detener…») en su cuerpo | La primaria de §8.3 («Analizar muestreo y aliasing») solo existe en la práctica 1: en la cabecera estaría deshabilitada en 11 de las 12 prácticas. Con una práctica visible a la vez, la regla de una primaria se cumple (test por práctica) |
| D-11 | Resumen de asignatura: la cabecera compartida muestra solo la primaria «Crear asignatura…»; «Nuevo» y «Registrar nota» aparecen en Actividades, Notas y Planificación | Comportamiento ya decidido y con test antes del spec («nada que añadir desde un resumen», `test_ux_polish`, `test_ux_shell`); el spec los listaba también en Resumen |
| D-12 | Panel de contexto de Aprender de 260 (248 del panel «Árbol académico» + 12 de margen) y 220 en ventana estrecha | §6.5 da 248 al panel; el margen izquierdo de 12 lo separa del rail. La anchura estrecha (220) es la de antes |
| D-10 | Matemáticas: la navegación de pasos (`chevron-left`, `chevron-right`, `play`) va en la barra de la pestaña «Pasos», no en la cabecera de un panel «Pasos» | «Pasos» es una pestaña de `Tabs` (Pasos \| Gráfica \| Gráfica 3D), no un `Panel`; los iconos quedan junto a la posición y «Fórmulas» |

## 4. Tokens

### 4.1 Color

Muestras de la maqueta (media de 3×3 px; aproximadas por el JPEG): fondo
`#F9F9F9`, cabecera de panel `#F5F6F8`, bloque clave-valor `#EEEFF3`, botón
secundario `#DBDEE8`, campo de búsqueda `#E6E8EE`, selección del rail
`#DAE3EC`, fondo de la pill verde `#ECF3ED`, borde de panel `#E6E8E5`,
primario `#578ABF`–`#5990CA`.

Tabla normativa. Las columnas «Nuevo» marcan los tokens que no existen hoy en
`Tokens`.

| Token | Nuevo | Claro | Oscuro | Uso |
|---|---|---|---|---|
| `ground` | | `#F8F9FA` | `#111111` | Fondo de app, rail y top bar |
| `sidebar` | | `#F8F9FA` | `#111111` | = `ground` |
| `card` | | `#FFFFFF` | `#1A1A1A` | Cuerpo de panel |
| `card_header` | ✔ | `#F4F5F7` | `#202020` | Cabecera de panel |
| `inset` | ✔ | `#F1F2F5` | `#1E1F22` | Bloque clave-valor, `Metric` |
| `control` | ✔ | `#E3E6EC` | `#2A2D32` | Botón secundario, chip |
| `control_hover` | ✔ | `#D8DCE4` | `#33373D` | |
| `control_pressed` | ✔ | `#CDD2DB` | `#34373D` | |
| `field` | | `#F4F5F7` | `#202020` | Fondo de campos (con borde) |
| `hover` | | `#EDEFF2` | `#26282C` | Hover de filas, rail, IconButton |
| `pressed` | | `#E0E3E8` | `#303338` | |
| `hairline` | | `#E3E5E8` | `#2E2E2E` | Borde de panel, divisores, guía del rail |
| `ink` | | `#111111` | `#F5F5F5` | Texto |
| `secondary` | | `#54585D` | `#A0A0A0` | Texto secundario e iconos en reposo |
| `tertiary` | | `#A3A3A0` | `#5A5A5A` | Solo deshabilitado |
| `border_control` | | `#84888D` | `#6A6A6A` | Borde de campos |
| `accent` | | `#3F72A7` | `#82A8CF` | Relleno primario, subrayado de pestaña, foco, marcador del rail |
| `accent_hover` | | `#2F5A88` | `#9DBBDA` | |
| `accent_ink` | | `#FFFFFF` | `#0A1A1F` | Texto sobre `accent` |
| `accent_text` | | `#2F5A88` | `#9DBBDA` | Enlaces, pestaña activa, botón subtle |
| `accent_soft` | | `#E1E8F1` | `#1E2A36` | Selección del rail y de listas |
| `selection` | | `#E1E8F1` | `#1E2A36` | = `accent_soft` (opaco) |
| `badge_bg` | ✔ | `#DDE3EA` | `#2A2D32` | Insignia neutra del rail |
| `info_bg` / `info_ink` | | `#E1E8F1` / `#2F5A88` | `#1E2A36` / `#9DBBDA` | Pill RUNNING |
| `success_*`, `warning_*`, `error_*`, `idle_*` | | Sin cambios (`theme.py:82-91`, `117-126`) | Sin cambios | |
| `disabled_bg` | | `#ECEDEF` | `#1E1E1E` | |
| `popover` | | `#FFFFFF` | `#262626` | |
| `shadow` | | `rgba(17,17,17,0.12)` | `rgba(0,0,0,0.55)` | Solo popovers y paleta |
| `series` | | `#3F72A7`, `#B45309`, `#6D4AAE`, `#B4234A`, `#2F7D32`, `#52616B` | `#82A8CF`, `#F2A03D`, `#B79CF0`, `#F27A9A`, `#6FD08C`, `#9FB0BA` | La serie 1 = `accent` |

**Contraste:** 80 pares calculados con la fórmula WCAG 2.x, **0 fallos**
(tabla completa en el Anexo A). Reglas que salen del cálculo:
- `accent` sobre `accent_soft` da 4,38:1 en claro (no pasa): **el texto
  seleccionado nunca va en `accent`**, sino en `ink` 600 o en `accent_text`.
- `secondary` se oscureció de `#6B6B6B` a `#54585D` y `border_control` de
  `#949490` a `#84888D` para pasar sobre los nuevos fondos fríos.

### 4.2 Tipografía

Familia: `FONT_STACK` actual. En la máquina de medida, `QFontInfo` resolvió
«Segoe UI», no «Segoe UI Variable Text»; los anchos de §3.3 están medidos con
la fuente resuelta.

| Token | px | Peso | Interlineado | Uso |
|---|---|---|---|---|
| `font_display` | 28 | 600 | 36 | Saludo de Inicio |
| `font_title` | 22 | 600 | 30 | Título de página |
| `font_section` | 16 | 600 | 24 | Título de estado vacío, grupos de Ajustes, marca |
| `font_body` | 14 | 400 | 20 | Rail, botones, pestañas, campos, título de panel |
| `font_body_strong` | 14 | 600 | 20 | Ítem activo, botón primario |
| `font_secondary` | 13 | 400 | 18 | Clave-valor, etiquetas de campo, tablas |
| `font_caption` | 12 | 400/600 | 16 | Miga, pill (600), insignia (600), leyenda |
| `font_numeric` | 13/18 | 600 | — | Valor clave-valor (13) y `Metric` (18), con `tnum` |
| `font_mono` | 13 | 400 | 18 | `MONO_STACK`, solo netlist, digest y código |

Ningún texto por debajo de 12 px.

### 4.3 Espacio, radio, movimiento y densidad

- `space_1…space_9` = 4, 8, 12, 16, 24, 32, 48, 64, 80.
- `radius_sm` 4 (checkbox, insignia de atajo), `radius_md` 6 (botón, campo,
  panel, pestaña de contenido), `radius_lg` 8 (pill de selección del rail,
  popover), `radius_xl` 12 (diálogo, paleta), `radius_full` 999 (pill,
  insignia).
- `motion_fast` 100, `motion_base` 140, `motion_slow` 180 ms (= `motion.py`).
- Densidad por página (propiedad `density` del contenedor):
  - **Compact:** Circuitos, Análisis, Laboratorio, Lógica digital,
    Aeroespacial, Señales, Ejercicios, Sesiones, Plan, Dominio, Matemáticas
    y Física. Controles de 28, filas de tabla de 28, hueco entre paneles 8.
  - **Standard:** Inicio, las 4 páginas de asignatura, Biblioteca, Documentos
    y Ajustes. Controles de 32, filas de 36, hueco 16.
  - `PageHeader`, top bar y rail son iguales en las dos densidades.

## 5. Iconos

- Conjunto: **Lucide** (licencia ISC), SVG en
  `src/academic_core/resources/icons/lucide/<nombre>.svg`. La versión exacta
  se fija en el plan y se anota en `THIRD_PARTY_NOTICES.md`.
- Pintado: `QSvgRenderer` → `QPixmap` a `devicePixelRatio` 2, sustituyendo el
  `stroke="currentColor"` por el token; trazo de 1,5 px; tamaños 16 (botones,
  paneles) y 18 (rail). Caché por (nombre, color, tamaño).
- `make_icon(name, normal, active)` mantiene su firma y pasa a leer el SVG;
  los dibujos a mano de `shell.py:_path_for` se eliminan.
- Test: falla si falta algún SVG de la tabla.
- **Los nombres son de Lucide y hay que comprobarlos contra la versión
  fijada** (Lucide ha renombrado iconos, p. ej. `more-horizontal` → `ellipsis`).

| Uso | Icono |
|---|---|
| Inicio / Aprender / Practicar / Circuitos electrónicos | `house` / `graduation-cap` / `clipboard-check` / `circuit-board` |
| Ajustes / Apariencia / Datos / Acerca de | `settings` / `palette` / `database` / `info` |
| Grupo plegado / desplegado; plegar / expandir el rail | `chevron-right` / `chevron-down`; `panel-left-close` / `panel-left-open` |
| Búsqueda | `search` |
| Nuevo / Importar / Cargar / Guardar / Exportar | `plus` / `download` / `folder-open` / `save` / `upload` |
| Ejecutar o calcular / Repetir / Detener / Audio | `play` / `rotate-ccw` / `square` / `volume-2` |
| Deshacer / Rehacer / Copiar / Cortar / Pegar / Eliminar | `undo-2` / `redo-2` / `copy` / `scissors` / `clipboard-paste` / `trash-2` |
| Menú de panel / Plegar panel / Maximizar / Restaurar | `ellipsis` / `chevron-down` / `maximize-2` / `minimize-2` |
| Paso anterior / siguiente | `chevron-left` / `chevron-right` |

## 6. Shell

### 6.1 Estructura

```text
QMainWindow
└─ central: QVBoxLayout(0 márgenes, 0 hueco)
   ├─ TopBar (alto 48, ancho completo)
   │   ├─ BrandSlot (ancho = rail: 224 o 64): isotipo 20 + «AcademicCore» 16/600
   │   ├─ stretch
   │   ├─ SearchField (320×32, centrado en la ventana)
   │   ├─ stretch
   │   └─ ContextChip (alto 32) + 12 de margen derecho
   └─ QHBoxLayout
       ├─ NavTree (224 / 64)
       └─ PageStack (QStackedWidget): cada página = PageHeader + cuerpo
```

- La top bar abarca también la columna del rail, como en la maqueta: un
  divisor `hairline` de 1 px a todo el ancho bajo la top bar, y otro vertical
  a la derecha del rail, que empieza bajo la top bar.
- `SectionBar` se elimina del layout (`shell.py:186-231`; la clase se borra
  cuando ningún test la importe).
- El menú nativo y la barra de estado se ocultan (§6.6).

### 6.2 TopBar

| Parte | Especificación |
|---|---|
| Fondo / borde | `ground`; borde inferior 1 px `hairline` |
| Isotipo | 20×20: «A» geométrica de dos trazos en `accent`, dibujada como SVG propio en `resources/icons/brand.svg` (sin marca de terceros). Margen izquierdo 16 |
| Marca | «AcademicCore», `font_section` (16/600), `ink`, 8 tras el isotipo. Oculta con el rail plegado |
| SearchField | `QPushButton` `objectName="SearchButton"` (el contrato actual se mantiene), 320×32, fondo `field`, borde 1 px `hairline`, `radius_md`; icono `search` 16 `secondary` a 10 px; texto «Buscar asignaturas, circuitos…» 14 `secondary`; a la derecha, insignia «Ctrl K» (12/600 `secondary` sobre `control`, `radius_sm`, padding 2×6). Hover: borde `border_control`. Foco: borde 2 px `accent` |
| Centrado | Centro de SearchField = centro de la ventana (no del área de contenido). Si no cabe (ventana < 900 px), se alinea a la izquierda tras la marca con 24 de hueco |
| ContextChip | `objectName="ContextChip"`, alto 32, fondo `control`, `radius_md`, padding 0×12, texto 14 `ink`, prefijo de icono `graduation-cap` 16 |

### 6.3 NavTree (sustituye a `NavRail`)

Implementación: un `QWidget` con `QVBoxLayout` de botones, sin `QTreeView`:
pocos ítems y control total del pintado y del foco.

| Parte | Especificación |
|---|---|
| Contenedor | Ancho 224 (expandido) / 64 (plegado); fondo `ground`; borde derecho 1 px `hairline`; márgenes 8 izq./der., 12 arriba, 8 abajo; desplazable en vertical si no cabe |
| Grupo (Inicio, Aprender, Practicar, Circuitos electrónicos) | `QToolButton` `role="nav-group"`, alto 32, `radius_lg`, padding izq. 8; icono 18 `secondary`; texto 14/400 `ink`, a 8 del icono (empieza en x = 40 del rail); chevron 16 `secondary` a 8 del borde derecho, solo si el grupo tiene subítems. Inicio no tiene chevron |
| Hueco entre grupos | 8 extra antes de cada grupo salvo el primero |
| Subítem | `QToolButton` `role="nav-item"`, alto 28, `radius_lg`; texto 14/400 `ink` en x = 40; sin icono |
| Guía | Línea vertical 1 px `hairline` en x = 25 (centro del icono del grupo), desde el primer subítem hasta el último |
| Activo (grupo sin subítems o subítem) | Pastilla a todo el ancho interior (208 px), fondo `accent_soft`, texto 600 `ink`; en subítems, marcador de 2×16 px en `accent` sobre la guía (x = 24–26), centrado en vertical |
| Grupo que contiene el activo | Texto 600; icono en `accent_text` |
| Hover | Fondo `hover` |
| Foco | Borde 2 px `accent` (FocusRing), radio `radius_lg` |
| Plegado / desplegado | Clic en el grupo: si está plegado, despliega y navega a la última sección visitada del área (`_open_area`, sin cambios); si está desplegado y es el área actual, pliega. El estado de cada grupo se guarda en `QSettings` `shell/nav_expanded/<area>`; por defecto, todos desplegados |
| Insignias (`NavBadge`) | Píldora de 20 de alto, padding 0×8, 12/600; neutra (`badge_bg` / `secondary`) o de acento (`accent` / `accent_ink`). **Solo dos fuentes permitidas en esta fase:** Inicio → número de elementos que lista hoy la sección «Próximamente» de Inicio (mismo servicio y misma ventana de fechas; no se define una ventana nueva); Sesiones → nada (en la maqueta pone «Badges», que es texto de relleno). Valor 0 o sin dato: no se pinta |
| Bloque inferior | Divisor 1 px `hairline` con 8 de margen vertical; ítems (alto 32, icono 18): Ajustes (`settings`), Apariencia (`palette`), Datos (`database`), Acerca de (`info`). Los tres últimos navegan a `settings` y llaman a `SettingsPanel.focus_section("appearance" \| "data" \| "about")`, un método nuevo que desplaza la vista y da el foco al primer control de esa sección (las secciones ya existen: Apariencia, Datos, Acerca de, Diagnóstico) |
| Plegar el rail | Último ítem del bloque inferior: icono `panel-left-close` / `panel-left-open`, texto «Contraer». Animación `motion_slow` `OutCubic` (sin cambios) |
| Plegado (64) | Solo iconos de grupo y del bloque inferior, centrados (pastilla de 48×32); los subítems se ocultan; tooltip con la etiqueta; con `Ctrl+N` se mantiene la navegación |
| Señales públicas | `route_requested(str)` (id de área **o** id de ruta), `collapsed_changed(bool)`, `set_area(area)` y nuevo `set_route(route_id)` |
| Accesibilidad | `accessibleName` = etiqueta; los grupos exponen «expandido» o «contraído» en `accessibleDescription`; `Tab` recorre los ítems visibles; `←` pliega y `→` despliega el grupo con foco |

Corrige D2: todos los ítems llevan `QSizePolicy.Expanding` en horizontal; el
`setSizePolicy` sin efecto de `shell.py:111` desaparece.

### 6.4 PageHeader (nuevo, `ui/workspace.py`)

```python
class PageHeader(QFrame):          # objectName="PageHeader"
    crumb_clicked = Signal(str)
    def __init__(self, title: str, parent=None): ...
    def set_crumbs(self, trail: list[tuple[str, str | None]]) -> None: ...  # = TopBar.set_crumbs hoy
    def set_title(self, text: str) -> None: ...
    def set_subtitle(self, text: str) -> None: ...   # opcional; vacío = oculto
    def set_primary(self, button: QPushButton | None) -> None: ...
    def add_secondary(self, button: QPushButton) -> None: ...
    def add_overflow(self, action: QAction) -> None: ...   # menú «…»
    def set_status(self, label: QLabel | None) -> None: ...  # la pill existente de la página
```

| Parte | Especificación |
|---|---|
| Márgenes | 12 arriba, 12 izq./der., 12 abajo (hasta el primer panel) |
| Fila 1 (alto 20) | Miga 12/400 `secondary`; tramos clicables con hover `ink` y subrayado; separador «›» `secondary` con 6 a cada lado; último tramo `ink`. A la derecha: `Estado` 12/400 `secondary` + 8 + pill |
| Fila 2 (alto 32) | Título 22/600 `ink`, con elipsis si no cabe (tooltip con el texto completo). A la derecha, de izquierda a derecha: secundarias → «…» → primaria, con 8 de hueco |
| Subtítulo | 13/400 `secondary` bajo el título, 4 de hueco. Solo en Señales («Laboratorio de Señales y Sistemas (ETSETB / UPC)») |
| Botón secundario | 32 de alto, fondo `control`, `radius_md`, padding 0×12, icono 16 `ink` + 6 + texto 14/400 `ink`; hover `control_hover`; pressed `control_pressed`; deshabilitado `disabled_bg` + `tertiary` |
| Botón primario | Igual, con fondo `accent` y texto/icono `accent_ink` 600; hover y pressed `accent_hover`; foco 2 px `ink` |
| Menú «…» | `IconButton` (`ellipsis`) 32×32; `QMenu` con las acciones de `add_overflow` |
| Desbordamiento | Si las secundarias no caben, las últimas pasan al «…» en orden inverso. La primaria y la pill nunca se ocultan |
| Regla de una primaria | `set_primary` admite como mucho un botón. Un test recorre las 20 rutas y falla si hay más de un `class="primary"` **visible** por página (D16) |
| EmptyState frente a primaria | El botón de un `EmptyState` lleva `class="primary"` solo si la página no tiene primaria o si está deshabilitada; si no, `class` vacío (secundario) |

La miga sale de la `TopBar` (`TopBar.set_crumbs` pasa a `PageHeader`), con
los mismos textos que hoy (`crumb_texts`).

### 6.5 ContextChip y panel de contexto (Aprender)

El árbol académico de las páginas de asignatura pasa a ser un `Panel` titulado
«Árbol académico», de 248 de ancho, cuya cabecera lleva `IconButton` `plus`
(«Añadir nivel…», hoy `btn_add`) y `trash-2` («Eliminar», hoy `btn_del`).
«Crear asignatura…» (hoy `btn_create_subject`) pasa a ser la **primaria** del
`PageHeader` de Resumen, Actividades, Notas y Planificación (D3).

### 6.6 Menú nativo y barra de estado (D7)

Inventario actual (`main_window.py:338-356`, `640-666`) y acceso alternativo:

| Acción | Acceso tras el cambio |
|---|---|
| Ver › Apariencia (sistema/claro/oscuro) | Ajustes › Apariencia (ya existe) + rail › Apariencia |
| Ver › Pantalla completa (`F11`) | `fullscreen_action` se añade a la ventana con `self.addAction(...)` para conservar `F11` + comando de paleta «Pantalla completa» |
| Ver › Información de la sesión (`session_dock`) | Comando de paleta «Información de la sesión» + botón en Ajustes › Diagnóstico |
| Ir › (11 destinos) | Rail + paleta (los destinos ya están en la paleta) |
| Ir › Circuitos electrónicos: Módulos… | Comando de paleta «Módulos de circuitos…» + entrada en el «…» de Circuitos |

Implementación: `self.menuBar().setVisible(False)`. Los objetos `QMenu` y
`go_menu` **se conservan**: `test_product_navigation.py:26,35` y
`test_product_windows.py:54` los recorren y siguen siendo válidos.
`statusBar().hide()`; la ruta de la BD ya se ve en Ajustes › Datos.

`SearchDialog` gana un tercer tipo de fila, `("command", callable)`, con las
etiquetas «Pantalla completa», «Información de la sesión» y «Módulos de
circuitos…», que se filtran por texto como las rutas.

## 7. Componentes del cuerpo

### 7.1 Panel y PanelHeader (`ui/workspace.py:Panel`)

| Parte | Especificación |
|---|---|
| Marco | `QFrame#Panel`: fondo `card`, borde 1 px `hairline`, `radius_md` |
| Cabecera | Alto 32, fondo `card_header`, divisor inferior 1 px `hairline`, esquinas superiores `radius_md`; padding 0×12; título 14/400 `ink` (`PanelTitle`); a la derecha, `actions` (`QHBoxLayout`, hueco 4) |
| Cuerpo | Padding 12 (Compact) / 16 (Standard); hueco 8 / 12 |
| Acciones de cabecera | Solo `IconButton` o botón subtle con manejador real. **Prohibido** poner iconos sin acción para imitar la maqueta (⛶ ⧉ 🗑 ⤢) |
| Plegable | `Panel(title, collapsible=True)`: chevron `chevron-down` / `chevron-right` como última acción; plegado = solo cabecera; estado en `QSettings` `panel/<page>/<title>` |
| Maximizable | `Panel(title, maximizable=True)`: `maximize-2` oculta los otros paneles de la página y `minimize-2` los restaura. Solo en «Circuito» (Circuitos) y «Visualización» (Análisis, Laboratorio) |

### 7.2 IconButton (nuevo)

28×28 (Compact) o 32×32 (Standard), icono 16 `secondary`; hover fondo
`hover` e icono `ink`; pressed `pressed`; `radius_md`; `accessibleName` y
tooltip **obligatorios**: el constructor exige `name: str` y falla con
`ValueError` si recibe una cadena vacía.

### 7.3 Tabs (nuevo; sustituye al estilo actual de `QTabBar` dentro de paneles)

`QTabBar` con `role="content-tabs"`: alto 32, padding 0×12, texto 14/400
`secondary`; activo 14/600 `accent_text` con subrayado de 2 px `accent` a
todo el ancho de la pestaña; hover texto `ink`; divisor inferior 1 px
`hairline` a todo el ancho del panel. Sin fondo de pastilla. Aplica a:
Captura | Editor de circuito (Lógica), Pasos | Gráfica | Gráfica 3D
(Matemáticas), Magnitudes… (Física), Muestras x[n] | Espectro… (Señales) y
Esquema | Componentes | Netlist | Transformar | Control (Circuitos).

### 7.4 Listas de temas (D10, D15)

Las 14 pestañas de Matemáticas y las 12 prácticas de Señales pasan a un
`Panel` izquierdo «Temas» / «Prácticas» de 240 de ancho, con un
`QListWidget` de filas de 28, texto 14 y selección `accent_soft` + 600. Las
etiquetas no cambian.

### 7.5 KeyValueGrid (evolución de `KeyValueList`)

Bloque con fondo `inset`, borde 1 px `hairline`, `radius_md` y padding 8×12.
Fila de cabecera opcional (clave 13/400 `ink` + valor a la derecha) con
divisor inferior. Filas de 22: clave 13/400 `secondary` a la izquierda, valor
13/600 `ink` con `tnum` a la derecha. El valor se colorea (`success_ink`,
`error_ink`…) **solo** si se pasa un `UiState` real. Dos bloques en paralelo
con 8 de hueco cuando el panel mide ≥ 480 px.

### 7.6 Metric

Fondo `inset`, borde 1 px `hairline`, `radius_md`, padding 8×12; etiqueta
12 `secondary`, valor 18/600 `tnum`, unidad 13 `secondary`.

### 7.7 StatusPill

QSS `QLabel[role="pill"]`: `min-height: 24px; max-height: 24px;
border-radius: 12px; padding: 0 10px; font-size: 12px; font-weight: 600;`.
Política de tamaño `Fixed` en vertical y `Maximum` en horizontal, para que no
se estire (D1, D6). Colores por estado: sin cambios.

### 7.8 EmptyState

Icono 24 `secondary` (opcional), título 16/600 `ink`, texto 13 `secondary`,
`wordWrap` en ambos (D12), ancho máximo 360 centrado, botón según §6.4.
Padding vertical 32.

### 7.9 Campos

Alto 32 (Standard) / 28 (Compact); fondo `field`; borde 1 px
`border_control`; `radius_md`; padding 0×10; foco con borde 2 px `accent` y
padding 0×9. Selectores QSS: `QLineEdit, QTextEdit, QPlainTextEdit,
QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit` (añade `QDoubleSpinBox` y
`QPlainTextEdit`, D5). Etiqueta **encima** del campo, 13 `secondary`, con 4
de hueco (D8).

### 7.10 Tablas

Cabecera `card_header`, 12/600 `secondary`, alto 28; filas 28 (Compact) /
36 (Standard); sin cebra; selección `accent_soft`; borde exterior 1 px
`hairline`, `radius_md`.

### 7.11 Gráficas (base para B)

`PlotView` y las vistas de `signals_plots.py`: fondo `card`; rejilla 1 px
`hairline`; ejes y etiquetas 12 `secondary`; leyenda arriba a la derecha
dentro del área de dibujo (muestra de trazo de 16×2 + 6 + nombre 12
`secondary`, 12 de hueco entre entradas); series de `Tokens.series`. Ningún
`QColor(r, g, b)` literal (D11).

## 8. Maquetación por ruta

Notación: **P** = primaria, S = secundarias (en orden), «…» = desbordamiento,
Pill = la que hay hoy en la página. Los textos son los actuales salvo los
marcados con ✎.

### 8.0 Una página propia por módulo (decisión del usuario)

#### 8.0.1 Laboratorios

**Hoy:** Aeroespacial no tiene página propia. `OrbitPanel` vive dentro del
`QStackedWidget` de `EngineeringPanel` (`circuits.py:107-114`), las dos rutas
apuntan al mismo objeto (`main_window.py:408`: `"aerospace":
self.engineering_panel`) y se alterna con `set_workspace`
(`main_window.py:489-490`, `circuits.py:571-573`). Consecuencia medida: como
un `QStackedWidget` toma el mínimo del hijo más grande, Aeroespacial hereda los
**5424 px** de ancho mínimo de Circuitos, aunque `OrbitPanel` solo pide
**645 px**.

**Regla:** cada módulo de laboratorio es un widget de página propio, de primer
nivel en `self.tabs` y sin contenedores compartidos:

| Ruta | Widget de página | Hoy |
|---|---|---|
| `engineering/circuits` | `EngineeringPanel` (solo circuitos) | Comparte con Aeroespacial |
| `engineering/analysis` | `SimulationPanel` | Propio |
| `engineering/lab` | `VirtualLabPanel` | Propio |
| `engineering/digital-logic` | `LogicAnalyzerPanel` | Propio |
| `engineering/aerospace` | **`OrbitPanel`**, como `self.aerospace_panel` | Dentro de `EngineeringPanel` |
| `engineering/signals` | Página diferida de Señales | Propio |

**Cambios exactos:**
1. `circuits.py`: `EngineeringPanel` deja de crear `OrbitPanel` y pierde
   `workspaces`, `circuits_workspace` como contenedor intermedio y
   `set_workspace`. El layout de circuitos cuelga directamente del panel.
2. `main_window.py`: crea `self.aerospace_panel = OrbitPanel(app)`, lo añade a
   `self.tabs` como el resto de páginas y pone
   `_pages["aerospace"] = self.aerospace_panel`; se borra la rama
   `if route.target in ("circuits", "aerospace")` (`:489-490`), y `:516` pasa a
   `self.aerospace_panel.altitude_km.setFocus()`.
3. **Sin alias** `EngineeringPanel.orbit_panel`: mantenerlo ocultaría que la
   página ya no está dentro de Circuitos. Los tests se actualizan a la nueva
   intención:
   - `tests/test_ux_certification.py:95`: `win.engineering_panel.orbit_panel`
     → `win.aerospace_panel`.
   - `tests/test_ux_engineering.py:335-337`: en lugar de comprobar
     `engineering_panel.workspaces.currentWidget()`, comprueba
     `win.tabs.currentWidget() is win.aerospace_panel` (y
     `is win.engineering_panel` al volver a Circuitos).
   - `tests/test_product_aerospace.py` crea `OrbitPanel` directamente y no
     cambia.
4. Lo comprueba `test_one_page_per_route.py` (§8.0.3).

#### 8.0.2 Sesiones, Plan y Dominio

**Hoy:** las tres rutas apuntan al mismo `PracticePanel`
(`main_window.py:164-165`, `:403-404`), que alterna tres vistas con un
`QStackedWidget` (`practice.py:286-301`) mediante `set_workspace`
(`main_window.py:491-492`). Las tres heredan el mismo ancho mínimo (624 px)
y comparten estado.

**Acoplamientos que hay que conservar** (leídos en el código):

| Acoplamiento | Dónde | Cómo queda |
|---|---|---|
| «Practicar estas» del plan arranca un intento en Sesiones | `start_with` llama a `set_workspace("sessions")` (`practice.py:535-545`) | `PlanPanel.practice_requested = Signal(list)` emite `_plan_ids`; la ventana hace `navigate_to("practice/sessions")` y después `sessions_panel.start_with(ids)`. `start_with` ya no cambia de vista |
| Entregar un intento refresca dominio y plan | `practice.py:669-670` | `SessionsPanel.attempt_submitted = Signal()`; la ventana llama a `mastery_panel.refresh()` y a `plan_panel.refresh()` |
| `set_workspace` refrescaba todo al cambiar de vista | `practice.py:298-301`, `437-450` | `_show_route` llama a `page.refresh()` si la página es una de las tres; cada `refresh()` refresca **solo** su propia vista |
| Ayudantes comunes | `_short` (`:479`), `_subjects` | `_short` pasa a función de módulo `short_text(text, n=44)`; `_subjects` a `subjects(app)` |

**Cambios exactos:**
1. `practice.py`: `PracticePanel` se sustituye por tres clases de página.
   Cada una recibe `app`, usa `app.practice` y **conserva los nombres de
   atributo actuales**, para no tocar más tests de los necesarios:
   - `SessionsPanel`: `bank_box`, `question_list`, `question_panel`,
     `result_panel`, `answer_form`, `tutor_panel`, `btn_import`, `btn_sample`,
     `btn_start`, `btn_submit`, `hint_note`, `hint_status`, `verdict_list`,
     `notice`, `status`, `state`, `attempt`, `result`, `_order`, `_start()`,
     `start_with()`.
   - `PlanPanel`: `plan_subject`, `plan_count`, `btn_plan`, `plan_list`,
     `plan_note`, `plan_snapshot`, `btn_practice_plan`, `_plan_ids`.
   - `MasteryPanel`: `mastery_subject`, `subject_metric`, `btn_rebuild`,
     `concept_table`, `concept_stack`, `mastery_note`.
   - Desaparecen `workspaces`, `sessions_workspace`, `plan_workspace`,
     `mastery_workspace` y `set_workspace`. El layout de cada vista
     (`_build_sessions`, `_build_plan`, `_build_mastery`) se monta
     directamente en su página, sin cambios de estructura en esta fase.
   - `MasteryBarDelegate` sigue en `practice.py` y lo usa `MasteryPanel`.
2. `main_window.py`: crea `self.sessions_panel`, `self.plan_panel` y
   `self.mastery_panel`; los añade a `self.tabs` con los títulos «Sesiones»,
   «Plan» y «Dominio»; pone `_pages["sessions"|"plan"|"mastery"]` a cada uno;
   borra la rama `elif route.target in ("sessions", "plan", "mastery")`
   (`:491-492`); conecta las dos señales de la tabla.
3. **Sin alias** `win.practice_panel`. Tests que se actualizan a la nueva
   intención:
   - `tests/test_ui_resizable_panels.py:130-212`: la fixture
     `_practice_panel` pasa a tres fixtures (`_sessions_panel`,
     `_plan_panel`, `_mastery_panel`); `host = panel.<x>_workspace` →
     `host = panel`; se quitan las llamadas a `set_workspace`.
   - `tests/test_ux_practice.py:359-375` (plan → práctica): se monta la
     ventana (`_win`); tras `plan_panel.btn_practice_plan.click()`, se
     comprueba `win.tabs.currentWidget() is win.sessions_panel`,
     `win.sessions_panel._order == planned` y estado `RUNNING`.
   - `tests/test_ux_practice.py:376-401`: `set_workspace("plan" |
     "mastery")` → se usa `plan_panel` o `mastery_panel` de la misma ventana,
     después de `sessions_panel.btn_submit.click()`.
   - `tests/test_ux_practice.py:409-416`: el par (ruta, vista) pasa a
     (ruta, página): `win.tabs.currentWidget() is win.<x>_panel`.
   - `tests/test_ux_certification.py:105`: `win.practice_panel` →
     `win.sessions_panel`.
   - `tests/test_ux_polish.py:107`: → `win.plan_panel.plan_snapshot`;
     `:144-146`: `question_list` en `win.sessions_panel`, `concept_table` en
     `win.mastery_panel`.

#### 8.0.3 Test de la regla

`test_one_page_per_route.py`:
- Las 20 rutas de `ROUTES` resuelven, vía `_pages[route.target]`, a **20
  objetos distintos**.
- Ninguna página contiene un `QStackedWidget` cuyos hijos sean páginas de
  otras rutas.
- `aerospace_panel.minimumSizeHint().width()` ≤ 700.
- Las páginas de Sesiones, Plan y Dominio no comparten ningún widget.

Todo §8.0 va en la **fase 0**.

**Comprobado en el código:** las demás rutas ya tienen página propia
(`main_window.py:398-408`).

**Pendiente de comprobar al implementar:** que `refresh()` por separado no
cambie lo que muestran Plan y Dominio tras una entrega. Lo cubren los tests
de `test_ux_practice.py` citados arriba.

### 8.1 Inicio y Aprender

| Ruta | Densidad | PageHeader | Cuerpo |
|---|---|---|---|
| `home` | Standard | **Sin `PageHeader`** (la maqueta no muestra Inicio; se conserva la composición editorial) | Sin cambios salvo tokens; «Añadir una asignatura» sigue siendo la única primaria |
| `learn/subject/summary`, `…/activities`, `…/grades`, `…/planning` | Standard | P «Crear asignatura…»; S «Nuevo ▾» (Tema, Entrega, Tarea, Examen), «Registrar nota» | Panel «Árbol académico» (248) + contenido |
| `learn/mastery` | Compact (página propia `MasteryPanel`) | Sin P; S «Recalcular desde la evidencia» | Paneles «Dominio» y «Conceptos» |
| `learn/library` | Standard | P «Importar archivo…»; S «Reindexar»; «…»: Generar documento, Exportar MD, Exportar HTML | El botón del `EmptyState` pasa a secundario |
| `learn/documents` | Standard | P «Guardar (nueva versión)»; S «Nuevo…», «Abrir»; «…»: Validar, Vincular…, Ciclo de vida…, Exportar MD, Exportar HTML | Cabecera del panel «Editor de bloques»: `IconButton` `undo-2` / `redo-2`. Cuerpo: «Aplicar bloque», «Eliminar bloque», «Insertar párrafo después» y «Fijar título» como secundarios Compact (D13) |
| `learn/math` | Compact | P «Calcular»; S «Ejemplo», «Copiar»; «…»: Exportar PNG, Enviar a…; «Cancelar» visible solo durante un cálculo | Panel «Temas» (§7.4) + panel de trabajo; navegación de pasos (`chevron-left`, `chevron-right`, `play`) en la cabecera del panel «Pasos» |
| `learn/physics` | Compact | P ✎ «Calcular» (sin «⚡»; el atajo `Ctrl+Intro` va al tooltip); S «Cargar muestra»; Pill: la actual «Estado: Listo para calcular» ✎ sin el prefijo, que pasa a la etiqueta `Estado` | Panel «Configuración» con Dominio y Operación **apilados** (D15) |

### 8.2 Practicar

| Ruta | Densidad | PageHeader | Cuerpo |
|---|---|---|---|
| `practice/exercises` | Compact | P «Resolver»; S «Explicar», «Paso a paso»; Pill LISTO | Sin cambios de estructura |
| `practice/sessions` | Compact (página propia `SessionsPanel`, §8.0.2) | P «Empezar intento»; S «Entregar intento», «Importar banco…», «Cargar ejemplo»; Pill LISTO | El botón del `EmptyState` («Cargar banco de ejemplo») es primario solo mientras «Empezar intento» esté deshabilitado |
| `practice/plan` | Compact (página propia `PlanPanel`) | P «Crear plan» (sale del panel izquierdo); S «Practicar estas» | — |

### 8.3 Circuitos electrónicos

| Ruta | Densidad | PageHeader | Cuerpo |
|---|---|---|---|
| `engineering/circuits` | Compact (página propia, §8.0) | P «Calcular…»; S «Nuevo circuito», «Añadir componente», **«Análisis ▾»**, **«Dispositivos ▾»**, **«Importar ▾»**; «…»: Ejercicios…, Estado de los motores, Módulos de circuitos… | Panel «Proyectos» (cabecera: `plus` = «Nuevo proyecto», `trash-2` = «Eliminar»); panel «Circuitos»; panel «Circuito» maximizable con `Tabs` Esquema \| Componentes \| Netlist \| Transformar \| Control y, en la cabecera: `undo-2`, `redo-2`, `copy`, `scissors`, `clipboard-paste` y menús «Editar ▾», «Biblioteca ▾», «Versiones ▾» |
| `engineering/analysis` | Compact | P «Ejecutar»; S «Encolar»; «…»: Cancelar, Reanudar, Arreglar (con su estado de habilitación actual); Pill LISTO | El `EmptyState` «Ejecutar análisis» pasa a secundario. «Registro de la ejecución» en la cabecera de «Resultados» |
| `engineering/lab` | Compact | P «Añadir y ejecutar»; S «Nueva sesión», «Cargar…», «Guardar…», «Repetir el último»; Pill LISTO | `LabKit` sin fila de toolbar (las acciones pasan al `PageHeader`): corrige D1 de raíz; además, `root.addWidget(splitter, 1)` |
| `engineering/digital-logic` | Compact | P «Capturar»; S «Verificar repetición», «Repetir traza»; «…»: Guardar traza…, Cargar traza…; Pill EN ESPERA | El selector «Circuito» y su descripción pasan al panel «Configuración»; `Tabs` Captura \| Editor de circuito |
| `engineering/aerospace` | Compact | P «Calcular órbita»; S «Repetir»; Pill EN ESPERA | Página propia `OrbitPanel` (§8.0). LEO/MEO/GEO siguen como subtle en «Órbita»; `EmptyState` en «Vista de la órbita» (D14) |
| `engineering/signals` | Compact | P ✎ «Analizar muestreo y aliasing»; S ✎ «Escuchar tono» (`volume-2`), ✎ «Detener audio» (`square`); subtítulo ETSETB/UPC | Panel «Prácticas» (§7.4); sin `setStyleSheet` local (`signals_lab.py:164`); `color:red` (`:499`, `:531`) → `error_ink` |

**Reparto de las acciones de Circuitos** (71 botones visibles hoy, 70 textos
únicos: «Nuevo proyecto» aparece dos veces). Es una **propuesta de
agrupación**. Criterio de aceptación: el test
`test_circuits_actions_reachable` enumera los 70 textos actuales y falla si
alguno no es alcanzable desde un botón visible, un menú o la paleta.

- **Análisis ▾:** Thévenin/Norton…, Laplace…, H(s)…, H(jω)…, Barrido…,
  Salidas…, Incertidumbre (GUM)…, Punto de trabajo…, Regla de Mason…,
  Hipótesis…, Explicar….
- **Dispositivos ▾:** Curva I-V…, Carta de Smith…, Punto Q…, Etapa…,
  Parámetros S…, Conmutación…, Conmutación BJT…, Trazador de curvas…,
  Heterounión…, Realimentación…, Estabilidad…, Compensación…, Filtros…,
  Osciladores…, Dispositivos y analógico…, Ruido del circuito…, LED…,
  Fotodetector…, Célula solar…, Láser….
- **Importar ▾:** Importar SPICE…, Importar KiCad…, Importar LTspice…,
  Importar Falstad….
- **Editar ▾** (cabecera de «Circuito»): Pegar en sitio, Duplicar, Agrupar,
  Desagrupar, Entrar, Salir, Traer, Compartir.
- **Biblioteca ▾:** Biblioteca…, Parámetros…, Bloques de serie…,
  Componentes…, Importar componentes…, Importar .lib…, Nuevo componente….
- **Versiones ▾:** Guardar versión, Versiones…, Exportar esquema….
- Los `IconButton` y los botones descritos en la tabla cubren el resto.
- Cada entrada de menú conserva su estado de habilitación actual.

### 8.4 Ajustes

| Ruta | Densidad | PageHeader | Cuerpo |
|---|---|---|---|
| `settings` | Standard | Título «Ajustes», sin acciones | Cuatro paneles (Apariencia, Datos, Acerca de, Diagnóstico), ancho máximo 720; Diagnóstico gana el botón «Información de la sesión»; nuevo `focus_section(name)` |

## 9. QSS: reglas que cambian

Fragmento normativo. `t` = `Tokens` y `s` = escala; ningún número fuera de
`Tokens`.

```css
QWidget { font-family: FONT_STACK; font-size: {t.font_body.px}px; }
QFrame#TopBar { background: {t.ground}; border-bottom: 1px solid {t.hairline}; }
QFrame#NavTree { background: {t.ground}; border-right: 1px solid {t.hairline}; }
QToolButton[role="nav-group"], QToolButton[role="nav-item"] {
  background: transparent; border: 2px solid transparent; border-radius: {t.radius_lg}px;
  color: {t.ink}; text-align: left; }
QToolButton[role="nav-group"] { min-height: 32px; padding-left: 6px; }
QToolButton[role="nav-item"]  { min-height: 28px; padding-left: 38px; }
QToolButton[role^="nav"]:hover   { background: {t.hover}; }
QToolButton[role^="nav"]:checked { background: {t.accent_soft}; font-weight: 600; }
QToolButton[role^="nav"]:focus   { border-color: {t.accent}; }
QFrame#PageHeader { background: transparent; }
QLabel#PageTitle { font-size: 22px; font-weight: 600; color: {t.ink}; }
QFrame#Panel { background: {t.card}; border: 1px solid {t.hairline}; border-radius: {t.radius_md}px; }
QFrame#PanelHeader { background: {t.card_header}; border-bottom: 1px solid {t.hairline};
  border-top-left-radius: {t.radius_md}px; border-top-right-radius: {t.radius_md}px; min-height: 32px; }
QLabel#PanelTitle { font-size: 14px; font-weight: 400; color: {t.ink}; }
QPushButton { background: {t.control}; color: {t.ink}; border: 2px solid transparent;
  border-radius: {t.radius_md}px; padding: 0 12px; min-height: 28px; }
QPushButton:hover { background: {t.control_hover}; }  QPushButton:pressed { background: {t.control_pressed}; }
QWidget[density="standard"] QPushButton { min-height: 32px; }
QTabBar[role="content-tabs"]::tab { background: transparent; color: {t.secondary};
  padding: 0 12px; min-height: 32px; border-bottom: 2px solid transparent; }
QTabBar[role="content-tabs"]::tab:selected { color: {t.accent_text}; font-weight: 600;
  border-bottom: 2px solid {t.accent}; }
QLabel[role="pill"] { min-height: 24px; max-height: 24px; border-radius: 12px; padding: 0 10px; }
```

Notas: `padding-left` del subítem (38) + borde (2) = texto en x = 40 del
interior del ítem; el pintado de la guía y del marcador lo hace `NavTree`
en su `paintEvent`, no el QSS.

## 10. Fases (un commit `[skip ci]` por fase, cada una con sus tests)

| Fase | Contenido | Termina cuando |
|---|---|---|
| 0 | Una página por ruta: Aeroespacial, Sesiones, Plan y Dominio (§8.0); D1 (`lab_view.py:720` con stretch 1; pill `Fixed` en vertical), D2, D5, D6 y D12 | `test_one_page_per_route.py` y `test_layout_defects.py` en verde |
| 1 | Tokens §4 + QSS §9 + Anexo A como test | `test_theme_contrast.py`, `test_theme_no_hex.py` |
| 2 | Iconos §5 | `test_icons_present.py` |
| 3 | `IconButton`, `Panel`/`PanelHeader`, `Tabs`, `KeyValueGrid`, `Metric`, `EmptyState`, `PageHeader` | `test_ui_components.py` |
| 4 | Shell: `TopBar`, `NavTree`, fuera `SectionBar`, menú y barra de estado ocultos, comandos de paleta | `test_shell_navtree.py`, `test_ux*`, `test_product_*` |
| 5a | Páginas que salen en las maquetas: Laboratorio, Análisis, Lógica digital | Capturas claro/oscuro + `test_single_primary` en esas rutas |
| 5b | Circuitos (D4, D15, 70 acciones) y maquetación de Aeroespacial | `test_circuits_actions_reachable`, sin scroll horizontal |
| 5c | Señales, Matemáticas, Física (D10, D11, D17) | Sin scroll horizontal; capturas en oscuro |
| 5d | Aprender, Practicar, Ajustes (D3, D8, D13, D14, D16) | `test_single_primary` en las 20 rutas |
| 6 | Actualizar `DESIGN-SYSTEM-2026.md` (acento, radios, tipografía, bordes, navegación) y `DESIGN.md` como puntero | Revisión |
| 7 | Verificación final §11 | Checklist M1–M20 clasificado |

## 11. Verificación

### 11.1 Tests nuevos (aserciones exactas)

| Test | Comprueba |
|---|---|
| `test_layout_defects.py` | Lab y Sesiones a 1440×900: alto de la pill = 24 y alto de la fila del `PageHeader` ≤ 80. Pill a 18 px de contenido → alto 24. `QDoubleSpinBox` y `QSpinBox` con el mismo `sizeHint().height()` |
| `test_theme_contrast.py` | Los 80 pares del Anexo A, con su umbral, para `LIGHT` y `DARK` |
| `test_theme_no_hex.py` | En `ui/**/*.py` salvo `theme.py`: sin `#[0-9A-Fa-f]{3,8}`, sin `QColor(<int>, …)`, sin `color:\s*(red\|white\|black\|blue\|green)`; excepciones listadas en el propio test con su motivo |
| `test_icons_present.py` | Existe cada SVG de §5 y `make_icon` devuelve un `QIcon` no nulo |
| `test_ui_components.py` | `IconButton("")` lanza `ValueError`; `PageHeader.set_primary` con un segundo botón sustituye al primero; el «…» recoge las secundarias que no caben a 900 px; `Panel(collapsible=True)` pliega a 32 de alto |
| `test_shell_navtree.py` | Las 20 rutas son alcanzables desde el rail; los ítems activos miden todos 208 de ancho expandidos; plegado a 64, los subítems no se ven; `Ctrl+1…5` siguen navegando; F11 sigue con el menú oculto |
| `test_single_primary.py` | Ninguna de las 20 rutas tiene más de un `QPushButton[class="primary"]` visible y habilitado |
| `test_no_horizontal_overflow.py` | A 1440×900, `page.minimumSizeHint().width()` ≤ ancho disponible en las 20 rutas (1176 px hoy con rail de 216; 1168 con el rail de 224). Medido con `QT_QPA_FONTDIR`: hoy fallan Circuitos 5424, Aeroespacial 5424 (heredado, §8.0), Matemáticas 1224 y Física 1180; Lógica 1115 cabe en 1168 por 53 px |
| `test_circuits_actions_reachable.py` | Los 70 textos de acción de §8.3 |

### 11.2 Regresión

```text
python -m pytest tests/test_ui*.py tests/test_ux*.py tests/test_product_*.py tests/test_f15*.py -q
```

Los tests que hoy dependen de `SectionBar` o de la miga en la `TopBar` se
**actualizan a la nueva intención** (rail o `PageHeader`), cada cambio
justificado en su commit. Nunca se borra un test para que pase.

### 11.3 Capturas

```text
QT_QPA_PLATFORM=offscreen  QT_QPA_FONTDIR=C:/Windows/Fonts  ACORE_DATA_DIR=<temporal>
QSettings.setDefaultFormat(IniFormat); QSettings.setPath(IniFormat, UserScope, <temporal>)
theme.save_mode("light" | "dark")      # apply_theme por sí solo no basta
ventana 1440×900; navigate_to(clave); esperar ≥ 0,6 s; win.grab()
```

20 rutas × 2 temas. Además, Laboratorio, Análisis y Lógica a 989×575 (el
tamaño equivalente de la maqueta) para compararlos lado a lado con las
maquetas 1, 3 y 4.

### 11.4 Checklist de fidelidad

Cada M1–M20 de la auditoría queda en **cumple** / **desviación §3.3** /
**fuera (B/C)**, con la captura que lo demuestra. Si alguno queda sin
clasificar, la fase 7 no se cierra.

### 11.5 Qué no se afirmará

DPI físico, render en ventana real (solo *offscreen*), suite completa o CI si
no se han ejecutado, ni «idéntico a la maqueta»: la fidelidad es la de las
tablas de este spec.

## 12. Riesgos

| Riesgo | Mitigación |
|---|---|
| Separar páginas compartidas rompe tests que usan `practice_panel`, `orbit_panel` o `set_workspace` | Lista cerrada de tests y de su nueva aserción en §8.0; fase 0 aislada |
| Quitar la `SectionBar` rompe tests de navegación | Fase 4 aislada; tests actualizados a la intención |
| La agrupación de las 70 acciones no encaja con el dueño del módulo | Es propuesta; el test garantiza que no se pierde ninguna |
| Nombres de Lucide renombrados entre versiones | Fijar la versión y `test_icons_present` |
| DS-2026 desfasado | Fase 6 obligatoria |
| La maqueta es más densa de lo accesible | Desviaciones D-1…D-6 documentadas |
| `QFontInfo` resuelve «Segoe UI» y no «Variable» en algunas máquinas | Anchos medidos con la fuente resuelta; holgura de 8 px en el rail |

## 13. Cierre

Al aprobarse, se invoca `writing-plans` con las fases de §10. Este documento
no contiene código de producción; los fragmentos de §6.4 y §9 son contratos.

## Anexo A. Pares de contraste (calculados, WCAG 2.x)

Script: `contrast.py` en el scratchpad de la sesión de diseño; el test de la fase 1 lo sustituye.

| Tema | Texto/elemento | Fondo | Ratio | Umbral | Resultado |
|---|---|---|---|---|---|
| Claro | `ink` #111111 | `ground` #F8F9FA | 17.91 | 4.5 | Pasa |
| Claro | `ink` #111111 | `card` #FFFFFF | 18.88 | 4.5 | Pasa |
| Claro | `ink` #111111 | `card_header` #F4F5F7 | 17.31 | 4.5 | Pasa |
| Claro | `ink` #111111 | `control` #E3E6EC | 15.10 | 4.5 | Pasa |
| Claro | `ink` #111111 | `control_hover` #D8DCE4 | 13.74 | 4.5 | Pasa |
| Claro | `ink` #111111 | `control_pressed` #CDD2DB | 12.44 | 4.5 | Pasa |
| Claro | `ink` #111111 | `inset` #F1F2F5 | 16.87 | 4.5 | Pasa |
| Claro | `ink` #111111 | `field` #F4F5F7 | 17.31 | 4.5 | Pasa |
| Claro | `ink` #111111 | `accent_soft` #E1E8F1 | 15.30 | 4.5 | Pasa |
| Claro | `ink` #111111 | `hover` #EDEFF2 | 16.39 | 4.5 | Pasa |
| Claro | `ink` #111111 | `badge_bg` #DDE3EA | 14.61 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `ground` #F8F9FA | 6.80 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `card` #FFFFFF | 7.16 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `card_header` #F4F5F7 | 6.57 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `control` #E3E6EC | 5.73 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `control_hover` #D8DCE4 | 5.21 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `control_pressed` #CDD2DB | 4.72 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `inset` #F1F2F5 | 6.40 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `field` #F4F5F7 | 6.57 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `accent_soft` #E1E8F1 | 5.81 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `hover` #EDEFF2 | 6.22 | 4.5 | Pasa |
| Claro | `secondary` #54585D | `badge_bg` #DDE3EA | 5.54 | 4.5 | Pasa |
| Claro | `accent_text` #2F5A88 | `card` #FFFFFF | 7.15 | 4.5 | Pasa |
| Claro | `accent_text` #2F5A88 | `ground` #F8F9FA | 6.78 | 4.5 | Pasa |
| Claro | `accent_text` #2F5A88 | `accent_soft` #E1E8F1 | 5.79 | 4.5 | Pasa |
| Claro | `accent_text` #2F5A88 | `card_header` #F4F5F7 | 6.55 | 4.5 | Pasa |
| Claro | `accent_text` #2F5A88 | `inset` #F1F2F5 | 6.38 | 4.5 | Pasa |
| Claro | `accent_ink` #FFFFFF | `accent` #3F72A7 | 5.03 | 4.5 | Pasa |
| Claro | `accent_ink` #FFFFFF | `accent_hover` #2F5A88 | 7.15 | 4.5 | Pasa |
| Claro | `accent` #3F72A7 | `card` #FFFFFF | 5.03 | 3.0 | Pasa |
| Claro | `accent` #3F72A7 | `ground` #F8F9FA | 4.77 | 3.0 | Pasa |
| Claro | `accent` #3F72A7 | `card_header` #F4F5F7 | 4.61 | 3.0 | Pasa |
| Claro | `border_control` #84888D | `card` #FFFFFF | 3.57 | 3.0 | Pasa |
| Claro | `border_control` #84888D | `field` #F4F5F7 | 3.27 | 3.0 | Pasa |
| Claro | `border_control` #84888D | `ground` #F8F9FA | 3.38 | 3.0 | Pasa |
| Claro | `success_ink` #166534 | `success_bg` #E6F4EA | 6.28 | 4.5 | Pasa |
| Claro | `warning_ink` #8A5300 | `warning_bg` #FFF1D6 | 5.67 | 4.5 | Pasa |
| Claro | `error_ink` #B42318 | `error_bg` #FDE8E6 | 5.59 | 4.5 | Pasa |
| Claro | `info_ink` #2F5A88 | `info_bg` #E1E8F1 | 5.79 | 4.5 | Pasa |
| Claro | `idle_ink` #5C5C5A | `idle_bg` #ECECE9 | 5.66 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `ground` #111111 | 17.32 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `card` #1A1A1A | 15.96 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `card_header` #202020 | 14.94 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `control` #2A2D32 | 12.67 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `control_hover` #33373D | 10.98 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `control_pressed` #34373D | 10.95 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `inset` #1E1F22 | 15.12 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `field` #202020 | 14.94 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `accent_soft` #1E2A36 | 13.38 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `hover` #26282C | 13.54 | 4.5 | Pasa |
| Oscuro | `ink` #F5F5F5 | `badge_bg` #2A2D32 | 12.67 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `ground` #111111 | 7.22 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `card` #1A1A1A | 6.66 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `card_header` #202020 | 6.23 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `control` #2A2D32 | 5.28 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `control_hover` #33373D | 4.58 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `control_pressed` #34373D | 4.56 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `inset` #1E1F22 | 6.30 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `field` #202020 | 6.23 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `accent_soft` #1E2A36 | 5.58 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `hover` #26282C | 5.65 | 4.5 | Pasa |
| Oscuro | `secondary` #A0A0A0 | `badge_bg` #2A2D32 | 5.28 | 4.5 | Pasa |
| Oscuro | `accent_text` #9DBBDA | `card` #1A1A1A | 8.75 | 4.5 | Pasa |
| Oscuro | `accent_text` #9DBBDA | `ground` #111111 | 9.49 | 4.5 | Pasa |
| Oscuro | `accent_text` #9DBBDA | `accent_soft` #1E2A36 | 7.33 | 4.5 | Pasa |
| Oscuro | `accent_text` #9DBBDA | `card_header` #202020 | 8.19 | 4.5 | Pasa |
| Oscuro | `accent_text` #9DBBDA | `inset` #1E1F22 | 8.28 | 4.5 | Pasa |
| Oscuro | `accent_ink` #0A1A1F | `accent` #82A8CF | 7.16 | 4.5 | Pasa |
| Oscuro | `accent_ink` #0A1A1F | `accent_hover` #9DBBDA | 8.94 | 4.5 | Pasa |
| Oscuro | `accent` #82A8CF | `card` #1A1A1A | 7.00 | 3.0 | Pasa |
| Oscuro | `accent` #82A8CF | `ground` #111111 | 7.60 | 3.0 | Pasa |
| Oscuro | `accent` #82A8CF | `card_header` #202020 | 6.56 | 3.0 | Pasa |
| Oscuro | `border_control` #6A6A6A | `card` #1A1A1A | 3.22 | 3.0 | Pasa |
| Oscuro | `border_control` #6A6A6A | `field` #202020 | 3.01 | 3.0 | Pasa |
| Oscuro | `border_control` #6A6A6A | `ground` #111111 | 3.49 | 3.0 | Pasa |
| Oscuro | `success_ink` #6FD08C | `success_bg` #17301F | 7.49 | 4.5 | Pasa |
| Oscuro | `warning_ink` #F2B84B | `warning_bg` #3A2A0B | 7.74 | 4.5 | Pasa |
| Oscuro | `error_ink` #FF8A80 | `error_bg` #3D1917 | 6.81 | 4.5 | Pasa |
| Oscuro | `info_ink` #9DBBDA | `info_bg` #1E2A36 | 7.33 | 4.5 | Pasa |
| Oscuro | `idle_ink` #A0A0A0 | `idle_bg` #262626 | 5.79 | 4.5 | Pasa |

## Registro de implementación

### Fase 0 (2026-11-20)

- §8.0.1 y §8.0.2 aplicados tal cual: `win.aerospace_panel` (`OrbitPanel`),
  `win.sessions_panel` / `plan_panel` / `mastery_panel`; sin alias.
  `PlanPanel.practice_requested` y `SessionsPanel.attempt_submitted` sustituyen
  a los acoplamientos de la tabla de §8.0.2.
- D1 (stretch 1 en `LabKit` y en Sesiones; pill `Fixed` en vertical), D2
  (`Expanding` en el rail actual), D5 (`QDoubleSpinBox` y `QPlainTextEdit` en el
  QSS), D6 (pill de 24 fijos, padding 0×10) y D12 (`EmptyState` reserva el alto
  del título partido).
- **Tests actualizados fuera de la lista cerrada de §8.0** (misma intención):
  recuento de páginas 17 → 20 en `test_ui.py`, `test_ui_authoring.py`,
  `test_ui_engineering.py`, `test_ux_shell.py` y `test_product_navigation.py`;
  `test_ux_shell.py::test_aerospace_module_lands_on_orbit_not_simulation`;
  `test_ux_practice.py::test_submit_grades_…` y el de estado vacío (dominio y
  plan se leen de su página); `test_ui_resizable_panels.py` de circuitos
  (`host = panel`).
- **Desviación del umbral de §8.0.3:** `aerospace_panel.minimumSizeHint().width()
  ≤ 700` solo se cumple con `QT_QPA_FONTDIR` (las fuentes reales). Con la
  fuente de reserva *offscreen* mide **978 px**; el test exige ≤ 700 con
  `QT_QPA_FONTDIR` y, sin él, < ancho de Circuitos y ≤ 1000.

### Fase 1 (2026-11-20)

- Tokens §4.1 en `theme.py` (`LIGHT`/`DARK`): valores nuevos de la tabla y los
  seis tokens nuevos (`card_header`, `inset`, `control`, `control_hover`,
  `control_pressed`, `badge_bg`); `accent_soft` oscuro pasa de `rgba` a opaco.
  Tokens no cromáticos de §4.2–4.3 como campos con valor por defecto
  (`font_*`, `radius_*`, `space`, `control_compact`/`control_standard`, `motion_*`).
- QSS §9 aplicado. Las reglas de `NavTree`, `nav-group`/`nav-item`,
  `PageHeader`, `PanelHeader` y `content-tabs` aún no tienen widget (fases 3–4).
  Además, por uso de token de §4: `Metric` sobre `inset` con valor de 18 px,
  `ContextChip` sobre `control` y campos con `radius_md`.
- Densidad §4.3: `main_window` pone `density` = `standard` en Inicio, las 4
  páginas de asignatura, Biblioteca, Documentos y Ajustes, y `compact` en el resto.
- **Alcance no cubierto:** los `font-size` del QSS que no tienen token (20, 18, 24,
  40 px: `CardTitle`, `SectionTitle`, `DialogTitle`, `Display`) siguen literales
  hasta las fases 3–5, donde cambian los widgets que los usan.
- Anexo A como `tests/test_theme_contrast.py` (80 pares, la fórmula se calcula
  sobre los `Tokens` vivos). `tests/test_theme_no_hex.py` con tres excepciones
  listadas: `signals_plots.py` y `signals_lab.py` (D11, fase 5c) y
  `exporta_pasos.py` (la exportación es papel blanco a propósito); el test falla
  si una excepción deja de hacer falta.

### Fase 2 (2026-11-20)

- Versión fijada: `lucide-static` **1.69.0** (2026-11-05; la más reciente con
  más de dos semanas). Tarball de npm con integridad sha512 comprobada contra el
  registro. Los 32 nombres de la tabla de §5 existen en esa versión, `ellipsis`
  incluido.
- Copiados sin cambios a `resources/icons/lucide/` con `LICENSE` (ISC), `README.md`
  y `SHA256SUMS`; anotado en `THIRD_PARTY_NOTICES.md` y en `datas` de
  `packaging/windows/academicore.spec` (el empaquetado no se ha probado).
- `ui/icons.py`: `make_icon(name, normal, active, px=16)` y `icon_pixmap` con caché
  por (nombre, color, tamaño), DPR 2 y trazo de 1,5 px a tamaño final.
  `shell.make_icon` conserva su firma y pinta a 18 px; `_path_for` eliminado. El
  rail usa `house`, `graduation-cap`, `clipboard-check`, `circuit-board` y
  `settings`, y `panel-left-close`/`panel-left-open` para plegar.
- `tests/test_icons_present.py`: existencia de los 32 SVG, sumas, `QIcon` no nulo,
  que el pintado usa el token (±1 por canal donde se solapan trazos) y el estado
  activo. Lo visual (aspecto a 16/18 px) no se ha comprobado a ojo.

### Fase 3 (2026-11-20)

- En `ui/workspace.py`:
  - **Nuevos:** `IconButton(name, icon)`, `Tabs`, `PageHeader` y `density_of`.
  - **Reescritos con la misma API:** `Panel`, `Metric`, `KeyValueList` y `EmptyState`.
    `KeyValueGrid` es otro nombre de `KeyValueList`.
  - **Uso en páginas:** ninguna página usa todavía `PageHeader` ni `Tabs`; llegan en las
    fases 4 y 5. `Panel`, `Metric`, `KeyValueList` y `EmptyState` sí cambian de aspecto
    en todas las páginas desde ya.
- Decisiones y desviaciones:
  - **Orden de argumentos de `IconButton`:** va el nombre primero para que
    `IconButton("")` lance `ValueError`, como pide §11.1. Si falta el icono, también
    lanza `ValueError`.
  - **Alto del panel plegado:** mide **34 px**, que son la cabecera de 32 más el borde
    de 1 px arriba y abajo. `PanelHeader` no lleva `min-height` en el QSS, porque Qt lo
    suma al divisor y salían 33 px. El alto lo fija `Panel`.
  - **Estado de plegado:** se guarda en `QSettings` `panel/<page>/<title>` solo si se
    pasa `page=`.
  - **Paneles sin título:** un panel sin título ni acciones no muestra la banda de
    cabecera (hay 25 `Panel()` sin título).
  - **Bloque clave-valor vacío:** `KeyValueList` sin filas se oculta, para que no quede
    una caja gris vacía. Para colorear un valor hace falta un `UiState` real; cualquier
    otra cosa da `TypeError`.
  - **Desbordamiento del `PageHeader`:** el título se queda con al menos
    min(su ancho, 240) px. Las secundarias que no caben pasan al «…» empezando por la
    última, y el título se recorta con su texto completo en el tooltip.
  - **Botón del `EmptyState`:** es primario solo si el `PageHeader` de su página no
    tiene una primaria habilitada.
- **No hecho en esta fase:**
  - los dos bloques clave-valor en paralelo a partir de 480 px (§7.5);
  - campos (§7.9) y tablas (§7.10).

  Quedan para cuando cada página los use (fase 5).
- El cuerpo de `Panel` sigue siendo un layout del propio panel (el contenido es hijo
  directo, como esperan `test_ui_exercises_*` y `test_ui_resizable_panels`); plegar
  oculta los hijos visibles y desplegar muestra exactamente esos.
- `tests/test_ui_components.py`: 17 tests.

### Fase 4 (2026-11-20)

- `ui/shell.py`:
  - `NavTree` sustituye a `NavRail`, que se conserva como alias.
    - Medidas: 224 de ancho desplegado y 64 plegado.
    - Estructura: grupos con sus secciones como subítems, y Ajustes con los atajos
      Apariencia, Datos y Acerca de en el bloque inferior.
    - Dibujo: guía vertical y marcador del activo, chevron e insignia.
    - Estado: el plegado de cada grupo se guarda en `shell/nav_expanded/<area>`.
    - Teclado: `←` pliega y `→` despliega el grupo con foco.
    - API: `items` (las 20 rutas), `subitems`, `set_route`, `set_badge`,
      `width_changed` y `settings_section_requested`.
  - `TopBar` de 48 px a todo el ancho: isotipo propio (`resources/icons/brand.svg`) y
    marca, búsqueda de 320×32 centrada en la ventana, y chip con icono.
  - `SectionBar` se borra.
- `main_window`:
  - Estructura de §6.1: barra superior, y debajo el rail junto a `page_header` + cuerpo.
  - Menú nativo y barra de estado ocultos. `F11` se queda en la ventana.
  - Paleta: tres comandos (`("command", fn)` en `SearchDialog`).
  - `focus_settings_section` responde a los atajos del rail.
  - Insignia de Inicio = número de plazos que lista Inicio (`deadlines_counted`).
- **Desviaciones y decisiones:**
  - **Un solo `PageHeader` del shell** (`win.page_header`, encima del panel de
    contexto y de la página), no uno dentro de cada página. Así `_pages[target]` sigue
    siendo la página (invariante 5 y tests de §8.0). En esta fase lleva miga y título;
    la primaria y la pill de cada ruta se conectan en la fase 5.
  - **Mensajes de la barra de estado:** siguen existiendo (`statusBar().showMessage`) y
    se ven en la barra superior (`topbar.notice`), para que no se pierdan con la barra
    oculta.
  - **Grupo que contiene el activo:** no se marca como pulsado. Lleva
    `holdsActive=true` (texto 600 e icono `accent_text`), y la pastilla es solo del
    ítem activo. Si se navega a una ruta de un grupo plegado, el grupo se despliega.
  - **Alturas de las filas del rail:** las fija el código y no el QSS, porque Qt suma
    el borde de 2 px al `min-height` de §9 y las filas medían 32 en lugar de 28.
  - **Rail a 900 px de alto:** no cabe entero (909 px), así que hace scroll. La barra
    de 8 px ocupa el margen derecho y el ítem activo conserva sus 208 px.
- Tests actualizados a la nueva intención:
  - `test_ux_shell.py`: activo por ruta; secciones en el rail en lugar de la
    `SectionBar`; miga en `page_header`; ventana de 1440 px en el test de secciones,
    porque a 800 px el rail se pliega solo.
  - `test_ux_practice.py`: Dominio activo bajo Aprender.
- `tests/test_shell_navtree.py`: 13 tests.
- **Nota de tiempos:** cada test que muestra la ventana tarda unos 14 s offscreen
  (`setStyleSheet` sobre la ventana visible tarda unos 6 s, igual que en el commit
  anterior). Un `faulthandler_timeout` de 40 s lo confunde con un cuelgue.

### Fase 5a (2026-11-21)

- **Laboratorio, Análisis y Lógica digital** llevan su propio `PageHeader` (§8.3); el
  del shell se oculta en esas rutas y `_sync_context` pone miga y título en el de la
  página (`page.page_header`). Sus migas también navegan.
  - Laboratorio: P «Añadir y ejecutar»; S «Nueva sesión», «Cargar…», «Guardar…»,
    «Repetir el último»; pill LISTO. «Explicar…» sigue en Resultados.
  - Análisis: P «Ejecutar»; S «Encolar»; «…»: Cancelar, Reanudar, Arreglar; pill LISTO.
    El `EmptyState` «Ejecutar análisis» queda secundario (regla de §6.4, ya en fase 3).
  - Lógica digital: P «Capturar»; S «Verificar repetición», «Repetir traza»; «…»:
    Guardar traza…, Cargar traza…; pill EN ESPERA. Selector «Circuito» y su descripción
    dentro de «Configuración»; `Tabs` Captura | Editor de circuito.
- `LabKit` sin fila de toolbar: `kit.page_header` ocupa su sitio (D1).
- `PageHeader`:
  - `add_overflow_button(btn)`: mueve un botón existente al «…»; la acción hace
    `click()` y copia su habilitación cada vez que se abre el menú, así la cola de
    simulaciones sigue decidiendo cuándo se puede Cancelar, Reanudar o Arreglar.
  - `minimumSizeHint` ya no suma las secundarias (pasan al «…»), así que el header no
    ensancha su página.
  - Botones a 32 de alto fijados en `_reflow` (tras el pulido la QSS los dejaba en 36
    y la fila de 32 los recortaba). Fila 1 de 24 (20 + el hueco de 4) para que la pill
    de 24 no se recorte; el alto total sigue siendo 80.
  - Dentro de una página el margen inferior es 0: el espaciado de 12 de la página es el
    hueco hasta el primer panel.
- `Tabs`: solo la pestaña visible fija el tamaño mínimo. Antes el «Editor de circuito»
  (1187 px de mínimo) obligaba a Lógica digital a 1191 px y a scroll horizontal a
  989 px; era previo a esta fase.
- **Defectos de la fase 4 vistos en las capturas y corregidos aquí:**
  - Rail: `QToolButton` centraba icono y texto en filas `Expanding`; los subítems
    salían centrados y el icono pegado al texto. `_NavButton` pinta ahora icono (x 8)
    y texto (x 34 en grupos, 40 en subítems) alineados a la izquierda.
  - `topbar.notice` (p. ej. la ruta de la base de datos) se pintaba encima de la
    búsqueda a 989 px. Ahora vive entre la búsqueda y el chip, elidido, con el texto
    completo en el tooltip.
- Tests:
  - Nuevo `tests/test_single_primary.py` (6): una primaria visible y las acciones de
    §8.3 en las tres rutas; el «…» sigue la habilitación de la cola; `EmptyState`
    secundario; selector en Configuración y `Tabs`. **Solo cubre estas tres rutas:**
    a 1440×900 otras rutas aún muestran dos primarias (Biblioteca, Documentos,
    Circuitos, Sesiones, Plan); entran en las fases 5b–5d.
  - `test_shell_navtree.py` (+2, 15): aviso largo nunca sobre la búsqueda (1440 y
    989); filas del rail alineadas a la izquierda. Los dos fallan con el `shell.py`
    de la fase 4 (`818 >= 879`, `96 <= 44`) y pasan con el nuevo.
- Capturas (§11.3) de las tres rutas en claro y oscuro a 1440×900 y 989×575, comparadas
  con las maquetas 3 y «digital logic». Diferencias que quedan, a propósito: la maqueta
  pone el editor de esquema dentro de Laboratorio y el estado como texto verde; aquí se
  conservan los paneles de `LabKit` y la pill de §6.4.
- **Verificación de la fase 5a (incompleta, no certificada):**
  - Pasan: `tests/test_single_primary.py` (6) y los 2 tests nuevos de
    `test_shell_navtree.py` (filtrados con `-k`). Comando:
    `QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR=C:/Windows/Fonts python -m pytest <fichero> -q -p no:cacheprovider`.
  - La regresión amplia (los ficheros de §11.2 más `test_circuits_ci*.py` y
    `test_e0*.py`, 9989 tests, `-n 8`) **no terminó**. Una ejecución la cortó el
    `timeout 3000` al 69 % sin resumen; hasta ahí mostraba 11 `F` y 8 `E` sin
    identificar. Otra murió con `can't start new thread` (procesos de una ejecución
    anterior). La última se detuvo a petición del usuario. **No se sabe** si esos
    fallos son de esta fase o previos: hay que repetirla (≈75 min) y comparar cada
    fallo con HEAD~1.
  - CI no se ha ejecutado (commits `[skip ci]`).
- **Repetición de la regresión amplia (2026-11-21, contenedor Linux; no certificada):**
  - Entorno: Linux, Python 3.13.18, PySide6 6.11.1 (versiones de `requirements-lock.txt`
    y `requirements-test-oracles.txt`), `pytest-xdist` y `pytest-timeout` añadidos,
    `QT_QPA_PLATFORM=offscreen`, `QT_QPA_FONTDIR=/usr/share/fonts/truetype/dejavu`, 4 núcleos.
    Sin ngspice, LTspice, pdflatex, Word ni `skrf`. No es el entorno Windows de la fase.
  - Alcance: 364 ficheros (`tests/test_ui*.py tests/test_ux*.py tests/test_product_*.py
    tests/test_f15*.py tests/test_circuits_ci*.py tests/test_e0*.py`) sobre `df66849a`.
    Una pasada única la cortó el límite de 2 h del entorno al 98 % sin resumen, así que
    se repitió en tres tandas (reparto `split -n r/3` de la lista ordenada) con:
    `python -m pytest <ficheros> -v -p no:cacheprovider -n 4 --timeout=1200 -rfEsx`.
    El `--timeout=1200` lo puso esta repetición (no es del proyecto).
  - Resultado:

    | Tanda | Pasan | Fallan | Omitidos | xfail | Tiempo |
    |---|---|---|---|---|---|
    | 1 | 3219 | 4 | 104 | 5 | 5516 s |
    | 2 | 2755 | 3 | 613 | 0 | 3498 s |
    | 3 | 2992 | 14 | 62 | 0 | 6675 s |
    | **Total** | **8966** | **21** | **779** | **5** | |

    Total recogido 9771, no 9989 como se anotó arriba; la diferencia **no está explicada**
    (posiblemente la recogida en este entorno), así que no se puede decir que se haya
    cubierto todo lo que contaba la ejecución original. Sin errores (`E`).
  - Contraste con la fase 4 (`a579e755`): la fase 5a solo cambia 7 ficheros de
    `src/academic_core/ui/` y `test_shell_navtree.py`/`test_single_primary.py`; el
    código de dominio y todos los ficheros de test que fallan son idénticos en ambos
    commits (`git diff --quiet a579e755 df66849a -- …`). Clasificación de los 21:
    - **Previos a 5a, deterministas (2):** `test_circuits_ci9_ola37_osciladores_reales.py`
      `::test_pierce_crece_a_la_tasa_del_polo` y `::test_pierce_por_debajo_de_la_critica_decae`.
      Fallan aislados en 5a y en `a579e755` (tasa medida 2948,26 1/s frente a 2927,14 1/s
      trapezoidal; −1570,25 frente a −1556,29). Defecto o tolerancia abiertos, sin investigar.
    - **Dependientes del orden (12):** `test_circuits_ci_an44_khn_nodal.py` (2, chebyshev2-pb
      etapa 1 y 2), `test_circuits_ci_an45_fliege.py` (4), `test_circuits_ci_an48_bandgap_curvatura.py`
      (5) y `test_circuits_ci_pw19_cauer.py` (2). Fallan en la regresión por residuos de
      precisión por encima de su cota (p. ej. 4,15e-24 < 1e-25) y pasan con el fichero
      aislado en 5a y en `a579e755` (23, 52, 24 y 44 pasan). Hipótesis no comprobada: un
      test deja cambiada la precisión global de mpmath. Es un defecto de aislamiento previo.
    - **Sensible a la carga (1):** `test_e01_explainable_expansion.py::test_e01_u03_logic_analyzer_transition_panel`
      (`waitUntil` de 20 s agotado con la máquina cargada). Aislado pasa en 5a y en
      `a579e755` (≈1,3 s). Toca `logic_analyzer.py`, que 5a cambia; no se reprodujo el fallo.
    - **Cortados por el `--timeout=1200` de esta repetición (5):**
      - `test_circuits_ci_an36_ciclo_limite_real.py::test_limites_recuperan_el_modelo_sin_efecto`:
        sin límite pasa en 5a (1463 s) y en `a579e755` (1448 s).
      - **Sin terminar, no verificados (4):** las tres `perf` de
        `test_circuits_ci2_diodos_sin_limites.py` (`test_sffm_con_diodo_en_tramo_sin_final_contra_rk4`,
        `test_subarmonico_de_orden_3_en_un_oscilador_forzado_contra_rk4`,
        `test_oscilador_forzado_sin_regimen_periodico_sigue_bajo_demanda_contra_rk4`; el
        gate de circuitos registra 1716–3029 s cada una) y
        `test_circuits_ci_an36_ruido_deriva.py::test_deriva_desfase_escalado_y_contra_el_oraculo_nodal`.
  - Fuera de §11.2: `test_shell_navtree.py` da 14 de 15 en este entorno.
    `test_rail_rows_read_left_aligned` falla porque el `grab()` offscreen de Linux sale con
    fondo transparente (alfa 0, leído como negro) y la comparación de luminosidad no
    detecta el texto; medido por alfa, la tinta empieza en x = 41, dentro de 36–44. Es un
    defecto del oráculo del test en este entorno, no del rail; sin corregir.
  - Conclusión acotada: ningún fallo de la regresión se ha atribuido a 5a, pero la fase
    **no queda certificada**: 4 tests sin terminar, 12 dependientes del orden, 2 fallos
    previos abiertos, recuento 9771 ≠ 9989, omitidos por herramientas ausentes, sin
    Windows, sin CI (`[skip ci]`) y sin repetir las capturas de §11.3.

### Fase 5b (2026-11-21)

- **Circuitos** (§8.3, D4, D15):
  - `PageHeader` propio: P «Calcular…»; S «Nuevo circuito», «Añadir componente»,
    «Análisis ▾» (11), «Dispositivos ▾» (20), «Importar ▾» (4); «…»: Ejercicios…,
    Estado de los motores, Módulos de circuitos… (acción de la ventana); pill EN ESPERA.
  - Sin las dos filas de botones. «Proyectos»: `plus` y `trash-2`. «Circuito»
    (maximizable): `undo-2`, `redo-2`, `copy`, `scissors`, `clipboard-paste`, «Editar ▾»
    (8), «Biblioteca ▾» (7), «Versiones ▾» (3), «Archivo ▾» (D-8). Las vistas, como
    botones de sección dentro del panel (D-7). «Resultados» lleva en su cabecera el
    estado del proyecto y la verificación de huellas.
  - Los botones originales siguen existiendo, ocultos: menús e iconos los pulsan y
    copian su habilitación y su tooltip (`workspace.mirror_action`, `menu_button`,
    `icon_for`). Así no cambian los slots ni los tests que los pulsan.
  - Ancho mínimo de la página: 5260 → 1141 px (disponible a 1440×900: 1192). La causa
    restante eran las vistas ocultas Transformar (1963) y Control (1233):
    `workspace.fit_to_current` (lo que ya hacía `Tabs`, ahora compartido) deja que solo la
    vista visible fije el mínimo.
  - Cabeceras de la tabla de cálculos elididas («Nom…») en vez de cortadas.
- **Aeroespacial** (§8.3, D14): `PageHeader` con P «Calcular órbita», S «Repetir» (sale de
  «Ejecuciones»), pill EN ESPERA; `EmptyState` en «Vista de la órbita» hasta el primer
  cálculo; la lista de ejecuciones sin scroll horizontal (elide) y su aviso con ajuste
  de línea (se cortaba).
- Tests:
  - Nuevo `tests/test_circuits_actions_reachable.py`: los 70 textos (los botones visibles
    antes de esta fase, medidos a 1440×900) alcanzables desde un botón visible o un menú;
    cada entrada reflejada apunta al botón con ese texto; la habilitación se copia;
    cabecera de §8.3; sin scroll horizontal a 1440 en Circuitos y Aeroespacial con
    Esquema, Componentes y Netlist. Con el código de 5a falla la prueba de cabecera y
    ajuste; las de alcance pasan también en 5a, como debe ser (es una invariante).
  - `test_single_primary.py`: + Circuitos y Aeroespacial (5 rutas).
- **Límites conocidos (no resueltos en 5b):**
  - ~~Con Transformar o Control visibles, Circuitos vuelve a pedir 1963 / 1233 px y hay
    scroll horizontal: es el contenido de esas páginas (subproyecto B).~~ Resuelto el
    2026-11-22 (ver «Seguimiento tras la fase 7»).
  - A 989×575 Circuitos pide 1141 px y hay scroll; §11.3 solo compara Laboratorio,
    Análisis y Lógica a ese tamaño.
- **Verificación (2026-11-21, contenedor Linux; no certificada):**
  - Entorno: Linux, Python 3.13.18, PySide6 6.11.1, `requirements-test-oracles.txt`,
    `scikit-rf` y `ngspice` instalados, `QT_QPA_PLATFORM=offscreen`, 4 procesos (`-n 4`).
    Sin pdflatex, sin la configuración regional `es_ES`, sin Windows.
  - Tests de lo tocado: `python -m pytest tests/test_circuits_actions_reachable.py
    tests/test_single_primary.py tests/test_product_aerospace.py tests/test_layout_defects.py
    tests/test_one_page_per_route.py tests/test_shell_navtree.py tests/test_circuits_ci15*.py
    -n 4 -o addopts="" -q -rfEs` → **1335 pasan, 0 fallan, 40 omitidos** (486,9 s). Omitidos:
    3 por pdflatex, 1 por `es_ES`, y 36 parámetros que el propio test excluye con su motivo
    (`touchstone_spec`: «la v1 solo admite una R»; `touchstone_yzhg`: «H y G solo con 2
    puertas», «la red es singular en ese parámetro»).
  - Regresión §11.2: `python -m pytest tests/test_ui*.py tests/test_ux*.py
    tests/test_product_*.py tests/test_f15*.py -n 4 -o addopts="" -q -rfEsx --timeout=1800`
    (con `QT_QPA_FONTDIR=/usr/share/fonts/truetype/dejavu`) → **306 pasan, 0 fallan,
    0 omitidos** (503,5 s). Es el alcance de §11.2 (33 ficheros), no los 364 de la
    repetición de 5a ni la suite completa.
  - Corregido el oráculo de `test_rail_rows_read_left_aligned` (abierto en el registro de
    5a): `_first_ink_column` captura la región de la fila desde su ventana
    (`window().grab(rect)`) en vez de `widget.grab()`, que en *offscreen* de Linux deja el
    fondo transparente. Los umbrales (36–44 y 6–10) no cambian; la tinta medida es x = 41 y
    x = 9, la misma que se midió por alfa en 5a.
  - No verificado: Windows, CI (`[skip ci]`), capturas de §11.3 de Circuitos y Aeroespacial.

### Fase 5c (2026-11-21)

- **Física** (§8.1, D15, D17): `PageHeader` propio con P «Calcular» (sin «⚡»; «Ctrl+Intro»
  en el tooltip), S «Cargar muestra» y la pill «Listo para calcular» sin el prefijo «Estado:»
  (lo pone la etiqueta de la cabecera). Panel «Configuración» con Dominio y Operación
  apilados y la etiqueta encima; paneles «Parámetros de entrada (JSON)» y «Resultados»
  (`Tabs`). El visor de pasos usa iconos `chevron-left`/`chevron-right`/`play`/`square` en
  vez de «◀ ▶ ⏸». Ancho mínimo: 1247 → 396 px (disponible 912 con el árbol de Aprender).
- **Matemáticas** (§7.4, §8.1, D10): las 14 pestañas pasan a un panel «Temas» de 240 con
  filas de 28 (`workspace.ListStack`, que conserva `addTab`/`tabText` para el estado
  guardado y los tests). `PageHeader`: P «Calcular»; S «Ejemplo», «Copiar»; «Cancelar»
  solo mientras está habilitado (nuevo `PageHeader.add_transient`); «…»: Exportar PNG,
  Enviar a…. Actúan sobre la calculadora visible y copian su habilitación; en
  «Ejercicios» quedan deshabilitados. Los botones de cada calculadora siguen existiendo,
  ocultos (atajos, slots y tests intactos). Pasos con iconos (D-10). «Ejercicios»: Tema,
  Dificultad y Semilla con la etiqueta encima y el combo «Tema» acotado. Ancho mínimo:
  1272 → como mucho 866 px en los 14 temas (disponible 912).
- **Señales** (§8.3, D10, D11, D17): `PageHeader` con el subtítulo «Laboratorio de Señales
  y Sistemas (ETSETB / UPC)», que sustituye al rótulo con `setStyleSheet` propio; sin
  primaria en la cabecera (D-9). Las 12 prácticas en un panel «Prácticas» (`ListStack`,
  mismas etiquetas). Subpestañas de gráficas como `Tabs`. Sin emoji en los botones
  (🔊 → `volume-2`, ⏹ → `square`, 📁 → `folder-open`, 💾 → `save`, ▶ → `play`, con
  `workspace.button_icon`, que repinta el icono al cambiar de tema) y textos en minúscula
  de frase («Analizar muestreo y aliasing», «Calcular adaptación con stub», antes
  «Adaptació»). `color:red` (8) → `error_ink`; 80 `QColor` RGB y 17 `rgba()` fijos de
  `signals_plots.py`/`signals_lab.py` → tokens (`_tok`, `_rgba`; series, `error_ink`,
  `success_ink`, `warning_ink`); el teclado DTMF y la etiqueta del WAV sin hoja local.
  El mapa térmico del espectrograma (`_colormap_inferno`) sigue calculado: es una escala
  secuencial de datos y el sistema no tiene token secuencial. Ancho mínimo: como mucho
  933 px en las 12 prácticas (disponible 1192); ninguna práctica tiene más de una primaria
  visible y habilitada (8, 9 y 10 no tienen ninguna).
  - El **fondo blanco** de la gráfica de muestreo en oscuro que cita la auditoría **no se
    reproduce** en este entorno ni antes ni después de 5c (captura de «Espectro Réplicas»
    en oscuro sobre 5b y sobre 5c): no se puede afirmar que esté corregido.
- `main_window._PaginaDiferida` expone el `page_header` de la página ya construida y
  conecta su miga al construirse (Matemáticas, Física y Señales son diferidas).
- Defecto encontrado y corregido durante la fase: con `icon_for`, un botón oculto fuera de
  todo layout quedaba sin padre y sus slots mantenían vivo el `PasosPanel` destruido
  (error en el teardown de `test_mathlab_latex_panel` y `test_fisica_latex_visor`). Los
  botones ocultos quedan dentro de la barra; test de regresión con `weakref`.
- Tests:
  - Nuevo `tests/test_visual_shell_5c.py` (18): cabeceras de Física y Matemáticas, lista
    «Temas»/«Prácticas», «Cancelar» transitorio, cabecera deshabilitada en «Ejercicios»,
    iconos de pasos, liberación del `PasosPanel`, sin hoja local en Señales, una primaria
    por práctica, sin pictogramas en botones de las tres rutas, colores de las gráficas
    según el tema, y sin scroll horizontal en cada tema, cada práctica y Física.
  - Nuevo `tests/test_no_horizontal_overflow.py` (§11.1): las 20 rutas a 1440×900 con su
    vista inicial. Sobre 5b falla en Matemáticas y Física (2 de 20); sobre 5c pasan las 20.
  - `test_theme_no_hex.py`: fuera las excepciones de `signals_plots.py` y `signals_lab.py`
    (ya no tienen literales) y el patrón detecta también `rgb(a)(<int>…)`.
  - `test_signals_biquad_sos.py`: el texto del conmutador pasa a «Ver fase ∠H(f)» (minúscula
    de frase, D17); la aserción es ahora de igualdad exacta.
  - Verificación del verificador: los tests de ancho leían el mínimo de la vista anterior
    (un solo `processEvents`). Con una mutación (fila original de «Ejercicios» y combo sin
    acotar, 1029 px) el test pasaba; con el layout asentado (6 pasadas) falla, como debe.
    Se endureció igual `test_no_horizontal_scroll_at_1440` de 5b.
- **Límites conocidos (no resueltos en 5c):**
  - ~~Los botones con icono y texto no tienen los 6 px entre icono y texto de §6.4 (estilo
    Fusion).~~ Resuelto el 2026-11-22: `button_icon` pinta el icono en un lienzo 2 px más
    ancho (por el lado del texto, también con el icono a la derecha); Fusion deja 4, el
    total es 6. Tests en `test_visual_shell_5c.py`: el icono sigue midiendo 16 y el hueco
    crece exactamente 2 px respecto al mismo botón sin relleno (el 4 de Fusion se midió, no
    se comprueba en el test). Capturas de §11.3 solo de estas tres rutas, en Linux.
  - Las prácticas 8–10 de Señales no tienen acción primaria; no se ha inventado una.
  - El árbol de Aprender (fuera de la página) sigue con «Crear asignatura…» primario y
    cortado («asignat»): es de la fase 5d (§6.5).
- **Verificación (2026-11-21, contenedor Linux; no certificada):** mismo entorno que 5b.
  `python -m pytest tests/test_signals*.py tests/test_mathlab*.py tests/test_fisica*.py
  tests/test_theme*.py tests/test_ui_components.py tests/test_single_primary.py
  tests/test_shell_navtree.py tests/test_one_page_per_route.py tests/test_layout_defects.py
  tests/test_circuits_actions_reachable.py tests/test_icons_present.py
  tests/test_visual_shell_5c.py tests/test_no_horizontal_overflow.py tests/test_ui*.py
  tests/test_ux*.py tests/test_product_*.py tests/test_f15*.py -n 4 -o addopts="" -q -rfEs
  --timeout=1800` (incluye la regresión §11.2) → **7201 pasan, 4 fallan, 9 omitidos**
  (843,3 s). Omitidos: parámetros que el propio test excluye («got empty parameter set»,
  «la forma de Chebyshev solo existe para el coseno»).
  - Los 4 fallos son **previos a 5c y ajenos a la interfaz**: fallan igual, aislados, sobre
    5b (`4b974bc`): `test_mathlab_oraculo_calculadoras.py::test_guia_bajo_corte_no_propaga`
    (no lanza la excepción esperada), `test_mathlab_svd_exacta.py::test_numpy_si_disponible`
    (numpy devuelve 3 valores singulares, uno 0, frente a 2), `test_mathlab_ml8.py::
    test_laplace_inversa_grado_cinco_sigue_numerica` (`UnsupportedError` por λ^5 + λ + 3) y
    `test_mathlab_puiseux_finito.py::test_contraste_secundario_con_mpmath` (error 3,7e-9 >
    1e-20). Motor de matemáticas o versiones de numpy/mpmath del entorno; sin investigar.
  - No verificado: Windows, CI (`[skip ci]`), capturas de §11.3 en Windows.

### Fase 5d (2026-11-21)

- **Aprender, páginas de asignatura** (§6.5, D3): el árbol es un `Panel` «Árbol académico»
  (248) con `IconButton` `plus` («Añadir nivel…») y `trash-2` («Eliminar») en la cabecera,
  que pulsan `btn_add`/`btn_del` (ocultos, dentro del panel). Resumen, Actividades, Notas y
  Planificación comparten `subject_header`: P «Crear asignatura…» (ya no está en el panel,
  donde salía cortada), S «Nuevo» (Tema, Entrega, Tarea, Examen) y «Registrar nota» (D-11).
  Desaparece `actions_bar`. Panel de contexto de 260 (D-12).
- **Dominio**: `PageHeader` sin primaria, S «Recalcular desde la evidencia» (sale del panel).
- **Biblioteca**: P «Importar archivo…», S «Reindexar», «…»: Generar documento, Exportar MD,
  Exportar HTML. El botón del `EmptyState` pasa a secundario (D16).
- **Documentos** (D13): P «Guardar (nueva versión)», S «Nuevo…», «Abrir»; «…»: Validar,
  Vincular…, Ciclo de vida…, Exportar MD, Exportar HTML; `undo-2`/`redo-2` en la cabecera
  de «Editor de bloques». En el cuerpo quedan Aplicar bloque, Eliminar bloque, Insertar
  párrafo después y Fijar título. «Nuevo…» deja de ser primario (D16).
- **Practicar** (§8.2): Ejercicios (P «Resolver», S «Explicar», «Paso a paso», pill LISTO),
  Sesiones (P «Empezar intento», S «Entregar intento», «Importar banco…», «Cargar ejemplo»,
  pill LISTO) y Plan (P «Crear plan», que sale del panel izquierdo; S «Practicar estas», que
  deja de ser primario). `PageHeader.set_primary` vigila la habilitación de la primaria y
  hace que los `EmptyState` de la página vuelvan a decidir su clase: el de Sesiones es
  primario solo mientras «Empezar intento» está deshabilitado (antes solo se decidía al
  mostrarse).
- **D14** (Aeroespacial) quedó resuelto en 5b (`EmptyState` y lista sin scroll horizontal).
- **Ajustes** (§8.4): ya tenía los cuatro paneles, el ancho máximo de 720 y `focus_section`;
  Diagnóstico gana «Información de la sesión».
- **D8**: Lógica digital (Ventana de captura y Disparo en rejilla de dos columnas con la
  etiqueta encima; Canal y Flanco a todo el ancho, para que la lista de canales no pierda
  alto) y Aeroespacial (Altitud y Apogeo con la etiqueta encima). Análisis ya la tenía
  encima (`WrapAllRows`).
- `PageHeader.set_secondary_shown` (retirar una secundaria según la ruta).
- Resultado medido de D16 en las 20 rutas a 1440×900: como mucho una primaria visible y
  habilitada en cada una. Dominio y Ajustes no tienen ninguna (spec).
- Tests:
  - `test_single_primary.py`: + `PHASE_5D` (10 rutas: primaria, secundarias visibles, «…»,
    pill y miga), la regla en las 20 rutas, el `EmptyState` de Sesiones (con una mutación
    —sin la vigilancia de la primaria— el test falla), el botón de Diagnóstico, los iconos
    del árbol y D8 (etiqueta encima, alineada con su campo) en Lógica y Aeroespacial.
  - Actualizados a la nueva intención: `test_ui_resizable_panels.py` («Crear plan» y
    «Recalcular…» están en la cabecera, no en el panel lateral), `test_ux_shell.py` y
    `test_ux_polish.py` (`subject_header` y la visibilidad de «Nuevo»/«Registrar nota» en
    vez de `actions_bar`; las migas de asignatura en `subject_header`), `test_ux_windows.py`
    (ancho `CONTEXT_PX`) y `test_f15_error_dialog_ui.py` (pulsa el icono `icon_del`).
- **Límites conocidos (no resueltos en 5d):** Inicio conserva su composición (sin
  `PageHeader`, §8.1); sin capturas de §11.3 de las 20 rutas en Windows.
- **Verificación (2026-11-21, contenedor Linux; no certificada):** mismo entorno que 5b.
  Los ficheros que tocan las páginas de 5d (24, buscados por nombre de panel) + todo lo de
  la verificación de 5c (incluye §11.2) + `tests/test_e0*.py`, con `-n 4 -o addopts=""
  -q -rfEs --timeout=1800` → **7755 pasan, 4 fallan, 12 omitidos** (1742,3 s). Los 4 fallos
  son los mismos 4 de `mathlab` registrados en 5c (previos, ajenos a la interfaz). Omitidos:
  3 porque no está el commit certificado `0cf3554` en el clon y 9 parámetros excluidos por
  el propio test.
  - Duración: los tests de `test_ux_shell.py` tardan 25–64 s cada uno incluso solos; el
    fichero tarda 249,8 s sobre 5b (`4b974bc`) y 262,8 s sobre 5d (una medida de cada uno):
    la lentitud es previa. Sin investigar.
  - No verificado: Windows, CI (`[skip ci]`), capturas de §11.3.

### Fase 6 (2026-11-21)

- `docs/ux/DESIGN-SYSTEM-2026.md` revisado: acento azul acero, neutros fríos, tipografía
  (`font_*` de §4.2), radios 4/6/8/12, densidad por página, hairline y banda de cabecera
  en paneles, iconos Lucide (decisión cerrada), navegación (`NavTree`, top bar de 48,
  `PageHeader`, sin barra de secciones, menú nativo oculto), botones, campos (etiqueta
  encima), tablas, pill de 24, kit de workspace (`PageHeader`, `IconButton`, `Tabs`,
  `ListStack`, `mirror_action`…). Los nombres de token pasan a ser los del código.
  §4.9–4.10 y §4.12–4.15 conservan la intención anterior con los nombres nuevos y se
  marcan como **no vueltos a medir**.
- Contraste de §3.5 recalculado con los valores de `theme.py` (fórmula WCAG 2.x, script
  propio): todos los pares listados pasan su umbral. La tabla completa sigue siendo el
  Anexo A y `test_theme_contrast.py`.
- Comprobación: un script compara los 37 pares token/valor de las tablas §3.2 y §3.3 del
  documento con `LIGHT`/`DARK` de `theme.py`: 0 discrepancias. El resto del texto se
  revisó a mano, sin comprobación automática.
- `DESIGN.md` reescrito como puntero (con un frontmatter de 12 colores del tema claro,
  comprobados contra `LIGHT`); docstring de `theme.py` actualizado.
- Sin cambios de comportamiento: `python -m pytest tests/test_theme_contrast.py
  tests/test_theme_no_hex.py tests/test_ux_shell.py::test_theme_pairs_meet_contrast_and_no_stray_hex`
  → 85 pasan.

### Fase 7 (2026-11-21): verificación §11

- **Defecto encontrado en las capturas y corregido:** Inicio mostraba la cabecera de la
  shell (miga y título «Inicio»); §8.1 dice «sin `PageHeader`». `main_window` la oculta en
  `home`; test `test_home_has_no_page_header` en `test_single_primary.py`.
- **§11.1, tests de la tabla** (los 9, más `test_visual_shell_5c.py` y
  `test_one_page_per_route.py`): `python -m pytest tests/test_layout_defects.py
  tests/test_theme_contrast.py tests/test_theme_no_hex.py tests/test_icons_present.py
  tests/test_ui_components.py tests/test_shell_navtree.py tests/test_single_primary.py
  tests/test_no_horizontal_overflow.py tests/test_circuits_actions_reachable.py
  tests/test_visual_shell_5c.py tests/test_one_page_per_route.py -n 4 -o addopts="" -q`
  → **289 pasan**, 0 fallan (108,2 s). `test_no_horizontal_overflow.py` cubre las 20 rutas con
  su vista inicial; las vistas Transformar y Control de Circuitos siguen fuera (1963 / 1233 px).
- **§11.2, regresión:** la última ejecución amplia es la de 5d (7755 pasan, 4 fallan, los 4
  previos de `mathlab`). Tras el cambio de Inicio se repitieron los ficheros que tocan la
  shell y la navegación (`test_single_primary`, `test_shell_navtree`, `test_ux_shell`,
  `test_product_dashboard`, `test_ux_polish`, `test_no_horizontal_overflow`,
  `test_one_page_per_route`): 130 pasan. No se repitió la regresión entera.
- **§11.3, capturas:** `tools/visual_shell_captures.py` (nuevo) hace las 20 rutas × 2 temas a
  1440×900 y Laboratorio, Análisis y Lógica al tamaño de la maqueta, con QSettings y datos
  temporales. Ejecutado en el contenedor Linux (offscreen, Qt 6.11.1, fuentes del sistema:
  Inter, no Segoe UI): 43 capturas, **no incluidas en el repositorio** (se entregaron fuera).
  El tamaño de la maqueta salió a **989×600, no 989×575**: la ventana tiene un alto mínimo de
  600. Las maquetas no están en el repositorio, así que **no se han comparado lado a lado**;
  la clasificación de abajo se apoya en las capturas, el código y los tests.
- **§11.4, checklist M1–M20** (rasgos de `AUDITORIA-FIDELIDAD-MAQUETAS-2026-11-20.md`):

  | Rasgo | Clasificación | Evidencia |
  |---|---|---|
  | M1 Isotipo + nombre | Cumple | `TopBar.logo` (icono `brand`) + «AcademicCore»; capturas |
  | M2 Buscador centrado con «Ctrl K» | Cumple (320, §3.2) | `SEARCH_W` 320, centrado sobre la ventana (`shell.py`); capturas |
  | M3 Campana/avatar | Cumple §2 (excluidos) | No existen |
  | M4 Rail jerárquico | Cumple; subítems sin icono (§2) | `NavTree`; `test_shell_navtree.py` |
  | M5 Grupo inferior | Cumple | Ajustes, Apariencia, Datos, Acerca de; capturas |
  | M6 Selección a todo el ancho | Cumple | Ítems de 208 (`test_shell_navtree.py`) |
  | M7 Contadores en el rail | Cumple (solo con dato real) | Insignia de Inicio = entregas contadas por el panel (`deadlines_counted`) |
  | M8 Sin barra de secciones | Cumple | `SectionBar` eliminada (fase 4) |
  | M9 Cabecera de página | Cumple en 19 rutas; Inicio sin cabecera por §8.1 | `PageHeader`; `test_single_primary.py` |
  | M10 Panel con borde y cabecera | Cumple | QSS `Panel`/`PanelHeader`; `test_ui_components.py` |
  | M11 Densidad y radio 6 | Cumple | `radius_md` 6, hueco 8 en Compact |
  | M12 Pestañas subrayadas | Cumple; Circuitos con botones de sección (D-7) | `Tabs`; capturas |
  | M13 Pestañas de calendario | Fuera (C) | — |
  | M14 Bloques clave-valor | Cumple | `KeyValueGrid` (`inset`, borde, color solo con `UiState`) |
  | M15 Iconos | Cumple según §5 (rail y botones listados; subítems sin icono, §2) | `test_icons_present.py`; D17 en `test_visual_shell_5c.py` |
  | M16 Acento azul acero | Cumple, con el tono oscurecido para AA (§4.1) | `accent` `#3F72A7`; `test_theme_contrast.py` |
  | M17 Fondo frío claro | Cumple | `ground` `#F8F9FA` |
  | M18 Gráficas de doble eje/leyenda | Fuera (B) | — |
  | M19 Pill de estado en la cabecera | Cumple (solo estados reales, S-01) | `PageHeader.set_status`; capturas |
  | M20 Eventos de calendario | Fuera (C) | — |

  Ningún rasgo queda sin clasificar: 16 cumplen (M1, M2, M4–M12, M14–M17, M19, con las
  desviaciones citadas), 1 por decisión canónica (M3) y 3 fuera de alcance (M13, M18, M20);
  16 + 1 + 3 = 20. Esta clasificación **no** equivale a «idéntico a la
  maqueta» (§11.5).
- **§11.5, lo que no se afirma:** DPI físico; render en ventana real (solo *offscreen*);
  métricas de Segoe UI (las capturas usan Inter); Windows; CI (todos los commits llevan
  `[skip ci]`); la suite completa del repositorio (solo los subconjuntos citados en cada
  fase); comparación píxel a píxel con las maquetas.

### Seguimiento tras la fase 7 (2026-11-22)

- **Hueco icono–texto (§6.4):** resuelto; ver el registro de 5c.
- **D15 en Circuitos, vistas Transformar y Control:** medido de nuevo, Transformar ya cabía
  (1170 px de 1192; el 1963 del registro de 5b se midió antes de los ajustes de 5b–5d).
  Control pedía 1862 px por tres causas en `ui/control.py`, todas de maquetación:
  1. la fila superior de `ControlPage` (numerador, denominador, ejemplos, K, «Ver el paso»
     y el veredicto) iba en una sola línea: ahora son dos filas;
  2. el veredicto, con ajuste de línea, pedía ≈ 450 px y, más estrecho, crecía en alto y
     aplastaba las gráficas (lo detectó `test_circuits_ci12_ui_render::
     test_los_controles_no_se_solapan`): ahora es un `ElidedLabel` nuevo de
     `ui/workspace.py` (una línea con «…», texto completo en `text()` y en el tooltip);
  3. «Vistas de control» era un `QTabWidget` que tomaba el mínimo de su pestaña oculta más
     ancha; ahora es `Tabs` (`fit_to_current` y estilo de §7.3). La pestaña «Compensación»
     pasa a rejilla con la etiqueta encima de cada campo (D8).
  Resultado medido: Circuitos pide 1170 px con cualquiera de las 5 vistas y con cada una
  de las 7 pestañas de Control. Un script recorre las 20 rutas, las 5 vistas de Circuitos
  y todas las pestañas de los `QTabWidget` visibles: ninguna pide más que su ventana (no
  entra en pestañas anidadas dentro de pestañas no visibles).
- Tests: `test_no_horizontal_scroll_at_1440` incluye ahora Transformar y Control (antes los
  excluía); nuevo `test_every_control_tab_fits_at_1440` (falló con «Compensación», 1227 px,
  antes de arreglarla); nuevo `test_elided_label_keeps_the_text_and_tooltips_it_when_cut`.
- **Verificación (Linux, offscreen; no certificada):** los 118 ficheros `test_circuits_*`
  que crean widgets + `tests/test_ui*.py tests/test_ux*.py tests/test_product_*.py
  tests/test_f15*.py` (§11.2) + `test_visual_shell_5c`, `test_no_horizontal_overflow`,
  `test_single_primary`, `test_shell_navtree`, `test_theme*`, `test_signals*`,
  `test_fisica*`, con `-n 4 -o addopts="" -q -rfEs --timeout=1800` → **3468 pasan, 0 fallan,
  65 omitidos** (2059,1 s). Omitidos por herramientas o corpus ausentes en el contenedor
  (kicad-cli, LTspice/circuitjs, GNU Octave, pdflatex, `es_ES`). Sin Windows ni CI.

### Fallos previos del registro de 5a, revisados (2026-11-22)

Fuera del alcance visual, pero abiertos en este registro; ver CHANGELOG del 2026-11-22.

- **Dependientes del orden (12):** causa probada. Muchos ficheros fijan `mp.mp.dps` al
  importarse; pytest importa todos al recoger y cada test corría con la precisión del último
  módulo importado. Reproducido (`test_circuits_ci_an44_khn_nodal.py` +
  `test_mathlab_oraculo_calculadoras.py`, que fija 30: 46 fallos). Arreglo en
  `tests/conftest.py` (cada test arranca con la precisión que deja su módulo, como si se
  ejecutara solo); el mismo par da 577 passed. No se toca ninguna cota.
- **Pierce (2):** defecto del motor transitorio (D12), no de la tolerancia. Las corrientes de
  arranque de la trapezoidal no cumplían KCL cuando un C sin IC cierra un lazo con C que sí la
  tienen; la isla capacitiva del Pierce quedaba con una carga ∝ h y la tasa medida salía un
  0,7 % alta. Arreglado en `mna/transient.py` (`_start_not_exact`), con
  `test_circuits_tr_arranque_coherente.py` (falla sin el arreglo). Los dos tests del Pierce
  pasan.
- **Sin terminar (4):** `test_circuits_ci_an36_ruido_deriva.py::test_deriva_desfase_escalado_y_contra_el_oraculo_nodal`
  pasa solo y sin límite (3663 s; ahora marcado `slow`). Las tres `perf` de
  `test_circuits_ci2_diodos_sin_limites.py`, en paralelo (`-n 3`) y sin límite: **3 passed**
  (SFFM 1724 s, subarmónico de orden 3 2600 s, oscilador sin régimen periódico 4130 s).
- **Sensible a la carga (1):** `test_e01_u03_logic_analyzer_transition_panel` pasa 3 de 3 con
  tres núcleos ocupados (0,5–1 s); no se reprodujo el agotamiento del `waitUntil` de 20 s.
  Sin cambios: queda como no reproducido, no como resuelto.
- Verificación (Linux, sin CI): los 61 ficheros que usan el transitorio + el test nuevo,
  `-m "not perf"` → **1544 passed, 1 skipped (ngspice ausente), 30 xfailed** (4244 s).

### Estado de las fases (2026-11-21)

| Fase | Contenido | Commit | Estado |
|---|---|---|---|
| 0 | Una página por ruta | `75d60e14` | Hecha |
| 1 | Tokens, QSS y contraste | `f6fa88a4` | Hecha |
| 2 | Iconos Lucide | `11edbe6f` | Hecha |
| 3 | Componentes compartidos | `3ae83622` | Hecha |
| 4 | Shell: TopBar y NavTree | `a579e755` | Hecha; regresión de 518 tests pasada (1663 s). Dos defectos visuales (rail centrado, aviso sobre la búsqueda) se corrigen en 5a |
| 5a | Laboratorio, Análisis, Lógica digital | `df66849a` | Implementada; tests propios pasan; regresión repetida en Linux: 8966 pasan, 21 fallan (ninguno atribuido a 5a; 4 sin terminar), no certificada (ver arriba) |
| 5b | Circuitos (D4, D15, 70 acciones) y Aeroespacial | `8d47f84c` + este commit | Implementada; tests propios (1335) y regresión §11.2 (306) pasan en Linux; sin Windows ni CI, no certificada (ver arriba) |
| 5c | Señales, Matemáticas, Física (D10, D11, D17) | `70327de` + este commit | Implementada; 7201 pasan y 4 fallan en Linux (los 4 previos a 5c, del motor de matemáticas); sin Windows ni CI, no certificada |
| 5d | Aprender, Practicar, Ajustes (D3, D8, D13, D14, D16); `test_single_primary` en las 20 rutas | `6142844` + este commit | Implementada; 7755 pasan y 4 fallan en Linux (los 4 previos de `mathlab`); sin Windows ni CI, no certificada |
| 6 | `DESIGN-SYSTEM-2026.md` y `DESIGN.md` | este commit | Hecha (documentación); valores de color comprobados contra `theme.py` por script |
| 7 | Verificación final §11 (M1–M20) | este commit | Hecha en Linux: §11.1 289 pasan, M1–M20 clasificados, 43 capturas; sin Windows, CI ni comparación con maquetas: **no certificada** |
