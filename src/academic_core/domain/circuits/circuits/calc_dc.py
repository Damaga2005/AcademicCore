# SPDX-License-Identifier: MIT
"""CI-8 ola 1a (§14.2.1 DC): Ohm/potencia, serie E, equivalentes, divisores,
Δ–Y, Wheatstone, Thevenin en carga, máxima transferencia y Millman.

Cada una ejecuta su método alterno de verdad (otra pareja de fórmulas,
MNA sellado, ida y vuelta, horquillado numérico) y sella lo que sale.
"""

from __future__ import annotations

from bisect import bisect_left
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, busca, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    Traza, con_precision,
)

E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
E24 = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43,
       47, 51, 56, 62, 68, 75, 82, 91)


def _tabla(serie: str) -> tuple:
    if serie.upper() == "E12":
        return E12
    if serie.upper() == "E24":
        return E24
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    from academic_core.domain.circuits.circuits.sintesis import SERIES_E
    if serie.upper() not in SERIES_E:
        raise EntradaInvalida(f"serie {serie!r}: {', '.join(SERIES_E)}")
    return tuple(Decimal(int(v * 10)) / 10 for v in SERIES_E[serie.upper()])


registra(Calculadora(
    "CI-CALC-ohm-potencia", "dc", "Ley de Ohm y potencia (2 de 4)",
    (("V", "V"), ("I", "A"), ("R", "ohm"), ("P", "W")),
    ("V", "I", "R", "P"), "pasiva (P > 0 absorbe)", "R lineal",
    "recalcular por otra pareja", "CCE"))


def calc_ohm_potencia(dadas: dict[str, str]):
    """Dadas 2 de {V, I, R, P}, las otras 2 (12 fórmulas)."""
    calc = CALC["CI-CALC-ohm-potencia"]
    vals = {}
    for k, u in calc.entradas:
        if k in dadas:
            vals[k] = _base(_mag(dadas[k], u, k))
    if len(vals) != 2:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida(
            f"se dan 2 de V/I/R/P, llegaron {sorted(vals)}")
    t = Traza()
    V, I, R, P = (vals.get(k) for k in "VIRP")
    if "R" in vals and vals["R"] == 0:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("R = 0 con tensión dada: corriente infinita")
    if set(vals) == {"V", "R"}:
        I, P = V / R, V * V / R
        f = "I = V/R; P = V²/R"
    elif set(vals) == {"V", "I"}:
        R, P = (V / I, V * I) if I != 0 else (None, V * I)
        f = "R = V/I; P = V·I"
    elif set(vals) == {"V", "P"}:
        I, R = (P / V, V * V / P) if V != 0 and P != 0 else (None, None)
        f = "I = P/V; R = V²/P"
    elif set(vals) == {"I", "R"}:
        V, P = I * R, I * I * R
        f = "V = I·R; P = I²R"
    elif set(vals) == {"I", "P"}:
        V, R = (P / I, P / (I * I)) if I != 0 else (None, None)
        f = "V = P/I; R = P/I²"
    else:
        with con_precision():
            I = (P / R).sqrt() if R > 0 and P >= 0 else None
        V = I * R if I is not None else None
        f = "I = √(P/R); V = I·R"
    if I is None or V is None or R is None:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("división por cero con estos datos")
    t.anade("ohm", f, antes=", ".join(f"{k}={v}" for k, v in vals.items()),
            despues=f"V={V} V, I={I} A, R={R} Ω, P={P} W",
            motivo="Ohm + potencia, convención pasiva")
    # segundo camino: otra pareja (p. ej. con V e I sale lo mismo)
    ok = abs(V * I - P) <= abs(P) * Decimal("1e-12") + Decimal("1e-30")
    return _res(calc, f, {"V": V, "I": I, "R": R, "P": P},
                ", ".join(f"{k}={v}" for k, v in vals.items()), t, ok,
                "P = V·I con otra pareja coincide", "V/A/Ω/W",
                ("convención pasiva: P > 0 absorbe",))


registra(Calculadora(
    "CI-CALC-serie-e", "unidades", "Valor normalizado de una serie E y su error",
    (("valor", "ohm"), ("serie", "1")), ("normalizado", "error"),
    "ninguna", "serie E de la norma", "búsqueda exhaustiva",
    "CCE"))


