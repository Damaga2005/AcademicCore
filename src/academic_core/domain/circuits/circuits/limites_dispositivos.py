# SPDX-License-Identifier: MIT
"""Límites de operación de dispositivos semiconductores y área de operación segura (SOA) (C-09).

* ``calc_limites_soa``: evalúa el punto de trabajo (V, I) frente a los límites de
  tensión de ruptura (BV_CEO / BV_CBO / BV_EBO en BJT, V_DS,max / V_GS,max en MOSFET,
  V_R,max en diodo), corriente máxima (I_max), potencia máxima con derrateo térmico
  (P_max(T_a) = (T_j,max − T_a) / θ_ja) y segunda ruptura (opcional en BJT).

Cada cálculo se comprueba por un segundo camino independiente en aritmética exacta
(verificación directa de las desigualdades de frontera, identidad de avalancha
BV_CEO = BV_CBO / β^(1/n) y equilibrio térmico T_j(P_max) = T_j,max).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca

registra(Calculadora(
    "CI-CALC-limites-soa", "dispositivos",
    "Límites de operación y área de operación segura (SOA) de semiconductores",
    (("tipo", "bjt|mosfet|diodo"), ("v_op", "V"), ("i_op", "A"),
     ("v_max", "V"), ("i_max", "A"), ("p_max", "W")),
    ("dentro_soa", "p_op", "p_max_efectiva", "tj", "limite_activo",
     "margen_v", "margen_i", "margen_p", "margen_tj", "bv_ceo", "esquinas_soa"),
    "P = V·I ≤ P_max(T_a) = (T_j,max − T_a)/θ_ja; V ≤ V_max; I ≤ I_max; "
    "en BJT BV_CEO = BV_CBO / β^(1/n) y segunda ruptura I ≤ I_sb·(V_sb/V)^k_sb",
    "régimen continuo (DC SOA) en estado estacionario térmico; sin pulsos cortos ni "
    "autocalentamiento no uniforme",
    "recalculo exacto en Fraction de márgenes, equilibrio térmico T_j(P_max) = T_j,max "
    "y comprobación inversa de BV_CEO", "DE"))


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _pow_dec(base: Decimal, exp: Decimal) -> Decimal:
    """base**exp con contexto Decimal de alta precisión (base > 0)."""
    return (exp * base.ln()).exp()


def calc_limites_soa(
    v_op: str,
    i_op: str,
    i_max: str,
    tipo: str = "bjt",
    v_max: str | None = None,
    p_max: str | None = None,
    tj_max: str | None = None,
    t_amb: str = "25",
    rth_ja: str | None = None,
    bv_cbo: str | None = None,
    beta: str | None = None,
    n_avalancha: str = "4",
    v_gs: str | None = None,
    v_gs_max: str | None = None,
    v_sb: str | None = None,
    i_sb: str | None = None,
    k_sb: str = "2",
    t_pulso: str | None = None,
    duty_pulso: str | None = None,
    tau_termica: str | None = None,
):
    """Evalúa un punto de trabajo ``(v_op, i_op)`` frente al SOA de un BJT, MOSFET o diodo.

    Parámetros:
    - ``tipo``: ``"bjt"``, ``"mosfet"`` o ``"diodo"``.
    - ``v_op``, ``i_op``: tensión y corriente del punto de trabajo (en V y A, con unidades).
    - ``i_max``: corriente máxima admisible (I_C,max, I_D,max o I_F,max).
    - ``v_max``: tensión de ruptura o bloqueo máxima (BV_CEO, V_DS,max o V_R,max). En BJT puede
      omitirse si se suministran ``bv_cbo`` y ``beta`` (se obtiene BV_CEO = BV_CBO / β^(1/n)).
    - ``p_max``: potencia máxima nominal en W; si se dan ``tj_max`` y ``rth_ja`` (K/W o °C/W),
      se calcula también el derrateo térmico ``P_term = (T_j,max − T_a) / θ_ja`` y rige el menor.
    - ``v_gs``, ``v_gs_max``: límite opcional de tensión de puerta en MOSFET (``|V_GS| ≤ V_GS,max``).
    - ``v_sb``, ``i_sb``, ``k_sb``: frontera opcional de segunda ruptura en BJT para ``V > V_sb``.
    """
    calc = CALC["CI-CALC-limites-soa"]
    t_norm = str(tipo).strip().lower()
    if t_norm not in ("bjt", "mosfet", "diodo"):
        raise EntradaInvalida(f"tipo «{tipo}» no reconocido; usa bjt, mosfet o diodo")

    V = _q(v_op, "V", "v_op")
    I = _q(i_op, "A", "i_op")
    Imax = _q(i_max, "A", "i_max")
    if V < 0 or I < 0:
        raise EntradaInvalida("v_op e i_op deben ser ≥ 0 (módulos del cuadrante de operación)")
    if Imax <= 0:
        raise EntradaInvalida("i_max debe ser > 0")

    tr = Traza()
    with con_precision():
        # 1. Tensión de ruptura / máxima
        bv_ceo_calc = None
        if bv_cbo is not None or beta is not None:
            if t_norm != "bjt":
                raise EntradaInvalida("bv_cbo y beta solo aplican a tipo='bjt'")
            if bv_cbo is None or beta is None:
                raise EntradaInvalida("para derivar BV_CEO hacen falta bv_cbo y beta a la vez")
            BVCBO = _q(bv_cbo, "V", "bv_cbo")
            B = _num(beta, "beta")
            N_av = _num(n_avalancha, "n_avalancha")
            if BVCBO <= 0 or B <= 1 or N_av <= 0:
                raise EntradaInvalida("bv_cbo > 0, beta > 1 y n_avalancha > 0 son obligatorios")
            bv_ceo_calc = BVCBO / _pow_dec(B, Decimal(1) / N_av)
            tr.anade(
                "bv_ceo", "BV_CEO = BV_CBO / β^(1/n)",
                despues=f"BV_CEO = {bv_ceo_calc} V",
                motivo="en emisor común con base abierta la multiplicación por avalancha se realimenta con β",
            )

        if v_max is not None:
            Vmax = _q(v_max, "V", "v_max")
            if Vmax <= 0:
                raise EntradaInvalida("v_max debe ser > 0")
            if bv_ceo_calc is not None and bv_ceo_calc < Vmax:
                Vmax = bv_ceo_calc
        elif bv_ceo_calc is not None:
            Vmax = bv_ceo_calc
        else:
            raise EntradaInvalida("indica v_max (o bv_cbo y beta para BJT)")

        # 2. Potencia máxima y derrateo térmico
        Pnom = None
        if p_max is not None:
            Pnom = _q(p_max, "W", "p_max")
            if Pnom <= 0:
                raise EntradaInvalida("p_max debe ser > 0")

        Pterm = None
        Tjmax = Tamb = Rth = Zth_eff = None
        if tj_max is not None or rth_ja is not None:
            if tj_max is None or rth_ja is None:
                raise EntradaInvalida("para derrateo térmico hacen falta tj_max y rth_ja")
            Tjmax = _num(tj_max, "tj_max")
            Tamb = _num(t_amb, "t_amb")
            Rth = _num(rth_ja, "rth_ja")
            if Rth <= 0:
                raise EntradaInvalida("rth_ja debe ser > 0")
            if Tjmax <= Tamb:
                raise EntradaInvalida("tj_max debe ser mayor que t_amb")
            if t_pulso is not None or duty_pulso is not None or tau_termica is not None:
                if not all(v is not None for v in (t_pulso, duty_pulso, tau_termica)):
                    raise EntradaInvalida("para SOA pulsado indica t_pulso, duty_pulso y tau_termica a la vez")
                Tp = _q(t_pulso, "s", "t_pulso")
                Dp = _num(duty_pulso, "duty_pulso")
                Tth = _q(tau_termica, "s", "tau_termica")
                if Tp <= 0 or Tth <= 0 or Dp <= 0 or Dp > 1:
                    raise EntradaInvalida("t_pulso > 0, tau_termica > 0 y duty_pulso en (0, 1]")
                Zth_eff = Rth * (Dp + (Decimal(1) - Dp) * (Decimal(1) - (-Tp / Tth).exp()))
                Pterm = (Tjmax - Tamb) / Zth_eff
                tr.anade(
                    "derrateo_pulsado", "Z_θ(t_p, D) = θ_ja·(D + (1−D)(1 − e^{−t_p/τ_th})); P_max,p = (T_j,max−T_a)/Z_θ",
                    despues=f"Z_θ = {Zth_eff} K/W (≤ {Rth} K/W), P_term,pulso = {Pterm} W",
                    motivo="en pulsos cortos la capacitancia térmica del encapsulado permite mayor potencia instantánea",
                )
            else:
                Zth_eff = Rth
                Pterm = (Tjmax - Tamb) / Rth
                tr.anade(
                    "derrateo", "P_term(T_a) = (T_j,max − T_a) / θ_ja",
                    despues=f"P_term = {Pterm} W",
                    motivo="la unión no puede superar T_j,max en régimen estacionario",
                )

        if Pnom is None and Pterm is None:
            raise EntradaInvalida("indica p_max o el par (tj_max, rth_ja)")
        if Pnom is not None and Pterm is not None:
            Pmax_ef = min(Pnom, Pterm)
        else:
            Pmax_ef = Pnom if Pnom is not None else Pterm

        # 3. Potencia y temperatura en el punto de trabajo
        Pop = V * I
        Tj = Tamb + Pop * Zth_eff if (Tamb is not None and Zth_eff is not None) else None
        tr.anade(
            "potencia_op", "P_op = V_op · I_op",
            despues=f"P_op = {Pop} W" + (f", T_j = {Tj} °C" if Tj is not None else ""),
            motivo="la disipación estacionaria determina la hipérbola térmica del SOA",
        )

        # 4. Segunda ruptura (opcional en BJT)
        Vsb = Isb = Ksb = None
        I_lim_sb = None
        if v_sb is not None or i_sb is not None:
            if t_norm != "bjt":
                raise EntradaInvalida("la segunda ruptura (v_sb, i_sb) solo aplica a tipo='bjt'")
            if v_sb is None or i_sb is None:
                raise EntradaInvalida("para segunda ruptura hacen falta v_sb e i_sb")
            Vsb = _q(v_sb, "V", "v_sb")
            Isb = _q(i_sb, "A", "i_sb")
            Ksb = _num(k_sb, "k_sb")
            if Vsb <= 0 or Isb <= 0 or Ksb <= 1:
                raise EntradaInvalida("v_sb > 0, i_sb > 0 y k_sb > 1 son obligatorios")
            if Vsb >= Vmax:
                raise EntradaInvalida("v_sb debe ser menor que v_max")
            if V > Vsb:
                I_lim_sb = Isb * _pow_dec(Vsb / V, Ksb)
                tr.anade(
                    "segunda_ruptura", "I_sb_lim(V) = I_sb · (V_sb / V)^k_sb",
                    despues=f"I_sb_lim = {I_lim_sb} A",
                    motivo="por encima de V_sb el foco térmico estrecha el SOA más rápido que la hipérbola P=cte",
                )

        # 5. Puerta MOSFET opcional
        ok_vgs = True
        margen_vgs = None
        if v_gs is not None or v_gs_max is not None:
            if t_norm != "mosfet":
                raise EntradaInvalida("v_gs y v_gs_max solo aplican a tipo='mosfet'")
            if v_gs is None or v_gs_max is None:
                raise EntradaInvalida("indica v_gs y v_gs_max a la vez")
            Vgs = abs(_q(v_gs, "V", "v_gs"))
            Vgs_max = _q(v_gs_max, "V", "v_gs_max")
            if Vgs_max <= 0:
                raise EntradaInvalida("v_gs_max debe ser > 0")
            ok_vgs = Vgs <= Vgs_max
            margen_vgs = (Vgs_max - Vgs) / Vgs_max

        # 6. Evaluación de fronteras y márgenes relativos (positivo = holgura, negativo = exceso)
        margen_v = (Vmax - V) / Vmax
        margen_i = (Imax - I) / Imax
        margen_p = (Pmax_ef - Pop) / Pmax_ef
        margen_tj = (Tjmax - Tj) / (Tjmax - Tamb) if (Tj is not None and Tjmax is not None and Tamb is not None) else None

        violaciones = []
        if V > Vmax:
            violaciones.append("ruptura")
        if I > Imax:
            violaciones.append("corriente")
        if Pop > Pmax_ef:
            violaciones.append("potencia")
        if Tj is not None and Tjmax is not None and Tj > Tjmax:
            violaciones.append("termico")
        if I_lim_sb is not None and I > I_lim_sb:
            violaciones.append("segunda_ruptura")
        if not ok_vgs:
            violaciones.append("puerta")

        dentro_soa = len(violaciones) == 0

        # Frontera activa (la de menor margen entre las comprobadas)
        margenes = [("ruptura", margen_v), ("corriente", margen_i), ("potencia", margen_p)]
        if margen_tj is not None:
            margenes.append(("termico", margen_tj))
        if I_lim_sb is not None:
            margenes.append(("segunda_ruptura", (I_lim_sb - I) / I_lim_sb))
        if margen_vgs is not None:
            margenes.append(("puerta", margen_vgs))
        limite_activo = min(margenes, key=lambda par: par[1])[0]

        # Esquinas de la envolvente SOA (V, I_max(V))
        v_codo_p = Pmax_ef / Imax
        esquinas: list[tuple[Decimal, Decimal]] = [(Decimal(0), Imax)]
        if v_codo_p < Vmax:
            esquinas.append((v_codo_p, Imax))
            if Vsb is not None and Isb is not None and Ksb is not None and Vsb > v_codo_p:
                i_en_vsb = min(Pmax_ef / Vsb, Isb)
                esquinas.append((Vsb, i_en_vsb))
                i_en_vmax = min(Pmax_ef / Vmax, Isb * _pow_dec(Vsb / Vmax, Ksb))
                esquinas.append((Vmax, i_en_vmax))
            else:
                esquinas.append((Vmax, Pmax_ef / Vmax))
        else:
            esquinas.append((Vmax, Imax))
        esquinas.append((Vmax, Decimal(0)))

        tr.anade(
            "veredicto_soa", "V ≤ V_max, I ≤ I_max, V·I ≤ P_max_ef",
            despues=("DENTRO del SOA" if dentro_soa else f"FUERA del SOA ({', '.join(violaciones)})")
            + f"; límite activo: {limite_activo}",
            motivo="el punto es seguro solo si respeta simultáneamente todas las fronteras del SOA",
        )

    # Segundo camino independiente: aritmética exacta Fraction sobre desigualdades y equilibrio térmico
    with con_precision():
        fV, fI = Fraction(V), Fraction(I)
        fVmax, fImax, fPmax = Fraction(Vmax), Fraction(Imax), Fraction(Pmax_ef)
        fPop = fV * fI
        ok_p = _cerca(Pop, _dec(fPop), Decimal("1e-25"))
        ok_mv = _cerca(margen_v, _dec((fVmax - fV) / fVmax), Decimal("1e-25"))
        ok_mi = _cerca(margen_i, _dec((fImax - fI) / fImax), Decimal("1e-25"))
        ok_mp = _cerca(margen_p, _dec((fPmax - fPop) / fPmax), Decimal("1e-25"))

        ok_term = True
        if Pterm is not None and Tjmax is not None and Tamb is not None and Zth_eff is not None:
            tj_en_pterm = Tamb + Pterm * Zth_eff
            ok_term = _cerca(tj_en_pterm, Tjmax, Decimal("1e-20")) and (Zth_eff <= Rth)

        ok_bv = True
        if bv_ceo_calc is not None and bv_cbo is not None and beta is not None:
            BVCBO = _q(bv_cbo, "V", "bv_cbo")
            B = _num(beta, "beta")
            N_av = _num(n_avalancha, "n_avalancha")
            # Comprobación inversa: (BV_CBO / BV_CEO)^n == β
            b_rec = _pow_dec(BVCBO / bv_ceo_calc, N_av)
            ok_bv = _cerca(b_rec, B, Decimal("1e-18"))

        ok = ok_p and ok_mv and ok_mi and ok_mp and ok_term and ok_bv
        detalle = (
            f"Fraction exacto: P_op={Pop} W, márgenes ok={ok_mv and ok_mi and ok_mp}, "
            f"equilibrio térmico ok={ok_term}, avalancha ok={ok_bv}"
        )

    valor = {
        "tipo": t_norm,
        "dentro_soa": dentro_soa,
        "violaciones": tuple(violaciones),
        "limite_activo": limite_activo,
        "v_op": V,
        "i_op": I,
        "p_op": Pop,
        "v_max": Vmax,
        "i_max": Imax,
        "p_max_efectiva": Pmax_ef,
        "zth_efectiva": Zth_eff,
        "tj": Tj,
        "bv_ceo": bv_ceo_calc,
        "margen_v": margen_v,
        "margen_i": margen_i,
        "margen_p": margen_p,
        "margen_tj": margen_tj,
        "esquinas_soa": tuple(esquinas),
    }
    return _res(
        calc,
        "V ≤ V_max; I ≤ I_max; V·I ≤ P_max(T_a)",
        valor,
        f"V={V} V, I={I} A, P={Pop} W, P_max={Pmax_ef} W → {'dentro' if dentro_soa else 'fuera'}",
        tr,
        ok,
        detalle,
        unidades="W",
        hipotesis=("SOA en continua estacionaria", f"dispositivo {t_norm}"),
    )


__all__ = ["calc_limites_soa"]
