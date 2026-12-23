#!/usr/bin/env python
"""Trazabilidad de interfaz de PhysicsLab: cada operación se abre y se ejecuta en el panel real.

``python tools/physics_trazabilidad_ui.py`` escribe ``docs/labs/PHYSICS_TRAZABILIDAD_UI.md``.
Comprueba de forma automática lo que el panel muestra y lo que exporta, y lo resume por las 36 áreas.
No sustituye una revisión visual (legibilidad, escalas, recortes y temas no se comprueban).
"""

from __future__ import annotations

import collections
import json
import pathlib
import sys
import tempfile
import xml.dom.minidom

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics import areas, validacion_externa
from academic_core.domain.circuits.physics.formulas import FORMULAS

DOC = pathlib.Path(__file__).resolve().parents[1] / "docs/labs/PHYSICS_TRAZABILIDAD_UI.md"
COLUMNAS = ("menú", "calcula", "magnitudes visibles", "con unidad", "hipótesis", "paso a paso", "fórmulas",
            "gráfica", "dibujo", "exporta dibujo", "exporta gráfica")


def valido(ruta: pathlib.Path, formato: str) -> bool:
    """¿El archivo exportado se abre como lo que dice ser y no está vacío?"""
    if not ruta.is_file() or not ruta.stat().st_size:
        return False
    datos = ruta.read_bytes()
    if formato == "svg":
        return bool(xml.dom.minidom.parseString(datos).documentElement.tagName == "svg")
    if formato == "pdf":
        return datos.startswith(b"%PDF") and b"%%EOF" in datos[-64:]
    if formato == "png":
        imagen = QImage(str(ruta))
        if imagen.isNull():
            return False
        paso = max(1, imagen.width() // 80), max(1, imagen.height() // 80)
        return len({imagen.pixel(x, y) for x in range(0, imagen.width(), paso[0])
                    for y in range(0, imagen.height(), paso[1])}) > 1  # no es un fondo liso
    if formato == "csv":
        return len(datos.decode("utf-8").strip().splitlines()) > 1
    return b"</html>" in datos and b"data:image/png" in datos  # informe


def exportaciones(carpeta: pathlib.Path, exportar, formatos: tuple[str, ...]) -> list[str]:
    """Formatos que fallan."""
    fallan = []
    for formato in formatos:
        ruta = carpeta / f"salida.{'html' if formato == 'informe' else formato}"
        ruta.unlink(missing_ok=True)
        try:
            bien = exportar(str(ruta), formato) and valido(ruta, formato)
        except Exception:  # noqa: BLE001 - se informa como fallo de exportación
            bien = False
        if not bien:
            fallan.append(formato)
    return fallan


def recorrer(parte: int = 0, partes: int = 1) -> list[dict]:
    """Recorre las operaciones por el panel real; con «partes» > 1, solo una de cada tantas (para repartir)."""
    app = QApplication.instance() or QApplication(sys.argv)
    from academic_core.ui.physics_lab import PhysicsLabPanel

    panel = PhysicsLabPanel()
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="trazabilidad_"))
    oficiales = {f["operacion"] for f in validacion_externa.ejecutar_validacion_externa()["detalle"] if f["tipo"] == "oficial"}
    filas = []
    todas = [(bloque, op) for bloque, ops in BLOQUES_FISICA for op in ops]
    for bloque, op in todas[parte::partes]:
        panel.abrir_operacion(op)
        menu = panel.op_combo.currentText() == op
        panel._resultado_actual = None
        panel.ejecutar_calculo()
        app.processEvents()
        res = panel._resultado_actual
        fila = {"bloque": bloque, "operacion": op, "area": areas.area_de_operacion(op),
                "oficial": op in oficiales, "menú": menu,
                "calcula": res is not None and res.operacion == op}
        if fila["calcula"]:
            texto = panel.texto_resumen.toPlainText()
            fila["invisibles"] = [k for k in res.valores if k not in texto]
            fila["magnitudes visibles"] = not fila["invisibles"]
            # textos, banderas y valores vacíos no llevan unidad
            sin = [k for k, v in res.valores.items()
                   if not res.unidades.get(k) and v is not None and not isinstance(v, (bool, str))]
            fila["con unidad"] = not sin
            fila["sin_unidad"] = sin
            fila["hipótesis"] = bool(res.hipotesis)
            fila["paso a paso"] = len(res.desarrollo().steps) > 1
            fila["fórmulas"] = bool(FORMULAS.get(op))
            fila["gráfica"] = bool(res.grafica and res.grafica.series)
            esquema = panel.panel_esquema
            fila["dibujo"] = esquema.actual is not None
            if fila["dibujo"]:
                fila["fallos dibujo"] = exportaciones(carpeta, esquema.exportar, ("svg", "pdf", "png"))
                fila["exporta dibujo"] = not fila["fallos dibujo"]
            if fila["gráfica"]:
                def grafica(ruta, formato):
                    if formato == "informe":
                        return panel._exportar_informe_a(ruta)
                    return panel._renderizar_grafica_a(ruta, formato)

                fila["fallos gráfica"] = exportaciones(carpeta, grafica, ("svg", "pdf", "png", "csv", "informe"))
                fila["exporta gráfica"] = not fila["fallos gráfica"]
        filas.append(fila)
    return filas


