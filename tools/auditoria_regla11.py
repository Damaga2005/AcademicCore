# SPDX-License-Identifier: MIT
"""Auditoría estática de la regla 11 de AGENTS.md: «el motor resuelve el examen; la prueba solo comprueba».

Uso (desde la raíz):  python tools/auditoria_regla11.py [--write]

Recorre los ficheros de exámenes oficiales de Circuitos (``tests/test_circuits*`` cuyo nombre o
contenido es de examen, la misma regla que la marca local-only de CI-16) y, en cada función de
prueba cuyo nombre **no** contiene ``parcial`` ni ``oraculo`` (comprobación independiente que no
es la comparación con la solución oficial: forma cerrada, cadena de redondeos de la resolución…),
señala:

* ``dato calculado``: una asignación, o un argumento de llamada, con aritmética (``+ - * / **``)
  entre números o nombres; es decir, la prueba deriva un dato en vez de transcribirlo;
* ``cuenta sobre la salida``: aritmética sobre lo que devuelve el motor (``x.valor[...]``,
  ``.tensiones``, ``.corrientes``, ``.equivalente``, ``.solucion``, ``.exacto``, ``.evalua(...)``…);
* ``búsqueda``: un ``while`` o un ``for`` sobre ``range(...)`` dentro de la prueba (bisecciones,
  iteraciones); un ``for`` sobre una tupla de puntos de muestra no cuenta.

No cuentan: multiplicar o dividir por una potencia de 10 o por una constante de prefijo SI con nombre
(``k``, ``m``, ``u``…: cambio de unidad de presentación), los
literales negativos, concatenar texto, ``Fraction(a, b)``/``F(a, b)`` y la aritmética dentro de
``pytest.approx``, de una ``lambda``, de una función interna ``oficial*`` o de ``oficial(...)``/``enunciado(...)`` (la respuesta oficial transcrita como
función o como la expresión que imprime la solución).

**Límites.** Es una heurística sintáctica: no ve una cuenta escondida en una función auxiliar sin
prueba, ni distingue una transcripción legítima de una deducción si las dos son literales. Una
señal es una pista para revisar a mano, no una condena; la ausencia de señales no prueba que el
fichero cumpla la regla. La revisión a mano manda y se anota en ``AUDITADOS``.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "labs" / "CIRCUITS_REGLA11_AUDITORIA.md"
_NOMBRE = re.compile(r"upc|examen|parcial|ocw|tudelft|resuelt|oficial|garcia|_cce_")
_SALIDAS = {"valor", "tensiones", "corrientes", "equivalente", "solucion", "exacto", "evalua",
            "expresion", "vth", "rth", "i_norton", "xinf", "minimo", "maximo"}
#: Ficheros revisados a mano con la regla del 2026-11-29 (UPC, MIT y TU Delft, todos): deben quedar sin señales.
AUDITADOS = (
    "test_circuits_ac2_upc_garcia.py",
    "test_circuits_ejercicios_cce_resueltos.py",
    "test_circuits_ejercicios_cce_transitorios.py",
    "test_circuits_examen_cce_20240112.py",
    "test_circuits_examenes_tc_resueltos.py",
    "test_circuits_mit_ocw_6003_6101_formulas_motor.py",
    "test_circuits_mit_ocw_6003_ampliacion.py",
    "test_circuits_mit_ocw_6003_examenes.py",
    "test_circuits_mit_ocw_6003_mathlab2_motor.py",
    "test_circuits_mit_ocw_6003_mathlab_motor.py",
    "test_circuits_mit_ocw_6003_motor.py",
    "test_circuits_mit_ocw_6003_pdf2_motor.py",
    "test_circuits_mit_ocw_6003_pdf_motor.py",
    "test_circuits_mit_ocw_6012_examenes_motor.py",
    "test_circuits_mit_ocw_6012_final_fall05_motor2.py",
    "test_circuits_mit_ocw_6012_final_spr01_motor.py",
    "test_circuits_mit_ocw_6012_formulas_motor.py",
    "test_circuits_mit_ocw_6012_mathlab_motor.py",
    "test_circuits_mit_ocw_6012_pdf_motor.py",
    "test_circuits_mit_ocw_6012_q1_fall05_motor.py",
    "test_circuits_mit_ocw_6012_q1_spr01_motor.py",
    "test_circuits_mit_ocw_6012_q2_fall05_motor2.py",
    "test_circuits_mit_ocw_6012_q2_finales_motor.py",
    "test_circuits_mit_ocw_6012_q2_spr01_motor.py",
    "test_circuits_mit_ocw_6013.py",
    "test_circuits_mit_ocw_6013_6622_motor2.py",
    "test_circuits_mit_ocw_6013_ampliacion.py",
    "test_circuits_mit_ocw_6013_examen_motor.py",
    "test_circuits_mit_ocw_6013_mathlab2_motor.py",
    "test_circuits_mit_ocw_6013_mathlab_motor.py",
    "test_circuits_mit_ocw_6013_ondas_pdf_motor.py",
    "test_circuits_mit_ocw_6013_pset03_motor.py",
    "test_circuits_mit_ocw_6013_quizzes_motor.py",
    "test_circuits_mit_ocw_601sc_motor.py",
    "test_circuits_mit_ocw_6101.py",
    "test_circuits_mit_ocw_6101_ps5.py",
    "test_circuits_mit_ocw_6622.py",
    "test_circuits_mit_ocw_6622_6013_motor.py",
    "test_circuits_mit_ocw_6622_ampliacion.py",
    "test_circuits_mit_ocw_6622_assess02_zeta_motor.py",
    "test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py",
    "test_circuits_mit_ocw_6622_evaluaciones.py",
    "test_circuits_mit_ocw_6622_evaluaciones_motor.py",
    "test_circuits_mit_ocw_6622_formulas_motor.py",
    "test_circuits_mit_ocw_6622_mathlab2_motor.py",
    "test_circuits_mit_ocw_6622_mathlab_motor.py",
    "test_circuits_mit_ocw_6622_pdf_motor.py",
    "test_circuits_mit_ocw_6622_ps02_motor.py",
    "test_circuits_mit_ocw_6622_ps03_ps07_motor.py",
    "test_circuits_mit_ocw_6622_ps04_motor.py",
    "test_circuits_motor_vs_ocw_6012.py",
    "test_circuits_parciales_ac_resueltos.py",
    "test_circuits_tudelft_et4119.py",
    "test_circuits_tudelft_et4252_motor.py",
    "test_circuits_tudelft_formulas_motor.py",
    "test_circuits_upc_discrepancias_oficial_ac2.py",
    "test_circuits_upc_discrepancias_oficial_cce_resueltos.py",
    "test_circuits_upc_discrepancias_oficial_cce_transitorios.py",
    "test_circuits_upc_discrepancias_oficial_parciales.py",
    "test_circuits_upc_discrepancias_oficial_tc.py",
)


_MARCA = "# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye"
_EXAMEN_CON_ANO = re.compile(r"(?i)\b(examen|exam|parcial|final|convocatoria|quiz)\b[^\n]{0,40}\b(19|20)[0-9]{2}\b")


def ficheros() -> list:
    """Los ficheros de exámenes: la misma regla que la marca local-only de CI-16 (nombre o un examen
    con año en el texto) **o** la propia marca (2026-11-29: antes solo el nombre, y se escapaba
    ``test_circuits_ejercicios_cce_transitorios.py``)."""
    out = []
    for p in sorted((RAIZ / "tests").glob("test_circuits*.py")):
        if "auditoria" in p.name or "ci16_distribucion" in p.name or "ocw_manifiesto" in p.name:
            continue                      # meta: coherencia del manifiesto de fuentes, no un examen
        if p.name == "test_circuits_ci2_examenes.py":
            continue                      # casos del spec (no soluciones oficiales): regresión, fuera de la regla 11
        t = p.read_text(encoding="utf-8")
        if _NOMBRE.search(p.name) or _MARCA in t or _EXAMEN_CON_ANO.search(t.replace(_MARCA, "")):
            out.append(p)
    return out


def _potencia_de_10(n) -> bool:
    if (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and isinstance(n.left, ast.Constant)
            and n.left.value == 10 and isinstance(n.right, ast.Constant) and isinstance(n.right.value, int)):
        return True                     # 10 ** 4: se escribe así, no se calcula
    if not isinstance(n, ast.Constant) or not isinstance(n.value, (int, float)) or n.value == 0:
        return False
    v = abs(float(n.value))
    import math
    e = math.log10(v)
    return abs(e - round(e)) < 1e-12


_PREFIJOS = {"k", "m", "u", "n", "p", "M", "G", "kilo", "mili", "micro"}


def _es_prefijo(n) -> bool:
    """Una constante de prefijo SI con nombre (``k = 1000``, ``m = F(1, 1000)``, ``u``…)."""
    return isinstance(n, ast.Name) and n.id in _PREFIJOS


def _es_unidad(b: ast.BinOp) -> bool:
    return isinstance(b.op, (ast.Mult, ast.Div)) and any(
        _potencia_de_10(x) or _es_prefijo(x) for x in (b.right, b.left))


def _es_texto(b: ast.BinOp) -> bool:
    """Concatenar texto (``"V1 in 0 1\\n" + cuerpo``) no es aritmética."""
    return isinstance(b.op, ast.Add) and any(
        (isinstance(x, ast.Constant) and isinstance(x.value, str)) or isinstance(x, ast.JoinedStr)
        or isinstance(x, (ast.List, ast.Tuple, ast.ListComp)) or _es_texto_o_lista(x)
        for x in (b.left, b.right))


def _es_texto_o_lista(x) -> bool:
    """``[...] + el[:-1] + [...]``: concatenar listas de elementos de la transcripción."""
    return isinstance(x, ast.BinOp) and _es_texto(x)


def _toca_salida(n) -> bool:
    for x in ast.walk(n):
        if isinstance(x, ast.Attribute) and x.attr in _SALIDAS:
            return True
    return False


def _binops(n, excluye_lambda=True):
    """BinOps de ``n`` que no son cambio de unidad, saltando approx(), F()/Fraction() y lambdas."""
    pila = [n]
    while pila:
        x = pila.pop()
        if isinstance(x, ast.Lambda) and excluye_lambda:
            continue
        if isinstance(x, ast.Call):
            f = x.func
            nombre = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if nombre in ("approx", "F", "Fraction", "Decimal", "D", "q", "oficial", "enunciado"):
                continue
        if isinstance(x, ast.BinOp) and not _es_unidad(x) and not _es_texto(x) and not _potencia_de_10(x):
            yield x
        pila.extend(ast.iter_child_nodes(x))


_EXENTAS = ("approx", "F", "Fraction", "Decimal", "D", "q", "oficial", "enunciado")


def _nombre(call) -> str:
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def _es_range(it) -> bool:
    """Un bucle de iteraciones (``range(40)``: bisección, punto fijo) y no uno sobre puntos de muestra."""
    return isinstance(it, ast.Call) and getattr(it.func, "id", "") == "range"


def _recorre(f):
    """``ast.walk`` sin entrar en funciones internas ``oficial*`` ni lambdas (la respuesta oficial)."""
    pila = list(ast.iter_child_nodes(f))
    while pila:
        x = pila.pop()
        if isinstance(x, ast.Lambda) or (isinstance(x, ast.FunctionDef) and x.name.startswith("oficial")):
            continue
        if isinstance(x, ast.Call) and _nombre(x) in _EXENTAS:
            continue
        yield x
        pila.extend(ast.iter_child_nodes(x))


def senales(ruta: Path) -> list:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    out = []
    for f in arbol.body:
        if (not isinstance(f, ast.FunctionDef) or not f.name.startswith("test_") or "parcial" in f.name
                or "oraculo" in f.name):
            continue
        if f.name == "test_catalogo_cuenta_honestamente":
            continue
        for x in _recorre(f):
            if isinstance(x, ast.While) or (isinstance(x, ast.For) and _es_range(x.iter)):
                out.append((f.name, x.lineno, "búsqueda"))
            elif isinstance(x, ast.Assign):
                for b in _binops(x.value):
                    out.append((f.name, x.lineno,
                                "cuenta sobre la salida" if _toca_salida(b) else "dato calculado"))
                    break
            elif isinstance(x, ast.Call):
                fn = x.func.attr if isinstance(x.func, ast.Attribute) else getattr(x.func, "id", "")
                if fn in ("approx", "F", "Fraction", "Decimal", "D", "q", "oficial", "enunciado"):
                    continue
                for a in [*x.args, *(k.value for k in x.keywords)]:
                    if isinstance(a, ast.JoinedStr):
                        a = ast.Tuple([v.value for v in a.values if isinstance(v, ast.FormattedValue)], ast.Load())
                    for b in _binops(a):
                        out.append((f.name, x.lineno,
                                    "cuenta sobre la salida" if _toca_salida(b) else "dato calculado"))
                        break
            elif isinstance(x, ast.Assert):
                for b in _binops(x.test):
                    if _toca_salida(b):
                        out.append((f.name, x.lineno, "cuenta sobre la salida"))
                        break
    vistos, unicos = set(), []
    for s in out:
        if s not in vistos:
            vistos.add(s)
            unicos.append(s)
    return unicos


def informe() -> str:
    lineas = ["# Circuitos: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)", "",
              "Generado por `python tools/auditoria_regla11.py --write`. Heurística sintáctica: ver el docstring de la "
              "herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano.", "",
              "| Fichero | Revisado a mano (2026-11-29) | Pruebas con señales | Señales |", "|---|---|---|---|"]
    total_f = total_s = 0
    for p in ficheros():
        s = senales(p)
        n_pruebas = len({x[0] for x in s})
        total_f += bool(s)
        total_s += len(s)
        lineas.append(f"| `{p.name}` | {'sí' if p.name in AUDITADOS else 'no'} | {n_pruebas} | {len(s)} |")
    lineas += ["", f"Ficheros: {len(ficheros())}; con señales: {total_f}; señales: {total_s}; "
               f"revisados a mano: {len(AUDITADOS)}.", ""]
    return "\n".join(lineas)


if __name__ == "__main__":
    if "--detalle" in sys.argv:
        for p in ficheros():
            for nombre, linea, tipo in senales(p):
                print(f"{p.name}:{linea}: {tipo} ({nombre})")
    elif "--write" in sys.argv:
        SALIDA.write_text(informe(), encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    else:
        print(informe())