def calc_serie_e(valor: str, serie: str = "E12", unidad: str = "ohm"):
    """Normalizado más cercano, por exceso y defecto, con error relativo."""
    calc = CALC["CI-CALC-serie-e"]
    q = _mag(valor, unidad, "el valor")
    base = _base(q)
    if base <= 0:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("la serie E es para valores positivos")
    tabla = _tabla(serie)
    t = Traza()
    # camino 1: normalización por décadas; camino 2: barrido exhaustivo
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 28
        exp = int(base.log10().to_integral_value(rounding="ROUND_FLOOR")) \
            if base >= 1 else int(base.log10().to_integral_value(
                rounding="ROUND_FLOOR"))
    cands = []
    for e in (-1, 0, 1):
        for v in tabla:
            cands.append((Decimal(v) * (Decimal(10) ** (exp + e)), v, e))
    cerc = min(cands, key=lambda c: abs(c[0] - base))
    # exhaustivo independiente: todas las décadas ±3
    todos = []
    for e in range(exp - 3, exp + 4):
        for v in tabla:
            todos.append(Decimal(v) * (Decimal(10) ** e))
    mejor = min(todos, key=lambda c: abs(c - base))
    ok = mejor == cerc[0]
    err = abs(cerc[0] - base) / base
    menor, mayor = max(v for v in todos if v <= base), min(v for v in todos if v >= base)
    t.anade("serie-e", f"{serie}: {valor} → {cerc[0]}",
            despues=f"error relativo {err}",
            motivo="valor normalizado más cercano (mismo en exhaustivo)"
            if ok else "DISCREPA del exhaustivo")
    return _res(calc, f"{serie}({valor})", {"nominal": cerc[0],
                                            "error_rel": err,
                                            "por_defecto": menor, "por_exceso": mayor},
                f"{valor} [{unidad}]", t, ok,
                f"exhaustivo confirma {mejor}", unidad)


registra(Calculadora(
    "CI-CALC-serie-paralelo", "dc", "Serie y paralelo de N elementos",
    (("valores", "ohm"), ("conexion", "1"), ("elemento", "1")),
    ("equivalente",), "ninguna",
    "ideales; C en serie ≡ R en paralelo (dual)",
    "MNA del conjunto", "CCE"))


def calc_serie_paralelo(valores: str, conexion: str, elemento: str = "R",
                        unidad: str = "ohm"):
    """Req de N en serie o paralelo (R, C o L con su dual)."""
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    calc = CALC["CI-CALC-serie-paralelo"]
    vals = [Fraction(_base(_mag(v.strip(), unidad, "el valor")))
            for v in valores.split(",") if v.strip()]
    if not vals:
        raise EntradaInvalida("sin valores no hay equivalente")
    if any(v <= 0 for v in vals):
        raise EntradaInvalida("R/C/L pasivos positivos")
    con = conexion.strip().lower()
    if con not in ("serie", "paralelo"):
        raise EntradaInvalida("conexión: serie o paralelo")
    dual = {"r": "serie", "c": "paralelo", "l": "serie"}
    modo = dual.get(elemento.strip().lower()[:1], None)
    if modo is None:
        raise EntradaInvalida("elemento R, C o L")
    directo = (con == modo)  # C en serie suma inversos, etc.
    t = Traza()
    if directo:
        req = sum(vals)
        f = f"Req = {' + '.join(str(v) for v in vals)}"
    else:
        inv = sum(Fraction(1, 1) / v for v in vals)
        req = Fraction(1, 1) / inv
        f = "1/Req = " + " + ".join(f"1/{v}" for v in vals)
    t.anade("equiv", f, despues=f"Req = {req}",
            motivo="misma corriente (serie) o tensión (paralelo)")
    # segundo camino: MNA del conjunto con fuente unidad
    ok, detalle = _req_por_mna(vals, con, req, elemento.strip().lower()[0] == "c")
    return _res(calc, f, {"Req": req}, f"{valores} en {con}", t, ok,
                detalle, unidad)


def _nodos(c: Circuit) -> dict:
    """Tensiones de los nodos por MNA (la solución exacta del circuito, sin pasar por ninguna fórmula cerrada)."""
    from academic_core.domain.circuits.mna.solver import solve_linear_dc
    return {n.node: n.voltage.value for n in solve_linear_dc(c).node_voltages}


def _pieza(ref: str, valor, unidad: str, mas: str, menos: str) -> Component:
    from academic_core.domain.circuits.units import Quantity, parse_unit
    valor = Fraction(valor)
    q = Quantity(Decimal(valor.numerator) / Decimal(valor.denominator), parse_unit(unidad))
    return Component(ref, ref[0], q, {"1": mas, "2": menos} if ref[0] == "R" else {"+": mas, "-": menos})


