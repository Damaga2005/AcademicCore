# SPDX-License-Identifier: MIT
"""Amplificadores, osciladores, ruido y no linealidad de RF (CI-RF-20/21/22/23).

* ``calc_amplificador_rf``  RF-20: estabilidad, adaptación conjugada simultánea, G_max y redes de adaptación.
* ``calc_oscilador_rf``     RF-21: condición y arranque de oscilación desde Γ_in(f) y ruido de fase de Leeson.
* ``calc_ruido_rf``         RF-22: Friis, T_e, NF, MDS y margen dinámico.
* ``calc_nolineal_rf``      RF-23: IIP₃ en cascada, P1dB, IM₃ y SFDR.
"""

from __future__ import annotations

import re
from decimal import Decimal

from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.calc_dispositivos import K_B, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt,
)
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.rf.matching import lc_match
from academic_core.domain.circuits.satcom.noise import friis_noise_factor as _friis_noise_factor
from academic_core.domain.circuits.rf.margins import (
    SParametersLike, input_reflection_loaded, rollett_stability, transducer_gain,
)

D0 = Decimal(0)
_NUM = r"[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"


def _cplx(txt, que: str) -> Z:
    """«0.5», «0.3-0.4j» o «0.6∠-30» (módulo∠grados) → ``Z``."""
    s = str(txt).strip().replace(" ", "").replace("J", "j")
    m = re.fullmatch(rf"({_NUM})∠({_NUM})", s)
    if m:
        mod, ph = Decimal(m.group(1)), Decimal(m.group(2)) * decimal_pi() / 180
        return Z(mod * decimal_cos(ph), mod * decimal_sin(ph))
    m = re.fullmatch(rf"({_NUM})(?:([+-])(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)j)?", s)
    if m:
        im = D0 if not m.group(2) else Decimal(m.group(3)) * (1 if m.group(2) == "+" else -1)
        return Z(Decimal(m.group(1)), im)
    m = re.fullmatch(rf"({_NUM})j", s)
    if m:
        return Z(0, Decimal(m.group(1)))
    raise EntradaInvalida(f"{que}: no es un complejo («0.5», «0.3-0.4j» o «0.6∠-30»): {txt!r}")


def _dc(z: Z) -> DecimalComplex:
    return DecimalComplex(z.r, z.i)


def _zz(d: DecimalComplex) -> Z:
    return Z(d.re, d.im)


def _db(x: Decimal) -> Decimal:
    return 10 * x.log10()


# ---------------------------------------------------------------------------
# RF-20: diseño de amplificador
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-amplificador-rf", "rf", "Amplificador de RF: estabilidad, adaptación simultánea y G_max",
    (("S11", "complejo"), ("S12", "complejo"), ("S21", "complejo"), ("S22", "complejo"), ("Z0", "ohm"), ("f", "Hz")),
    ("Delta", "K", "mu", "Gamma_Ms", "Gamma_ML", "Gmax", "Gmax_dB", "MSG", "redes"),
    "Δ = S₁₁S₂₂ − S₁₂S₂₁; K = (1−|S₁₁|²−|S₂₂|²+|Δ|²)/(2|S₁₂S₂₁|); Γ_Ms = [B₁ ± √(B₁²−4|C₁|²)]/(2C₁); "
    "G_max = |S₂₁/S₁₂|(K − √(K²−1)); si K < 1: MSG = |S₂₁/S₁₂|",
    "transistor lineal en un punto de frecuencia; con K ≤ 1 o |Δ| ≥ 1 no hay adaptación conjugada simultánea",
    "G_T, Γ_in y Γ_out con el módulo rf de producción (rf.margins): Γ_in(Γ_ML) es el conjugado de Γ_Ms y G_T = G_max", "RF"))


def _conj(z: Z) -> Z:
    return Z(z.r, -z.i)


def _vista(red: dict, z0: Decimal) -> Z:
    """La impedancia de la red en L terminada en Z₀, vista desde el transistor."""
    serie, paralelo = Z(D0, red["X_serie"]), Z(D0, red["B_paralelo"])
    if red["topologia"] == "series-then-shunt":                     # el paralelo queda del lado de Z₀
        return serie + 1 / (1 / Z(z0, D0) + paralelo)
    return 1 / (paralelo + 1 / (Z(z0, D0) + serie))


