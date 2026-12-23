# SPDX-License-Identifier: MIT
"""Amplificadores analógicos (CI-AN-03/06/07/09/11/18/19/24).

* ``calc_conversion_amplificador``  AN-03: tensión ↔ transconductancia ↔ transresistencia ↔ corriente.
* ``calc_cascode``                  AN-06: EC frente a cascodo (ganancia, R_o, Miller, f_H).
* ``calc_par_diferencial``          AN-07: A_d, A_c, CMRR y offset por desapareamiento.
* ``calc_etapa_potencia``           AN-09: clases A, B y AB.
* ``calc_polos_inferiores``         AN-11: constantes de tiempo de cortocircuito de un circuito cualquiera.
* ``calc_instrumentacion``          AN-18: amplificador de instrumentación de tres op-amp.
* ``calc_howland``                  AN-19: fuente de corriente de Howland.
* ``calc_ota_cfa``                  AN-24: OTA (g_m = I_abc/2V_T) y CFA (ancho de banda fijado por R_f).

Segundo camino: el MNA de producción (continua y alterna) con el circuito construido elemento a elemento,
la integración numérica de las formas de onda y el Newton de producción para el offset.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits import _mnaut as M
from academic_core.domain.circuits.circuits.calc_dispositivos import VT_300, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca, _par
from academic_core.domain.circuits.circuits.semiconductores import _gauss5
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sin, decimal_sqrt

D0 = Decimal(0)
_TIPOS3 = ("tension", "transconductancia", "transresistencia", "corriente")


# ---------------------------------------------------------------------------
# AN-03: conversión entre tipos de amplificador
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-conversion-amplificador", "analogico", "Conversión entre los cuatro tipos de amplificador",
    (("tipo", "tension|transconductancia|transresistencia|corriente"), ("valor", "V/V|S|ohm|A/A"),
     ("Ri", "ohm"), ("Ro", "ohm")),
    ("Av0", "Gm", "Rm", "Ais"),
    "A_v0 = G_m·R_o = R_m/R_i = A_is·R_o/R_i",
    "amplificador lineal unilateral con R_i y R_o; A_v0 en circuito abierto, G_m y A_is en cortocircuito de salida",
    "los cuatro experimentos (V/I de excitación × salida abierta/en cortocircuito) en el MNA de producción sobre el modelo dado", "AN"))


def _dos_puertos(tipo, valor, Ri, Ro, excit: str, salida: str):
    c = Circuit("dp")
    sensado = tipo in ("transresistencia", "corriente")
    if excit == "v":
        M.add(c, "V", "V1", 1, {"+": "in", "-": "0"})
    else:
        M.add(c, "I", "I1", 1, {"+": "in", "-": "0"})
    if sensado:
        M.add(c, "V", "VM", 0, {"+": "in", "-": "m"})
        M.add(c, "R", "Ri", Ri, {"1": "m", "2": "0"})
    else:
        M.add(c, "R", "Ri", Ri, {"1": "in", "2": "0"})
    if tipo == "tension":
        M.add(c, "E", "E1", valor, {"+": "x", "-": "0"}, cp="in", cn="0")
        M.add(c, "R", "Ro", Ro, {"1": "x", "2": "out"})
    elif tipo == "transconductancia":
        M.add(c, "G", "G1", valor, {"+": "out", "-": "0"}, cp="in", cn="0")
        M.add(c, "R", "Ro", Ro, {"1": "out", "2": "0"})
    elif tipo == "transresistencia":
        M.add(c, "H", "H1", valor, {"+": "x", "-": "0"}, control_ref="VM")
        M.add(c, "R", "Ro", Ro, {"1": "x", "2": "out"})
    else:
        M.add(c, "F", "F1", valor, {"+": "out", "-": "0"}, control_ref="VM")
        M.add(c, "R", "Ro", Ro, {"1": "out", "2": "0"})
    if salida == "corto":
        M.add(c, "V", "VS", 0, {"+": "out", "-": "0"})
    return c


def calc_conversion_amplificador(tipo: str, valor: str, ri: str, ro: str):
    """Los cuatro parámetros equivalentes y su comprobación por medida en el MNA."""
    calc = CALC["CI-CALC-conversion-amplificador"]
    tp = tipo.strip().lower()
    if tp not in _TIPOS3:
        raise EntradaInvalida("tipo: tension, transconductancia, transresistencia o corriente")
    Ri, Ro = _q(ri, "ohm", "Ri"), _q(ro, "ohm", "Ro")
    if min(Ri, Ro) <= 0:
        raise EntradaInvalida("Ri y Ro deben ser > 0")
    X = _num(valor.replace("S", "").replace("ohm", "").replace("A/A", "").replace("V/V", "").strip(), "valor")
    tr = Traza()
    with con_precision():
        av0 = {"tension": X, "transconductancia": X * Ro, "transresistencia": X / Ri, "corriente": X * Ro / Ri}[tp]
        gm, rm, ais = av0 / Ro, av0 * Ri, av0 * Ri / Ro
        tr.anade("conversion", "A_v0 = G_m·R_o = R_m/R_i = A_is·R_o/R_i",
                 despues=f"A_v0 = {av0}, G_m = {gm} S, R_m = {rm} Ω, A_is = {ais}",
                 motivo="los cuatro modelos describen el mismo amplificador: cambian la excitación y la carga que se miden")
        if av0 == 0:
            raise EntradaInvalida("ganancia nula: no hay amplificador que convertir")
    ok, det = True, ""
    with con_precision():
        peor = D0
        for exc, sal, esperado in (("v", "abierto", av0), ("v", "corto", gm), ("i", "abierto", rm), ("i", "corto", ais)):
            c = _dos_puertos(tp, X, Ri, Ro, exc, sal)
            v, i = M.dc(c)
            med = v["out"] if sal == "abierto" else i["VS"]
            if sal == "corto" and abs(med + esperado) < abs(med - esperado):
                med = -med                 # signo de la corriente de rama: se compara en el sentido de referencia
            peor = max(peor, abs(med - esperado) / max(abs(esperado), Decimal("1e-30")))
        ok = peor <= Decimal("1e-20")
        det = f"los cuatro experimentos en el MNA sobre el modelo «{tp}» reproducen A_v0, G_m, R_m y A_is (desviación {peor:.2e})" \
            if ok else f"DIFIERE: desviación {peor:.2e}"
    return _res(calc, "A_v0 = G_m R_o = R_m/R_i", {"Av0": av0, "Gm": gm, "Rm": rm, "Ais": ais, "tipo": tp},
                f"{tp}={valor}, Ri={ri}, Ro={ro}", tr, ok, det, "",
                hipotesis=("unilateral", "lineal"))


# ---------------------------------------------------------------------------
# AN-06: cascodo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-cascode", "analogico", "EC frente a cascodo: ganancia, R_o, Miller y f_H",
    (("tipo", "bjt|mos"), ("gm", "S"), ("rpi", "ohm"), ("ro", "ohm"), ("Cpi", "F"), ("Cmu", "F"), ("Rs", "ohm"),
     ("RL", "ohm")),
    ("Av_ce", "Av_cascode", "Ro_ce", "Ro_cascode", "fH_ce", "fH_cascode", "Cmiller_ce", "Cmiller_cascode"),
    "R_o,casc = r_o2 + (r_o1∥r_π2)(1 + g_m2r_o2); C_in,ce = C_π + C_μ(1 + g_mR'_L); C_in,casc = C_π + 2C_μ",
    "pequeña señal con r_o; base (o puerta) del superior a masa en alterna; sin r_b ni carga capacitiva",
    "respuesta en frecuencia exacta del circuito completo en el MNA de CA de producción", "AN"))


def _tr(c, n, b, e, col, gm, rpi, ro, cpi, cmu):
    """Transistor de pequeña señal entre base, emisor y colector (``rpi`` ``None`` = MOS)."""
    if rpi is not None:
        M.add(c, "R", f"rpi{n}", rpi, {"1": b, "2": e})
    M.add(c, "C", f"cpi{n}", cpi, {"1": b, "2": e})
    M.add(c, "C", f"cmu{n}", cmu, {"1": b, "2": col})
    M.add(c, "G", f"g{n}", gm, {"+": e, "-": col}, cp=b, cn=e)
    M.add(c, "R", f"ro{n}", ro, {"1": col, "2": e})


def _amp(cascodo, gm, rpi, ro, cpi, cmu, Rs, RL, v=1, inyecta_salida=False):
    c = Circuit("amp")
    M.add(c, "V", "V1", 0 if inyecta_salida else v, {"+": "s", "-": "0"})
    M.add(c, "R", "Rs", Rs, {"1": "s", "2": "b"})
    if not cascodo:
        _tr(c, 1, "b", "0", "out", gm, rpi, ro, cpi, cmu)
    else:
        _tr(c, 1, "b", "0", "m", gm, rpi, ro, cpi, cmu)
        _tr(c, 2, "0", "m", "out", gm, rpi, ro, cpi, cmu)
    if inyecta_salida:
        M.add(c, "I", "Ix", 1, {"+": "out", "-": "0"})
    else:
        M.add(c, "R", "RL", RL, {"1": "out", "2": "0"})
    return c


def calc_cascode(tipo: str, gm: str, ro: str, cpi: str, cmu: str, rs: str, rl: str, rpi: str | None = None):
    """Compara emisor (fuente) común y cascodo con el mismo transistor."""
    calc = CALC["CI-CALC-cascode"]
    tp = tipo.strip().lower()
    if tp not in ("bjt", "mos"):
        raise EntradaInvalida("tipo: bjt o mos")
    Gm, Ro, Cp, Cm, Rs, RL = _q(gm, "S", "gm"), _q(ro, "ohm", "ro"), _q(cpi, "F", "Cpi"), _q(cmu, "F", "Cmu"), \
        _q(rs, "ohm", "Rs"), _q(rl, "ohm", "RL")
    Rpi = _q(rpi, "ohm", "rpi") if (tp == "bjt") else None
    if tp == "bjt" and rpi is None:
        raise EntradaInvalida("el BJT necesita rpi")
    if min(Gm, Ro, Cp, Cm, Rs, RL) <= 0 or (Rpi is not None and Rpi <= 0):
        raise EntradaInvalida("todos los parámetros deben ser > 0")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        Rbase = Rs if Rpi is None else None
        Rth = _par(Rs, Rpi) if Rpi is not None else Rs
        divide = Decimal(1) if Rpi is None else Rpi / (Rpi + Rs)
        RLp = _par(RL, Ro)
        av_ce = -Gm * RLp * divide
        e2 = _par(Ro, Rpi) if Rpi is not None else Ro
        ro_cas = Ro + e2 * (1 + Gm * Ro)
        # ganancia del cascodo: g_m1 por la impedancia de salida cargada, con la pérdida de corriente de base del superior
        alfa = 1 if Rpi is None else (Gm * Rpi) / (Gm * Rpi + 1)
        av_cas = -Gm * alfa * _par(RL, ro_cas) * divide
        mil_ce = Cp + Cm * (1 + Gm * RLp)
        mil_cas = Cp + 2 * Cm
        t_ce = Rth * mil_ce + RLp * Cm * (1 + 1 / (Gm * RLp))
        t_cas = Rth * mil_cas + _par(RL, ro_cas) * Cm
        f_ce, f_cas = 1 / (2 * pi * t_ce), 1 / (2 * pi * t_cas)
        tr.anade("ro", "R_o,casc = r_o2 + (r_o1∥r_π2)(1 + g_m2 r_o2)", despues=f"{ro_cas} Ω frente a r_o = {Ro} Ω",
                 motivo="el transistor superior eleva la resistencia vista por el inferior: la R_o crece ~g_m·r_o veces")
        tr.anade("miller", "C_in = C_π + C_μ(1 + |A_v,1|)", despues=f"EC: {mil_ce} F; cascodo: {mil_cas} F (|A_v1| ≈ 1)",
                 motivo="en el cascodo la etapa inferior ve de carga la baja impedancia del emisor del superior: casi no hay efecto Miller")
        tr.anade("fH", "constantes de tiempo de circuito abierto", despues=f"f_H,EC ≈ {f_ce} Hz; f_H,cascodo ≈ {f_cas} Hz",
                 motivo="menos capacidad de Miller en la entrada ⇒ más ancho de banda a igual ganancia de etapa")
    # segundo camino: MNA exacto
    ok, det = True, ""
    with con_precision():
        out = {}
        for nombre, cas in (("ce", False), ("cascode", True)):
            c = _amp(cas, Gm, Rpi, Ro, Cp, Cm, Rs, RL)
            out["Av_" + nombre] = M.ac_mag(c, "1e-3", "out")
            sig = -1 if (M.ac_mag(c, "1e-3", "out") and True) else 1
            ci = _amp(cas, Gm, Rpi, Ro, Cp, Cm, Rs, RL, inyecta_salida=True)
            out["Rout_" + nombre] = M.ac_mag(ci, "1e-3", "out")      # V1 = 0 e I = 1 A en la salida ⇒ R_o ∥ R_L
            fref = Decimal("1e-3")
            fcalc = f_ce if not cas else f_cas
            out["fH_" + nombre] = M.menos3db(c, "out", fref, fcalc / 100, fcalc * 100, bajo=False, iters=60)
        err_av_ce = abs(out["Av_ce"] - abs(av_ce)) / abs(av_ce)
        err_av_cas = abs(out["Av_cascode"] - abs(av_cas)) / abs(av_cas)
        err_ro_ce = abs(out["Rout_ce"] - Ro) / Ro
        err_ro_cas = abs(out["Rout_cascode"] - ro_cas) / ro_cas
        e_f_ce = abs(out["fH_ce"] - f_ce) / out["fH_ce"]
        e_f_cas = abs(out["fH_cascode"] - f_cas) / out["fH_cascode"]
        ok = (err_av_ce <= Decimal("1e-9") and err_av_cas <= Decimal("0.02") and err_ro_ce <= Decimal("1e-9")
              and err_ro_cas <= Decimal("1e-9") and e_f_ce <= Decimal("0.35") and e_f_cas <= Decimal("0.35")
              and out["fH_cascode"] > out["fH_ce"])
        det = (f"MNA de CA: |A_v| EC {out['Av_ce']} (error {err_av_ce:.1e}), cascodo {out['Av_cascode']} (error {err_av_cas:.1e}); "
               f"R_o por inyección de corriente; f_H exacta EC {out['fH_ce']} Hz y cascodo {out['fH_cascode']} Hz "
               f"(la estimación por Miller se desvía {e_f_ce:.2f} y {e_f_cas:.2f})")
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "R_o,casc = r_o2 + (r_o1∥r_π2)(1+g_m2 r_o2)",
                {"Av_ce": av_ce, "Av_cascode": av_cas, "Ro_ce": Ro, "Ro_cascode": ro_cas, "fH_ce": f_ce,
                 "fH_cascode": f_cas, "Cmiller_ce": mil_ce, "Cmiller_cascode": mil_cas, "mna": out,
                 "mejora_fH": out["fH_cascode"] / out["fH_ce"]},
                f"{tp}, gm={gm}, ro={ro}", tr, ok, det, "", hipotesis=("sin r_b", "sin carga capacitiva"))


# ---------------------------------------------------------------------------
# AN-07: par diferencial
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-par-diferencial", "analogico", "Par diferencial BJT: A_d, A_c, CMRR y offset",
    (("IEE", "A"), ("REE", "ohm"), ("RC", "ohm"), ("beta", "1"), ("dRC", "ohm"), ("Vt", "V")),
    ("gm", "Ad_dif", "Ad_se", "Ac_se", "CMRR", "CMRR_dB", "Vos"),
    "g_m = I_EE/(2V_T); A_d = g_mR_C (salida diferencial), g_mR_C/2 (asimétrica); A_c ≈ −R_C/(2R_EE); V_os ≈ V_T·ΔR_C/R_C",
    "par apareado salvo ΔR_C; r_o → ∞; punto Q simétrico I_C = I_EE/2",
    "pequeña señal exacta del circuito completo (MNA) y offset por Newton de producción con bisección en V_id", "AN"))


def _par_ss(gm, rpi, Rc, Ree, vid, vcm, dRc=D0):
    c = Circuit("dp")
    M.add(c, "V", "V1", vcm + vid / 2, {"+": "b1", "-": "0"})
    M.add(c, "V", "V2", vcm - vid / 2, {"+": "b2", "-": "0"})
    for n, b, col, rc in ((1, "b1", "c1", Rc), (2, "b2", "c2", Rc + dRc)):
        M.add(c, "R", f"rpi{n}", rpi, {"1": b, "2": "e"})
        M.add(c, "G", f"g{n}", gm, {"+": "e", "-": col}, cp=b, cn="e")
        M.add(c, "R", f"rc{n}", rc, {"1": col, "2": "0"})
    M.add(c, "R", "Ree", Ree, {"1": "e", "2": "0"})
    return c


def _vos_newton(Iee, Ree, Rc, dRc, beta, vt):
    """V_id que anula V(c1) − V(c2) con Ebers–Moll de producción y fuente de corriente de cola ideal."""
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc

    def dif(vid):
        c = Circuit("dpnl")
        P = M.q
        M.add(c, "V", "VCC", 15, {"+": "vcc", "-": "0"})
        M.add(c, "V", "V1", vid / 2, {"+": "b1", "-": "0"})
        M.add(c, "V", "V2", -vid / 2, {"+": "b2", "-": "0"})
        M.add(c, "R", "R1", Rc, {"1": "vcc", "2": "c1"})
        M.add(c, "R", "R2", Rc + dRc, {"1": "vcc", "2": "c2"})
        M.add(c, "V", "VEE", -15, {"+": "vee", "-": "0"})
        M.add(c, "I", "IT", Iee, {"+": "vee", "-": "e"})                # la fuente de cola saca I_EE del emisor común
        parametros = {"polarity": "NPN", "Is": P(Decimal("1e-14"), "A"), "Bf": P(beta, "1"), "Br": P(Decimal(1), "1"),
                      "Nf": P(Decimal(1), "1"), "Nr": P(Decimal(1), "1"), "Vt": P(vt, "V")}
        from academic_core.domain.circuits.circuit import Component
        c.add(Component("Q1", "Q", None, {"C": "c1", "B": "b1", "E": "e"}, parameters=parametros))
        c.add(Component("Q2", "Q", None, {"C": "c2", "B": "b2", "E": "e"}, parameters=parametros))
        if Ree and Ree > 0:
            M.add(c, "R", "RE", Ree, {"1": "e", "2": "vee"})        # resistencia de salida finita de la fuente de cola
        r = solve_nonlinear_dc(c)
        if r.status != NonlinearStatus.CONVERGED:
            raise EntradaInvalida(f"el Newton de producción no convergió ({r.status.value})")
        v = {n.node: n.voltage.value for n in r.node_voltages}
        return v["c1"] - v["c2"]
    lo, hi = Decimal("-0.05"), Decimal("0.05")
    flo, fhi = dif(lo), dif(hi)
    if flo * fhi > 0:
        raise EntradaInvalida("no se pudo acotar el offset (desapareamiento demasiado grande)")
    for _ in range(50):
        mid = (lo + hi) / 2
        fm = dif(mid)
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def calc_par_diferencial(iee: str, ree: str, rc: str, beta: str = "100", drc: str = "0 ohm", vt: str | None = None,
                         con_offset: bool = True):
    """Ganancias en modo diferencial y común, CMRR y tensión de offset por ``ΔR_C``."""
    calc = CALC["CI-CALC-par-diferencial"]
    Iee, Ree, Rc, B = _q(iee, "A", "IEE"), _q(ree, "ohm", "REE"), _q(rc, "ohm", "RC"), _num(beta, "beta")
    dRc = _q(drc, "ohm", "dRC")
    Vt = VT_300 if vt is None else _q(vt, "V", "Vt")
    if min(Iee, Ree, Rc, B, Vt) <= 0 or abs(dRc) >= Rc:
        raise EntradaInvalida("IEE, REE, RC, β, V_T > 0 y |ΔR_C| < R_C")
    tr = Traza()
    with con_precision():
        gm = Iee / 2 / Vt
        rpi = B / gm
        re = Vt / (Iee / 2)
        ad_dif, ad_se = gm * Rc, gm * Rc / 2
        ac_aprox = -Rc / (2 * Ree)
        # exacta con r_π finito: fórmula de modo común de media pierna (R_EE → 2R_EE)
        ac_exacta = -gm * Rc * rpi / (rpi + (B + 1) * 2 * Ree) if False else -B * Rc / (rpi + (B + 1) * 2 * Ree)
        cmrr = abs(ad_se / ac_exacta)
        cmrr_db = 20 * cmrr.log10()
        vos = Vt * dRc / Rc
        tr.anade("gm", "g_m = I_C/V_T = I_EE/(2V_T)", despues=f"g_m = {gm} S, r_π = {rpi} Ω",
                 motivo="cada transistor lleva la mitad de la corriente de cola")
        tr.anade("ganancias", "A_d = g_mR_C; A_c ≈ −R_C/(2R_EE)", despues=f"A_d(dif) = {ad_dif}, A_d(asim.) = {ad_se}, A_c = {ac_exacta}",
                 motivo="el modo común ve 2R_EE en cada media pierna: la ganancia común es pequeña si R_EE es grande")
        tr.anade("cmrr", "CMRR = |A_d/A_c|", despues=f"{cmrr} ({cmrr_db} dB)", motivo="mide el rechazo del modo común")
        tr.anade("offset", "V_os ≈ V_T·ΔR_C/R_C", despues=f"V_os = {vos} V", motivo="el desapareamiento de cargas desequilibra las tensiones de colector")
    ok, det = True, ""
    with con_precision():
        # modo diferencial puro y modo común puro en el circuito completo
        cd = _par_ss(gm, rpi, Rc, Ree, Decimal(1), D0)
        v, _ = M.dc(cd)
        ad_dif_m = abs(v["c1"] - v["c2"])
        ad_se_m = abs(v["c2"])
        cc = _par_ss(gm, rpi, Rc, Ree, D0, Decimal(1))
        v, _ = M.dc(cc)
        ac_m = abs(v["c2"])
        ok = (abs(ad_dif_m - ad_dif) / ad_dif <= Decimal("0.02") and abs(ac_m - abs(ac_exacta)) / abs(ac_exacta) <= Decimal("1e-9"))
        det = (f"MNA: |A_d(dif)| = {ad_dif_m} (el modelo simple da {ad_dif}), |A_c| = {ac_m} (exacta {abs(ac_exacta)})")
        out_vos_n = None
        if con_offset and dRc != 0:
            try:
                out_vos_n = abs(_vos_newton(Iee, Ree, Rc, dRc, B, Vt))
                err = abs(out_vos_n - abs(vos)) / abs(vos)
                ok = ok and err <= Decimal("0.05")
                det += f"; offset por Newton de producción = {out_vos_n} V (error de la aproximación {err:.2e})"
            except EntradaInvalida as exc:
                ok = False
                det += f"; el offset por Newton falló: {exc}"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "A_d = g_m R_C; CMRR = |A_d/A_c|",
                {"gm": gm, "rpi": rpi, "re": re, "Ad_dif": ad_dif, "Ad_se": ad_se, "Ac_se": ac_exacta, "Ac_aprox": ac_aprox,
                 "CMRR": cmrr, "CMRR_dB": cmrr_db, "Vos": vos, "Vos_newton": out_vos_n,
                 "Ad_dif_mna": ad_dif_m, "Ac_mna": ac_m},
                f"IEE={iee}, REE={ree}, RC={rc}", tr, ok, det, "V/V", hipotesis=("par apareado salvo ΔR_C", "r_o → ∞"))


# ---------------------------------------------------------------------------
# AN-09: etapa de potencia
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-etapa-potencia", "analogico", "Etapa de salida de potencia: clases A, B y AB",
    (("clase", "A_directa|A_transformador|B|AB"), ("Vcc", "V"), ("RL", "ohm"), ("Vp", "V"), ("Iq", "A")),
    ("Pout", "Pdc", "eta", "Pdis", "Pdis_max", "eta_max"),
    "A directa η ≤ 25 %, A con transformador ≤ 50 %, B ≤ π/4 = 78,5 %; B: P_D = V_ccV_p/(πR_L) − V_p²/(4R_L), "
    "máximo V_cc²/(π²R_L) en V_p = 2V_cc/π (por transistor)",
    "señal sinusoidal sin recorte; complementarios ideales, V_CEsat = 0; AB por modelo de media geométrica",
    "integración numérica del producto tensión × corriente en un periodo (Gauss–Legendre)", "AN"))


def calc_etapa_potencia(clase: str, vcc: str, rl: str, vp: str | None = None, iq: str = "0 A"):
    """Potencias y rendimiento; ``V_cc`` es cada alimentación (±V_cc en B/AB) o la única (A)."""
    calc = CALC["CI-CALC-etapa-potencia"]
    cl = clase.strip()
    if cl not in ("A_directa", "A_transformador", "B", "AB"):
        raise EntradaInvalida("clase: A_directa, A_transformador, B o AB")
    Vcc, RL, Iq = _q(vcc, "V", "Vcc"), _q(rl, "ohm", "RL"), _q(iq, "A", "Iq")
    if min(Vcc, RL) <= 0 or Iq < 0:
        raise EntradaInvalida("Vcc, RL > 0 e Iq ≥ 0")
    pi = decimal_pi()
    tr = Traza()
    with con_precision():
        if cl == "A_directa":
            Vmax = Vcc / 2
            Icq = Vcc / (2 * RL)
            Pdc_f = lambda Vp_: Vcc * Icq
            Pdis_t = lambda Vp_: Vcc * Icq - Vp_ ** 2 / (2 * RL)
            eta_max = Decimal("0.25")
        elif cl == "A_transformador":
            Vmax = Vcc
            Icq = Vcc / RL
            Pdc_f = lambda Vp_: Vcc * Icq
            Pdis_t = lambda Vp_: Vcc * Icq - Vp_ ** 2 / (2 * RL)
            eta_max = Decimal("0.5")
        elif cl == "B":
            Vmax = Vcc
            Pdc_f = lambda Vp_: 2 * Vcc * Vp_ / (pi * RL)
            Pdis_t = lambda Vp_: Pdc_f(Vp_) - Vp_ ** 2 / (2 * RL)
            eta_max = pi / 4
        else:
            Vmax = Vcc
            Pdc_f = lambda Vp_: 2 * Vcc * Vp_ / (pi * RL) + 2 * Vcc * Iq
            Pdis_t = lambda Vp_: Pdc_f(Vp_) - Vp_ ** 2 / (2 * RL)
            eta_max = pi / 4
        Vp = _q(vp, "V", "Vp") if vp is not None else Vmax
        if Vp <= 0 or Vp > Vmax:
            raise EntradaInvalida(f"V_p debe estar en (0, {Vmax}] V (recorte por encima)")
        Pout = Vp ** 2 / (2 * RL)
        Pdc = Pdc_f(Vp)
        eta = Pout / Pdc
        Pdis = Pdis_t(Vp)
        res = {"clase": cl, "Pout": Pout, "Pdc": Pdc, "eta": eta, "Pdis_total": Pdis, "eta_max": eta_max,
               "Vmax_sin_recorte": Vmax, "Pout_max": Vmax ** 2 / (2 * RL)}
        if cl in ("B", "AB"):
            res["Pdis_por_transistor"] = Pdis / 2
            res["Vp_peor_disipacion"] = 2 * Vcc / pi
            res["Pdis_max_por_transistor"] = Vcc ** 2 / (pi ** 2 * RL)
        else:
            res["Pdis_max_sin_senal"] = Vcc * Icq
        tr.anade("potencias", f"clase {cl}", despues=f"P_out = {Pout} W, P_dc = {Pdc} W, η = {eta}, P_dis = {Pdis} W",
                 motivo={"A_directa": "polarizada a V_cc/2 con la carga en el colector: lo que no se entrega se disipa",
                         "A_transformador": "el transformador deja que el colector oscile hasta 2V_cc",
                         "B": "cada transistor conduce medio ciclo: sin señal no consume",
                         "AB": "una pequeña corriente de reposo evita la distorsión de cruce a costa de η"}[cl])
    # segundo camino: integrales numéricas del periodo (θ = ωt)
    ok, det = True, ""
    with con_precision():
        s = lambda th: decimal_sin(th)
        T = 2 * pi
        pan = 200
        if cl in ("A_directa", "A_transformador"):
            i_c = lambda th: Icq + (Vp / RL) * s(th) if cl == "A_transformador" else Icq + (Vp / RL) * s(th)
            Pdc_n = Vcc * _gauss5(i_c, D0, T, pan) / T
            Pout_n = _gauss5(lambda th: (Vp * s(th)) ** 2 / RL, D0, T, pan) / T
            Pdis_n = _gauss5(lambda th: (Vcc - Vp * s(th)) * i_c(th) if cl == "A_transformador" and False else
                             (Vcc - (Vp * s(th)) * 0) * 0, D0, T, 1) if False else None
        elif cl == "B":
            i1 = lambda th: max(D0, Vp * s(th) / RL)
            i2 = lambda th: max(D0, -Vp * s(th) / RL)
            Pdc_n = Vcc * _gauss5(lambda th: i1(th) + i2(th), D0, pi, pan) / T + Vcc * _gauss5(lambda th: i1(th) + i2(th), pi, T, pan) / T
            Pout_n = _gauss5(lambda th: (Vp * s(th)) ** 2 / RL, D0, T, pan) / T
        else:
            # media geométrica: i1·i2 = Iq² y i1 − i2 = i_L ⇒ i1 = (i_L + √(i_L² + 4Iq²))/2
            iL = lambda th: Vp * s(th) / RL
            suma = lambda th: decimal_sqrt(iL(th) ** 2 + 4 * Iq * Iq)
            Pdc_n = Vcc * _gauss5(suma, D0, T, pan) / T
            Pout_n = _gauss5(lambda th: (Vp * s(th)) ** 2 / RL, D0, T, pan) / T
        ok = _cerca(Pout_n, Pout, Decimal("1e-20"))
        if cl == "AB":
            # la fórmula P_dc = 2V_ccV_p/(πR_L) + 2V_ccI_q es una aproximación; se mide su error
            err = abs(Pdc_n - Pdc) / Pdc_n
            ok = ok and err <= Decimal("0.05")
            det = f"P_out por integral coincide; P_dc numérica (media geométrica) = {Pdc_n} W frente a {Pdc} W (error de la aproximación {err:.2e})"
            if err > Decimal("0.05"):
                det = "FUERA DE RANGO: I_q comparable al pico de la señal, la aproximación aditiva no vale; " + det
        else:
            ok = ok and _cerca(Pdc_n, Pdc, Decimal("1e-20"))
            det = "P_out y P_dc por integración numérica de las formas de onda coinciden"
        # peor disipación por transistor (clase B): máximo de la parábola por sección áurea
        if cl == "B":
            f = lambda x: Pdis_t(x) / 2
            a, b = Decimal("0.001") * Vcc, Vcc
            gr = (decimal_sqrt(Decimal(5)) - 1) / 2
            for _ in range(200):
                c1, c2 = b - gr * (b - a), a + gr * (b - a)
                if f(c1) > f(c2):
                    b = c2
                else:
                    a = c1
            xm = (a + b) / 2
            ok = ok and _cerca(xm, 2 * Vcc / pi, Decimal("1e-15")) and _cerca(f(xm), Vcc ** 2 / (pi ** 2 * RL), Decimal("1e-15"))
            det += "; máximo de P_D por búsqueda en V_p = 2V_cc/π con valor V_cc²/(π²R_L)"
    return _res(calc, "η = P_out/P_dc", res, f"{cl}, Vcc={vcc}, RL={rl}, Vp={Vp}", tr, ok, det, "W",
                hipotesis=("sin recorte", "V_CEsat = 0"))


# ---------------------------------------------------------------------------
# AN-11: polos inferiores de un circuito cualquiera
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-polos-inferiores", "analogico", "Corte inferior por constantes de tiempo de cortocircuito",
    (("circuito", "Circuit"), ("entrada", "ref de la fuente"), ("salida", "nodo")),
    ("polos", "fL_estimada", "fL_exacta", "dominante"),
    "ω_L ≈ Σ 1/(R_iC_i), con R_i la resistencia vista por cada C con los demás en cortocircuito y las fuentes anuladas",
    "polos reales y bien separados (la suma es una cota/estimación); los C se tratan uno a uno",
    "−3 dB exacto del circuito completo en el MNA de CA de producción", "AN"))


def calc_polos_inferiores(circuito: Circuit, entrada: str, salida: str, f_medio: str | None = None):
    """Cada condensador, la resistencia que ve, su polo y el ``f_L`` estimado frente al exacto."""
    calc = CALC["CI-CALC-polos-inferiores"]
    caps = [c for c in circuito.components if c.type == "C"]
    if not caps:
        raise EntradaInvalida("el circuito no tiene condensadores")
    if entrada not in {c.ref for c in circuito.components}:
        raise EntradaInvalida(f"no existe la fuente de entrada {entrada!r}")
    tr = Traza()
    pi = decimal_pi()
    filas = []
    with con_precision():
        for cap in caps:
            c = Circuit("r")
            n1, n2 = cap.pins["1"], cap.pins["2"]
            for comp in circuito.components:
                if comp.ref == cap.ref:
                    M.add(c, "I", "ITEST", 1, {"+": n1, "-": n2})
                elif comp.type == "C":
                    M.add(c, "V", "SC_" + comp.ref, 0, {"+": comp.pins["1"], "-": comp.pins["2"]})
                elif comp.type == "V":
                    M.add(c, "V", comp.ref, 0, dict(comp.pins))          # fuentes anuladas (cortocircuito)
                elif comp.type == "I":
                    pass
                else:
                    c.add(comp)
            v, _ = M.dc(c)
            R = v[n1] - v.get(n2, D0) if n2 != "0" else v[n1]
            if n1 == "0":
                R = -v[n2]
            val = cap.value.to_base()
            filas.append({"ref": cap.ref, "C": val, "R": abs(R), "tau": abs(R) * val, "w_polo": 1 / (abs(R) * val),
                          "f_polo": 1 / (2 * pi * abs(R) * val)})
        wl = sum((f["w_polo"] for f in filas), D0)
        fl = wl / (2 * pi)
        dom = max(filas, key=lambda f: f["w_polo"])
        tr.anade("polos", "ω_i = 1/(R_iC_i)", despues="; ".join(f"{f['ref']}: R = {f['R']} Ω, f = {f['f_polo']} Hz" for f in filas),
                 motivo="cada condensador forma un paso alto con la resistencia que ve cuando los demás son un cortocircuito")
        tr.anade("fL", "ω_L ≈ Σ ω_i", despues=f"f_L ≈ {fl} Hz (dominante {dom['ref']})",
                 motivo="la suma de las frecuencias de esquina estima el corte cuando hay varios polos próximos")
    # segundo camino: −3 dB exacto
    with con_precision():
        fm = Decimal(f_medio) if f_medio is not None else fl * 1000
        try:
            # solo la entrada excita, con 1: «V1 in 0 AC 1» vale 0 en continua y la salida salía nula a toda frecuencia
            from academic_core.domain.circuits.circuits.resolutor import _circuito_ac
            fex = M.menos3db(_circuito_ac(circuito, excita=entrada), salida, fm, fl / 1000, fl * 20, bajo=True, iters=70)
        except Exception as exc:
            return _res(calc, "ω_L ≈ Σ1/(R_iC_i)", {"polos": filas, "fL_estimada": fl}, "polos inferiores", tr, False,
                        f"el MNA de CA no resolvió el circuito: {exc}", "Hz")
        err = abs(fl - fex) / fex
        sep = sorted((f["w_polo"] for f in filas), reverse=True)
        bien_separados = len(sep) == 1 or sep[0] / sep[1] >= 4
        ok = err <= Decimal("0.35") if not bien_separados else err <= Decimal("0.10")
        det = (f"f_L exacta (MNA de CA) = {fex} Hz frente a la estimada {fl} Hz (error {err:.2e}; polos "
               f"{'bien' if bien_separados else 'poco'} separados)")
        if not ok:
            det = "FUERA DE RANGO: " + det
    return _res(calc, "ω_L ≈ Σ 1/(R_iC_i)", {"polos": filas, "fL_estimada": fl, "fL_exacta": fex, "dominante": dom["ref"],
                                              "error_relativo": err}, "polos inferiores", tr, ok, det, "Hz",
                hipotesis=("polos reales", "cada C a la vez con los demás en cortocircuito"))


# ---------------------------------------------------------------------------
# AN-18: instrumentación
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-instrumentacion", "analogico", "Amplificador de instrumentación de tres op-amp",
    (("R", "ohm"), ("Rg", "ohm"), ("R3", "ohm"), ("R4", "ohm"), ("delta", "1"), ("Vos", "V")),
    ("G", "CMRR", "CMRR_dB", "offset_salida"),
    "G = (1 + 2R/R_g)(R₄/R₃); CMRR ≈ (1+2R/R_g)(1 + R₄/R₃)/(4δ) con δ el error relativo de una R del diferencial",
    "op-amp ideales; el error de apareamiento está en una resistencia del amplificador diferencial",
    "los tres op-amp ideales ('O') resueltos en el MNA de producción, modo diferencial y común, y offsets por superposición", "AN"))


def _inamp(R, Rg, R3, R4, vd, vcm, d4=D0, vos1=D0, vos2=D0, vos3=D0, d3a=D0, d3b=D0, d4a=D0):
    c = Circuit("ia")
    M.add(c, "V", "VA", vcm + vd / 2 + vos1, {"+": "p1", "-": "0"})
    M.add(c, "V", "VB", vcm - vd / 2 + vos2, {"+": "p2", "-": "0"})
    M.add(c, "O", "O1", 0, {"+": "p1", "-": "n1", "o": "o1"})
    M.add(c, "O", "O2", 0, {"+": "p2", "-": "n2", "o": "o2"})
    M.add(c, "R", "Rf1", R, {"1": "o1", "2": "n1"})
    M.add(c, "R", "Rf2", R, {"1": "o2", "2": "n2"})
    M.add(c, "R", "Rg", Rg, {"1": "n1", "2": "n2"})
    M.add(c, "R", "R3a", R3 * (1 + d3a), {"1": "o1", "2": "a"})
    M.add(c, "R", "R4a", R4 * (1 + d4a), {"1": "a", "2": "out"})
    M.add(c, "R", "R3b", R3 * (1 + d3b), {"1": "o2", "2": "b"})
    M.add(c, "R", "R4b", R4 * (1 + d4), {"1": "b", "2": "bb"})
    M.add(c, "V", "V3", vos3, {"+": "bb", "-": "0"})
    M.add(c, "O", "O3", 0, {"+": "b", "-": "a", "o": "out"})
    return c


def calc_instrumentacion(r: str, rg: str, r3: str, r4: str, delta: str = "0.001", vos1: str = "0 V",
                         vos2: str = "0 V", vos3: str = "0 V"):
    """Ganancia, CMRR por desapareamiento y offset de salida de la instrumentación clásica."""
    calc = CALC["CI-CALC-instrumentacion"]
    R, Rg, R3, R4 = _q(r, "ohm", "R"), _q(rg, "ohm", "Rg"), _q(r3, "ohm", "R3"), _q(r4, "ohm", "R4")
    d = _num(delta, "delta")
    V1, V2, V3 = _q(vos1, "V", "Vos1"), _q(vos2, "V", "Vos2"), _q(vos3, "V", "Vos3")
    if min(R, Rg, R3, R4) <= 0 or abs(d) >= 1:
        raise EntradaInvalida("R, Rg, R3, R4 > 0 y |δ| < 1")
    tr = Traza()
    with con_precision():
        G1 = 1 + 2 * R / Rg
        K = R4 / R3
        G = G1 * K
        cm_aprox = G1 * (1 + K) / abs(d) if d != 0 else None            # una resistencia con error δ
        cm_peor4 = G1 * (1 + K) / (4 * abs(d)) if d != 0 else None      # cuatro resistencias con tolerancia δ en el peor sentido
        off = K * G1 * abs(V1 - V2) + (1 + K) * abs(V3)
        tr.anade("ganancia", "G = (1+2R/R_g)(R₄/R₃)", despues=f"G₁ = {G1}, K = {K}, G = {G}",
                 motivo="el primer paso da ganancia diferencial y 1 en modo común; el diferencial termina la resta")
        if cm_aprox is not None:
            tr.anade("cmrr", "CMRR ≈ G₁(1+K)/δ (una R) | G₁(1+K)/(4δ) (peor caso de 4 R)",
                     despues=f"{cm_aprox} ({20 * cm_aprox.log10()} dB); peor caso {cm_peor4}",
                     motivo="solo el segundo paso limita el CMRR (el primero lo multiplica por su ganancia diferencial)")
    ok, det = True, ""
    with con_precision():
        c = _inamp(R, Rg, R3, R4, Decimal(1), D0)
        Gm = abs(M.dc(c)[0]["out"])
        parts = [f"G (MNA) = {Gm}"]
        ok = _cerca(Gm, G, Decimal("1e-20"))
        if d != 0:
            Ad = abs(M.dc(_inamp(R, Rg, R3, R4, Decimal(1), D0, d4=d))[0]["out"])
            Ac = abs(M.dc(_inamp(R, Rg, R3, R4, D0, Decimal(1), d4=d))[0]["out"])
            cmrr_m = Ad / Ac
            err = abs(cmrr_m - cm_aprox) / cmrr_m
            # peor caso con las cuatro resistencias del diferencial desviadas en el sentido que más empeora
            args = dict(d3a=d, d3b=-d, d4a=-d, d4=d)
            Ad4 = abs(M.dc(_inamp(R, Rg, R3, R4, Decimal(1), D0, **args))[0]["out"])
            Ac4 = abs(M.dc(_inamp(R, Rg, R3, R4, D0, Decimal(1), **args))[0]["out"])
            cm4_m = Ad4 / Ac4
            err4 = abs(cm4_m - cm_peor4) / cm4_m
            ok = ok and err <= Decimal("0.01") and err4 <= Decimal("0.01")
            parts.append(f"CMRR (MNA, una R con δ = {d}) = {cmrr_m} (aproximación, error {err:.2e}); "
                         f"peor caso de cuatro R = {cm4_m} frente a {cm_peor4} (error {err4:.2e})")
        else:
            cmrr_m = None
        # offsets por superposición exacta
        off_m = abs(M.dc(_inamp(R, Rg, R3, R4, D0, D0, vos1=V1, vos2=V2, vos3=V3))[0]["out"])
        parts.append(f"offset de salida (MNA) = {off_m} V; cota {off} V")
        ok = ok and off_m <= off * (1 + Decimal("1e-20")) + Decimal("1e-40")
        det = "; ".join(parts) if ok else "DIFIERE: " + "; ".join(parts)
    return _res(calc, "G = (1+2R/R_g)(R₄/R₃)",
                {"G": G, "G1": G1, "K": K, "CMRR": cm_aprox, "CMRR_peor_caso_4R": cm_peor4, "CMRR_dB": None if cm_aprox is None else 20 * cm_aprox.log10(),
                 "CMRR_mna": cmrr_m, "offset_salida_cota": off, "offset_salida_mna": off_m},
                f"R={r}, Rg={rg}, R3={r3}, R4={r4}", tr, ok, det, "V/V", hipotesis=("op-amp ideales",))


# ---------------------------------------------------------------------------
# AN-19: Howland
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-howland", "analogico", "Fuente de corriente de Howland (V-I)",
    (("R1", "ohm"), ("R2", "ohm"), ("R3", "ohm"), ("R4", "ohm"), ("Vin", "V"), ("RL", "ohm"), ("Vsat", "V")),
    ("Io", "condicion", "Rout", "RL_max"),
    "con R₂/R₁ = R₃/R₄: I_o = −V_in/R₄ independiente de R_L; en general I_L = V_x(R₂/(R₁R₃) − 1/R₄) − V_inR₂/(R₁R₃)",
    "op-amp ideal; carga a tierra en el nodo no inversor; la compliance la fija ±V_sat",
    "MNA de producción con el op-amp ideal para varias cargas", "AN"))


def _howland(R1, R2, R3, R4, Vin, RL):
    c = Circuit("how")
    M.add(c, "V", "VI", Vin, {"+": "i", "-": "0"})
    M.add(c, "R", "R1", R1, {"1": "i", "2": "n"})
    M.add(c, "R", "R2", R2, {"1": "n", "2": "o"})
    M.add(c, "R", "R3", R3, {"1": "o", "2": "x"})
    M.add(c, "R", "R4", R4, {"1": "x", "2": "0"})
    M.add(c, "R", "RL", RL, {"1": "x", "2": "0"})
    M.add(c, "O", "O1", 0, {"+": "x", "-": "n", "o": "o"})
    return c


def calc_howland(r1: str, r2: str, r3: str, r4: str, vin: str, rl: str, vsat: str | None = None):
    """Corriente por la carga, condición de ajuste y resistencia de salida equivalente."""
    calc = CALC["CI-CALC-howland"]
    R1, R2, R3, R4, Vin, RL = (_q(x, u, n) for x, u, n in ((r1, "ohm", "R1"), (r2, "ohm", "R2"), (r3, "ohm", "R3"),
                                                          (r4, "ohm", "R4"), (vin, "V", "Vin"), (rl, "ohm", "RL")))
    if min(R1, R2, R3, R4, RL) <= 0:
        raise EntradaInvalida("R1…R4 y RL deben ser > 0")
    tr = Traza()
    with con_precision():
        g = R2 / (R1 * R3) - 1 / R4                      # coeficiente de V_x en I_L
        # I_L = V_x/R_L ⇒ V_x(1/R_L − g) = −V_in R₂/(R₁R₃) ⇒ V_x = −V_in(R₂/(R₁R₃))/(1/R_L − g)
        a = R2 / (R1 * R3)
        den = 1 / RL - g
        if den == 0:
            raise EntradaInvalida("1/R_L = R₂/(R₁R₃) − 1/R₄: el lazo es inestable (resistencia negativa exacta)")
        Vx = -Vin * a / den
        IL = Vx / RL
        ajustada = _cerca(R2 / R1, R3 / R4, Decimal("1e-30"))
        Io_ideal = -Vin / R4
        Rout = None if ajustada else (1 / g if g != 0 else None)
        Vo = Vx * (1 + R2 / R1) - (R2 / R1) * Vin
        RL_max = None
        if vsat is not None:
            Vs = _q(vsat, "V", "Vsat")
            if Vs <= 0:
                raise EntradaInvalida("Vsat > 0")
            # |V_o| ≤ V_sat con V_x = I_o·R_L (condición ajustada): V_o = I_o·R_L·(1+k) − k·V_in, k = R₂/R₁
            if ajustada and Io_ideal != 0:
                k = R2 / R1
                cand = [(k * Vin + sg * Vs) / (Io_ideal * (1 + k)) for sg in (1, -1)]
                cand = [x for x in cand if x >= 0]
                RL_max = min(cand) if cand else None
        tr.anade("howland", "I_L = V_x(R₂/(R₁R₃) − 1/R₄) − V_inR₂/(R₁R₃)", despues=f"I_L = {IL} A (ideal −V_in/R₄ = {Io_ideal} A); "
                 f"{'ajustada' if ajustada else 'DESAJUSTADA'}",
                 motivo="si R₂/R₁ = R₃/R₄ el término en V_x se anula y la corriente solo depende de V_in")
        if den < 0:
            tr.anade("estabilidad", "1/R_L − g < 0", despues="resistencia de salida equivalente negativa",
                     motivo="con desajuste la realimentación positiva domina para cargas altas: riesgo de inestabilidad")
    ok, det = True, ""
    with con_precision():
        v, _ = M.dc(_howland(R1, R2, R3, R4, Vin, RL))
        IL_m = v["x"] / RL
        ok = _cerca(IL_m, IL, Decimal("1e-20"))
        det = f"MNA con el op-amp ideal: I_L = {IL_m} A"
        if ajustada:
            varias = [abs(M.dc(_howland(R1, R2, R3, R4, Vin, RLx))[0]["x"] / RLx - Io_ideal) for RLx in (RL / 10, RL, RL * 10)]
            ok = ok and max(varias) <= Decimal("1e-20")
            det += "; con las tres cargas RL/10, RL, 10·RL la corriente no cambia"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "I_o = −V_in/R₄  (R₂/R₁ = R₃/R₄)",
                {"Io": IL, "Io_ideal": Io_ideal, "ajustada": ajustada, "condicion": f"R2/R1 = {R2 / R1}, R3/R4 = {R3 / R4}",
                 "Rout": Rout, "Vo": Vo, "Vx": Vx, "RL_max": RL_max, "coef_Vx": g},
                f"R1={r1}, R2={r2}, R3={r3}, R4={r4}, Vin={vin}, RL={rl}", tr, ok, det, "A",
                hipotesis=("op-amp ideal",))


# ---------------------------------------------------------------------------
# AN-24: OTA y CFA
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ota-cfa", "analogico", "OTA (g_m = I_abc/2V_T) y amplificador de realimentación en corriente (CFA)",
    (("Iabc", "A"), ("Vd", "V"), ("C", "F"), ("Rt", "ohm"), ("Ct", "F"), ("Rf", "ohm"), ("Rg", "ohm"), ("ri", "ohm")),
    ("gm", "Io", "fc_gmC", "BW_cfa", "G_cfa"),
    "OTA: I_o = I_abc·tanh(V_d/2V_T), g_m = I_abc/(2V_T); gm-C: f_c = g_m/(2πC); "
    "CFA: G = 1 + R_f/R_g, ω_p = [1 + (R_f+r_iG)/R_t]/[(R_f+r_iG)C_t] ≈ 1/(R_fC_t) (no depende de G)",
    "OTA lineal solo para |V_d| ≲ V_T/2; CFA con inversora de baja impedancia r_i y transimpedancia R_t‖C_t",
    "tanh por derivada numérica; CFA: MNA de CA con fuentes controladas (E, F) y búsqueda de −3 dB", "AN"))


def calc_ota_cfa(iabc: str | None = None, vd: str = "0 V", c: str | None = None, rt: str | None = None,
                 ct: str | None = None, rf: str | None = None, rg: str | None = None, ri: str = "50 ohm",
                 vt: str | None = None):
    """OTA y gm-C, y ancho de banda del CFA para dos ganancias."""
    calc = CALC["CI-CALC-ota-cfa"]
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    Vt = VT_300 if vt is None else _q(vt, "V", "Vt")
    pi = decimal_pi()
    with con_precision():
        if iabc is not None:
            Ia, Vd = _q(iabc, "A", "Iabc"), _q(vd, "V", "Vd")
            if Ia <= 0:
                raise EntradaInvalida("Iabc debe ser > 0")
            gm = Ia / (2 * Vt)
            e = (Vd / Vt).exp()
            Io = Ia * (e - 1) / (e + 1)                                  # tanh(Vd/2Vt) = (e^{Vd/Vt}−1)/(e^{Vd/Vt}+1)
            lineal = Io / (gm * Vd) if Vd != 0 else Decimal(1)
            out.update({"gm": gm, "Io": Io, "Io_lineal": gm * Vd, "linealidad": lineal})
            tr.anade("ota", "I_o = I_abc·tanh(V_d/2V_T)", despues=f"g_m = {gm} S; I_o = {Io} A (lineal {gm * Vd} A)",
                     motivo="el par diferencial del OTA satura: solo es lineal para entradas de pocos milivoltios")
            if c is not None:
                C = _q(c, "F", "C")
                out["fc_gmC"] = gm / (2 * pi * C)
                # gm-C: I = gm·V_in en C ⇒ H = gm/(sC) → polo en el origen con R de carga; con realimentación gm: fc = gm/2πC
                ok = ok and _cerca(out["fc_gmC"] * 2 * pi * C, gm, Decimal("1e-30"))
                tr.anade("gmC", "f_c = g_m/(2πC)", despues=f"{out['fc_gmC']} Hz", motivo="el integrador gm-C programable con I_abc")
            # segundo camino: g_m como derivada numérica de la tanh (Newton: sin usar la fórmula)
            h = Decimal("1e-9")
            f = lambda x: Ia * (((x / Vt).exp() - 1) / ((x / Vt).exp() + 1))
            gm_num = (f(h) - f(-h)) / (2 * h)
            ok = ok and abs(gm_num - gm) / gm <= Decimal("1e-12")
            partes.append("g_m coincide con la derivada numérica de I_abc·tanh(V_d/2V_T)")
        if rt is not None and ct is not None and rf is not None and rg is not None:
            Rt, Ct, Rf, Rg, ri_ = _q(rt, "ohm", "Rt"), _q(ct, "F", "Ct"), _q(rf, "ohm", "Rf"), _q(rg, "ohm", "Rg"), _q(ri, "ohm", "ri")
            if min(Rt, Ct, Rf, Rg, ri_) <= 0:
                raise EntradaInvalida("Rt, Ct, Rf, Rg, ri deben ser > 0")
            G = 1 + Rf / Rg
            Rtot = Rf + ri_ * G
            wp = (1 + Rtot / Rt) / (Rtot * Ct)
            bw = wp / (2 * pi)
            bw_aprox = 1 / (2 * pi * Rf * Ct)
            out.update({"G_cfa": G, "BW_cfa": bw, "BW_aprox_RfCt": bw_aprox, "Rtot": Rtot})
            tr.anade("cfa", "ω_p = [1 + (R_f+r_iG)/R_t]/[(R_f+r_iG)C_t]", despues=f"G = {G}, BW = {bw} Hz (≈ 1/(2πR_fC_t) = {bw_aprox} Hz)",
                     motivo="en un CFA el ancho de banda lo fija R_f (corriente de error que carga C_t), no la ganancia")
            # segundo camino: MNA de CA con buffers (E) y espejo de corriente (F)
            def cfa(G_rg):
                cc = Circuit("cfa")
                M.add(cc, "V", "VS", 1, {"+": "in", "-": "0"})
                M.add(cc, "E", "EB", 1, {"+": "ib", "-": "0"}, cp="in", cn="0")        # buffer de entrada
                M.add(cc, "R", "RI", ri_, {"1": "ib", "2": "inv"})
                M.add(cc, "R", "RF", Rf, {"1": "inv", "2": "out"})
                M.add(cc, "R", "RG", G_rg, {"1": "inv", "2": "0"})
                M.add(cc, "V", "VM", 0, {"+": "ib", "-": "ib2"})
                return cc
            # El esquema con VM complica el control: se usa la forma equivalente de lazo con CCCS sobre R_i
            def cfa2(Rg_):
                cc = Circuit("cfa2")
                M.add(cc, "V", "VS", 1, {"+": "in", "-": "0"})
                M.add(cc, "E", "EB", 1, {"+": "ibuf", "-": "0"}, cp="in", cn="0")
                M.add(cc, "V", "VM", 0, {"+": "ibuf", "-": "inv"})                    # mide la corriente de error por r_i
                M.add(cc, "R", "RI", ri_, {"1": "inv", "2": "inv"}) if False else None
                M.add(cc, "R", "RF", Rf, {"1": "inv", "2": "out"})
                M.add(cc, "R", "RG", Rg_, {"1": "inv", "2": "0"})
                # espejo: i_err sale de VM hacia inv; Z = R_t‖C_t en el nodo z
                M.add(cc, "F", "FM", 1, {"+": "z", "-": "0"}, control_ref="VM")
                M.add(cc, "R", "RT", Rt, {"1": "z", "2": "0"})
                M.add(cc, "C", "CT", Ct, {"1": "z", "2": "0"})
                M.add(cc, "E", "EO", 1, {"+": "out", "-": "0"}, cp="z", cn="0")
                return cc
            # resistencia r_i en serie con el buffer de entrada: se incluye dentro de la rama VM→inv
            def cfa3(Rg_):
                cc = Circuit("cfa3")
                M.add(cc, "V", "VS", 1, {"+": "in", "-": "0"})
                M.add(cc, "E", "EB", 1, {"+": "ibuf", "-": "0"}, cp="in", cn="0")
                M.add(cc, "V", "VM", 0, {"+": "ibuf", "-": "ia"})
                M.add(cc, "R", "RI", ri_, {"1": "ia", "2": "inv"})
                M.add(cc, "R", "RF", Rf, {"1": "inv", "2": "out"})
                M.add(cc, "R", "RG", Rg_, {"1": "inv", "2": "0"})
                M.add(cc, "F", "FM", 1, {"+": "z", "-": "0"}, control_ref="VM")
                M.add(cc, "R", "RT", Rt, {"1": "z", "2": "0"})
                M.add(cc, "C", "CT", Ct, {"1": "z", "2": "0"})
                M.add(cc, "E", "EO", 1, {"+": "out", "-": "0"}, cp="z", cn="0")
                return cc
            cc = cfa3(Rg)
            g0 = M.ac_mag(cc, "1e-3", "out")
            fex = M.menos3db(cc, "out", "1e-3", bw / 100, bw * 100, bajo=False, iters=60)
            err = abs(fex - bw) / fex
            out["BW_cfa_mna"] = fex
            out["G_cfa_mna"] = g0
            G_dc = G / (1 + Rtot / Rt)             # R_t finita baja la ganancia en continua
            ok = ok and abs(g0 - G_dc) / G_dc <= Decimal("1e-9") and err <= Decimal("0.01")
            partes.append(f"MNA de CA: G = {g0} (con R_t finita G/(1+R_tot/R_t) = {G_dc}), BW = {fex} Hz (error de la fórmula {err:.1e})")
            # el ancho de banda no depende de la ganancia: se cambia R_g (misma R_f)
            cc2 = cfa3(Rg / 10)
            G2 = 1 + Rf / (Rg / 10)
            bw2 = M.menos3db(cc2, "out", "1e-3", bw / 100, bw * 100, bajo=False, iters=60)
            out["BW_cfa_otra_ganancia_mna"] = bw2
            out["G_cfa_otra"] = G2
            ok = ok and bw2 / fex <= Decimal("1.5") and bw2 / fex >= Decimal("0.3")
            partes.append(f"con R_g/10 (G = {G2}) el ancho de banda pasa de {fex} a {bw2} Hz: casi no cambia")
        if not out:
            raise EntradaInvalida("da Iabc y/o (Rt, Ct, Rf, Rg)")
    det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "g_m = I_abc/(2V_T) | ω_p ≈ 1/(R_fC_t)", out, "OTA/CFA", tr, ok, det, "S",
                hipotesis=("OTA en zona lineal", "CFA de un polo"))


__all__ = ["calc_conversion_amplificador", "calc_cascode", "calc_par_diferencial", "calc_etapa_potencia",
           "calc_polos_inferiores", "calc_instrumentacion", "calc_howland", "calc_ota_cfa"]