def cuenta(filas: list[dict], columna: str) -> str:
    base = {"exporta dibujo": "dibujo", "exporta gráfica": "gráfica"}
    de = [f for f in filas if f.get(base[columna])] if columna in base else filas
    return f"{sum(bool(f.get(columna)) for f in de)} / {len(de)}"


def matriz(filas: list[dict]) -> list[str]:
    """Una fila por cada área de la especificación."""
    lineas = ["## Por área", "",
              "«Caso oficial»: operaciones del área con al menos un ejercicio de solución oficial en el",
              "catálogo de validación. Que una fila esté completa no dice que el área lo esté.", "",
              "| Área | Operaciones | Calculan | Dibujo exportado | Gráfica exportada | Caso oficial |",
              "|---|---|---|---|---|---|"]
    for codigo, nombre in [*areas.AREAS.items(), (areas.FUERA, "Fuera de las 36 áreas")]:
        mias = [f for f in filas if f["area"] == codigo]
        rotulo = nombre if codigo == areas.FUERA else f"{codigo} {nombre}"
        graficas = cuenta(mias, "exporta gráfica") if any(f.get("gráfica") for f in mias) else "sin gráfica"
        lineas.append(f"| {rotulo} | {len(mias)} | {cuenta(mias, 'calcula')} | {cuenta(mias, 'exporta dibujo')} | "
                      f"{graficas} | {sum(f['oficial'] for f in mias)} / {len(mias)} |")
    return lineas


def informe(filas: list[dict]) -> str:
    total = len(filas)
    lineas = ["# Trazabilidad de interfaz — PhysicsLab", "",
              "Generado por `tools/physics_trazabilidad_ui.py` (panel real, sin pantalla). Cada fila es una",
              "operación abierta desde los menús y ejecutada con su ejemplo. **No** es una revisión visual:",
              "no comprueba legibilidad, escalas, recortes ni temas. La exportación se comprueba abriendo cada",
              "archivo (SVG, PDF, PNG; y CSV e informe HTML en las gráficas), no mirando su aspecto.", "",
              "| Criterio | Cumplen |",
              "|---|---|"]
    for c in COLUMNAS:
        lineas.append(f"| {c} | {cuenta(filas, c)} |")
    lineas += ["", "«hipótesis», «gráfica» y «dibujo» no son obligatorios en toda operación.", ""]
    lineas += matriz(filas)
    lineas += ["", "## Por operación", "",
               "| Área | Operación | " + " | ".join(COLUMNAS) + " |", "|---|---|" + "---|" * len(COLUMNAS)]
    for f in filas:
        lineas.append(f"| {f['area']} | `{f['operacion']}` | "
                      + " | ".join("sí" if f.get(c) else "no" for c in COLUMNAS) + " |")
    return "\n".join(lineas) + "\n"


def main() -> int:
    filas = recorrer()
    DOC.write_text(informe(filas), encoding="utf-8")
    for c in COLUMNAS:
        print(c, cuenta(filas, c))
    for f in filas:
        for clave in ("fallos dibujo", "fallos gráfica"):
            if f.get(clave):
                print(clave, f["operacion"], f[clave])
    print("\n".join(matriz(filas)))
    faltan = collections.Counter(k for f in filas for k in f.get("sin_unidad", ()))
    print([(f["operacion"], f["invisibles"]) for f in filas if f.get("invisibles")])
    (print(json.dumps(faltan.most_common(), ensure_ascii=False)) if "--detalle" in sys.argv else None)
    return 0 if all(f.get("menú") and f.get("calcula") and f.get("magnitudes visibles")
                    and not f.get("fallos dibujo") and not f.get("fallos gráfica") for f in filas) else 1


if __name__ == "__main__":
    raise SystemExit(main())
