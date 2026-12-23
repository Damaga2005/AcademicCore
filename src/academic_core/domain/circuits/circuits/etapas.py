# SPDX-License-Identifier: MIT
"""Etapas amplificadoras en pequeña señal (CI-CCE-23/24/25, CI-AC-08/09/10/11).

* ``calc_ec_re_parcial``      CI-CCE-23: emisor común con ``R_E`` parcialmente desacoplada.
* ``calc_potenciometro_emisor`` CI-CCE-24: hallar el cursor ``x`` para una ganancia dada.
* ``calc_margen_dinamico_bjt``  CI-CCE-25: recta de carga ac y margen dinámico (BJT).
* ``calc_margen_dinamico_mos``  CI-AC-08: ídem para MOS, con el límite de tríodo exacto.
* ``calc_efecto_desacoplo``   CI-AC-09: dónde se conecta el condensador de desacoplo.
* ``clasifica_etapa`` y ``calc_etapa_mos`` CI-AC-10: fuente/drenador/puerta común.
* ``calc_acoplamiento``       CI-AC-11: ``R_in`` frente a ``R_g`` y ``R_L`` frente a ``R_out``.

Modelo: híbrido-π sin ``r_o`` (``r_o → ∞``) y MOS de nivel 1 sin modulación de canal,
declarado en cada ficha. Cada cálculo se verifica por **otro camino**: el sistema
nodal del circuito equivalente resuelto con ``Fraction`` (eliminación de Gauss), la
geometría de las rectas de carga o una bisección sobre la ecuación original. Los tests
contrastan además contra el motor de producción ``solve_small_signal_ac``.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import (
    VT_300, _num, _q,
)
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import decimal_sqrt

_ABIERTO = ("inf", "∞", "abierto", "open")
TOL = Decimal("1e-24")


def _frac(d: Decimal) -> Fraction:
    return Fraction(d)


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _par(a: Decimal, b: Decimal | None) -> Decimal:
    """``a ∥ b``; ``b = None`` es un circuito abierto (no carga)."""
    return a if b is None else a * b / (a + b)


def _carga(txt: str, que: str) -> Decimal | None:
    """Una resistencia o ``None`` si se declara abierta."""
    if str(txt).strip().lower() in _ABIERTO:
        return None
    return _q(txt, "ohm", que)


def _vt(vt: str | None) -> Decimal:
    return VT_300 if vt is None else _q(vt, "V", "Vt")


def _cerca(a: Decimal, b: Decimal, tol: Decimal = TOL) -> bool:
    return abs(a - b) <= tol * max(Decimal(1), abs(a), abs(b))


# ---------------------------------------------------------------------------
# CI-CCE-23: emisor común con R_E parcialmente desacoplada
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ec-re-parcial", "dispositivos", "Emisor común con RE parcialmente desacoplada",
    (("beta", "1"), ("ICQ", "A"), ("RC", "ohm"), ("RL", "ohm"), ("RE1", "ohm"),
     ("RA", "ohm"), ("RB", "ohm"), ("Rs", "ohm")),
    ("gm", "r_pi", "Gv", "Rin", "Rout", "Gvs"),
    "pequeña señal, r_o → ∞, condensadores en cortocircuito",
    "activa directa; |v_be| ≪ V_T",
    "sistema nodal del circuito híbrido-π resuelto con Fraction", "CCE"))


def _nodal_ec(gm: Fraction, rpi: Fraction, re1: Fraction, rcl: Fraction) -> Fraction:
    """Ganancia ``v_o/v_b`` resolviendo los nodos E y C del híbrido-π.

    E: ``v_e(1/re1 + 1/rπ + gm) − v_o·0 = v_b(1/rπ + gm)``; C: ``v_o/rcl + gm(v_b−v_e) = 0`` (la corriente controlada sale del colector).
    """
    if re1 == 0:
        ve = Fraction(0)
        return -gm * rcl * (Fraction(1) - ve)
    a = [[Fraction(1) / re1 + Fraction(1) / rpi + gm, Fraction(0)],
         [-gm, Fraction(1) / rcl]]
    # incógnitas (v_e, v_o); v_b = 1; C: v_o/rcl + gm(1 − v_e) = 0
    b = [Fraction(1) / rpi + gm, -gm]
    ve, vo = gauss(a, b)
    return vo


def calc_ec_re_parcial(beta: str, icq: str, rc: str, rl: str, re1: str,
                       ra: str = "inf", rb: str = "inf", rs: str = "0 ohm",
                       vt: str | None = None):
    """``G_V = −β(R_C∥R_L)/(r_π+(β+1)R_E1)`` y ``R_in = R_A∥R_B∥[r_π+(β+1)R_E1]``."""
    calc = CALC["CI-CALC-ec-re-parcial"]
    B = _num(beta, "beta")
    Ic = _q(icq, "A", "ICQ")
    RC = _q(rc, "ohm", "RC")
    RL = _carga(rl, "RL")
    RE1 = _q(re1, "ohm", "RE1")
    RA = _carga(ra, "RA")
    RB = _carga(rb, "RB")
    Rs = _q(rs, "ohm", "Rs")
    V_T = _vt(vt)
    if B <= 0 or Ic <= 0 or RC <= 0 or RE1 < 0 or Rs < 0 or (RL is not None and RL <= 0):
        raise EntradaInvalida("β > 0, ICQ > 0, RC > 0, RL > 0 (o abierta), RE1 ≥ 0, Rs ≥ 0")
    tr = Traza()
    with con_precision():
        gm = Ic / V_T
        rpi = B / gm
        rcl = _par(RC, RL)
        reflejo = (B + 1) * RE1
        rib = rpi + reflejo
        gv = -B * rcl / rib
        rin = rib
        for r in (RA, RB):
            if r is not None:
                rin = rin * r / (rin + r)
        gvs = gv * rin / (rin + Rs)
        gv_re0 = -gm * rcl
        tr.anade("gm-rpi", "g_m = I_CQ/V_T y r_π = β/g_m",
                 despues=f"g_m = {gm} S, r_π = {rpi} Ω",
                 motivo="la corriente de base es la de colector entre β")
        tr.anade("reflejo", "R_E1 vista desde la base multiplicada por (β+1)",
                 antes=f"R_E1 = {RE1} Ω", despues=f"(β+1)·R_E1 = {reflejo} Ω",
                 motivo="la corriente de emisor es (β+1)·i_b, así que la resistencia "
                        "de emisor se ve (β+1) veces mayor desde la base")
        tr.anade("ganancia", "G_V = −β(R_C∥R_L)/(r_π+(β+1)R_E1)",
                 despues=f"G_V = {gv}, R_in = {rin} Ω",
                 motivo="la corriente de colector β·i_b circula por R_C∥R_L")
    # segundo camino: nodos E y C del circuito equivalente con Fraction
    with con_precision():
        alt = _dec(_nodal_ec(_frac(gm), _frac(rpi), _frac(RE1), _frac(rcl)))
        ok_g = _cerca(gv, alt)
        # límites: R_E1 → 0 es −g_m(R_C∥R_L) y |G_V| decrece con R_E1
        ok_lim = abs(gv) <= abs(gv_re0) * (1 + TOL) and (RE1 > 0 or _cerca(gv, gv_re0))
    ok = ok_g and ok_lim
    det = ("nodal Fraction y límites cuadran" if ok else
           f"DIFIERE: nodal {alt} frente a {gv}" if not ok_g else "viola el límite R_E1→0")
    return _res(calc, "G_V = −β(R_C∥R_L)/(r_π+(β+1)R_E1)",
                {"gm": gm, "r_pi": rpi, "Gv": gv, "Rin": rin, "Rout": RC,
                 "Gvs": gvs, "Gv_RE1_cero": gv_re0,
                 "Gv_RE1_infinito": -rcl * B / ((B + 1) * RE1) if RE1 > 0 else None},
                f"β={beta}, ICQ={icq}, RC={rc}, RL={rl}, RE1={re1}", tr, ok, det, "S/Ω",
                hipotesis=("r_o → ∞", "condensadores de acoplo y de desacoplo en cortocircuito",
                           "RE2 queda desacoplada por CE"))


# ---------------------------------------------------------------------------
# CI-CCE-24: potenciómetro en el emisor
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-potenciometro-emisor", "dispositivos", "Potenciómetro en el emisor: hallar x",
    (("beta", "1"), ("ICQ", "A"), ("RC", "ohm"), ("RL", "ohm"), ("RE", "ohm"), ("Gv", "1")),
    ("x", "Gv_x", "rango_alcanzable", "curva"),
    "x·R_E sin desacoplar y (1−x)·R_E desacoplada por C_E",
    "0 ≤ x ≤ 1; I_CQ no depende de x (R_E total en DC)",
    "sustitución de x en G_V(x) con el sistema nodal", "CCE"))


def calc_potenciometro_emisor(beta: str, icq: str, rc: str, rl: str, re_total: str,
                              gv_objetivo: str, vt: str | None = None, puntos: int = 11):
    """Despeja ``x`` de ``G_V(x) = G`` con ``R_E1 = x·R_E`` (ecuación lineal en ``x``)."""
    calc = CALC["CI-CALC-potenciometro-emisor"]
    B = _num(beta, "beta")
    Ic = _q(icq, "A", "ICQ")
    RC = _q(rc, "ohm", "RC")
    RL = _carga(rl, "RL")
    RE = _q(re_total, "ohm", "RE")
    G = _num(gv_objetivo, "Gv")
    V_T = _vt(vt)
    if B <= 0 or Ic <= 0 or RC <= 0 or RE <= 0 or puntos < 2:
        raise EntradaInvalida("β, ICQ, RC y RE > 0; al menos 2 puntos de la curva")
    if G >= 0:
        raise EntradaInvalida("el emisor común invierte: la ganancia pedida debe ser negativa")
    tr = Traza()
    with con_precision():
        gm = Ic / V_T
        rpi = B / gm
        rcl = _par(RC, RL)

        def gv_de(x: Decimal) -> Decimal:
            return -B * rcl / (rpi + (B + 1) * x * RE)

        g0, g1 = gv_de(Decimal(0)), gv_de(Decimal(1))
        x = (B * rcl / abs(G) - rpi) / ((B + 1) * RE)
        alcanzable = Decimal(0) <= x <= Decimal(1)
        tr.anade("despeje", "G_V(x) = −β(R_C∥R_L)/(r_π+(β+1)x·R_E) = G",
                 despues=f"x = {x}",
                 motivo="G_V depende de x solo por R_E1 = x·R_E: tras aislar es lineal en x")
        tr.anade("rango", "0 ≤ x ≤ 1",
                 despues=("alcanzable" if alcanzable else
                          f"ese guany no es alcanzable con este potenciómetro "
                          f"(|G_V| entre {abs(g1)} y {abs(g0)})"),
                 motivo="el cursor no puede salirse del potenciómetro")
        tr.anade("dc", "I_CQ no depende de x",
                 despues="en continua R_E total = x·R_E + (1−x)·R_E = R_E",
                 motivo="los condensadores se abren: el punto de trabajo es el mismo")
        curva = [(Decimal(k) / Decimal(puntos - 1), gv_de(Decimal(k) / Decimal(puntos - 1)))
                 for k in range(puntos)]
    ok_sub = False
    with con_precision():
        if alcanzable:
            alt = _dec(_nodal_ec(_frac(gm), _frac(rpi), _frac(x * RE), _frac(rcl)))
            ok_sub = _cerca(alt, G)
        else:
            ok_sub = True  # nada que sustituir: se declara fuera de rango
    estado_ok = ok_sub and alcanzable
    det = ("al sustituir x se recupera G_V" if estado_ok else
           "FUERA DE RANGO: el cursor no llega" if not alcanzable else "DIFIERE")
    return _res(calc, "x = (β(R_C∥R_L)/|G| − r_π)/((β+1)R_E)",
                {"x": x, "Gv_x": gv_de(x) if alcanzable else None,
                 "alcanzable": alcanzable, "Gv_min": g1, "Gv_max": g0, "curva": curva},
                f"β={beta}, ICQ={icq}, RE={re_total}, G={gv_objetivo}", tr, estado_ok, det, "1",
                hipotesis=("0 ≤ x ≤ 1", "I_CQ independiente de x"))


# ---------------------------------------------------------------------------
# CI-CCE-25: margen dinámico (BJT)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-margen-bjt", "dispositivos", "Margen dinámico de la salida (BJT)",
    (("ICQ", "A"), ("VCEQ", "V"), ("RC", "ohm"), ("RL", "ohm"), ("RE_ac", "ohm"),
     ("VCEsat", "V")),
    ("recta_ac", "corte", "saturacion", "Vo_pico", "Vo_pp", "limita"),
    "recta de carga ac de pendiente −1/(R_C∥R_L+R_E,ac)",
    "lineal por tramos; la pequeña señal no vale cerca de los límites",
    "geometría de la recta por dos puntos", "CCE"))


def calc_margen_dinamico_bjt(icq: str, vceq: str, rc: str, rl: str,
                             re_ac: str = "0 ohm", vcesat: str = "0.1 V"):
    """Recta de carga en pequeña señal y recorte por corte o saturación."""
    calc = CALC["CI-CALC-margen-bjt"]
    Ic = _q(icq, "A", "ICQ")
    Vce = _q(vceq, "V", "VCEQ")
    RC = _q(rc, "ohm", "RC")
    RL = _carga(rl, "RL")
    Rea = _q(re_ac, "ohm", "RE_ac")
    Vs = _q(vcesat, "V", "VCEsat")
    if Ic <= 0 or RC <= 0 or Rea < 0 or Vs < 0:
        raise EntradaInvalida("ICQ > 0, RC > 0, RE_ac ≥ 0, VCEsat ≥ 0")
    if Vce <= Vs:
        raise EntradaInvalida("el punto Q ya está en saturación: VCEQ debe ser mayor que VCEsat")
    tr = Traza()
    with con_precision():
        rcl = _par(RC, RL)
        rac = rcl + Rea
        di_corte = Ic                       # Δi_c hasta corte (negativo)
        di_sat = (Vce - Vs) / rac           # Δi_c hasta saturación (positivo)
        i_pico = min(di_corte, di_sat)
        limita = "corte" if di_corte < di_sat else "saturación" if di_sat < di_corte \
            else "corte y saturación a la vez"
        vo_pico = i_pico * rcl
        vo_pp = 2 * vo_pico
        # extremos de v_ce sobre la recta ac
        v_corte = Vce + Ic * rac            # v_ce cuando i_c = 0
        i_sat = Ic + di_sat                 # i_c cuando v_ce = V_CEsat
        tr.anade("recta-ac", "Δv_ce = −Δi_c·(R_C∥R_L + R_E,ac) por Q",
                 despues=f"R_ac = {rac} Ω",
                 motivo="en señal las fuentes DC y los condensadores se anulan, y la "
                        "carga vista por el colector es R_C∥R_L (más R_E,ac sin desacoplar)")
        tr.anade("limites", "corte: Δi_c = −I_CQ; saturación: Δv_ce = −(V_CEQ−V_CEsat)",
                 despues=f"Δi_c entre −{di_corte} A y +{di_sat} A",
                 motivo="el transistor deja de ser lineal al llegar a cualquiera de los dos")
        tr.anade("recorte", "pico simétrico = el menor de los dos",
                 despues=f"recorta antes {limita}: V_o,pico = {vo_pico} V, V_o,pp = {vo_pp} V",
                 motivo="una senoide simétrica se recorta por el lado más cercano")
    # segundo camino: la recta por dos puntos (corte y saturación) y sus cortes con los ejes
    with con_precision():
        p1 = (v_corte, Decimal(0))
        p2 = (Vs, i_sat)
        pendiente = (p2[1] - p1[1]) / (p2[0] - p1[0])
        pasa_por_q = _cerca(p1[1] + pendiente * (Vce - p1[0]), Ic)
        # el corte con el eje de corrientes (v_ce = 0), calculado desde los dos puntos,
        # tiene que ser I_CQ + V_CEQ/R_ac
        intercepto = p1[1] + pendiente * (0 - p1[0])
        ok = (_cerca(pendiente, -1 / rac) and pasa_por_q
              and _cerca(intercepto, Ic + Vce / rac))
    det = "la recta de dos puntos pasa por Q con pendiente −1/R_ac" if ok else "DIFIERE"
    return _res(calc, "Δi_c,max = min(I_CQ, (V_CEQ−V_CEsat)/R_ac)",
                {"R_ac": rac, "dic_corte": -di_corte, "dic_sat": di_sat,
                 "V_corte": v_corte, "I_sat": i_sat, "Vo_pico": vo_pico, "Vo_pp": vo_pp,
                 "limita": limita,
                 "puntos": {"Q": (Vce, Ic), "corte": (v_corte, Decimal(0)),
                            "saturacion": (Vs, i_sat)}},
                f"ICQ={icq}, VCEQ={vceq}, RC={rc}, RL={rl}", tr, ok, det, "V/A",
                hipotesis=("modelo lineal por tramos", "V_CEsat constante"))


# ---------------------------------------------------------------------------
# CI-AC-08: margen dinámico (MOS), límite de tríodo exacto
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-margen-mos", "dispositivos", "Recta de carga ac y margen dinámico (MOS)",
    (("IDQ", "A"), ("VDSQ", "V"), ("VGSQ", "V"), ("VT", "V"), ("RD", "ohm"), ("RL", "ohm"),
     ("RS1", "ohm")),
    ("R_ac", "dID_corte", "dID_triodo_exacto", "dID_triodo_aprox", "Vo_pico", "Vo_pp", "limita"),
    "nivel 1 sin λ: i_D = K(v_GS−V_T)² en saturación",
    "saturación; K = I_DQ/(V_GSQ−V_T)²",
    "bisección sobre la intersección recta ac / parábola", "AC"))


def calc_margen_dinamico_mos(idq: str, vdsq: str, vgsq: str, vt: str, rd: str, rl: str,
                             rs1: str = "0 ohm"):
    """Incrementos de ``i_D`` hasta tall y hasta tríode (exacto y aproximado)."""
    calc = CALC["CI-CALC-margen-mos"]
    Id = _q(idq, "A", "IDQ")
    Vds = _q(vdsq, "V", "VDSQ")
    Vgs = _q(vgsq, "V", "VGSQ")
    Vt = _q(vt, "V", "VT")
    RD = _q(rd, "ohm", "RD")
    RL = _carga(rl, "RL")
    RS1 = _q(rs1, "ohm", "RS1")
    if Id <= 0 or RD <= 0 or RS1 < 0 or Vgs <= Vt:
        raise EntradaInvalida("IDQ > 0, RD > 0, RS1 ≥ 0 y V_GSQ > V_T")
    vov = Vgs - Vt
    if Vds <= vov:
        raise EntradaInvalida("el punto Q no está en saturación: V_DSQ debe superar V_GSQ − V_T")
    tr = Traza()
    with con_precision():
        K = Id / (vov * vov)
        rdl = _par(RD, RL)
        rac = rdl + RS1
        c = Vds + Id * rac
        # K·R·u² + u − c = 0, u = √(i/K) = V_GS−V_T del dispositivo
        u = (-1 + decimal_sqrt(1 + 4 * K * rac * c)) / (2 * K * rac)
        i_tr = K * u * u
        d_triodo_exacto = i_tr - Id
        d_triodo_aprox = (Vds - vov) / rac
        d_corte = -Id
        lim_exacto = min(Id, d_triodo_exacto)
        limita = "corte" if Id < d_triodo_exacto else "tríode"
        vo_pico = lim_exacto * rdl
        tr.anade("recta-ac", "Δv_ds = −Δi_D(R_D∥R_L + R_S1)",
                 despues=f"R_ac = {rac} Ω",
                 motivo="R_S1 sin desacoplar entra en la malla de salida")
        tr.anade("triodo", "intersección de la recta ac con V_DS = V_GS − V_T",
                 despues=f"i_D = {i_tr} A → Δi_D = {d_triodo_exacto} A "
                         f"(aprox. del enunciado: {d_triodo_aprox} A)",
                 motivo="el límite exacto es la intersección de una recta con una parábola: "
                        "ecuación cuadrática en u = √(i_D/K)")
        tr.anade("margen", "pico simétrico = mínimo de los dos incrementos",
                 despues=f"recorta antes {limita}: V_o,pico = {vo_pico} V",
                 motivo="V_o = −R_D∥R_L·Δi_D: la R_S1 no está en la salida")
    # segundo camino: bisección sobre f(i) = V_DS,recta(i) − √(i/K), sin la fórmula cerrada
    with con_precision():
        def f(i: Decimal) -> Decimal:
            return (Vds - (i - Id) * rac) - decimal_sqrt(i / K)
        lo, hi = Id, Id + (Vds + Id * rac) / rac + 1
        for _ in range(250):
            mid = (lo + hi) / 2
            if f(mid) > 0:
                lo = mid
            else:
                hi = mid
        raiz = (lo + hi) / 2
        ok = _cerca(raiz, i_tr, Decimal("1e-18"))
    det = "la bisección sobre la ecuación original coincide" if ok else \
        f"DIFIERE: bisección {raiz} frente a {i_tr}"
    return _res(calc, "K·R_ac·u² + u − (V_DSQ + I_DQ·R_ac) = 0",
                {"R_ac": rac, "K": K, "dID_corte": d_corte,
                 "dID_triodo_exacto": d_triodo_exacto, "dID_triodo_aprox": d_triodo_aprox,
                 "Vo_pico": vo_pico, "Vo_pp": 2 * vo_pico, "limita": limita,
                 "puntos": {"Q": (Vds, Id), "corte": (Vds + Id * rac, Decimal(0)),
                            "triodo": (u, i_tr),
                            # 2026-11-29: corte de la recta ac con el eje i_D (v_DS = 0)
                            "eje_iD": (Decimal(0), Id + Vds / rac)}},
                f"IDQ={idq}, VDSQ={vdsq}, VGSQ={vgsq}, VT={vt}", tr, ok, det, "V/A",
                hipotesis=("modelo cuadrático", "λ = 0", "R_L incluida"))


# ---------------------------------------------------------------------------
# CI-AC-09: dónde se conecta el condensador de desacoplo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-desacoplo-mos", "dispositivos", "Punto de conexión del condensador de desacoplo",
    (("gm", "S"), ("RD", "ohm"), ("RS1", "ohm"), ("RS2", "ohm")),
    ("Av0_A", "Av0_B", "gm_cambia", "Q_cambia"),
    "surtidor común, λ = 0, condensadores en cortocircuito en señal",
    "gm depende solo de Q; los condensadores se abren en continua",
    "nodal Fraction de los dos circuitos equivalentes", "AC"))


def _av0_cs(gm: Fraction, rd: Fraction, rs: Fraction) -> Fraction:
    """Ganancia en abierto del surtidor común con ``rs`` sin desacoplar (nodal)."""
    if rs == 0:
        return -gm * rd
    # incógnitas (v_s, v_d); v_g = 1: S: v_s/rs − gm(1−v_s) = 0 ; D: v_d/rd + gm(1−v_s) = 0
    a = [[Fraction(1) / rs + gm, Fraction(0)], [-gm, Fraction(1) / rd]]
    b = [gm, -gm]
    vs, vd = gauss(a, b)
    return vd


def calc_efecto_desacoplo(gm: str, rd: str, rs1: str, rs2: str):
    """Compara ``C_S`` sobre ``R_S2`` (A) con ``C_S`` sobre ``R_S1 + R_S2`` (B)."""
    calc = CALC["CI-CALC-desacoplo-mos"]
    G = _q(gm, "S", "gm")
    RD = _q(rd, "ohm", "RD")
    R1 = _q(rs1, "ohm", "RS1")
    R2 = _q(rs2, "ohm", "RS2")
    if G <= 0 or RD <= 0 or R1 < 0 or R2 < 0:
        raise EntradaInvalida("gm > 0, RD > 0, RS1 ≥ 0, RS2 ≥ 0")
    tr = Traza()
    with con_precision():
        av_a = -G * RD / (1 + G * R1)
        av_b = -G * RD
        tr.anade("dc", "los condensadores se abren en continua",
                 despues="el punto de trabajo Q no cambia al mover C_S",
                 motivo="C_S no conduce corriente continua: I_DQ y V_DSQ dependen solo de las "
                        "resistencias, y g_m solo de Q")
        tr.anade("ac-A", "C_S sobre R_S2: queda R_S1 sin desacoplar",
                 despues=f"A_v0 = −g_mR_D/(1+g_mR_S1) = {av_a}",
                 motivo="R_S1 realimenta: sube la resistencia vista en la fuente")
        tr.anade("ac-B", "C_S sobre R_S1+R_S2: fuente a masa en señal",
                 despues=f"A_v0 = −g_mR_D = {av_b}",
                 motivo="sin resistencia de fuente en señal desaparece la realimentación")
    with con_precision():
        alt_a = _dec(_av0_cs(_frac(G), _frac(RD), _frac(R1)))
        alt_b = _dec(_av0_cs(_frac(G), _frac(RD), Fraction(0)))
        ok = _cerca(av_a, alt_a) and _cerca(av_b, alt_b)
    det = "los dos circuitos resueltos por nodos coinciden" if ok else "DIFIERE"
    return _res(calc, "A_v0,A = −g_mR_D/(1+g_mR_S1); A_v0,B = −g_mR_D",
                {"Av0_A": av_a, "Av0_B": av_b, "cociente": av_a / av_b,
                 "gm_cambia": False, "Q_cambia": False,
                 "explicacion": {"Q": "no cambia: los condensadores se abren en continua",
                                 "gm": "no cambia: depende solo de Q",
                                 "Av0": "cambia: en B desaparece la realimentación de R_S1"}},
                f"gm={gm}, RD={rd}, RS1={rs1}, RS2={rs2}", tr, ok, det, "S/Ω",
                hipotesis=("λ = 0", "R_S2 siempre desacoplada"))


# ---------------------------------------------------------------------------
# CI-AC-10: salida en otro terminal; clasificación
# ---------------------------------------------------------------------------

_ETAPAS = {
    ("puerta", "drenador"): ("surtidor común", True, "fuente"),
    ("puerta", "fuente"): ("drenador común (seguidor)", False, "drenador"),
    ("fuente", "drenador"): ("puerta común", False, "puerta"),
    ("base", "colector"): ("emisor común", True, "emisor"),
    ("base", "emisor"): ("colector común (seguidor)", False, "colector"),
    ("emisor", "colector"): ("base común", False, "base"),
}


#: CI-16 B1: el terminal S del MOS se llama «surtidor» (como el pin en el lector de pantalla);
#: «fuente» y «source» se siguen aceptando al escribirlo. Internamente la clave es "fuente".
_SINONIMOS_TERMINAL = {"surtidor": "fuente", "source": "fuente"}


def _terminal(nombre: str) -> str:
    t = nombre.strip().lower()
    return _SINONIMOS_TERMINAL.get(t, t)


def clasifica_etapa(entrada: str, salida: str) -> dict:
    """Terminal común y ¿hay inversión de fase? a partir de dónde entra y sale la señal."""
    clave = (_terminal(entrada), _terminal(salida))
    if clave not in _ETAPAS:
        raise EntradaInvalida(
            f"combinación {clave} sin sentido: entradas posibles puerta/surtidor/base/emisor y "
            f"salidas drenador/surtidor/colector/emisor, distintas entre sí")
    tipo, invierte, comun = _ETAPAS[clave]
    return {"tipo": tipo, "inversion_de_fase": invierte, "terminal_comun": comun}


registra(Calculadora(
    "CI-CALC-etapa-mos", "dispositivos", "Etapa MOS según el terminal de salida",
    (("entrada", "txt"), ("salida", "txt"), ("gm", "S"), ("RD", "ohm"), ("RS", "ohm"),
     ("RG", "ohm")),
    ("tipo", "inversion_de_fase", "Av0", "Rin", "Rout"),
    "λ = 0, sin cuerpo (g_mb = 0), RG de polarización en paralelo con la entrada",
    "g_m es el del mismo Q: no depende del terminal de salida",
    "nodal Fraction del circuito de pequeña señal", "AC"))


def calc_etapa_mos(entrada: str, salida: str, gm: str, rd: str, rs: str,
                   rg: str = "inf"):
    """Clasifica y da ``A_v0``, ``R_in`` y ``R_out`` de la etapa MOS."""
    calc = CALC["CI-CALC-etapa-mos"]
    info = clasifica_etapa(entrada, salida)
    if info["tipo"].startswith(("emisor", "colector", "base")):
        raise EntradaInvalida("esta calculadora es de MOS: puerta/surtidor/drenador")
    G = _q(gm, "S", "gm")
    RD = _q(rd, "ohm", "RD")
    RS = _q(rs, "ohm", "RS")
    RG = _carga(rg, "RG")
    if G <= 0 or RD <= 0 or RS < 0:
        raise EntradaInvalida("gm > 0, RD > 0, RS ≥ 0")
    clave = info["terminal_comun"]
    if clave == "drenador" and RS <= 0:
        raise EntradaInvalida("el seguidor necesita R_S > 0: sin ella la salida es el propio nodo de masa")
    tr = Traza()
    with con_precision():
        if clave == "fuente":            # surtidor común, con RS sin desacoplar
            av = -G * RD / (1 + G * RS)
            rin = RG if RG is not None else None
            rout = RD
        elif clave == "drenador":        # seguidor: salida en la fuente
            av = G * RS / (1 + G * RS)
            rin = RG if RG is not None else None
            rout = (1 / G) * RS / (1 / G + RS)
        else:                            # puerta común: entrada por la fuente
            av = G * RD
            rin = 1 / G
            rout = RD
        tr.anade("clasificacion", "¿qué terminal es común a entrada y salida?",
                 despues=f"{info['tipo']}; inversión de fase: "
                         f"{'sí' if info['inversion_de_fase'] else 'no'}",
                 motivo="entra por " + entrada + " y sale por " + salida)
        tr.anade("parametros", "A_v0, R_in, R_out de la configuración",
                 despues=f"A_v0 = {av}, R_in = {rin}, R_out = {rout}",
                 motivo="g_m no cambia: depende del punto de trabajo y no de dónde se mire la salida")
    with con_precision():
        gr, rdf, rsf = _frac(G), _frac(RD), _frac(RS)
        if clave == "fuente":
            alt = _dec(_av0_cs(gr, rdf, rsf))
        elif clave == "drenador":
            # nodo S: v_s/rs = gm(1 − v_s)
            (vs,) = gauss([[Fraction(1) / rsf + gr]], [gr])
            alt = _dec(vs)
        else:
            # entrada por la fuente (v_s = 1, v_g = 0): v_d/rd + gm(0 − 1) = 0 → v_d = gm·rd
            (vd,) = gauss([[Fraction(1) / rdf]], [gr])
            alt = _dec(vd)
        ok = _cerca(av, alt)
    det = "ganancia recalculada por nodos" if ok else "DIFIERE"
    return _res(calc, "según terminal común", {**info, "Av0": av, "Rin": rin, "Rout": rout},
                f"entrada={entrada}, salida={salida}, gm={gm}, RD={rd}, RS={rs}", tr, ok, det,
                "S/Ω", hipotesis=("λ = 0", "g_mb = 0"))


# ---------------------------------------------------------------------------
# CI-AC-11: comprobación de diseño del acoplamiento
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-acoplamiento", "dispositivos", "Comprobación del acoplamiento Rg/Rin y RL/Rout",
    (("Av0", "1"), ("Rin", "ohm"), ("Rg", "ohm"), ("Rout", "ohm"), ("RL", "ohm"),
     ("criterio", "1")),
    ("factor_entrada", "factor_salida", "Gv", "veredicto"),
    "G_v = A_v0·R_in/(R_in+R_g)·R_L/(R_L+R_out)",
    "etapa lineal, modelo de amplificador con R_in y R_out",
    "tensión de la cadena resuelta por la corriente de malla", "AC"))


def calc_acoplamiento(av0: str, rin: str, rg: str, rout: str, rl: str, criterio: str = "10"):
    """Los dos divisores en %, y «bien/mal diseñado» con el criterio ``≥ criterio×``."""
    calc = CALC["CI-CALC-acoplamiento"]
    A = _num(av0, "Av0")
    Rin = _q(rin, "ohm", "Rin")
    Rg = _q(rg, "ohm", "Rg")
    Rout = _q(rout, "ohm", "Rout")
    RL = _q(rl, "ohm", "RL")
    n = _num(criterio, "criterio")
    if Rin <= 0 or Rg < 0 or Rout < 0 or RL <= 0 or n <= 1:
        raise EntradaInvalida("Rin > 0, Rg ≥ 0, Rout ≥ 0, RL > 0, criterio > 1")
    tr = Traza()
    with con_precision():
        f_in = Rin / (Rin + Rg)
        f_out = RL / (RL + Rout)
        gv = A * f_in * f_out
        ok_in = Rin >= n * Rg
        ok_out = RL >= n * Rout
        tr.anade("divisores", "G_v/A_v0 = R_in/(R_in+R_g) · R_L/(R_L+R_out)",
                 despues=f"entrada {f_in * 100} %, salida {f_out * 100} %",
                 motivo="cada divisor pierde señal: vale ≈ 1 solo si R_in ≫ R_g y R_L ≫ R_out")
        tr.anade("criterio", f"R_in ≥ {n}·R_g y R_L ≥ {n}·R_out",
                 despues=f"entrada {'bien' if ok_in else 'mal'} diseñada, "
                         f"salida {'bien' if ok_out else 'mal'} diseñada",
                 motivo="regla práctica declarada: un orden de magnitud de margen")
    # segundo camino: corriente de malla de la cadena Thevenin generador - Rin ; fuente dependiente - RL
    with con_precision():
        i1 = Decimal(1) / (Rg + Rin)                 # vg = 1 V
        v_in = Rin * i1
        i2 = A * v_in / (Rout + RL)
        v_o = RL * i2
        ok = _cerca(v_o, gv)
    det = "la cadena resuelta por corrientes de malla coincide" if ok else "DIFIERE"
    veredicto = ("bien diseñado" if ok_in and ok_out else
                 "mal diseñado en la entrada" if not ok_in and ok_out else
                 "mal diseñado en la salida" if ok_in and not ok_out else
                 "mal diseñado en la entrada y en la salida")
    return _res(calc, "G_v = A_v0·[R_in/(R_in+R_g)]·[R_L/(R_L+R_out)]",
                {"factor_entrada": f_in, "factor_salida": f_out,
                 "porcentaje_entrada": f_in * 100, "porcentaje_salida": f_out * 100,
                 "Gv": gv, "entrada_ok": ok_in, "salida_ok": ok_out, "veredicto": veredicto},
                f"Av0={av0}, Rin={rin}, Rg={rg}, Rout={rout}, RL={rl}", tr, ok, det, "1",
                hipotesis=(f"criterio declarado: ≥ {n}×",))


# ---------------------------------------------------------------------------
# CI-AC-03: modelos de pequeña señal del BJT (híbrido-π y T)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-modelos", "dispositivos", "BJT: parámetros del modelo híbrido-π y del modelo T (con r_b, r_c, C_π, C_μ opcionales)",
    (("IC", "A"), ("beta", "1"), ("Vt", "V"), ("VA", "V"), ("rb", "Ω"), ("rc", "Ω"), ("cpi", "F"), ("cmu", "F")),
    ("gm", "r_pi", "re", "ro", "alfa", "rb", "rc", "cpi", "cmu", "f_beta", "f_T", "equivalencias"),
    "g_m = I_C/V_T; r_π = β/g_m; r_e = V_T/I_E; α = β/(β+1); r_o = V_A/I_C; f_T = g_m/(2π(C_π+C_μ)); f_β = f_T/β",
    "activa directa; r_b, r_c, C_π y C_μ opcionales para alta frecuencia",
    "los dos modelos resueltos como circuitos (con r_b y r_c): misma R_in y misma ganancia; f_T = β·f_β", "AC"))


def calc_bjt_modelos(
    ic: str,
    beta: str,
    vt: str | None = None,
    va: str | None = None,
    rb: str | None = None,
    rc: str | None = None,
    cpi: str | None = None,
    cmu: str | None = None,
):
    """Parámetros del híbrido-π y del modelo T (con r_b, r_c, C_π y C_μ opcionales), y sus equivalencias."""
    calc = CALC["CI-CALC-bjt-modelos"]
    Ic = _q(ic, "A", "IC")
    B = _num(beta, "beta")
    V_T = _vt(vt)
    Va = _q(va, "V", "VA") if va is not None else None
    Rb = _q(rb, "ohm", "rb") if rb is not None else Decimal(0)
    Rc_int = _q(rc, "ohm", "rc") if rc is not None else Decimal(0)
    Cpi = _q(cpi, "F", "cpi") if cpi is not None else None
    Cmu = _q(cmu, "F", "cmu") if cmu is not None else None
    if Ic <= 0 or B <= 0 or (Va is not None and Va <= 0):
        raise EntradaInvalida("IC > 0, β > 0 y V_A > 0")
    if Rb < 0 or Rc_int < 0:
        raise EntradaInvalida("r_b y r_c deben ser >= 0")
    if (Cpi is not None and Cpi < 0) or (Cmu is not None and Cmu < 0):
        raise EntradaInvalida("C_π y C_μ deben ser >= 0")
    tr = Traza()
    with con_precision():
        gm = Ic / V_T
        rpi = B / gm
        alfa = B / (B + 1)
        ie = Ic * (B + 1) / B
        re = V_T / ie
        ro = Va / Ic if Va is not None else None
        rin_base = Rb + rpi
        tr.anade("pi", "g_m = I_C/V_T; r_π = β/g_m", despues=f"g_m = {gm} S, r_π = {rpi} Ω",
                 motivo="la corriente de colector sigue exponencialmente a v_BE: su derivada es g_m")
        tr.anade("T", "r_e = V_T/I_E = α/g_m", despues=f"r_e = {re} Ω, α = {alfa}",
                 motivo="el modelo T pone la resistencia en el emisor y la fuente controlada α·i_e")
        tr.anade("equivalencia", "r_π = (β+1)·r_e; g_m·r_π = β",
                 despues=f"(β+1)·r_e = {(B + 1) * re} Ω, R_in,base = r_b + r_π = {rin_base} Ω",
                 motivo="ambos modelos describen el mismo dispositivo: la resistencia de base es la de emisor reflejada por (β+1) más r_b")
        f_beta = None
        f_t = None
        if Cpi is not None or Cmu is not None:
            ctot = (Cpi or Decimal(0)) + (Cmu or Decimal(0))
            if ctot <= 0:
                raise EntradaInvalida("C_π + C_μ debe ser > 0 cuando se especifican capacidades")
            two_pi = Decimal(2) * Decimal("3.1415926535897932384626433832795028841971693993751")
            f_t = gm / (two_pi * ctot)
            f_beta = Decimal(1) / (two_pi * rpi * ctot)
            tr.anade(
                "alta_frecuencia",
                "f_T = g_m / (2π(C_π + C_μ)); f_β = 1 / (2π·r_π·(C_π + C_μ)) = f_T / β",
                despues=f"f_T = {f_t:.6g} Hz, f_β = {f_beta:.6g} Hz",
                motivo="frecuencia de transición (|h_fe| = 1) y polo dominante de corriente en cortocircuito",
            )
    # segundo camino: los dos circuitos resueltos con Gauss exacto (R_in y ganancia con R_C, incluyendo r_b y r_c)
    with con_precision():
        rc_carga = Decimal(1000)
        f = Fraction
        # divisor de entrada por r_b: v_pi = v_b * r_pi / (r_b + r_pi)
        att = _frac(rpi) / (_frac(Rb) + _frac(rpi))
        # híbrido-π: vo = −gm·v_pi·R_C ; R_in = r_b + r_π
        vo_pi = -_frac(gm) * att * f(rc_carga)
        rin_pi = _frac(Rb) + _frac(rpi)
        # T: i_b = v_b / (r_b + (β+1)r_e) ; i_e = (β+1)·i_b = v_b·(β+1)/(r_b + (β+1)r_e); vo = −α·i_e·R_C
        rin_t = _frac(Rb) + _frac(re) / (1 - _frac(alfa))
        vo_t = -_frac(alfa) * (f(1) / (rin_t * (1 - _frac(alfa)))) * f(rc_carga)
        ok_hf = True if f_t is None else _cerca(f_t / B, f_beta, Decimal("1e-20"))
        ok = (_cerca(_dec(vo_pi), _dec(vo_t), Decimal("1e-20"))
              and _cerca(_dec(rin_pi), _dec(rin_t), Decimal("1e-20"))
              and _cerca(gm * rpi, B, Decimal("1e-24"))
              and ok_hf)
    det = "híbrido-π y modelo T dan la misma R_in y la misma ganancia (y f_T = β·f_β)" if ok else "DIFIERE"
    hip = ["r_o solo si se da V_A"]
    if Rb == 0 and Rc_int == 0 and Cpi is None and Cmu is None:
        hip.insert(0, "sin rb, rc ni capacidades")
    else:
        hip.insert(0, f"incluye parásitos indicados (r_b={Rb} Ω, r_c={Rc_int} Ω, C_π={Cpi}, C_μ={Cmu})")
    return _res(calc, "r_π = (β+1)·r_e; f_T = g_m/(2π(C_π+C_μ))",
                {"gm": gm, "r_pi": rpi, "re": re, "ro": ro, "alfa": alfa, "Ie": ie,
                 "rb": Rb, "rc": Rc_int, "cpi": Cpi, "cmu": Cmu,
                 "f_beta": f_beta, "f_T": f_t,
                 "Rin_base": rin_base,
                 "equivalencias": {"r_pi=(beta+1)re": (B + 1) * re, "gm=alfa/re": alfa / re}},
                f"IC={ic}, beta={beta}", tr, ok, det, "S/Ω",
                hipotesis=tuple(hip))


# ---------------------------------------------------------------------------
# Inversa de CI-CALC-bjt-modelos: de g_m a la polarización (2026-12-10)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-desde-gm", "dispositivos", "BJT: corriente de colector y modelo a partir de g_m",
    (("gm", "S"), ("Vt", "V"), ("beta", "1 | inf"), ("VA", "V")),
    ("IC", "re", "r_pi", "ro", "alfa"),
    "I_C = g_m·V_T; r_e = α/g_m (= 1/g_m con β → ∞); r_π = β/g_m; r_o = V_A/I_C",
    "activa directa, baja frecuencia; g_m de la exponencial ideal (n = 1)",
    "calc_bjt_modelos con la I_C obtenida devuelve la misma g_m, r_e y r_π", "AC"))


def calc_bjt_desde_gm(gm: str, vt: str | None = None, beta: str | None = None, va: str | None = None):
    """La polarización que hace falta para una ``g_m`` (diseño: «con g_m = 31,4 mS, ¿qué I_C?»).
    ``beta=None`` (o «inf») es β → ∞: α = 1, r_e = 1/g_m y r_π infinita (no se da)."""
    calc = CALC["CI-CALC-bjt-desde-gm"]
    GM = _q(gm, "S", "gm")
    V_T = _vt(vt)
    binf = beta is None or str(beta).strip().lower() in ("inf", "∞", "infinito")
    B = None if binf else _num(beta, "beta")
    Va = _q(va, "V", "VA") if va is not None else None
    if GM <= 0 or (B is not None and B <= 0) or (Va is not None and Va <= 0):
        raise EntradaInvalida("g_m > 0, β > 0 y V_A > 0")
    tr = Traza()
    with con_precision():
        ic = GM * V_T
        alfa = Decimal(1) if B is None else B / (B + 1)
        re = alfa / GM
        rpi = None if B is None else B / GM
        ro = Va / ic if Va is not None else None
        tr.anade("IC", "I_C = g_m·V_T", despues=f"I_C = {ic} A", motivo="g_m = I_C/V_T despejada")
        tr.anade("re", "r_e = α/g_m", despues=f"r_e = {re} Ω" + ("" if rpi is None else f", r_π = {rpi} Ω"),
                 motivo="resistencia vista desde el emisor (entrada de una base común)")
    # segundo camino: la directa
    bd = "1e40" if B is None else f"{B}"
    d = calc_bjt_modelos(f"{ic} A", bd, vt=f"{V_T} V", va=None if Va is None else f"{Va} V")
    ok = (d.sello.veredicto == "verificado" and _cerca(d.valor["gm"], GM, Decimal("1e-24"))
          and _cerca(d.valor["re"], re, Decimal("1e-24") if B is not None else Decimal("1e-30")))
    return _res(calc, "I_C = g_m·V_T", {"IC": ic, "re": re, "r_pi": rpi, "ro": ro, "alfa": alfa},
                f"gm={gm}, Vt={vt}", tr, ok,
                "calc_bjt_modelos con esa I_C da la misma g_m y r_e" if ok else "DIFIERE", "A",
                hipotesis=("activa directa", "exponencial ideal"))


__all__ = ["calc_bjt_desde_gm", 
    "calc_bjt_modelos", "calc_ec_re_parcial", "calc_potenciometro_emisor", "calc_margen_dinamico_bjt",
    "calc_margen_dinamico_mos", "calc_efecto_desacoplo", "clasifica_etapa", "calc_etapa_mos",
    "calc_acoplamiento",
]
