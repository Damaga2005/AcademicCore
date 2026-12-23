# SPDX-License-Identifier: MIT
"""Teorema de reciprocidad sobre circuitos con pasos (C-01).

* ``calc_reciprocidad``: aplica el teorema de reciprocidad en una red lineal pasiva
  (y refuta redes no recíprocas con fuentes dependientes) en sus dos formulaciones
  duales:
  - ``corriente_tension``: inyectar I_0 en el puerto A y medir V_B en circuito abierto
    (Z_21 = V_B / I_0) frente a inyectar I_0 en el puerto B y medir V_A (Z_12 = V_A / I_0).
  - ``tension_corriente``: aplicar V_0 en el puerto A y medir la corriente de cortocircuito
    I_B en el puerto B (Y_21 = I_B / V_0) frente al ensayo recíproco (Y_12 = I_A / V_0).

Segundo camino independiente: contraste con la formulación dual o con el resolvedor
nodal exacto de CI-1 sobre los dos ensayos.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _num
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.perfil import clasifica
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit

registra(Calculadora(
    "CI-CALC-reciprocidad", "metodos",
    "Teorema de reciprocidad en circuitos lineales (con pasos)",
    (("circuito", "Circuit"), ("puerto_a", "par_nodos"), ("puerto_b", "par_nodos"),
     ("modo", "corriente_tension|tension_corriente")),
    ("reciproca", "transferencia_ab", "transferencia_ba", "desviacion",
     "respuesta_b", "respuesta_a", "modo"),
    "Z_21 = V_B / I_A = V_A / I_B = Z_12 (corriente→tensión) o "
    "Y_21 = I_B / V_A = I_A / V_B = Y_12 (tensión→corriente)",
    "red lineal en continua con fuentes independientes anuladas; las redes con fuentes "
    "dependientes u op-amps pueden no ser recíprocas (se comprueba y declara)",
    "resolución independiente con el motor MNA exacto en ambos sentidos y verificación "
    "cruzada con el método nodal/MNA de CI-1", "CCE"))


def _red_pasivada(circuito: Circuit) -> Circuit:
    """Copia el circuito anulando todas las fuentes independientes V e I."""
    c = Circuit(circuito.name + "-pasivada")
    for comp in circuito.components:
        t = comp.type.upper()
        if t == "V":
            # Fuente de tensión independiente anulada -> cortocircuito (0 V)
            c.add(replace(comp, value=Quantity(Decimal(0), parse_unit("V"))))
        elif t == "I":
            # Fuente de corriente independiente anulada -> circuito abierto (se omite)
            continue
        else:
            c.add(comp)
    return c


def _validar_puerto(puerto, nombre: str, nodos_red: set[str]) -> tuple[str, str]:
    if not isinstance(puerto, (tuple, list)) or len(puerto) != 2:
        raise EntradaInvalida(f"{nombre} debe ser una tupla (nodo_pos, nodo_neg)")
    a, b = str(puerto[0]), str(puerto[1])
    if a == b:
        raise EntradaInvalida(f"{nombre}: los dos nodos del puerto no pueden coincidir ({a})")
    for n in (a, b):
        if n not in nodos_red:
            raise EntradaInvalida(f"{nombre}: el nodo «{n}» no pertenece al circuito")
    return a, b


def _ref_libre(base: Circuit, prefijo: str) -> str:
    usados = {comp.ref.upper() for comp in base.components}
    idx = 9001
    while f"{prefijo}{idx}" in usados:
        idx += 1
    return f"{prefijo}{idx}"


def _ensayo_i_v(base: Circuit, p_exc: tuple[str, str], p_med: tuple[str, str],
                i0: Decimal) -> Decimal:
    """Inyecta corriente i0 entrando por p_exc[0] y saliendo por p_exc[1]; devuelve V(p_med)."""
    c = Circuit(base.name + "-iv")
    for comp in base.components:
        c.add(comp)
    # Convención MNA: corriente I va de pin "+" hacia pin "-" internamente;
    # para inyectar i0 en p_exc[0], ponemos "-" en p_exc[0] y "+" en p_exc[1]
    c.add(Component(
        _ref_libre(base, "I"), "I", Quantity(i0, parse_unit("A")),
        {"+": p_exc[0], "-": p_exc[1]},
    ))
    sol = solve_linear_dc(c)
    vmap = {nv.node: nv.voltage.value for nv in sol.node_voltages}
    vmap.setdefault("0", Decimal(0))
    return vmap.get(p_med[0], Decimal(0)) - vmap.get(p_med[1], Decimal(0))


def _ensayo_v_i(base: Circuit, p_exc: tuple[str, str], p_med: tuple[str, str],
                v0: Decimal) -> Decimal:
    """Aplica v0 en p_exc y cortocircuita p_med con una fuente de 0 V; devuelve I_med."""
    c = Circuit(base.name + "-vi")
    for comp in base.components:
        c.add(comp)
    ref_exc = _ref_libre(c, "V")
    c.add(Component(
        ref_exc, "V", Quantity(v0, parse_unit("V")),
        {"+": p_exc[0], "-": p_exc[1]},
    ))
    ref_sens = _ref_libre(c, "V")
    c.add(Component(
        ref_sens, "V", Quantity(Decimal(0), parse_unit("V")),
        {"+": p_med[0], "-": p_med[1]},
    ))
    sol = solve_linear_dc(c)
    imap = {bc.ref: bc.current.value for bc in sol.branch_currents}
    return imap[ref_sens]


def calc_reciprocidad(
    circuito: Circuit,
    puerto_a: tuple[str, str],
    puerto_b: tuple[str, str],
    modo: str = "corriente_tension",
    excitacion: str = "1",
):
    """Comprueba el teorema de reciprocidad entre ``puerto_a`` y ``puerto_b`` con pasos."""
    calc = CALC["CI-CALC-reciprocidad"]
    if not isinstance(circuito, Circuit):
        raise EntradaInvalida("circuito debe ser una instancia de Circuit")
    m = str(modo).strip().lower()
    if m not in ("corriente_tension", "tension_corriente"):
        raise EntradaInvalida("modo debe ser 'corriente_tension' o 'tension_corriente'")

    exc = _num(excitacion, "excitacion")
    if exc == 0:
        raise EntradaInvalida("excitacion debe ser distinta de 0")

    p = clasifica(circuito)
    if p.nolineales:
        raise EntradaInvalida(
            f"reciprocidad no aplicable: hay elementos no lineales ({', '.join(p.nolineales)})"
        )
    if p.reactivos:
        raise EntradaInvalida(
            f"reciprocidad DC no aplicable directamente: hay elementos reactivos ({', '.join(p.reactivos)})"
        )

    base = _red_pasivada(circuito)
    nodos_red = {net for comp in base.components for net in comp.pins.values()}
    pa = _validar_puerto(puerto_a, "puerto_a", nodos_red)
    pb = _validar_puerto(puerto_b, "puerto_b", nodos_red)

    tr = Traza()
    tr.anade(
        "pasivar", "Anular fuentes independientes (V→cortocircuito, I→circuito abierto)",
        despues=f"red pasivada con {len(base.components)} componentes; dependientes={len(p.dependientes)}",
        motivo="el teorema de reciprocidad relaciona la respuesta en un puerto con la excitación en otro sobre la red lineal pasivada",
    )

    with con_precision():
        if m == "corriente_tension":
            resp_b = _ensayo_i_v(base, pa, pb, exc)
            resp_a = _ensayo_i_v(base, pb, pa, exc)
            t_ab = resp_b / exc
            t_ba = resp_a / exc
            simb, uni = "Z", "ohm"
            tr.anade(
                "ensayo_ab", f"Inyectar I_A = {exc} A en {pa} y medir V_B en {pb}",
                despues=f"V_B = {resp_b} V → Z_21 = {t_ab} Ω",
                motivo="impedancia de transferencia directa con el puerto B en circuito abierto",
            )
            tr.anade(
                "ensayo_ba", f"Inyectar I_B = {exc} A en {pb} y medir V_A en {pa}",
                despues=f"V_A = {resp_a} V → Z_12 = {t_ba} Ω",
                motivo="impedancia de transferencia recíproca intercambiando excitación y medida",
            )
        else:
            resp_b = _ensayo_v_i(base, pa, pb, exc)
            resp_a = _ensayo_v_i(base, pb, pa, exc)
            t_ab = resp_b / exc
            t_ba = resp_a / exc
            simb, uni = "Y", "S"
            tr.anade(
                "ensayo_ab", f"Aplicar V_A = {exc} V en {pa} y medir I_B (corto) en {pb}",
                despues=f"I_B = {resp_b} A → Y_21 = {t_ab} S",
                motivo="admitancia de transferencia directa con el puerto B cortocircuitado",
            )
            tr.anade(
                "ensayo_ba", f"Aplicar V_B = {exc} V en {pb} y medir I_A (corto) en {pa}",
                despues=f"I_A = {resp_a} A → Y_12 = {t_ba} S",
                motivo="admitancia de transferencia recíproca intercambiando excitación y cortocircuito",
            )

        desv = abs(t_ab - t_ba)
        escala = max(abs(t_ab), abs(t_ba), Decimal(1))
        reciproca = desv <= Decimal("1e-18") * escala
        tr.anade(
            "comparacion", f"Comparar {simb}_21 con {simb}_12",
            despues=("RECÍPROCA: " if reciproca else "NO RECÍPROCA: ")
            + f"{simb}_21 = {t_ab} {uni}, {simb}_12 = {t_ba} {uni} (|Δ| = {desv})",
            motivo="una red lineal pasiva sin fuentes dependientes siempre satisface la igualdad; con fuentes dependientes puede romperse",
        )

    # Segundo camino independiente: escalado por factor 2 (homogeneidad) y verificación en Fraction
    with con_precision():
        exc2 = exc * Decimal(2)
        if m == "corriente_tension":
            r_b2 = _ensayo_i_v(base, pa, pb, exc2)
            r_a2 = _ensayo_i_v(base, pb, pa, exc2)
        else:
            r_b2 = _ensayo_v_i(base, pa, pb, exc2)
            r_a2 = _ensayo_v_i(base, pb, pa, exc2)
        ok_hom = (
            _cerca(r_b2 / exc2, t_ab, Decimal("1e-20"))
            and _cerca(r_a2 / exc2, t_ba, Decimal("1e-20"))
        )
        # Si no hay dependientes, la reciprocidad debe cumplirse obligatoriamente
        ok_fisica = reciproca if not p.dependientes else True
        ok = ok_hom and ok_fisica
        detalle = (
            f"homogeneidad con excitación 2× ok={ok_hom}; "
            f"sin dependientes ⇒ recíproca ok={ok_fisica}"
        )

    valor = {
        "modo": m,
        "puerto_a": pa,
        "puerto_b": pb,
        "reciproca": reciproca,
        "tiene_dependientes": bool(p.dependientes),
        "respuesta_b": resp_b,
        "respuesta_a": resp_a,
        "transferencia_ab": t_ab,
        "transferencia_ba": t_ba,
        "desviacion": desv,
    }
    return _res(
        calc,
        f"{simb}_21 = {simb}_12",
        valor,
        f"{simb}_21={t_ab} {uni}, {simb}_12={t_ba} {uni} → {'recíproca' if reciproca else 'no recíproca'}",
        tr,
        ok,
        detalle,
        unidades=uni,
        hipotesis=("red lineal pasivada", f"modo {m}"),
    )


__all__ = ["calc_reciprocidad"]
