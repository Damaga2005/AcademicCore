# Gate: CI-7 ola 16 — tabla de datos virtual (§17.7) y lectura del trazador

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec `docs/labs/CIRCUITS_LAB.md`
§17.5, §17.7 · Gate previo `GATE-CIRCUITS-LAB-CI7-15.md` §4 (fila «tabla de datos de una curva
de 10⁶ puntos: sin acotar»).

## 1. Veredicto

**Hecho el ítem, CI-7 sigue sin cierre formal** (CI de GitHub no ejecutada; los motivos del
gate de la ola 15 siguen en pie).

- `PlotWidget.tabla_datos()` devuelve ahora una **tabla virtual** (`TablaDatos`, una
  `QTableView` sobre `ModeloDatos`). Las filas no se crean: se formatean cuando la vista las
  pide. Sigue habiendo **una fila por punto**, sin diezmar. Conserva `rowCount()`,
  `columnCount()` e `item(f, c).text()` para quien leía la tabla antigua.
- **Defecto previo encontrado y corregido**: `PlotWidget` se añadía **a su propio layout**
  (`raiz.addWidget(self, 1)`). Qt lo rehusaba con el aviso «QLayout: Cannot add parent widget»
  en cada gráfica, y la etiqueta de la lectura del trazador se quedaba sola en el layout,
  ocupando toda la gráfica y pintándose centrada encima de ella. Ahora va debajo.

## 2. Medidas (local, sin pantalla, este contenedor)

| Caso | Tabla antigua (`QTableWidget`) | Tabla virtual |
|---|---|---|
| construir con 10⁶ puntos | **11,1 s**, pico de RSS 1,69 GB (medido una vez) | 9 ms |
| ir al final y pintar | — | 6 ms |
| 10⁵ puntos | 0,95 s | — |

Las cifras son de una sola ejecución en este contenedor; no son de una pantalla real.

## 3. Evidencia

`tests/test_circuits_ci7_ola16_tabla.py`: **13** pruebas (12 de la suite normal y 1 `perf`).

| Qué | Oráculo |
|---|---|
| cada celda de 4 conjuntos sembrados (curvas vacías, nombres con coma y comillas) | `csv.reader` sobre `a_csv()`, que escribe el módulo `csv`: otro camino |
| fuera de rango, sin curvas, curvas vacías | `None` / 0 filas |
| el modelo ante la vista (roles, cabeceras, sin hijos) | valores fijos |
| 10⁶ filas: primera, intermedias y última; pintar al final | `str(i)` y `str(i % 97)` |
| `perf`: construir < 0,2 s y pintar < 0,2 s | presupuesto |
| el Bode sigue cambiando la pestaña de datos | tipo `TablaDatos` |
| sin aviso de layout; la lectura va debajo y mide < 1/4 del alto | `qtlog`, geometría |

Mutaciones a mano: **6** en el modelo (búsqueda binaria, offsets, columnas, rango, filas de
un índice hijo, rol accesible), **6** detectadas. La corrección del layout, revertida, hace
fallar las dos pruebas nuevas.

## 4. Lo que queda abierto

- CI de GitHub, no ejecutada.
- La tabla no se ha probado con lector de pantalla real (§17.7 lo pide accesible; solo se
  comprueba el nombre accesible y el rol `AccessibleTextRole`).
- Los 60 fps del peor fotograma (gate de la ola 15) siguen sin cumplirse; esta ola no los toca.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 16, 17 y 18: **18 759 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`,
`perf` ni `external` (detalle en `docs/testing/TEST-SUITE.md`). Antes de lanzarla, la batería de
CI-7 y del laboratorio dio 1 fallo propio: la prueba de la página de la ola 15 esperaba una sola
fila de comparación y ahora también sale la medida `vdc`. Se actualizó esa prueba (comportamiento
buscado, no regresión).
