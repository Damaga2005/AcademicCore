# Gate: CI-7 ola 30 — exportar la gráfica desde la interfaz (§17.5, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §17.5 («exportar a PNG/SVG/CSV») y
§8.9.3 («Exportación: PNG/SVG/PDF, CSV de las series, pgfplots (LaTeX), portapapeles»).

## 1. Defecto encontrado

`PlotWidget.a_csv`, `a_png` y `a_svg` existían desde la ola 1 y **nada los llamaba**: en la interfaz
no había manera de exportar una gráfica. El cierre del 2026-10-20 contó «exportar a PNG/SVG/CSV» como
hecho por la existencia de los métodos.

## 2. Qué se hizo (en el núcleo `ui/plot.py`, vale para todas las gráficas)

- Menú contextual (clic derecho): CSV, PNG, SVG, **PDF**, **pgfplots** y **copiar al portapapeles**
  (imagen + CSV como texto). Diálogo de guardar; la extensión se añade si falta; cancelar no escribe;
  un error de disco se dice.
- `a_pdf`: PDF vectorial de una página del tamaño del widget.
- `a_pgfplots`: figura `tikzpicture`/`axis` con las series **exactas** (`Decimal`, sin diezmar), el eje
  derecho en un segundo `axis`, `xmode/ymode=log`, estilos (dashed, dotted, only marks) y los rótulos
  con los caracteres especiales de LaTeX escapados.
- `exportar(ruta)`: el formato sale de la extensión.

## 3. Evidencia

`tests/test_circuits_ci7_ola30_exportar.py`: **15** pruebas (la 15.ª, el error de disco con `dialogs.warning`). pgfplots releído con un lector
independiente (expresiones regulares en la prueba): los mismos `Decimal`. PDF abierto con `pypdf`
(una página, tamaño del widget). CSV releído con `csv`. Portapapeles: imagen y texto = CSV. Menú con
diálogo simulado.

Mutaciones a mano: **13**, todas detectadas.

## 4. Límites

- El pgfplots **no se ha compilado** con LaTeX (no hay LaTeX en el contenedor): se comprueba la
  estructura y los datos, no que compile. Requiere `\usepackage{pgfplots}` y entrada UTF-8.
- MAT (opcional en el spec): no.

> **Nota posterior (2026-11-13):** la primera versión avisaba del error de disco con `QMessageBox`; la suite lo cazó (`test_ux_dialogs` lo prohíbe en la UI) y ahora usa `dialogs.warning`, con prueba.
