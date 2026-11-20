# Diseño: sistema visual y shell de AcademicCore (subproyecto A)

> **Fecha:** 2026-11-20. **Estado:** DISEÑADO / PENDIENTE DE IMPLEMENTAR.
> **Decisión del usuario:** adoptar `docs/ux/DESIGN-SYSTEM-2026.md` como diseño
> de la app. Este spec cubre solo el **subproyecto A**; el workspace de
> Virtual Lab (B) y el calendario/planificación (C) tendrán specs propios y
> heredarán este sistema.
>
> **No es una réplica pixel-a-pixel** de las cinco capturas aportadas. Es la
> traducción de su sistema visual a Qt/PySide6 y a los hechos reales del motor.

## 1. Contexto y evidencia

- `docs/ux/DESIGN-SYSTEM-2026.md` sustituye al antiguo `DESIGN.md` («Apple
  workbench») y define neutros cálidos (`#F7F7F5`, `#111111`), un único acento
  cian profundo, sombras solo en popovers/paleta, movimiento funcional de
  100–180 ms y contraste WCAG verificado por pares (§3.5).
- `src/academic_core/ui/theme.py` ya migró parcialmente: `Tokens` y los pares
  `LIGHT`/`DARK` usan los nombres nuevos (`ground`, `card`, `field`, `ink`,
  `accent_soft`, `series`…), `FONT_STACK` es Segoe UI Variable y el QSS ya
  define roles tipográficos. **Queda promover tamaños, radios, espaciado y
  duraciones a `Tokens`** y eliminar los literales dispersos en QSS.
- La auditoría `docs/ux/UX-AUDIT-2026.md` y sus actualizaciones de 2026-11-20
  cerraron U-02/U-04/U-05/U-06/U-07/U-09, H-01…H-07, S-01…S-07 y casi todo
  U-10. El shell ya tiene rail, `Ctrl+K`, breadcrumb y acción «Crear
  asignatura…»; este trabajo los reestiliza sin cambiar rutas.
- Las capturas aportadas contienen datos de maqueta (`DETERMINISTIC CORE
  VERIFIED`, códigos de “Recipe”, fechas y estados `SUCCESS`). Copiarlos sería
  reintroducir el fallo H-01 (control decorativo). Por tanto, **ningún texto de
  estado se inventará**: saldrá de sellos y resultados reales.

## 2. Principios

1. **Fidelidad sistémica, no pixel**: jerarquía, color, densidad y componentes;
   no se persigue el desenfoque ni la tipografía de macOS.
2. **Honestidad**: todo pill, métrica o aviso deriva de un sello/resultado del
   motor. Si no hay resultado, se muestra `EmptyState` con acción siguiente.
3. **Un solo sistema**: los componentes compartidos sustituyen a los QLabel,
   QFrame y diálogos ad hoc repartidos por `ui/`.
4. **Sin regresión funcional**: 17 pestañas, rutas, `Ctrl+K`, tema
   claro/oscuro/sistema y `reduce motion` siguen iguales.

## 3. Alcance

### Dentro

- Extender `Tokens` con tipografía, espaciado, radios y movimiento.
- Generador de QSS a partir de esos tokens; sustituir literales de tamaño.
- Unificar `Panel`, `Metric`, `KeyValueList`, `StatusPill`, `EmptyState`,
  `Notice`, `CommandPalette`, `FocusRing`.
- Reestilizar `NavRail`, `TopBar`, `SectionBar` y breadcrumb.
- Colores de datos (`OrbitView`, `WaveformWidget`) desde `current_tokens()`.
- Tests de contraste, ausencia de hex fuera de `theme.py` y regresión UI.

### Fuera

- Subproyecto B (Virtual Lab workspace con esquema/Bode/recetas).
- Subproyecto C (calendario mensual/semanal y planificación).
- Motores, dominio, rutas nuevas, migraciones y contratos D6/F8/F9.
- Ancho del rail (U-10 residual) y DPI físico (S-08).
- Avatar de usuario: la app no tiene cuentas. Campana solo si F4.2 tiene avisos
  reales; si no, no se muestra.

## 4. Arquitectura y componentes

### 4.1 Tokens

`Tokens` gana campos agrupados, todos con valor por defecto en `LIGHT`/`DARK`:

- `font_display/title/section/body/caption/numeric` (familia, px, peso).
- `space_1..space_6`, `radius_sm/md/lg`, `motion_fast/base/slow` (ms).
- Mantener los nombres de color actuales y el mapa de `DESIGN-SYSTEM-2026` §8.

El generador `build_qss(t)` sustituye los literales actuales por estos campos.
Se elimina cualquier regla global `* { font-size }` residual; hoy ya no existe,
pero se fija con test para que no reaparezca.

### 4.2 Componentes compartidos