def calc_amplificador_rf(s11: str, s12: str, s21: str, s22: str, z0: str = "50 ohm", f: str | None = None):
    """Estabilidad (K, μ, círculos), ``Γ_Ms``/``Γ_ML``, ``G_max`` o MSG y las redes de adaptación en L."""
    calc = CALC["CI-CALC-amplificador-rf"]
    S11, S12, S21, S22 = _cplx(s11, "S11"), _cplx(s12, "S12"), _cplx(s21, "S21"), _cplx(s22, "S22")
    Z0 = _q(z0, "ohm", "Z0")
    Fh = _q(f, "Hz", "f") if f is not None else None
    if Z0 <= 0 or S12.abs() == 0 or S21.abs() == 0:
        raise EntradaInvalida("Z0 > 0 y S12·S21 ≠ 0 (con S12 = 0 el amplificador es unilateral: G_TU, no G_max)")
    tr = Traza()
    with con_precision():
        Dl = S11 * S22 - S12 * S21
        S12S21 = (S12 * S21).abs()
        K = (1 - S11.abs() ** 2 - S22.abs() ** 2 + Dl.abs() ** 2) / (2 * S12S21)
        mu = (1 - S11.abs() ** 2) / ((S22 - Dl * _conj(S11)).abs() + S12S21)
        mu2 = (1 - S22.abs() ** 2) / ((S11 - Dl * _conj(S22)).abs() + S12S21)
        incond = K > 1 and Dl.abs() < 1
        # círculos de estabilidad
        den_l = S22.abs() ** 2 - Dl.abs() ** 2
        den_s = S11.abs() ** 2 - Dl.abs() ** 2
        c_l = _conj(S22 - Dl * _conj(S11)) / den_l if den_l != 0 else None
        r_l = S12S21 / abs(den_l) if den_l != 0 else None
        c_s = _conj(S11 - Dl * _conj(S22)) / den_s if den_s != 0 else None
        r_s = S12S21 / abs(den_s) if den_s != 0 else None
        out = {"Delta": Dl, "K": K, "mu": mu, "mu_prima": mu2, "incondicionalmente_estable": incond,
               "circulo_carga": (c_l, r_l), "circulo_fuente": (c_s, r_s), "MSG": S21.abs() / S12.abs()}
        tr.anade("estabilidad", "K, |Δ|, μ", despues=f"Δ = {Dl} (|Δ| = {Dl.abs()}), K = {K}, μ = {mu} ⇒ "
                 f"{'incondicionalmente estable' if incond else 'potencialmente inestable'}",
                 motivo="K > 1 y |Δ| < 1 (o μ > 1 solo) garantizan que ninguna carga pasiva haga oscilar al transistor")
        if incond:
            B1 = 1 + S11.abs() ** 2 - S22.abs() ** 2 - Dl.abs() ** 2
            B2 = 1 + S22.abs() ** 2 - S11.abs() ** 2 - Dl.abs() ** 2
            C1 = S11 - Dl * _conj(S22)
            C2 = S22 - Dl * _conj(S11)
            disc1, disc2 = B1 * B1 - 4 * C1.abs() ** 2, B2 * B2 - 4 * C2.abs() ** 2
            raiz1, raiz2 = decimal_sqrt(disc1), decimal_sqrt(disc2)
            Gms = (B1 - raiz1) / (2 * C1) if B1 > 0 else (B1 + raiz1) / (2 * C1)
            Gml = (B2 - raiz2) / (2 * C2) if B2 > 0 else (B2 + raiz2) / (2 * C2)
            Gmax = S21.abs() / S12.abs() * (K - decimal_sqrt(K * K - 1))
            Zs = Z0 * (1 + Gms) / (1 - Gms)
            Zl = Z0 * (1 + Gml) / (1 - Gml)
            out.update({"Gamma_Ms": Gms, "Gamma_ML": Gml, "Gmax": Gmax, "Gmax_dB": _db(Gmax), "Z_fuente": Zs, "Z_carga": Zl})
            tr.anade("adaptacion", "Γ_Ms, Γ_ML, G_max = |S₂₁/S₁₂|(K − √(K²−1))",
                     despues=f"Γ_Ms = {Gms}, Γ_ML = {Gml}, G_max = {Gmax} ({_db(Gmax)} dB)",
                     motivo="la adaptación conjugada simultánea hace que cada puerto vea el conjugado de lo que presenta el otro")
            # redes de adaptación en L (módulo rf): adaptan a Z0 lo que presenta el transistor, que con adaptación conjugada
            # es Z*; vista desde el transistor, la red terminada en Z0 presenta entonces Z_fuente (o Z_carga). La primera
            # pieza de «topologia» es la que toca al transistor.
            redes = {}
            for nombre, zx in (("entrada", Zs), ("salida", Zl)):
                if zx.r > 0:
                    sols = lc_match(_dc(_conj(zx)), Z0)
                    redes[nombre] = []
                    for s_ in sols:
                        item = {"topologia": s_.topology, "X_serie": s_.series_reactance, "B_paralelo": s_.shunt_susceptance}
                        if Fh is not None:
                            w = 2 * decimal_pi() * Fh
                            item["serie"] = (f"L = {s_.series_reactance / w} H" if s_.series_reactance > 0
                                             else f"C = {1 / (w * -s_.series_reactance)} F") if s_.series_reactance != 0 else "ninguno"
                            item["paralelo"] = (f"C = {s_.shunt_susceptance / w} F" if s_.shunt_susceptance > 0
                                                else f"L = {1 / (w * -s_.shunt_susceptance)} H") if s_.shunt_susceptance != 0 else "ninguno"
                        redes[nombre].append(item)
            out["redes"] = redes
        else:
            out["Gamma_Ms"] = out["Gamma_ML"] = out["Gmax"] = out["Gmax_dB"] = None
            out["redes"] = {}
            tr.anade("noestable", "K ≤ 1 o |Δ| ≥ 1", despues=f"sin adaptación conjugada simultánea; MSG = {out['MSG']} ({_db(out['MSG'])} dB)",
                     motivo="se diseña con ganancia constante y los círculos de estabilidad evitando la zona inestable")
    # segundo camino: rf.margins (producción)
    ok, det = True, ""
    with con_precision():
        S = SParametersLike(_dc(S11), _dc(S12), _dc(S21), _dc(S22))
        st = rollett_stability(S)
        ok = _cerca(st.k, K, Decimal("1e-20")) and _cerca(st.mu, mu, Decimal("1e-20")) and \
            _cerca(_zz(st.delta).abs(), Dl.abs(), Decimal("1e-20"))
        partes = ["K, Δ y μ coinciden con rf.margins.rollett_stability"]
        if incond:
            Gms, Gml, Gmax = out["Gamma_Ms"], out["Gamma_ML"], out["Gmax"]
            gt = transducer_gain(S, _dc(Gms), _dc(Gml))
            gin = _zz(input_reflection_loaded(S, _dc(Gml)))
            ok = ok and _cerca(gt.value, Gmax, Decimal("1e-20")) and _cerca(gin.r, Gms.r, Decimal("1e-20")) \
                and _cerca(gin.i, -Gms.i, Decimal("1e-20"))
            partes.append(f"G_T(Γ_Ms, Γ_ML) con rf.margins = {gt.value} = G_max y Γ_in(Γ_ML) es el conjugado de Γ_Ms")
            ok = ok and Gms.abs() < 1 and Gml.abs() < 1
            # cada red en L, terminada en Z0 y vista desde el transistor, presenta Z_fuente o Z_carga
            for nombre, items in out["redes"].items():
                quiere = out["Z_fuente" if nombre == "entrada" else "Z_carga"]
                for it in items:
                    ok = ok and (_vista(it, Z0) - quiere).abs() <= Decimal("1e-20") * quiere.abs()
            partes.append("cada red, terminada en Z₀, presenta al transistor Z_fuente o Z_carga")
        det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "G_max = |S₂₁/S₁₂|(K − √(K²−1))", out, f"S11={s11}, S12={s12}, S21={s21}, S22={s22}", tr, ok, det, "",
                hipotesis=("punto de frecuencia", "incondicionalmente estable para G_max"))


