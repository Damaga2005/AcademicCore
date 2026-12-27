# SPDX-License-Identifier: MIT
"""Lo que un tema da además de sus letras: la expresión en función del tiempo, ya con sus números, o cuántas caben enteras.

Se escribe con los valores que ha hallado ``despeje_de_formulas``; si falta alguno de los que usa, no se dice nada.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from fractions import Fraction


def _n(x: float) -> str:
    base, _, exp = f"{x:.4g}".replace("-", "−").replace(".", ",").partition("e")
    return base if not exp else f"{base}·10" + str(int(exp.replace("−", "-"))).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def _pi(x: float) -> str:
    """«4π» si lo es; si no, con decimales."""
    f = Fraction(x / math.pi).limit_denominator(24)
    if not f or abs(float(f) * math.pi - x) > 1e-9 * abs(x):
        return _n(x)
    arriba = "π" if f.numerator == 1 else f"{f.numerator}π"
    return arriba if f.denominator == 1 else f"({arriba}/{f.denominator})"


Expresion = tuple[str, str, str, str, Callable[[Mapping[str, float]], object]]
#: tema → (clave, cómo se llama, unidad, letras que usa, qué sale)
EXPRESIONES: dict[str, tuple[Expresion, ...]] = {
    "alternador": (
        ("flujo_segun_el_tiempo", "Flujo por espira según el tiempo", "", "Fm w", lambda v: f"Φ(t) = {_n(v['Fm'])}·cos({_pi(v['w'])}·t) Wb"),
        ("fem_segun_el_tiempo", "Fuerza electromotriz según el tiempo", "", "E w", lambda v: f"ε(t) = {_n(v['E'])}·sen({_pi(v['w'])}·t) V"),
    ),
    "campo_que_se_apaga": (("fem_segun_el_tiempo", "Fuerza electromotriz según el tiempo", "", "N B0 S tau", lambda v: f"ε(t) = {_n(v['N'] * v['B0'] * v['S'] / v['tau'])}·e^(−t/{_n(v['tau'])}) V"),),
    "sonidos_iguales": (("cuantas_enteras", "Cuántas caben enteras sin pasar de ese nivel", "", "N", lambda v: math.floor(v["N"] * (1 + 1e-9))),
                        ("cuantas_como_minimo", "Cuántas hacen falta para llegar a ese nivel", "", "N", lambda v: math.ceil(v["N"] * (1 - 1e-9)))),
    "luz_en_un_medio": (
        ("reflexion_total_desde_vacio", "Reflexión total al pasar del vacío al medio", "", "n",
         lambda v: "no (el índice del medio es mayor que el del vacío)" if v["n"] >= 1.0 else "posible si el ángulo supera el ángulo límite"),
    ),
}


def expresiones(ident: str, valores: Mapping[str, float]) -> dict[str, tuple[str, object]]:
    """clave → (unidad, lo que sale)."""
    if ident not in EXPRESIONES:
        return {}
    return {clave: (unidad, hace(valores)) for clave, _nombre, unidad, usa, hace in EXPRESIONES[ident] if set(usa.split()) <= valores.keys()}


__all__ = ["EXPRESIONES", "expresiones"]
