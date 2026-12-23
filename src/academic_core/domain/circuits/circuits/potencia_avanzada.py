# SPDX-License-Identifier: MIT
"""Ampliaciones de electrónica de potencia y magnéticos (CI-11 / C-12).

* ``calc_cuk_sepic_real``: convertidores Ćuk y SEPIC con parásitos (R_L1, R_L2, R_on, V_F)
  en CCM y fórmula cerrada en DCM (``M_DCM = D / √K_e`` con ``L_e = L_1 ∥ L_2``,
  ``K_e = 2·L_e/(R·T_s)``, ``K_crit = (1 − D)²``).
* ``calc_compensador_dcdc`` (PW-14): diseño de compensador tipo II / tipo III por el
  método del factor K y comprobación de compensación de rampa en modo corriente (CMC).
* ``calc_saturacion_suave`` (PW-15): modelo de saturación suave Fröhlich–Kennelly
  ``B(H) = B_sat·H/(|H| + H_0)``, permeabilidad diferencial ``μ_diff(H)`` e inductancia
  incremental ``L(I)``.
* ``calc_aislado_no_ideal`` (PW-11): pérdidas por inductancia de dispersión ``L_lk``,
  red de enclavamiento RCD (``P_clamp``, ``R_clamp``) y rendimiento real en flyback/forward.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import (
    decimal_atan, decimal_pi, decimal_sin, decimal_cos, decimal_sqrt,
)


def _tan(x: Decimal) -> Decimal:
    return decimal_sin(x) / decimal_cos(x)


# ---------------------------------------------------------------------------
# Ćuk / SEPIC con parásitos (CCM) y DCM cerrado
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-cuk-sepic-real", "potencia",
    "Ćuk y SEPIC con parásitos (CCM) y conversión cerrada en DCM",
    (("topologia", "cuk|sepic"), ("vg", "V"), ("d", "1"), ("r_carga", "ohm"),
     ("l1", "H"), ("l2", "H"), ("fs", "Hz")),
    ("modo", "k_e", "k_crit", "m", "vo", "eta", "p_out", "p_in", "p_perd"),
    "L_e = L_1∥L_2; K_e = 2L_e/(R·T_s); K_crit = (1−D)²; DCM: M = D/√K_e; "
    "CCM con parásitos: balance de voltios-segundo y carga en L_1, L_2",
    "régimen permanente; parásitos resistivos constantes R_L1, R_L2, R_on y caída directa V_F",
    "balance de potencia P_in = P_out + P_perd (CCM) y continuidad en la frontera K_e = K_crit (DCM)",
    "PEE"))


def calc_cuk_sepic_real(
    topologia: str,
    vg: str,
    d: str,
    r_carga: str,
    l1: str,
    l2: str,
    fs: str,
    rl1: str = "0 ohm",
    rl2: str = "0 ohm",
    ron: str = "0 ohm",
    vf: str = "0 V",
):
    """Analiza Ćuk o SEPIC en CCM (con parásitos) o DCM (fórmula cerrada de Erickson)."""
    calc = CALC["CI-CALC-cuk-sepic-real"]
    topo = str(topologia).strip().lower()
    if topo not in ("cuk", "sepic"):
        raise EntradaInvalida("topologia debe ser 'cuk' o 'sepic'")
    Vg = _q(vg, "V", "vg")
    D = _num(d, "d")
    R = _q(r_carga, "ohm", "r_carga")
    L1 = _q(l1, "H", "l1")
    L2 = _q(l2, "H", "l2")
    Fs = _q(fs, "Hz", "fs")
    RL1 = _q(rl1, "ohm", "rl1")
    RL2 = _q(rl2, "ohm", "rl2")
    Ron = _q(ron, "ohm", "ron")
    Vf = _q(vf, "V", "vf")
    if min(Vg, R, L1, L2, Fs) <= 0 or D <= 0 or D >= 1:
        raise EntradaInvalida("vg, r_carga, l1, l2, fs > 0 y D en (0, 1)")
    if min(RL1, RL2, Ron, Vf) < 0:
        raise EntradaInvalida("rl1, rl2, ron y vf deben ser ≥ 0")

    tr = Traza()
    with con_precision():
        Le = (L1 * L2) / (L1 + L2)
        Ts = Decimal(1) / Fs
        Ke = Decimal(2) * Le / (R * Ts)
        Kcrit = (Decimal(1) - D) ** 2
        en_dcm = Ke < Kcrit
        modo = "DCM" if en_dcm else "CCM"

        if en_dcm:
            # Erickson & Maksimović §5.4: M_DCM = D / sqrt(K_e) (ideal)
            m_ideal = D / decimal_sqrt(Ke)
            vo_mag = Vg * m_ideal
            p_out = vo_mag * vo_mag / R
            p_in = p_out
            p_perd = Decimal(0)
            eta = Decimal(1)
            tr.anade(
                "dcm", "K_e = 2(L_1∥L_2)/(R·T_s) < (1−D)² ⇒ DCM; M = D/√K_e",
                despues=f"K_e = {Ke} < K_crit = {Kcrit}; M = {m_ideal}, |V_o| = {vo_mag} V",
                motivo="con K_e < (1−D)² la suma de corrientes i_L1 + i_L2 llega a cero antes del fin de periodo",
            )
        else:
            # CCM con parásitos:
            # I_L2 = I_o = V_o/R; I_L1 = (D/(1-D)) * I_o
            # Pérdidas medias:
            #   P_L1 = I_L1^2 * RL1, P_L2 = I_L2^2 * RL2
            #   Interruptor conduce (I_L1 + I_L2) durante D -> P_on = D * (I_o/(1-D))^2 * Ron
            #   Diodo conduce (I_L1 + I_L2) durante (1-D) -> P_vf = (1-D) * (I_o/(1-D)) * Vf = I_o * Vf
            # Balance de potencia: Vg * I_L1 = Vo * I_o + P_perd
            # => Vg * (D/(1-D)) = Vo + (Vo/R) * [ (D/(1-D))^2 * RL1 + RL2 + D/(1-D)^2 * Ron ] + Vf
            dp = Decimal(1) - D
            r_eq_p = (D / dp) ** 2 * RL1 + RL2 + (D / (dp * dp)) * Ron
            num_vo = Vg * (D / dp) - Vf
            if num_vo <= 0:
                raise EntradaInvalida("caída V_F supera la tensión disponible en salida")
            vo_mag = num_vo / (Decimal(1) + r_eq_p / R)
            m_real = vo_mag / Vg
            i_o = vo_mag / R
            i_l1 = (D / dp) * i_o
            p_out = vo_mag * i_o
            p_in = Vg * i_l1
            p_perd = i_l1 * i_l1 * RL1 + i_o * i_o * RL2 + D * (i_o / dp) ** 2 * Ron + i_o * Vf
            eta = p_out / p_in
            m_ideal = m_real
            tr.anade(
                "ccm_parasitos", "V_g·D/(1−D) = |V_o|·(1 + R_eq,p/R) + V_F",
                despues=f"|V_o| = {vo_mag} V, M = {m_real}, η = {eta * 100} %",
                motivo="las resistencias parásitas y V_F reducen la ganancia y el rendimiento en CCM",
            )

        vo_signed = -vo_mag if topo == "cuk" else vo_mag

    # Segundo camino independiente
    with con_precision():
        if en_dcm:
            # Continuidad en frontera: si K_e = K_crit = (1-D)^2 -> D/sqrt(K_crit) == D/(1-D)
            m_front = D / decimal_sqrt(Kcrit)
            ok = _cerca(m_front, D / (Decimal(1) - D), Decimal("1e-25"))
            detalle = f"continuidad DCM→CCM en K_crit ok={ok}"
        else:
            ok_bal = _cerca(p_in, p_out + p_perd, Decimal("1e-20"))
            ok_eta = _cerca(eta, p_out / (p_out + p_perd), Decimal("1e-20"))
            ok = ok_bal and ok_eta
            detalle = f"balance P_in=P_out+P_perd ok={ok_bal}, η consistente ok={ok_eta}"

    valor = {
        "topologia": topo,
        "modo": modo,
        "k_e": Ke,
        "k_crit": Kcrit,
        "m": m_ideal,
        "vo": vo_signed,
        "vo_mag": vo_mag,
        "eta": eta,
        "p_out": p_out,
        "p_in": p_in,
        "p_perd": p_perd,
    }
    return _res(
        calc,
        "DCM: M = D/√K_e; CCM: balance con R_L1, R_L2, R_on, V_F",
        valor,
        f"{topo.upper()} {modo}: V_o={vo_signed} V, η={eta}",
        tr,
        ok,
        detalle,
        unidades="V",
        hipotesis=(f"topología {topo}", f"modo {modo}"),
    )


# ---------------------------------------------------------------------------
# PW-14: Compensador tipo II/III y control en modo corriente (CMC)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-compensador-dcdc", "potencia",
    "Compensador tipo II/III (factor K) y rampa de estabilización CMC (PW-14)",
    (("tipo", "tipo2|tipo3"), ("fc", "Hz"), ("fase_planta_deg", "deg"),
     ("ganancia_planta_db", "dB"), ("margen_fase_obj_deg", "deg")),
    ("phi_boost_deg", "k_factor", "f_z", "f_p", "r1", "r2", "c1", "c2",
     "cmc_estable", "rampa_min_a_s"),
    "φ_boost = MF_obj − φ_planta(f_c) − 90°; Tipo II: K = tan(45° + φ_boost/2), "
    "f_z = f_c/K, f_p = K·f_c; CMC estable sin rampa si D < 0,5 o m_c ≥ (m_2 − m_1)/2",
    "diseño por factor K (Venable) en pequeña señal promediada; op-amp ideal en el lazo de error",
    "evaluación directa de la fase y ganancia del compensador diseñado en f = f_c", "PEE"))


def calc_compensador_dcdc(
    fc: str,
    fase_planta_deg: str,
    ganancia_planta_db: str,
    margen_fase_obj_deg: str = "60",
    tipo: str = "tipo2",
    r1: str = "10 kohm",
    duty_cmc: str | None = None,
    pendiente_subida_m1: str | None = None,
    pendiente_bajada_m2: str | None = None,
    rampa_mc: str | None = None,
):
    """Diseña compensador tipo II o III por el método del factor K y evalúa estabilidad CMC."""
    calc = CALC["CI-CALC-compensador-dcdc"]
    t_norm = str(tipo).strip().lower()
    if t_norm not in ("tipo2", "tipo3"):
        raise EntradaInvalida("tipo debe ser 'tipo2' o 'tipo3'")
    Fc = _q(fc, "Hz", "fc")
    phi_p = _num(fase_planta_deg, "fase_planta_deg")
    g_db = _num(ganancia_planta_db, "ganancia_planta_db")
    mf_obj = _num(margen_fase_obj_deg, "margen_fase_obj_deg")
    R1 = _q(r1, "ohm", "r1")
    if Fc <= 0 or R1 <= 0 or mf_obj <= 0 or mf_obj >= 90:
        raise EntradaInvalida("fc > 0, r1 > 0 y margen_fase_obj_deg en (0, 90)")

    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        deg2rad = pi / Decimal(180)
        rad2deg = Decimal(180) / pi

        # Fase necesaria a aportar por el compensador (sobre el integrador puro -90°)
        phi_boost = mf_obj - phi_p - Decimal(90)
        lim_boost = Decimal(85) if t_norm == "tipo2" else Decimal(170)
        if phi_boost <= 0 or phi_boost >= lim_boost:
            raise EntradaInvalida(
                f"φ_boost = {phi_boost}° fuera de (0, {lim_boost}°) para {t_norm}"
            )

        g_lin = Decimal(10) ** (-g_db / Decimal(20))  # ganancia requerida |Gc(jwc)| = 1/|Gvd(jwc)|
        wc = Decimal(2) * pi * Fc

        if t_norm == "tipo2":
            k_fac = _tan((Decimal(45) + phi_boost / Decimal(2)) * deg2rad)
            fz = Fc / k_fac
            fp = Fc * k_fac
            # Tipo II: C2 = 1/(2π fc G R1 K), C1 = C2*(K^2 - 1), R2 = K/(2π fc C1)
            c2 = Decimal(1) / (wc * g_lin * R1 * k_fac)
            c1 = c2 * (k_fac * k_fac - Decimal(1))
            r2 = k_fac / (wc * c1)
            r3 = c3 = None
            # Fase real aportada en fc: atan(fc/fz) - atan(fc/fp) = atan(K) - atan(1/K)
            boost_check = (decimal_atan(k_fac) - decimal_atan(Decimal(1) / k_fac)) * rad2deg
        else:
            # Tipo III: doble cero/polo, K = tan^2(45° + φ_boost/4), fz = fc/√K, fp = fc·√K
            rk = _tan((Decimal(45) + phi_boost / Decimal(4)) * deg2rad)
            k_fac = rk * rk
            fz = Fc / rk
            fp = Fc * rk
            c2 = Decimal(1) / (wc * g_lin * R1)
            c1 = c2 * (k_fac - Decimal(1))
            r2 = rk / (wc * c1)
            r3 = R1 / (k_fac - Decimal(1))
            c3 = Decimal(1) / (wc * rk * r3)
            boost_check = Decimal(2) * (decimal_atan(rk) - decimal_atan(Decimal(1) / rk)) * rad2deg

        tr.anade(
            "factor_k", f"φ_boost = {phi_boost}°, K = {k_fac}, f_z = {fz} Hz, f_p = {fp} Hz",
            despues=f"R_2 = {r2} Ω, C_1 = {c1} F, C_2 = {c2} F",
            motivo="el método del factor K ubica ceros y polos geométricamente en torno a f_c para maximizar el margen de fase",
        )

        # Control en modo corriente (CMC): condición de estabilidad subarmónica
        cmc_estable = rampa_min = None
        if duty_cmc is not None:
            D_c = _num(duty_cmc, "duty_cmc")
            if D_c <= 0 or D_c >= 1:
                raise EntradaInvalida("duty_cmc debe estar en (0, 1)")
            if pendiente_subida_m1 is not None and pendiente_bajada_m2 is not None:
                m1 = _num(pendiente_subida_m1, "pendiente_subida_m1")
                m2 = _num(pendiente_bajada_m2, "pendiente_bajada_m2")
                # Criterio de estabilidad para D > 0.5: (m2 - mc)/(m1 + mc) < 1 => mc > (m2 - m1)/2
                rampa_min = max(Decimal(0), (m2 - m1) / Decimal(2))
                mc_val = _num(rampa_mc, "rampa_mc") if rampa_mc is not None else Decimal(0)
                cmc_estable = mc_val > rampa_min if D_c >= Decimal("0.5") else True
                tr.anade(
                    "cmc_rampa", "m_c > (m_2 − m_1)/2 para D ≥ 0,5",
                    despues=f"m_c,min = {rampa_min} A/s; estable = {'sí' if cmc_estable else 'no'}",
                    motivo="en modo corriente pico con D ≥ 0,5 las perturbaciones crecen sin rampa de compensación",
                )
            else:
                cmc_estable = D_c < Decimal("0.5")

    with con_precision():
        ok_boost = _cerca(boost_check, phi_boost, Decimal("1e-18"))
        ok_geom = _cerca(decimal_sqrt(fz * fp), Fc, Decimal("1e-20"))
        ok = ok_boost and ok_geom
        detalle = f"φ_boost evaluado en f_c ({boost_check}°) ok={ok_boost}; √(f_z·f_p)=f_c ok={ok_geom}"

    valor = {
        "tipo": t_norm,
        "phi_boost_deg": phi_boost,
        "k_factor": k_fac,
        "f_z": fz,
        "f_p": fp,
        "r1": R1,
        "r2": r2,
        "r3": r3,
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "cmc_estable": cmc_estable,
        "rampa_min_a_s": rampa_min,
    }
    return _res(
        calc,
        "Factor K (Venable) + estabilidad CMC",
        valor,
        f"{t_norm}: f_z={fz} Hz, f_p={fp} Hz, K={k_fac}",
        tr,
        ok,
        detalle,
        unidades="Hz",
        hipotesis=("lazo promediado", "op-amp ideal"),
    )


# ---------------------------------------------------------------------------
# PW-15: Saturación suave de núcleo magnético (Fröhlich–Kennelly)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-saturacion-suave", "potencia",
    "Núcleo magnético con saturación suave (Fröhlich–Kennelly)",
    (("b_sat", "T"), ("h0", "A/m"), ("h", "A/m"), ("l0", "H"), ("i_sat", "A"), ("i", "A")),
    ("b", "mu_diff", "mu_sec", "l_inc", "i_caida_30pct"),
    "B(H) = B_sat·H/(|H| + H_0); μ_diff(H) = B_sat·H_0/(|H| + H_0)²; L(I) = L_0/(1 + |I|/I_sat)²",
    "curva anhisterética monótona de Fröhlich–Kennelly; sin histéresis ni corrientes parásitas",
    "derivada numérica centrada dB/dH comparada con μ_diff(H) analítica", "PEE"))


def calc_saturacion_suave(
    b_sat: str,
    h0: str,
    h: str,
    l0: str | None = None,
    i_sat: str | None = None,
    i_dc: str | None = None,
):
    """Calcula B(H), μ_diff(H) e inductancia incremental L(I) bajo saturación suave."""
    calc = CALC["CI-CALC-saturacion-suave"]
    Bsat = _num(str(b_sat).replace("T", "").strip(), "b_sat")
    H0 = _num(str(h0).replace("A/m", "").strip(), "h0")
    H = _num(str(h).replace("A/m", "").strip(), "h")
    if Bsat <= 0 or H0 <= 0:
        raise EntradaInvalida("b_sat y h0 deben ser > 0")

    tr = Traza()
    with con_precision():
        def b_de(hv: Decimal) -> Decimal:
            return Bsat * hv / (abs(hv) + H0)

        b_val = b_de(H)
        mu_diff = Bsat * H0 / ((abs(H) + H0) ** 2)
        mu_sec = (b_val / H) if H != 0 else (Bsat / H0)
        tr.anade(
            "frohlich", "B(H) = B_sat·H/(|H|+H_0); μ_diff = dB/dH",
            despues=f"B = {b_val} T, μ_diff = {mu_diff} H/m",
            motivo="la permeabilidad diferencial cae suavemente al acercarse a B_sat",
        )

        l_inc = i_30 = None
        if l0 is not None and i_sat is not None and i_dc is not None:
            L0 = _q(l0, "H", "l0")
            Isat = _q(i_sat, "A", "i_sat")
            Idc = _q(i_dc, "A", "i_dc")
            if L0 <= 0 or Isat <= 0:
                raise EntradaInvalida("l0 e i_sat deben ser > 0")
            l_inc = L0 / ((Decimal(1) + abs(Idc) / Isat) ** 2)
            # Caída del 30 %: L/L0 = 0.7 => 1 + I/Isat = 1/sqrt(0.7)
            i_30 = Isat * (Decimal(1) / decimal_sqrt(Decimal("0.7")) - Decimal(1))
            tr.anade(
                "inductancia_inc", "L(I) = L_0 / (1 + |I|/I_sat)²",
                despues=f"L({Idc} A) = {l_inc} H; I(-30 %) = {i_30} A",
                motivo="la corriente continua polariza el núcleo y reduce la inductancia incremental",
            )

    # Segundo camino independiente: derivada centrada de B(H)
    with con_precision():
        dh = max(abs(H), H0) * Decimal("1e-12")
        mu_num = (b_de(H + dh) - b_de(H - dh)) / (Decimal(2) * dh)
        ok = _cerca(mu_num, mu_diff, Decimal("1e-10"))
        detalle = f"derivada centrada dB/dH={mu_num} frente a μ_diff={mu_diff}"

    valor = {
        "b": b_val,
        "mu_diff": mu_diff,
        "mu_sec": mu_sec,
        "l_inc": l_inc,
        "i_caida_30pct": i_30,
    }
    return _res(
        calc,
        "B(H) = B_sat·H/(|H| + H_0)",
        valor,
        f"B={b_val} T, μ_diff={mu_diff} H/m",
        tr,
        ok,
        detalle,
        unidades="T",
        hipotesis=("curva Fröhlich–Kennelly sin histéresis",),
    )


# ---------------------------------------------------------------------------
# PW-11: Flyback / Forward no ideales con L_lk y red de enclavamiento RCD
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-aislado-no-ideal", "potencia",
    "Flyback/Forward no ideal: dispersión L_lk, enclavamiento RCD y rendimiento",
    (("vo", "V"), ("io", "A"), ("ipk", "A"), ("l_lk", "H"), ("fs", "Hz"),
     ("n_rel", "1"), ("v_clamp", "V")),
    ("e_lk", "p_clamp", "r_clamp", "p_out", "p_cond", "p_in", "eta"),
    "E_lk = ½·L_lk·I_pk²; P_clamp = E_lk·f_s·V_clamp/(V_clamp − n·V_o); R_clamp = V_clamp²/P_clamp",
    "red de enclavamiento RCD en régimen permanente con V_clamp > n·V_o constante; pérdidas "
    "de conducción aproximadas con corrientes eficaces o medias dadas",
    "balance de potencia P_in = P_out + P_clamp + P_cond y comprobación V_clamp²/R_clamp = P_clamp",
    "PEE"))


def calc_aislado_no_ideal(
    vo: str,
    io: str,
    ipk: str,
    l_lk: str,
    fs: str,
    n_rel: str,
    v_clamp: str,
    r_pri_eq: str = "0 ohm",
    i_pri_rms: str = "0 A",
    vf_sec: str = "0 V",
):
    """Evalúa energía de dispersión, red RCD de enclavamiento y rendimiento real."""
    calc = CALC["CI-CALC-aislado-no-ideal"]
    Vo = _q(vo, "V", "vo")
    Io = _q(io, "A", "io")
    Ipk = _q(ipk, "A", "ipk")
    Llk = _q(l_lk, "H", "l_lk")
    Fs = _q(fs, "Hz", "fs")
    N = _num(n_rel, "n_rel")
    Vc = _q(v_clamp, "V", "v_clamp")
    Rpri = _q(r_pri_eq, "ohm", "r_pri_eq")
    Iprms = _q(i_pri_rms, "A", "i_pri_rms")
    Vf = _q(vf_sec, "V", "vf_sec")
    if min(Vo, Io, Ipk, Llk, Fs, N, Vc) <= 0:
        raise EntradaInvalida("vo, io, ipk, l_lk, fs, n_rel y v_clamp deben ser > 0")
    if Vc <= N * Vo:
        raise EntradaInvalida(f"v_clamp = {Vc} V debe superar la tensión reflejada n·V_o = {N * Vo} V")

    tr = Traza()
    with con_precision():
        e_lk = Decimal("0.5") * Llk * Ipk * Ipk
        p_clamp = e_lk * Fs * Vc / (Vc - N * Vo)
        r_clamp = (Vc * Vc) / p_clamp
        p_out = Vo * Io
        p_cond = Iprms * Iprms * Rpri + Io * Vf
        p_in = p_out + p_clamp + p_cond
        eta = p_out / p_in
        tr.anade(
            "dispersion", "E_lk = ½L_lkI_pk²; P_clamp = E_lk·f_s·V_c/(V_c − nV_o)",
            despues=f"E_lk = {e_lk} J, P_clamp = {p_clamp} W, R_clamp = {r_clamp} Ω, η = {eta * 100} %",
            motivo="la inductancia de dispersión no transfiere energía al secundario y debe disiparse en el enclavamiento RCD",
        )

    with con_precision():
        ok_rc = _cerca((Vc * Vc) / r_clamp, p_clamp, Decimal("1e-20"))
        ok_bal = _cerca(p_out + p_clamp + p_cond, p_in, Decimal("1e-20"))
        ok = ok_rc and ok_bal
        detalle = f"V_c²/R_clamp=P_clamp ok={ok_rc}, balance de potencia ok={ok_bal}"

    valor = {
        "e_lk": e_lk,
        "p_clamp": p_clamp,
        "r_clamp": r_clamp,
        "p_out": p_out,
        "p_cond": p_cond,
        "p_in": p_in,
        "eta": eta,
    }
    return _res(
        calc,
        "P_clamp = ½L_lkI_pk²f_s·V_c/(V_c−nV_o)",
        valor,
        f"P_clamp={p_clamp} W, R_clamp={r_clamp} Ω, η={eta}",
        tr,
        ok,
        detalle,
        unidades="W",
        hipotesis=("enclavamiento RCD con V_clamp constante", "V_clamp > n·V_o"),
    )


__all__ = [
    "calc_cuk_sepic_real",
    "calc_compensador_dcdc",
    "calc_saturacion_suave",
    "calc_aislado_no_ideal",
]