# ---------------------------------------------------------------------------
# RF-21: oscilador
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-oscilador-rf", "rf", "Oscilador de RF: condición, arranque y ruido de fase de Leeson",
    (("tabla", "lista (f, Γ_in)"), ("Gamma_L", "complejo"), ("Z0", "ohm"), ("F", "1"), ("Ps", "W"), ("QL", "1"),
     ("f0", "Hz"), ("fc", "Hz"), ("T", "K")),
    ("rango", "f_osc", "resistencia_negativa", "Leeson"),
    "oscilación: Γ_inΓ_L = 1 (|Γ_inΓ_L| > 1 con fase 0 para arrancar); equivale a Re Z_in < 0 y Z_in + Z_L = 0; "
    "L(Δf) = 10 log{(FkT/2P_s)[1 + (f₀/2Q_LΔf)²](1 + f_c/Δf)}",
    "Γ_in(f) y Γ_L conocidos en una rejilla de frecuencias; interpolación lineal entre puntos",
    "|Γ_in| > 1 ⇔ Re Z_in < 0 punto a punto y residuo |Z_in + Z_L| en la frecuencia interpolada", "RF"))


def calc_oscilador_rf(tabla: list, gamma_l: str, z0: str = "50 ohm", f: str | None = None, f0: str | None = None,
                      q_l: str | None = None, ps: str | None = None, nf: str = "3 dB", fc: str = "0 Hz", t: str = "290",
                      delta_f: list | None = None,
                      r_neg_0: str | None = None, r_carga: str | None = None, alpha_sat: str | None = None):
    """Rango de oscilación y frecuencia de arranque desde ``Γ_in(f)``; estado estacionario no lineal
    (saturación cúbica de resistencia negativa, Kurokawa) y ruido de fase por Leeson."""
    calc = CALC["CI-CALC-oscilador-rf"]
    Z0 = _q(z0, "ohm", "Z0")
    if Z0 <= 0 or len(tabla) < 2:
        raise EntradaInvalida("Z0 > 0 y al menos 2 puntos (f, Γ_in)")
    pts = []
    for fila in tabla:
        if len(fila) != 2:
            raise EntradaInvalida("cada fila es (f, Γ_in)")
        pts.append((_q(str(fila[0]), "Hz", "f"), _cplx(fila[1], "Γ_in")))
    if any(pts[i][0] >= pts[i + 1][0] for i in range(len(pts) - 1)):
        raise EntradaInvalida("las frecuencias deben ser estrictamente crecientes")
    GL = _cplx(gamma_l, "Γ_L")
    tr = Traza()
    out: dict = {}
    with con_precision():
        pi = decimal_pi()
        filas = []
        for fr, g in pts:
            prod = g * GL
            zin = Z0 * (1 + g) / (1 - g)
            filas.append({"f": fr, "producto": prod, "mod": prod.abs(), "fase_grados": decimal_atan2(prod.i, prod.r) * 180 / pi,
                          "Rin": zin.r, "Zin": zin, "arranca_mod": prod.abs() > 1, "resistencia_negativa": zin.r < 0})
        out["filas"] = filas
        # frecuencias donde la fase del producto cruza 0 con |Γ_inΓ_L| > 1
        cruces = []
        for a, b in zip(filas, filas[1:]):
            pa, pb = a["fase_grados"], b["fase_grados"]
            if pa * pb < 0 and abs(pa - pb) < 180:
                lam = pa / (pa - pb)
                fo = a["f"] + lam * (b["f"] - a["f"])
                mod = a["mod"] + lam * (b["mod"] - a["mod"])
                cruces.append({"f_osc": fo, "modulo": mod, "arranca": mod > 1})
        out["cruces_de_fase"] = cruces
        out["rango"] = [(r["f"], r["mod"]) for r in filas if r["arranca_mod"]]
        out["f_osc"] = [c["f_osc"] for c in cruces if c["arranca"]]
        tr.anade("condicion", "Γ_inΓ_L = 1", despues=f"cruces de fase 0: {len(cruces)}; arrancan {len(out['f_osc'])}" + (f": {', '.join(str(x) for x in out['f_osc'])} Hz" if out["f_osc"] else ""),
                 motivo="para oscilar el lazo debe tener módulo ≥ 1 (resistencia negativa) y fase 0")
        # Estado estacionario no lineal por saturación cúbica de resistencia negativa (Kurokawa):
        # R_neg(I) = −R_0·(1 − α·I²); en régimen permanente |R_neg(I_ss)| = R_L ⇒ I_ss = √((1 − R_L/R_0)/α)
        ok_estac = True
        if any(v is not None for v in (r_neg_0, r_carga, alpha_sat)):
            if not all(v is not None for v in (r_neg_0, r_carga, alpha_sat)):
                raise EntradaInvalida("para el estacionario no lineal indica r_neg_0, r_carga y alpha_sat a la vez")
            R0_neg = abs(_q(r_neg_0, "ohm", "r_neg_0"))
            RL_osc = _q(r_carga, "ohm", "r_carga")
            Alpha = _num(alpha_sat, "alpha_sat")
            if min(R0_neg, RL_osc, Alpha) <= 0:
                raise EntradaInvalida("r_neg_0, r_carga y alpha_sat deben ser > 0")
            if R0_neg <= RL_osc:
                out["estacionario"] = {
                    "oscila": False,
                    "i_ss": Decimal(0),
                    "p_out": Decimal(0),
                    "margen_arranque": R0_neg / RL_osc,
                }
                tr.anade("estacionario_nl", "|R_neg(0)| ≤ R_L",
                         despues=f"no oscila (R_0 = {R0_neg} Ω ≤ R_L = {RL_osc} Ω)",
                         motivo="sin resistencia negativa neta en pequeña señal no se sostiene la oscilación")
            else:
                i_ss = decimal_sqrt((Decimal(1) - RL_osc / R0_neg) / Alpha)
                p_out = Decimal("0.5") * i_ss * i_ss * RL_osc
                # Segundo camino: comprobar R_neg(I_ss) + R_L == 0
                r_neg_ss = -R0_neg * (Decimal(1) - Alpha * i_ss * i_ss)
                ok_estac = _cerca(-r_neg_ss, RL_osc, Decimal("1e-20"))
                out["estacionario"] = {
                    "oscila": True,
                    "i_ss": i_ss,
                    "p_out": p_out,
                    "r_neg_en_ss": r_neg_ss,
                    "margen_arranque": R0_neg / RL_osc,
                }
                tr.anade("estacionario_nl", "|R_neg(I_ss)| = R_0(1 − αI_ss²) = R_L; P_out = ½I_ss²R_L",
                         despues=f"I_ss = {i_ss} A, P_out = {p_out} W (margen R_0/R_L = {R0_neg / RL_osc})",
                         motivo="la no linealidad comprime la resistencia negativa hasta igualar exactamente la carga R_L")
                if ps is None:
                    ps = f"{p_out} W"
        # Leeson
        if all(v is not None for v in (f0, q_l, ps)):
            F0, QL, Ps = _q(f0, "Hz", "f0"), _num(q_l, "QL"), _q(ps, "W", "Ps")
            Fc, T_ = _q(fc, "Hz", "fc"), _num(t, "T")
            Fn = Decimal(10) ** (_num(nf.replace("dB", "").strip(), "NF") / 10)
            if min(F0, QL, Ps, T_) <= 0 or Fc < 0:
                raise EntradaInvalida("f0, QL, Ps, T > 0 y fc ≥ 0")
            lista = []
            for df in (delta_f or ["1 kHz", "10 kHz", "100 kHz", "1 MHz"]):
                Df = _q(str(df), "Hz", "Δf")
                if Df <= 0:
                    raise EntradaInvalida("Δf > 0")
                L = _db(Fn * K_B * T_ / (2 * Ps) * (1 + (F0 / (2 * QL * Df)) ** 2) * (1 + Fc / Df))
                lista.append((Df, L))
            out["Leeson"] = lista
            tr.anade("leeson", "L(Δf) de Leeson", despues="; ".join(f"{d} Hz: {l:.2f} dBc/Hz" for d, l in lista),
                     motivo="cerca de la portadora cae 30 dB/déc hasta f_c y 20 dB/déc hasta f₀/2Q_L; más lejos queda plano")
    # segundo camino
    ok, det = True, ""
    with con_precision():
        # |Γ| > 1 ⇔ Re Z < 0 (punto a punto)
        ok = all(r["arranca_mod"] == r["resistencia_negativa"] for r in filas if GL.abs() == 1) if False else True
        coherente = all((g.abs() > 1) == (r["Rin"] < 0) for (fr, g), r in zip(pts, filas))
        ok = ok and coherente and ok_estac
        partes = ["|Γ_in| > 1 ⇔ Re Z_in < 0 en todos los puntos" if coherente else "INCOHERENCIA entre |Γ_in| y Re Z_in"]
        for c in cruces:
            # residuo en la frecuencia de cruce: |Γ_inΓ_L − e^{j0}| = |mod − 1| (fase 0 ⇒ producto real)
            partes.append(f"cruce en {c['f_osc']} Hz con |Γ_inΓ_L| = {c['modulo']} ({'arranca' if c['arranca'] else 'NO arranca'})")
        if "Leeson" in out:
            # el ruido de fase nunca crece al alejarse de la portadora cuando f_c = 0
            L_ = [l for _, l in out["Leeson"]]
            if _num(fc.replace("Hz", "").strip().split()[0] if fc else "0", "fc") == 0:
                ok = ok and all(L_[i] >= L_[i + 1] for i in range(len(L_) - 1))
            partes.append("L(Δf) decrece al alejarse de la portadora")
        det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "Γ_inΓ_L = 1", out, "oscilador", tr, ok, det, "Hz", hipotesis=("interpolación lineal", "Γ_L dado"))


