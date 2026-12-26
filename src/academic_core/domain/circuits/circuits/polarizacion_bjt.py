# SPDX-License-Identifier: MIT
"""Polarización y pequeña señal del BJT (CCE-21/26, AC-12/43, DEV-22/24/25).

* ``calc_bjt_polarizacion``   base fija, realimentación de colector o divisor; recta de carga.
* ``calc_bjt_diseno``         diseño del punto Q con el criterio ``I_2 = 10·I_B``.
* ``clasifica_region_bjt``    región desde las tensiones de los terminales (NPN o PNP).
* ``calc_bjt_configuraciones`` EC / CC / BC con ``R_s`` y ``R_L``.
* ``calc_frecuencias_bjt``    ``f_L`` por constantes de tiempo en cortocircuito y ``f_H`` por Miller,
  contrastadas con la respuesta exacta |H(jω)| (mpmath).

Segundos caminos: motor de Newton de producción con ``I_S`` calibrada al punto hallado,
resolución exacta en ``Fraction`` del circuito de pequeña señal y barrido en frecuencia exacto.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca, _dec, _frac, _par
from academic_core.domain.circuits.units import Quantity, parse_unit

VBE_DEF = Decimal("0.7")
VCESAT = Decimal("0.2")


# ---------------------------------------------------------------------------
# Polarización: base fija, realimentación de colector y divisor
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-polarizacion", "dispositivos", "BJT: polarización y recta de carga DC",
    (("Vcc", "V"), ("RB", "ohm"), ("RC", "ohm"), ("RE", "ohm"), ("beta", "1"), ("topologia", "txt")),
    ("IB", "IC", "VCE", "region", "recta", "estabilidad"),
    "base fija: I_B = (V_CC−V_BE)/(R_B+(β+1)R_E); realimentación: I_B = (V_CC−V_BE)/(R_F+(β+1)(R_C+R_E)); "
    "divisor: Thévenin en la base",
    "región activa directa con V_BE fijo; si V_CE < V_CE,sat se informa saturación y se recalcula con V_CE,sat",
    "Newton de producción (Ebers–Moll) con I_S calibrada para pasar por el punto hallado", "DE"))


def _newton_bjt(vcc, rb_b, rf, rc, re, r2, beta, vbe, ic_obj, vbb=None):
    """Q con Ebers–Moll: ``I_S`` tal que ``V_BE`` produce ``ic_obj``; devuelve (V_C, V_E, V_B)."""
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    vt = Decimal("0.02585")
    i_s = ic_obj / (vbe / vt).exp()
    c = Circuit("bjt-pol")
    P = lambda x, u: Quantity(x, parse_unit(u))
    c.add(Component("V1", "V", P(vcc, "V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R3", "R", P(rc, "ohm"), {"1": "vcc", "2": "c"}))
    if rf is not None:                                   # realimentación colector → base
        c.add(Component("R1", "R", P(rf, "ohm"), {"1": "c", "2": "b"}))
    else:
        if vbb is not None:
            c.add(Component("V2", "V", P(vbb, "V"), {"+": "vbb", "-": "0"}))
        c.add(Component("R1", "R", P(rb_b, "ohm"), {"1": "vcc" if vbb is None else "vbb", "2": "b"}))
    if r2 is not None:
        c.add(Component("R2", "R", P(r2, "ohm"), {"1": "b", "2": "0"}))
    n_e = "0"
    if re > 0:
        c.add(Component("R4", "R", P(re, "ohm"), {"1": "e", "2": "0"}))
        n_e = "e"
    one = P(Decimal(1), "1")
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": n_e}, {
        "polarity": "NPN", "Is": P(i_s, "A"), "Bf": P(beta, "1"), "Br": P(Decimal("1e-3"), "1"),
        "Nf": one, "Nr": one, "Vt": P(vt, "V")}))
    sol = solve_nonlinear_dc(c)
    if sol.status != NonlinearStatus.CONVERGED:
        raise RuntimeError(str(sol.status))
    v = {n.node: n.voltage.to_base() for n in sol.node_voltages}
    return v["c"], v.get("e", Decimal(0)), v["b"]


def calc_bjt_polarizacion(vcc: str, rc: str, beta: str, rb: str | None = None, re: str = "0 ohm",
                          topologia: str = "base_fija", r2: str | None = None,
                          vbe: str = "0.7 V", vbb: str | None = None):
    """Punto Q según la topología y su recta de carga; ``rb`` es ``R_B`` o ``R_F`` (o ``R_1`` del divisor). ``vbb``, si la base tiene su propia fuente."""
    calc = CALC["CI-CALC-bjt-polarizacion"]
    top = topologia.strip().lower()
    if top not in ("base_fija", "realimentacion", "divisor"):
        raise EntradaInvalida("topología: base_fija, realimentacion o divisor")
    Vcc, RC, RE = _q(vcc, "V", "Vcc"), _q(rc, "ohm", "RC"), _q(re, "ohm", "RE")
    B, Vbe = _num(beta, "beta"), _q(vbe, "V", "VBE")
    if rb is None:
        raise EntradaInvalida("falta rb (R_B, R_F o R_1)")
    RB = _q(rb, "ohm", "RB")
    R2 = _q(r2, "ohm", "R2") if r2 is not None else None
    Vbb = _q(vbb, "V", "VBB") if vbb is not None else None
    if Vbb is not None and top != "base_fija":
        raise EntradaInvalida("una fuente propia de la base solo va con la base fija")
    if top == "divisor" and R2 is None:
        raise EntradaInvalida("el divisor necesita r2")
    if min(Vcc, RC, RB, B, Vbe) <= 0 or RE < 0 or (R2 is not None and R2 <= 0):
        raise EntradaInvalida("Vcc, RC, RB, β, V_BE > 0; RE ≥ 0")
    tr = Traza()
    with con_precision():
        def activa(vth, rth, rc_efectiva_fb=Decimal(0)):
            ib = (vth - Vbe) / (rth + (B + 1) * (RE + rc_efectiva_fb))
            return ib
        if top == "base_fija":
            vth, rth = Vcc if Vbb is None else Vbb, RB
            ib = activa(vth, rth)
            f_ib = lambda ib_: ib_
        elif top == "realimentacion":
            ib = (Vcc - Vbe) / (RB + (B + 1) * (RC + RE))
        else:
            vth, rth = Vcc * R2 / (RB + R2), RB * R2 / (RB + R2)
            ib = activa(vth, rth)
        if ib <= 0:
            region, ib, ic, vce = "corte", Decimal(0), Decimal(0), Vcc
        else:
            ic = B * ib
            ie = (B + 1) * ib
            if top == "realimentacion":
                vce = Vcc - (ic + ib) * RC - ie * RE
            else:
                vce = Vcc - ic * RC - ie * RE
            region = "activa"
            if vce < VCESAT:
                region = "saturación"
                ic = (Vcc - VCESAT) / (RC + RE * (B + 1) / B) if top != "realimentacion" else \
                    (Vcc - VCESAT) / (RC + RE)
                vce = VCESAT
        recta_vcc, recta_ic = Vcc, Vcc / (RC + RE) if RC + RE > 0 else None
        # estabilidad: sensibilidad de I_C a β (S = (dIC/dβ)·β/IC) por diferencia finita
        est = None
        if region == "activa":
            def ic_de(bb):
                if top == "realimentacion":
                    return bb * (Vcc - Vbe) / (RB + (bb + 1) * (RC + RE))
                return bb * (vth - Vbe) / (rth + (bb + 1) * RE)
            h = B * Decimal("1e-8")
            est = (ic_de(B + h) - ic_de(B - h)) / (2 * h) * B / ic
        tr.anade("ib", f"topología {top}", despues=f"I_B = {ib} A, I_C = {ic} A",
                 motivo="se supone región activa con V_BE fijo y se comprueba V_CE al final")
        tr.anade("region", "V_CE ≥ V_CE,sat", despues=f"V_CE = {vce} V → {region}",
                 motivo="una saturación invalida I_C = β·I_B y obliga a reducir I_C")
        if recta_ic is not None:
            tr.anade("recta", "V_CE = V_CC − I_C(R_C+R_E)",
                     despues=f"cortes: V_CE = {recta_vcc} V e I_C = {recta_ic} A",
                     motivo="el punto Q está sobre la recta de carga DC")
    ok, det = True, ""
    if region == "activa":
        try:
            vc, ve, vb = _newton_bjt(Vcc, RB, RB if top == "realimentacion" else None, RC, RE,
                                     R2 if top == "divisor" else None, B, Vbe, ic, Vbb)
            ic_m = (Vcc - vc) / RC
            if top == "realimentacion":
                ic_m = (Vcc - vc) / RC - ib                 # I_C = corriente de RC − I_B
            ok = abs((vc - ve) - vce) <= Decimal("1e-4") * max(Decimal(1), abs(vce))
            det = f"el Newton de producción con I_S calibrada da V_CE = {vc - ve} V"
            if not ok:
                det = f"DIFIERE: Newton V_CE = {vc - ve} V frente a {vce} V"
        except Exception as exc:
            ok, det = False, f"el Newton de producción falló: {exc}"
    elif region == "saturación":
        ok, det = False, "FUERA DE RANGO: saturación; I_C = β·I_B no vale y no hay segundo camino activo"
    else:
        ok, det = True, "corte: I_C = 0 y V_CE = V_CC (trivial)"
    return _res(calc, "I_B = (V_th − V_BE)/(R_th + (β+1)R_E)",
                {"IB": ib, "IC": ic, "VCE": vce, "region": region, "recta_VCE0": recta_vcc,
                 "recta_IC0": recta_ic, "estabilidad_beta": est, "topologia": top},
                f"Vcc={vcc}, RC={rc}, RB={rb}, RE={re}, β={beta}" + (f", VBB={vbb}" if vbb is not None else ""), tr, ok, det, "A",
                hipotesis=("V_BE fijo", "β constante", "sin efecto Early"))


# ---------------------------------------------------------------------------
# Diseño del punto Q
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-diseno", "dispositivos", "BJT: diseño del punto Q con divisor",
    (("Vcc", "V"), ("IC", "A"), ("VCE", "V"), ("beta", "1"), ("VE", "V"), ("k", "1")),
    ("RE", "RC", "R1", "R2", "VB", "IB", "I2"),
    "R_E = V_E/I_E; R_C = (V_CC−V_CE−V_E)/I_C; I_2 = k·I_B; R_2 = V_B/I_2; R_1 = (V_CC−V_B)/(I_2+I_B)",
    "región activa, V_BE fijo; V_E por defecto V_CC/10 (regla de estabilidad); k = 10",
    "calc_bjt_polarizacion con el divisor diseñado devuelve I_C y V_CE", "DE"))


def calc_bjt_diseno(vcc: str, ic: str, vce: str, beta: str, ve: str | None = None,
                    k: str = "10", vbe: str = "0.7 V"):
    """``R_E``, ``R_C``, ``R_1`` y ``R_2`` que dan ``(I_C, V_CE)``."""
    calc = CALC["CI-CALC-bjt-diseno"]
    Vcc, Ic, Vce = _q(vcc, "V", "Vcc"), _q(ic, "A", "IC"), _q(vce, "V", "VCE")
    B, K, Vbe = _num(beta, "beta"), _num(k, "k"), _q(vbe, "V", "VBE")
    Ve = _q(ve, "V", "VE") if ve is not None else Vcc / 10
    if min(Vcc, Ic, Vce, B, K, Vbe, Ve) <= 0:
        raise EntradaInvalida("Vcc, IC, VCE, β, k, V_BE y V_E deben ser > 0")
    tr = Traza()
    with con_precision():
        Ie, Ib = Ic * (B + 1) / B, Ic / B
        RE = Ve / Ie
        RC = (Vcc - Vce - Ve) / Ic
        if RC <= 0:
            raise EntradaInvalida(f"V_CC − V_CE − V_E = {Vcc - Vce - Ve} V ≤ 0: no cabe esa excursión")
        if Vce < VCESAT:
            raise EntradaInvalida("V_CE < V_CE,sat: el punto sería de saturación")
        Vb = Ve + Vbe
        I2 = K * Ib
        R2 = Vb / I2
        R1 = (Vcc - Vb) / (I2 + Ib)
        if R1 <= 0:
            raise EntradaInvalida("V_B ≥ V_CC: el divisor no es realizable")
        tr.anade("emisor", "R_E = V_E/I_E; R_C = (V_CC−V_CE−V_E)/I_C", despues=f"R_E = {RE} Ω, R_C = {RC} Ω",
                 motivo="V_E fijo sobre V_CC/10 hace al punto poco sensible a V_BE y β")
        tr.anade("divisor", "I_2 = k·I_B; R_2 = V_B/I_2; R_1 = (V_CC−V_B)/(I_2+I_B)",
                 despues=f"R_1 = {R1} Ω, R_2 = {R2} Ω",
                 motivo="una corriente de divisor k veces I_B hace al divisor casi rígido")
    r = calc_bjt_polarizacion(f"{Vcc} V", f"{RC} ohm", f"{B}", f"{R1} ohm", f"{RE} ohm", "divisor",
                              f"{R2} ohm", f"{Vbe} V")
    with con_precision():
        ok = _cerca(r.valor["IC"], Ic, Decimal("1e-20")) and _cerca(r.valor["VCE"], Vce, Decimal("1e-20"))
    det = (f"el análisis inverso devuelve I_C = {r.valor['IC']} A y V_CE = {r.valor['VCE']} V" if ok
           else f"DIFIERE: {r.valor['IC']} A, {r.valor['VCE']} V")
    return _res(calc, "I_2 = k·I_B", {"RE": RE, "RC": RC, "R1": R1, "R2": R2, "VB": Vb, "IB": Ib,
                                       "I2": I2, "analisis": r.valor},
                f"Vcc={vcc}, IC={ic}, VCE={vce}, β={beta}", tr, ok, det, "Ω",
                hipotesis=("región activa", "V_BE fijo"))


# ---------------------------------------------------------------------------
# Región desde las tensiones
# ---------------------------------------------------------------------------

def clasifica_region_bjt(vb: str, ve: str, vc: str, polaridad: str = "NPN",
                         vgamma: str = "0.6 V") -> dict:
    """Región por el estado de las uniones; PNP con los signos cambiados."""
    pol = polaridad.strip().upper()
    if pol not in ("NPN", "PNP"):
        raise EntradaInvalida("polaridad: NPN o PNP")
    B, E, C = _q(vb, "V", "VB"), _q(ve, "V", "VE"), _q(vc, "V", "VC")
    G = _q(vgamma, "V", "Vγ")
    if G <= 0:
        raise EntradaInvalida("Vγ > 0")
    s = 1 if pol == "NPN" else -1
    vbe, vbc = s * (B - E), s * (B - C)
    be, bc = vbe >= G, vbc >= G
    region = {(True, False): "activa directa", (True, True): "saturación",
              (False, False): "corte", (False, True): "activa inversa"}[(be, bc)]
    # invariante independiente: intercambiar C↔E convierte directa en inversa y viceversa
    espejo = {"activa directa": "activa inversa", "activa inversa": "activa directa"}
    de_nuevo = {(True, False): "activa directa", (True, True): "saturación",
                (False, False): "corte", (False, True): "activa inversa"}[(vbc >= G, vbe >= G)]
    ok = espejo.get(region, region) == de_nuevo
    return {"region": region, "VBE": vbe, "VBC": vbc, "union_BE": "directa" if be else "inversa",
            "union_BC": "directa" if bc else "inversa", "invariante_espejo": ok}


# ---------------------------------------------------------------------------
# EC / CC / BC con R_s y R_L
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-configuraciones", "dispositivos", "BJT: EC, CC y BC con R_s y R_L",
    (("config", "ec|cc|bc"), ("gm", "S"), ("beta", "1"), ("RC", "ohm"), ("RE", "ohm"),
     ("Rs", "ohm"), ("RL", "ohm"), ("RB", "ohm")),
    ("Rin", "Avo", "Av", "Avs", "Rout", "Ai"),
    "EC (R_E sin desacoplar): A_vs = −β(R_C∥R_L)/(R_s+r_π+(β+1)R_E); CC: A_v = (β+1)R'_E/(r_π+(β+1)R'_E); "
    "BC: A_v = g_m(R_C∥R_L)",
    "híbrido-π sin r_o ni capacidades; r_x = 0",
    "el circuito de pequeña señal resuelto exacto en Fraction (nodal + fuente de prueba)", "DE"))


def _ps_exacto(config, gm, rpi, rc, re, rs, rl, rb):
    """Pequeña señal exacta (Fraction): devuelve (Rin, Avs, Rout) por nodal en vs y con fuente de prueba."""
    f = Fraction
    g = lambda r: 0 if r is None else (1 / r if r else 10**18)       # 0 Ω = cortocircuito
    ys = 1 / rs if rs else 10**18
    # nodos: 1 = nodo de la fuente tras R_s (entrada), b, e, c
    def resuelve(excitacion):
        # índices: in, b, e, c
        A = [[f(0)] * 4 for _ in range(4)]
        z = [f(0)] * 4
        def cond(i, j, y):
            A[i][i] += y
            if j is not None:
                A[j][j] += y
                A[i][j] -= y
                A[j][i] -= y
        gpi = 1 / rpi
        if config == "ec":
            cond(1, 2, gpi); cond(1, None, g(rb)); cond(2, None, g(re)); cond(3, None, g(rc)); cond(3, None, g(rl))
            # gm·vπ saliendo de c hacia e
            A[3][1] += gm; A[3][2] -= gm; A[2][1] -= gm; A[2][2] += gm
            ent = 1
        elif config == "cc":
            cond(1, 2, gpi); cond(1, None, g(rb)); cond(2, None, g(re)); cond(2, None, g(rl)); cond(3, None, g(rc) if rc else 10**18)
            A[3][1] += gm; A[3][2] -= gm; A[2][1] -= gm; A[2][2] += gm
            ent = 1
        else:                                               # bc: base a masa
            cond(2, None, g(re)); cond(3, None, g(rc)); cond(3, None, g(rl))
            cond(1, None, 10**18)                           # base ≈ masa (conductancia enorme, exacta en Fraction)
            cond(1, 2, gpi)
            A[3][1] += gm; A[3][2] -= gm; A[2][1] -= gm; A[2][2] += gm
            ent = 2
        # nodo 0 (fuente tras Rs) forzado por excitación: añade Rs entre 0 y ent
        return A, z, ent, None
    # Para evitar ambigüedad se resuelve cada magnitud con su propio sistema 4×4 construido a mano:
    def sistema(modo):
        # modo "vs": fuente vs=1 con Rs en serie; modo "rin": fuente de corriente 1 A en la entrada;
        # modo "rout": fuente de corriente 1 A en la salida con vs=0 (Rs a masa) y sin RL.
        A, z, ent, y = resuelve(modo)
        A = [fila[:] for fila in A]
        # quita el término cond(0,1,0) espurio (cero) — el nodo 0 no se usa: se elimina la fila/columna 0
        idx = [1, 2, 3]
        M = [[A[i][j] for j in idx] for i in idx]
        zz = [z[i] for i in idx]
        e = idx.index(ent)
        out = 1 if config == "cc" else 2
        if modo == "vs":
            M[e][e] += ys; zz[e] += ys               # Norton: vs/Rs en paralelo con 1/Rs
        elif modo == "rin":
            zz[e] += 1
        else:
            M[e][e] += ys
            M[out][out] -= g(rl)                              # quita la carga
            zz[out] += 1
        return M, zz, e, out
    M, zz, e, out = sistema("rin")
    rin = gauss(M, zz)[e]                                    # tensión en la entrada para 1 A ⇒ R_in
    M, zz, e, out = sistema("vs")
    avs = gauss(M, zz)[out]
    M, zz, e, out = sistema("rout")
    rout = gauss(M, zz)[out]
    return rin, avs, rout


def calc_bjt_configuraciones(config: str, gm: str, beta: str, rc: str = "inf", re: str = "inf",
                             rs: str = "0 ohm", rl: str = "inf", rb: str = "inf"):
    """Parámetros de pequeña señal de la etapa; ``rc``/``rl``/``rb`` pueden ser ``inf`` (abiertos).

    En emisor común ``re`` es la parte **sin desacoplar**: si no se da, el emisor va a masa en alterna."""
    calc = CALC["CI-CALC-bjt-configuraciones"]
    cfg = config.strip().lower()
    if cfg not in ("ec", "cc", "bc"):
        raise EntradaInvalida("config: ec, cc o bc")
    from academic_core.domain.circuits.circuits.etapas import _carga
    Gm, B = _q(gm, "S", "gm"), _num(beta, "beta")
    RC, RE, RL, RB = _carga(rc, "RC"), _carga(re, "RE"), _carga(rl, "RL"), _carga(rb, "RB")
    Rs = _q(rs, "ohm", "Rs")
    if Gm <= 0 or B <= 0 or Rs < 0:
        raise EntradaInvalida("g_m, β > 0 y R_s ≥ 0")
    if cfg == "ec" and RC is None:
        raise EntradaInvalida("el emisor común necesita R_C")
    if cfg == "ec" and RE is None:
        RE = Decimal(0)
    if cfg == "cc" and RE is None:
        raise EntradaInvalida("el colector común necesita R_E")
    if cfg == "bc" and (RC is None or RE is None):
        raise EntradaInvalida("la base común necesita R_C y R_E (R_E de polarización)")
    tr = Traza()
    with con_precision():
        rpi = B / Gm
        rcl = _par(RC, RL) if RC is not None else RL
        rel = _par(RE, RL) if RE is not None else RL
        if cfg == "ec":
            rin_t = rpi + (B + 1) * RE
            rin = _par(rin_t, RB)
            avo = -B * (RC) / rin_t
            av = -B * rcl / rin_t
            avs = av * rin / (rin + Rs)
            rout = RC
            motivo = "R_E sin desacoplar reflejada ×(β+1) en la base: baja la ganancia y sube R_in"
        elif cfg == "cc":
            rin_t = rpi + (B + 1) * rel
            rin = _par(rin_t, RB)
            av = (B + 1) * rel / rin_t
            avo = (B + 1) * RE / (rpi + (B + 1) * RE)
            avs = av * rin / (rin + Rs)
            rsb = _par(Rs, RB) if RB is not None else Rs
            rout = _par(RE, (rpi + rsb) / (B + 1))
            motivo = "el seguidor tiene ganancia < 1, R_in alta y R_out baja (fuente reflejada ÷(β+1))"
        else:
            re_t = rpi / (B + 1)
            rin = _par(RE, re_t)
            avo = Gm * RC
            av = Gm * rcl
            avs = av * rin / (rin + Rs)
            rout = RC
            motivo = "la base común no invierte, tiene R_in baja (≈ r_e) y la misma ganancia de tensión que EC"
        tr.anade("modelo", "g_m, r_π = β/g_m", despues=f"r_π = {rpi} Ω", motivo="híbrido-π sin r_o")
        tr.anade(cfg, f"configuración {cfg.upper()}",
                 despues=f"R_in = {rin} Ω, A_vo = {avo}, A_v = {av}, A_vs = {avs}, R_out = {rout} Ω",
                 motivo=motivo)
    with con_precision():
        # segundo camino: nodal exacto del circuito de pequeña señal
        f = lambda x: None if x is None else _frac(x)
        rin_e, avs_e, rout_e = _ps_exacto(cfg, _frac(Gm), _frac(rpi), f(RC), f(RE), f(Rs) if Rs else Fraction(0),
                                          f(RL), f(RB))
        ok = (_cerca(rin, _dec(rin_e), Decimal("1e-15")) and _cerca(avs, _dec(avs_e), Decimal("1e-15"))
              and _cerca(rout, _dec(rout_e), Decimal("1e-15")))
    det = ("el nodal exacto (Fraction) reproduce R_in, A_vs y R_out" if ok else
           f"DIFIERE: nodal R_in={_dec(rin_e)}, A_vs={_dec(avs_e)}, R_out={_dec(rout_e)}")
    return _res(calc, "A_vs = A_v·R_in/(R_in+R_s)",
                {"config": cfg, "Rin": rin, "Avo": avo, "Av": av, "Avs": avs, "Rout": rout, "r_pi": rpi},
                f"{cfg.upper()}: gm={gm}, β={beta}, Rs={rs}, RL={rl}", tr, ok, det, "V/V",
                hipotesis=("híbrido-π", "sin r_o", "sin capacidades"))



# ---------------------------------------------------------------------------
# f_L (constantes de tiempo en cortocircuito) y f_H (Miller) del emisor común
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-frecuencias", "dispositivos", "EC: f_L por constantes de tiempo y f_H por Miller",
    (("gm", "S"), ("beta", "1"), ("Rs", "ohm"), ("RB", "ohm"), ("RC", "ohm"), ("RE", "ohm"),
     ("RL", "ohm"), ("C1", "F"), ("C2", "F"), ("CE", "F"), ("Cpi", "F"), ("Cmu", "F")),
    ("fL", "fH", "tau_C1", "tau_C2", "tau_CE", "fL_exacta", "fH_exacta", "error_fL", "error_fH"),
    "ω_L ≈ Σ 1/(R_iC_i) con las demás C en cortocircuito; ω_H ≈ 1/(R_th·C_in + R'_L·C_out) con Miller",
    "emisor común con R_E desacoplada por C_E; estimaciones, válidas con un polo claramente dominante",
    "−3 dB de |H(jω)| exacta del circuito completo (nodal con Fraction complejas y bisección)", "DE"))


class _C:
    """Complejo racional exacto (suficiente para el nodal en jω)."""
    __slots__ = ("r", "i")

    def __init__(self, r=Fraction(0), i=Fraction(0)):
        self.r, self.i = Fraction(r), Fraction(i)

    def __add__(s, o): return _C(s.r + o.r, s.i + o.i)
    def __sub__(s, o): return _C(s.r - o.r, s.i - o.i)
    def __mul__(s, o): return _C(s.r * o.r - s.i * o.i, s.r * o.i + s.i * o.r)
    def mod2(s): return s.r * s.r + s.i * s.i

    def __truediv__(s, o):
        d = o.mod2()
        return _C((s.r * o.r + s.i * o.i) / d, (s.i * o.r - s.r * o.i) / d)


def _resuelve_c(A, b):
    n = len(b)
    M = [fila[:] + [b[i]] for i, fila in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: M[r][col].mod2())
        if M[piv][col].mod2() == 0:
            raise ZeroDivisionError("sistema singular")
        M[col], M[piv] = M[piv], M[col]
        for fila in range(col + 1, n):
            fct = M[fila][col] / M[col][col]
            for k in range(col, n + 1):
                M[fila][k] = M[fila][k] - fct * M[col][k]
    x = [None] * n
    for i in range(n - 1, -1, -1):
        acc = M[i][n]
        for k in range(i + 1, n):
            acc = acc - M[i][k] * x[k]
        x[i] = acc / M[i][i]
    return x


def _ganancia2(w, p):
    """|v_o/v_s|² del EC completo a ω = ``w`` (Fraction)."""
    jw = _C(0, w)
    cond = lambda y: _C(y)
    ns, b, e, c, o = range(5)
    A = [[_C() for _ in range(5)] for _ in range(5)]
    def stamp(i, j, y):
        A[i][i] = A[i][i] + y
        if j is not None:
            A[j][j] = A[j][j] + y
            A[i][j] = A[i][j] - y
            A[j][i] = A[j][i] - y
    stamp(ns, None, cond(1 / p["Rs"]))
    stamp(ns, b, jw * _C(p["C1"]))
    stamp(b, None, cond(1 / p["RB"]) if p["RB"] else _C())
    stamp(b, e, cond(1 / p["rpi"]) + jw * _C(p["Cpi"]))
    stamp(b, c, jw * _C(p["Cmu"]))
    stamp(e, None, cond(1 / p["RE"]) + jw * _C(p["CE"]) if p["RE"] else jw * _C(p["CE"]))
    stamp(c, None, cond(1 / p["RC"]))
    stamp(c, o, jw * _C(p["C2"]))
    stamp(o, None, cond(1 / p["RL"]))
    gm = _C(p["gm"])
    A[c][b] = A[c][b] + gm; A[c][e] = A[c][e] - gm            # gm·vπ sale de c hacia e
    A[e][b] = A[e][b] - gm; A[e][e] = A[e][e] + gm
    rhs = [_C() for _ in range(5)]
    rhs[ns] = cond(1 / p["Rs"])
    v = _resuelve_c(A, rhs)
    return v[o].mod2()


def _menos3db(p, lo, hi, bajo: bool, ref2):
    """ω con |H|² = ref2/2 por bisección geométrica exacta; ``bajo``: |H|² crece con ω en [lo, hi]."""
    objetivo = ref2 / 2
    for _ in range(70):
        mid = ((lo + hi) / 2).limit_denominator(10**15)
        g = _ganancia2(mid, p)
        if (g < objetivo) == bajo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def calc_frecuencias_bjt(gm: str, beta: str, rs: str, rb: str, rc: str, re: str, rl: str,
                         c1: str, c2: str, ce: str, cpi: str, cmu: str):
    """``f_L`` y ``f_H`` aproximadas y exactas del emisor común con ``C_E``."""
    calc = CALC["CI-CALC-bjt-frecuencias"]
    Gm, B = _q(gm, "S", "gm"), _num(beta, "beta")
    Rs, RB, RC, RE, RL = (_q(x, "ohm", n) for x, n in ((rs, "Rs"), (rb, "RB"), (rc, "RC"), (re, "RE"), (rl, "RL")))
    C1, C2, CE, Cpi, Cmu = (_q(x, "F", n) for x, n in
                            ((c1, "C1"), (c2, "C2"), (ce, "CE"), (cpi, "Cπ"), (cmu, "Cμ")))
    if min(Gm, B, Rs, RB, RC, RE, RL, C1, C2, CE, Cpi, Cmu) <= 0:
        raise EntradaInvalida("todos los parámetros deben ser > 0")
    tr = Traza()
    with con_precision():
        rpi = B / Gm
        r1 = Rs + _par(RB, rpi)
        t1 = C1 * r1
        t2 = C2 * (RC + RL)
        rbs = _par(Rs, RB)
        tE = CE * _par(RE, (rpi + rbs) / (B + 1))
        wl = 1 / t1 + 1 / t2 + 1 / tE
        pi = Decimal("3.14159265358979323846264338327950288")
        fl = wl / (2 * pi)
        rl_ = _par(RC, RL)
        miller = 1 + Gm * rl_
        cin = Cpi + Cmu * miller
        rth = _par(rbs, rpi)
        cout = Cmu * (1 + 1 / (Gm * rl_))
        th = rth * cin + rl_ * cout
        fh = 1 / (2 * pi * th)
        tr.anade("fL", "ω_L ≈ 1/(R₁C₁) + 1/(R₂C₂) + 1/(R_EC_E)",
                 despues=f"τ_C1 = {t1} s, τ_C2 = {t2} s, τ_CE = {tE} s ⇒ f_L ≈ {fl} Hz",
                 motivo="cada condensador de acoplo o desacoplo añade un polo bajo: se suman sus "
                        "constantes con los demás en cortocircuito (la estimación domina el mayor)")
        tr.anade("fH", "C_in = C_π + C_μ(1+g_mR'_L); ω_H ≈ 1/(R_thC_in + R'_LC_out)",
                 despues=f"Miller ×{miller}, C_in = {cin} F ⇒ f_H ≈ {fh} Hz",
                 motivo="C_μ une entrada y salida de un amplificador inversor: se ve multiplicada por 1+|A_v|")
    # segundo camino: |H(jω)| exacta del circuito completo y -3 dB por bisección
    f = _frac
    p = {"gm": f(Gm), "rpi": f(rpi), "Rs": f(Rs), "RB": f(RB), "RC": f(RC), "RE": f(RE), "RL": f(RL),
         "C1": f(C1), "C2": f(C2), "CE": f(CE), "Cpi": f(Cpi), "Cmu": f(Cmu)}
    wl_f, wh_f = f(wl), f(1 / th)
    # banda media: geométrica entre ω_L y ω_H estimadas
    mitad = f((wl / th).sqrt())
    ref2 = _ganancia2(mitad, p)
    wl_ex = _menos3db(p, wl_f / 1000, mitad, True, ref2)
    wh_ex = _menos3db(p, mitad, wh_f * 1000, False, ref2)
    fl_ex, fh_ex = _dec(wl_ex) / (2 * pi), _dec(wh_ex) / (2 * pi)
    e_l, e_h = abs(fl - fl_ex) / fl_ex, abs(fh - fh_ex) / fh_ex
    ok = e_l <= Decimal("0.25") and e_h <= Decimal("0.25") and wl < 1 / th
    det = (f"f_L: estimada {fl} Hz frente a exacta {fl_ex} Hz (error {e_l:.3}); "
           f"f_H: {fh} Hz frente a {fh_ex} Hz (error {e_h:.3})")
    if not ok:
        det = "FUERA DE RANGO: sin polo dominante o bandas solapadas; " + det
    return _res(calc, "ω_L ≈ Σ1/(R_iC_i); ω_H ≈ 1/(R_thC_in + R'_LC_out)",
                {"fL": fl, "fH": fh, "tau_C1": t1, "tau_C2": t2, "tau_CE": tE, "miller": miller,
                 "Cin": cin, "fL_exacta": fl_ex, "fH_exacta": fh_ex, "error_fL": e_l, "error_fH": e_h,
                 "ancho_banda": fh - fl},
                f"gm={gm}, β={beta}, C1={c1}, C2={c2}, CE={ce}, Cπ={cpi}, Cμ={cmu}", tr, ok, det, "Hz",
                hipotesis=("estimación por constantes de tiempo", "polo dominante en cada extremo"))


__all__ = ["calc_bjt_polarizacion", "calc_bjt_diseno", "clasifica_region_bjt", "calc_bjt_configuraciones",
           "calc_frecuencias_bjt"]