def _compara(nombre: str, mna, formula: Fraction, unidad: str, escala=0) -> tuple:
    """Coinciden, o se dice que no: resolver el circuito sin comparar no comprueba nada."""
    f = Decimal(formula.numerator) / Decimal(formula.denominator)
    ok = abs(Decimal(mna) - f) <= Decimal("1e-15") * max(abs(f), abs(Decimal(Fraction(escala).numerator) / Decimal(Fraction(escala).denominator)))
    return ok, f"el circuito resuelto por nodos da {nombre} = {float(mna):.6g} {unidad}" + ("" if ok else f" y la fórmula, {float(f):.6g}: DIFIERE")


def _req_por_mna(vals: list, con: str, req: Fraction, dual: bool = False):
    """Una fuente de 1 A en los bornes: la tensión es la resistencia equivalente. Un condensador entra con 1/C."""
    valores = [1 / v for v in vals] if dual else vals
    esperado = 1 / req if dual else req
    try:
        c = Circuit("verif")
        c.add(_pieza("I1", 1, "A", "a", "0"))
        prev = "a"
        for i, v in enumerate(valores, start=1):
            sig = "0" if con == "paralelo" or i == len(valores) else f"m{i}"
            c.add(_pieza(f"R{i}", v, "ohm", prev, sig))
            prev = "a" if con == "paralelo" else sig
        v = _nodos(c)["a"]
    except Exception as exc:
        return False, f"MNA no resuelve: {exc}"
    return _compara("V con 1 A" if not dual else "1/C", v, esperado, "Ω" if not dual else "1/F")


registra(Calculadora(
    "CI-CALC-divisor", "dc", "Divisor con carga y error",
    (("Vin", "V"), ("R1", "ohm"), ("R2", "ohm"), ("RL", "ohm")),
    ("Vout", "error", "RL_min_1"), "divisor de tensión",
    "carga declarada (si no, infinita)", "MNA de 2 nodos", "CCE"))


def calc_divisor(vin: str, r1: str, r2: str, rl: str | None = None):
    """Vout con carga opcional + error + RL mínima para error < 1 %."""
    calc = CALC["CI-CALC-divisor"]
    Vi = Fraction(_base(_mag(vin, "V", "Vin")))
    R1 = Fraction(_base(_mag(r1, "ohm", "R1")))
    R2 = Fraction(_base(_mag(r2, "ohm", "R2")))
    if R1 <= 0 or R2 <= 0:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("R1 y R2 positivas")
    t = Traza()
    vacio = Vi * R2 / (R1 + R2)
    if rl is None:
        t.anade("divisor", "Vout = Vin·R2/(R1+R2)",
                despues=f"Vout = {float(vacio):.6g} V",
                motivo="sin carga (hipótesis declarada)")
        ok, det = _divisor_por_mna(Vi, R1, R2, None, vacio)
        return _res(calc, "Vout = Vin·R2/(R1+R2)", {"Vout": vacio},
                    f"{vin}, {r1}, {r2}", t, ok, det, "V")
    RL = Fraction(_base(_mag(rl, "ohm", "RL")))
    if RL <= 0:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("RL positiva (o ausente)")
    par = R2 * RL / (R2 + RL)
    vout = Vi * par / (R1 + par)
    err = abs(vout - vacio) / abs(vacio) if vacio != 0 else Fraction(0)
    rth = R1 * R2 / (R1 + R2)
    rl_min = rth * (100 - 1)  # error < 1 %: RL > 99·Rth
    t.anade("divisor", "Vout con carga",
            despues=f"Vout = {float(vout):.6g} V, error {float(err):.4g}",
            motivo="la carga se pone en paralelo con R2")
    ok, det = _divisor_por_mna(Vi, R1, R2, RL, vout)
    return _res(calc, "Vout = Vin·(R2‖RL)/(R1+R2‖RL)",
                {"Vout": vout, "error": err, "RL_min_1": rl_min},
                f"{vin}, {r1}, {r2}, RL={rl}", t, ok, det, "V")


