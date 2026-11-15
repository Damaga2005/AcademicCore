#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Inventario estatico: que pruebas de un fichero llaman al motor (``academic_core``) y cuales no.

Uso: ``python tools/audit_motor_en_tests.py tests/test_circuits_*.py``.
Una prueba cuenta como «con motor» si usa, directa o por una funcion auxiliar del mismo fichero, un nombre importado de
``academic_core`` (a nivel de modulo o dentro de funciones). Limites: es un analisis sintactico; NO comprueba que el esperado
sea la cifra oficial ni que el motor produzca la respuesta (eso lo dicen los catalogos de ``docs/labs/CIRCUITS_VALIDACION_OFICIAL.md``);
sigue ayudas importadas de otros ``tests/test_*.py`` y ``_cce_red`` (si la ayuda importada usa el motor, la prueba cuenta).
"""
import ast
import os
import sys

_CACHE: dict = {}


def _toca_modulo(path):
    """{nombre de funcion del fichero -> usa el motor (directa o transitivamente, incluidas ayudas importadas de otros tests)}."""
    path = os.path.abspath(path)
    if path in _CACHE:
        return _CACHE[path]
    _CACHE[path] = {}                                   # corta ciclos
    tree = ast.parse(open(path, encoding="utf-8").read())
    eng = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("academic_core"):
            eng.update(a.asname or a.name for a in n.names)
        elif isinstance(n, ast.Import):
            eng.update((a.asname or a.name).split(".")[0] for a in n.names if a.name.startswith("academic_core"))
        elif isinstance(n, ast.ImportFrom) and n.module == "tests":      # ``from tests import modulo as T``: T.<x> cuenta si el modulo usa el motor
            for a in n.names:
                ruta = os.path.join(os.path.dirname(path), a.name + ".py")
                if os.path.exists(ruta) and any(_toca_modulo(ruta).values()):
                    eng.add(a.asname or a.name)
        elif isinstance(n, ast.ImportFrom) and n.module and (n.module.startswith("tests.") or n.module == "_cce_red"):
            ruta = os.path.join(os.path.dirname(path), n.module.split(".")[-1] + ".py")
            if n.module == "_cce_red":
                eng.update(a.asname or a.name for a in n.names)
            elif os.path.exists(ruta):
                ext = _toca_modulo(ruta)
                eng.update(a.asname or a.name for a in n.names if ext.get(a.name))
    for n in tree.body:                                   # alias de modulo: ``B = T.B`` (T usa el motor) -> B tambien
        if isinstance(n, ast.Assign) and {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name)} & eng:
            for t in n.targets:
                eng.update(x.id for x in ast.walk(t) if isinstance(x, ast.Name))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    def nombres(node):
        return {x.id for x in ast.walk(node) if isinstance(x, ast.Name)}

    def toca(fn, vistos=()):
        ns = nombres(fn)
        if ns & eng:
            return True
        return any(toca(funcs[h], vistos + (fn.name,)) for h in (ns & set(funcs)) - set(vistos) - {fn.name})

    res = {name: toca(fn) for name, fn in funcs.items()}
    _CACHE[path] = res
    return res


def analiza(path):
    res = _toca_modulo(path)
    tree = ast.parse(open(path, encoding="utf-8").read())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    tests = [n for n in funcs.values() if n.name.startswith("test_")]
    con = [t.name for t in tests if res[t.name]]
    sin = [t.name for t in tests if not res[t.name]]
    return len(tests), con, sin


if __name__ == "__main__":
    tot = [0, 0, 0]
    for f in sys.argv[1:]:
        n, con, sin = analiza(f)
        tot = [tot[0] + n, tot[1] + len(con), tot[2] + len(sin)]
        print(f"{n:3d} pruebas | con motor {len(con):3d} | sin motor {len(sin):3d} | {f.rsplit('/', 1)[-1]}")
        for s in sin:
            print("        sin motor:", s)
    print(f"TOTAL {tot[0]} pruebas | con motor {tot[1]} | sin motor {tot[2]}")
