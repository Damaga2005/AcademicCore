# SPDX-License-Identifier: MIT
"""Puerta de PhysicsLab. Cuenta lo que hay y falla cerrada.

    PYTHONPATH=src python tools/physics_cert_gate.py

No es una certificación externa: solo comprueba inventario, fórmulas, ejemplos, sellos y el
catálogo de validación con solución oficial. Sale con código 1 si algo de lo exigido falla.
"""

from __future__ import annotations

import ast
import collections
import pathlib
import sys

from academic_core.domain.circuits.physics import comprobaciones, formulas, validacion_externa
from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS

FISICA = pathlib.Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
#: palabras que delatan una condición de verificación alrededor del sello
_PISTAS = ("isclose", "abs(", "verif", "residu", "disc", "camino", "check", "err", "cierre", "coincide", "ok")


def sellos_incondicionales() -> list[tuple[str, str]]:
    """(fichero, método) de cada ``Seal(VERIFIED, …)`` que no está detrás de una comprobación."""
    salida = []
    for fichero in sorted(FISICA.glob("*.py")):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for fn in (n for n in arbol.body if isinstance(n, ast.FunctionDef)):
            padres = {h: p for p in ast.walk(fn) for h in ast.iter_child_nodes(p)}
            aborta = any(
                isinstance(x, ast.If) and any(isinstance(y, ast.Raise) for y in x.body)
                and any(k in ast.unparse(x.test).lower() for k in
                        ("isclose", "verif", "residu", "disc", "camino", "cierre", "coincide"))
                for x in ast.walk(fn))
            for c in ast.walk(fn):
                if not (isinstance(c, ast.Call) and getattr(c.func, "id", "") == "Seal" and len(c.args) > 1
                        and isinstance(c.args[0], ast.Name) and c.args[0].id == "VERIFIED"):
                    continue
                nodo, protegido = c, aborta
                while nodo in padres:
                    nodo = padres[nodo]
                    if isinstance(nodo, ast.If) and any(k in ast.unparse(nodo.test).lower() for k in _PISTAS):
                        protegido = True
                if not protegido:
                    metodo = c.args[1].value if isinstance(c.args[1], ast.Constant) else ast.unparse(c.args[1])
                    salida.append((fichero.name, metodo))
    return salida


def informe() -> tuple[dict, list[str]]:
    fallos: list[str] = []
    ops = set(OPERACIONES)
    en_menu = [op for _, lista in BLOQUES_FISICA for op in lista]
    for nombre, conjunto in (("menú", set(en_menu)), ("fórmulas", set(formulas.FORMULAS)),
                             ("ejemplos", set(MUESTRAS))):
        if conjunto != ops:
            fallos.append(f"{nombre}: faltan {sorted(ops - conjunto)[:5]}, sobran {sorted(conjunto - ops)[:5]}")
    sellos: collections.Counter = collections.Counter()
    for op, entrada in MUESTRAS.items():
        try:
            sellos[calcular({"operacion": op, "entrada": entrada}).sello.verdict] += 1
        except Exception as exc:  # noqa: BLE001 - la puerta informa, no oculta
            fallos.append(f"ejemplo {op}: {exc}")
    if sellos["discrepa"]:
        fallos.append(f"{sellos['discrepa']} ejemplos discrepan")
    sueltos = sellos_incondicionales()
    cubiertos = (set(comprobaciones.COMPROBACIONES) | comprobaciones.SIN_SEGUNDO_CAMINO
                 | comprobaciones.REFORMULACIONES)
    huerfanos = sorted({m for _, m in sueltos} - cubiertos)
    if huerfanos:
        fallos.append(f"sellos «verificado» sin comprobación: {huerfanos}")
    externa = validacion_externa.ejecutar_validacion_externa()
    if externa["difieren"] or externa["sin_valor_o_error"]:
        fallos.append("la validación con soluciones oficiales no cuadra")
    cifras = {
        "operaciones": len(ops),
        "formulas": sum(len(f) for f in formulas.FORMULAS.values()),
        "ejemplos_ejecutados": sum(sellos.values()),
        "sellos_en_ejemplos": dict(sellos),
        "metodos_con_comprobacion_propia": len(comprobaciones.COMPROBACIONES),
        "validacion_externa": {k: externa[k] for k in
                               ("en_alcance", "coinciden", "difieren", "sin_valor_o_error", "no_soportados")},
        "operaciones_sin_caso_oficial": len(
            ops - {f["operacion"] for f in externa["detalle"] if f["tipo"] == "oficial"}),
        "operaciones_sin_caso_externo": len(ops - {f["operacion"] for f in externa["detalle"]}),
    }
    return cifras, fallos


def main() -> int:
    cifras, fallos = informe()
    for clave, valor in cifras.items():
        print(f"{clave}: {valor}")
    for f in fallos:
        print("FALLO", f)
    print("PUERTA FÍSICA:", "FALLA" if fallos else "pasa (alcance: lo contado arriba)")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