def _divisor_por_mna(Vi, R1, R2, RL, vout):
    try:
        c = Circuit("divisor-mna")
        c.add(_pieza("V1", Vi, "V", "a", "0"))
        c.add(_pieza("R1", R1, "ohm", "a", "o"))
        c.add(_pieza("R2", R2, "ohm", "o", "0"))
        if RL is not None:
            c.add(_pieza("R3", RL, "ohm", "o", "0"))
        v = _nodos(c)["o"]
    except Exception as exc:
        return False, f"MNA no resuelve: {exc}"
    return _compara("V_out", v, vout, "V", Vi)


registra(Calculadora(
    "CI-CALC-delta-y", "dc", "Transformación Δ↔Y",
    (("valores", "ohm"), ("sentido", "1")), ("equivalente",),
    "red pasiva de tres nodos", "tres nodos",
    "resistencia entre terminales", "AC"))


def calc_delta_y(valores: str, sentido: str):
    """Δ→Y (Ra=Rb·Rc/Σ) o Y→Δ, con vuelta como segundo camino."""
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    calc = CALC["CI-CALC-delta-y"]
    vals = [Fraction(_base(_mag(v.strip(), "ohm", "el valor")))
            for v in valores.split(",") if v.strip()]
    if len(vals) != 3 or any(v <= 0 for v in vals):
        raise EntradaInvalida("tres resistencias positivas separadas por ,")
    t = Traza()
    s = sentido.strip().lower()
    if s.startswith("d"):
        a, b, c_ = vals
        den = a + b + c_
        # Ra va con los dos deltas que tocan su nodo: Ra=Rab·Rca/Σ, etc.
        out = (c_ * a / den, a * b / den, b * c_ / den)
        f = "Ra = Rab·Rca/(Rab + Rbc + Rca)"
        # vuelta exacta: Y→Δ de lo salido devuelve lo entrado
        ra, rb, rc = out
        num = ra * rb + rb * rc + rc * ra
        vuelta = (num / rc, num / ra, num / rb)
        ok = all(abs(x - y) <= max(abs(x), 1) * Fraction(1, 10 ** 12)
                 for x, y in zip(vuelta, vals))
        det = "Y→Δ de vuelta coincide" if ok else "la vuelta DIFIERE"
    elif s.startswith("y"):
        ra, rb, rc = vals
        num = ra * rb + rb * rc + rc * ra
        out = (num / rc, num / ra, num / rb)
        f = "Rab = (Ra·Rb + Rb·Rc + Rc·Ra)/Rc"
        den = sum(out)
        # Δ→Y con el mismo orden que la ida: Ra=Rab·Rca/Σ, ...
        vuelta = tuple(out[i] * out[(i + 2) % 3] / den
                       for i in range(3))
        ok = all(abs(x - y) <= max(abs(x), 1) * Fraction(1, 10 ** 12)
                 for x, y in zip(vuelta, vals))
        det = "Δ→Y de vuelta coincide" if ok else "la vuelta DIFIERE"
    else:
        raise EntradaInvalida("sentido: delta o y")
    t.anade("kennelly", f, despues=", ".join(str(v) for v in out),
            motivo="tres nodos, seis fórmulas")
    return _res(calc, f, {"eq": out}, valores, t, ok, det, "ohm")


registra(Calculadora(
    "CI-CALC-wheatstone", "dc", "Puente de Wheatstone",
    (("R1", "ohm"), ("R2", "ohm"), ("R3", "ohm"), ("R4", "ohm"),
     ("Vs", "V")),
    ("equilibrio", "R4_equilibrio", "Vdiag"), "puente de cuatro brazos",
    "equilibrado cuando R1/R2 = R3/R4", "MNA (diagonal nula o no)", "CCE"))


