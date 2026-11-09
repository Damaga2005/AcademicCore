# SPDX-License-Identifier: MIT
"""Las claves que una fuente V o I puede llevar en ``parameters`` (2026-11-09).

Antes una clave mal escrita (p. ej. ``ac_magnitude`` por ``ac_mag``) se ignoraba
sin aviso y la fuente se resolvía sin ella: con no lineales, una pequeña señal
de 0 V. Ahora los motores (DC, no lineal, transitorio, alterna, pequeña señal y
Laplace del circuito) rehúsan una clave que no conocen y sugieren la parecida.

La lista es la del esquema cerrado del Lab (``lab/serialize._VI_KEYS``), más las
de frecuencia que lee ``ac/problem`` y las que ponen el lector SPICE y el propio
motor al partir una onda en trozos.
"""

from __future__ import annotations

import difflib

from academic_core.domain.circuits.mna.errors import InvalidCircuitError

#: el esquema del Lab
CLAVES_LAB = frozenset({"wave", "ac_mag", "ac", "ac_phase", "phase", "phase_unit"})
#: frecuencia de la fuente (``ac/problem._FREQ_METADATA_KEYS``)
CLAVES_FRECUENCIA = frozenset({"frequency", "freq", "f", "omega", "w"})
#: internas: el lector SPICE (texto que no se simula) y los trozos de una onda
CLAVES_INTERNAS = frozenset({"spice_extra", "spice_model_name", "rampa", "exps"})
CLAVES_FUENTE = CLAVES_LAB | CLAVES_FRECUENCIA | CLAVES_INTERNAS


def comprueba_claves_fuente(comp) -> None:
    """Rehúsa (``InvalidCircuitError``) una clave desconocida de una fuente V/I."""
    if comp.type.upper() not in ("V", "I"):
        return
    raras = sorted(set(comp.parameters or {}) - CLAVES_FUENTE)
    if not raras:
        return
    partes = []
    for k in raras:
        cerca = difflib.get_close_matches(str(k), sorted(CLAVES_FUENTE), n=1, cutoff=0.6)
        partes.append(f"{k!r}" + (f" (¿{cerca[0]!r}?)" if cerca else ""))
    raise InvalidCircuitError(
        f"{comp.ref}: clave(s) desconocida(s) en la fuente: {', '.join(partes)}; "
        f"se admiten {', '.join(sorted(CLAVES_LAB | CLAVES_FRECUENCIA))}")


__all__ = ["CLAVES_FUENTE", "comprueba_claves_fuente"]
