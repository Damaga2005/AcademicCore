# SPDX-License-Identifier: MIT
"""CI-1 (M-TH/M-NO): Thevenin y Norton envolviendo el análisis certificado.

`analyze_thevenin`/`analyze_norton` sobre el puerto pedido, verificación
con cargas de prueba (`verify_equivalent_with_loads`) y solución completa
del circuito para tensiones y corrientes. Las dependientes se conservan
(Rth por fuente de prueba cuando toca: lo decide el módulo thevenin).
"""

from __future__ import annotations

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac,
)
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.mna.solver import solve_linear_dc
from academic_core.domain.engineering.thevenin import (
    TheveninPort, analyze_norton, analyze_thevenin,
    verify_equivalent_with_loads,
)


def _exige(res, que: str):
    """El análisis Thevenin/Norton devuelve estado, no lanza: aquí se mira."""
    from academic_core.domain.engineering.thevenin.result import (
        EquivalentStatus,
    )
    if res.status in (EquivalentStatus.SOLVED, EquivalentStatus.VERIFIED):
        return
    detalle = f"{que}: {res.status.value} ({'; '.join(res.diagnostics)})"
    if res.status == EquivalentStatus.INCONSISTENT:
        from academic_core.domain.engineering.mna.errors import (
            InconsistentSystemError,
        )
        raise InconsistentSystemError(detalle)
    if res.status == EquivalentStatus.INVALID_PORT:
        from academic_core.domain.engineering.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida(detalle)
    from academic_core.domain.engineering.mna.errors import (
        UnsupportedElementError,
    )
    raise UnsupportedElementError(detalle)


def _puerto(perfil):
    return TheveninPort(perfil.puerto[0], perfil.puerto[1])


def aplicable(circuito: Circuit, perfil, que: str = "THEVENIN"):
    if perfil.reactivos or perfil.nolineales:
        return False, "no es lineal DC"
    if perfil.puerto is None:
        return False, f"{que} necesita el puerto (dos nudos)"
    return True, (f"bipolo entre {perfil.puerto[0]} y {perfil.puerto[1]}: "
                  f"una carga cualquiera se resuelve con un divisor")


def coste_thevenin(perfil) -> int:
    return 2 * perfil.coste_mna


def ejecuta_thevenin(circuito: Circuit, perfil, traza: Traza) -> tuple:
    """Devuelve (SolucionDC, equivalente dict)."""
    metodo = "THEVENIN"
    puerto = _puerto(perfil)
    res = analyze_thevenin(circuito, puerto)
    _exige(res, "Thevenin")
    # los exactos del motor (los Quantity son presentación redondeada)
    vth = res._v_th_exact
    rth = res._r_th_exact
    traza.anade("FORMULATE", metodo,
                f"circuito abierto entre {puerto.positive_terminal} y "
                f"{puerto.negative_terminal}",
                despues=f"Vth = {fmt_frac(vth, 'V')}",
                motivo="a circuito abierto no sale corriente por el puerto")
    traza.anade("FORMULATE", metodo, "resistencia vista del puerto",
                antes="fuentes independientes anuladas, dependientes "
                      "conservadas",
                despues=(f"Rth = {fmt_frac(rth, 'Ω')} "
                         f"({res.resistance_kind.value})" if rth is not None
                         else "Rth: sin equivalente pasivo"),
                motivo="Thevenin por fuente de prueba o Voc/Icc según el caso")
    if rth is None:
        traza.anade("CHECK_ASSUMPTION", metodo, "cargas de prueba",
                    despues="sin equivalente pasivo: no hay cargas que probar",
                    motivo="red con dependientes sin Rth finita")
    else:
        cargas = verify_equivalent_with_loads(
            circuito, puerto, res._v_th_exact, res._r_th_exact,
            res.resistance_kind)
        malas = [c for c in cargas if not c.passed]
        traza.anade("CHECK_ASSUMPTION", metodo, "cargas de prueba",
                    despues=(f"{len(cargas)} cargas coinciden"
                             if not malas else
                             f"{len(malas)} cargas DIFIEREN"),
                    motivo="el equivalente vale si carga igual que el original")
        if malas:
            from academic_core.domain.engineering.circuits.invariantes import (
                InvarianteRota,
            )
            raise InvarianteRota(
                "Thevenin no pasa sus cargas de prueba: "
                + "; ".join(str(m) for m in malas))
    full = solve_linear_dc(circuito)
    sol = SolucionDC(
        tensiones={v.node: a_fraccion(v.voltage) for v in full.node_voltages},
        corrientes={b.ref.upper(): a_fraccion(b.current)
                    for b in full.branch_currents},
        metodo=metodo)
    return sol, {"Vth": vth, "Rth": rth}


def ejecuta_norton(circuito: Circuit, perfil, traza: Traza) -> tuple:
    """Devuelve (SolucionDC, equivalente dict)."""
    metodo = "NORTON"
    puerto = _puerto(perfil)
    res = analyze_norton(circuito, puerto)
    _exige(res, "Norton")
    # los exactos del motor (los Quantity son presentación redondeada)
    inn = res._i_n_exact
    rn = res._r_n_exact
    traza.anade("FORMULATE", metodo,
                f"cortocircuito entre {puerto.positive_terminal} y "
                f"{puerto.negative_terminal}",
                despues=f"In = {fmt_frac(inn, 'A')}",
                motivo="en corto sale toda la corriente por el puerto")
    traza.anade("FORMULATE", metodo, "resistencia vista del puerto",
                despues=(f"Rn = {fmt_frac(rn, 'Ω')}" if rn is not None
                         else "Rn: sin equivalente pasivo"),
                motivo="la misma del Thevenin")
    full = solve_linear_dc(circuito)
    sol = SolucionDC(
        tensiones={v.node: a_fraccion(v.voltage) for v in full.node_voltages},
        corrientes={b.ref.upper(): a_fraccion(b.current)
                    for b in full.branch_currents},
        metodo=metodo)
    return sol, {"In": inn, "Rn": rn}


__all__ = ["aplicable", "coste_thevenin", "ejecuta_thevenin", "ejecuta_norton"]