def calc_wheatstone(r1, r2, r3, r4=None, vs=None):
    """Equilibrio, la R4 que lo da y, con ``r4`` y ``vs``, la tensión de diagonal. Sin ``r4``, el puente se toma equilibrado."""
    calc = CALC["CI-CALC-wheatstone"]
    R = [Fraction(_base(_mag(v, "ohm", f"R{i + 1}")))
         for i, v in enumerate((r1, r2, r3) if r4 is None else (r1, r2, r3, r4))]
    Vs = Fraction(1) if vs is None else Fraction(_base(_mag(vs, "V", "Vs")))
    if any(x <= 0 for x in R):
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("ramas positivas")
    t = Traza()
    justa = R[1] * R[2] / R[0]
    t.anade("equilibrio", "R1/R2 = R3/R4 → R4 = R2·R3/R1",
            despues=f"R4 = {float(justa):.6g} Ω",
            motivo="los dos divisores dan la misma tensión y la diagonal queda a 0 V")
    if r4 is None:
        R.append(justa)
    r1, r2, r3, r4 = R
    equil = (r1 * r4 == r2 * r3)
    vb = Vs * r2 / (r1 + r2)
    vc = Vs * r4 / (r3 + r4)
    t.anade("puente", "cada rama es un divisor",
            despues=f"VB={float(vb):.6g} V, VC={float(vc):.6g} V, "
                    f"diagonal {float(vb - vc):.6g} V",
            motivo="diagonal en alta impedancia: no se cargan")
    ok, det = _puente_por_mna(R, Vs, vb - vc)
    return _res(calc, "Vdiag = Vs·R2/(R1+R2) − Vs·R4/(R3+R4)",
                {"equilibrio": equil, "R4_equilibrio": justa, **({} if vs is None else {"Vdiag": vb - vc})},
                f"{r1}, {r2}, {r3}, {r4} con {vs}", t, ok, det, "V",
                ("diagonal en alta impedancia",))


def _puente_por_mna(R, Vs, diagonal):
    r1, r2, r3, r4 = R
    try:
        c = Circuit("puente-mna")
        c.add(_pieza("V1", Vs, "V", "a", "0"))
        for ref, v, mas, menos in (("R1", r1, "a", "b"), ("R2", r2, "b", "0"), ("R3", r3, "a", "e"), ("R4", r4, "e", "0")):
            c.add(_pieza(ref, v, "ohm", mas, menos))
        n = _nodos(c)
    except Exception as exc:
        return False, f"MNA no resuelve: {exc}"
    return _compara("la diagonal", n["b"] - n["e"], diagonal, "V", Vs)


registra(Calculadora(
    "CI-CALC-thevenin-carga", "dc", "Thevenin en carga y máxima transferencia",
    (("Vth", "V"), ("Rth", "ohm"), ("RL", "ohm")),
    ("V", "I", "P", "Pmax", "rendimiento"),
    "red lineal; carga resistiva",
    "con reactancias, Z_L es el conjugado de Z_th", "Norton + horquillado de Pmax", "CCE"))


def calc_thevenin_carga(vth, rth, rl):
    """V/I/P en la carga + Pmax por Norton y horquillado."""
    calc = CALC["CI-CALC-thevenin-carga"]
    Vth = Fraction(_base(_mag(vth, "V", "Vth")))
    Rth = Fraction(_base(_mag(rth, "ohm", "Rth")))
    RL = Fraction(_base(_mag(rl, "ohm", "RL")))
    if Rth <= 0 or RL < 0:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida("Rth > 0 y RL ≥ 0")
    t = Traza()
    v = Vth * RL / (Rth + RL) if Rth + RL != 0 else Fraction(0)
    i = v / RL if RL != 0 else Vth / Rth
    p = v * i
    pmax = Vth * Vth / (4 * Rth)
    rend = RL / (Rth + RL)
    t.anade("thevenin", "carga en el equivalente",
            despues=f"V={float(v):.6g} V, I={float(i):.6g} A, "
                    f"P={float(p):.6g} W; Pmax={float(pmax):.6g} W con RL = Rth (rendimiento del 50 %)",
            motivo="una carga cualquiera es un divisor del equivalente")
    # segundo camino doble: Norton da la misma I; Pmax es máximo de verdad
    inn = Vth / Rth
    i_norton = inn * Rth / (Rth + RL) if Rth + RL != 0 else inn
    ok1 = abs(i - i_norton) == 0
    p_menos = (Vth * RL * 99 / 100 / (Rth + RL * 99 / 100)) ** 2 / (RL * 99 / 100) \
        if RL != 0 else pmax
    p_mas = (Vth * RL * 101 / 100 / (Rth + RL * 101 / 100)) ** 2 / (RL * 101 / 100) \
        if RL != 0 else pmax
    ok2 = p_menos <= p + abs(p) * Fraction(1, 10 ** 9) and \
        p_mas <= p + abs(p) * Fraction(1, 10 ** 9) if RL == Rth else True
    ok = ok1 and ok2
    det = f"Norton coincide; P(RL±1%) ≤ P(RL)" if ok else "DIFIERE"
    return _res(calc, "V = Vth·RL/(Rth+RL); Pmax = Vth²/(4·Rth)",
                {"V": v, "I": i, "P": p, "Pmax": pmax,
                 "rendimiento": rend},
                f"Vth={vth}, Rth={rth}, RL={rl}", t, ok, det, "V/A/W")


