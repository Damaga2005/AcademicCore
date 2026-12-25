# SPDX-License-Identifier: MIT
"""Contrastes que comparan grupos: dos medias (con σ conocidas, varianzas iguales o Welch), datos emparejados, dos varianzas, dos proporciones y varias medias (ANOVA de un factor).

Cada función deja el estadístico y su ley bajo H₀; el p-valor, la región crítica y la decisión los pone ``estadistica``, igual que en los contrastes de un solo grupo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab.probabilidad_base import _error, fraccion
from academic_core.domain.circuits.mathlab.trace import Trace

TIPOS = ("dif_medias", "pareadas", "dos_varianzas", "dif_proporciones", "anova")
_SIMBOLO = {"distinta": "≠", "mayor": ">", "menor": "<"}


@dataclass
class Planteado:
    nombre: str
    estadistico: float
    distribucion: probabilidad_distribuciones.Distribucion
    ley: str
    alternativa: str
    detalle: dict = field(default_factory=dict)


def _dos(e: dict) -> tuple[dict, dict]:
    if not isinstance(e.get("grupo1"), dict) or not isinstance(e.get("grupo2"), dict):
        raise _error("BAD_INPUT", "faltan los datos del «grupo1» y del «grupo2»")
    return e["grupo1"], e["grupo2"]


def _de(e: dict, trace: Trace) -> tuple[int, Fraction, Fraction | None]:
    from academic_core.domain.circuits.mathlab import estadistica

    return estadistica._resumen(e, trace)


def _g(v) -> str:
    return f"{float(v):.6g}"


def _dif_medias(e: dict, alt: str, trace: Trace) -> Planteado:
    g1, g2 = _dos(e)
    (n1, m1, s1), (n2, m2, s2) = _de(g1, trace), _de(g2, trace)
    d0 = fraccion(e["diferencia"], "la diferencia supuesta") if e.get("diferencia") is not None else Fraction(0)
    if min(n1, n2) < 1:
        raise _error("BAD_INPUT", "cada grupo tiene que tener algún dato")
    dif = float(m1 - m2 - d0)
    nombre = f"H₀: μ₁ − μ₂ = {d0} frente a H₁: μ₁ − μ₂ {_SIMBOLO[alt]} {d0}" if d0 else f"H₀: μ₁ = μ₂ frente a H₁: μ₁ {_SIMBOLO[alt]} μ₂"
    detalle = {"x̄₁ − x̄₂": _g(m1 - m2)}
    if g1.get("sigma") is not None and g2.get("sigma") is not None:
        v = fraccion(g1["sigma"], "σ₁") ** 2 / n1 + fraccion(g2["sigma"], "σ₂") ** 2 / n2
        d, ley, como = probabilidad_distribuciones.distribucion("normal", {}), "N(0, 1)", "σ₁ y σ₂ conocidas: Z = (x̄₁ − x̄₂)/√(σ₁²/n₁ + σ₂²/n₂)"
    else:
        if s1 is None or s2 is None or min(n1, n2) < 2:
            raise _error("BAD_INPUT", "falta la desviación de algún grupo, o hay un grupo con un solo dato")
        if e.get("varianzas_iguales") in (False, "no", "false", "0"):
            a, b = s1 / n1, s2 / n2
            v = a + b
            if not v:
                raise _error("BAD_INPUT", "los dos grupos tienen todos sus datos iguales: no hay con qué comparar")
            nu = (a + b) ** 2 / (a * a / (n1 - 1) + b * b / (n2 - 1))
            como = f"varianzas distintas (Welch): T = (x̄₁ − x̄₂)/√(s₁²/n₁ + s₂²/n₂), con ν ≈ {_g(nu)}"
            nu = nu.limit_denominator(10**6)
        else:
            nu = Fraction(n1 + n2 - 2)
            sp2 = ((n1 - 1) * s1 + (n2 - 1) * s2) / nu
            v = sp2 * (Fraction(1, n1) + Fraction(1, n2))
            como = f"varianzas iguales: s_p² = ((n₁ − 1)s₁² + (n₂ − 1)s₂²)/(n₁ + n₂ − 2) = {_g(sp2)} y T = (x̄₁ − x̄₂)/(s_p·√(1/n₁ + 1/n₂))"
            detalle["s_p"] = _g(math.sqrt(sp2))
            trace.hipotesis("contraste.igualdad", "σ₁² = σ₂²", "se supone; si no, se pide «varianzas distintas» (Welch)")
        d, ley = probabilidad_distribuciones.distribucion("t", {"nu": nu}), f"t con {_g(nu)} g.l.".replace(".", ",", int(nu.denominator > 1))
    if not v:
        raise _error("BAD_INPUT", "los dos grupos tienen todos sus datos iguales: no hay con qué comparar")
    t = dif / math.sqrt(v)
    trace.metodo("contraste.dif_medias", f"{como} = {t:.6g} ~ {ley} bajo H₀", why="los dos grupos son independientes: las varianzas de las dos medias se suman")
    return Planteado(nombre, t, d, ley, alt, detalle)


def _pareadas(e: dict, alt: str, trace: Trace) -> Planteado:
    a, b = ([fraccion(v, "un dato") for v in e.get(k) or ()] for k in ("antes", "despues"))
    if len(a) != len(b) or len(a) < 2:
        raise _error("BAD_INPUT", f"los datos van por parejas: hay {len(a)} de antes y {len(b)} de después")
    dif = [y - x for x, y in zip(a, b, strict=True)]
    n = len(dif)
    media = sum(dif, Fraction(0)) / n
    s2 = sum(((x - media) ** 2 for x in dif), Fraction(0)) / (n - 1)
    if not s2:
        raise _error("BAD_INPUT", "todas las diferencias son iguales: el estadístico no está definido")
    t = float(media) / math.sqrt(s2 / n)
    trace.metodo("contraste.pareadas", f"diferencias después − antes: d̄ = {_g(media)}, s_d = {_g(math.sqrt(s2))}; T = d̄/(s_d/√n) = {t:.6g}", why="son los mismos medidos dos veces: se mira la diferencia de cada uno, y es un contraste sobre una sola media")
    return Planteado(f"H₀: la diferencia media (después − antes) es 0 frente a H₁: es {_SIMBOLO[alt]} 0", t, probabilidad_distribuciones.distribucion("t", {"nu": n - 1}), f"t con {n - 1} g.l.", alt,
                     {"diferencia media": _g(media), "s de las diferencias": _g(math.sqrt(s2))})


def _dos_varianzas(e: dict, alt: str, trace: Trace) -> Planteado:
    resumen = []
    for g in _dos(e):                                        # aquí la media no hace falta
        resumen.append(_de(g if g.get("datos") is not None or g.get("media") is not None else {**g, "media": 0}, trace))
    (n1, _m1, s1), (n2, _m2, s2) = resumen
    if not s1 or not s2 or min(n1, n2) < 2:
        raise _error("BAD_INPUT", "falta la desviación de algún grupo, o es 0")
    t = float(s1 / s2)
    trace.metodo("contraste.dos_varianzas", f"F = s₁²/s₂² = {_g(s1)}/{_g(s2)} = {t:.6g} ~ F({n1 - 1}, {n2 - 1}) bajo H₀", why="si las poblaciones son normales y tienen la misma varianza, el cociente de cuasivarianzas sigue una F")
    return Planteado(f"H₀: σ₁² = σ₂² frente a H₁: σ₁² {_SIMBOLO[alt]} σ₂²", t, probabilidad_distribuciones.distribucion("f", {"d1": n1 - 1, "d2": n2 - 1}), f"F con {n1 - 1} y {n2 - 1} g.l.", alt)


def _dif_proporciones(e: dict, alt: str, trace: Trace) -> Planteado:
    casos = []
    for g in _dos(e):
        n = int(fraccion(g["n"], "n"))
        x = fraccion(g["exitos"], "éxitos") if g.get("exitos") is not None else fraccion(g["p"], "p") * n
        if n < 1 or not 0 <= x <= n:
            raise _error("BAD_INPUT", "los que lo cumplen tienen que estar entre 0 y el tamaño del grupo")
        casos.append((n, x))
    (n1, x1), (n2, x2) = casos
    p = (x1 + x2) / (n1 + n2)
    if not 0 < p < 1:
        raise _error("BAD_INPUT", "en los dos grupos lo cumplen todos o ninguno: no hay con qué comparar")
    t = float(x1 / n1 - x2 / n2) / math.sqrt(p * (1 - p) * (Fraction(1, n1) + Fraction(1, n2)))
    trace.metodo("contraste.dif_proporciones", f"p̂ de los dos juntos = {_g(p)}; Z = (p̂₁ − p̂₂)/√(p̂(1 − p̂)(1/n₁ + 1/n₂)) = {t:.6g}", why="bajo H₀ la proporción es la misma, así que se estima juntando los dos grupos")
    pocos = min(n * q for n in (n1, n2) for q in (p, 1 - p))
    trace.hipotesis("contraste.grandes", "n·p̂ y n·(1 − p̂) de al menos 5 en cada grupo", "se cumple" if pocos >= 5 else f"NO se cumple: el menor es {_g(pocos)}")
    return Planteado(f"H₀: p₁ = p₂ frente a H₁: p₁ {_SIMBOLO[alt]} p₂", t, probabilidad_distribuciones.distribucion("normal", {}), "N(0, 1) aproximada", alt, {"p̂₁": _g(x1 / n1), "p̂₂": _g(x2 / n2), "p̂ de los dos juntos": _g(p)})


def _anova(e: dict, _alt: str, trace: Trace) -> Planteado:
    grupos = [[fraccion(v, "un dato") for v in g] for g in e.get("grupos") or ()]
    if len(grupos) < 2 or min(map(len, grupos), default=0) < 1:
        raise _error("BAD_INPUT", "hacen falta al menos dos grupos con datos")
    n, k = sum(map(len, grupos)), len(grupos)
    if n <= k:
        raise _error("BAD_INPUT", "hace falta algún grupo con más de un dato")
    medias = [sum(g, Fraction(0)) / len(g) for g in grupos]
    total = sum((v for g in grupos for v in g), Fraction(0)) / n
    entre = sum((len(g) * (m - total) ** 2 for g, m in zip(grupos, medias, strict=True)), Fraction(0))
    dentro = sum(((v - m) ** 2 for g, m in zip(grupos, medias, strict=True) for v in g), Fraction(0))
    if sum(((v - total) ** 2 for g in grupos for v in g), Fraction(0)) != entre + dentro:
        raise _error("DISCREPANT", "la suma de cuadrados total no es la de entre grupos más la de dentro")
    if not dentro:
        raise _error("BAD_INPUT", "dentro de cada grupo todos los datos son iguales: el estadístico no está definido")
    cm1, cm2 = entre / (k - 1), dentro / (n - k)
    t = float(cm1 / cm2)
    trace.metodo("contraste.anova", f"suma de cuadrados (SC) entre grupos: {_g(entre)} con {k - 1} g.l.; dentro de los grupos: {_g(dentro)} con {n - k} g.l.; cada una entre sus grados de libertad (CM), F = {_g(cm1)}/{_g(cm2)} = {t:.6g}",
                 why="si todas las medias son iguales, lo que varían las medias de los grupos y lo que varían los datos dentro de cada uno estiman la misma varianza, y su cociente ronda el 1")
    trace.verificacion("contraste.anova_suma", "la variación total, contada aparte, es la de entre grupos más la de dentro")
    trace.hipotesis("contraste.anova_supuestos", "grupos independientes, normales y con la misma varianza", "se supone")
    return Planteado("H₀: todas las medias son iguales frente a H₁: alguna es distinta", t, probabilidad_distribuciones.distribucion("f", {"d1": k - 1, "d2": n - k}), f"F con {k - 1} y {n - k} g.l.", "mayor",
                     {"medias": [_g(m) for m in medias], "entre grupos (SC; g.l.; CM)": [_g(entre), str(k - 1), _g(cm1)], "dentro (SC; g.l.; CM)": [_g(dentro), str(n - k), _g(cm2)], "total (SC; g.l.)": [_g(entre + dentro), str(n - 1)]})


def plantea(e: dict, tipo: str, alternativa: str, trace: Trace) -> Planteado:
    return {"dif_medias": _dif_medias, "pareadas": _pareadas, "dos_varianzas": _dos_varianzas, "dif_proporciones": _dif_proporciones, "anova": _anova}[tipo](e, alternativa, trace)


__all__ = ["TIPOS", "Planteado", "plantea"]
