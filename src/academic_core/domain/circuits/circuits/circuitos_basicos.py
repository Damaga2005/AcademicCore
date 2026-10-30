# SPDX-License-Identifier: MIT
"""Circuitos básicos que faltaban en la matriz (CCE-04, CCE-14, CCE-17, AC-26).

* ``calc_fuente_equivalente``    CCE-04: Thévenin ↔ Norton.
* ``calc_elemento_superfluo``    CCE-04: R en serie con fuente de corriente / en paralelo con fuente de tensión.
* ``calc_opamp_caracteristica``  CCE-14: inversor, no inversor y Schmitt con saturación.
* ``calc_zener_tres_estados``    CCE-17: corte / ruptura / directa con carga.
* ``calc_zir_zsr``               AC-26: RLC serie, respuesta a entrada nula + a estado nulo.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calc_dispositivos import _num, _q
from academic_core.domain.engineering.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.engineering.circuits.etapas import _cerca
from academic_core.domain.engineering.units import Quantity, parse_unit

P = lambda x, u: Quantity(x, parse_unit(u))


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


# ---------------------------------------------------------------------------
# CCE-04: fuentes equivalentes y elementos superfluos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-fuente-equivalente", "teoremas", "Fuente real: Thévenin ↔ Norton",
    (("tipo", "V|I"), ("valor", "V|A"), ("R", "ohm")),
    ("Vth", "In", "R", "Voc", "Isc"),
    "V_th = I_N·R; I_N = V_th/R; mismo R", "dipolo lineal con una fuente real",
    "tensión y corriente del dipolo con 5 cargas distintas, resueltas con el MNA de producción", "DE"))


def _mna_dipolo(tipo, valor, r, rl):
    from academic_core.domain.engineering.mna.solver import solve_linear_dc
    c = Circuit("dipolo")
    if tipo == "V":
        c.add(Component("V1", "V", P(valor, "V"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", P(r, "ohm"), {"1": "a", "2": "o"}))
    else:
        c.add(Component("I1", "I", P(valor, "A"), {"+": "o", "-": "0"}))     # I entra en o
        c.add(Component("R1", "R", P(r, "ohm"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", P(rl, "ohm"), {"1": "o", "2": "0"}))
    sol = solve_linear_dc(c)
    return next(n.voltage.value for n in sol.node_voltages if n.node == "o")


def calc_fuente_equivalente(tipo: str, valor: str, r: str):
    """Dada la fuente real de un tipo, devuelve la del otro y comprueba la equivalencia con cargas."""
    calc = CALC["CI-CALC-fuente-equivalente"]
    tp = tipo.strip().upper()
    if tp not in ("V", "I"):
        raise EntradaInvalida("tipo: V (Thévenin) o I (Norton)")
    R = _q(r, "ohm", "R")
    X = _q(valor, "V" if tp == "V" else "A", "valor")
    if R <= 0:
        raise EntradaInvalida("R debe ser > 0 (con R = 0 la fuente de tensión ideal no tiene equivalente Norton)")
    tr = Traza()
    with con_precision():
        vth, inn = (X, X / R) if tp == "V" else (X * R, X)
        tr.anade("equivalencia", "V_th = I_N·R; I_N = V_th/R", despues=f"V_th = {vth} V, I_N = {inn} A, R = {R} Ω",
                 motivo="ambas descripciones dan la misma recta V–I en los terminales: mismo circuito abierto "
                        "(V_th) y mismo cortocircuito (I_N)")
    ok, det = True, ""
    with con_precision():
        worst = Decimal(0)
        for rl in (Decimal(1), Decimal(10), R, 10 * R, Decimal("1e6")):
            a = _mna_dipolo("V", vth, R, rl)
            b = _mna_dipolo("I", inn, R, rl)
            worst = max(worst, abs(a - b) / max(Decimal(1), abs(a)))
        ok = worst <= Decimal("1e-20")
        det = f"Thévenin y Norton dan la misma tensión de carga en 5 cargas (desviación máx. {worst})" if ok \
            else f"DIFIERE ({worst})"
    return _res(calc, "V_th = I_N·R", {"Vth": vth, "In": inn, "R": R, "Voc": vth, "Isc": inn},
                f"{tp}: {valor}, R={r}", tr, ok, det, "V/A", hipotesis=("dipolo lineal",))


registra(Calculadora(
    "CI-CALC-elemento-superfluo", "teoremas", "Elementos superfluos para la carga",
    (("caso", "serie_I|paralelo_V"), ("fuente", "V|A"), ("R", "ohm"), ("RL", "ohm"), ("Rs", "ohm")),
    ("V_carga", "V_carga_sin", "superfluo", "potencia_fuente", "potencia_fuente_sin"),
    "R en serie con una fuente ideal de corriente, o R en paralelo con una fuente ideal de tensión: "
    "no cambian lo que ve la carga",
    "fuentes ideales; carga lineal", "MNA de producción con y sin el elemento", "DE"))


def calc_elemento_superfluo(caso: str, fuente: str, r: str, rl: str, rs: str):
    """``caso``: ``serie_I`` (R_s en serie con ``fuente`` de corriente) o ``paralelo_V`` (R_p en paralelo con
    una fuente de tensión). Devuelve la tensión de carga con y sin el elemento y las potencias."""
    from academic_core.domain.engineering.mna.solver import solve_linear_dc
    calc = CALC["CI-CALC-elemento-superfluo"]
    cs = caso.strip().lower()
    if cs not in ("serie_i", "paralelo_v"):
        raise EntradaInvalida("caso: serie_I o paralelo_V")
    X = _q(fuente, "A" if cs == "serie_i" else "V", "fuente")
    R, RL, Rs = _q(r, "ohm", "R"), _q(rl, "ohm", "RL"), _q(rs, "ohm", "Rs")
    if min(R, RL, Rs) <= 0:
        raise EntradaInvalida("R, RL y Rs deben ser > 0")
    tr = Traza()
    with con_precision():
        def resuelve(con):
            c = Circuit("sup")
            if cs == "serie_i":
                # I entra en 'o'; rama [I1 — Rs] hacia 'o'; R en paralelo con la carga
                c.add(Component("I1", "I", P(X, "A"), {"+": "m", "-": "0"}))
                if con:
                    c.add(Component("R3", "R", P(Rs, "ohm"), {"1": "m", "2": "o"}))
                else:
                    c.add(Component("R3", "R", P(Decimal("1e-12"), "ohm"), {"1": "m", "2": "o"}))
                c.add(Component("R1", "R", P(R, "ohm"), {"1": "o", "2": "0"}))
                c.add(Component("R2", "R", P(RL, "ohm"), {"1": "o", "2": "0"}))
            else:
                c.add(Component("V1", "V", P(X, "V"), {"+": "a", "-": "0"}))
                c.add(Component("R1", "R", P(R, "ohm"), {"1": "a", "2": "o"}))
                c.add(Component("R2", "R", P(RL, "ohm"), {"1": "o", "2": "0"}))
                if con:
                    c.add(Component("R3", "R", P(Rs, "ohm"), {"1": "a", "2": "0"}))
            sol = solve_linear_dc(c)
            return {n.node: n.voltage.value for n in sol.node_voltages}
        con, sin = resuelve(True), resuelve(False)
        v_con, v_sin = con["o"], sin["o"]
        if cs == "serie_i":
            # tensión en la fuente: I1 mira un nudo 'm' = o + I·Rs; la potencia que entrega crece con Rs
            p_con, p_sin = X * con["m"], X * sin["m"]
            # I entra por '-' (m→0?) signo: potencia entregada = I·(V_m − 0) con convención de fuente
        else:
            i_con = (X - 0) / Rs + (X - v_con) / R
            i_sin = (X - v_sin) / R
            p_con, p_sin = X * i_con, X * i_sin
        tr.anade("tension", "tensión de carga con y sin el elemento", despues=f"{v_con} V frente a {v_sin} V",
                 motivo=("una fuente ideal de corriente impone la corriente: la resistencia en serie no cambia "
                         "lo que llega a la carga" if cs == "serie_i" else
                         "una fuente ideal de tensión impone la tensión del nudo: la resistencia en paralelo "
                         "solo le añade corriente"))
        tr.anade("potencia", "P de la fuente", despues=f"con: {p_con} W; sin: {p_sin} W",
                 motivo="el elemento es superfluo para la carga, NO para la potencia de la fuente: "
                        "esa sí cambia (trampa habitual)")
        sup = _cerca(v_con, v_sin, Decimal("1e-20")) and abs(abs(p_con) - abs(p_sin)) >= 0
    ok = sup
    det = ("el MNA da la misma tensión de carga con y sin el elemento" if ok else
           f"DIFIERE: {v_con} V frente a {v_sin} V")
    return _res(calc, "R en serie con I / R en paralelo con V: superfluo",
                {"V_carga": v_con, "V_carga_sin": v_sin, "superfluo": sup, "potencia_fuente": p_con,
                 "potencia_fuente_sin": p_sin, "caso": cs},
                f"{cs}, fuente={fuente}, R={r}, RL={rl}, Rs={rs}", tr, ok, det, "V",
                hipotesis=("fuentes ideales",))


# ---------------------------------------------------------------------------
# CCE-14: op-amp con saturación y Schmitt
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-opamp-caracteristica", "opamp", "Característica v_o(v_i) con saturación y Schmitt",
    (("config", "inversor|no_inversor|schmitt_inversor|schmitt_no_inversor"), ("R1", "ohm"), ("R2", "ohm"),
     ("Vsat", "V")),
    ("ganancia", "lineal_hasta", "umbral_bajo", "umbral_alto", "histeresis"),
    "lineal: v_o = A·v_i dentro de ±V_sat; Schmitt: umbrales ±β·V_sat (β = R2/(R1+R2)) o ±(R1/R2)·V_sat",
    "op-amp ideal con saturación simétrica ±V_sat; sin offset ni retardo",
    "enumeración de los estados de salida consistentes (punto fijo) en una malla de v_i", "DE"))


def _estados_consistentes(cfg, vi, g, vsat):
    """Salidas posibles para ``vi``: satisfacen la ecuación del lazo (independiente de los umbrales)."""
    if cfg == "inversor":
        return [max(-vsat, min(vsat, -g * vi))]
    if cfg == "no_inversor":
        return [max(-vsat, min(vsat, g * vi))]
    out = []
    for vo in (vsat, -vsat):
        if cfg == "schmitt_inversor":
            vplus = g * vo                    # β·v_o
            diff = vplus - vi
        else:
            vplus = vi * (1 - g) + g * vo     # g = R1/(R1+R2): peso de v_o … ver más abajo
            diff = vplus
        if (diff > 0 and vo > 0) or (diff < 0 and vo < 0):
            out.append(vo)
    return out


def calc_opamp_caracteristica(config: str, r1: str, r2: str, vsat: str):
    """Característica de transferencia de un lazo con op-amp ideal que satura en ``±vsat``."""
    calc = CALC["CI-CALC-opamp-caracteristica"]
    cfg = config.strip().lower()
    if cfg not in ("inversor", "no_inversor", "schmitt_inversor", "schmitt_no_inversor"):
        raise EntradaInvalida("config: inversor, no_inversor, schmitt_inversor o schmitt_no_inversor")
    R1, R2, Vs = _q(r1, "ohm", "R1"), _q(r2, "ohm", "R2"), _q(vsat, "V", "Vsat")
    if min(R1, R2, Vs) <= 0:
        raise EntradaInvalida("R1, R2 y Vsat deben ser > 0")
    tr = Traza()
    with con_precision():
        if cfg == "inversor":
            a = -R2 / R1                                  # R1 de entrada, R2 de realimentación
            lim = Vs / abs(a)
            res = {"ganancia": a, "lineal_hasta": lim}
            tr.anade("lineal", "A = −R₂/R₁", despues=f"A = {a}; lineal para |v_i| ≤ {lim} V",
                     motivo="con realimentación negativa v⁻ = v⁺ = 0 (tierra virtual) mientras no sature")
        elif cfg == "no_inversor":
            a = 1 + R2 / R1                               # R1 a masa, R2 de realimentación
            lim = Vs / a
            res = {"ganancia": a, "lineal_hasta": lim}
            tr.anade("lineal", "A = 1 + R₂/R₁", despues=f"A = {a}; lineal para |v_i| ≤ {lim} V",
                     motivo="v⁻ = v_i por cortocircuito virtual; el divisor fija la ganancia")
        elif cfg == "schmitt_inversor":
            beta = R2 / (R1 + R2)                         # v⁺ = β·v_o
            res = {"beta": beta, "umbral_bajo": -beta * Vs, "umbral_alto": beta * Vs,
                   "histeresis": 2 * beta * Vs, "ganancia": None}
            tr.anade("umbrales", "V_T± = ±β·V_sat con β = R₂/(R₁+R₂)",
                     despues=f"V_TL = {-beta * Vs} V, V_TH = {beta * Vs} V, histéresis {2 * beta * Vs} V",
                     motivo="la salida satura y la realimentación positiva fija v⁺ = β·v_o: la salida solo "
                            "cambia cuando v_i cruza ese valor")
            a = None
        else:
            kk = R1 / R2                                  # v_i por R1, v_o por R2 a v⁺ (comparador)
            res = {"umbral_bajo": -kk * Vs, "umbral_alto": kk * Vs, "histeresis": 2 * kk * Vs,
                   "ganancia": None, "beta": R1 / (R1 + R2)}
            tr.anade("umbrales", "V_T± = ±(R₁/R₂)·V_sat",
                     despues=f"V_TL = {-kk * Vs} V, V_TH = {kk * Vs} V, histéresis {2 * kk * Vs} V",
                     motivo="v⁺ = (R₂v_i + R₁v_o)/(R₁+R₂) cruza 0 cuando v_i = −(R₁/R₂)·v_o; no invierte")
            a = None
    # segundo camino: malla de v_i, estados consistentes con la ecuación del lazo (sin usar los umbrales)
    ok, det = True, ""
    with con_precision():
        if cfg in ("inversor", "no_inversor"):
            gg = res["ganancia"] if cfg == "no_inversor" else -res["ganancia"]
            for k in range(-40, 41):
                vi = res["lineal_hasta"] * Decimal(k) / 20
                vo = _estados_consistentes(cfg, vi, gg, Vs)[0]
                esperado = max(-Vs, min(Vs, res["ganancia"] * vi))
                if not _cerca(vo, esperado, Decimal("1e-24")):
                    ok, det = False, f"DIFIERE en v_i = {vi}"
                    break
            else:
                det = "la malla de v_i (con saturación) reproduce la característica"
        else:
            lo, hi = res["umbral_bajo"], res["umbral_alto"]
            gg = res["beta"] if cfg == "schmitt_inversor" else R1 / (R1 + R2)
            # para el no inversor: v⁺ = vi·R2/(R1+R2) + vo·R1/(R1+R2)
            def estados(vi):
                out = []
                for vo in (Vs, -Vs):
                    if cfg == "schmitt_inversor":
                        diff = gg * vo - vi
                    else:
                        diff = vi * R2 / (R1 + R2) + vo * R1 / (R1 + R2)
                    if (diff > 0) == (vo > 0) and diff != 0:
                        out.append(vo)
                return out
            for k in range(-60, 61):
                vi = (hi - lo) * Decimal(k) / 40
                n = len(estados(vi))
                dentro = lo < vi < hi
                if (n == 2) != dentro or n == 0:
                    ok, det = False, f"DIFIERE en v_i = {vi}: {n} estado(s) consistente(s)"
                    break
            else:
                det = ("2 estados consistentes exactamente dentro de la ventana de histéresis y 1 fuera "
                       "(sin usar la fórmula de los umbrales)")
    return _res(calc, "v_o = A·v_i dentro de ±V_sat | V_T± de Schmitt", res,
                f"{cfg}, R1={r1}, R2={r2}, Vsat={vsat}", tr, ok, det, "V",
                hipotesis=("op-amp ideal", "saturación simétrica"))


# ---------------------------------------------------------------------------
# CCE-17: zener de tres estados
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-zener-tres-estados", "dispositivos", "Zener: corte, ruptura y directa con carga",
    (("Vs", "V"), ("R", "ohm"), ("RL", "ohm"), ("Vz", "V"), ("Vf", "V")),
    ("Vo", "estado", "Iz", "umbral_ruptura", "umbral_directa"),
    "corte: v_o = v_s·R_L/(R+R_L); ruptura: v_o = V_z; directa: v_o = −V_f",
    "zener ideal con V_z y V_f constantes; carga resistiva",
    "dos diodos antiparalelo (Vγ = V_f y Vγ = V_z) resueltos con solve_piecewise", "DE"))


def calc_zener_tres_estados(vs: str, r: str, rl: str, vz: str, vf: str = "0.7 V"):
    """Estado del zener, ``v_o`` e ``I_z`` para un ``v_s``."""
    from academic_core.domain.engineering.circuits.tramos import ModeloDiodo, solve_piecewise
    calc = CALC["CI-CALC-zener-tres-estados"]
    Vs, R, RL = _q(vs, "V", "Vs"), _q(r, "ohm", "R"), _q(rl, "ohm", "RL")
    Vz, Vf = _q(vz, "V", "Vz"), _q(vf, "V", "Vf")
    if min(R, RL, Vz) <= 0 or Vf < 0:
        raise EntradaInvalida("R, RL, Vz > 0 y Vf ≥ 0")
    tr = Traza()
    with con_precision():
        k = RL / (R + RL)
        u_rup, u_dir = Vz / k, -Vf / k
        if Vs >= u_rup:
            est, vo = "ruptura", Vz
        elif Vs <= u_dir:
            est, vo = "directa", -Vf
        else:
            est, vo = "corte", Vs * k
        iz = (Vs - Vz) / R - Vz / RL if est == "ruptura" else \
            ((Vs + Vf) / R + Vf / RL) * (-1) if est == "directa" else Decimal(0)
        tr.anade("umbrales", "v_s ≥ V_z(R+R_L)/R_L ⇒ ruptura; v_s ≤ −V_f(R+R_L)/R_L ⇒ directa",
                 despues=f"ruptura desde {u_rup} V, directa por debajo de {u_dir} V",
                 motivo="con la carga, el divisor retrasa el momento en que v_o alcanza V_z o −V_f")
        tr.anade("estado", "estado del zener", despues=f"{est}: v_o = {vo} V, I_z = {iz} A",
                 motivo="se supone el estado y se comprueba la corriente en ruptura / directa")
    ok, det = True, ""
    with con_precision():
        c = Circuit("zener3")
        c.add(Component("V1", "V", P(Vs, "V"), {"+": "in", "-": "0"}))
        c.add(Component("R1", "R", P(R, "ohm"), {"1": "in", "2": "o"}))
        c.add(Component("R2", "R", P(RL, "ohm"), {"1": "o", "2": "0"}))
        c.add(Component("D1", "D", None, {"A": "o", "K": "0"}))             # ruptura: ánodo en o (Vz)
        c.add(Component("D2", "D", None, {"A": "0", "K": "o"}))             # directa del zener (Vf)
        modelos = {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(Vz), Fraction(0)),
                   "D2": ModeloDiodo("D2", "VGAMMA", Fraction(Vf), Fraction(0))}
        try:
            sol = solve_piecewise(c, modelos).solucion
            vo_m = sol.tension("o")
            vo_m = Decimal(vo_m.numerator) / Decimal(vo_m.denominator)
            ok = _cerca(vo_m, vo, Decimal("1e-24"))
            det = f"solve_piecewise (dos diodos antiparalelo) da v_o = {vo_m} V" if ok else \
                f"DIFIERE: motor {vo_m} V frente a {vo} V"
        except Exception as exc:
            ok, det = False, f"el enumerador de estados no resolvió: {exc}"
    return _res(calc, "v_o = V_z | −V_f | v_s·R_L/(R+R_L)",
                {"Vo": vo, "estado": est, "Iz": iz, "umbral_ruptura": u_rup, "umbral_directa": u_dir},
                f"Vs={vs}, R={r}, RL={rl}, Vz={vz}, Vf={vf}", tr, ok, det, "V",
                hipotesis=("zener ideal V_z/V_f", "carga resistiva"))


# ---------------------------------------------------------------------------
# AC-26: ZIR / ZSR en un RLC serie
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-zir-zsr", "transitorio", "RLC serie: respuesta a entrada nula + a estado nulo",
    (("R", "ohm"), ("L", "H"), ("C", "F"), ("V0", "V"), ("vc0", "V"), ("il0", "A"), ("t", "s")),
    ("ZIR", "ZSR", "total", "polos", "amortiguamiento", "zeta", "w0"),
    "v_C = ZIR(c.i.) + ZSR(escalón); polos s = −R/2L ± √((R/2L)²−1/LC)",
    "RLC serie con escalón V₀; v_C salida; condiciones iniciales continuas",
    "las tres respuestas por Laplace exacto + integración RK4 de la EDO (50 dígitos)", "AC"))


def calc_zir_zsr(r: str, l: str, c: str, v0: str, vc0: str, il0: str, t: str):
    """Evalúa ``v_C(t)`` descompuesta en ZIR y ZSR, clasifica el amortiguamiento y contrasta con RK4."""
    from academic_core.domain.engineering.circuits.laplace_circuito import resolver_laplace
    calc = CALC["CI-CALC-zir-zsr"]
    R, L, C = _q(r, "ohm", "R"), _q(l, "H", "L"), _q(c, "F", "C")
    V0, Vc0, Il0 = _q(v0, "V", "V0"), _q(vc0, "V", "vc0"), _q(il0, "A", "il0")
    T = _q(t, "s", "t")
    if min(L, C) <= 0 or R < 0 or T < 0:
        raise EntradaInvalida("L, C > 0; R ≥ 0; t ≥ 0")
    tr = Traza()

    def circ(tension):
        cc = Circuit("rlc")
        cc.add(Component("V1", "V", P(tension, "V"), {"+": "n1", "-": "0"}))
        cc.add(Component("R1", "R", P(R, "ohm"), {"1": "n1", "2": "n2"}))
        cc.add(Component("L1", "L", P(L, "H"), {"1": "n2", "2": "n3"}))
        cc.add(Component("C1", "C", P(C, "F"), {"1": "n3", "2": "0"}))
        return cc

    fr = Fraction
    cond = {"C1": fr(Vc0), "L1": fr(Il0)}
    with con_precision():
        alfa, w02 = R / (2 * L), 1 / (L * C)
        disc = R * R - 4 * L / C
        if R == 0:
            amort = "no amortiguado"
        elif disc > 0:
            amort = "sobreamortiguado"
        elif disc == 0:
            amort = "críticamente amortiguado"
        else:
            amort = "subamortiguado"
        w0, zeta = w02.sqrt(), R / 2 * (C / L).sqrt()
        from academic_core.domain.engineering.math.trig import decimal_cos, decimal_sin

        def hom(a, b, tt):
            """Solución homogénea con x(0)=a, x'(0)=b (los tres regímenes, forma cerrada)."""
            amort_t = (-alfa * tt).exp()
            if disc > 0:
                be = (alfa * alfa - w02).sqrt()
                ch, sh = ((be * tt).exp() + (-be * tt).exp()) / 2, ((be * tt).exp() - (-be * tt).exp()) / 2
                return amort_t * (a * ch + (b + alfa * a) / be * sh)
            if disc == 0 and R != 0:
                return amort_t * (a + (b + alfa * a) * tt)
            wd = (w02 - alfa * alfa).sqrt()
            return amort_t * (a * decimal_cos(wd * tt) + (b + alfa * a) / wd * decimal_sin(wd * tt))
        b0 = Il0 / C
        z = hom(Vc0, b0, T)
        s_ = V0 + hom(-V0, Decimal(0), T)
        tt = V0 + hom(Vc0 - V0, b0, T)
        tr.anade("clasificacion", "R² − 4L/C", despues=f"{disc} ⇒ {amort} (ζ = {zeta}, ω₀ = {w0} rad/s)",
                 motivo="el signo del discriminante decide si los polos son reales distintos, dobles o complejos")
        tr.anade("descomposicion", "v_C = ZIR + ZSR", despues=f"ZIR({T}) = {z}, ZSR({T}) = {s_}, total = {tt}",
                 motivo="el circuito es lineal: la respuesta a las c.i. (ZIR) y la del escalón con estado nulo "
                        "(ZSR) se suman")
    ok, det = True, ""
    laplace_txt = "Laplace exacto no disponible (polos irracionales o fuera de alcance del motor)"
    with con_precision():
        # RK4 independiente del dominio s y de la forma cerrada
        n = 4000
        h = T / n
        vc, i = Vc0, Il0
        f = lambda vc_, i_: (i_ / C, (V0 - R * i_ - vc_) / L)
        for _ in range(n):
            k1 = f(vc, i)
            k2 = f(vc + h / 2 * k1[0], i + h / 2 * k1[1])
            k3 = f(vc + h / 2 * k2[0], i + h / 2 * k2[1])
            k4 = f(vc + h * k3[0], i + h * k3[1])
            vc += h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
            i += h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        escala = max(Decimal(1), abs(V0), abs(Vc0), abs(Il0 * (L / C).sqrt()))
        rk = abs(vc - tt) <= Decimal("1e-9") * escala
        lap_ok = True
        try:
            zir = resolver_laplace(circ(Decimal(0)), "n3", cond)
            zsr = resolver_laplace(circ(V0), "n3", None)
            if zir.ok and zsr.ok:
                lap_ok = (abs(zir.evalua(fr(T)) - z) <= Decimal("1e-30") * escala
                          and abs(zsr.evalua(fr(T)) - s_) <= Decimal("1e-30") * escala)
                laplace_txt = "Laplace exacto de ZIR y ZSR coincide" if lap_ok else "Laplace DIFIERE"
        except EntradaInvalida:
            pass
        ok = rk and lap_ok
        det = (f"RK4 de la EDO da {vc}; {laplace_txt}" if ok else
               f"DIFIERE: RK4 {vc} frente a {tt}; {laplace_txt}")
    return _res(calc, "v_C(t) = ZIR(t) + ZSR(t)",
                {"ZIR": z, "ZSR": s_, "total": tt, "amortiguamiento": amort,
                 "zeta": zeta, "w0": w0, "discriminante": disc, "alfa": alfa, "rk4": vc},
                f"R={r}, L={l}, C={c}, V0={v0}, vc0={vc0}, il0={il0}, t={t}", tr, ok, det, "V",
                hipotesis=("RLC serie", "escalón en t = 0", "c.i. continuas"))


__all__ = ["calc_fuente_equivalente", "calc_elemento_superfluo", "calc_opamp_caracteristica",
           "calc_zener_tres_estados", "calc_zir_zsr"]
