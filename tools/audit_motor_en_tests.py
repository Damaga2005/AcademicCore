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
        elif isinstance(n, ast.ImportFrom) and n.module and (n.module.startswith("tests.") or n.module in ("_cce_red", "_ml_eval")):
            ruta = os.path.join(os.path.dirname(path), n.module.split(".")[-1] + ".py")
            if n.module in ("_cce_red", "_ml_eval"):          # ayudas de tests que llaman al motor (tests/_ml_eval.py usa el Math Lab)
                eng.update(a.asname or a.name for a in n.names)
            elif os.path.exists(ruta):
                ext = _toca_modulo(ruta)
                eng.update(a.asname or a.name for a in n.names if ext.get(a.name))
    for n in tree.body:                                   # alias de modulo: ``B = T.B`` (T usa el motor) -> B tambien
        if isinstance(n, ast.Assign) and {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name)} & eng:
            for t in n.targets:
                eng.update(x.id for x in ast.walk(t) if isinstance(x, ast.Name))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    # importacion dinamica: ``C = "academic_core...."`` y ``def M(x): return importlib.import_module(C + x)`` -> M abre el motor
    consts = {t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
              and isinstance(n.value.value, str) and n.value.value.startswith("academic_core")
              for t in n.targets if isinstance(t, ast.Name)}
    for fname, fn in funcs.items():
        for c in ast.walk(fn):
            if isinstance(c, ast.Call) and getattr(c.func, "attr", getattr(c.func, "id", "")) == "import_module" \
                    and {x.id for a in c.args for x in ast.walk(a) if isinstance(x, ast.Name)} & consts:
                eng.add(fname)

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


_CLASES = (   # (regex sobre «fichero::prueba», clase). La primera que case manda; el resto es «ejercicio sin calculadora/entrada en el motor».
    (r"::test_(catalogo|inventario|.*se_enlazan|.*fuera_registradas|.*cuenta|.*hay_|los_57|todos_los_items|el_inventario|el_recuento|el_documento|un_(simbolo|item|modulo)|"
     r"82_filas|huellas|cursos_mit|resumen|urls_de|las_discrepancias_estan|sin_referencias|el_paquete_antiguo|el_corpus)", "meta: inventario/documento/higiene del repositorio (no es un ejercicio)"),
    (r"ci15_informe_ui|ci15_previos|ola53_portapapeles|ci4_rendimiento|ci5_traduccion_real|ci13_ola4|ci15_touchstone|test_circuits_spice\.py",
     "UI/IO/rendimiento: no es un calculo de circuito"),
    (r"ngspice|shooting|floquet|ci9_umbral|ci9_58_xtf|laplace_tramos_ondas|ci2_diodos_sin_limites|ci9_ola40|ci6_",
     "oraculo independiente (ngspice/scipy/propio) de una funcion del motor: evidencia de la regla 5, no de la 11"),
)


def clase(fichero, prueba):
    import re
    for rx, c in _CLASES:
        if re.search(rx, f"{fichero}::{prueba}"):
            return c
    return "ejercicio oficial sin calculadora/entrada en el motor (candidato a migrar cuando exista)"


if __name__ == "__main__":
    tot = [0, 0, 0]
    for f in sys.argv[1:]:
        n, con, sin = analiza(f)
        tot = [tot[0] + n, tot[1] + len(con), tot[2] + len(sin)]
        print(f"{n:3d} pruebas | con motor {len(con):3d} | sin motor {len(sin):3d} | {f.rsplit('/', 1)[-1]}")
        for s in sin:
            print("        sin motor:", s, "|", clase(f.rsplit("/", 1)[-1], s)[:12])
    print(f"TOTAL {tot[0]} pruebas | con motor {tot[1]} | sin motor {tot[2]}")
