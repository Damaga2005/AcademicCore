# SPDX-License-Identifier: MIT
"""Fase 2 (pasos LaTeX de Física): piezas comunes de los tests por bloque.

- :func:`reglas_de_fuente`: las reglas de ``traza.add`` leídas del código (AST).
- :func:`corpus`: pasos de cálculos reales por la entrada pública.
- :func:`oraculo`: en cada línea ``A = B = … ≈ valor unidad``, todo trozo que
  ``sympy.parsing.latex`` lee como número (tuplas componente a componente) tiene
  que dar el valor escrito al final. La tolerancia (:func:`tolerancia`) sale de una
  cota del error de redondeo: cada número escrito (4 cifras significativas, error
  relativo ≤ 5·10⁻⁴) se perturba y se suman los cambios del resultado. Así una
  cancelación da una tolerancia mayor solo donde de verdad la hay, y una
  constante grande (k ≈ 9·10⁹) no afloja las demás líneas. Un error de evaluación
  en algo que sympy leyó hace fallar.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from tests.test_mathlab_latex_expr import _normaliza

FIS = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
#: por encima de este error relativo admitido, el trozo se cuenta como sensible al redondeo
SENSIBLE = 0.05


def reglas_de_fuente(ficheros, *, solo: dict[str, tuple[str, ...]] | None = None,
                     fuera: tuple[str, ...] = ()) -> set[str]:
    """Reglas de los ``traza.add`` de ``ficheros``; ``solo[f]`` limita las de ``f``."""
    solo = solo or {}
    reglas: set[str] = set()
    for f in ficheros:
        arbol = ast.parse((FIS / f).read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "attr", "") == "add":
                for k in nodo.keywords:
                    if (k.arg == "rule" and isinstance(k.value, ast.Constant)
                            and (f not in solo or k.value.value in solo[f])):
                        reglas.add(k.value.value)
    return reglas - set(fuera)


def corpus(casos):
    out = []
    for op, entrada in casos:
        r = C.calcular({"operacion": op, "entrada": entrada})
        out += [(op, r, p) for p in r.traza.steps]
    return out


_UNIDAD = re.compile(r"\\,\\mathrm\{(?:[^{}]|\{[^{}]*\})*\}\s*$")
_GRADOS = re.compile(r"(\d+(?:\.\d+)?)\^\{\\circ\}")
_SEP = re.compile(r"\\;=\\;|\\;\\approx\\;")


#: error relativo máximo de un número escrito con 4 cifras significativas
REDONDEO = 5e-4


def _lineas(tex: str) -> list[str]:
    t = tex.removeprefix(r"\begin{gathered}").removesuffix(r"\end{gathered}")
    return [x.strip() for x in t.split(r" \\ ")]


def _componentes(trozo: str) -> list[str]:
    """``\\left(a,\\ b\\right)`` → [a, b] (comas de nivel superior); otro → [trozo]."""
    t = trozo.strip()
    if not (t.startswith(r"\left(") and t.endswith(r"\right)")):
        return [t]
    dentro = t[len(r"\left("):-len(r"\right)")]
    partes, nivel, actual = [], 0, ""
    i = 0
    while i < len(dentro):
        if dentro.startswith(r"\left", i):
            nivel += 1
        elif dentro.startswith(r"\right", i):
            nivel -= 1
        c = dentro[i]
        if c in "{":
            nivel += 1
        elif c in "}":
            nivel -= 1
        if c == "," and nivel == 0:
            partes.append(actual)
            actual = ""
            i += 1
            continue
        actual += c
        i += 1
    partes.append(actual)
    if len(partes) == 1:
        return [t]
    return [p.replace(r"\ ", " ").strip() for p in partes]


_NO_SIMBOLOS = ("frac", "sqrt", "left", "right", "cdot", "times", "pi", "sin", "cos", "tan", "ln", "log",
                "exp", "arcsin", "arccos", "arctan", "circ", "infty")


def _solo_numeros(trozo: str) -> bool:
    """¿El trozo no tiene símbolos (solo números, operadores y funciones)?

    Se quitan los comandos que no son símbolos (``_NO_SIMBOLOS``, ``\\operatorname{…}``
    y ``\\mathrm{e}``); si queda alguna letra o comando (``\\omega``…), hay símbolos.
    """
    t = re.sub(r"\\operatorname\{[A-Za-z]+\}|\\mathrm\{e\}", " ", trozo)
    t = re.sub(r"\\(" + "|".join(_NO_SIMBOLOS) + r")(?![A-Za-z])", " ", t)
    return not re.search(r"[A-Za-z]", t)


_CIENTIFICO = re.compile(r"(\d+(?:\.\d+)?) \\times 10\^\{(-?\d+)\}")
_LITERAL = re.compile(r"(?<![\w.])(?<!_\{)(?<!\^\{)\d+(?:\.\d+)?")


def _escala(trozo: str) -> float:
    """El mayor valor absoluto de los números escritos en el trozo."""
    vals = [float(m) * 10.0 ** int(e) for m, e in _CIENTIFICO.findall(trozo)]
    vals += [float(x) for x in _LITERAL.findall(_CIENTIFICO.sub(" ", trozo))]
    return max(vals or [0.0])


def _ruido_de_cero(a: complex, b: complex, trozo: str) -> bool:
    """La fórmula vale exactamente 0 y el motor escribió ruido de coma flotante.

    Ej.: ``v·cos 90°·T``: sympy da 0 y el motor, 6·10⁻¹⁷·v·T. Se acepta solo si
    ``|b| ≤ 10⁻¹² ×`` el mayor número escrito en el trozo.
    """
    return a == 0 and abs(b) <= 1e-12 * _escala(trozo)


def cota_redondeo(expr) -> float:
    """Cuánto puede cambiar ``expr`` si cada número escrito lleva su error de redondeo.

    Se perturba cada número del árbol (``sympy.Number``) en ``REDONDEO`` relativo, de
    uno en uno y en su posición, y se suman los cambios (cota de primer orden). No se
    perturban los exponentes (``10^{-6}``, ``x^{2}``, el ``-1`` de una división) ni
    los ``±1`` que sympy pone al restar: no son datos redondeados. Los demás enteros
    sí (un «300» escrito puede ser 300.04 redondeado): la cota sale holgada, no corta.
    """
    import sympy

    hojas = []

    def recorre(e, ruta):
        if isinstance(e, sympy.Number):
            if e not in (0, 1, -1):
                hojas.append(ruta)
            return
        args = e.args
        if isinstance(e, sympy.Pow):
            args = args[:1]          # solo la base
        for i, h in enumerate(args):
            recorre(h, ruta + (i,))

    def cambia(e, ruta):
        if not ruta:
            return e * (1 + sympy.Float(REDONDEO))
        args = list(e.args)
        args[ruta[0]] = cambia(args[ruta[0]], ruta[1:])
        return e.func(*args, evaluate=False)

    recorre(expr, ())
    base = complex(expr.evalf(30))
    return sum(abs(complex(cambia(expr, r).evalf(30)) - base) for r in hojas)


def tolerancia(valor: complex, cota: float) -> float:
    """El doble de la cota de redondeo de la fórmula más el redondeo del valor final."""
    # sin suelo absoluto: en Física hay valores de 1e-15 (Wb) o 1e-10 (F), y un suelo
    # fijo los dejaría sin comprobar (pasó con 1e-12; lo destapó una mutación)
    return 2.0 * cota + 1.2 * REDONDEO * abs(valor) + 1e-300


def oraculo(pasos):
    """(líneas comprobadas, trozos sensibles al redondeo, fallos).

    «Sensible al redondeo»: la tolerancia que le toca (:func:`tolerancia`) supera
    el 5 % del valor (``SENSIBLE``); ahí el oráculo distingue menos (cancelación).
    """
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.parsing.latex import parse_latex

    def numero(trozo: str):
        """(valor, cota del error por redondeo de los números escritos) o None."""
        # «E» es la energía en Física: el número e (\mathrm{e}) se lee aparte
        t = trozo.replace(r"\mathrm{e}", r"\exp(1)")
        t = _normaliza(t.replace(r"\times", r"\cdot"))
        # grados → radianes después de normalizar (paréntesis simples: «\tan (…)»)
        t = _GRADOS.sub(r"{(\1 \\cdot \\frac{\\pi}{180})}", t)
        try:
            s = parse_latex(t)
        except Exception:  # noqa: BLE001 - lo que sympy no lee no se comprueba (se cuenta aparte)
            return None
        if not isinstance(s, sympy.Expr):
            return None
        s = s.subs({sympy.Symbol("pi"): sympy.pi})
        if s.free_symbols:
            return None
        return complex(s.evalf(30)), cota_redondeo(s)

    comprobadas, cancelacion, falsos = 0, 0, []
    for op, _, p in pasos:
        for linea in _lineas(p.latex or ""):
            if r"\text{" in linea or r"\Longrightarrow" in linea:
                continue
            trozos = _SEP.split(linea)
            if len(trozos) < 3:
                continue
            final = _UNIDAD.sub("", trozos[-1]).strip()
            grados = final.endswith(r"^{\circ}")
            final = final.removesuffix(r"^{\circ}")
            esperado = [numero(c) for c in _componentes(final)]
            if any(v is None for v in esperado):
                falsos.append(f"{op}: el valor final no se lee: {linea}")
                continue
            vals = [v for v, _ in esperado]
            if grados:
                # un ángulo en grados: los trozos (arcsen…) lo dan en radianes
                vals = [v * 3.141592653589793 / 180 for v in vals]
            hubo = False
            for trozo in trozos[1:-1]:
                comps = _componentes(trozo)
                if len(comps) != len(vals):
                    continue
                leidos = [numero(c) for c in comps]
                if any(v is None for v in leidos):
                    # solo números y no se lee: fallo del oráculo o del LaTeX, no un hueco
                    # que se pueda saltar en silencio (regla 6)
                    if all(_solo_numeros(c) for c in comps):
                        falsos.append(f"{op}: {p.rule}: trozo numérico que sympy no lee: {trozo}")
                    continue
                hubo = True
                tols = [tolerancia(b, cota) for (_, cota), b in zip(leidos, vals)]
                cancelacion += any(b != 0 and t > SENSIBLE * abs(b) for t, b in zip(tols, vals))
                if any(abs(a - b) > t and not _ruido_de_cero(a, b, trozo)
                       for (a, _), b, t in zip(leidos, vals, tols)):
                    falsos.append(f"{op}: {p.rule}: {linea}  ({[a for a, _ in leidos]} ≠ {vals})")
            comprobadas += hubo
    return comprobadas, cancelacion, falsos


