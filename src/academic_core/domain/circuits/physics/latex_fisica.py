# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-A: LaTeX de los pasos de Física (``Trace.add(latex=…)``).

Un paso de Física es una ley aplicada a unos datos: se escribe como la ecuación
**simbólica**, la misma ecuación **con los números sustituidos** y el **resultado**
con su unidad. Las dos primeras salen de **una sola plantilla** (:func:`ec`), así
que no pueden contradecirse; el test comprueba con un lector independiente
(``sympy.parsing.latex``) que la sustitución numérica da el resultado del motor.

Plantilla: LaTeX con marcadores ``«nombre»`` y el producto ``·``:

- ``«m»`` se escribe como el símbolo (``valores["m"][0]``) en la forma simbólica y
  como el número (``valores["m"][1]``) en la sustituida (entre paréntesis si es
  negativo, va en notación científica o es el argumento de una función:
  ``\\cos «t»`` → ``\\cos\\left(1.1\\right)``);
- un valor ``(símbolo, número, "°")`` es un ángulo en grados: se sustituye
  con ``^{\\circ}``;
- ``·`` es un producto: yuxtaposición (``\\,``) en la simbólica y ``\\cdot`` en
  la sustituida, para que dos números no se peguen.

Números: 4 cifras significativas (:func:`num`). Si el resultado o algún dato
sustituido está redondeado, el resultado va tras ``\\approx``, no tras ``=``:
es honesto con el redondeo. Ángulos en grados con
``^{\\circ}``. Unidades en ``\\mathrm`` tras un espacio fino (:func:`unidad`).
Sin ``siunitx``: KaTeX no lo tiene.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

IGUAL = r"\;=\;"
APROX = r"\;\approx\;"
CIFRAS = 4

_MARCA = re.compile(r"«([A-Za-z_][A-Za-z0-9_]*)»")
#: una función aplicada sin paréntesis justo antes de un marcador
_ANTES_DE_ARGUMENTO = re.compile(r"(\\(?:sin|cos|tan|ln|log|exp|arcsin|arccos|arctan)|\\operatorname\{[A-Za-z]+\})\s+(?=«)")
_FUNCION = re.compile(r"(\\(?:sin|cos|tan|ln|log|exp|arcsin|arccos|arctan)|\\operatorname\{[A-Za-z]+\})\s*$")


def num(x: float, cifras: int = CIFRAS) -> str:
    """Número en LaTeX con ``cifras`` significativas; ``a \\times 10^{n}`` si hace falta."""
    x = float(x)
    if math.isnan(x):
        raise ValueError("no se escribe NaN como resultado de un paso")
    if math.isinf(x):
        return r"\infty" if x > 0 else r"-\infty"
    if x == 0:
        return "0"
    s = f"{x:.{cifras}g}"
    r = float(s)
    if r == int(r) and abs(r) < 1e6:
        return str(int(r))
    if 1e-3 <= abs(r) < 1e6:
        return f"{r:f}".rstrip("0").rstrip(".")
    if "e" in s:
        mant, exp = s.split("e")
        return rf"{mant} \times 10^{{{int(exp)}}}"
    return s


def _exacto(x: float, cifras: int = CIFRAS) -> bool:
    """¿El número escrito con ``cifras`` es exactamente ``x``?"""
    x = float(x)
    if not math.isfinite(x) or x == 0:
        return True
    return float(f"{x:.{cifras}g}") == x


def unidad(u: str) -> str:
    """``\\,\\mathrm{u}``; ``°`` → ``^{\\circ}``; vacío si no hay unidad."""
    if not u:
        return ""
    if u in ("°", "deg"):
        return r"^{\circ}"
    return rf"\,\mathrm{{{u}}}"


def _sustituye(plantilla: str, valores: Mapping[str, tuple[str, float]], numerica: bool) -> str:
    def cambia(m: re.Match) -> str:
        nombre = m.group(1)
        if nombre not in valores:
            raise KeyError(f"la plantilla usa «{nombre}» y no está en los valores")
        simbolo, valor, *resto = valores[nombre]
        if not numerica:
            # «E^{*}» al cuadrado: dos exponentes seguidos no son LaTeX válido
            return rf"\left({simbolo}\right)" if "^" in simbolo and plantilla[m.end():m.end() + 1] == "^" else simbolo
        t = num(valor)
        if resto and resto[0] == "°":
            t += r"^{\circ}"
        # argumento de una función («\cos «t»»): entre paréntesis, para que
        # «\cos 1.1 \cdot 2» no se lea como cos(1.1·2)
        if float(valor) < 0 or r"\times" in t or _FUNCION.search(plantilla[:m.start()]):
            return rf"\left({t}\right)"
        return t

    if numerica:  # «\cos «t»» → «\cos«t»»: el número irá como «\cos\left(1.1\right)»
        plantilla = _ANTES_DE_ARGUMENTO.sub(r"\1", plantilla)
    texto = _MARCA.sub(cambia, plantilla)
    return texto.replace("·", r" \cdot " if numerica else r"\,")


