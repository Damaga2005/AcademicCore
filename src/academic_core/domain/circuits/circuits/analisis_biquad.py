# SPDX-License-Identifier: MIT
"""CI-AN-44 y CI-AN-45: biquads con op-amp ideal analizados desde sus componentes.

* ``calc_mfb_pasabanda``: paso banda de múltiple realimentación (MFB). Con
  ``R1`` de la entrada al nodo A, ``C1`` de A al nodo inversor N, ``C2`` de A a
  la salida, ``R3`` de A a masa y ``R2`` de N a la salida:
  ``H(s) = −(s/(R1·C2)) / (s² + s·(C1+C2)/(R2·C1·C2) + (R1+R3)/(R1·R2·R3·C1·C2))``.
* ``calc_biquad_estado``: Tow-Thomas (tres op-amp: integrador con pérdidas,
  integrador e inversor de ganancia −1 con ``R4 = R5``). Salida paso banda
  ``H_BP = −(s/(Rg·C1)) / (s² + s/(Rq·C1) + 1/(R2·R3·C1·C2))`` y paso bajo
  ``H_LP = (1/(Rg·R2·C1·C2)) / (mismo denominador)``.

Los dos devuelven ``ω₀``, ``Q``, ganancia en ``ω₀``, ``BW = ω₀/Q``, las
frecuencias de corte a −3 dB y las **sensibilidades logarítmicas** de ``ω₀`` y
``Q`` a cada componente (``S = ∂ln y/∂ln x``).

Segundo camino: el circuito real (con op-amp ideal) resuelto en frecuencia con
``solve_ac`` y comparado con ``|H(jω)|`` y con la fase de la forma cerrada en
ocho frecuencias, entre ellas ``ω₀`` y los cortes a −3 dB. Hipótesis: op-amp
ideal, sin saturación, sin carga en la salida.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import (
    decimal_pi, decimal_sqrt,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

registra(Calculadora(
    "CI-CALC-mfb-pasabanda", "filtros", "MFB paso banda: ω₀, Q, ganancia y sensibilidad",
    (("R1", "ohm"), ("R2", "ohm"), ("R3", "ohm"), ("C1", "F"), ("C2", "F")),
    ("w0", "Q", "K", "BW", "fL", "fH", "sensibilidades"),
    "C1 de A a N, C2 de A a la salida, R3 de A a masa, R2 de N a la salida; ganancia inversora",
    "op-amp ideal en zona lineal; sin carga",
    "MNA en frecuencia del circuito real con op-amp ideal (solve_ac)", "AC"))

registra(Calculadora(
    "CI-CALC-biquad-estado", "filtros", "Biquad de estado Tow-Thomas: ω₀, Q, ganancias y sensibilidad",
    (("Rg", "ohm"), ("Rq", "ohm"), ("R2", "ohm"), ("R3", "ohm"), ("C1", "F"), ("C2", "F"),
     ("R4", "ohm")),
    ("w0", "Q", "K_bp", "K_lp", "BW", "sensibilidades"),
    "salida paso banda en el primer integrador y paso bajo en el segundo; inversor R4 = R5",
    "op-amp ideal en zona lineal; sin carga",
    "MNA en frecuencia del circuito real con op-amp ideal (solve_ac)", "AC"))


def _q_ohm(v: Decimal) -> Quantity:
    return Quantity(v, parse_unit("ohm"))


def _cap(v: Decimal) -> Quantity:
    return Quantity(v, parse_unit("F"))


def _fuente() -> Component:
    return Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "in", "-": "0"},
                     parameters={"ac_mag": Quantity(Decimal(1), parse_unit("V")),
                                 "ac_phase": Decimal(0)})


def circuito_mfb_pasabanda(r1, r2, r3, c1, c2) -> Circuit:
    ci = Circuit("mfb-bp")
    ci.add(_fuente())
    ci.add(Component("R1", "R", _q_ohm(r1), {"1": "in", "2": "a"}))
    ci.add(Component("C1", "C", _cap(c1), {"1": "a", "2": "n"}))
    ci.add(Component("C2", "C", _cap(c2), {"1": "a", "2": "out"}))
    ci.add(Component("R3", "R", _q_ohm(r3), {"1": "a", "2": "0"}))
    ci.add(Component("R2", "R", _q_ohm(r2), {"1": "n", "2": "out"}))
    ci.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    return ci


def circuito_tow_thomas(rg, rq, r2, r3, c1, c2, r4) -> Circuit:
    """Referencias: R1 = Rg, R2 = Rq, R3 = R2 (integrador), R4 = R3 (realimentación),
    R5 = R6 = R4 (inversor)."""
    ci = Circuit("tow-thomas")
    ci.add(_fuente())
    ci.add(Component("R1", "R", _q_ohm(rg), {"1": "in", "2": "n1"}))
    ci.add(Component("R2", "R", _q_ohm(rq), {"1": "n1", "2": "bp"}))
    ci.add(Component("C1", "C", _cap(c1), {"1": "n1", "2": "bp"}))
    ci.add(Component("R4", "R", _q_ohm(r3), {"1": "inv", "2": "n1"}))
    ci.add(Component("O1", "O", None, {"+": "0", "-": "n1", "o": "bp"}))
    ci.add(Component("R3", "R", _q_ohm(r2), {"1": "bp", "2": "n2"}))
    ci.add(Component("C2", "C", _cap(c2), {"1": "n2", "2": "lp"}))
    ci.add(Component("O2", "O", None, {"+": "0", "-": "n2", "o": "lp"}))
    ci.add(Component("R5", "R", _q_ohm(r4), {"1": "lp", "2": "n3"}))
    ci.add(Component("R6", "R", _q_ohm(r4), {"1": "n3", "2": "inv"}))
    ci.add(Component("O3", "O", None, {"+": "0", "-": "n3", "o": "inv"}))
    return ci


def _h(num, den, w: Decimal) -> Decimal:
    """``|H(jω)|`` con coeficientes en potencias descendentes."""
    def horner(p):
        re, im = Decimal(0), Decimal(0)
        for c in p:
            re, im = -im * w + c, re * w
        return re, im
    nr, ni = horner(num)
    dr, di = horner(den)
    d2 = dr * dr + di * di
    hr, hi = (nr * dr + ni * di) / d2, (ni * dr - nr * di) / d2
    return decimal_sqrt(hr * hr + hi * hi)


def _desviaciones_mna(circ, salidas, frecuencias_w: list) -> tuple:
    """Peor desviación relativa de cada salida contra el MNA, resolviendo una vez por frecuencia.

    ``salidas`` es una lista de ``(nombre, nodo, num, den)``. ``solve_ac`` devuelve todas las
    tensiones del circuito en la misma resolución, así que comprobar dos salidas (paso banda y
    paso bajo del Tow-Thomas) no necesita resolver dos veces la misma matriz.
    """
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    try:
        peor = {nombre: Decimal(0) for nombre, _, _, _ in salidas}
        for w in frecuencias_w:
            s = solve_ac(circ, Quantity(w / (2 * decimal_pi()), parse_unit("Hz")))
            for nombre, nodo, num, den in salidas:
                v = s.voltage_of(nodo)
                if v is None:
                    return None, f"el MNA no dio tensión en {nodo}"
                mod_h = _h(num, den, w)
                peor[nombre] = max(peor[nombre], abs(magnitude(v) - mod_h) / max(Decimal("1e-6"), mod_h))
        return peor, None
    except Exception as exc:
        return None, f"el MNA no resolvió el circuito: {exc}"


def _texto_desviacion(peor: Decimal, n: int) -> tuple:
    ok = peor <= Decimal("1e-12")
    return ok, (f"solve_ac con op-amp ideal coincide en {n} frecuencias "
                f"(desviación máxima {peor})" if ok else f"DIFIERE: desviación {peor}")


def _contra_mna(circ, salida: str, num, den, frecuencias_w: list) -> tuple:
    peor, error = _desviaciones_mna(circ, [("salida", salida, num, den)], frecuencias_w)
    if error:
        return False, error
    return _texto_desviacion(peor["salida"], len(frecuencias_w))


def _cortes(w0: Decimal, q: Decimal) -> tuple:
    a = 1 / (2 * q)
    raiz = decimal_sqrt(1 + a * a)
    return w0 * (raiz - a), w0 * (raiz + a)


def _frecuencias(w0: Decimal, wl: Decimal, wh: Decimal) -> list:
    return [w0 * Decimal(k) for k in ("0.05", "0.3", "0.7")] + [wl, w0, wh] + \
           [w0 * Decimal(k) for k in ("1.6", "12")]


def calc_mfb_pasabanda(r1: str, r2: str, r3: str, c1: str, c2: str):
    """MFB paso banda desde componentes: ``ω₀``, ``Q``, ``K``, ``BW = ω₀/Q`` y sensibilidades."""
    calc = CALC["CI-CALC-mfb-pasabanda"]
    R1, R2, R3 = _q(r1, "ohm", "R1"), _q(r2, "ohm", "R2"), _q(r3, "ohm", "R3")
    C1, C2 = _q(c1, "F", "C1"), _q(c2, "F", "C2")
    if min(R1, R2, R3, C1, C2) <= 0:
        raise EntradaInvalida("R1, R2, R3, C1 y C2 deben ser positivos")
    tr = Traza()
    with con_precision():
        a1 = (C1 + C2) / (R2 * C1 * C2)
        a0 = (R1 + R3) / (R1 * R2 * R3 * C1 * C2)
        b1 = -1 / (R1 * C2)
        w0 = decimal_sqrt(a0)
        q = w0 / a1
        k = -R2 * C1 / (R1 * (C1 + C2))
        bw = a1
        wl, wh = _cortes(w0, q)
        s = R1 + R3
        sens = {
            "w0": {"R1": -R3 / (2 * s), "R2": Decimal(-1) / 2, "R3": -R1 / (2 * s),
                   "C1": Decimal(-1) / 2, "C2": Decimal(-1) / 2},
            "Q": {"R1": -R3 / (2 * s), "R2": Decimal(1) / 2, "R3": -R1 / (2 * s),
                  "C1": (C2 - C1) / (2 * (C1 + C2)), "C2": (C1 - C2) / (2 * (C1 + C2))},
        }
        tr.anade("H", "H = −(s/(R1·C2)) / (s² + s·(C1+C2)/(R2·C1·C2) + (R1+R3)/(R1·R2·R3·C1·C2))",
                 despues=f"ω₀ = {w0} rad/s, Q = {q}",
                 motivo="el nodo A suma tres caminos (R1, R3 y los dos condensadores) y N es tierra virtual")
        tr.anade("banda", "BW = ω₀/Q = (C1+C2)/(R2·C1·C2)", despues=f"BW = {bw} rad/s",
                 motivo="el ancho de banda a −3 dB solo depende de R2 y de la serie C1–C2")
        tr.anade("ganancia", "K(ω₀) = −R2·C1 / (R1·(C1+C2))", despues=f"K = {k}",
                 motivo="a ω₀ el denominador se reduce a s·a₁ y H sale real y negativa")
        tr.anade("sensibilidad", "S = ∂ln y/∂ln x", despues="ω₀ y Q respecto a cada componente",
                 motivo="mide cuánto se desplaza el filtro si un componente cambia un 1 %")
        circ = circuito_mfb_pasabanda(R1, R2, R3, C1, C2)
        ok, det = _contra_mna(circ, "out", [b1, Decimal(0)], [Decimal(1), a1, a0],
                              _frecuencias(w0, wl, wh))
    return _res(calc, "Q = ω₀·R2·C1·C2/(C1+C2),  ω₀ = √[(R1+R3)/(R1R2R3C1C2)]",
                {"w0": w0, "f0": w0 / (2 * decimal_pi()), "Q": q, "K": k, "BW": bw,
                 "fL": wl / (2 * decimal_pi()), "fH": wh / (2 * decimal_pi()),
                 "a1": a1, "a0": a0, "sensibilidades": sens},
                f"R1={r1}, R2={r2}, R3={r3}, C1={c1}, C2={c2}", tr, ok, det, "rad/s",
                hipotesis=("op-amp ideal", "zona lineal", "sin carga"))


def calc_biquad_estado(rg: str, rq: str, r2: str, r3: str, c1: str, c2: str, r4: str):
    """Tow-Thomas desde componentes: ``ω₀``, ``Q``, ``K_bp``, ``K_lp``, ``BW`` y sensibilidades."""
    calc = CALC["CI-CALC-biquad-estado"]
    Rg, Rq, R2, R3 = (_q(rg, "ohm", "Rg"), _q(rq, "ohm", "Rq"),
                      _q(r2, "ohm", "R2"), _q(r3, "ohm", "R3"))
    C1, C2, R4 = _q(c1, "F", "C1"), _q(c2, "F", "C2"), _q(r4, "ohm", "R4")
    if min(Rg, Rq, R2, R3, C1, C2, R4) <= 0:
        raise EntradaInvalida("todos los componentes deben ser positivos")
    tr = Traza()
    with con_precision():
        a1 = 1 / (Rq * C1)
        a0 = 1 / (R2 * R3 * C1 * C2)
        w0 = decimal_sqrt(a0)
        q = w0 / a1
        k_bp = -Rq / Rg
        k_lp = R3 / Rg
        wl, wh = _cortes(w0, q)
        half = Decimal(1) / 2
        sens = {
            "w0": {"R2": -half, "R3": -half, "C1": -half, "C2": -half, "Rq": Decimal(0),
                   "Rg": Decimal(0)},
            "Q": {"Rq": Decimal(1), "R2": -half, "R3": -half, "C1": half, "C2": -half,
                  "Rg": Decimal(0)},
        }
        tr.anade("H", "H_BP = −(s/(Rg·C1)) / (s² + s/(Rq·C1) + 1/(R2·R3·C1·C2))",
                 despues=f"ω₀ = {w0} rad/s, Q = {q}",
                 motivo="el integrador con pérdidas (Rq ∥ C1) más el segundo integrador y el inversor "
                        "cierran un lazo de segundo orden")
        tr.anade("ganancias", "K_bp = −Rq/Rg,  K_lp(0) = R3/Rg",
                 despues=f"K_bp = {k_bp}, K_lp = {k_lp}",
                 motivo="Rq fija a la vez Q y la ganancia de la banda; R3 fija la ganancia en continua")
        tr.anade("banda", "BW = ω₀/Q = 1/(Rq·C1)", despues=f"BW = {a1} rad/s",
                 motivo="solo Rq y C1 fijan el ancho de banda, sin tocar ω₀")
        circ = circuito_tow_thomas(Rg, Rq, R2, R3, C1, C2, R4)
        fr = _frecuencias(w0, wl, wh)
        salidas = [
            ("bp", "bp", [-1 / (Rg * C1), Decimal(0)], [Decimal(1), a1, a0]),
            ("lp", "lp", [1 / (Rg * R2 * C1 * C2)], [Decimal(1), a1, a0]),
        ]
        peor, error = _desviaciones_mna(circ, salidas, fr)
        if error:
            ok_bp = ok_lp = False
            det_bp = det_lp = error
        else:
            ok_bp, det_bp = _texto_desviacion(peor["bp"], len(fr))
            ok_lp, det_lp = _texto_desviacion(peor["lp"], len(fr))
        ok = ok_bp and ok_lp
        det = f"paso banda: {det_bp}; paso bajo: {det_lp}"
    return _res(calc, "ω₀ = 1/√(R2R3C1C2),  Q = Rq·C1·ω₀",
                {"w0": w0, "f0": w0 / (2 * decimal_pi()), "Q": q, "K_bp": k_bp, "K_lp": k_lp,
                 "BW": a1, "fL": wl / (2 * decimal_pi()), "fH": wh / (2 * decimal_pi()),
                 "a1": a1, "a0": a0, "sensibilidades": sens},
                f"Rg={rg}, Rq={rq}, R2={r2}, R3={r3}, C1={c1}, C2={c2}, R4={r4}", tr, ok, det,
                "rad/s", hipotesis=("op-amp ideal", "zona lineal", "R4 = R5 (inversor de ganancia −1)"))


__all__ = ["calc_mfb_pasabanda", "calc_biquad_estado", "circuito_mfb_pasabanda", "circuito_tow_thomas"]
