# SPDX-License-Identifier: MIT
"""Un precio al que se aplican uno o varios tantos por ciento: lo que cuesta después, o lo que costaba antes. En euros con decimales, no en fracciones."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.crecimiento_por_factor import _n, _q
from academic_core.domain.circuits.mathlab.trace import Trace


def calcula(precio: object, porcentajes: object, antes: bool, trace: Trace, que: str = "precio") -> dict[str, str]:
    """``calcula(50, [10, -10], False, t)`` → precio final 49,5; con ``antes``, el precio es ya el de después."""
    p = _q(precio, "el precio")
    if not isinstance(porcentajes, list | tuple) or not 1 <= len(porcentajes) <= 10:
        raise C.error("BAD_INPUT", "hacen falta de uno a diez tantos por ciento")
    ps = [_q(x, "el tanto por ciento") for x in porcentajes]
    if p <= 0:
        raise C.error("BAD_INPUT", "el precio tiene que ser mayor que 0")
    if any(x <= -100 for x in ps):
        raise C.error("DOMAIN", "no se puede rebajar el 100 % o más")
    trace.metodo("precio.factor", "Cada tanto por ciento es multiplicar por un número", why="subir un 20 % es quedarse con el 120 %, multiplicar por 1,2; bajar un 20 %, con el 80 %, por 0,8")
    ahora, junto = p, Fraction(1)
    for x in (reversed(ps) if antes else ps):
        f, previo = 1 + x / 100, ahora
        ahora = ahora / f if antes else ahora * f
        junto *= f
        signo = "+" if x >= 0 else "-"
        trace.regla("precio.paso", f"{'Se deshace' if antes else 'Se aplica'} el {signo}{_n(abs(x))} %: {_n(previo)}{' / ' if antes else '·'}{_n(f)} = {_n(ahora)}".replace("= ≈", "≈"), why="se divide, porque lo de antes por ese número da lo de ahora" if antes else "se aplica sobre el precio que ya hay")
    if (ahora * junto if antes else ahora / junto) != p:
        raise C.error("INTERNAL", "al deshacer la cuenta no sale el precio")
    trace.verificacion("precio.vuelta", f"al deshacer la cuenta sale {'el precio' if que == 'precio' else 'la cantidad'} de partida")
    fuera = {("El precio" if que == "precio" else "La cantidad") + (" de antes" if antes else " final"): _n(ahora), "Diferencia": _n(abs(ahora - p))}
    if len(ps) > 1:
        fuera["En total cambia"] = f"{_n((junto - 1) * 100)} %"
    return fuera


__all__ = ["calcula"]
