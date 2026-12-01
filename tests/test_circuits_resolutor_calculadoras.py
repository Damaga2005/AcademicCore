# SPDX-License-Identifier: MIT
"""El resolutor encuentra las calculadoras con una lista FIJA de módulos (CI-16 D2).

`resolutor._carga` importaba todos los módulos del paquete con ``importlib.import_module`` y un
nombre construido, que D2 prohíbe (`test_circuits_ci16_sin_eval.py`). Desde el 2026-12-01 importa
una lista literal. Esta prueba recorre aquí el paquete entero con el algoritmo anterior y exige que
el resultado sea **el mismo** id → función, para que un módulo nuevo con una calculadora no se
quede fuera sin aviso.

Qué no demuestra: que cada calculadora calcule bien (eso lo prueban sus propias pruebas).
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil

import academic_core.domain.circuits.circuits as paquete
from academic_core.domain.circuits.circuits import resolutor as R
from academic_core.domain.circuits.circuits.calculadoras import CALC


def _por_recorrido() -> dict:
    funcs = {}
    for m in pkgutil.iter_modules(paquete.__path__):
        mod = importlib.import_module(f"{paquete.__name__}.{m.name}")
        for n, f in inspect.getmembers(mod, inspect.isfunction):
            if n.startswith("calc_") and f.__module__ == mod.__name__:
                funcs[n] = f
    out = {}
    for cid in CALC:
        nombre = "calc_" + cid.replace("CI-CALC-", "").replace("-", "_")
        if nombre in funcs:
            out[cid] = funcs[nombre]
            continue
        for f in funcs.values():
            try:
                if f'CALC["{cid}"]' in inspect.getsource(f):
                    out[cid] = f
                    break
            except OSError:
                pass
    return out


def test_la_lista_fija_encuentra_lo_mismo_que_el_recorrido_del_paquete():
    fija = {k: f"{v.__module__}.{v.__qualname__}" for k, v in R._carga().items()}
    recorrido = {k: f"{v.__module__}.{v.__qualname__}" for k, v in _por_recorrido().items()}
    assert fija == recorrido, set(fija.items()) ^ set(recorrido.items())
    assert len(fija) > 200


def test_el_enunciado_acepta_nodo_y_nudo():
    assert R._nodo("el nodo A") == "A"
    assert R._nodo("el nudo B") == "B"
    assert R._nodo("El Nudo C") == "C"
    assert R._nodo("masa") == "0"