| Componente | Ubicación actual | Contrato previsto |
|---|---|---|
| `Panel` | `ui/workspace.py` | `title`, `objectName="PanelTitle"`, superficie `surface`, borde `divider` |
| `Metric` | `ui/workspace.py` | etiqueta + valor con `role="numeric"` + unidad |
| `KeyValueList` | `ui/workspace.py` | filas clave/valor alineadas |
| `StatusPill` | QLabel con `role="pill"` en varios módulos | aplica mapa S-01 aprobado; texto corto, detalle en tooltip; estado de sello real |
| `EmptyState` | mensajes ad hoc | mensaje + acción siguiente obligatoria |
| `Notice` / `ContextDialog` | `ui/dialogs.py` | único camino desde `show_ui_error`/D2; sin `QMessageBox` directo |
| `CommandPalette` | `ui/search.py` | ↑↓, Enter, mensaje de sin resultados; solo reestilo |
| `FocusRing` | reglas `:focus` en QSS | una sola regla derivada de tokens para botones, listas y rail |

### 4.3 Shell

- `NavRail` (`ui/shell.py`): mismos anchos 216/64 y animación; nuevo estilo.
- `TopBar`: buscador `Ctrl+K`, breadcrumb, pills de estado; sin avatar.
- `SectionBar`: pestañas del área con indicador activo; sin cambiar `routes`.
- Panel de contexto: árbol académico y «Crear asignatura…» con nuevo lenguaje.

### 4.4 Flujo de datos visuales

```text
sello/resultado del motor -> StatusPill / Metric / KeyValueList
sin resultado             -> EmptyState con acción
error D2                  -> show_ui_error -> Notice/ContextDialog
tema guardado (QSettings) -> Tokens -> QSS + current_tokens()
```

## 5. Fases de implementación

1. **Tokens y QSS**: extender `Tokens`, mapear nombres, sustituir literales.
2. **Componentes**: migrar los ocho componentes listados al nuevo sistema.
3. **Shell**: reestilizar rail/topbar/section bar/breadcrumb sin tocar rutas.
4. **Datos**: `OrbitView` y `WaveformWidget` leen `current_tokens()`.
5. **Verificación**: contraste, hex, componentes y regresión UI con capturas.

Cada fase se commitea por separado con `[skip ci]` y regresión dirigida.

## 6. Criterios de aceptación

1. Todo color visible sale de `Tokens`; no hay hex literal fuera de `theme.py`
   salvo excepciones documentadas en el propio test.
2. Cada par de la tabla WCAG §3.5 del spec de diseño pasa AA.
3. `StatusPill` usa el mapa S-01 (`COMPUTING`, `NEEDS REVIEW`, `ERROR` +
   tooltip) y nunca muestra un sello que el motor no produjo.
4. Siguen funcionando las 17 pestañas, el rail, `Ctrl+K`, el breadcrumb y
   «Crear asignatura…».
5. Claro/oscuro/sistema y `reduce motion` siguen operativos.
6. Tests dirigidos de UI/UX/producto en verde; capturas offscreen a escala 1.0
   guardadas como evidencia.
7. No se afirma DPI físico, suite completa ni CI.

## 7. Verificación prevista

- `test_theme_contrast.py` (nuevo): pares WCAG desde `Tokens`.
- `test_theme_no_hex.py` (nuevo): escaneo de `src/academic_core/ui/**/*.py`
  buscando literales hexadecimales fuera de `theme.py`.
- Tests de componentes: `test_ui_components.py` (nuevo).
- Regresión: `tests/test_ui*.py`, `tests/test_ux*.py`, `tests/test_product_*.py`,
  `tests/test_f15*.py`.
- Comandos exactos se registrarán en el plan de implementación.

## 8. Matriz de trazabilidad

| Ítem | Implementación prevista | Supuesto | Test | Estado |
|---|---|---|---|---|
| Tokens ampliados | `theme.py` | Qt acepta px y ms como enteros/strings | `test_theme_*` | DISEÑADO |
| QSS sin literales | `theme.py::build_qss` | roles ya presentes en widgets | `test_theme_no_hex` | DISEÑADO |
| Componentes unificados | `workspace.py`, `dialogs.py`, `search.py` | sin cambiar señales públicas | `test_ui_components` | DISEÑADO |
| Shell reestilizado | `shell.py`, `main_window.py` | 17 rutas inmutables | `test_ui*`, `test_ux*` | DISEÑADO |
| Datos desde tokens | `orbit_view.py`, `waveform.py` | `current_tokens()` disponible | regresión visual offscreen | DISEÑADO |
| Honestidad de estados | `StatusPill` + S-01 | sellos reales disponibles | `test_status_vocabulary` | YA IMPLEMENTADO, se reutiliza |

## 9. Riesgos y límites

- Qt no reproduce desenfoque/tipografía de las maquetas; se acepta fidelidad
  sistémica.
- Las capturas contienen datos falsos; no se copian.
- U-10 residual y S-08 quedan fuera de alcance y siguen declarados.
- Este spec no autoriza tocar motores ni datos; cualquier desviación requiere
  una decisión nueva.

## 10. Cierre

Una vez aprobado este spec por el usuario, se invoca `writing-plans` para
generar el plan de implementación por fases. No se ha escrito código de este
subproyecto en este documento.
