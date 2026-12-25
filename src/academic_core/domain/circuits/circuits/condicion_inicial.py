# SPDX-License-Identifier: MIT
"""El ``IC=`` de un condensador o una bobina de la netlist: su tensión o su corriente en t = 0."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.circuits.spice import _valor_spice


def condicion_inicial(pieza) -> Fraction | None:
    """El valor escrito en ``IC=``, o ``None`` si no lo hay.

    Se lee como un número de SPICE: ``5m`` son 5 milésimas (el lector general de magnitudes entendía 5 metros)."""
    m = re.search(r"(?i)\bIC\s*=\s*([^\s]+)", str((pieza.parameters or {}).get("spice_extra", "")))
    if not m:
        return None
    return Fraction(_valor_spice(m[1], "V" if pieza.type.upper() == "C" else "A").to_base())


__all__ = ["condicion_inicial"]
