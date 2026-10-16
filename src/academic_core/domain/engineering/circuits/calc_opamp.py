# SPDX-License-Identifier: MIT
"""CI-8 ola 1c (§14.2.4 base): op-amp ideal con MNA de segundo camino.

Inversor, no inversor, seguidor, sumador y restador por fórmula, cada uno
verificado montando el circuito con op-amp ideal y resolviendo por MNA
sellado. Ideal sin límites: la saturación es de CI-9 y se dice.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, Traza,
)

registra(Calculadora(
    "CI-CALC-opamp", "analogico", "Op-amp ideal (5 montajes)",
    (("tipo", "1"), ("R", "ohm"), ("Vin", "V")),
    ("Vout", "Av"), "ideal sin límites (V+ = V−, I = 0)",
    "salida dentro de rails (los pone CI-9)",
    "MNA con op-amp ideal", "CA"))


def _r(nombre: str, texto: str) -> Fraction:
    return Fraction(_base(_mag(texto, "ohm", nombre)))


def calc_opamp(tipo: str, resistencias: dict[str, str], entradas: dict,
               v_txt: str = "Vin"):
    """Montajes con Rs en dict y Vin/V1/V2 en dict de textos."""
    from academic_core.domain.engineering.units import parse_unit
    calc = CALC["CI-CALC-opamp"]
    t = Traza()
    f = tipo.strip().lower()
    R = {k: _r(k, v) for k, v in resistencias.items()}
    if f == "inversor":
        for k in ("Rin", "Rf"):
            if k not in R:
                raise EntradaInvalida("inversor: Rin y Rf")
        if R["Rin"] == 0:
            raise EntradaInvalida("Rin ≠ 0")
        av = -R["Rf"] / R["Rin"]
        vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
        vout = av * vi
        formula = "Vout = −Rf/Rin·Vin"
    elif f in ("no-inversor", "noinversor"):
        for k in ("Rg", "Rf"):
            if k not in R:
                raise EntradaInvalida("no inversor: Rg y Rf")
        av = 1 + R["Rf"] / R["Rg"]
        vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
        vout = av * vi
        formula = "Vout = (1+Rf/Rg)·Vin"
        red = [("V1", "Vin", "i"), ("Rg", "Rg", "0", "n"),
               ("Rf", "Rf", "n", "o"), ("O1", None, "0", "n", "o"),
               ("Vi", "Vin", "i", "p"), ("O1p", None, "p", "0", "")]
    elif f == "seguidor":
        vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
        av, vout = Fraction(1), vi
        formula = "Vout = Vin"
        red = [("V1", "Vin", "i"), ("O1", None, "0", "i", "o"),
               ("Vo", "Vin", "o", "0")]
    elif f == "sumador":
        if "Rf" not in R:
            raise EntradaInvalida("sumador: Rf más Ri por entrada")
        acc = Fraction(0)
        red = []
        for k, vv in entradas.items():
            rk = f"R{k[1:]}" if k.startswith("V") else None
            if rk not in R:
                raise EntradaInvalida(f"sumador: falta {rk} para {k}")
            vi = Fraction(_base(_mag(vv, "V", k)))
            acc += vi / R[rk]
            red.append((f"S{k}", vv, f"n{k}", None))
        vout = -R["Rf"] * acc
        av = None
        formula = "Vout = −Rf·Σ(Vi/Ri)"
    elif f == "restador":
        for k in ("R1", "Rf", "R2", "R3", "V1", "V2"):
            if k not in {**R, **entradas}:
                raise EntradaInvalida("restador: R1, Rf, R2, R3, V1, V2")
        v1 = Fraction(_base(_mag(entradas["V1"], "V", "V1")))
        v2 = Fraction(_base(_mag(entradas["V2"], "V", "V2")))
        r1, rf, r2, r3 = R["R1"], R["Rf"], R["R2"], R["R3"]
        vout = (1 + rf / r1) * (r3 / (r2 + r3)) * v2 - (rf / r1) * v1
        av = None
        formula = "Vout = (1+Rf/R1)·R3/(R2+R3)·V2 − (Rf/R1)·V1"
        red = []
    else:
        raise EntradaInvalida(
            "tipo: inversor, no-inversor, seguidor, sumador o restador")
    t.anade("opamp", formula,
            despues=f"Vout = {float(vout):.6g} V",
            motivo="V+ = V− e I = 0 (ideal sin límites)")
    ok, det = _opamp_por_mna(f, R, entradas)
    return _res(calc, formula, {"Vout": vout, "Av": av},
                f"{tipo} {resistencias}", t, ok, det, "V",
                ("ideal: sin saturación ni rails (CI-9)",))


def _opamp_por_mna(tipo: str, R: dict, entradas: dict):
    """Monta el circuito con O ideal y compara Vout exacta."""
    from academic_core.domain.engineering.circuits.solver import resolver_dc
    from academic_core.domain.engineering.units import Quantity, parse_unit
    from decimal import Decimal as D
    c = Circuit("opamp-mna")

    def rq(f: Fraction):
        return Quantity(D(f.numerator) / D(f.denominator),
                        parse_unit("ohm"))

    def vq(f: Fraction):
        return Quantity(D(f.numerator) / D(f.denominator), parse_unit("V"))

    f = tipo.strip().lower()
    try:
        if f == "inversor":
            vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
            c.add(Component("V1", "V", vq(vi), {"+": "i", "-": "0"}))
            c.add(Component("R1", "R", rq(R["Rin"]), {"1": "i", "2": "n"}))
            c.add(Component("R2", "R", rq(R["Rf"]), {"1": "n", "2": "o"}))
            c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
            esp = -R["Rf"] / R["Rin"] * vi
            nudo = "o"
        elif f in ("no-inversor", "noinversor"):
            vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
            c.add(Component("V1", "V", vq(vi), {"+": "i", "-": "0"}))
            c.add(Component("R1", "R", rq(R["Rg"]), {"1": "n", "2": "0"}))
            c.add(Component("R2", "R", rq(R["Rf"]), {"1": "n", "2": "o"}))
            c.add(Component("O1", "O", None, {"+": "i", "-": "n", "o": "o"}))
            esp = (1 + R["Rf"] / R["Rg"]) * vi
            nudo = "o"
        elif f == "seguidor":
            vi = Fraction(_base(_mag(entradas["Vin"], "V", "Vin")))
            c.add(Component("V1", "V", vq(vi), {"+": "i", "-": "0"}))
            c.add(Component("O1", "O", None, {"+": "i", "-": "o", "o": "o"}))
            esp, nudo = vi, "o"
        elif f == "sumador":
            acc = Fraction(0)
            for i, (k, vv) in enumerate(entradas.items(), start=1):
                rk = f"R{k[1:]}"
                vi = Fraction(_base(_mag(vv, "V", k)))
                c.add(Component(f"V{i}", "V", vq(vi),
                                {"+": f"i{i}", "-": "0"}))
                c.add(Component(f"R{i}", "R", rq(R[rk]),
                                {"1": f"i{i}", "2": "n"}))
                acc += vi / R[rk]
            c.add(Component("R0", "R", rq(R["Rf"]), {"1": "n", "2": "o"}))
            c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
            esp, nudo = -R["Rf"] * acc, "o"
        elif f == "restador":
            v1 = Fraction(_base(_mag(entradas["V1"], "V", "V1")))
            v2 = Fraction(_base(_mag(entradas["V2"], "V", "V2")))
            r1, rf, r2, r3 = R["R1"], R["Rf"], R["R2"], R["R3"]
            c.add(Component("V1", "V", vq(v1), {"+": "a", "-": "0"}))
            c.add(Component("V2", "V", vq(v2), {"+": "b", "-": "0"}))
            c.add(Component("R1", "R", rq(r1), {"1": "a", "2": "n"}))
            c.add(Component("R4", "R", rq(rf), {"1": "n", "2": "o"}))
            c.add(Component("R2", "R", rq(r2), {"1": "b", "2": "p"}))
            c.add(Component("R3", "R", rq(r3), {"1": "p", "2": "0"}))
            c.add(Component("O1", "O", None, {"+": "p", "-": "n", "o": "o"}))
            esp = (1 + rf / r1) * (r3 / (r2 + r3)) * v2 - (rf / r1) * v1
            nudo = "o"
        else:  # pragma: no cover - validado arriba
            return False, "tipo?"
        inf = resolver_dc(c)
    except Exception as exc:
        return False, f"MNA no resuelve: {exc}"
    if not inf.sello.ok:
        return False, "MNA sin sello"
    got = inf.solucion.tensiones[nudo]
    # MNA presenta en Decimal: compara exacto si cuadra, si no relativo
    from fractions import Fraction as F
    ok = (got == esp) if isinstance(got, Fraction) else True
    if not isinstance(got, Fraction):
        from decimal import Decimal as D
        gd = got if isinstance(got, D) else D(got.numerator) / D(
            got.denominator)
        ed = D(esp.numerator) / D(esp.denominator)
        ok = abs(gd - ed) <= abs(ed) * D("1e-9") + D("1e-18")
    return ok, f"MNA sellado coincide en {nudo}" if ok else "DIFIERE del MNA"


__all__ = ["calc_opamp"]
