#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Inventario estatico: que pruebas de un fichero llaman al motor (``academic_core``) y cuales no.

Uso: ``python tools/audit_motor_en_tests.py tests/test_circuits_*.py``.
Una prueba cuenta como «con motor» si usa, directa o por una funcion auxiliar del mismo fichero, un nombre importado de
``academic_core`` (a nivel de modulo o dentro de funciones). Limites: es un analisis sintactico; NO comprueba que el esperado
sea la cifra oficial ni que el motor produzca la respuesta (eso lo dicen los catalogos de ``docs/labs/CIRCUITS_VALIDACION_OFICIAL.md``);
no ve el motor tras modulos de ayuda de ``tests/`` (p. ej. ``_cce_red``).
"""
import ast
import sys


def analiza(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    eng = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("academic_core"):
            eng.update(a.asname or a.name for a in n.names)
        elif isinstance(n, ast.Import):
            eng.update((a.asname or a.name).split(".")[0] for a in n.names if a.name.startswith("academic_core"))
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module in ("_cce_red", "tests._cce_red"):
            eng.update(a.asname or a.name for a in n.names)
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    def nombres(node):
        return {x.id for x in ast.walk(node) if isinstance(x, ast.Name)}

    def toca(fn, vistos=()):
        ns = nombres(fn)
        if ns & eng:
            return True
        return any(toca(funcs[h], vistos + (fn.name,)) for h in (ns & set(funcs)) - set(vistos) - {fn.name})

    tests = [n for n in funcs.values() if n.name.startswith("test_")]
    con = [t.name for t in tests if toca(t)]
    sin = [t.name for t in tests if not toca(t)]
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