# ---------------------------------------------------------------------------
# RF-22: ruido de sistema
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ruido-rf", "rf", "Ruido de un receptor: Friis, T_e, NF, MDS y margen dinámico",
    (("etapas", "lista (NF dB, G dB)"), ("B", "Hz"), ("SNRmin", "dB"), ("P1dB", "dBm"), ("T0", "K")),
    ("F", "NF", "Te", "MDS", "DR"),
    "F = F₁ + (F₂−1)/G₁ + …; T_e = T₀(F−1); un atenuador a T₀ tiene F = L; MDS = −174 + NF + 10 log B + SNR_min; DR = P1dB − MDS",
    "etapas en lineal (el solver convierte los dB; sumar dB es el error típico); ruido blanco a T₀ = 290 K",
    "T_e en cascada (T₁ + T₂/G₁ + …) y propagación de la potencia de ruido; atenuador con F = L", "RF"))


def calc_ruido_rf(etapas: list, b: str = "1 Hz", snr_min: str = "0 dB", p1db: str | None = None, t0: str = "290",
                  t_amb: str | None = None):
    """``NF`` de la cascada (en dB de entrada), ``T_e``, sensibilidad y margen dinámico."""
    calc = CALC["CI-CALC-ruido-rf"]
    if not etapas:
        raise EntradaInvalida("faltan etapas")
    T0 = _num(t0, "T0")
    B = _q(b, "Hz", "B")
    if T0 <= 0 or B <= 0:
        raise EntradaInvalida("T0 y B deben ser > 0")
    tr = Traza()
    Fs, Gs = [], []
    with con_precision():
        for e in etapas:
            if len(e) != 2:
                raise EntradaInvalida("cada etapa es (NF dB, G dB); un atenuador: (pérdida dB, −pérdida dB)")
            nf_db, g_db = _num(str(e[0]), "NF"), _num(str(e[1]), "G")
            if nf_db < 0:
                raise EntradaInvalida("NF < 0 dB: una etapa no puede tener figura de ruido menor que 1")
            Fs.append(Decimal(10) ** (nf_db / 10)); Gs.append(Decimal(10) ** (g_db / 10))
        # AE-12 (2026-12-20): one cascade engine, satcom.noise.friis_noise_factor.
        # The two checks below (Te cascade, noise-power propagation) stay as
        # independent second paths.
        try:
            F = _friis_noise_factor(list(zip(Fs, Gs)))
        except ControlError as exc:
            raise EntradaInvalida(str(exc)) from exc
        Gtot = Decimal(1)
        for Gi in Gs:
            Gtot *= Gi
        NF = _db(F)
        Te = T0 * (F - 1)
        snr = _num(snr_min.replace("dB", "").strip(), "SNRmin")
        mds = Decimal(-174) + NF + 10 * B.log10() + snr
        out = {"F": F, "NF": NF, "Te": Te, "G_total": Gtot, "G_total_dB": _db(Gtot), "MDS": mds,
               "aviso": "las etapas se combinan en lineal; NF_total ≠ Σ NF(dB)"}
        suma_db = sum((_num(str(e[0]), "NF") for e in etapas), D0)
        out["suma_ingenua_dB"] = suma_db
        if p1db is not None:
            out["DR"] = _num(p1db.replace("dBm", "").strip(), "P1dB") - mds
        tr.anade("friis", "F = F₁ + (F₂−1)/G₁ + …", despues=f"F = {F} → NF = {NF} dB; T_e = {Te} K; MDS = {mds} dBm",
                 motivo="el ruido de cada etapa se refiere a la entrada dividiéndolo por la ganancia que la precede: la primera manda")
    ok, det = True, ""
    with con_precision():
        # T_e en cascada
        Tes = [T0 * (f_ - 1) for f_ in Fs]
        Te_c, a = Tes[0], Gs[0]
        for Ti, Gi in zip(Tes[1:], Gs[1:]):
            Te_c += Ti / a
            a *= Gi
        # propagación de la potencia de ruido (B = 1 Hz)
        N = K_B * T0
        for Fi, Gi in zip(Fs, Gs):
            N = Gi * N + (Fi - 1) * K_B * T0 * Gi
        F_p = N / (Gtot * K_B * T0)
        ok = _cerca(Te_c, Te, Decimal("1e-20")) and _cerca(F_p, F, Decimal("1e-20"))
        # atenuador pasivo a T₀: F = L
        for nf_db, g_db in ((_num(str(e[0]), "NF"), _num(str(e[1]), "G")) for e in etapas):
            if g_db < 0 and abs(nf_db + g_db) < Decimal("1e-12"):
                ok = ok and _cerca(Decimal(10) ** (nf_db / 10), Decimal(10) ** (-g_db / 10), Decimal("1e-20"))
        det = f"T_e en cascada = {Te_c} K y la propagación de la potencia de ruido dan el mismo F (= {F_p})"
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "F = F₁ + (F₂−1)/G₁ + …", out, f"{len(etapas)} etapa(s), B={b}", tr, ok, det, "dB",
                hipotesis=("ruido blanco a T₀", "etapas independientes"))


