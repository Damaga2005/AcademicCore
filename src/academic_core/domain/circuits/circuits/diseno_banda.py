# SPDX-License-Identifier: MIT
"""CI-AN-44 / CI-AN-45: diseño de paso banda y notch **desde especificaciones**.

Es la operación inversa de ``analisis_biquad`` y ``analisis_filtros``: dados
``f₀``, ``Q`` y la ganancia (o la frecuencia de rechazo y el ``Q``) devuelve los
componentes.

* ``calc_diseno_mfb_pasabanda``: MFB con ``C1 = C2 = C``. De
  ``K = −R2/(2R1)``, ``BW = ω₀/Q = 2/(R2·C)`` y ``ω₀² = (R1+R3)/(R1·R2·R3·C²)``:
  ``R2 = 2Q/(ω₀C)``, ``R1 = Q/(|K|·ω₀C)``, ``R3 = Q/(ω₀C·(2Q² − |K|))``.
  Solo es realizable con ``|K| < 2Q²`` (si no, ``R3 ≤ 0``).
* ``calc_diseno_tow_thomas``: ``R2 = R3 = 1/(ω₀C)``, ``Rq = Q/(ω₀C)``,
  ``Rg = Rq/|K_bp|``, con ``C1 = C2 = C`` y ``R4`` libre.
* ``calc_diseno_notch_twin_t``: Twin-T pasivo, ``R = 1/(ω_n C)``; su ``Q`` es
  siempre ``1/4`` (no es un parámetro de diseño).
* ``calc_diseno_notch_activo``: Twin-T con realimentación positiva: las dos
  ramas a masa (``2C`` y ``R/2``) vuelven a un nodo con tensión ``k·V_out`` (un
  seguidor, un divisor ``Ra``–``Rb`` y otro seguidor). ``H = (s²+ω_n²)/(s² +
  4(1−k)·ω_n·s + ω_n²)``, así que ``Q = 1/(4(1−k))`` y ``k = 1 − 1/(4Q)``,
  ``Rb = k·Ra/(1−k)``. Realizable con ``Q ≥ 1/4`` (``k ≥ 0``); ``Q < 1/4`` pediría
  una ``k`` negativa (otra topología) y se rechaza.

Segundo camino: lo diseñado se **analiza** con el análisis de componentes que ya
existe (``calc_mfb_pasabanda``, ``calc_biquad_estado``, ``h_de_circuito``) y
con ``solve_ac`` sobre el circuito real con op-amp ideal, y se compara con la
especificación pedida. Hipótesis: op-amp ideal, componentes exactos (los
valores se devuelven ideales, **sin redondear a una serie E**), sin carga.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.analisis_biquad import (
    calc_biquad_estado,
    calc_mfb_pasabanda,
)
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC,
    Calculadora,
    _res,
    registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
    Traza,
    con_precision,
)
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.units import Quantity, parse_unit

for _id, _t, _ent, _sal, _conv in (
    ("CI-CALC-diseno-mfb-pasabanda", "Diseño de un MFB paso banda desde f₀, Q y ganancia",
     (("f0", "Hz"), ("Q", "1"), ("K", "1"), ("C", "F")), ("R1", "R2", "R3", "C1", "C2"),
     "C1 = C2 = C; ganancia inversora |K| a f₀; realizable si |K| < 2Q²"),
    ("CI-CALC-diseno-tow-thomas", "Diseño de un Tow-Thomas desde f₀, Q y ganancia",
     (("f0", "Hz"), ("Q", "1"), ("K", "1"), ("C", "F"), ("R4", "ohm")),
     ("Rg", "Rq", "R2", "R3", "C1", "C2", "R4"),
     "C1 = C2 = C; salida paso banda con ganancia −Rq/Rg; inversor R4 = R5"),
    ("CI-CALC-diseno-notch", "Diseño de un notch Twin-T pasivo desde la frecuencia de rechazo",
     (("fn", "Hz"), ("C", "F")), ("R", "C", "R/2", "2C", "Q"),
     "R = 1/(ω_n·C); Q = 1/4 fijo"),
    ("CI-CALC-diseno-notch-activo", "Diseño de un notch Twin-T activo (Q ajustable)",
     (("fn", "Hz"), ("Q", "1"), ("C", "F"), ("Ra", "ohm")), ("R", "C", "k", "Ra", "Rb", "Q"),
     "k = 1 − 1/(4Q) con Q ≥ 1/4; Rb = k·Ra/(1−k)"),
    ("CI-CALC-fliege", "Notch Fliege (dos op-amps): f₀, Q y profundidad desde componentes",
     (("R1", "ohm"), ("R2", "ohm"), ("R3", "ohm"), ("R4", "ohm"), ("R5", "ohm"), ("R6", "ohm"),
      ("C1", "F"), ("C2", "F")), ("f0", "Q", "profundidad_dB"),
     "H = (a₂s² − C2R3R4(R1R5 − R2R6)s + a₀)/(a₂s² + C2R3R4R6(R1+R2)s + a₀), a₂ = C1C2R1R2R3R4R6, "
     "a₀ = R1R2R5: ω₀² = R5/(C1C2R3R4R6) (el cero está siempre en ω₀); con R1 = R2 = R_Q, R3 = R4 = R₀, "
     "C1 = C2 = C₀ y R5 = R6: f₀ = 1/(2πR₀C₀), Q = R_Q/(2R₀)"),
    ("CI-CALC-diseno-fliege", "Diseño de un notch Fliege desde f₀ y Q",
     (("f0", "Hz"), ("Q", "1"), ("C", "F"), ("R5", "ohm"), ("serie", "E…")), ("R0", "RQ", "C0", "R5", "R6"),
     "R₀ = 1/(2πf₀C₀), R_Q = 2Q·R₀ (TI SLOA096, ecs. 4 y 5); ganancia fija 1; con `serie`, R₀ y R_Q "
     "redondeados y f₀, Q recalculados"),
):
    registra(Calculadora(
        _id, "filtros", _t, _ent, _sal, _conv,
        "op-amp ideal en zona lineal; componentes ideales sin serie E; sin carga",
        "análisis del circuito diseñado: forma cerrada de componentes y MNA en frecuencia "
        "(solve_ac)", "AC"))

#: tolerancia relativa del contraste con la especificación (precisión de ``con_precision``)
_TOL = Decimal("1e-20")


def _q_ohm(v: Decimal) -> Quantity:
    return Quantity(v, parse_unit("ohm"))


def _cap(v: Decimal) -> Quantity:
    return Quantity(v, parse_unit("F"))


def _positivo(valor: Decimal, que: str) -> Decimal:
    if valor <= 0:
        raise EntradaInvalida(f"{que} debe ser positivo")
    return valor


def _r_media_exacta(r: Decimal) -> Decimal:
    """``R`` recortada a 40 cifras: ``R/2`` cabe exacta en la precisión de trabajo.

    ``R = 1/(ω_n·C)`` es irracional. Si ``R/2`` se redondeara, el Twin-T perdería
    la relación exacta ``R/2`` y ``2C`` (el cero saldría del eje) por un error que
    no es del diseño. Con 40 cifras el error relativo en ``ω_n`` es ≤ 1e-39,
    muy por debajo de la tolerancia ``_TOL`` del contraste.
    """
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 40
        return +r


def _w(f: Decimal) -> Decimal:
    return 2 * decimal_pi() * f


def _cerca(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= _TOL * max(abs(a), abs(b), Decimal("1e-30"))


# ---------------------------------------------------------------------------
# MFB paso banda
# ---------------------------------------------------------------------------


def calc_diseno_mfb_pasabanda(f0: str, q: str, k: str, c: str):
    """``R1``, ``R2``, ``R3`` del MFB con ``C1 = C2 = C`` para ``f₀``, ``Q`` y ``|K|``."""
    calc = CALC["CI-CALC-diseno-mfb-pasabanda"]
    F0, Q, K, C = (_q(f0, "Hz", "f0"), _num(q, "Q"), _num(k, "K"), _q(c, "F", "C"))
    _positivo(F0, "f0"), _positivo(Q, "Q"), _positivo(K, "|K|"), _positivo(C, "C")
    if K >= 2 * Q * Q:
        raise EntradaInvalida(
            f"|K| = {K} no es realizable con Q = {Q}: el MFB con C1 = C2 exige |K| < 2Q² = "
            f"{2 * Q * Q} (con |K| ≥ 2Q² saldría R3 ≤ 0)")
    tr = Traza()
    with con_precision():
        w0 = _w(F0)
        r2 = 2 * Q / (w0 * C)
        r1 = Q / (K * w0 * C)
        r3 = Q / (w0 * C * (2 * Q * Q - K))
        tr.anade("R2", "BW = ω₀/Q = (C1+C2)/(R2·C1·C2) = 2/(R2·C)", despues=f"R2 = 2Q/(ω₀C) = {r2} Ω",
                 motivo="el ancho de banda solo depende de R2 y de C")
        tr.anade("R1", "|K| = R2·C1/(R1·(C1+C2)) = R2/(2·R1)", despues=f"R1 = Q/(|K|·ω₀C) = {r1} Ω",
                 motivo="la ganancia a ω₀ fija R1 una vez conocida R2")
        tr.anade("R3", "ω₀² = (R1+R3)/(R1·R2·R3·C²) ⇒ 1/R3 = ω₀²·R2·C² − 1/R1",
                 despues=f"R3 = Q/(ω₀C·(2Q²−|K|)) = {r3} Ω",
                 motivo="R3 cierra la frecuencia central; exige 2Q² > |K|")
        a = calc_mfb_pasabanda(f"{r1} ohm", f"{r2} ohm", f"{r3} ohm", f"{C} F", f"{C} F")
        v = a.valor
        ok = (a.sello.veredicto == "verificado" and _cerca(v["w0"], w0) and _cerca(v["Q"], Q)
              and _cerca(abs(v["K"]), K))
        det = (f"el análisis del circuito diseñado da ω₀={v['w0']}, Q={v['Q']}, |K|={abs(v['K'])}; "
               f"contraste MNA: {a.sello.detalle}")
    return _res(calc, "R2 = 2Q/(ω₀C), R1 = Q/(|K|ω₀C), R3 = Q/(ω₀C(2Q²−|K|))",
                {"R1": r1, "R2": r2, "R3": r3, "C1": C, "C2": C, "w0": w0, "Q": Q, "K": -K,
                 "analisis": v},
                f"f0={f0}, Q={q}, K={k}, C={c}", tr, ok, det, "Ω",
                hipotesis=("op-amp ideal", "C1 = C2", "valores ideales sin serie E"))


# ---------------------------------------------------------------------------
# Tow-Thomas
# ---------------------------------------------------------------------------


def calc_diseno_tow_thomas(f0: str, q: str, k: str, c: str, r4: str = "10 kohm"):
    """``Rg``, ``Rq``, ``R2 = R3`` del Tow-Thomas para ``f₀``, ``Q`` y ``|K_bp|``."""
    calc = CALC["CI-CALC-diseno-tow-thomas"]
    F0, Q, K, C, R4 = (_q(f0, "Hz", "f0"), _num(q, "Q"), _num(k, "K"), _q(c, "F", "C"),
                       _q(r4, "ohm", "R4"))
    for v, n in ((F0, "f0"), (Q, "Q"), (K, "|K|"), (C, "C"), (R4, "R4")):
        _positivo(v, n)
    tr = Traza()
    with con_precision():
        w0 = _w(F0)
        r23 = 1 / (w0 * C)
        rq = Q / (w0 * C)
        rg = rq / K
        tr.anade("R2 = R3", "ω₀² = 1/(R2·R3·C1·C2) con R2 = R3, C1 = C2", despues=f"R2 = R3 = 1/(ω₀C) = {r23} Ω",
                 motivo="se reparte ω₀ a partes iguales entre los dos integradores")
        tr.anade("Rq", "Q = Rq·C1·ω₀", despues=f"Rq = Q/(ω₀C) = {rq} Ω",
                 motivo="Rq fija el Q a la vez que la ganancia de banda")
        tr.anade("Rg", "K_bp = −Rq/Rg", despues=f"Rg = Rq/|K| = {rg} Ω",
                 motivo="la ganancia de la banda fija Rg")
        a = calc_biquad_estado(f"{rg} ohm", f"{rq} ohm", f"{r23} ohm", f"{r23} ohm",
                               f"{C} F", f"{C} F", f"{R4} ohm")
        v = a.valor
        ok = (a.sello.veredicto == "verificado" and _cerca(v["w0"], w0) and _cerca(v["Q"], Q)
              and _cerca(abs(v["K_bp"]), K))
        det = (f"el análisis del circuito diseñado da ω₀={v['w0']}, Q={v['Q']}, |K_bp|={abs(v['K_bp'])}; "
               f"contraste MNA: {a.sello.detalle}")
    return _res(calc, "R2 = R3 = 1/(ω₀C), Rq = Q/(ω₀C), Rg = Rq/|K|",
                {"Rg": rg, "Rq": rq, "R2": r23, "R3": r23, "C1": C, "C2": C, "R4": R4,
                 "w0": w0, "Q": Q, "K_bp": -K, "analisis": v},
                f"f0={f0}, Q={q}, K={k}, C={c}, R4={r4}", tr, ok, det, "Ω",
                hipotesis=("op-amp ideal", "C1 = C2, R2 = R3", "valores ideales sin serie E"))


# ---------------------------------------------------------------------------
# Notch Twin-T pasivo y activo
# ---------------------------------------------------------------------------


def circuito_twin_t_activo(r: Decimal, c: Decimal, k: Decimal, ra: Decimal) -> Circuit:
    """Twin-T cuyas ramas a masa (2C y R/2) vuelven a ``k·V_out``.

    ``k = 0`` es el pasivo (sin divisor). Para ``0 < k < 1``: seguidor en la
    salida del Twin-T (``out``), divisor ``Ra``–``Rb`` y seguidor hacia el nodo
    común ``x``; ``Rb = k·Ra/(1−k)``.
    """
    ci = Circuit("twin-t-activo")
    ci.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "in", "-": "0"},
                     parameters={"ac_mag": Quantity(Decimal(1), parse_unit("V")),
                                 "ac_phase": Decimal(0)}))
    ci.add(Component("R1", "R", _q_ohm(r), {"1": "in", "2": "n1"}))
    ci.add(Component("R2", "R", _q_ohm(r), {"1": "n1", "2": "p"}))
    x = "0" if k == 0 else "x"                 # k = 0: las ramas vuelven a masa (pasivo)
    ci.add(Component("C3", "C", _cap(2 * c), {"1": "n1", "2": x}))
    ci.add(Component("C1", "C", _cap(c), {"1": "in", "2": "n2"}))
    ci.add(Component("C2", "C", _cap(c), {"1": "n2", "2": "p"}))
    ci.add(Component("R3", "R", _q_ohm(r / 2), {"1": "n2", "2": x}))
    ci.add(Component("O1", "O", None, {"+": "p", "-": "out", "o": "out"}))
    if k != 0:
        rb = k * ra / (1 - k)
        ci.add(Component("R4", "R", _q_ohm(ra), {"1": "out", "2": "d"}))
        ci.add(Component("R5", "R", _q_ohm(rb), {"1": "d", "2": "0"}))
        ci.add(Component("O2", "O", None, {"+": "d", "-": "x", "o": "x"}))
    return ci


def _medida_notch(circ: Circuit, wn: Decimal, q: Decimal) -> tuple:
    """Segundo camino con ``solve_ac``: ``H(jω_n) ≈ 0`` y ``|H|`` en los dos cortes de ``Q``."""
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    try:
        def mod(w):
            s = solve_ac(circ, Quantity(w / (2 * decimal_pi()), parse_unit("Hz")))
            return magnitude(s.voltage_of("out"))
        a = 1 / (2 * q)
        from academic_core.domain.circuits.math.trig import decimal_sqrt
        raiz = decimal_sqrt(1 + a * a)
        # ancho de banda de rechazo: |H| = 1/√2 en wn·(√(1+a²) ± a)
        lo, hi = wn * (raiz - a), wn * (raiz + a)
        m_wn, m_lo, m_hi = mod(wn), mod(lo), mod(hi)
        corte = 1 / decimal_sqrt(Decimal(2))
        ok = (m_wn <= Decimal("1e-15") and abs(m_lo - corte) <= Decimal("1e-12")
              and abs(m_hi - corte) <= Decimal("1e-12"))
        return ok, (f"solve_ac: |H(ω_n)| = {m_wn}, |H| en los cortes = {m_lo}, {m_hi} "
                    f"(1/√2 = {corte})" if ok else
                    f"DIFIERE: |H(ω_n)| = {m_wn}, cortes {m_lo}, {m_hi}")
    except Exception as exc:  # pragma: no cover - defensa
        return False, f"el MNA no resolvió el circuito: {exc}"


def _verifica_notch(circ: Circuit, wn: Decimal, q: Decimal) -> tuple:
    """``H(s)`` exacta del circuito (``ω₀``, ``Q`` y cero) y contraste con ``solve_ac``.

    Los componentes diseñados son racionales truncados (``R = 1/(ω_n·C)`` es
    irracional), así que se compara con una tolerancia relativa ``_TOL`` y no
    por igualdad exacta.
    """
    from academic_core.domain.circuits.circuits.analisis_filtros import h_de_circuito
    num, den = h_de_circuito(circ, "out")
    dec = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
    if len(num) != 3 or len(den) != 3 or num[1] != 0:
        return False, f"H(s) no tiene la forma de un notch de 2.º orden: num={num}, den={den}", num, den
    a2, a1, a0, n2, n0 = dec(den[0]), dec(den[1]), dec(den[2]), dec(num[0]), dec(num[2])
    w0_h, q_h, cero_h = (a0 / a2).sqrt(), (a0 * a2).sqrt() / a1, (n0 / n2).sqrt()
    ok_h = _cerca(w0_h, wn) and _cerca(q_h, q) and _cerca(cero_h, wn)
    ok_ac, det_ac = _medida_notch(circ, wn, q)
    det = f"H(s) exacta del circuito: ω₀ = {w0_h}, Q = {q_h}, cero en {cero_h}; {det_ac}"
    return ok_h and ok_ac, (det if ok_h and ok_ac else "DIFIERE: " + det), num, den


def calc_diseno_notch_twin_t(fn: str, c: str):
    """Twin-T pasivo para la frecuencia de rechazo ``f_n`` con ``C`` elegido: ``R = 1/(ω_n·C)``."""
    calc = CALC["CI-CALC-diseno-notch"]
    Fn, C = _q(fn, "Hz", "fn"), _q(c, "F", "C")
    _positivo(Fn, "fn"), _positivo(C, "C")
    tr = Traza()
    with con_precision():
        wn = _w(Fn)
        r = _r_media_exacta(1 / (wn * C))
        tr.anade("R", "ω_n = 1/(RC)", despues=f"R = 1/(ω_n·C) = {r} Ω",
                 motivo="el rechazo total exige R/2 y 2C exactos y ω_n = 1/(RC)")
        tr.anade("Q", "Q = 1/4", despues="no se puede elegir",
                 motivo="en el Twin-T pasivo el Q está fijado por la topología; para otro Q "
                        "usa calc_diseno_notch_activo")
        from academic_core.domain.circuits.circuits.analisis_filtros import (
            circuito_twin_t,
        )
        ok, det, num, den = _verifica_notch(circuito_twin_t(r, C), wn, Decimal(1) / 4)
    return _res(calc, "R = 1/(ω_n·C), R/2 y 2C",
                {"R": r, "C": C, "R_mitad": r / 2, "C_doble": 2 * C, "wn": wn, "Q": Decimal(1) / 4,
                 "num": num, "den": den},
                f"fn={fn}, C={c}", tr, ok, det, "Ω",
                hipotesis=("componentes exactos", "salida sin carga", "Q = 1/4 fijo"))


def calc_diseno_notch_activo(fn: str, q: str, c: str, ra: str = "10 kohm"):
    """Twin-T activo: ``k = 1 − 1/(4Q)``, ``Rb = k·Ra/(1−k)`` y ``R = 1/(ω_n·C)``."""
    calc = CALC["CI-CALC-diseno-notch-activo"]
    Fn, Q, C, RA = _q(fn, "Hz", "fn"), _num(q, "Q"), _q(c, "F", "C"), _q(ra, "ohm", "Ra")
    for v, n in ((Fn, "fn"), (Q, "Q"), (C, "C"), (RA, "Ra")):
        _positivo(v, n)
    if Q < Decimal(1) / 4:
        raise EntradaInvalida(
            f"Q = {Q} < 1/4: el Twin-T activo con realimentación positiva solo da Q ≥ 1/4 "
            "(k ≥ 0); para Q menor haría falta k negativa, otra topología")
    tr = Traza()
    with con_precision():
        wn = _w(Fn)
        r = _r_media_exacta(1 / (wn * C))
        k = 1 - 1 / (4 * Q)
        tr.anade("H", "H = (s²+ω_n²)/(s²+4(1−k)ω_n·s+ω_n²)", despues="Q = 1/(4(1−k))",
                 motivo="la realimentación positiva k devuelve parte de la salida a las ramas a masa "
                        "y reduce el amortiguamiento")
        tr.anade("k", "k = 1 − 1/(4Q)", despues=f"k = {k}",
                 motivo="se despeja de Q = 1/(4(1−k)); Q → ∞ exige k → 1 (inestable en el límite)")
        if k == 0:
            rb = None
            tr.anade("Rb", "k = 0", despues="sin divisor: es el Twin-T pasivo",
                     motivo="con Q = 1/4 no hay realimentación")
        else:
            rb = k * RA / (1 - k)
            tr.anade("Rb", "k = Rb/(Ra+Rb) ⇒ Rb = k·Ra/(1−k)", despues=f"Rb = {rb} Ω",
                     motivo="el divisor fija k; los seguidores lo aíslan de la carga")
        circ = circuito_twin_t_activo(r, C, k, RA)
        ok, det, num, den = _verifica_notch(circ, wn, Q)
    return _res(calc, "R = 1/(ω_n·C), k = 1 − 1/(4Q), Rb = k·Ra/(1−k)",
                {"R": r, "R_mitad": r / 2, "C": C, "C_doble": 2 * C, "k": k, "Ra": RA, "Rb": rb,
                 "wn": wn, "Q": Q, "num": num, "den": den},
                f"fn={fn}, Q={q}, C={c}, Ra={ra}", tr, ok, det, "Ω",
                hipotesis=("op-amp ideal (dos seguidores)", "componentes exactos",
                           "Q ≥ 1/4", "valores ideales sin serie E"))


# ---------------------------------------------------------------------------
# Notch Fliege (dos op-amps)
# ---------------------------------------------------------------------------


def circuito_fliege(r1: Decimal, r2: Decimal, r3: Decimal, r4: Decimal, r5: Decimal, r6: Decimal,
                    c1: Decimal, c2: Decimal) -> Circuit:
    """El Fliege de la figura 21 de TI SLOA096 (y figura 4 de SLYT235).

    ``C1`` y ``R1`` de la entrada al nodo ``a`` (entrada no inversora de U1), ``R2`` de ``a`` a
    masa, ``R3`` de ``a`` a ``b`` (salida de U2), ``C2`` de ``b`` a ``d`` (las dos entradas
    inversoras), ``R4`` de ``d`` a la salida (salida de U1), y el divisor ``R5`` (salida → ``e``) y
    ``R6`` (``e`` → entrada) que lleva ``e`` a la entrada no inversora de U2. U1 y U2 son ``O1``
    y ``O2`` (la referencia debe empezar por el tipo).
    """
    ci = Circuit("fliege")
    uno = Quantity(Decimal(1), parse_unit("V"))
    ci.add(Component("V1", "V", uno, {"+": "in", "-": "0"},
                     parameters={"ac_mag": uno, "ac_phase": Decimal(0)}))
    ci.add(Component("C1", "C", _cap(c1), {"1": "in", "2": "a"}))
    ci.add(Component("R1", "R", _q_ohm(r1), {"1": "in", "2": "a"}))
    ci.add(Component("R2", "R", _q_ohm(r2), {"1": "a", "2": "0"}))
    ci.add(Component("R3", "R", _q_ohm(r3), {"1": "a", "2": "b"}))
    ci.add(Component("C2", "C", _cap(c2), {"1": "b", "2": "d"}))
    ci.add(Component("R4", "R", _q_ohm(r4), {"1": "d", "2": "out"}))
    ci.add(Component("R5", "R", _q_ohm(r5), {"1": "out", "2": "e"}))
    ci.add(Component("R6", "R", _q_ohm(r6), {"1": "e", "2": "in"}))
    ci.add(Component("O1", "O", None, {"+": "a", "-": "d", "o": "out"}))
    ci.add(Component("O2", "O", None, {"+": "e", "-": "d", "o": "b"}))
    return ci


def _fliege_coef(r1, r2, r3, r4, r5, r6, c1, c2) -> tuple:
    a2 = c1 * c2 * r1 * r2 * r3 * r4 * r6
    a0 = r1 * r2 * r5
    return ((a2, -c2 * r3 * r4 * (r1 * r5 - r2 * r6), a0),
            (a2, c2 * r3 * r4 * r6 * (r1 + r2), a0))


def _verifica_fliege(vals: tuple, w0: Decimal, prof: Decimal) -> tuple:
    """``H(s)`` exacta del circuito (coeficientes) y ``|H(jω₀)|`` del MNA de alterna."""
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    from academic_core.domain.circuits.circuits.analisis_filtros import h_de_circuito
    num_f, den_f = _fliege_coef(*vals)
    try:
        circ = circuito_fliege(*vals)
        num, den = h_de_circuito(circ, "out")
        dec = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
        num, den = [dec(x) for x in num], [dec(x) for x in den]
        if len(den) != 3 or len(num) != 3:
            return False, f"DIFIERE: H(s) no es de 2.º orden (num={num}, den={den})"
        k = den[0] / den_f[0]                      # normaliza: mismo cociente en todos los coeficientes
        ok_h = all(_cerca(den[i], k * den_f[i]) for i in range(3)) and all(
            (num_f[i] == 0 and abs(num[i]) <= _TOL * abs(num[0]) * max(_UNO_, w0) ** (2 - i))
            or (num_f[i] != 0 and _cerca(num[i], k * num_f[i])) for i in range(3))
        m = magnitude(solve_ac(circ, Quantity(w0 / (2 * decimal_pi()), parse_unit("Hz"))).voltage_of("out"))
        ok_ac = abs(m - prof) <= Decimal("1e-15") * max(_UNO_, prof)
        det = f"H(s) exacta del circuito: num = {num}, den = {den}; solve_ac: |H(jω₀)| = {m} (fórmula {prof})"
        return ok_h and ok_ac, det if ok_h and ok_ac else "DIFIERE: " + det
    except Exception as exc:  # noqa: BLE001 — el motor explica su error
        return False, f"el motor no resolvió el circuito: {exc}"


_UNO_ = Decimal(1)


def calc_fliege(r1: str, r2: str, r3: str, r4: str, c1: str, c2: str, r5: str = "1 kohm", r6: str = "1 kohm"):
    """Análisis del Fliege desde componentes: ``f₀``, ``Q`` y la profundidad del notch."""
    calc = CALC["CI-CALC-fliege"]
    vals = tuple(_positivo(_q(x, u, n), n) for x, u, n in
                 ((r1, "ohm", "R1"), (r2, "ohm", "R2"), (r3, "ohm", "R3"), (r4, "ohm", "R4"),
                  (r5, "ohm", "R5"), (r6, "ohm", "R6"), (c1, "F", "C1"), (c2, "F", "C2")))
    R1, R2, R3, R4, R5, R6, C1, C2 = vals
    tr = Traza()
    with con_precision():
        from academic_core.domain.circuits.math.trig import decimal_sqrt
        (_n2, n1, _n0), (a2, b1, a0) = _fliege_coef(*vals)
        w0 = decimal_sqrt(a0 / a2)
        q = decimal_sqrt(a0 * a2) / b1
        prof = abs(R1 * R5 - R2 * R6) / (R6 * (R1 + R2))
        prof_db = None if prof == 0 else 20 * prof.log10()
        f0 = w0 / (2 * decimal_pi())
        tr.anade("ω₀", "ω₀² = R5/(C1·C2·R3·R4·R6)", despues=f"f₀ = {f0} Hz",
                 motivo="el cero y los polos tienen el mismo ω₀: el desapareamiento de R3, R4, C1, C2 "
                        "mueve f₀ pero no la profundidad")
        tr.anade("Q", "Q = √(a₀a₂)/(C2R3R4R6(R1+R2))", despues=f"Q = {q}",
                 motivo="con R1 = R2 = R_Q y el resto iguales, Q = R_Q/(2R₀)")
        tr.anade("profundidad", "|H(jω₀)| = |R1R5 − R2R6|/(R6(R1+R2))",
                 despues=("notch perfecto (|H(jω₀)| = 0)" if prof == 0 else f"{prof_db} dB"),
                 motivo="solo el desequilibrio R1R5 ≠ R2R6 deja un término en s en el numerador")
        ok, det = _verifica_fliege(vals, w0, prof)
    return _res(calc, "ω₀² = R5/(C1C2R3R4R6), Q = √(a₀a₂)/b₁", {
        "f0": f0, "w0": w0, "Q": q, "H_w0": prof, "profundidad_dB": prof_db, "ganancia_dc": _UNO_,
        "num": _fliege_coef(*vals)[0], "den": (a2, b1, a0)},
        f"R1={r1}, R2={r2}, R3={r3}, R4={r4}, R5={r5}, R6={r6}, C1={c1}, C2={c2}", tr, ok, det, "Hz",
        hipotesis=("op-amps ideales", "componentes exactos"))


def calc_diseno_fliege(f0: str, q: str, c: str, r5: str = "1 kohm", serie: str | None = None):
    """``R₀ = 1/(2πf₀C₀)`` y ``R_Q = 2Q·R₀`` (TI SLOA096 ecs. 4–5); con ``serie``, redondeados a la serie E."""
    calc = CALC["CI-CALC-diseno-fliege"]
    F0, Q, C, R5 = _q(f0, "Hz", "f0"), _num(q, "Q"), _q(c, "F", "C"), _q(r5, "ohm", "R5")
    for v, n in ((F0, "f0"), (Q, "Q"), (C, "C"), (R5, "R5")):
        _positivo(v, n)
    tr = Traza()
    with con_precision():
        r0 = 1 / (_w(F0) * C)
        rq = 2 * Q * r0
        tr.anade("R₀", "f₀ = 1/(2πR₀C₀)", despues=f"R₀ = {r0} Ω", motivo="R3 = R4 = R₀ y C1 = C2 = C₀")
        tr.anade("R_Q", "R_Q = 2Q·R₀", despues=f"R_Q = {rq} Ω", motivo="R1 = R2 = R_Q fijan el Q sin mover f₀")
        if serie is not None:
            from fractions import Fraction

            from academic_core.domain.circuits.circuits.sintesis import valor_e
            fr = lambda x: Decimal(x.numerator) / Decimal(x.denominator)
            r0 = fr(valor_e(Fraction(r0), serie))
            rq = fr(valor_e(Fraction(rq), serie))
            tr.anade("serie", f"redondeo a {serie.upper()}", despues=f"R₀ = {r0} Ω, R_Q = {rq} Ω",
                     motivo="f₀ y Q se recalculan con los valores redondeados")
        a = calc_fliege(f"{rq} ohm", f"{rq} ohm", f"{r0} ohm", f"{r0} ohm", f"{C} F", f"{C} F",
                        f"{R5} ohm", f"{R5} ohm")
        v = a.valor
        ok = a.sello.veredicto == "verificado" and (serie is not None or (_cerca(v["w0"], _w(F0)) and _cerca(v["Q"], Q)))
        det = f"análisis del diseño: f₀ = {v['f0']} Hz, Q = {v['Q']}; {a.sello.detalle}"
    return _res(calc, "R₀ = 1/(2πf₀C₀), R_Q = 2Q·R₀",
                {"R0": r0, "RQ": rq, "C0": C, "R5": R5, "R6": R5, "f0": v["f0"], "Q": v["Q"], "analisis": v},
                f"f0={f0}, Q={q}, C={c}", tr, ok, det, "Ω",
                hipotesis=("op-amps ideales", "ganancia fija 1", "R5 = R6"))


__all__ = [
    "calc_diseno_fliege",
    "calc_diseno_mfb_pasabanda",
    "calc_fliege",
    "circuito_fliege",
    "calc_diseno_notch_activo",
    "calc_diseno_notch_twin_t",
    "calc_diseno_tow_thomas",
    "circuito_twin_t_activo",
]
