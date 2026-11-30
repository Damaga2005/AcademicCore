# SPDX-License-Identifier: MIT
"""Catálogo por examen de los ficheros de la UPC (regla 11 de AGENTS.md), desde el resultado REAL de pytest.

Uso (desde la raíz):  python tools/catalogo_upc.py [--write]

Ejecuta los seis ficheros de exámenes y ejercicios resueltos de la UPC con ``--junitxml``, agrupa cada
prueba por su **examen** (el prefijo del nombre: ``f1213``, ``r13``, ``p1819``, ``0809p``, ``mos``…) y cruza
cada grupo con los diccionarios ``DISCREPANCIAS`` y ``FUERA`` del propio fichero.

Estado de un grupo: ``fallo`` si alguna prueba falla; ``parcial`` si una clave de ``PARCIALES`` casa
con el grupo (2026-11-29, regla 11 revisada: la prueba aún hace parte del trabajo; no cuenta como
resuelto por el motor; si además casa una discrepancia, ``parcial; discrepa``); ``discrepa
(declarada)`` si una clave de ``DISCREPANCIAS`` casa con el grupo por nombre normalizado (solo
letras y dígitos, minúsculas); si no, ``coincide``. Un fichero que todavía **no** se ha revisado con
la regla 11 de 2026-11-29 (ver ``tools/auditoria_regla11.py``, ``AUDITADOS``) lleva la marca «sin
revisar»: su ``coincide`` no significa «resuelto por el motor». ``FUERA`` se lista aparte (sin prueba). Las discrepancias que no casan con ningún grupo por
nombre se listan como «sin grupo» (la asociación por nombre es aproximada: no se ocultan).

Límites: un grupo es un examen o una parte de él, no un apartado (las pruebas agrupan apartados de forma
distinta en cada fichero); una prueba que pasa dentro de un grupo con discrepancia puede estar
reproduciendo la aproximación de la solución (eso es lo que miden los ficheros ``*_discrepancias_*``).
``examen_cce_20240112`` no tiene solución oficial: se lista pero **no cuenta** para la regla 11.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FICHEROS = {
    "test_circuits_examenes_tc_resueltos.py": "Teoría de Circuitos (finales F y reevaluaciones R)",
    "test_circuits_parciales_ac_resueltos.py": "Análisis de Circuitos (parciales P y final F2324v)",
    "test_circuits_ejercicios_cce_resueltos.py": "CCE, transistores y diodos resueltos",
    "test_circuits_ejercicios_cce_transitorios.py": "CCE, transitorios resueltos",
    "test_circuits_ac2_upc_garcia.py": "AC2 (García), resolución manuscrita de autoría no comprobada",
    "test_circuits_examen_cce_20240112.py": "CCE 12-01-2024 (SIN solución oficial: no cuenta)",
}
SALIDA = RAIZ / "docs" / "labs" / "CIRCUITS_UPC_CATALOGO.md"
_META = ("inventario", "discrepancias_estan", "las_discrepancias")


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", t.lower())


def _trozos(clave: str) -> list:
    """«12/13 T (MOS P3)» → ['1213t', 'mos', 'p3']; «F1213-P1» → ['f1213', 'p1']."""
    t = clave.lower()
    t = re.sub(r"(\d+)/(\d+)\s*([pt])\b", r"\1\2\3", t)
    t = re.sub(r"(\d+)/(\d+)", r"\1\2", t)
    return re.findall(r"[a-z0-9]+", t)


def _casa(clave: str, grupo: str, pruebas) -> bool:
    gn = _norm(grupo)
    trozos = _trozos(clave)
    if not trozos:
        return False
    if all(x in gn for x in trozos):
        return True
    return any(all(x in _norm(p) for x in trozos) for p, _e in pruebas)


def _grupo(nombre: str) -> str:
    """El examen de una prueba: los tokens iniciales que llevan dígitos (o «mos», «dc»…)."""
    toks = nombre.removeprefix("test_").split("_")
    out = []
    for t in toks:
        if re.search(r"\d", t) or (not out and len(t) <= 4) or t in ("y",):
            out.append(t)
            continue
        break
    while out and out[-1] == "y":
        out.pop()
    return "_".join(out) or toks[0]


def _dicts(ruta: Path) -> tuple:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    out = {"DISCREPANCIAS": {}, "FUERA": {}, "PARCIALES": {}}
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1 and isinstance(nodo.targets[0], ast.Name) \
                and nodo.targets[0].id in out and isinstance(nodo.value, ast.Dict):
            for k in nodo.value.keys:
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    out[nodo.targets[0].id][k.value] = True
    return tuple(out["DISCREPANCIAS"]), tuple(out["FUERA"]), tuple(out["PARCIALES"])


def _auditados() -> tuple:
    import importlib.util
    spec = importlib.util.spec_from_file_location("auditoria_regla11", RAIZ / "tools" / "auditoria_regla11.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.AUDITADOS


def _ejecuta() -> dict:
    with tempfile.TemporaryDirectory() as d:
        xml = Path(d) / "r.xml"
        env = dict(os.environ, PYTHONPATH=f"{RAIZ / 'src'}{os.pathsep}{RAIZ}")
        subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-p", "no:cacheprovider",
                        f"--junitxml={xml}", *[str(RAIZ / "tests" / f) for f in FICHEROS]],
                       cwd=RAIZ, env=env, capture_output=True, check=False)
        res = {}
        for tc in ET.parse(xml).getroot().iter("testcase"):
            fichero = tc.get("classname", "").split(".")[-1] + ".py"
            estado = "pasa"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "falla"
                elif hijo.tag == "skipped":
                    estado = "xfail" if "xfail" in (hijo.get("type", "") + hijo.get("message", "")) else "saltada"
            base = re.sub(r"\[.*\]$", "", tc.get("name", ""))
            res.setdefault(fichero, []).append((base, estado))
        return res


def catalogo() -> str:
    res = _ejecuta()
    lineas = ["# Circuitos: catálogo por examen de la UPC (regla 11)", "",
              "Generado por `python tools/catalogo_upc.py --write` a partir del resultado **real** de pytest (no se "
              "escribe a mano). Ver el docstring de la herramienta para qué significa cada estado y sus límites.", ""]
    total = defaultdict(int)
    for fichero, titulo in FICHEROS.items():
        disc, fuera, parc = _dicts(RAIZ / "tests" / fichero)
        revisado = fichero in _auditados()
        grupos: dict = defaultdict(list)
        for nombre, estado in res.get(fichero, []):
            if any(m in nombre for m in _META):
                continue
            grupos[_grupo(nombre)].append((nombre, estado))
        usadas = set()
        filas = []
        for g, pruebas in sorted(grupos.items()):
            casan = [k for k in disc if _casa(k, g, pruebas)]
            parciales = [k for k in parc if _casa(k, g, pruebas)]
            usadas.update(casan)
            if any(e == "falla" for _p, e in pruebas):
                estado = "fallo"
            elif parciales:
                estado = "parcial; discrepa" if casan else "parcial"
            elif casan:
                estado = "discrepa (declarada)"
            elif "SIN solución" in titulo:
                estado = "cuadra con la resolución propia (oráculo; sin solución oficial)"
            else:
                estado = "coincide" if revisado else "coincide (sin revisar)"
            casan = casan + [f"PARCIAL {x}" for x in parciales]
            n = len(pruebas)
            filas.append(f"| `{g}` | {n} | {estado} | {'; '.join(casan) or '—'} |")
            if "SIN solución" not in titulo:
                total[estado] += 1
        sin_grupo = [k for k in disc if k not in usadas]
        marca = "revisado con la regla 11 del 2026-11-29" if revisado else \
            "**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»"
        lineas += [f"## {titulo}", "", f"`tests/{fichero}` ({marca})", "",
                   "| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |", "|---|---|---|---|", *filas, ""]
        if fuera:
            lineas += ["Fuera (sin prueba, con su motivo en el fichero): " + "; ".join(f"`{k}`" for k in fuera), ""]
        if sin_grupo:
            lineas += ["Discrepancias declaradas que no casan por nombre con ningún grupo: "
                       + "; ".join(f"`{k}`" for k in sin_grupo), ""]
    lineas += ["## Total (sin el examen sin solución oficial)", "",
               "| Estado | Grupos |", "|---|---|", *[f"| {k} | {v} |" for k, v in sorted(total.items())], ""]
    return "\n".join(lineas)


if __name__ == "__main__":
    texto = catalogo()
    if "--write" in sys.argv:
        SALIDA.write_text(texto, encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    else:
        print(texto)