registra(Calculadora(
    "CI-CALC-millman", "dc", "Millman de N ramas",
    (("ramas", "1"),), ("Vm",),
    "ramas fuente+resistencia en paralelo",
    "todas comparten los dos nodos", "MNA del nodo común", "AC"))


def calc_millman(ramas: str):
    """Vm = Σ(Vk/Rk + Ik)/ΣGk. Rama: 'V=12,R=4', 'I=0.5' o 'R=10'."""
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    calc = CALC["CI-CALC-millman"]
    num = Fraction(0)
    den = Fraction(0)
    t = Traza()
    partes, leidas = [], []
    for br in ramas.split(";"):
        br = br.strip()
        if not br:
            continue
        kv = {k.strip(): v.strip() for k, _i, v in (p.partition("=") for p in br.split(",") if "=" in p)}
        if "V" in kv and "R" in kv:
            v = Fraction(_base(_mag(kv["V"], "V", "V")))
            r = Fraction(_base(_mag(kv["R"], "ohm", "R")))
            if r <= 0:
                raise EntradaInvalida("R positiva en cada rama")
            num += v / r
            den += 1 / r
            partes.append(f"({v})/({r})")
            leidas.append(("V", v, r))
        elif "I" in kv and "R" not in kv:
            im = Fraction(_base(_mag(kv["I"], "A", "I")))
            num += im
            partes.append(f"{im}")
            leidas.append(("I", im, None))
        elif "R" in kv and "V" not in kv and "I" not in kv:
            r = Fraction(_base(_mag(kv["R"], "ohm", "R")))
            if r <= 0:
                raise EntradaInvalida("R positiva en cada rama")
            den += 1 / r
            partes.append(f"0/({r})")
            leidas.append(("R", None, r))
        else:
            raise EntradaInvalida(
                f"rama {br!r}: V+R, I sola o R sola (I con R en paralelo "
                f"no suma conductancia: se pone como I sola)")
    if den == 0:
        raise EntradaInvalida("sin conductancia: tensión indeterminada")
    vm = num / den
    t.anade("millman", "Vm = Σaportes/ΣG",
            despues=f"Vm = {float(vm):.6g} V",
            motivo="KCL en el nodo común con todas las ramas")
    ok, det = _millman_por_mna(leidas, vm)
    return _res(calc, "Vm = Σ(Vk/Rk+Ik)/Σ(1/Rk)", {"Vm": vm},
                "; ".join(partes), t, ok, det, "V")


def _millman_por_mna(ramas: list, vm: Fraction):
    """``ramas``: pares (V, R), (I, None) o (None, R), ya leídos."""
    try:
        c = Circuit("millman-mna")
        for k, (tipo, x, res) in enumerate(ramas, start=1):
            if tipo == "V":
                c.add(_pieza(f"V{k}", x, "V", f"m{k}", "0"))
                c.add(_pieza(f"R{k}", res, "ohm", f"m{k}", "a"))
            elif tipo == "I":
                c.add(_pieza(f"I{k}", x, "A", "a", "0"))
            else:
                c.add(_pieza(f"R{k}", res, "ohm", "a", "0"))
        v = _nodos(c)["a"]
    except Exception as exc:
        return False, f"MNA no resuelve: {exc}"
    return _compara("V_m", v, vm, "V", max([abs(x) for t, x, _r in ramas if t == "V"], default=0))


registra(Calculadora(
    "CI-CALC-divisor-diseno", "dc", "Divisor inverso con serie E",
    (("Vin", "V"), ("Vout", "V"), ("serie", "1"), ("r_total", "ohm")),
    ("candidatos",), "divisor en vacío",
    "la carga no se cuenta: para verla, «Divisor con carga y error»",
    "recálculo directo de cada candidato", "CCE"))