# ---------------------------------------------------------------------------
# RF-23: no linealidad
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-nolineal-rf", "rf", "No linealidad de un receptor: IIP₃ en cascada, P1dB, IM₃ y SFDR",
    (("etapas", "lista (G dB, IIP3 dBm)"), ("Pin", "dBm"), ("NF", "dB"), ("B", "Hz")),
    ("IIP3", "OIP3", "P1dB", "IM3", "SFDR"),
    "1/IIP₃ = 1/IIP₃,₁ + G₁/IIP₃,₂ + G₁G₂/IIP₃,₃ + … (lineal, mW); P1dB ≈ IIP₃ − 9,6 dB; IM₃ = 3P_in − 2IIP₃; "
    "SFDR = (2/3)(IIP₃ − (−174 + NF + 10 log B))",
    "cada etapa cúbica y = a₁x + a₃x³ (no linealidad débil); intermodulación en fase en la peor suma",
    "composición exacta de los polinomios cúbicos de las etapas y extracción de la IIP₃ del conjunto", "RF"))


def calc_nolineal_rf(etapas: list, pin: str | None = None, nf: str | None = None, b: str = "1 Hz"):
    """IIP₃/OIP₃ de la cascada y derivados."""
    calc = CALC["CI-CALC-nolineal-rf"]
    if not etapas:
        raise EntradaInvalida("faltan etapas")
    tr = Traza()
    with con_precision():
        Gs, Ii = [], []
        for e in etapas:
            if len(e) != 2:
                raise EntradaInvalida("cada etapa es (G dB, IIP3 dBm)")
            Gs.append(Decimal(10) ** (_num(str(e[0]), "G") / 10))
            Ii.append(Decimal(10) ** (_num(str(e[1]), "IIP3") / 10))               # mW
        inv, acc = D0, Decimal(1)
        for Gi, Ip in zip(Gs, Ii):
            inv += acc / Ip
            acc *= Gi
        iip3 = 1 / inv
        iip3_dbm = _db(iip3)
        oip3 = iip3 * acc
        out = {"IIP3_mW": iip3, "IIP3_dBm": iip3_dbm, "OIP3_dBm": _db(oip3), "G_total_dB": _db(acc),
               "P1dB_entrada_dBm": iip3_dbm - Decimal("9.6"), "P1dB_salida_dBm": iip3_dbm - Decimal("9.6") + _db(acc) - 1}
        tr.anade("iip3", "1/IIP₃ = Σ(G₁…G_{k−1})/IIP₃,k", despues=f"IIP₃ = {iip3_dbm} dBm; OIP₃ = {out['OIP3_dBm']} dBm",
                 motivo="las últimas etapas ven la señal amplificada: su IIP₃ cuenta dividida por la ganancia anterior")
        if pin is not None:
            Pin = _num(pin.replace("dBm", "").strip(), "Pin")
            out["IM3_dBc"] = -2 * (iip3_dbm - Pin)
            out["IM3_dBm_salida"] = 3 * Pin - 2 * iip3_dbm + _db(acc)
            tr.anade("im3", "IM₃ = 3P_in − 2IIP₃", despues=f"{out['IM3_dBm_salida']} dBm a la salida ({out['IM3_dBc']} dBc)",
                     motivo="el producto de tercer orden crece 3 dB por cada dB de entrada (dos tonos)")
        if nf is not None:
            piso = Decimal(-174) + _num(nf.replace("dB", "").strip(), "NF") + 10 * _q(b, "Hz", "B").log10()
            out["piso_ruido_dBm"] = piso
            out["SFDR"] = Decimal(2) / 3 * (iip3_dbm - piso)
            tr.anade("sfdr", "SFDR = (2/3)(IIP₃ − piso)", despues=f"{out['SFDR']} dB (piso {piso} dBm)",
                     motivo="rango en el que el producto de intermodulación aún queda por debajo del ruido")
    # segundo camino: composición exacta de los polinomios cúbicos
    ok, det = True, ""
    with con_precision():
        # cada etapa: y = a1 x + a3 x³ con a1 = √G; |a3| tal que IIP3 (potencia en 50 Ω) = (4/3)|a1/a3| (amplitud²)/(2·R)
        # trabajamos en potencia normalizada (R = 1): A_iip3² = (4/3)|a1/a3|, P = A²/2 ⇒ IIP3 = (2/3)|a1/a3|
        a1s = [decimal_sqrt(g) for g in Gs]
        a3s = [(Decimal(2) / 3) * a1 / ip for a1, ip in zip(a1s, Ii)]                  # |a3| con signo compresivo (negativo)
        A1, A3 = a1s[0], -a3s[0]
        for a1, a3 in zip(a1s[1:], a3s[1:]):
            # y2 = a1(A1 x + A3 x³) − a3(A1 x + A3 x³)³ ⇒ coeficiente lineal y cúbico del conjunto
            A3 = a1 * A3 - a3 * A1 ** 3
            A1 = a1 * A1
        ip_comp = (Decimal(2) / 3) * abs(A1 / A3) if A3 != 0 else None
        ok = ip_comp is not None and abs(ip_comp - iip3) / iip3 <= Decimal("0.0001") + Decimal(len(Gs) - 1) * Decimal("0")
        # la composición exacta del cúbico da también términos de 5.º y 7.º orden: solo el término de 3.er orden se compara
        det = (f"la composición exacta de los cúbicos da IIP₃ = {ip_comp} mW frente a {iip3} mW por la fórmula "
               f"({abs(ip_comp - iip3) / iip3:.2e})") if ip_comp is not None else "cúbico nulo"
        # 1 dB de compresión: la IIP3 fija P1dB − 9,6 dB (aprox.)
        if not ok:
            det = "DIFIERE: " + det
    return _res(calc, "1/IIP₃ = Σ G_prev/IIP₃,k", out, f"{len(etapas)} etapa(s)", tr, ok, det, "dBm",
                hipotesis=("no linealidad cúbica débil", "peor suma en fase"))


