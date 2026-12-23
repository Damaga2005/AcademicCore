#!/usr/bin/env python
"""Trazabilidad de interfaz de PhysicsLab: cada operación se abre y se ejecuta en el panel real.

``python tools/physics_trazabilidad_ui.py`` escribe ``docs/labs/PHYSICS_TRAZABILIDAD_UI.md``.
Comprueba de forma automática lo que el panel muestra; no sustituye una revisión visual
(legibilidad, escalas, recortes y temas no se comprueban).
"""

from __future__ import annotations

import collections
import json
import pathlib
import sys

from PySide6.QtWidgets import QApplication

from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.formulas import FORMULAS

DOC = pathlib.Path(__file__).resolve().parents[1] / "docs/labs/PHYSICS_TRAZABILIDAD_UI.md"
COLUMNAS = ("menú", "calcula", "magnitudes visibles", "con unidad", "hipótesis", "paso a paso", "fórmulas",
            "gráfica")


def recorrer() -> list[dict]:
    app = QApplication.instance() or QApplication(sys.argv)
    from academic_core.ui.physics_lab import PhysicsLabPanel

    panel = PhysicsLabPanel()
    filas = []
    for bloque, ops in BLOQUES_FISICA:
        for op in ops:
            panel.abrir_operacion(op)
            menu = panel.op_combo.currentText() == op
            panel._resultado_actual = None
            panel.ejecutar_calculo()
            app.processEvents()
            res = panel._resultado_actual
            fila = {"bloque": bloque, "operacion": op, "menú": menu,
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
            filas.append(fila)
    return filas


def informe(filas: list[dict]) -> str:
    total = len(filas)
    lineas = ["# Trazabilidad de interfaz — PhysicsLab", "",
              "Generado por `tools/physics_trazabilidad_ui.py` (panel real, sin pantalla). Cada fila es una",
              "operación abierta desde los menús y ejecutada con su ejemplo. **No** es una revisión visual:",
              "no comprueba legibilidad, escalas, recortes, temas ni exportación.", "", "| Criterio | Cumplen |",
              "|---|---|"]
    for c in COLUMNAS:
        lineas.append(f"| {c} | {sum(bool(f.get(c)) for f in filas)} / {total} |")
    lineas += ["", "«hipótesis» y «gráfica» no son obligatorias en toda operación.", "",
               "| Bloque | Operación | " + " | ".join(COLUMNAS) + " |", "|---|---|" + "---|" * len(COLUMNAS)]
    for f in filas:
        lineas.append(f"| {f['bloque'][:2]} | `{f['operacion']}` | "
                      + " | ".join("sí" if f.get(c) else "no" for c in COLUMNAS) + " |")
    return "\n".join(lineas) + "\n"


def main() -> int:
    filas = recorrer()
    DOC.write_text(informe(filas), encoding="utf-8")
    for c in COLUMNAS:
        print(c, sum(bool(f.get(c)) for f in filas), "/", len(filas))
    faltan = collections.Counter(k for f in filas for k in f.get("sin_unidad", ()))
    print([(f["operacion"], f["invisibles"]) for f in filas if f.get("invisibles")])
    (print(json.dumps(faltan.most_common(), ensure_ascii=False)) if "--detalle" in sys.argv else None)
    return 0 if all(f.get("menú") and f.get("calcula") and f.get("magnitudes visibles") for f in filas) else 1


if __name__ == "__main__":
    raise SystemExit(main())