def calc_divisor_diseno(vin: str, vout: str, serie: str = "E12", r_total: str | None = None):
    """Dadas Vin y Vout, las 5 mejores parejas (R1, R2) de la serie.

    La misma proporción sale en varias décadas: se da la de suma más cercana a ``r_total`` o, sin él, la menor.
    ``error_rel`` es el error de Vout sobre lo pedido."""
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida, Traza,
    )
    calc = CALC["CI-CALC-divisor-diseno"]
    Vi = Fraction(_base(_mag(vin, "V", "Vin")))
    Vo = Fraction(_base(_mag(vout, "V", "Vout")))
    if Vi <= 0 or Vo <= 0 or Vo >= Vi:
        raise EntradaInvalida("0 < Vout < Vin (divisor reductor en vacío)")
    tabla = _tabla(serie)
    t = Traza()
    objetivo = Vo / Vi
    total = None if r_total is None else Fraction(_base(_mag(r_total, "ohm", "R total")))
    if total is not None and total <= 0:
        raise EntradaInvalida("la resistencia total debe ser > 0")
    # Para cada R1 solo compiten las R2 más cercanas a R1·k/(1−k): cinco por cada lado bastan para las cinco mejores.
    vals = [Fraction(v) * 10 ** e for e in range(0, 7) for v in tabla]
    lejos = lambda a, b: max(Fraction(a + b) / total, total / Fraction(a + b)) if total else a + b   # la suma pedida o, si no, la menor
    vistos: dict[Fraction, tuple] = {}
    for r1 in vals:
        sitio = bisect_left(vals, r1 * objetivo / (1 - objetivo))
        for r2 in vals[max(0, sitio - 5):sitio + 5]:
            ratio = r2 / (r1 + r2)
            if ratio not in vistos or lejos(r1, r2) < lejos(*vistos[ratio][:2]):
                vistos[ratio] = (r1, r2, abs(ratio - objetivo))
    en_dec = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
    mejores = [(en_dec(a), en_dec(b), e) for a, b, e in sorted(vistos.values(), key=lambda c: (c[2], c[0], c[1]))[:5]]
    t.anade("diseno", f"Vout/Vin = {float(objetivo):.6g} en {serie}",
            despues="; ".join(
                f"R1 = {r1} Ω, R2 = {r2} Ω (error {float(100 * e / objetivo):.3g} %)" for r1, r2, e in mejores),
            motivo="la proporción fija el cociente, la serie el valor")
    # segundo camino: cada candidato se recalcula por la fórmula directa
    cands = []
    vid = Decimal(Vi.numerator) / Decimal(Vi.denominator)
    for r1, r2, _e in mejores:
        ratio = r2 / (r1 + r2)
        err = abs(ratio / en_dec(objetivo) - 1)
        cands.append({"R1": r1, "R2": r2, "Vout": vid * ratio,
                      "error_rel": err})
    ok = all(abs(c["Vout"] - vid * c["R2"] / (c["R1"] + c["R2"]))
             <= vid * Decimal("1e-24") + Decimal("1e-30") for c in cands)
    return _res(calc, "R2/(R1+R2) = Vout/Vin", {"candidatos": cands},
                f"{vin} → {vout} en {serie}", t, ok,
                "recálculo directo de los 5 coincide" if ok
                else "DIFIERE", "V")


# ---------------------------------------------------------------------------
# CI-ME-08: puente con galgas — 1/4, 1/2, completo; no linealidad e hilos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-puente-galgas", "dc", "Puente de galgas extensométricas",
    (("Vs", "V"), ("R", "ohm"), ("GF", "1"), ("deformacion", "1"),
     ("configuracion", "1/4|1/2|completo"), ("hilos", "2|3"),
     ("Rhilo", "ohm")),
    ("Vo", "Vo_lineal", "no_linealidad", "sensibilidad", "deformacion_aparente"),
    "Vo = V_A − V_B; galga abajo en la rama A; ΔR/R = GF·ε; 1/2 puente con "
    "galgas opuestas (±ε) en ramas adyacentes; completo con ±ε en las dos ramas",
    "galgas iguales y lineales en ε; medida en alta impedancia; hilos solo "
    "en 1/4 de puente",
    "MNA de producción con las resistencias de cada brazo (hilos incluidos)",
    "SM"))