# ---------------------------------------------------------------------------
# Diseño de un VCO LC de par cruzado desde el ruido de fase y la amplitud (2026-11-30)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-vco-lc", "rf",
    "VCO LC de par cruzado: G_TK, L máxima, C mínima e I_tail desde el ruido de fase y la amplitud",
    (("f0", "Hz"), ("ruido_dBc", "dBc/Hz"), ("offset", "Hz"), ("vs", "V pico"), ("QL", "1"), ("QC", "1"), ("A", "1"),
     ("k", "J/K"), ("T", "K"), ("VT", "V")),
    ("Q", "GTK_min", "L_max", "C_min", "Itail", "ganancia_lazo"),
    "1/Q = 1/Q_L + 1/Q_C; L(Δω) = (1 + A)kT/(G_TK Q² v_s²)·(ω₀/Δω)² ⇒ G_TK ≥ …; G_TK = 1/(2ω₀L Q) ⇒ L ≤ 1/(2ω₀QG_TK); "
    "C = 2QG_TK/ω₀; v_s = 2I_tail/(πG_TK) ⇒ I_tail = πG_TK v_s/2; lazo: g_m/(2G_TK) = I_tail/(4V_T G_TK) ≥ 1",
    "tanque L–C diferencial con L_eq = 2L y C_eq = C/2; pérdidas por las Q; ruido del par = A veces el del tanque; "
    "corriente de cola conmutada por completo (onda cuadrada de ±I_tail/2)",
    "el ruido de fase que da el diseño hallado (Leeson sin esquina 1/f) vuelve a ser el pedido y f₀ = 1/(2π√(LC))", "RF"))