def ec(simbolo: str, plantilla: str, valores: Mapping[str, tuple[str, float]],
       resultado: float, u: str = "") -> str:
    """``símbolo = fórmula = fórmula con números ≈ resultado unidad``.

    Si la plantilla no tiene marcadores (una constante) se omite la sustituida.
    """
    simb = _sustituye(plantilla, valores, numerica=False)
    partes = [simbolo, simb] if simbolo else [simb]
    usados = [valores[n][1] for n in _MARCA.findall(plantilla)]
    if usados:
        partes.append(_sustituye(plantilla, valores, numerica=True))
    rel = IGUAL if _exacto(resultado) and all(_exacto(v) for v in usados) else APROX
    return IGUAL.join(partes) + rel + num(resultado) + unidad(u)


def vector(componentes: Sequence[float], u: str = "") -> str:
    r"""``\left(a,\ b,\ c\right)`` con la unidad detrás."""
    return r"\left(" + r",\ ".join(num(c) for c in componentes) + r"\right)" + unidad(u)


def ec_vector(simbolo: str, simbolica: str, plantillas: Sequence[str],
              valores: Mapping[str, tuple[str, float]], resultado: Sequence[float],
              u: str = "") -> str:
    """Ecuación vectorial componente a componente.

    ``símbolo = simbólica = (pl_x, pl_y, pl_z) con números ≈ (r_x, r_y, r_z) unidad``.
    ``plantillas`` lleva una plantilla por componente (las de :func:`ec`).
    """
    if len(plantillas) != len(resultado):
        raise ValueError("una plantilla por componente")
    sust = r"\left(" + r",\ ".join(_sustituye(p, valores, numerica=True) for p in plantillas) \
        + r"\right)"
    usados = [valores[n][1] for pl in plantillas for n in _MARCA.findall(pl)]
    rel = IGUAL if all(_exacto(c) for c in [*resultado, *usados]) else APROX
    partes = [p for p in (simbolo, simbolica) if p] + [sust]
    return IGUAL.join(partes) + rel + vector(resultado, u)


def dato(simbolo: str, valor: float, u: str = "") -> str:
    """``símbolo = valor unidad`` (un dato o un valor intermedio, sin cálculo)."""
    rel = IGUAL if _exacto(valor) else APROX
    return f"{simbolo}{rel}{num(valor)}{unidad(u)}"


def sistema(*lineas: str) -> str:
    """Varias ecuaciones, una por línea (``gathered``). Las vacías se descartan.

    Devuelve ``""`` si no queda ninguna: el paso queda sin migrar, no se inventa.
    """
    ls = [x for x in lineas if x]
    if not ls:
        return ""
    if len(ls) == 1:
        return ls[0]
    return r"\begin{gathered}" + r" \\ ".join(ls) + r"\end{gathered}"


def texto(t: str) -> str:
    r"""Una conclusión en palabras dentro de la fórmula (``\text{…}``)."""
    limpio = t.replace("\\", "").replace("{", "(").replace("}", ")")
    return rf"\text{{{limpio}}}"


def componentes(nombre: str, simbolo: str, v: Sequence[float]) -> dict[str, tuple[str, float]]:
    """Valores de las componentes de un vector: ``«nombrex»`` → ``simbolo_{x}``."""
    return {f"{nombre}{c}": (f"{simbolo}_{{{c}}}", float(v[i]) if i < len(v) else 0.0)
            for i, c in enumerate("xyz")}


def plantillas_cruz(a: str, b: str) -> list[str]:
    """Plantillas de las componentes de ``a × b`` (marcadores de :func:`componentes`)."""
    return [f"«{a}y»·«{b}z» - «{a}z»·«{b}y»",
            f"«{a}z»·«{b}x» - «{a}x»·«{b}z»",
            f"«{a}x»·«{b}y» - «{a}y»·«{b}x»"]


def plantillas_suma(*nombres: str) -> list[str]:
    """Plantillas de las componentes de la suma de vectores."""
    return [" + ".join(f"«{n}{c}»" for n in nombres) for c in "xyz"]