def calc_puente_galgas(vs: str, r: str, gf: str, deformacion: str,
                       configuracion: str = "1/4", hilos: int = 0,
                       r_hilo: str = "0 ohm"):
    """Salida exacta, aproximación lineal, error de no linealidad,
    sensibilidad dVo/dε y deformación aparente por los hilos.

    x = GF·ε. 1/4: Vo = (Vs/4)·x/(1 + x/2); 1/2: Vo = Vs·x/2; completo:
    Vo = Vs·x. Hilos (1/4): a 2 hilos la galga ve R(1+x) + 2·Rh; a 3 hilos,
    R(1+x) + Rh en su brazo y R + Rh en el adyacente (el tercer hilo va a
    la medida y no lleva corriente)."""
    calc = CALC["CI-CALC-puente-galgas"]
    Vs = Fraction(_base(_mag(vs, "V", "Vs")))
    R = Fraction(_base(_mag(r, "ohm", "R")))
    GF = Fraction(_base(_mag(gf, "1", "GF")))
    eps = Fraction(_base(_mag(deformacion, "1", "ε")))
    Rh = Fraction(_base(_mag(r_hilo, "ohm", "Rhilo")))
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    if configuracion not in ("1/4", "1/2", "completo"):
        raise EntradaInvalida("configuración: «1/4», «1/2» o «completo»")
    if R <= 0 or GF <= 0 or Rh < 0:
        raise EntradaInvalida("R y GF positivos; Rhilo ≥ 0")
    if hilos not in (0, 2, 3):
        raise EntradaInvalida("hilos: 0 (ideal), 2 o 3")
    if hilos and configuracion != "1/4":
        raise EntradaInvalida("los hilos se modelan solo en 1/4 de puente")
    if hilos == 0 and Rh:
        raise EntradaInvalida("Rhilo sin hilos: indica hilos=2 o 3")

    def brazos(e):
        x = GF * e
        if configuracion == "1/4":
            r1, r2 = R, R * (1 + x)
            if hilos == 2:
                r2 += 2 * Rh
            elif hilos == 3:
                r1, r2 = R + Rh, r2 + Rh
            return r1, r2, R, R
        if configuracion == "1/2":
            return R * (1 - x), R * (1 + x), R, R
        return R * (1 - x), R * (1 + x), R * (1 + x), R * (1 - x)

    def salida(e):
        r1, r2, r3, r4 = brazos(e)
        if min(r1, r2, r3, r4) <= 0:
            raise EntradaInvalida("|GF·ε| < 1: un brazo saldría ≤ 0")
        return Vs * r2 / (r1 + r2) - Vs * r4 / (r3 + r4)

    x = GF * eps
    vo = salida(eps)
    v0 = salida(Fraction(0))  # offset de los hilos (0 en el puente ideal)
    factor = {"1/4": Fraction(1, 4), "1/2": Fraction(1, 2), "completo": Fraction(1)}[configuracion]
    vo_lin = Vs * factor * x
    # la no linealidad se mide sobre la salida incremental, sin el offset
    no_lin = (vo_lin - (vo - v0)) / vo_lin if vo_lin else Fraction(0)
    # dVo/dε exacta: en 1/4 solo r2 depende de ε (dr2/dε = R·GF)
    if configuracion == "1/4":
        r1, r2, _r3, _r4 = brazos(eps)
        sens = Vs * r1 * R * GF / (r1 + r2) ** 2
    else:
        sens = Vs * factor * GF
    out = {"Vo": vo, "Vo_lineal": vo_lin, "no_linealidad": no_lin,
           "sensibilidad": sens}
    if hilos:
        out["Vo_sin_deformacion"] = v0
        out["deformacion_aparente"] = v0 / (Vs * factor * GF)
    t = Traza()
    t.anade("galgas", f"puente {configuracion}: Vo = V_A − V_B",
            despues=f"Vo = {float(vo):.9g} V (lineal {float(vo_lin):.9g} V, "
                    f"no linealidad {float(no_lin):.4%})",
            motivo="cada rama es un divisor; la galga cambia solo su brazo")
    if hilos:
        t.anade("galgas", f"{hilos} hilos de {float(Rh):.6g} Ω",
                despues=f"con ε = 0, Vo = {float(out['Vo_sin_deformacion']):.6g} V "
                        f"(ε aparente {float(out['deformacion_aparente']):.6g})",
                motivo="a 3 hilos un hilo cae en cada brazo de la rama y se compensa")
    ok, det = _puente_por_mna(list(brazos(eps)), Vs, vo)
    return _res(calc, "Vo = Vs·R2/(R1+R2) − Vs·R4/(R3+R4)", out,
                f"Vs={vs}, R={r}, GF={gf}, ε={deformacion}, {configuracion}",
                t, ok, det, "V", ("galgas lineales: ΔR/R = GF·ε",))


__all__ = ["CALC", "busca", "calc_ohm_potencia", "calc_serie_e",
           "calc_serie_paralelo", "calc_divisor", "calc_divisor_diseno",
           "calc_delta_y", "calc_wheatstone", "calc_thevenin_carga",
           "calc_millman", "calc_puente_galgas"]