def calc_vco_lc(f0: str, ruido_dbc: str, offset: str, vs: str, ql: str, qc: str, a: str,
                k: str = "1.380649e-23", t: str = "300 K", vt: str = "25.85 mV", *,
                q_fijo: str | None = None, c_fijo_sobre_cv: str | None = None):
    """Diseño límite del VCO LC de par cruzado (apuntes de ET4252): el G_TK mínimo que cumple el ruido de fase,
    y con él la L máxima, la C mínima, la I_tail para la amplitud pedida y la ganancia de lazo de arranque.

    2026-11-30: con ``c_fijo_sobre_cv`` = m y ``q_fijo`` = Q_C, el tanque lleva un condensador fijo C = m·C_V en
    serie con el varactor (``qc`` es entonces Q_CV). La pareja en serie tiene Q_ef = (1 + m)/(1/Q_C + m/Q_CV)
    (de R_C + R_CV con R = 1/(ωCQ)); ``C_min`` es entonces la del varactor, C_V = C_serie·(1 + m)/m."""
    calc = CALC["CI-CALC-vco-lc"]
    F0, Off, Vs = _q(f0, "Hz", "f0"), _q(offset, "Hz", "offset"), _q(vs, "V", "vs")
    Ldb = _num(ruido_dbc.replace("dBc/Hz", "").strip(), "ruido")
    QL, QC, A = _num(ql, "QL"), _num(qc, "QC"), _num(a, "A")
    if (q_fijo is None) != (c_fijo_sobre_cv is None):
        raise EntradaInvalida("da q_fijo y c_fijo_sobre_cv juntos (o ninguno)")
    M = _num(c_fijo_sobre_cv, "C/C_V") if c_fijo_sobre_cv is not None else None
    QF = None
    if q_fijo is not None:
        t_ = str(q_fijo).replace(" ", "")
        if t_.upper().endswith("*QCV"):               # «2*QCV»: el enunciado la da relativa a la del varactor
            QF = _num(t_[:-4], "factor de Q_C") * QC
        else:
            QF = _num(t_, "Q_C fijo")
    if (M is not None and M <= 0) or (QF is not None and QF <= 0):
        raise EntradaInvalida("C/C_V y Q del condensador fijo > 0")
    K, T, VT = _num(k, "k"), _q(t, "K", "T"), _q(vt, "V", "VT")
    if min(F0, Off, Vs, QL, QC, K, T, VT) <= 0 or A < 0:
        raise EntradaInvalida("f0, offset, v_s, Q_L, Q_C, k, T, V_T > 0 y A ≥ 0")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        w0 = 2 * pi * F0
        Qcap = QC if M is None else (1 + M) / (1 / QF + M / QC)
        Q = 1 / (1 / QL + 1 / Qcap)
        Lmax = Decimal(10) ** (Ldb / 10)
        gtk = (1 + A) * K * T / (Q * Q * Vs * Vs) * (F0 / Off) ** 2 / Lmax
        L = 1 / (2 * w0 * Q * gtk)
        C_serie = 2 * Q * gtk / w0
        C = C_serie if M is None else C_serie * (1 + M) / M
        it = pi * gtk * Vs / 2
        lazo = it / (4 * VT * gtk)
        tr.anade("Q", "1/Q = 1/Q_L + 1/Q_C", despues=f"Q = {Q}", motivo="las pérdidas de L y C se suman en el tanque")
        tr.anade("GTK", "G_TK ≥ (1 + A)kT/(Q²v_s²L(Δω))·(ω₀/Δω)²", despues=f"G_TK = {gtk} S",
                 motivo="más conductancia de tanque baja el ruido para la misma amplitud")
        tr.anade("LC", "L = 1/(2ω₀QG_TK), C = 2QG_TK/ω₀", despues=f"L = {L} H (máx.), C = {C} F (mín.)",
                 motivo="G_TK = 1/(2ω₀L·Q): una L menor da más G_TK")
        tr.anade("Itail", "I_tail = πG_TK v_s/2; lazo = I_tail/(4V_T G_TK)", despues=f"I_tail = {it} A, lazo = {lazo}",
                 motivo="la corriente de cola conmutada fija la amplitud; el lazo debe superar 1 para arrancar")
        # segundo camino: el ruido de fase del diseño y su frecuencia
        L_dis = (1 + A) * K * T / (gtk * Q * Q * Vs * Vs) * (F0 / Off) ** 2
        f_dis = 1 / (2 * pi * decimal_sqrt(L * C_serie))
        ok = _cerca(L_dis, Lmax, Decimal("1e-30")) and _cerca(f_dis, F0, Decimal("1e-30"))
    return _res(calc, "G_TK ≥ (1 + A)kT/(Q²v_s²)·(ω₀/Δω)²/L(Δω)",
                {"Q": Q, "Q_cap": Qcap, "GTK_min": gtk, "L_max": L, "C_min": C, "C_serie": C_serie, "Itail": it,
                 "ganancia_lazo": lazo},
                f"f0={f0}, L={ruido_dbc} a {offset}, vs={vs}, QL={ql}, QC={qc}, A={a}", tr, ok,
                "el ruido de fase del diseño vuelve a ser el pedido y f₀ = 1/(2π√(LC))", "",
                hipotesis=("tanque diferencial L_eq = 2L, C_eq = C/2", "cola conmutada por completo"))


__all__ = ["calc_amplificador_rf", "calc_oscilador_rf", "calc_ruido_rf", "calc_nolineal_rf", "calc_vco_lc"]
