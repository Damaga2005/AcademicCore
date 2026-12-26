# SPDX-License-Identifier: MIT
"""CI-8 ola 2b (§14.2.2 resto): neper, prefijos, coherencia dimensional,
cifras significativas y tolerancias (peor caso + RSS con GUM de segundo
camino).
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)

_PREFIJOS = {-15: "f", -12: "p", -9: "n", -6: "u", -3: "m", 0: "",
             3: "k", 6: "M", 9: "G", 12: "T"}

registra(Calculadora(
    "CI-CALC-neper", "unidades", "Neper ↔ dB",
    (("valor", "1"), ("direccion", "1")), ("resultado",),
    "1 Np = 20·log10(e) dB ≈ 8.686 dB", "magnitudes de campo o potencia",
    "ida y vuelta", "AC"))


def calc_neper(valor: str, direccion: str = "a_db"):
    """Np↔dB con la constante exacta 20·log10(e)."""
    from academic_core.domain.circuits.math.logarithm import (
        decimal_log10,
    )
    from academic_core.domain.circuits.math.trig import make_context
    calc = CALC["CI-CALC-neper"]
    t = Traza()
    did = direccion.strip().lower()
    if did not in ("a_db", "adb", "a_np", "anp"):
        raise EntradaInvalida("dirección: a_db o a_np")
    x = _qdec(Fraction(_base(_mag(valor, "1", "valor"))))
    if x < 0:
        raise EntradaInvalida("valor ≥ 0")
    with con_precision():
        ctx = make_context()
        # 1 Np = 20·log10(e) dB: e sale del propio contexto (e^1)
        k = Decimal(20) * decimal_log10(ctx.exp(Decimal(1)), ctx)
        if did in ("a_db", "adb"):
            out, uni, formula = k * x, "dB", "dB = 8.686·Np"
            vuelta = out / k
        else:
            out, uni, formula = x / k, "Np", "Np = dB/8.686"
            vuelta = out * k
        ok = abs(vuelta - x) <= max(abs(x), Decimal(1)) * Decimal("1e-24")
    t.anade("neper", formula, despues=f"{out} {uni}",
            motivo="el neper es natural, el dB decimal: los une log10(e)")
    return _res(calc, formula, {"valor": out}, valor, t, ok,
                "ida y vuelta coinciden" if ok else "DIFIERE", uni)


registra(Calculadora(
    "CI-CALC-prefijos", "unidades", "Notación de ingeniería",
    (("valor", "1"),), ("texto",),
    "prefijo de 3 en 3 (f..T), mantisa en [1, 1000)",
    "magnitud con unidad del lector", "relectura del texto",
    "CCE"))


def calc_prefijos(valor: str, unidad: str):
    """Reescribe una magnitud con el prefijo de ingeniería que toca."""
    from academic_core.domain.circuits.units import DIMENSIONLESS
    calc = CALC["CI-CALC-prefijos"]
    q = _mag(valor, unidad, "el valor")
    if q.unit.dimension == DIMENSIONLESS:
        raise EntradaInvalida("sin dimensión no hay prefijo que poner")
    t = Traza()
    with con_precision():
        base, e3 = q.to_base(), 0
        if base == 0:
            texto = f"0 {q.unit.symbol}"
        else:
            e3 = int((base.copy_abs().log10() / 3).to_integral_value(
                rounding="ROUND_FLOOR")) * 3
            e3 = max(-15, min(12, e3))
            mant = base / (Decimal(10) ** e3)
            texto = f"{mant} {_PREFIJOS[e3]}{q.unit.base}"
    t.anade("prefijos", f"exponente múltiplo de 3: {e3}",
            despues=texto,
            motivo="el prefijo acerca la mantisa a la unidad")
    # segundo camino: el texto se vuelve a leer y da la misma base
    try:
        from academic_core.domain.circuits.units import parse_quantity
        ok = parse_quantity(texto).to_base() == base
        det = "relectura cuadra" if ok else "la relectura DIFIERE"
    except Exception as exc:
        ok, det = False, f"relectura no corre: {exc}"
    return _res(calc, "ingeniería", {"texto": texto}, f"{valor} [{unidad}]",
                t, ok, det, unidad)


registra(Calculadora(
    "CI-CALC-dimensional", "unidades", "Coherencia dimensional",
    (("ecuacion", "1"), ("valores", "1")), ("dimension", "valor"),
    "punto de prueba con unidades", "la que declare la ecuación",
    "segundo punto con todo ×10", "CCE"))


def calc_dimensional(ecuacion: str, valores: str):
    """Comprueba una fórmula con el motor (dimensión + dos puntos)."""
    from academic_core.domain.circuits.equations import (
        EquationError, evaluate, parse_equation,
    )
    from academic_core.domain.circuits.units import Quantity
    calc = CALC["CI-CALC-dimensional"]
    t = Traza()
    try:
        eq = parse_equation(ecuacion)
    except EquationError as exc:
        raise EntradaInvalida(f"la ecuación no se entiende: {exc}") from None
    env: dict[str, Quantity] = {}
    for parte in valores.split(";"):
        parte = parte.strip()
        if not parte or "=" not in parte:
            continue
        var, txt = parte.split("=", 1)
        env[var.strip()] = _mag(txt.strip(), "", var.strip())
    faltan = [v for v in eq.variables if v not in env]
    if faltan:
        raise EntradaInvalida(
            f"faltan valores para {faltan} (p. ej. «{'=1 V;'.join(faltan)}=1 V»)")
    try:
        q1 = evaluate(eq, env)
    except Exception as exc:
        raise EntradaInvalida(
            f"incoherente en este punto: {exc}") from None
    dado = env.get(eq.output)
    if dado is not None and dado.dimension != q1.dimension:
        raise EntradaInvalida(f"no casa: {eq.output} está en {dado.unit.symbol} y la fórmula da {q1.unit.symbol}")
    # segundo camino: todo ×10 tiene que dar la misma dimensión
    env2 = {k: Quantity(v.value * 10, v.unit) for k, v in env.items()}
    try:
        q2 = evaluate(eq, env2)
    except Exception as exc:
        return _res(calc, "coherencia", {"dimension": q1.dim_name},
                    ecuacion, t, False,
                    f"al ×10 falla: {exc}", "")
    t.anade("dimensional", f"{ecuacion} en {valores}",
            despues=f"{q1.value} {q1.unit.symbol}",
            motivo="si las dimensiones no casan, el motor lo dice")
    ok = q2.dimension == q1.dimension
    return _res(calc, "coherencia",
                {"dimension": q1.dim_name, "valor": q1.value, "unidad": q1.unit.symbol,
                 "coincide": None if dado is None else dado.to_base() == q1.to_base()},
                ecuacion, t, ok,
                f"misma dimensión {q1.dim_name} al ×10" if ok
                else "la dimensión CAMBIA al ×10", "")


registra(Calculadora(
    "CI-CALC-cifras", "unidades", "Cifras significativas",
    (("valor", "1"), ("cifras", "1")), ("redondeo",),
    "mitad hacia arriba, decimal", "dato medido",
    "recuento de cifras del resultado", "SM"))


def calc_cifras(valor: str, unidad: str, cifras: str):
    """Redondea a N cifras significativas (N ≥ 1)."""
    calc = CALC["CI-CALC-cifras"]
    q = _mag(valor, unidad, "el valor")
    n = Fraction(_base(_mag(cifras, "1", "cifras")))
    if n.denominator != 1 or n < 1:
        raise EntradaInvalida("cifras: entero ≥ 1")
    n = int(n)
    t = Traza()
    d = q.value
    if d == 0:
        r = Decimal(0)
    else:
        with con_precision():
            exp = d.copy_abs().adjusted()
            despl = n - 1 - exp
            r = (d.scaleb(despl)).to_integral_value(
                rounding=ROUND_HALF_UP).scaleb(-despl)
    t.anade("cifras", f"{n} cifras (mitad arriba)",
            despues=f"{r} {unidad}",
            motivo="el resultado no puede ser más fino que el dato")
    # segundo camino: con fracciones, r es múltiplo del último puesto y está a medio puesto o menos del dato
    if r == 0:
        ok, det = True, "el cero no tiene cifras que contar"
    else:
        puesto = Fraction(10) ** (d.copy_abs().adjusted() - n + 1)
        ok = (Fraction(r) / puesto).denominator == 1 and abs(Fraction(r) - Fraction(d)) * 2 <= puesto
        det = f"recuento: {n} cifras, a medio puesto o menos del dato" if ok else "el redondeo NO es el de esas cifras"
    return _res(calc, f"{n} cifras", {"redondeo": r},
                f"{valor} [{unidad}]", t, ok, det, unidad)


registra(Calculadora(
    "CI-CALC-tolerancias", "unidades", "Peor caso y RSS",
    (("modo", "1"), ("R1", "ohm"), ("t1", "1"), ("R2", "ohm"),
     ("t2", "1")),
    ("nominal", "min", "max", "u_std", "u_rel"),
    "tolerancias rectangulares independientes",
    "dos resistencias ideales", "presupuesto GUM", "CCE"))


def calc_tolerancias(modo: str, r1: str, t1: str, r2: str | None = None,
                     t2: str | None = None):
    """Serie/paralelo de 2 R con tolerancia %: peor caso + RSS."""
    from academic_core.domain.circuits.metrology import (
        o1_inputs as I, o2_propagate as P,
    )
    calc = CALC["CI-CALC-tolerancias"]
    md = modo.strip().lower()
    if md not in ("serie", "paralelo"):
        raise EntradaInvalida("modo: serie o paralelo")
    a = _qdec(Fraction(_base(_mag(r1, "ohm", "R1"))))
    ta = _qdec(Fraction(_base(_mag(t1, "1", "t1 (%)"))))
    if a <= 0 or ta < 0:
        raise EntradaInvalida("R1 > 0, t1 ≥ 0")
    pares = [(a, ta)]
    if r2 is not None:
        b = _qdec(Fraction(_base(_mag(r2, "ohm", "R2"))))
        tb = _qdec(Fraction(_base(_mag(t2 or "0", "1", "t2 (%)"))))
        if b <= 0 or tb < 0:
            raise EntradaInvalida("R2 > 0, t2 ≥ 0")
        pares.append((b, tb))
    t = Traza()
    with con_precision():
        sq3 = Decimal(3).sqrt()
        us = [(p * tt / 100) / sq3 for p, tt in pares]
        if md == "serie":
            nom = sum(p for p, _ in pares)
            umin = sum(p * (1 - tt / 100) for p, tt in pares)
            umax = sum(p * (1 + tt / 100) for p, tt in pares)
            u = sum(x * x for x in us).sqrt()
            eq = "R1+R2" if len(pares) == 2 else "R1"
        else:
            if len(pares) != 2:
                raise EntradaInvalida("paralelo necesita R1 y R2")
            (p1, _), (p2, _) = pares
            nom = p1 * p2 / (p1 + p2)
            umin = (p1 * (1 - pares[0][1] / 100)) * (
                p2 * (1 - pares[1][1] / 100)) / (
                p1 * (1 - pares[0][1] / 100) + p2 * (1 - pares[1][1] / 100))
            umax = (p1 * (1 + pares[0][1] / 100)) * (
                p2 * (1 + pares[1][1] / 100)) / (
                p1 * (1 + pares[0][1] / 100) + p2 * (1 + pares[1][1] / 100))
            s1, s2 = (nom / p1) ** 2, (nom / p2) ** 2
            u = (s1 * s1 * us[0] * us[0] + s2 * s2 * us[1] * us[1]).sqrt()
            eq = "1/(1/R1+1/R2)"
    t.anade("tolerancias", f"{md}: peor caso + RSS rectangular",
            despues=f"[{umin}, {umax}], u = {u} Ω",
            motivo="el peor caso acota, el RSS pesa (GUM)")
    # segundo camino: el presupuesto GUM del mismo modelo
    try:
        if len(pares) == 2:
            model = P.build_model("Req", equation=eq,
                                  input_names=("R1", "R2"))
            ins = {f"R{i + 1}": I.type_b_rectangular(
                f"R{i + 1}", nominal=p,
                half_width=p * tt / 100) for i, (p, tt) in enumerate(pares)}
        else:
            model = P.build_model("Req", equation="R1",
                                  input_names=("R1",))
            ins = {"R1": I.type_b_rectangular(
                "R1", nominal=pares[0][0],
                half_width=pares[0][0] * pares[0][1] / 100)}
        g = P.evaluate_budget(model, ins)
        ug = g.combined_standard_uncertainty
        ok = abs(ug - u) <= max(abs(u), Decimal(1)) * Decimal("0.02")
        det = f"GUM: u = {ug} Ω" if ok else f"GUM dice {ug}, RSS dice {u}"
    except Exception as exc:
        ok, det = False, f"GUM no corre: {exc}"
    return _res(calc, f"{md} con tolerancia",
                {"nominal": nom, "min": umin, "max": umax, "u_std": u,
                 "u_rel": u / nom if nom != 0 else Decimal(0)},
                f"{r1}±{t1}% {md}" + (f" {r2}±{t2}%" if r2 else ""), t,
                ok, det, "ohm")


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


__all__ = ["calc_neper", "calc_prefijos", "calc_dimensional", "calc_cifras",
           "calc_tolerancias"]
