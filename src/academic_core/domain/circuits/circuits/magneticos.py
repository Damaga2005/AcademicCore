# SPDX-License-Identifier: MIT
"""Magnéticos y semiconductores de potencia (CI-PW-15/17/18).

* ``calc_inductor``              PW-15: espiras, entrehierro, energía y producto de áreas.
* ``calc_perdidas_magneticos``   PW-17: Steinmetz por ajuste log-log y cobre con efecto pelicular.
* ``calc_perdidas_semiconductor`` PW-18: MOSFET (conducción, conmutación, puerta, C_oss) y diodo.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca, _dec
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud as escrita
from academic_core.domain.circuits.circuits.semiconductores import _gauss5, _leer
from academic_core.domain.circuits.math.trig import (
    decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context,
)

D0 = Decimal(0)
MU0 = 4 * Decimal("3.14159265358979323846264338327950288419716939937510") * Decimal("1e-7")   # μ₀ ≈ 4π·10⁻⁷
SIGMA_CU = Decimal("5.8e7")


def _area(txt: str, que: str) -> Decimal:
    return _leer(txt, "area", que)


# ---------------------------------------------------------------------------
# PW-15: diseño de inductor
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-inductor", "potencia", "Diseño de bobina con núcleo y entrehierro",
    (("L", "H"), ("Ipk", "A"), ("Irms", "A"), ("Ae", "mm2"), ("Bsat", "T"), ("le", "mm"), ("mur", "1"),
     ("J", "A/mm2"), ("ku", "1"), ("margen", "1")),
    ("N", "lg", "Bmax", "energia", "AL", "WaAe_min"),
    "N = L·I_pk/(B_max·A_e); ℜ = N²/L; l_g = μ₀A_e(ℜ − l_e/(μ₀μ_rA_e)); W_aA_e ≥ L·I_pk·I_rms/(B_max·J·k_u)",
    "reluctancia de un solo camino con entrehierro concentrado; sin dispersión de bordes (corrección 10–20 % aparte)",
    "energía de campo en núcleo + entrehierro = ½·L·I_pk²", "PW"))


def calc_inductor(l: str, ipk: str, ae: str, bsat: str, le: str, mur: str, margen: str = "0.8",
                  irms: str | None = None, j: str = "4", ku: str = "0.4"):
    """Espiras redondeadas y entrehierro que dan ``L`` sin saturar con ``I_pk``."""
    calc = CALC["CI-CALC-inductor"]
    L, Ipk, Ae = _q(l, "H", "L"), _q(ipk, "A", "Ipk"), _area(ae, "Ae")
    Bsat, Le = _num(bsat.replace("T", "").strip(), "Bsat"), _leer(le, "longitud", "le")
    Mur, Mar = _num(mur, "mur"), _num(margen, "margen")
    if min(L, Ipk, Ae, Bsat, Le, Mur) <= 0 or not (0 < Mar <= 1):
        raise EntradaInvalida("L, Ipk, Ae, Bsat, le, μr > 0 y 0 < margen ≤ 1")
    tr = Traza()
    with con_precision():
        Bmax = Mar * Bsat
        N_ideal = L * Ipk / (Bmax * Ae)
        N = N_ideal.to_integral_value(rounding="ROUND_CEILING")
        if N < 1:
            N = Decimal(1)
        Bpk = L * Ipk / (N * Ae)                    # con las espiras redondeadas
        R_total = N * N / L
        R_core = Le / (MU0 * Mur * Ae)
        R_gap = R_total - R_core
        if R_gap <= 0:
            raise EntradaInvalida("el núcleo solo ya tiene más reluctancia que la necesaria: no hace falta entrehierro "
                                  "(o L no es alcanzable con ese N)")
        lg = MU0 * Ae * R_gap
        lg_aprox = MU0 * N * N * Ae / L
        W = L * Ipk * Ipk / 2
        AL = L / (N * N)
        res = {"N": N, "N_ideal": N_ideal, "Bmax_diseno": Bmax, "B_con_N": Bpk, "lg": lg, "lg_aprox": lg_aprox,
               "energia": W, "AL": AL, "R_total": R_total, "R_nucleo": R_core, "R_gap": R_gap,
               "fraccion_reluctancia_gap": R_gap / R_total}
        if irms is not None:
            Ir, Jd, Ku = _q(irms, "A", "Irms"), _num(j, "J"), _num(ku, "ku")
            if min(Ir, Jd, Ku) <= 0 or Ku > 1:
                raise EntradaInvalida("Irms, J > 0 y 0 < ku ≤ 1")
            # W_a·A_e ≥ L·I_pk·I_rms/(B_max·J·k_u); J en A/mm² → A/m² (×1e6)
            res["WaAe_min"] = L * Ipk * Ir / (Bmax * Jd * Decimal("1e6") * Ku)
        tr.anade("espiras", "N = ⌈L·I_pk/(B_max·A_e)⌉", despues=f"N = {N} (ideal {N_ideal}), B_pico = {Bpk} T",
                 motivo="el flujo máximo es L·I_pk/N: más espiras bajan B, así que redondear hacia arriba es seguro")
        tr.anade("gap", "l_g = μ₀A_e(N²/L − l_e/(μ₀μ_rA_e))", despues=f"l_g = {lg} m (aprox. sin núcleo {lg_aprox} m)",
                 motivo="el entrehierro domina la reluctancia y evita saturar: almacena casi toda la energía")
    # segundo camino: energía de campo en núcleo + entrehierro con B = L·Ipk/(N·Ae)
    with con_precision():
        Wc = Bpk ** 2 / (2 * MU0 * Mur) * Ae * Le
        Wg = Bpk ** 2 / (2 * MU0) * Ae * lg
        ok = _cerca(Wc + Wg, W, Decimal("1e-30")) and Bpk <= Bmax * (1 + Decimal("1e-30"))
        # L recalculada = N²/ℜ y B desde ℜ·Φ = N·I
        Lr = N * N / (R_core + lg / (MU0 * Ae))
        ok = ok and _cerca(Lr, L, Decimal("1e-30"))
    det = (f"energía en núcleo ({Wc} J) + entrehierro ({Wg} J) = ½LI² y L = N²/ℜ" if ok else "DIFIERE")
    return _res(calc, "N = L·I_pk/(B_max·A_e)", res, f"L={l}, Ipk={ipk}, Ae={ae}", tr, ok, det, "",
                hipotesis=("entrehierro concentrado", "sin dispersión de bordes"))


# ---------------------------------------------------------------------------
registra(Calculadora(
    "CI-CALC-balance-flujo", "potencia",
    "Balance de flujo en push-pull: deriva de B por desbalance de voltios-segundo (PW-12)",
    (("Vin", "V"), ("D1", "1"), ("D2", "1"), ("desbalance", "1"), ("f", "Hz"), ("N", "1"),
     ("Ae", "mm2"), ("Bsat", "T"), ("ciclos", "1")),
    ("dB_ciclo", "dB_swing", "deriva_total", "Bmax_sim", "ciclos_a_bsat", "satura", "ciclo_satura"),
    "Δλ_neto/ciclo = Vin·T·(D1 − desbalance·D2); ΔB_neto = Δλ/(N·Ae); el flujo deriva esa cantidad por ciclo",
    "push-pull simétrico con desbalance relativo en el segundo semiciclo; sin resistencia ni "
    "saturación suave (la saturación se declara al alcanzar Bsat)",
    "simulación ciclo a ciclo de los voltios-segundo por semiciclo frente a la fórmula cerrada", "PW"))


def calc_balance_flujo(vin: str, d1: str, d2: str, f: str, n: str, ae: str, bsat: str,
                       ciclos: str, desbalance: str = "1"):
    """Deriva (walking flux) del núcleo en un push-pull con desbalance de voltios-segundo."""
    calc = CALC["CI-CALC-balance-flujo"]
    V, F = _q(vin, "V", "Vin"), _q(f, "Hz", "f")
    D1, D2, Des = _num(d1, "D1"), _num(d2, "D2"), _num(desbalance, "desbalance")
    Nn, Ae = _num(n, "N"), _area(ae, "Ae")
    Bsat = _num(bsat.replace("T", "").strip(), "Bsat")
    Cic = _num(ciclos, "ciclos")
    if min(V, F, Nn, Ae, Bsat, Des) <= 0 or not (0 < D1 < 1) or not (0 < D2 < 1) \
            or Cic != Cic.to_integral_value() or not (1 <= Cic <= 100000):
        raise EntradaInvalida("Vin, f, N, Ae, Bsat, desbalance > 0; 0<D1,D2<1; ciclos entero 1..100000")
    tr = Traza()
    with con_precision():
        T = Decimal(1) / F
        dlam1 = V * D1 * T
        dlam2 = V * D2 * Des * T
        dB_neto = (dlam1 - dlam2) / (Nn * Ae)
        dB_swing = dlam1 / (Nn * Ae)
        deriva = dB_neto * Cic
        b, bmax, primero = D0, D0, None
        for ciclo in range(1, int(Cic) + 1):
            b += dlam1 / (Nn * Ae)
            bmax = max(bmax, abs(b))
            b -= dlam2 / (Nn * Ae)
            bmax = max(bmax, abs(b))
            if primero is None and bmax >= Bsat:
                primero = ciclo                 # el pico llega antes que la deriva sola
        ciclos_bsat = (Bsat / abs(dB_neto)) if dB_neto != 0 else None
        satura = bmax >= Bsat
        ok = _cerca(b, deriva, Decimal("1e-30")) and bmax <= abs(deriva) + dB_swing
        res = {"dB_ciclo": dB_neto, "dB_swing": dB_swing, "deriva_total": deriva,
               "Bmax_sim": bmax, "ciclos_a_bsat": ciclos_bsat, "satura": satura,
               "ciclo_satura": primero}
        tr.anade("balance", "Δλ_neto = Vin·T·(D1 − desbalance·D2); ΔB = Δλ/(N·Ae)",
                 despues=f"ΔB/ciclo = {dB_neto} T, deriva en {int(Cic)} ciclos = {deriva} T, Bmax sim = {bmax} T",
                 motivo="si los voltios-segundo de los dos semiciclos no se cancelan, el flujo camina hacia la saturación")
    det = ("simulación ciclo a ciclo y fórmula cerrada coinciden" if ok else "DIFIERE")
    return _res(calc, "ΔB = Vin·T·(D1 − desbalance·D2)/(N·Ae)", res,
                f"Vin={vin}, D1={d1}, D2={d2}, f={f}, N={n}, Ae={ae}", tr, ok, det, "T",
                hipotesis=("sin resistencia en el devanado", "sin saturación suave: Bsat es umbral duro"))


# Núcleo dado (hoja de características) con o sin entrehierro: análisis (2026-11-30)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-nucleo", "potencia", "Núcleo con o sin entrehierro: reluctancias, A_L, L, NI máximo, I_sat y energía",
    (("le", "mm"), ("Ae", "mm2"), ("mur", "1"), ("Bsat", "T"), ("N", "1"), ("Amin", "mm2"), ("lg", "m"),
     ("Ag", "mm2"), ("dg", "mm")),
    ("R_nucleo", "R_gap", "R_total", "AL", "L", "NI_max", "I_sat", "energia", "L_sin_gap", "I_sat_sin_gap",
     "energia_sin_gap", "ganancia_energia"),
    "ℜ_n = l_e/(μ₀μ_rA_e); ℜ_g = l_g/(μ₀A_g); A_L = 1/ℜ; L = N²/ℜ; Φ_max = B_sat·A_min; (NI)_max = ℜ·Φ_max; "
    "I_sat = (NI)_max/N; W = ½·L·I_sat²",
    "reluctancia de un solo camino (l_e, A_e de la hoja); entrehierro concentrado de sección A_g (la de la pierna "
    "central si se da su diámetro d_g), sin dispersión de bordes; satura primero la sección mínima A_min",
    "energía de campo Φ²ℜ/2 en núcleo y entrehierro por separado, y L·I = N·Φ en saturación", "PW"))


def calc_nucleo(le: str, ae: str, mur: str, bsat: str, n: str = "1", amin: str | None = None,
                lg: str | None = None, ag: str | None = None, dg: str | None = None):
    """Análisis de un núcleo dado: A_L, inductancia, corriente de saturación y energía, con y sin entrehierro.

    ``dg`` es el diámetro de una pierna central redonda (A_g = π·d_g²/4); ``ag`` la sección del entrehierro
    directamente. Sin ninguno de los dos, A_g = A_e. Sin ``amin``, A_min = A_e."""
    calc = CALC["CI-CALC-nucleo"]
    Le, Ae = _leer(le, "longitud", "le"), _area(ae, "Ae")
    Mur, Bs = _num(mur, "mur"), _num(bsat.replace("T", "").strip(), "Bsat")
    N = _num(n, "N")
    Amin = _area(amin, "Amin") if amin is not None else Ae
    if min(Le, Ae, Mur, Bs, N, Amin) <= 0:
        raise EntradaInvalida("le, Ae, μr, Bsat, N y Amin > 0")
    if ag is not None and dg is not None:
        raise EntradaInvalida("da la sección del entrehierro (Ag) o el diámetro de la pierna (dg), no los dos")
    tr = Traza()
    with con_precision():
        Lg = _leer(lg, "longitud", "lg") if lg is not None else D0
        if Lg < 0:
            raise EntradaInvalida("lg ≥ 0")
        if dg is not None:
            Dg = _leer(dg, "longitud", "dg")
            Ag = decimal_pi() * Dg * Dg / 4
        else:
            Ag = _area(ag, "Ag") if ag is not None else Ae
        if Ag <= 0:
            raise EntradaInvalida("la sección del entrehierro debe ser > 0")
        Rn = Le / (MU0 * Mur * Ae)
        Rg = Lg / (MU0 * Ag)
        Rt = Rn + Rg
        phi = Bs * Amin
        def caso(R):
            L_ = N * N / R
            ni = R * phi
            i_ = ni / N
            return L_, ni, i_, L_ * i_ * i_ / 2
        L, NI, Is, W = caso(Rt)
        L0, NI0, Is0, W0 = caso(Rn)
        tr.anade("reluctancias", "ℜ_n = l_e/(μ₀μ_rA_e), ℜ_g = l_g/(μ₀A_g)", despues=f"ℜ_n = {Rn} A/Wb, ℜ_g = {Rg} A/Wb",
                 motivo="núcleo y entrehierro en serie en el mismo camino del flujo")
        tr.anade("inductancia", "A_L = 1/ℜ; L = N²·A_L", despues=f"A_L = {1 / Rt} H, L = {L} H",
                 motivo="una espira enlaza Φ = 1/ℜ por amperio")
        tr.anade("saturacion", "(NI)_max = ℜ·B_sat·A_min; I_sat = (NI)_max/N", despues=f"(NI)_max = {NI} A·vuelta, I_sat = {Is} A",
                 motivo="la sección más estrecha llega antes a B_sat")
        tr.anade("energia", "W = ½·L·I_sat²", despues=f"W = {W} J (sin entrehierro {W0} J)",
                 motivo="el entrehierro baja L pero sube I_sat más deprisa: almacena más energía")
        # segundo camino: energía de campo por partes y L·I = N·Φ en saturación
        Wc = phi * phi * Rn / 2
        Wgap = phi * phi * Rg / 2
        ok = _cerca(Wc + Wgap, W, Decimal("1e-30")) and _cerca(L * Is, N * phi, Decimal("1e-30"))
    return _res(calc, "L = N²/ℜ; I_sat = ℜ·B_sat·A_min/N",
                {"R_nucleo": Rn, "R_gap": Rg, "R_total": Rt, "AL": 1 / Rt, "AL_sin_gap": 1 / Rn, "A_gap": Ag,
                 "L": L, "NI_max": NI, "I_sat": Is, "energia": W,
                 "L_sin_gap": L0, "NI_max_sin_gap": NI0, "I_sat_sin_gap": Is0, "energia_sin_gap": W0,
                 "ganancia_energia": W / W0},
                f"le={le}, Ae={ae}, μr={mur}, Bsat={bsat}, N={n}" + (f", lg={lg}" if lg else ""), tr, ok,
                "energía de campo en núcleo y entrehierro por separado y L·I = N·Φ en saturación", "",
                hipotesis=("un solo camino magnético", "sin dispersión de bordes"))


# ---------------------------------------------------------------------------
# PW-17: pérdidas del magnético
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-perdidas-magneticos", "potencia", "Pérdidas de núcleo (Steinmetz) y de cobre (pelicular)",
    (("datos", "lista (f, B, Pv)"), ("f", "Hz"), ("B", "T"), ("Vol", "m3"), ("a", "m"), ("Idc", "A"),
     ("capas", "1"), ("espesor", "m"), ("diametro", "m"), ("porosidad", "1")),
    ("k", "alfa", "beta", "Pv", "delta", "FR", "Pcu", "Delta", "FR_dowell"),
    "P_v = k·f^α·B^β (ajuste lineal de ln P_v = ln k + α ln f + β ln B); δ = √(2/(ωμ₀σ)); "
    "R_ac/R_dc = Re[(γa/2)·J₀(γa)/J₁(γa)] con γ = (1+j)/δ; Dowell con m capas y Δ = (h/δ)√η: "
    "F_R = Δ[(sinh2Δ+sin2Δ)/(cosh2Δ−cos2Δ) + (2/3)(m²−1)(sinhΔ−sinΔ)/(coshΔ+cosΔ)]",
    "Steinmetz válido en el rango ajustado; hilo redondo aislado sin proximidad (a) o devanado de m capas "
    "con Dowell (1-D, sinusoidal, capas llenas del ancho de ventana, sin entrehierro cercano ni efecto 2-D; "
    "hilo redondo por espesor equivalente h = d√(π/4) y porosidad η)",
    "ajuste con ecuaciones normales exactas (Fraction); R_ac/R_dc contra la serie de Bessel complejo y el límite a/(2δ); "
    "Dowell contra la integral numérica de |dH/dx|² de la ecuación de difusión capa a capa", "PW"))


#: precisión de trabajo de Dowell: sinhΔ − sinΔ ≈ Δ³/3 pierde ~2·log10(1/Δ) cifras por cancelación
_PREC_DOWELL = 150
_DELTA_MIN = Decimal("1e-30")


def factor_dowell(delta: Decimal, capas: int) -> tuple:
    """``(F_R, parte_pelicular, parte_proximidad)`` de Dowell para ``Δ = h/δ`` y ``m`` capas.

    ``F_R = Δ·[(sinh 2Δ + sin 2Δ)/(cosh 2Δ − cos 2Δ)] + Δ·(2/3)(m²−1)·(sinh Δ − sin Δ)/(cosh Δ + cos Δ)``.
    El primer sumando es el efecto pelicular de una lámina; el segundo, la proximidad entre capas.
    """
    from decimal import localcontext
    if not isinstance(capas, int) or isinstance(capas, bool) or capas < 1:
        raise EntradaInvalida("capas debe ser un entero ≥ 1")
    if delta < _DELTA_MIN:
        raise EntradaInvalida(f"Δ = {delta} < 1e-30: fuera del rango del cálculo (F_R = 1 a esa precisión)")
    with localcontext() as ctx:
        ctx.prec = _PREC_DOWELL
        # ``decimal_sinh/cosh`` trabajan a 50+15 cifras y no respetan este contexto: para Δ ≪ 1 la
        # resta sinhΔ − sinΔ ≈ Δ³/3 se quedaría sin cifras. sinh/cosh por exp en la precisión de aquí;
        # sin/cos con un contexto explícito de la misma precisión.
        tc = make_context(_PREC_DOWELL - 50)
        sinh = lambda x: (x.exp() - (-x).exp()) / 2
        cosh = lambda x: (x.exp() + (-x).exp()) / 2
        sin = lambda x: decimal_sin(x, tc)
        cos = lambda x: decimal_cos(x, tc)
        d2 = 2 * delta
        pel = delta * (sinh(d2) + sin(d2)) / (cosh(d2) - cos(d2))
        prox = (delta * Decimal(2) * (capas * capas - 1) / 3
                * (sinh(delta) - sin(delta)) / (cosh(delta) + cos(delta)))
        total = pel + prox
    # a la precisión de trabajo del repo (50), no a la ambiente: ``+x`` fuera del ``with`` redondearía a 28
    r50 = make_context()
    return r50.plus(total), r50.plus(pel), r50.plus(prox)


def _dowell_por_difusion(delta: Decimal, capas: int) -> Decimal:
    """Segundo camino: resuelve ``H'' = γ²H`` en cada capa y suma ``∫|H'|²``.

    Capa ``p`` (de la cara de MMF nula hacia fuera): ``H(0) = p−1`` y ``H(h) = p`` en
    unidades de ``I/b`` (la corriente de cada capa sube el campo en 1). Con
    ``x`` en unidades de ``h``, ``γh = (1+j)Δ``. ``F_R = (1/m)·Σ_p ∫₀¹ |H'|² dx``
    (en DC cada capa da exactamente 1).
    """
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 60
        gh = Z(delta, delta)
        e_mas, e_menos = gh.exp(), (-gh).exp()
        total = Decimal(0)
        for p in range(1, capas + 1):
            a0, a1 = Decimal(p - 1), Decimal(p)
            A = (Z(a1) - e_menos * a0) / (e_mas - e_menos)
            B = Z(a0) - A

            def f(x, A=A, B=B):
                g = Z(delta * x, delta * x)
                m, c, s = g.r.exp(), decimal_cos(g.i), decimal_sin(g.i)
                # e^{±g} comparten exp(Δx), cos(Δx) y sin(Δx); 1/e^g = e^{−g} con la misma parte real
                eps = Z(m * c, m * s)
                eminus = Z(c / m, -s / m)
                return (gh * (A * eps - B * eminus)).mod2()

            # 5 puntos de Gauss por panel: 3 paneles ya dan ≤ 7e-12 para Δ = 2 y ⌈1.5Δ⌉ deja
            # el error en ~1e-11 hasta Δ = 20 (el contraste acepta 1e-9; barrido en
            # CIRCUITS_CI16_RENDIMIENTO.md y en la prueba perf). El factor 40 + 8Δ anterior
            # era ~20× más fino de lo que la tolerancia pide.
            paneles = max(3, int((delta * Decimal("1.5")).to_integral_value(rounding="ROUND_CEILING")))
            total += _gauss5(f, Decimal(0), Decimal(1), paneles)
        return total / capas


def _gauss5_tres(f, a: Decimal, b: Decimal, paneles: int) -> tuple:
    """Regla de 5 puntos de Gauss por panel para un integrando de tres componentes.

    Los tres integrandos de la verificación pelicular comparten ``J₀(γr)/J₀(γa)``: una sola
    evaluación por nodo en vez de tres, con los mismos nodos, pesos y orden de suma.
    """
    r = decimal_sqrt(Decimal(10) / 7)
    x1, x2 = decimal_sqrt(5 - 2 * r) / 3, decimal_sqrt(5 + 2 * r) / 3
    s70 = decimal_sqrt(70)
    nodos = ((Decimal(0), Decimal(128) / 225), (x1, (322 + 13 * s70) / 900),
             (-x1, (322 + 13 * s70) / 900), (x2, (322 - 13 * s70) / 900),
             (-x2, (322 - 13 * s70) / 900))
    h = (b - a) / paneles
    t0 = t1 = t2 = Decimal(0)
    for k in range(paneles):
        c = a + (k + Decimal("0.5")) * h
        for x, w in nodos:
            p, q, t = f(c + x * h / 2)
            t0 += w * p
            t1 += w * q
            t2 += w * t
    return t0 * h / 2, t1 * h / 2, t2 * h / 2


def _jn(n: int, z: Z) -> Z:
    """J_n(z) por serie de potencias (complejo, ``Decimal``)."""
    term = Z(1)
    for i in range(1, n + 1):
        term = term * (z / 2) / i
    if n == 0:
        term = Z(1)
    elif n == 1:
        term = z / 2
    s, k = Z(0), 0
    q = z * z / 4
    while True:
        s = s + term
        k += 1
        term = -term * q / (k * (k + n))
        if term.mod2() < Decimal("1e-100") and k > 5:
            break
        if k > 3000:
            break
    return s


def calc_perdidas_magneticos(datos: list | None = None, f: str | None = None, b: str | None = None,
                             vol: str | None = None, a: str | None = None, idc: str | None = None,
                             rdc: str | None = None, k: str | None = None, alfa: str | None = None,
                             beta: str | None = None, capas: int | None = None,
                             espesor: str | None = None, diametro: str | None = None,
                             porosidad: str = "1"):
    """Ajusta Steinmetz con ``datos`` (o recibe ``k``, ``alfa``, ``beta``) y calcula pérdidas de núcleo y cobre.

    Con ``capas`` (m) y ``espesor`` (lámina) o ``diametro`` (hilo redondo) añade el factor de
    Dowell ``F_R`` del devanado de ``m`` capas (CI-PW-17), con ``Δ = (h/δ)·√η``."""
    calc = CALC["CI-CALC-perdidas-magneticos"]
    if capas is not None:
        if (espesor is None) == (diametro is None):
            raise EntradaInvalida("Dowell: da el espesor de la lámina o el diámetro del hilo, uno solo")
        if f is None:
            raise EntradaInvalida("Dowell necesita la frecuencia f")
    elif espesor is not None or diametro is not None:
        raise EntradaInvalida("espesor/diámetro solo tienen sentido con el número de capas")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        if datos is not None:
            if len(datos) < 3:
                raise EntradaInvalida("el ajuste log-log necesita al menos 3 puntos (f, B, P_v)")
            pts = []
            for d in datos:
                if len(d) != 3:
                    raise EntradaInvalida("cada dato es (f, B, P_v)")
                ff, bb, pp = (_num(str(x), "dato") for x in d)
                if min(ff, bb, pp) <= 0:
                    raise EntradaInvalida("f, B y P_v deben ser > 0")
                pts.append((ff.ln(), bb.ln(), pp.ln()))
            n = len(pts)
            F = Fraction
            S = lambda g: sum((F(g(p)) for p in pts), F(0))
            M = [[F(n), S(lambda p: p[0]), S(lambda p: p[1])],
                 [S(lambda p: p[0]), S(lambda p: p[0] ** 2), S(lambda p: p[0] * p[1])],
                 [S(lambda p: p[1]), S(lambda p: p[0] * p[1]), S(lambda p: p[1] ** 2)]]
            rhs = [S(lambda p: p[2]), S(lambda p: p[0] * p[2]), S(lambda p: p[1] * p[2])]
            try:
                c0, ca, cb = gauss(M, rhs)
            except ZeroDivisionError:
                raise EntradaInvalida("los datos no determinan (k, α, β): f y B varían de forma colineal")
            K, A_, B_ = _dec(c0).exp(), _dec(ca), _dec(cb)
            out.update({"k": K, "alfa": A_, "beta": B_})
            res = [pp - (c0_ := _dec(c0)) - A_ * ff - B_ * bb for ff, bb, pp in pts]
            out["residuo_rms"] = decimal_sqrt(sum((r * r for r in res), D0) / n)
            # ortogonalidad de los residuos a las columnas (1, ln f, ln B)
            ort = max(abs(sum(res, D0)), abs(sum((r * p[0] for r, p in zip(res, pts)), D0)),
                      abs(sum((r * p[1] for r, p in zip(res, pts)), D0)))
            ok = ok and ort <= Decimal("1e-30") * n * max(Decimal(1), max(abs(p[2]) for p in pts))
            partes.append("ajuste: residuos ortogonales a (1, ln f, ln B)")
            tr.anade("steinmetz", "ln P_v = ln k + α ln f + β ln B", despues=f"k = {K}, α = {A_}, β = {B_}",
                     motivo="la ley de potencias se vuelve lineal en logaritmos")
        elif k is not None and alfa is not None and beta is not None:
            K, A_, B_ = _num(k, "k"), _num(alfa, "alfa"), _num(beta, "beta")
            out.update({"k": K, "alfa": A_, "beta": B_})
        else:
            K = A_ = B_ = None
        if f is not None:
            ff = _q(f, "Hz", "f")
            if ff <= 0:
                raise EntradaInvalida("f debe ser > 0")
            w = 2 * decimal_pi() * ff
            delta = decimal_sqrt(2 / (w * MU0 * SIGMA_CU))
            out["delta"] = delta
            out["delta_um_a_1MHz"] = decimal_sqrt(2 / (2 * decimal_pi() * Decimal("1e6") * MU0 * SIGMA_CU)) * Decimal("1e6")
            if b is not None and K is not None and vol is not None:
                Bt, V = _num(b.replace("T", "").strip(), "B"), _num(vol.replace("m3", "").strip(), "Vol (m³)")
                if min(Bt, V) <= 0:
                    raise EntradaInvalida("B y Vol deben ser > 0")
                pv = K * ff ** A_ * Bt ** B_
                out["Pv"], out["Pnucleo"] = pv, pv * V
                tr.anade("nucleo", "P_v = k·f^α·B^β", despues=f"P_v = {pv} W/m³, P_núcleo = {pv * V} W",
                         motivo="pérdidas por histéresis y corrientes parásitas del núcleo")
            if a is not None:
                aa = _q(a, "m", "a")
                if aa <= 0:
                    raise EntradaInvalida("el radio a debe ser > 0")
                if aa > 60 * delta:                 # la serie de Bessel y el contraste solo están medidos hasta ahí
                    raise EntradaInvalida(f"el radio a pasa de 60 profundidades peliculares ({escrita(60 * delta, 'm')}): el hilo es demasiado grueso para esa f")
                gam = Z(1, 1) / delta
                x = gam * aa
                j0a = _jn(0, x)
                fr = (x / 2 * j0a / _jn(1, x)).r
                out["FR"] = fr
                out["FR_asintotico"] = aa / (2 * delta) + Decimal("0.25")
                tr.anade("pelicular", "R_ac/R_dc = Re[(γa/2)·J₀(γa)/J₁(γa)]",
                         despues=f"δ = {delta} m, a/δ = {aa / delta}, F_R = {fr}",
                         motivo="la corriente se concentra en una corona de espesor δ: la resistencia crece con la frecuencia")
                if idc is not None and rdc is not None:
                    I, R0 = _q(idc, "A", "Irms"), _q(rdc, "ohm", "Rdc")
                    out["Pcu"] = I * I * R0 * fr
                # segundo camino: R_ac/R_dc = π a² ∫|J|² dA / |I|² con J(r) = J₀(γr)/J₀(γa) integrada numéricamente
                def integrando(rr):
                    j = _jn(0, gam * rr) / j0a
                    return j.mod2() * rr, j.r * rr, j.i * rr
                # 5 puntos de Gauss convergen de sobra: el error frente a una referencia de 400
                # paneles es ≤ 7e-12 hasta a/δ = 40 y ≤ 4e-10 hasta 60 (el contraste acepta 1e-8).
                rel = (aa / delta).to_integral_value(rounding="ROUND_CEILING")
                paneles = max(16, min(60, 2 * int(rel)))
                num, re_int, im_int = _gauss5_tres(integrando, D0, aa, paneles)
                fr_num = aa * aa * num / (2 * (re_int ** 2 + im_int ** 2))
                ok = ok and _cerca(fr, fr_num, Decimal("1e-8"))
                partes.append("R_ac/R_dc por integral numérica de |J(r)|² coincide")
                if aa / delta > 3:
                    ok = ok and abs(fr - out["FR_asintotico"]) / fr < Decimal("0.05")
                    partes.append("límite a/(2δ) + 1/4 dentro del 5 %")
            if capas is not None:
                if isinstance(capas, bool) or not isinstance(capas, int) or capas < 1:
                    raise EntradaInvalida("capas debe ser un entero ≥ 1")
                eta = _num(porosidad, "porosidad")
                if not (0 < eta <= 1):
                    raise EntradaInvalida("la porosidad η debe cumplir 0 < η ≤ 1")
                if espesor is not None:
                    h = _q(espesor, "m", "espesor")
                else:
                    h = _q(diametro, "m", "diámetro") * decimal_sqrt(decimal_pi() / 4)
                if h <= 0:
                    raise EntradaInvalida("el espesor (o el diámetro) debe ser > 0")
                delta_d = h / delta * decimal_sqrt(eta)
                fr_d, fr_pel, fr_prox = factor_dowell(delta_d, capas)
                out.update({"Delta": delta_d, "FR_dowell": fr_d, "FR_dowell_pelicular": fr_pel,
                            "FR_dowell_proximidad": fr_prox, "capas": capas})
                tr.anade("dowell", "F_R = Δ[(sinh2Δ+sin2Δ)/(cosh2Δ−cos2Δ) + (2/3)(m²−1)(sinhΔ−sinΔ)/(coshΔ+cosΔ)]",
                         despues=f"Δ = {delta_d}, m = {capas}: F_R = {fr_d} (pelicular {fr_pel} + proximidad {fr_prox})",
                         motivo="cada capa ve el campo de las anteriores: la proximidad crece como m² y domina "
                                "en cuanto Δ pasa de ~1")
                if idc is not None and rdc is not None:
                    I, R0 = _q(idc, "A", "Irms"), _q(rdc, "ohm", "Rdc")
                    out["Pcu_dowell"] = I * I * R0 * fr_d
                fr_dif = _dowell_por_difusion(delta_d, capas)
                coincide = _cerca(fr_d, fr_dif, Decimal("1e-9"))
                ok = ok and coincide
                partes.append("Dowell por integral de la difusión capa a capa "
                              + ("coincide" if coincide else f"DIFIERE ({fr_dif})"))
        if not out:
            raise EntradaInvalida("no hay nada que calcular")
    det = "; ".join(partes) if ok and partes else ("fórmulas directas (sin segundo camino numérico)" if ok else "DIFIERE")
    return _res(calc, "P_v = k f^α B^β | R_ac/R_dc", out, "magnéticos", tr, ok, det, "W",
                hipotesis=("Steinmetz en el rango ajustado", "hilo redondo aislado"))


# ---------------------------------------------------------------------------
# PW-18: pérdidas en MOSFET y diodo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-perdidas-semiconductor", "potencia", "Pérdidas del MOSFET y del diodo",
    (("Id", "A"), ("dI", "A"), ("D", "1"), ("Rds25", "ohm"), ("tc", "1/K"), ("Tj", "°C"), ("Vds", "V"),
     ("tr", "s"), ("tf", "s"), ("f", "Hz"), ("Qg", "C"), ("Vgs", "V"), ("Coss", "F"), ("VF", "V"), ("rd", "ohm")),
    ("Pc", "Psw", "Pg", "Poss", "Ptot", "Pdiodo"),
    "P_c = I_rms²·R_ds(on)(T_j), I_rms² = D(I² + ΔI²/12); P_sw = ½V_dsI_d(t_r+t_f)f; P_g = Q_gV_gsf; "
    "P_oss = ½C_ossV²f; diodo V_FI_avg + r_dI_rms² + Q_rrV_Rf",
    "transiciones lineales de tensión y corriente; R_ds(on) lineal en T_j",
    "integración numérica de la potencia instantánea en un periodo de conmutación", "PW"))


def calc_perdidas_semiconductor(id_: str, vds: str, f: str, d: str = "0.5", di: str = "0 A",
                                rds25: str = "10 mohm", tc: str = "0.006", tj: str = "25",
                                tr_: str = "20 ns", tf: str = "20 ns", qg: str | None = None,
                                vgs: str | None = None, coss: str | None = None,
                                vf: str | None = None, rd: str = "0 ohm", iavg_diodo: str | None = None,
                                irms_diodo: str | None = None, qrr: str | None = None, vr: str | None = None):
    """Reparto de pérdidas del interruptor y del diodo en un periodo de conmutación."""
    calc = CALC["CI-CALC-perdidas-semiconductor"]
    Id, Vds, Fs, Dd = _q(id_, "A", "Id"), _q(vds, "V", "Vds"), _q(f, "Hz", "f"), _num(d, "D")
    dI, Rds, TC, Tj = _q(di, "A", "dI"), _q(rds25, "ohm", "Rds25"), _num(tc, "tc"), _num(tj, "Tj")
    Tr, Tf = _q(tr_, "s", "tr"), _q(tf, "s", "tf")
    if min(Id, Vds, Fs, Rds) <= 0 or not (0 < Dd < 1) or dI < 0 or TC < 0 or Tr < 0 or Tf < 0:
        raise EntradaInvalida("Id, Vds, f, Rds25 > 0; 0 < D < 1; dI, tc, tr, tf ≥ 0")
    if (Tr + Tf) * Fs >= Dd:
        raise EntradaInvalida("las transiciones no caben en el tiempo de encendido (t_r+t_f ≥ D·T)")
    tr = Traza()
    out: dict = {}
    with con_precision():
        T = 1 / Fs
        Rt = Rds * (1 + TC * (Tj - 25))
        irms2 = Dd * (Id * Id + dI * dI / 12)
        Pc = irms2 * Rt
        i_on, i_off = Id - dI / 2, Id + dI / 2
        Psw = Vds * (i_on * Tr + i_off * Tf) * Fs / 2          # modelo de solape: la corriente sube con V_ds y luego cae la tensión
        Psw_formula_Imedio = Vds * Id * (Tr + Tf) * Fs / 2
        out.update({"Rds_Tj": Rt, "Irms_mos": decimal_sqrt(irms2), "Pc": Pc, "Psw": Psw,
                    "Psw_con_I_medio": Psw_formula_Imedio, "Psw_transiciones_simultaneas": Vds * (i_on * Tr + i_off * Tf) * Fs / 6})
        Pg = Poss = D0
        if qg is not None and vgs is not None:
            Pg = _q(qg, "C", "Qg") * _q(vgs, "V", "Vgs") * Fs
        if coss is not None:
            Poss = _q(coss, "F", "Coss") * Vds * Vds * Fs / 2
        out.update({"Pg": Pg, "Poss": Poss})
        Pmos = Pc + Psw + Pg + Poss
        out["Pmos"] = Pmos
        Pdiodo = D0
        if vf is not None:
            VF, RD = _q(vf, "V", "VF"), _q(rd, "ohm", "rd")
            Iav = _q(iavg_diodo, "A", "Iavg") if iavg_diodo else Id * (1 - Dd)
            Irm = _q(irms_diodo, "A", "Irms") if irms_diodo else decimal_sqrt((1 - Dd) * (Id * Id + dI * dI / 12))
            Prr = _q(qrr, "C", "Qrr") * _q(vr, "V", "VR") * Fs if (qrr and vr) else D0
            Pdiodo = VF * Iav + RD * Irm * Irm + Prr
            out.update({"Pdiodo": Pdiodo, "Prr": Prr})
        out["Ptot"] = Pmos + Pdiodo
        tr.anade("mosfet", "P = P_c + P_sw + P_g + P_oss", despues=f"{Pc} + {Psw} + {Pg} + {Poss} = {Pmos} W",
                 motivo="la conducción manda a baja frecuencia, la conmutación y la puerta crecen con f")
    # segundo camino: integral de v·i sobre un periodo con las formas de onda lineales a trozos
    with con_precision():
        # conducción: i(t) rampa de Id−dI/2 a Id+dI/2 durante D·T
        ramp = lambda t: Id - dI / 2 + dI * t / (Dd * T)
        Pc_n = _gauss5(lambda t: ramp(t) ** 2 * Rt, D0, Dd * T, 40) / T
        # conmutación (modelo de solape, mitades iguales): encendido = corriente sube con V_ds, luego cae la tensión
        e_on = _gauss5(lambda t: Vds * (i_on * t / (Tr / 2)), D0, Tr / 2, 8) + \
            _gauss5(lambda t: Vds * (1 - t / (Tr / 2)) * i_on, D0, Tr / 2, 8) if Tr > 0 else D0
        e_off = _gauss5(lambda t: Vds * (t / (Tf / 2)) * i_off, D0, Tf / 2, 8) + \
            _gauss5(lambda t: Vds * (i_off * (1 - t / (Tf / 2))), D0, Tf / 2, 8) if Tf > 0 else D0
        Psw_n = (e_on + e_off) * Fs
        ok = _cerca(Pc_n, Pc, Decimal("1e-20")) and _cerca(Psw_n, Psw, Decimal("1e-20"))
    det = ("conducción y conmutación (modelo de solape) por integral numérica coinciden; con transiciones "
           "simultáneas lineales sería 1/3 de esa pérdida" if ok else "DIFIERE")
    return _res(calc, "P = I²R_ds + ½VI(t_r+t_f)f + …", out, f"Id={id_}, Vds={vds}, f={f}", tr, ok, det, "W",
                hipotesis=("transiciones lineales", "R_ds(on) lineal en T_j"))


__all__ = ["calc_inductor", "calc_perdidas_magneticos", "calc_perdidas_semiconductor"]
