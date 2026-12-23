# SPDX-License-Identifier: MIT
"""Física de dispositivos de libro de texto: unión PN con potenciales, estructura MOS,
punto MOS en vaciamiento, campo lineal a tramos, MOSFET en lineal, barra y transporte.

Todas las constantes de material son OPCIONALES y sustituyen a las de libro
(ni, ε_s, ε_ox y kT/q), porque los enunciados de otros textos usan otras
(ni = 1e10 cm⁻³, kT/q = 0,025 V, regla de 60 mV/década…). Entradas en SI
(concentraciones en m⁻³, longitudes en m, carga por área en C/m²).

Alcance (declarado): Si no degenerado, vaciamiento total (sin cola de
portadores), sustrato tipo p para el MOS, sin cargas en el óxido. Fuera:
inversión fuerte con carga de inversión autoconsistente, tipo n, 2D.
Segundo camino de cada calculadora: ver su docstring.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import (
    EPS0, NI_SI_300, Q_C, VT_300, _num, _q,
)
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)

_TOL = Decimal("1e-20")


def _cte(vt, ni, eps_s, eps_ox):
    VT = _q(vt, "V", "kT/q") if vt is not None else VT_300
    NI = _num(ni, "ni (m⁻³)") if ni is not None else NI_SI_300
    ES = _num(eps_s, "ε_s (F/m)") if eps_s is not None else Decimal("11.7") * EPS0
    EO = _num(eps_ox, "ε_ox (F/m)") if eps_ox is not None else Decimal("3.9") * EPS0
    if min(VT, NI, ES, EO) <= 0:
        raise EntradaInvalida("kT/q, ni, ε_s y ε_ox deben ser positivos")
    return VT, NI, ES, EO


def _ln(x: Decimal) -> Decimal:
    return x.ln()


# ---------------------------------------------------------------- unión PN
registra(Calculadora(
    "CI-CALC-pn-potenciales", "dispositivos", "Unión PN abrupta: potenciales, x_i y carga",
    (("Na", "1"), ("Nd", "1"), ("V_inv", "V")),
    ("phi_n", "phi_p", "phi_B", "x_no", "x_po", "phi_0", "n_0", "p_0", "x_i", "Q_p"),
    "φ medido desde el nivel intrínseco; φ_n = +VT ln(Nd/ni), φ_p = −VT ln(Na/ni)",
    "vaciamiento total; V_inv ≥ 0 es polarización inversa",
    "neutralidad de carga y continuidad de φ vistas desde el lado p", "DE"))


def calc_pn_potenciales(na: str, nd: str, v_inv: str = "0 V", vt: str | None = None,
                        ni: str | None = None, eps_s: str | None = None,
                        phi_decada: str | None = None):
    """φ en la unión metalúrgica (x=0), n(0), p(0), x_i (cruce con el nivel intrínseco
    en el lado n), x_no, x_po y carga del lado p, con inversa ``v_inv``.

    ``phi_decada`` (V/década, p. ej. «0.06 V» de la regla de 60 mV) fija φ_n y φ_p con
    log10 en lugar de VT·ln; ``vt`` sigue gobernando n(0) = ni·e^{φ/VT}.

    Segundo camino: Q·Na·x_po = Q·Nd·x_no y φ_p + q·Na·x_po²/(2ε) = φ(0)
    (continuidad de φ calculada desde el lado p, que el cálculo directo no usa).
    """
    calc = CALC["CI-CALC-pn-potenciales"]
    Na, Nd = _num(na, "Na (m⁻³)"), _num(nd, "Nd (m⁻³)")
    Vr = _q(v_inv, "V", "V_inv")
    VT, NI, ES, _ = _cte(vt, ni, eps_s, None)
    if min(Na, Nd) <= 0 or Vr < 0:
        raise EntradaInvalida("Na, Nd > 0 y V_inv ≥ 0")
    tr = Traza()
    with con_precision():
        if phi_decada is not None:
            k = _q(phi_decada, "V", "V/década") / Decimal(10).ln()
        else:
            k = VT
        phn = k * _ln(Nd / NI)
        php = -k * _ln(Na / NI)
        phb = phn - php + Vr
        xno = (2 * ES * phb * Na / (Q_C * (Na + Nd) * Nd)).sqrt()
        xpo = xno * Nd / Na
        phi0 = phn - phb * Na / (Na + Nd)
        n0 = NI * (phi0 / VT).exp()
        p0 = NI * NI / n0
        xi = xno - (2 * ES * phn / (Q_C * Nd)).sqrt() if phn > 0 else None
        qp = -(2 * ES * Q_C * phb * Na * Nd / (Na + Nd)).sqrt()
    tr.anade("pn", "x_no, φ(0), n(0), x_i, Q_p", despues=f"φ(0) = {phi0} V, x_i = {xi} m",
             motivo="el salto φ_B se reparte en razón inversa a los dopados")
    with con_precision():
        ok = abs(Q_C * Na * xpo - Q_C * Nd * xno) <= abs(Q_C * Nd * xno) * _TOL
        # continuidad de φ(0) desde el lado p: el lado n queda en φ_n y el p baja a φ_p − V_inv, así que
        # φ(0) visto desde el p es φ_p − V_inv + qN_a·x_po²/(2ε) y tiene que dar el MISMO φ(0).
        # (Hasta el 2026-12-10 se comparaba con φ(0) − V_inv: el sello salía DIFIERE con cualquier V_inv > 0.)
        phi0_p = php - Vr + Q_C * Na * xpo * xpo / (2 * ES)
        ok = ok and abs(phi0_p - phi0) <= max(abs(phi0), Decimal(1)) * _TOL
    return _res(calc, "Poisson en vaciamiento",
                {"phi_n": phn, "phi_p": php, "phi_B": phb, "x_no": xno, "x_po": xpo,
                 "phi_0": phi0, "n_0": n0, "p_0": p0, "x_i": xi, "Q_p": qp},
                f"Na={na}, Nd={nd}, V_inv={v_inv}", tr, ok,
                "neutralidad y continuidad de φ en x=0 cuadran" if ok else "DIFIERE", "V/m/C·m⁻²")


# ---------------------------------------------------------- estructura MOS
registra(Calculadora(
    "CI-CALC-mos-estructura", "dispositivos", "Condensador MOS (sustrato p): umbral y mínimos",
    (("Na", "1"), ("tox", "m"), ("phi_g", "V")),
    ("phi_F", "Cox", "gamma", "xd_max", "Qd_max", "Cmin", "Es_umbral", "VFB", "Vt", "Vgb"),
    "sustrato p: φ_p = −VT ln(Na/ni); VFB = φ_sustrato − φ_puerta; umbral en φ_s = 2|φ_p|",
    "vaciamiento total hasta φ_s = 2φ_F; sin cargas en el óxido",
    "Vt hallado por bisección de V = VFB + φ_s + √(2εqNaφ_s)/Cox hasta φ_s = 2φ_F", "DE"))


def calc_mos_estructura(na: str, tox: str, phi_g: str | None = None, qn: str | None = None,
                        vt: str | None = None, ni: str | None = None,
                        eps_s: str | None = None, eps_ox: str | None = None, *,
                        phi_p: str | None = None, qox: str | None = None):
    """φ_F, C_ox, γ, x_d,máx, C_mín y campo en el semiconductor al umbral;
    con ``phi_g`` (potencial de la puerta respecto al nivel intrínseco) también VFB y V_T;
    con ``qn`` (|carga de inversión|, C/m²) también V_GB = V_T + |Qn|/C_ox.

    2026-12-10: ``phi_p`` es el potencial del sustrato cuando el enunciado lo da (p. ej. «−0,36 V» con la
    regla de 60 mV/década): manda sobre ``V_T·ln(N_a/n_i)`` y φ_F = −φ_p. ``qox`` es la carga fija del
    óxido por unidad de área (C/m² o «C/cm^2»), en lámina junto a la interfaz óxido-silicio:
    VFB = φ_p − φ_puerta − Q_ox/C_ox.

    Segundo camino: bisección en la tensión de puerta hasta φ_s = 2φ_F, que no usa
    la forma cerrada V_T = VFB + 2φ_F + γ√(2φ_F).
    """
    calc = CALC["CI-CALC-mos-estructura"]
    Na, tx = _num(na, "Na (m⁻³)"), _q(tox, "m", "t_ox")
    VT, NI, ES, EO = _cte(vt, ni, eps_s, eps_ox)
    if Na <= NI or tx <= 0:
        raise EntradaInvalida("Na > ni (sustrato p) y t_ox > 0")
    PP = _q(phi_p, "V", "φ_p") if phi_p is not None else None
    if PP is not None and PP >= 0:
        raise EntradaInvalida("φ_p de un sustrato p es negativo")
    QOX = _num(qox, "Q_ox (C/m²)") if qox is not None else Decimal(0)
    if qox is not None and phi_g is None:
        raise EntradaInvalida("Q_ox solo cambia VFB y V_T: hace falta phi_g")
    tr = Traza()
    with con_precision():
        phif = -PP if PP is not None else VT * _ln(Na / NI)
        cox = EO / tx
        gamma = (2 * ES * Q_C * Na).sqrt() / cox
        xdm = (2 * ES * 2 * phif / (Q_C * Na)).sqrt()
        qdm = Q_C * Na * xdm
        cmin = 1 / (1 / cox + xdm / ES)
        esu = qdm / ES
        out = {"phi_F": phif, "Cox": cox, "gamma": gamma, "xd_max": xdm, "Qd_max": qdm,
               "Cmin": cmin, "Es_umbral": esu}
        ok = True
        if phi_g is not None:
            pg = _q(phi_g, "V", "phi_g")
            vfb = -phif - pg - QOX / cox
            if qox is not None:
                tr.anade("Qox", "ΔVFB = −Q_ox/C_ox", despues=f"ΔVFB = {-QOX / cox} V",
                         motivo="la carga positiva del óxido atrae electrones: hace falta menos tensión para la banda plana")
            vth = vfb + 2 * phif + gamma * (2 * phif).sqrt()
            out.update({"VFB": vfb, "Vt": vth})
            lo, hi = vfb, vfb + Decimal(100)
            for _ in range(300):
                m = (lo + hi) / 2
                # φ_s en vaciamiento para V = m: φ_s + γ√φ_s = m − VFB  (raíz positiva)
                phis = ((-gamma + (gamma * gamma + 4 * (m - vfb)).sqrt()) / 2) ** 2
                if phis < 2 * phif:
                    lo = m
                else:
                    hi = m
            ok = abs((lo + hi) / 2 - vth) <= max(abs(vth), Decimal(1)) * Decimal("1e-15")
            if qn is not None:
                out["Vgb"] = vth + _num(qn, "|Qn| (C/m²)") / cox
    tr.anade("mos", "φ_F, Cox, γ, V_T", despues=f"φ_F = {phif} V, V_T = {out.get('Vt')}",
             motivo="el umbral es φ_s = 2φ_F con la carga de vaciamiento γ√(2φ_F)·Cox")
    return _res(calc, "V_T = VFB + 2φ_F + γ√(2φ_F)", out,
                f"Na={na}, tox={tox}", tr, ok,
                "V_T por bisección sobre φ_s coincide" if ok else "DIFIERE", "V/F/m")


registra(Calculadora(
    "CI-CALC-mos-punto", "dispositivos", "MOS en vaciamiento: x_d, φ_s, C, campos y p(0)",
    (("Na", "1"), ("tox", "m"), ("Qs", "1")),
    ("xd", "phi_s", "C", "Cj", "Eox", "Es", "p_0", "Q_max", "region"),
    "vaciamiento: |Q_s| = q·Na·x_d; punto dado por |Q_s| (C/m²) o por la capacidad total C (F/m²)",
    "φ_s < 2φ_F (por debajo del umbral); sustrato p",
    "φ_s por el triángulo de campo E_s·x_d/2", "DE"))


def calc_mos_punto(na: str, tox: str, qs: str | None = None, c: str | None = None,
                   phi_s: str | None = None, vt: str | None = None, ni: str | None = None,
                   eps_s: str | None = None, eps_ox: str | None = None):
    """Punto de vaciamiento por |Q_s|, por la capacidad total C (F/m²) o por φ_s (V).

    ``phi_s`` admite también ``"banda plana"`` (φ_s = 0) y ``"umbral"`` (φ_s = 2φ_F).

    Segundo camino: φ_s = E_s·x_d/2 (área del triángulo de campo), distinto de
    q·Na·x_d²/(2ε); y C = 1/(1/Cox + x_d/ε_s) reconstruida desde x_d.
    """
    calc = CALC["CI-CALC-mos-punto"]
    if sum(x is not None for x in (qs, c, phi_s)) != 1:
        raise EntradaInvalida("dar exactamente uno de |Qs|, C o φ_s")
    Na, tx = _num(na, "Na (m⁻³)"), _q(tox, "m", "t_ox")
    VT, NI, ES, EO = _cte(vt, ni, eps_s, eps_ox)
    if Na <= NI or tx <= 0:
        raise EntradaInvalida("Na > ni (sustrato p) y t_ox > 0")
    estado = str(phi_s).strip().lower().replace("_", " ") if phi_s is not None else ""
    if estado in ("banda plana", "umbral"):
        # los dos extremos del vaciamiento, como los nombra un enunciado: φ_s = 0 y φ_s = 2φ_F
        tr = Traza()
        with con_precision():
            phif = VT * _ln(Na / NI)
            phis = Decimal(0) if estado == "banda plana" else 2 * phif
            p0 = Na * (-phis / VT).exp()
            # segundo camino: en el umbral n(0) = Na, así que p(0) = ni²/Na (acción de masas)
            p0_alt = Na if estado == "banda plana" else NI * NI / Na
            ok = abs(p0 - p0_alt) <= p0_alt * Decimal("1e-20")
            xd = (2 * ES * phis / (Q_C * Na)).sqrt() if phis > 0 else Decimal(0)
        tr.anade("mos-punto", f"{estado}: φ_s = {'0' if phis == 0 else '2φ_F'}",
                 despues=f"φ_s = {phis} V, p(0) = {p0} m⁻³",
                 motivo="en banda plana no hay carga en el semiconductor; el umbral es φ_s = 2φ_F")
        return _res(calc, "p(0) = Na·e^(−φ_s/V_T)",
                    {"phi_s": phis, "p_0": p0, "n_0": NI * NI / p0, "xd": xd, "region": estado},
                    f"Na={na}, tox={tox}, {estado}", tr, ok,
                    "p(0) por acción de masas cuadra" if ok else "DIFIERE", "V/m⁻³")
    tr = Traza()
    with con_precision():
        cox = EO / tx
        phif = VT * _ln(Na / NI)
        if qs is not None:
            Qs = _num(qs, "|Qs| (C/m²)")
            if Qs <= 0:
                raise EntradaInvalida("|Qs| > 0")
            xd = Qs / (Q_C * Na)
            cc = 1 / (1 / cox + xd / ES)
        elif phi_s is not None:
            ps = _q(phi_s, "V", "φ_s")
            if ps <= 0:
                raise EntradaInvalida("φ_s > 0")
            xd = (2 * ES * ps / (Q_C * Na)).sqrt()
            Qs = Q_C * Na * xd
            cc = 1 / (1 / cox + xd / ES)
        else:
            cc = _num(c, "C (F/m²)")
            if not 0 < cc < cox:
                raise EntradaInvalida("0 < C < Cox en vaciamiento")
            xd = ES * (1 / cc - 1 / cox)
            Qs = Q_C * Na * xd
        phis = Q_C * Na * xd * xd / (2 * ES)
        qmax = (2 * ES * Q_C * Na * 2 * phif).sqrt()
        if phis >= 2 * phif:
            raise EntradaInvalida("φ_s ≥ 2φ_F: fuera del vaciamiento (≥ umbral)")
        out = {"xd": xd, "phi_s": phis, "C": cc, "Cj": ES / xd, "Eox": Qs / EO, "Es": Qs / ES,
               "p_0": Na * (-phis / VT).exp(), "Q_max": qmax, "region": "vaciamiento"}
        ok = abs((Qs / ES) * xd / 2 - phis) <= phis * _TOL
        ok = ok and abs(1 / (1 / cox + xd / ES) - cc) <= cc * _TOL
    tr.anade("mos-punto", "x_d = |Q_s|/(q Na); φ_s", despues=f"x_d = {xd} m, φ_s = {phis} V",
             motivo="en vaciamiento la carga es solo la de aceptores descubiertos")
    return _res(calc, "x_d = |Q_s|/(q·Na)", out, f"Na={na}, tox={tox}", tr, ok,
                "φ_s por el triángulo de campo y C por serie cuadran" if ok else "DIFIERE",
                "m/V/F·m⁻²/V·m⁻¹")


registra(Calculadora(
    "CI-CALC-vfb", "dispositivos", "Tensión de banda plana puerta-sustrato",
    (("Ng", "1"), ("Nb", "1")),
    ("phi_g", "phi_b", "VFB"),
    "φ = +VT ln(N/ni) (n) o −VT ln(N/ni) (p) desde el nivel intrínseco; VFB = φ_sustrato − φ_puerta",
    "puerta de semiconductor degenerado, sin cargas en el óxido", "VFB = −(φ_g − φ_b) reconstruida", "DE"))


def calc_vfb(ng: str, tipo_g: str, nb: str, tipo_b: str, vt: str | None = None,
             ni: str | None = None, phi_decada: str | None = None,
             qox: str | None = None, tox: str | None = None, eps_ox: str | None = None):
    """VFB de una puerta de semiconductor (tipo «n» o «p») sobre un sustrato (tipo «n» o «p»).

    ``phi_decada`` (V/década) fija φ con log10 (regla de 60 mV). ``qox`` (C/m², carga fija
    en el óxido, positiva) con ``tox`` añade −Qox/Cox a VFB."""
    calc = CALC["CI-CALC-vfb"]
    if tipo_g not in ("n", "p") or tipo_b not in ("n", "p"):
        raise EntradaInvalida("tipo «n» o «p»")
    Ng, Nb = _num(ng, "Ng (m⁻³)"), _num(nb, "Nb (m⁻³)")
    VT, NI, _, _ = _cte(vt, ni, None, None)
    if min(Ng, Nb) <= NI:
        raise EntradaInvalida("N > ni en puerta y sustrato")
    tr = Traza()
    with con_precision():
        k = _q(phi_decada, "V", "V/década") / Decimal(10).ln() if phi_decada is not None else VT
        pg = k * _ln(Ng / NI) * (1 if tipo_g == "n" else -1)
        pb = k * _ln(Nb / NI) * (1 if tipo_b == "n" else -1)
        vfb = pb - pg
        ok = abs(-(pg - pb) - vfb) <= max(abs(vfb), Decimal(1)) * _TOL
        dq = Decimal(0)
        if qox is not None:
            if tox is None:
                raise EntradaInvalida("qox requiere tox")
            _, _, _, EO = _cte(vt, ni, None, eps_ox)
            Tox = _q(tox, "m", "tox")
            if Tox <= 0:
                raise EntradaInvalida("tox > 0")
            dq = -_num(qox, "Qox (C/m²)") * Tox / EO
            vfb = vfb + dq
    tr.anade("vfb", "VFB = φ_b − φ_g", despues=f"VFB = {vfb} V", motivo="diferencia de niveles de Fermi")
    return _res(calc, "VFB = φ_sustrato − φ_puerta", {"phi_g": pg, "phi_b": pb, "VFB": vfb, "dVFB_Qox": dq},
                f"Ng={ng} ({tipo_g}), Nb={nb} ({tipo_b})", tr, ok, "reconstrucción coincide" if ok else "DIFIERE", "V")


# -------------------------------------------------- campo lineal a tramos
registra(Calculadora(
    "CI-CALC-campo-lineal", "dispositivos", "Campo eléctrico lineal a tramos: φ, x_d, C_j y dopado",
    (("puntos", "x:E"),),
    ("phi_B", "xd", "Cj", "dopado_tramos"),
    "puntos «x:E;x:E;…» con x creciente (m, V/m); E lineal entre puntos; E>0 hacia +x",
    "E(x_último)=0 en el borde de la zona de vaciamiento", "E reconstruida integrando ρ", "DE"))


def calc_campo_lineal(puntos: str, eps_s: str | None = None):
    """φ_B = ∫E dx (trapecios exactos), x_d = x_último − x_primero, C_j = ε/x_d y
    N = ε·(dE/dx)/q por tramo (signo: >0 donantes ionizados, <0 aceptores).

    Segundo camino: E reconstruida integrando ρ = ε dE/dx desde E(x_0).
    """
    calc = CALC["CI-CALC-campo-lineal"]
    _, _, ES, _ = _cte(None, None, eps_s, None)
    try:
        pts = [tuple(Decimal(t.strip().replace(" ", "")) for t in p.split(":")) for p in puntos.split(";") if p.strip()]
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida("puntos «x:E;x:E» numéricos en SI") from exc
    if len(pts) < 2 or any(b[0] <= a[0] for a, b in zip(pts, pts[1:])):
        raise EntradaInvalida("al menos 2 puntos con x estrictamente creciente")
    tr = Traza()
    with con_precision():
        phib = sum((a[1] + b[1]) / 2 * (b[0] - a[0]) for a, b in zip(pts, pts[1:]))
        xd = pts[-1][0] - pts[0][0]
        dop = [ES * ((b[1] - a[1]) / (b[0] - a[0])) / Q_C for a, b in zip(pts, pts[1:])]
        e = pts[0][1]
        ok = True
        for (a, b), n in zip(zip(pts, pts[1:]), dop):
            e = e + Q_C * n / ES * (b[0] - a[0])
            ok = ok and abs(e - b[1]) <= max(abs(b[1]), Decimal(1)) * _TOL
        out = {"phi_B": phib, "xd": xd, "Cj": ES / xd, "dopado_tramos": dop}
    tr.anade("campo-lineal", "φ_B = ∫E dx", despues=f"φ_B = {phib} V, x_d = {xd} m",
             motivo="el área bajo E es el salto de potencial")
    return _res(calc, "φ_B = ∫E dx", out, f"{len(pts)} puntos", tr, ok,
                "E reconstruida desde ρ coincide" if ok else "DIFIERE", "V/m/F·m⁻²/m⁻³")


# ------------------------------------------------------------ MOSFET lineal
registra(Calculadora(
    "CI-CALC-mos-lineal", "dispositivos", "MOSFET en lineal: Q_n(0), I_D y velocidad en la fuente",
    (("Cox", "1"), ("W", "m"), ("L", "m"), ("mu", "1"), ("VGS", "V"), ("VDS", "V"), ("Vt", "V")),
    ("Qn0", "ID", "v0"),
    "carga gradual: Qn(y) = −Cox(VGS − V(y) − Vt); I_D = (W/L)·μ·Cox·(VGS − VDS/2 − Vt)·VDS",
    "VGS > Vt y VDS ≤ VGS − Vt (lineal)", "I_D = W·μ·∫Qn dV por Simpson", "DE"))


def calc_mos_lineal(cox: str | None, w: str, l: str, mu: str, vgs: str, vds: str, vt: str, *,
                    tox: str | None = None, eps_ox: str | None = None):
    """Entradas SI: Cox en F/m², μ en m²/V·s. Segundo camino: ID = (W/L)μ∫₀^{VDS} Cox(VGS−V−Vt)dV
    por Simpson con 200 subintervalos (exacto en polinomio de grado 1).

    Con ``cox=None`` el motor calcula ``Cox = ε_ox/t_ox`` de ``tox`` (m) y ``eps_ox`` (F/m)."""
    calc = CALC["CI-CALC-mos-lineal"]
    if cox is None:
        if tox is None or eps_ox is None:
            raise EntradaInvalida("falta Cox (o t_ox y ε_ox)")
        with con_precision():
            Cox = _num(eps_ox, "ε_ox (F/m)") / _q(tox, "m", "t_ox")
    else:
        Cox = _num(cox, "Cox (F/m²)")
    W, L = _q(w, "m", "W"), _q(l, "m", "L")
    Mu = _num(mu, "μ (m²/V·s)")
    Vgs, Vds, Vth = _q(vgs, "V", "VGS"), _q(vds, "V", "VDS"), _q(vt, "V", "Vt")
    if min(Cox, W, L, Mu) <= 0 or Vds <= 0:
        raise EntradaInvalida("Cox, W, L, μ y VDS positivos")
    if Vgs <= Vth or Vds > Vgs - Vth:
        raise EntradaInvalida("lineal exige VGS > Vt y VDS ≤ VGS − Vt")
    tr = Traza()
    with con_precision():
        qn0 = Cox * (Vgs - Vth)
        idd = (W / L) * Mu * Cox * (Vgs - Vds / 2 - Vth) * Vds
        v0 = idd / (W * qn0)
        n = 200
        h = Vds / n
        f = lambda v: Cox * (Vgs - v - Vth)  # noqa: E731
        s = f(Decimal(0)) + f(Vds) + sum((4 if i % 2 else 2) * f(h * i) for i in range(1, n))
        alt = (W / L) * Mu * s * h / 3
        ok = abs(alt - idd) <= idd * Decimal("1e-20")
    tr.anade("mos-lineal", "ID, Qn(0), v(0)", despues=f"ID = {idd} A", motivo="carga gradual")
    return _res(calc, "ID = (W/L) μ Cox (VGS − VDS/2 − Vt) VDS", {"Qn0": qn0, "ID": idd, "v0": v0},
                f"VGS={vgs}, VDS={vds}, Vt={vt}", tr, ok,
                "ID por Simpson sobre Qn(V) coincide" if ok else "DIFIERE", "C/m²/A/m·s⁻¹")


registra(Calculadora(
    "CI-CALC-mos-canal", "dispositivos", "MOSFET de canal largo: Q_n(0), Q_n(L), I_D, v(0) y V_T desde I_D",
    (("Cox", "1"), ("W", "m"), ("L", "m"), ("mu", "1"), ("VGS", "V"), ("VDS", "V"), ("Vt", "V")),
    ("region", "Qn0", "QnL", "ID", "v0", "v_media", "Vt", "qN0", "qNL", "qN0_cm2", "qNL_cm2"),
    "carga gradual sin λ: lineal Qn(y)=−Cox(VGS−V(y)−Vt); saturación ID=(W/2L)μCox(VGS−Vt)², Qn(L)=0",
    "VGS > Vt; con ``id_`` en lugar de ``vt`` se obtiene V_T asumiendo saturación",
    "ID por Simpson sobre Qn(V) hasta min(VDS, VGS−Vt)", "DE"))


def calc_mos_canal(cox: str | None, w: str, l: str, mu: str | None, vgs: str | None, vds: str,
                   vt: str | None = None, id_: str | None = None, *, tox: str | None = None,
                   eps_ox: str | None = None, vds_sat: str | None = None):
    """Región (lineal o saturación) y cargas/velocidad en los extremos del canal.

    Con ``id_`` (A) y sin ``vt``: V_T = VGS − √(2·L·I_D/(W·μ·Cox)) (se exige saturación).
    Segundo camino: ID = (W/L)·μ·∫₀^{V_eff} Cox(VGS−V−Vt) dV por Simpson (V_eff = min(VDS, VGS−Vt)).

    Desde 2026-12-10: ``mu=None`` da solo la región y las cargas (que no dependen de μ;
    sin ``ID`` ni velocidades); ``vds_sat`` en lugar de ``vgs`` fija la puerta por
    ``VGS = Vt + VDS,sat`` (la curva de la que se da el codo); ``qN0``/``qNL`` son las
    cargas con su signo, ``Q_n(y) = −Cox·(VGS − V(y) − Vt)``.
    """
    calc = CALC["CI-CALC-mos-canal"]
    if (vt is None) == (id_ is None):
        raise EntradaInvalida("dar exactamente uno de Vt o ID")
    if cox is None:                       # Cox = ε_ox/t_ox (ε_ox en F/m; por defecto 3,9·ε0)
        if tox is None:
            raise EntradaInvalida("falta Cox (o t_ox)")
        _, _, _, EO = _cte(None, None, None, eps_ox)
        with con_precision():
            Cox = EO / _q(tox, "m", "t_ox")
    else:
        Cox = _num(cox, "Cox (F/m²)")
    W, L = _q(w, "m", "W"), _q(l, "m", "L")
    Mu = _num(mu, "μ (m²/V·s)") if mu is not None else None
    if (vgs is None) == (vds_sat is None):
        raise EntradaInvalida("dar exactamente uno de VGS o VDS,sat")
    if vds_sat is not None and vt is None:
        raise EntradaInvalida("con VDS,sat hace falta Vt (VGS = Vt + VDS,sat)")
    if mu is None and vt is None:
        raise EntradaInvalida("sin μ no se puede obtener Vt desde ID: da Vt")
    Vds = _q(vds, "V", "VDS")
    Vgs = (_q(vgs, "V", "VGS") if vgs is not None
           else _q(vt, "V", "Vt") + _q(vds_sat, "V", "VDS,sat"))
    if min(Cox, W, L) <= 0 or (Mu is not None and Mu <= 0) or Vds <= 0:
        raise EntradaInvalida("Cox, W, L, μ y VDS positivos")
    tr = Traza()
    with con_precision():
        if vt is None:
            ID0 = _q(id_, "A", "ID")
            if ID0 <= 0:
                raise EntradaInvalida("ID > 0")
            Vth = Vgs - (2 * L * ID0 / (W * Mu * Cox)).sqrt()
            if Vds < Vgs - Vth:
                raise EntradaInvalida("con ese ID el transistor no está en saturación")
        else:
            Vth = _q(vt, "V", "Vt")
        if Vgs <= Vth:
            raise EntradaInvalida("VGS > Vt")
        vov = Vgs - Vth
        sat = Vds >= vov
        veff = vov if sat else Vds
        qn0 = Cox * vov
        qnl = Decimal(0) if sat else Cox * (vov - Vds)
        if Mu is None:
            # sin μ: solo cargas; segundo camino, la carga media de la integral de Q_n(V)
            # por Simpson frente a la fórmula cerrada (Qn0 + QnL)/2 (Q_n es lineal en V)
            n = 200
            h = veff / n
            f = lambda v: Cox * (vov - v)  # noqa: E731
            sm = f(Decimal(0)) + f(veff) + sum((4 if i % 2 else 2) * f(h * i) for i in range(1, n))
            media = sm * h / 3 / veff
            cerrada = Cox * (vov - veff / 2)
            ok = abs(media - cerrada) <= cerrada * Decimal("1e-20")
            out = {"region": "saturación" if sat else "lineal", "Qn0": qn0, "QnL": qnl,
                   "qN0": -qn0, "qNL": -qnl, "qN0_cm2": -qn0 / 10**4, "qNL_cm2": -qnl / 10**4,
                   "Vt": Vth, "VGS": Vgs, "Cox": Cox}
    if Mu is None:
        tr.anade("mos-canal", "Qn(0), Qn(L)", despues=f"{out['region']}: Qn(0) = {qn0} C/m²",
                 motivo="carga gradual; sin μ no hay ID")
        return _res(calc, "Q_n(y) = −Cox(VGS − V(y) − Vt)", out, f"VGS={Vgs}, VDS={vds}", tr, ok,
                    "carga media por Simpson coincide" if ok else "DIFIERE", "C/m²/V")
    with con_precision():
        idd = (W / (2 * L)) * Mu * Cox * vov * vov if sat else (W / L) * Mu * Cox * (vov - Vds / 2) * Vds
        v0 = idd / (W * qn0)
        n = 200
        h = veff / n
        f = lambda v: Cox * (vov - v)  # noqa: E731
        sm = f(Decimal(0)) + f(veff) + sum((4 if i % 2 else 2) * f(h * i) for i in range(1, n))
        alt = (W / L) * Mu * sm * h / 3
        ok = abs(alt - idd) <= idd * Decimal("1e-20")
        vl = idd / (W * qnl) if qnl > 0 else None
        out = {"region": "saturación" if sat else "lineal", "Qn0": qn0, "QnL": qnl, "ID": idd, "v0": v0, "vL": vl,
               "v_media": Mu * Vds / L, "Vt": Vth, "qN0": -qn0, "qNL": -qnl,
               "qN0_cm2": -qn0 / 10**4, "qNL_cm2": -qnl / 10**4, "VGS": Vgs, "Cox": Cox}
    tr.anade("mos-canal", "ID, Qn(0), Qn(L), v(0)", despues=f"{out['region']}: ID = {idd} A", motivo="carga gradual")
    return _res(calc, "ID por carga gradual", out, f"VGS={vgs}, VDS={vds}", tr, ok,
                "ID por Simpson sobre Qn(V) coincide" if ok else "DIFIERE", "C/m²/A/m·s⁻¹/V")


# ------------------------------------------------- barra y transporte
registra(Calculadora(
    "CI-CALC-barra", "dispositivos", "Barra óhmica: R, ρ y movilidad",
    (("V", "V"), ("I", "A"), ("W", "m"), ("t", "m"), ("L", "m")),
    ("R", "rho", "mu"),
    "R = V/I (tramo lineal); ρ = R·W·t/L; μ = 1/(q·N·ρ) si se da N",
    "ley de Ohm (barra lineal)", "σ = I·L/(V·W·t)", "DE"))


def calc_barra(v: str, i: str, w: str, t: str, l: str, n: str | None = None):
    calc = CALC["CI-CALC-barra"]
    V, I = _q(v, "V", "V"), _q(i, "A", "I")
    W, T, L = _q(w, "m", "W"), _q(t, "m", "t"), _q(l, "m", "L")
    if min(V, I, W, T, L) <= 0:
        raise EntradaInvalida("V, I, W, t y L positivos")
    tr = Traza()
    with con_precision():
        r = V / I
        rho = r * W * T / L
        out = {"R": r, "rho": rho}
        if n is not None:
            out["mu"] = 1 / (Q_C * _num(n, "N (m⁻³)") * rho)
        sigma = I * L / (V * W * T)
        ok = abs(1 / sigma - rho) <= rho * _TOL
    tr.anade("barra", "R = V/I; ρ = R·W·t/L", despues=f"R = {r} Ω, ρ = {rho} Ω·m", motivo="Ohm")
    return _res(calc, "ρ = V·W·t/(I·L)", out, f"V={v}, I={i}", tr, ok,
                "σ = I·L/(V·W·t) invierte a ρ" if ok else "DIFIERE", "Ω/Ω·m/m²·V⁻¹s⁻¹")


registra(Calculadora(
    "CI-CALC-transporte", "dispositivos", "Deriva y difusión de huecos: D, J_dif, E de equilibrio, E=v/μ",
    (("mu", "1"), ("p", "1"), ("dpdx", "1")),
    ("D", "J_dif", "E_eq", "E_v"),
    "D = VT·μ (Einstein); J_dif = −q·D·dp/dx (huecos); E_eq anula J_deriva + J_dif; E = v/μ",
    "huecos, equilibrio, un eje", "J_deriva(E_eq) + J_dif = 0", "DE"))


def calc_transporte(mu: str, p: str | None = None, dpdx: str | None = None, v: str | None = None,
                    vt: str | None = None, portador: str = "p"):
    """Huecos. ``mu`` en m²/V·s, ``p`` en m⁻³, ``dpdx`` en m⁻⁴, ``v`` en m/s.
    Salidas según lo dado: D siempre; J_dif con dpdx; E_eq con dpdx y p; E_v con v."""
    calc = CALC["CI-CALC-transporte"]
    Mu = _num(mu, "μ (m²/V·s)")
    VT, _, _, _ = _cte(vt, None, None, None)
    if Mu <= 0:
        raise EntradaInvalida("μ > 0")
    tr = Traza()
    out = {}
    ok = True
    with con_precision():
        D = VT * Mu
        out["D"] = D
        if dpdx is not None:
            g = _num(dpdx, "dp/dx (m⁻⁴)")
            if portador not in ("p", "n"):
                raise EntradaInvalida("portador: p o n")
            jd = -Q_C * D * g if portador == "p" else Q_C * D * g     # J_n,dif = +q D dn/dx
            out["J_dif"] = jd
            if p is not None:
                P = _num(p, "p (m⁻³)")
                if P <= 0:
                    raise EntradaInvalida("p > 0")
                e = -jd / (Q_C * Mu * P)
                out["E_eq"] = e
                ok = abs(Q_C * Mu * P * e + jd) <= max(abs(jd), Decimal(1)) * _TOL
                if portador == "n":
                    raise EntradaInvalida("E_eq solo para huecos (p)")
        if v is not None:
            out["E_v"] = _num(v, "v (m/s)") / Mu
    tr.anade("transporte", "D = VT·μ; J_dif; E_eq", despues=", ".join(f"{k} = {v} {u}" for k, v, u in (("D", out["D"], "m²/s"), ("J_dif", out.get("J_dif"), "A/m²"), ("E_eq", out.get("E_eq"), "V/m"))
                               if v is not None), motivo="Einstein y equilibrio")
    return _res(calc, "J = q μ p E − q D dp/dx = 0", out, f"μ={mu}", tr, ok,
                "J_deriva + J_dif = 0 en E_eq" if ok else "DIFIERE", "m²/s/A·m⁻²/V·m⁻¹")


__all__ = ["calc_pn_potenciales", "calc_mos_estructura", "calc_mos_punto", "calc_campo_lineal",
           "calc_mos_lineal", "calc_mos_canal", "calc_vfb", "calc_barra", "calc_transporte"]


# -------------------------------------------------- Poisson con dopado lineal a tramos (2026-11-29)
registra(Calculadora(
    "CI-CALC-poisson-tramos", "dispositivos", "Poisson en la zona de vaciamiento con dopado lineal a tramos",
    (("dopado", "x:N"), ("xp", "m"), ("xn", "m")),
    ("E", "E_extremo", "x_extremo", "delta_phi", "E_borde_n"),
    "N = Nd − Na neto lineal entre puntos «x:N;…» (m, m⁻³); ρ = q·N dentro de [xp, xn], 0 fuera; E(xp) = 0",
    "aproximación de vaciamiento; neutralidad: E(xn) ≈ 0 (se devuelve para comprobarlo)",
    "integración numérica fina (2000 trapecios por tramo) frente a la exacta por tramos", "DE"))


def _n_en(pts, x: Decimal) -> Decimal:
    for a, b in zip(pts, pts[1:]):
        if a[0] <= x <= b[0]:
            return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    raise EntradaInvalida(f"x = {x} m fuera del perfil de dopado dado")


def calc_poisson_tramos(dopado: str, xp: str, xn: str, eps_s: str | None = None,
                        puntos: tuple = ()):
    """Campo y potencial en la zona de vaciamiento ``[xp, xn]`` de un dopado neto lineal a tramos.

    ``dopado``: «x:N;x:N;…» en SI (N = Nd − Na neto, m⁻³), x creciente; ``xp``/``xn``: bordes de la
    zona de vaciamiento (m, con unidad). Devuelve ``E`` en los puntos pedidos (V/m), el campo de
    mayor módulo y dónde, ``delta_phi = φ(xn) − φ(xp)`` y ``E_borde_n`` (≈ 0 si hay neutralidad).
    """
    calc = CALC["CI-CALC-poisson-tramos"]
    _, _, ES, _ = _cte(None, None, eps_s, None)
    try:
        pts = [tuple(Decimal(t.strip().replace(" ", "")) for t in p.split(":")) for p in dopado.split(";") if p.strip()]
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida("dopado «x:N;x:N» numérico en SI") from exc
    if len(pts) < 2 or any(len(p) != 2 for p in pts) or any(b[0] <= a[0] for a, b in zip(pts, pts[1:])):
        raise EntradaInvalida("al menos 2 puntos x:N con x estrictamente creciente")
    XP, XN = _q(xp, "m", "xp"), _q(xn, "m", "xn")
    if not XP < XN:
        raise EntradaInvalida("xp < xn")
    pedidos = [_q(p, "m", "x") for p in puntos]
    if any(not XP <= p <= XN for p in pedidos):
        raise EntradaInvalida("los puntos pedidos deben estar en la zona de vaciamiento")
    tr = Traza()
    with con_precision():
        nodos = sorted({XP, XN, *[p[0] for p in pts if XP < p[0] < XN], *pedidos})
        k = Q_C / ES
        E = {XP: Decimal(0)}
        phi = Decimal(0)
        for a, b in zip(nodos, nodos[1:]):
            na, nb = _n_en(pts, a), _n_en(pts, b)
            h = b - a
            E[b] = E[a] + k * (na + nb) / 2 * h                    # N lineal: trapecio exacto
            nm = (na + nb) / 2
            em = E[a] + k * (na + nm) / 2 * (h / 2)
            phi -= h / 6 * (E[a] + 4 * em + E[b])                   # E cuadrático: Simpson exacto
        x_ext = max(nodos, key=lambda x: abs(E[x]))
        # el extremo puede estar dentro de un tramo, donde N cambia de signo
        for a, b in zip(nodos, nodos[1:]):
            na, nb = _n_en(pts, a), _n_en(pts, b)
            if na * nb < 0:
                x0 = a + (b - a) * na / (na - nb)
                e0 = E[a] + k * (na + Decimal(0)) / 2 * (x0 - a)
                if abs(e0) > abs(E[x_ext]):
                    x_ext, E[x0] = x0, e0
        # segundo camino: trapecios finos
        m = 2000
        e2, phi2 = Decimal(0), Decimal(0)
        for a, b in zip(nodos, nodos[1:]):
            h = (b - a) / m
            for i in range(m):
                x0 = a + h * i
                e_ant = e2
                e2 = e2 + k * (_n_en(pts, x0) + _n_en(pts, x0 + h)) / 2 * h
                phi2 -= (e_ant + e2) / 2 * h
        escala = max(abs(phi), Decimal("1e-30"))
        ok = abs(phi2 - phi) <= escala * Decimal("1e-5") and abs(e2 - E[XN]) <= max(abs(E[x_ext]), Decimal(1)) * Decimal("1e-12")
    tr.anade("poisson", "dE/dx = qN/ε con E(xp) = 0; Δφ = −∫E dx",
             despues=f"E extremo = {E[x_ext]} V/m en x = {x_ext} m; Δφ = {phi} V",
             motivo="en la zona de vaciamiento la carga es la de las impurezas ionizadas")
    return _res(calc, "E(x) = (q/ε)∫N dx, Δφ = −∫E dx",
                {"E": [E[p] for p in pedidos], "E_extremo": E[x_ext], "x_extremo": x_ext,
                 "delta_phi": phi, "E_borde_n": E[XN]},
                f"{len(pts)} puntos, [{xp}, {xn}]", tr, ok,
                "trapecios finos coinciden" if ok else "DIFIERE", "V/m/V",
                hipotesis=("aproximación de vaciamiento",))


# -------------------------------------------------- BJT de base corta desde los dopados (2026-11-30)
registra(Calculadora(
    "CI-CALC-bjt-base-corta", "dispositivos",
    "BJT npn de regiones cortas: minoritarias en los bordes, δ_E, β_F ≈ 1/δ_E y dopado para un β",
    (("NDE", "cm-3"), ("NAB", "cm-3"), ("NDC", "cm-3"), ("WE", "µm"), ("WB", "µm"), ("De", "cm2/s"), ("Dh", "cm2/s"),
     ("vBE", "V"), ("vBC", "V"), ("beta_objetivo", "1")),
    ("p_oE", "n_oB", "p_oC", "p_E", "n_B0", "n_BW", "p_C", "delta_E", "beta_F", "NDE_para_beta", "NAB_para_beta"),
    "p_o = n_i²/N_D, n_o = n_i²/N_A; exceso en el borde = n_o·(e^{qV/kT} − 1) (o ×10^{V/60 mV}); "
    "δ_E = (D_h·N_AB·W_B)/(D_e·N_DE·W_E); β_F ≈ 1/δ_E (sin recombinación en la base)",
    "regiones cuasineutras cortas (W ≪ L: perfiles lineales, recombinación solo en los contactos óhmicos); "
    "inyección baja; W_E y W_B son las anchuras cuasineutras",
    "corrientes de difusión J_e = qD_e·n′(0⁺)/W_B y J_h = qD_h·p′(0⁻)/W_E en activa directa: β = J_e/J_h", "DE"))


def calc_bjt_base_corta(nde: str, nab: str, ndc: str, we: str, wb: str, de: str, dh: str, *,
                        vbe: str = "0 V", vbc: str = "0 V", ni: str | None = None, vt: str | None = None,
                        regla_60mv: bool = False, beta_objetivo: str | None = None):
    """Transistor npn de base y emisor cortos a partir de los dopados y las anchuras.

    Concentraciones en cm⁻³ o m⁻³, anchuras con unidad (µm…), difusividades en cm²/s o m²/s; ``ni`` con
    unidad (por defecto 1e10 cm⁻³) y ``vt`` (kT/q, por defecto 0,025 V). Con ``regla_60mv`` el factor de
    los bordes es 10^{V/0,06 V} (la regla de 60 mV/década de 6.012) en vez de e^{V/V_T}."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-bjt-base-corta"]
    NDE, NAB, NDC = (_leer(x, "concentracion", n) for x, n in ((nde, "NDE"), (nab, "NAB"), (ndc, "NDC")))
    WE, WB = _leer(we, "longitud", "WE"), _leer(wb, "longitud", "WB")
    De, Dh = _leer(de, "difusividad", "De"), _leer(dh, "difusividad", "Dh")
    NI = _leer(ni, "concentracion", "ni") if ni is not None else _leer("1e10 cm-3", "concentracion", "ni")
    VT = _q(vt, "V", "kT/q") if vt is not None else Decimal("0.025")
    Vbe, Vbc = _q(vbe, "V", "vBE"), _q(vbc, "V", "vBC")
    if min(NDE, NAB, NDC, WE, WB, De, Dh, NI, VT) <= 0:
        raise EntradaInvalida("dopados, anchuras, difusividades, n_i y kT/q > 0")
    tr = Traza()
    with con_precision():
        def factor(v: Decimal) -> Decimal:
            return Decimal(10) ** (v / Decimal("0.06")) if regla_60mv else (v / VT).exp()
        pE, nB, pC = NI * NI / NDE, NI * NI / NAB, NI * NI / NDC
        fe, fc = factor(Vbe), factor(Vbc)
        exE, exB0, exBW, exC = pE * (fe - 1), nB * (fe - 1), nB * (fc - 1), pC * (fc - 1)
        delta = (Dh * NAB * WB) / (De * NDE * WE)
        beta = 1 / delta
        out = {"p_oE": pE, "n_oB": nB, "p_oC": pC, "p_E": exE, "n_B0": exB0, "n_BW": exBW, "p_C": exC,
               "delta_E": delta, "beta_F": beta, "NDE_para_beta": None, "NAB_para_beta": None}
        tr.anade("equilibrio", "p_o = n_i²/N_D, n_o = n_i²/N_A", despues=f"p_oE = {pE}, n_oB = {nB}, p_oC = {pC} m⁻³",
                 motivo="acción de masas en cada región cuasineutra")
        tr.anade("bordes", "n′ = n_o·(" + ("10^{V/60 mV}" if regla_60mv else "e^{V/V_T}") + " − 1)",
                 despues=f"p′(0⁻) = {exE}, n′(0⁺) = {exB0}, n′(W_B) = {exBW}, p′(C) = {exC} m⁻³",
                 motivo="ley de la unión en el borde de cada zona de carga espacial")
        tr.anade("beta", "β_F ≈ 1/δ_E = (D_e·N_DE·W_E)/(D_h·N_AB·W_B)", despues=f"δ_E = {delta}, β_F = {beta}",
                 motivo="la base corta no recombina: β lo fija la eficiencia de inyección del emisor")
        if beta_objetivo is not None:
            B = _num(beta_objetivo, "β objetivo")
            if B <= 0:
                raise EntradaInvalida("β objetivo > 0")
            out["NDE_para_beta"] = NDE * B / beta
            out["NAB_para_beta"] = NAB * beta / B
            tr.anade("rediseño", "β ∝ N_DE/N_AB", despues=f"N_DE = {out['NDE_para_beta']} o N_AB = {out['NAB_para_beta']} m⁻³",
                     motivo="subir el dopado del emisor (o bajar el de la base) sube β en la misma proporción")
        # segundo camino: corrientes de difusión en activa directa (v_BC = 0: n′(W_B) = 0) con el mismo v_BE
        f1 = factor(Vbe if Vbe > 0 else Decimal("0.6"))
        je = Q_C * De * nB * (f1 - 1) / WB
        jh = Q_C * Dh * pE * (f1 - 1) / WE
        ok = abs(je / jh - beta) <= beta * _TOL
    return _res(calc, "β_F ≈ 1/δ_E", out, f"NDE={nde}, NAB={nab}, WE={we}, WB={wb}", tr, ok,
                "J_e/J_h de las corrientes de difusión en activa directa da el mismo β" if ok else "DIFIERE", "",
                hipotesis=("regiones cortas", "inyección baja", "sin recombinación en la base"))


__all__ += ["calc_bjt_base_corta"]


# -------------------------------------------------- diodo con dopado a tramos polarizado (2026-11-30)
registra(Calculadora(
    "CI-CALC-diodo-tramos-polarizado", "dispositivos",
    "Diodo con dopado lineal a tramos y zona de vaciamiento dada: saltos de potencial y tensión aplicada",
    (("dopado", "x:N;…"), ("xp", "m"), ("xn", "m"), ("ni", "m-3"), ("eps_s", "F/m")),
    ("phi_b", "dphi_qn_p", "dphi_qn_n", "dphi_vaciamiento", "VAB"),
    "cuasineutro: φ = ±(kT/q)·ln(|N|/n_i) (o 60 mV/década) ⇒ el salto en una zona neutra de dopado variable es "
    "(kT/q)·ln(|N₂|/|N₁|); vaciamiento: Poisson (calc_poisson_tramos); φ_b entre los extremos; "
    "V_AB = φ_b − (Δφ_qn,p + Δφ_vac + Δφ_qn,n)",
    "aproximación de vaciamiento en [xp, xn]; regiones exteriores cuasineutras (ρ ≈ 0, n = N_d o p = N_a); "
    "contactos óhmicos en los extremos del perfil",
    "φ por Boltzmann con el n(x) = N(x) local en cada punto de la zona neutra (integral de E = −(kT/q)·N′/N)", "DE"))


def calc_diodo_tramos_polarizado(dopado: str, xp: str, xn: str, ni: str | None = None, eps_s: str | None = None,
                                 vt: str | None = None, regla_60mv: bool = False):
    """Saltos de potencial de un diodo de dopado lineal a tramos con la zona de vaciamiento en ``[xp, xn]`` y la
    tensión aplicada que la produce. Perfil en SI como en `calc_poisson_tramos` (N = N_d − N_a, m⁻³)."""
    calc = CALC["CI-CALC-diodo-tramos-polarizado"]
    VT, NI, _ES, _ = _cte(vt, ni, eps_s, None)
    if vt is None:
        VT = Decimal("0.025")
    pts = [tuple(Decimal(t.strip()) for t in p.split(":")) for p in dopado.split(";") if p.strip()]
    vac = calc_poisson_tramos(dopado, xp, xn, eps_s=eps_s)
    XP, XN = _q(xp, "m", "xp"), _q(xn, "m", "xn")
    x0, x1 = pts[0][0], pts[-1][0]
    n0, n1 = _n_en(pts, x0), _n_en(pts, x1)
    nxp, nxn = _n_en(pts, XP), _n_en(pts, XN)
    if n0 >= 0 or n1 <= 0 or nxp >= 0 or nxn <= 0:
        raise EntradaInvalida("el perfil debe ser p (N < 0) a la izquierda hasta xp y n (N > 0) desde xn a la derecha")
    tr = Traza()
    with con_precision():
        def salto(a: Decimal, b: Decimal) -> Decimal:       # (kT/q)·ln(|b|/|a|) o 0,06·log10
            r = abs(b) / abs(a)
            return Decimal("0.06") * r.log10() if regla_60mv else VT * r.ln()
        phi_b = salto(NI, n1) + salto(NI, n0)                # φ(n) − φ(p) = (kT/q)[ln(N_d/n_i) + ln(N_a/n_i)]
        # de izquierda a derecha: en p, φ = −(kT/q)ln(N_a/n_i) sube si N_a baja hacia xp;
        # en n, φ = +(kT/q)ln(N_d/n_i) sube si N_d crece desde xn hacia el contacto
        dqp = salto(nxp, n0)
        dqn = salto(nxn, n1)
        dvac = Decimal(vac.valor["delta_phi"])
        total = dqp + dvac + dqn
        vab = phi_b - total
        tr.anade("phi_b", "φ_b = (kT/q)·ln(N_d N_a/n_i²)", despues=f"φ_b = {phi_b} V", motivo="equilibrio entre los contactos")
        tr.anade("neutras", "Δφ = (kT/q)·ln(|N(borde)|/|N(contacto)|)", despues=f"p: {dqp} V; n: {dqn} V",
                 motivo="en una zona neutra con dopado variable el potencial sigue a ln N (Boltzmann)")
        tr.anade("VAB", "V_AB = φ_b − (Δφ_qn,p + Δφ_vac + Δφ_qn,n)", despues=f"Δφ_vac = {dvac} V, V_AB = {vab} V",
                 motivo="la tensión aplicada reparte φ_b − V_AB entre las tres zonas")
        # segundo camino: integral de E = −(kT/q)·N′/N en la zona neutra p. En cada tramo del
        # perfil N es lineal, así que ln|N| es una primitiva exacta de N′/N: la suma de los
        # saltos telescopa a ln|N(XP)| − ln|N(x0)| sea cual sea el muestreo. Recorrer 4 000
        # puntos intermedios solo añadía 8 000 logaritmos (los mismos que se cancelan); se
        # recorre cada tramo del perfil, que es la misma integral exacta.
        cortes = [x0, *[p[0] for p in pts if x0 < p[0] < XP], XP]
        acc = Decimal(0)
        for a, b in zip(cortes, cortes[1:]):
            acc += abs(_n_en(pts, b)).ln() - abs(_n_en(pts, a)).ln()
        # φ(xp) − φ(x0) = −(kT/q)·[ln|N(xp)| − ln|N(x0)|] en la zona p
        ref = -(acc / Decimal(10).ln() * Decimal("0.06") if regla_60mv else acc * VT)
        ok = abs(ref - dqp) <= max(abs(dqp), Decimal("1e-30")) * Decimal("1e-20") and vac.sello.veredicto == "verificado"
    return _res(calc, "V_AB = φ_b − Σ Δφ",
                {"phi_b": phi_b, "dphi_qn_p": dqp, "dphi_qn_n": dqn, "dphi_vaciamiento": dvac, "VAB": vab},
                f"{len(pts)} puntos, [{xp}, {xn}]", tr, ok,
                "Δφ de la zona neutra por la integral de d ln|N| y Poisson verificado", "V",
                hipotesis=("aproximación de vaciamiento", "zonas neutras con n = N_d, p = N_a"))


__all__ += ["calc_diodo_tramos_polarizado"]


# ------------------------------------- BJT: componentes de corriente con regiones de anchura finita (2026-12-10)
registra(Calculadora(
    "CI-CALC-bjt-componentes", "dispositivos",
    "BJT (npn o pnp) con regiones de anchura finita: γ, α_T, α, β, I_C0 y componentes de corriente",
    (("tipo", "1"), ("NE", "cm-3"), ("NB", "cm-3"), ("NC", "cm-3"), ("wE", "µm"), ("wB", "µm"), ("wC", "µm"),
     ("DE", "cm2/s"), ("DB", "cm2/s"), ("DC", "cm2/s"), ("LE", "µm"), ("LB", "µm"), ("LC", "µm"), ("V_EB", "V")),
    ("gamma", "alfa_T", "alfa", "beta", "I_C0", "I_C0_cm2", "I_CBO_EM", "I_CBO_EM_cm2",
     "J_iny_B", "J_iny_E", "J_col_B", "J_E", "J_B", "J_C"),
    "minoritarios de equilibrio n_i²/N; difusión en cada región con longitud L y anchura w: "
    "J = qD·n_o/L·coth(w/L) (inyección), qD·n_o/L/sinh(w/L) (transferencia por la base); "
    "γ = J_iny_B/(J_iny_B + J_iny_E), α_T = 1/cosh(w_B/L_B), α = γ·α_T, β = α/(1 − α); "
    "I_C0 = componente de minoritarios del colector con la unión C en inversa fuerte, "
    "I_CBO_EM = a22 − a12²/a11 de Ebers–Moll (emisor abierto). Corrientes por unidad de área, "
    "positivas ENTRANDO al terminal (convención de Millman: en un pnp I_C0 < 0)",
    "inyección baja; regiones cuasineutras uniformes con contacto óhmico ideal al final (exceso nulo); "
    "sin generación/recombinación en las zonas de carga espacial; activa directa con la unión C en inversa "
    "fuerte (exceso de la base en el borde del colector ≈ 0)",
    "perfil de minoritarios de la base por diferencias finitas (p″ = p/L², 4000 nodos, en float): "
    "α_T = J(w_B)/J(0) y γ con esa J(0)", "DE"))


def _cosh(x: Decimal) -> Decimal:
    e = x.exp()
    return (e + 1 / e) / 2


def _sinh(x: Decimal) -> Decimal:
    e = x.exp()
    return (e - 1 / e) / 2


def calc_bjt_componentes(tipo: str, ne: str, nb: str, nc: str, we: str, wb: str, wc: str,
                         de: str, db: str, dc: str, le: str, lb: str, lc: str, *,
                         ni: str | None = None, vt: str | None = None, v_eb: str | None = None):
    """Cadena de componentes de corriente del BJT (Shockley con anchuras finitas).

    ``tipo`` es "pnp" o "npn"; N, w, D y L son los de los MINORITARIOS de cada región (en un pnp, D_E y
    L_E son de electrones en el emisor, D_B y L_B de huecos en la base…). ``v_eb`` es la tensión que
    polariza en directa la unión de emisor (en módulo); sin ella solo se dan los factores e I_C0.
    No se aproxima nada por "región corta" o "larga": se usan coth, sinh y cosh exactos."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-bjt-componentes"]
    t = str(tipo).strip().lower()
    if t not in ("pnp", "npn"):
        raise EntradaInvalida("tipo: 'pnp' o 'npn'")
    NE, NB, NC = (_leer(x, "concentracion", n) for x, n in ((ne, "NE"), (nb, "NB"), (nc, "NC")))
    WE, WB, WC = (_leer(x, "longitud", n) for x, n in ((we, "wE"), (wb, "wB"), (wc, "wC")))
    LE, LB, LC = (_leer(x, "longitud", n) for x, n in ((le, "LE"), (lb, "LB"), (lc, "LC")))
    DE, DB, DC = (_leer(x, "difusividad", n) for x, n in ((de, "DE"), (db, "DB"), (dc, "DC")))
    NI = _leer(ni, "concentracion", "ni") if ni is not None else _leer("1e10 cm-3", "concentracion", "ni")
    VT = _q(vt, "V", "kT/q") if vt is not None else Decimal("0.025")
    if min(NE, NB, NC, WE, WB, WC, LE, LB, LC, DE, DB, DC, NI, VT) <= 0:
        raise EntradaInvalida("dopados, anchuras, longitudes de difusión, difusividades, n_i y kT/q > 0")
    V = _q(v_eb, "V", "V_EB") if v_eb is not None else None
    s = Decimal(-1) if t == "pnp" else Decimal(1)   # signo de la corriente de colector ENTRANDO (Millman)
    tr = Traza()
    with con_precision():
        nE, nBo, nCo = NI * NI / NE, NI * NI / NB, NI * NI / NC
        cE = DE * nE / LE * (_cosh(WE / LE) / _sinh(WE / LE))
        cB = DB * nBo / LB * (_cosh(WB / LB) / _sinh(WB / LB))
        tB = DB * nBo / LB / _sinh(WB / LB)
        cC = DC * nCo / LC * (_cosh(WC / LC) / _sinh(WC / LC))
        gamma = cB / (cB + cE)
        aT = 1 / _cosh(WB / LB)
        alfa = gamma * aT
        beta = alfa / (1 - alfa)
        a11, a12, a22 = Q_C * (cB + cE), Q_C * tB, Q_C * (cB + cC)
        ic0 = s * Q_C * cC
        icbo = s * (a22 - a12 * a12 / a11)
        cm2 = Decimal("1e-4")
        out = {"gamma": gamma, "alfa_T": aT, "alfa": alfa, "beta": beta,
               "I_C0": ic0, "I_C0_cm2": ic0 * cm2, "I_CBO_EM": icbo, "I_CBO_EM_cm2": icbo * cm2,
               "J_iny_B": None, "J_iny_E": None, "J_col_B": None, "J_E": None, "J_B": None, "J_C": None}
        tr.anade("equilibrio", "minoritarios = n_i²/N", despues=f"E: {nE}, B: {nBo}, C: {nCo} m⁻³",
                 motivo="acción de masas en cada región")
        tr.anade("gamma", "γ = (D_B n_B/L_B coth(w_B/L_B)) / (… + D_E n_E/L_E coth(w_E/L_E))",
                 despues=f"γ = {gamma}", motivo="fracción de la corriente de emisor que llevan los minoritarios inyectados en la base")
        tr.anade("transporte", "α_T = 1/cosh(w_B/L_B)", despues=f"α_T = {aT}",
                 motivo="cociente entre el flujo que llega al colector y el que entra en la base")
        tr.anade("alfa_beta", "α = γ·α_T; β = α/(1 − α)", despues=f"α = {alfa}, β = {beta}",
                 motivo="ganancias en base común y emisor común")
        tr.anade("I_C0", "I_C0 = qD_C n_C/L_C coth(w_C/L_C) (inversa fuerte)", despues=f"I_C0 = {ic0} A/m²",
                 motivo="minoritarios del colector arrastrados por la unión de colector en inversa")
        tr.anade("I_CBO", "I_CBO = a22 − a12²/a11 (Ebers–Moll, I_E = 0)", despues=f"I_CBO = {icbo} A/m²",
                 motivo="incluye además la contribución de la base al colector con el emisor abierto")
        if V is not None:
            f = (V / VT).exp() - 1
            jB, jE, jC = Q_C * cB * f, Q_C * cE * f, Q_C * tB * f
            JE = -s * (jB + jE)
            JC = s * jC + ic0
            out.update({"J_iny_B": jB, "J_iny_E": jE, "J_col_B": jC, "J_E": JE, "J_C": JC, "J_B": -(JE + JC)})
            tr.anade("componentes", "J = q·(coef)·(e^{V/V_T} − 1)",
                     despues=f"J_E = {JE}, J_C = {JC}, J_B = {out['J_B']} A/m²",
                     motivo="suma de componentes en cada terminal (positivas entrando)")
    # segundo camino: perfil de la base por diferencias finitas
    n = 4000
    h = float(WB) / n
    L2 = float(LB) ** 2
    # p(0) = 1 (exceso normalizado), p(w) = 0; -p[i-1] + (2 + h²/L²) p[i] - p[i+1] = 0
    dgl = 2 + h * h / L2
    cp = [0.0] * (n + 1)
    dp = [0.0] * (n + 1)
    for i in range(1, n):
        den = dgl - cp[i - 1]            # Thomas con a = c = −1 (cp[0] = 0)
        cp[i] = 1.0 / den
        dp[i] = ((1.0 if i == 1 else 0.0) + dp[i - 1]) / den
    p = [0.0] * (n + 1)
    p[0] = 1.0
    for i in range(n - 1, 0, -1):
        p[i] = dp[i] + cp[i] * p[i + 1]
    # derivadas de segundo orden en los extremos
    d0 = -(-3 * p[0] + 4 * p[1] - p[2]) / (2 * h)
    dw = -(3 * p[n] - 4 * p[n - 1] + p[n - 2]) / (2 * h)
    aT2 = dw / d0
    cB2 = float(DB * nBo) * d0
    g2 = cB2 / (cB2 + float(cE))
    ok = abs(aT2 - float(aT)) <= 1e-6 and abs(g2 - float(gamma)) <= 1e-6
    return _res(calc, "γ, α_T, α = γα_T, β = α/(1 − α), I_C0", out,
                f"{t}, NE={ne}, NB={nb}, NC={nc}, wB={wb}, LB={lb}", tr, ok,
                "diferencias finitas en la base dan los mismos α_T y γ" if ok else f"DIFIERE (α_T={aT2}, γ={g2})",
                "A/m² (corrientes)",
                hipotesis=("inyección baja", "regiones uniformes con contacto óhmico ideal",
                           "unión C en inversa fuerte", "sin recombinación en las zonas de carga espacial"))


__all__ += ["calc_bjt_componentes"]


# ------------------------------------------------ BJT: del diagrama de Gummel a los dopados (2026-12-10)
registra(Calculadora(
    "CI-CALC-bjt-gummel", "dispositivos",
    "BJT npn: de i_C e i_B del diagrama de Gummel (a un v_BE) a β_F, δ_B, δ_E, r, N_AB y N_DE, "
    "con anchuras efectivas o metalúrgicas",
    (("iC", "A"), ("iB", "A"), ("vBE", "V"), ("AE", "cm2"), ("wE", "µm"), ("wB", "µm"), ("De", "cm2/s"),
     ("Dh", "cm2/s"), ("tau_min", "s"), ("anchuras", "efectivas|metalurgicas"), ("NDC", "cm-3"), ("vBC", "V")),
    ("beta_F", "delta_B", "delta_E", "r", "NAB", "NDE", "NAB_cm3", "NDE_cm3", "wB_eff", "wE_eff",
     "xpB_BE", "xnE_BE", "xpB_BC", "iteraciones"),
    "β_F = i_C/i_B; δ_B = w_B²/(2D_eτ) (0 si τ = ∞); 1/β_F ≈ δ_E + δ_B; δ_E = D_h·N_AB·w_B/(D_e·N_DE·w_E) ⇒ "
    "r = w_E·N_DE/(w_B·N_AB) = D_h/(D_e·δ_E); i_C = qA_E·n_i²·D_e/(N_AB·w_B)·(e^{v_BE/V_T} − 1) ⇒ N_AB; "
    "N_DE = r·w_B·N_AB/w_E. Con anchuras metalúrgicas: w_B = W_B − x_p(BE) − x_p(BC), w_E = W_E − x_n(BE), "
    "con x de vaciamiento abrupto (φ = V_T ln(N_A N_D/n_i²)) que dependen de los dopados buscados: punto fijo",
    "npn de regiones cuasineutras cortas; inyección baja; i_C e i_B leídos en el mismo v_BE de la zona ideal; "
    "uniones abruptas en vaciamiento total (φ − V > 0 en las dos); en modo metalúrgico, unicidad del punto fijo "
    "no demostrada (se informa la solución a la que converge y se comprueba su residuo)",
    "con los N_AB y N_DE obtenidos, calc_bjt_base_corta (hacia delante, con las anchuras efectivas) da β_F = 1/δ_E y "
    "la i_C de difusión reproduce la dada; vaciamiento: calc_pn_potenciales en la unión BC (inversa) y "
    "neutralidad + caída de Poisson en la BE", "6.012"))


def calc_bjt_gummel(ic: str, ib: str, vbe: str, ae: str, we: str, wb: str, de: str, dh: str, *,
                    tau_min: str | None = None, ni: str | None = None, vt: str | None = None,
                    q: str | None = None, anchuras: str = "efectivas", ndc: str | None = None,
                    vbc: str = "0 V", eps_s: str | None = None):
    """Problema inverso del BJT npn de base corta: dopados de emisor y base desde el Gummel.

    ``tau_min=None`` es τ = ∞ (sin recombinación en la base: δ_B = 0). ``ni`` por defecto 1e10 cm⁻³,
    ``vt`` 0,025 V; ``q`` la del enunciado si la da (por defecto la exacta del SI).

    ``anchuras="efectivas"`` (por defecto): ``we`` y ``wb`` ya son las anchuras cuasineutras.
    ``anchuras="metalurgicas"``: ``we`` va del contacto a la unión BE y ``wb`` de unión a unión; la
    calculadora resta las zonas de vaciamiento (BE a ``vbe``, BC a ``vbc`` con el dopado del colector
    ``ndc``; ``eps_s`` por defecto 11,7·ε₀). Como esas zonas dependen de N_AB y N_DE, se resuelve por punto
    fijo; si no converge, si la base queda perforada o si una unión sale del vaciamiento (φ − V ≤ 0), se
    lanza un error en vez de dar un número."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-bjt-gummel"]
    modo = str(anchuras).strip().lower().replace("ú", "u")
    if modo not in ("efectivas", "metalurgicas"):
        raise EntradaInvalida("anchuras: «efectivas» o «metalurgicas»")
    IC, IB, VBE = _q(ic, "A", "iC"), _q(ib, "A", "iB"), _q(vbe, "V", "vBE")
    AE = _leer(ae, "area", "AE")
    WE, WB = _leer(we, "longitud", "wE"), _leer(wb, "longitud", "wB")
    De, Dh = _leer(de, "difusividad", "De"), _leer(dh, "difusividad", "Dh")
    NI = _leer(ni, "concentracion", "ni") if ni is not None else _leer("1e10 cm-3", "concentracion", "ni")
    VT = _q(vt, "V", "kT/q") if vt is not None else Decimal("0.025")
    QQ = _q(q, "C", "q") if q is not None else Q_C
    TAU = _q(tau_min, "s", "τ_min") if tau_min is not None else None
    if min(IC, IB, AE, WE, WB, De, Dh, NI, VT, QQ) <= 0 or VBE <= 0:
        raise EntradaInvalida("i_C, i_B, v_BE, A_E, anchuras, difusividades, n_i, kT/q y q > 0")
    if TAU is not None and TAU <= 0:
        raise EntradaInvalida("τ_min > 0 (None para τ = ∞)")
    NDC = VBC = ES = None
    if modo == "metalurgicas":
        if ndc is None:
            raise EntradaInvalida("con anchuras metalúrgicas hace falta el dopado del colector (ndc)")
        NDC = _leer(ndc, "concentracion", "NDC")
        VBC = _q(vbc, "V", "vBC")
        ES = _num(eps_s, "ε_s (F/m)") if eps_s is not None else Decimal("11.7") * EPS0
        if NDC <= 0 or ES <= 0:
            raise EntradaInvalida("NDC y ε_s > 0")
    elif ndc is not None or eps_s is not None or vbc != "0 V":
        raise EntradaInvalida("ndc, vbc y eps_s solo tienen sentido con anchuras='metalurgicas'")
    tr = Traza()
    with con_precision():
        beta = IC / IB
        f = (VBE / VT).exp() - 1
        K = QQ * AE * NI * NI * De * f / IC            # = N_AB · w_B,eff

        def dopados(wBe, wEe):
            dB = wBe * wBe / (2 * De * TAU) if TAU is not None else Decimal(0)
            dE = 1 / beta - dB
            if dE <= 0:
                raise EntradaInvalida(f"1/β_F = {1 / beta} ≤ δ_B = {dB}: la recombinación en la base sola ya "
                                      "baja β por debajo del medido; datos incompatibles con el modelo")
            r = Dh / (De * dE)
            NAB = K / wBe
            return dB, dE, r, NAB, r * wBe * NAB / wEe

        def vaciamiento(NAB, NDE):
            phi1 = VT * (NDE * NAB / (NI * NI)).ln()
            phi2 = VT * (NAB * NDC / (NI * NI)).ln()
            if phi1 - VBE <= 0 or phi2 - VBC <= 0:
                raise EntradaInvalida(f"una unión sale del vaciamiento (φ_BE − v_BE = {phi1 - VBE} V, "
                                          f"φ_BC − v_BC = {phi2 - VBC} V): el modelo de vaciamiento no vale")
            xd1 = (2 * ES * (phi1 - VBE) / QQ * (1 / NAB + 1 / NDE)).sqrt()
            xd2 = (2 * ES * (phi2 - VBC) / QQ * (1 / NAB + 1 / NDC)).sqrt()
            xp1, xn1 = xd1 * NDE / (NDE + NAB), xd1 * NAB / (NDE + NAB)
            xp2 = xd2 * NDC / (NDC + NAB)
            wBe, wEe = WB - xp1 - xp2, WE - xn1
            if wBe <= 0 or wEe <= 0:
                raise EntradaInvalida(f"la zona cuasineutra desaparece (w_B,eff = {wBe} m, w_E,eff = {wEe} m): "
                                          "base perforada o emisor vaciado")
            return wBe, wEe, xp1, xn1, xp2, phi1

        it = None
        xs = (None, None, None)
        if modo == "efectivas":
            wBe, wEe = WB, WE
            dB, dE, r, NAB, NDE = dopados(wBe, wEe)
        else:
            wBe, wEe = WB, WE
            for it in range(1, 501):
                dB, dE, r, NAB, NDE = dopados(wBe, wEe)
                nB, nE, xp1, xn1, xp2, phi1 = vaciamiento(NAB, NDE)
                cambio = max(abs(nB - wBe) / WB, abs(nE - wEe) / WE)
                wBe, wEe = nB, nE
                if cambio <= Decimal("1e-40"):
                    break
            else:
                raise EntradaInvalida("el punto fijo de las anchuras efectivas no converge en 500 iteraciones")
            dB, dE, r, NAB, NDE = dopados(wBe, wEe)
            _, _, xp1, xn1, xp2, phi1 = vaciamiento(NAB, NDE)
            xs = (xp1, xn1, xp2)
        out = {"beta_F": beta, "delta_B": dB, "delta_E": dE, "r": r, "NAB": NAB, "NDE": NDE,
               "NAB_cm3": NAB / Decimal("1e6"), "NDE_cm3": NDE / Decimal("1e6"),
               "wB_eff": wBe, "wE_eff": wEe, "xpB_BE": xs[0], "xnE_BE": xs[1], "xpB_BC": xs[2], "iteraciones": it}
        tr.anade("beta", "β_F = i_C/i_B", despues=f"β_F = {beta}", motivo="las dos curvas del Gummel en el mismo v_BE")
        if modo == "metalurgicas":
            tr.anade("anchuras", "w_B = W_B − x_p(BE) − x_p(BC); w_E = W_E − x_n(BE) (punto fijo)",
                     despues=f"w_B,eff = {wBe} m, w_E,eff = {wEe} m en {it} iteraciones",
                     motivo="las zonas de vaciamiento no son cuasineutras: la difusión ocurre solo en lo que queda")
        tr.anade("delta_B", "δ_B = w_B²/(2D_eτ_min)", despues=f"δ_B = {dB}",
                 motivo="τ = ∞: la base no recombina" if TAU is None else "recombinación en la base")
        tr.anade("delta_E", "δ_E = 1/β_F − δ_B; r = D_h/(D_e·δ_E)", despues=f"δ_E = {dE}, r = {r}",
                 motivo="el defecto de inyección del emisor fija el cociente de dopados por anchura")
        tr.anade("NAB", "N_AB = qA_E n_i² D_e (e^{v_BE/V_T} − 1)/(i_C w_B)", despues=f"N_AB = {NAB} m⁻³",
                 motivo="i_C es la difusión de electrones por la base")
        tr.anade("NDE", "N_DE = r·w_B·N_AB/w_E", despues=f"N_DE = {NDE} m⁻³", motivo="definición de r")
        # segundo camino (1): hacia delante con las anchuras efectivas
        ic2 = QQ * AE * De * (NI * NI / NAB) * f / wBe
        ib_e = QQ * AE * Dh * (NI * NI / NDE) * f / wEe
    fwd = calc_bjt_base_corta(f"{NDE} m-3", f"{NAB} m-3", "1e16 cm-3", f"{wEe} m", f"{wBe} m",
                              f"{De} m2/s", f"{Dh} m2/s", ni=f"{NI} m-3", vt=f"{VT} V")
    tol = Decimal("1e-15")
    ok = (fwd.sello.veredicto == "verificado" and abs(fwd.valor["beta_F"] - 1 / dE) <= tol / dE
          and abs(ic2 - IC) <= tol * IC and abs(ic2 / ib_e - 1 / dE) <= tol / dE)
    det = "calc_bjt_base_corta con esos dopados da β_F = 1/δ_E y la i_C dada"
    if modo == "metalurgicas":
        # segundo camino (2): vaciamiento. BE: neutralidad y caída de Poisson; BC: calc_pn_potenciales si es inversa
        xp1, xn1, xp2 = xs
        with con_precision():
            caida = QQ * (NAB * xp1 * xp1 + NDE * xn1 * xn1) / (2 * ES)
            ok = ok and abs(NAB * xp1 - NDE * xn1) <= NAB * xp1 * tol and abs(caida - (phi1 - VBE)) <= tol
        if VBC <= 0 and q is None:
            pn = calc_pn_potenciales(f"{NAB} m-3", f"{NDC} m-3", f"{-VBC} V", vt=f"{VT} V", ni=f"{NI} m-3",
                                     eps_s=f"{ES}")
            ok = ok and pn.sello.veredicto == "verificado" and abs(pn.valor["x_po"] - xp2) <= xp2 * tol
            det += "; calc_pn_potenciales da el mismo x_p en la unión BC y la BE cumple Poisson"
        else:
            with con_precision():
                phi2 = VT * (NAB * NDC / (NI * NI)).ln()
                xn2 = xp2 * NAB / NDC
                caida2 = QQ * (NAB * xp2 * xp2 + NDC * xn2 * xn2) / (2 * ES)
                ok = ok and abs(caida2 - (phi2 - VBC)) <= tol
            det += "; las dos uniones cumplen neutralidad y la caída de Poisson"
    return _res(calc, "β_F = i_C/i_B; N_AB desde i_C; N_DE = r·w_B·N_AB/w_E", out,
                f"iC={ic}, iB={ib}, vBE={vbe}, AE={ae}, wE={we}, wB={wb}, anchuras={modo}", tr, ok,
                det if ok else "DIFIERE", "m⁻³",
                hipotesis=("regiones cortas", "inyección baja",
                           "w_E, w_B cuasineutras efectivas" if modo == "efectivas"
                           else "uniones abruptas en vaciamiento; unicidad del punto fijo no demostrada"))


__all__ += ["calc_bjt_gummel"]


# ------------------------------------------ fotorresistencia de semiconductor intrínseco (2026-12-10)
registra(Calculadora(
    "CI-CALC-fotorresistencia", "dispositivos",
    "Fotorresistencia intrínseca con recombinación SRH de nivel centrado: τ, exceso, R a oscuras, iluminada y tras apagar",
    (("L", "cm"), ("A", "cm2"), ("ni", "cm-3"), ("mu_n", "cm2/(V*s)"), ("mu_p", "cm2/(V*s)"), ("tau0", "s"),
     ("G", "cm-3s-1"), ("t", "s"), ("t_sobre_tau", "1")),
    ("tau", "exceso", "exceso_cm3", "R_oscuridad", "R_iluminada", "cociente", "exceso_t", "R_t"),
    "U = (pn − n_i²)/(τ_0(n + p + 2n_i)); intrínseco con n = p = n_i + δ ⇒ U = δ/(2τ_0) EXACTO a cualquier inyección: "
    "τ = 2τ_0; δ = Gτ; R = L/(q·n·(μ_n + μ_p)·A); tras apagar δ(t) = δ·e^{−t/τ}",
    "semiconductor intrínseco (n_0 = p_0 = n_i), generación uniforme, movilidades constantes, contactos óhmicos",
    "RK4 de dδ/dt = G − U(δ) con la U de SRH completa (sin simplificar) hasta el estacionario y el decaimiento",
    "DE"))


def calc_fotorresistencia(largo: str, seccion: str, ni: str, mu_n: str, mu_p: str, tau0: str, g: str, *,
                          t: str | None = None, t_sobre_tau: str | None = None, q: str | None = None):
    """Barra intrínseca iluminada. ``t`` (o ``t_sobre_tau``, el tiempo en unidades de τ, como en
    «un tiempo τ después de apagar») da el exceso y la resistencia tras apagar la luz."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-fotorresistencia"]
    L, A = _leer(largo, "longitud", "L"), _leer(seccion, "area", "A")
    NI = _num(ni, "n_i (m⁻³)")
    MUN, MUP = _num(mu_n, "μ_n (m²/V·s)"), _num(mu_p, "μ_p (m²/V·s)")
    T0 = _q(tau0, "s", "τ_0")
    G = _num(g, "G (m⁻³s⁻¹)")
    QQ = _q(q, "C", "q") if q is not None else Q_C
    if min(L, A, NI, MUN, MUP, T0, QQ) <= 0 or G < 0:
        raise EntradaInvalida("L, A, n_i, movilidades, τ_0 y q > 0; G ≥ 0")
    if t is not None and t_sobre_tau is not None:
        raise EntradaInvalida("da t o t_sobre_tau, no los dos")
    tr = Traza()
    with con_precision():
        tau = 2 * T0
        d0 = G * tau
        k = L / (QQ * (MUN + MUP) * A)
        Ro, Ri = k / NI, k / (NI + d0)
        out = {"tau": tau, "exceso": d0, "exceso_cm3": d0 / Decimal("1e6"), "R_oscuridad": Ro,
               "R_iluminada": Ri, "cociente": Ro / Ri, "exceso_t": None, "R_t": None}
        tt = None
        if t is not None:
            tt = _q(t, "s", "t")
        elif t_sobre_tau is not None:
            tt = _num(t_sobre_tau, "t/τ") * tau
        if tt is not None:
            if tt < 0:
                raise EntradaInvalida("t ≥ 0 (desde que se apaga la luz)")
            dt = d0 * (-(tt / tau)).exp()
            out.update({"exceso_t": dt, "R_t": k / (NI + dt)})
        tr.anade("U", "n = p = n_i + δ ⇒ U = δ(2n_i + δ)/(τ_0(4n_i + 2δ)) = δ/(2τ_0)", despues=f"τ = {tau} s",
                 motivo="en el intrínseco la simplificación es exacta: τ no depende del nivel de inyección")
        tr.anade("exceso", "δ = G·τ", despues=f"δ = {d0} m⁻³", motivo="generación = recombinación")
        tr.anade("R", "R = L/(q(n μ_n + p μ_p)A)", despues=f"R_osc = {Ro} Ω, R_ilum = {Ri} Ω",
                 motivo="la luz añade δ a n y a p")
        if tt is not None:
            tr.anade("apagado", "δ(t) = δ·e^{−t/τ}", despues=f"δ = {out['exceso_t']}, R = {out['R_t']} Ω",
                     motivo="decaimiento lineal en δ: exponencial exacta")
    # segundo camino: RK4 en float con la U completa, en unidades de τ_0
    ni_f, g_f, t0 = float(NI), float(G), float(T0)

    def U(d):
        n = p = ni_f + d
        return (n * p - ni_f * ni_f) / (t0 * (n + p + 2 * ni_f))

    def rk4(d, gen, tfin, pasos):
        h = tfin / pasos
        for _ in range(pasos):
            k1 = gen - U(d)
            k2 = gen - U(d + h * k1 / 2)
            k3 = gen - U(d + h * k2 / 2)
            k4 = gen - U(d + h * k3)
            d += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        return d
    d_est = rk4(0.0, g_f, 80 * t0, 8000)
    ok = abs(d_est - float(d0)) <= 1e-8 * max(float(d0), 1.0)
    if tt is not None:
        d_t = rk4(float(d0), 0.0, float(tt), 4000) if tt > 0 else float(d0)
        ok = ok and abs(d_t - float(out["exceso_t"])) <= 1e-8 * max(float(d0), 1.0)
    return _res(calc, "τ = 2τ_0; δ = Gτ; R = L/(qn(μ_n+μ_p)A)", out,
                f"L={largo}, A={seccion}, ni={ni}, τ0={tau0}, G={g}", tr, ok,
                "RK4 con la U de SRH completa da el mismo exceso" if ok else "DIFIERE", "Ω",
                hipotesis=("intrínseco", "generación uniforme", "movilidades constantes"))


__all__ += ["calc_fotorresistencia"]


# ------------------------------------------------ regulador zéner: diseño de R y cotas (2026-12-10)
registra(Calculadora(
    "CI-CALC-zener-diseno", "dispositivos",
    "Regulador zéner ideal: R para regular desde I_L = 0, I_L máxima y márgenes de la alimentación",
    (("VZ", "V"), ("IZmin", "A"), ("IZmax", "A"), ("V", "V"), ("IL", "A")),
    ("R", "IL_max", "V_min", "V_max"),
    "con I_L = 0 toda la corriente va al zéner: R = (V − V_Z)/I_Zmax; la corriente de la fuente es fija "
    "(V − V_Z)/R, así que I_L,max = I_Zmax − I_Zmin; con I_L dada: V = V_Z + R·(I_L + I_Z), I_Z ∈ [I_Zmin, I_Zmax]",
    "zéner ideal (r_z = 0) entre I_Zmin e I_Zmax; carga en paralelo con el zéner; R en serie con la fuente",
    "calc_zener_tres_estados (a tramos) con R_L = V_Z/I_L en V_min y V_max da I_Z = I_Zmin e I_Zmax", "DE"))


def calc_zener_diseno(vz: str, iz_min: str, iz_max: str, v: str, il: str | None = None):
    """Diseño inverso del regulador: ``R`` (regula en vacío sin pasar de ``I_Zmax``), la carga máxima y,
    con ``il``, entre qué tensiones de alimentación sigue regulando."""
    from academic_core.domain.circuits.circuits.circuitos_basicos import calc_zener_tres_estados
    calc = CALC["CI-CALC-zener-diseno"]
    VZ, V = _q(vz, "V", "V_Z"), _q(v, "V", "V")
    I1, I2 = _q(iz_min, "A", "I_Zmin"), _q(iz_max, "A", "I_Zmax")
    IL = _q(il, "A", "I_L") if il is not None else None
    if VZ <= 0 or I1 < 0 or I2 <= I1:
        raise EntradaInvalida("V_Z > 0 y 0 ≤ I_Zmin < I_Zmax")
    if V <= VZ:
        raise EntradaInvalida("la alimentación tiene que superar V_Z para regular")
    if IL is not None and IL < 0:
        raise EntradaInvalida("I_L ≥ 0")
    tr = Traza()
    with con_precision():
        R = (V - VZ) / I2
        ilm = I2 - I1
        out = {"R": R, "IL_max": ilm, "V_min": None, "V_max": None}
        tr.anade("R", "R = (V − V_Z)/I_Zmax", despues=f"R = {R} Ω", motivo="en vacío el zéner absorbe toda la corriente")
        tr.anade("IL_max", "I_L,max = I_Zmax − I_Zmin", despues=f"I_L,max = {ilm} A",
                 motivo="la corriente por R no cambia mientras el zéner regula: la carga se la quita al zéner")
        if IL is not None:
            if IL > ilm:
                raise EntradaInvalida(f"I_L = {IL} A supera I_L,max = {ilm} A: con esa R no hay regulación a ninguna V")
            out["V_min"] = VZ + R * (IL + I1)
            out["V_max"] = VZ + R * (IL + I2)
            tr.anade("cotas", "V = V_Z + R(I_L + I_Z)", despues=f"V ∈ [{out['V_min']}, {out['V_max']}] V",
                     motivo="los extremos son I_Z = I_Zmin y I_Z = I_Zmax")
    ok = True
    det = "R e I_L,max por las ecuaciones del zéner ideal"
    if IL is not None and IL > 0:
        rl = VZ / IL
        for vv, izo in ((out["V_min"], I1), (out["V_max"], I2)):
            z = calc_zener_tres_estados(f"{vv} V", f"{R} ohm", f"{rl} ohm", f"{VZ} V")
            ok = ok and z.valor["estado"] == "ruptura" and abs(z.valor["Iz"] - izo) <= Decimal("1e-20") + izo * Decimal("1e-20")
        det = "calc_zener_tres_estados en V_min y V_max da I_Zmin e I_Zmax" if ok else "DIFIERE"
    else:
        # en vacío (R_L → ∞): I_Z = (V − V_Z)/R por la malla; con R_L enorme la calculadora a tramos debe coincidir
        z = calc_zener_tres_estados(f"{V} V", f"{R} ohm", "1e30 ohm", f"{VZ} V")
        ok = z.valor["estado"] == "ruptura" and abs(z.valor["Iz"] - I2) <= I2 * Decimal("1e-20")
        det = "calc_zener_tres_estados en vacío da I_Z = I_Zmax" if ok else "DIFIERE"
    return _res(calc, "R = (V − V_Z)/I_Zmax; I_L,max = I_Zmax − I_Zmin", out,
                f"VZ={vz}, IZ∈[{iz_min}, {iz_max}], V={v}", tr, ok, det, "Ω",
                hipotesis=("zéner ideal (r_z = 0)",))


__all__ += ["calc_zener_diseno"]


# ------------------------- barra iluminada con recombinación superficial en los contactos (2026-12-10)
registra(Calculadora(
    "CI-CALC-barra-iluminada-contactos", "dispositivos",
    "Barra de longitud 2a con generación uniforme y recombinación superficial S en cada extremo (0 ≤ S ≤ ∞): "
    "perfil del exceso y recombinación en volumen y en cada superficie",
    (("G", "cm-3s-1"), ("a", "µm"), ("tau", "s"), ("D", "cm2/s"), ("mu", "cm2/(V*s)"), ("vt", "V"), ("A", "cm2"),
     ("S_izq", "cm/s | inf"), ("S_der", "cm/s | inf")),
    ("L", "exceso_centro", "exceso_izq", "exceso_der", "R_vol", "R_sup", "R_sup_izq", "R_sup_der", "G_total",
     "R_vol_area", "R_sup_area", "R_sup_izq_area", "R_sup_der_area", "exceso_x"),
    "D p″ − p/τ + G = 0 en (−a, a) ⇒ p′(x) = Gτ + A·e^{x/L} + B·e^{−x/L}, L = √(Dτ) (D = μ·kT/q si se da μ); "
    "contornos: S_izq·p(−a) = D·p′′(−a) y S_der·p(a) = −D·p′′(a) (flujo saliente = S·exceso); S = ∞ ⇒ p = 0 "
    "(contacto óhmico). R_vol = ∫p/τ; R_sup de cada lado = flujo saliente; con S iguales: "
    "p′ = Gτ[1 − S·cosh(x/L)/(S·cosh(a/L) + (D/L)·sinh(a/L))]",
    "baja inyección (τ constante), generación uniforme, 1D, S constante en cada superficie",
    "diferencias finitas (≥ 2000 nodos y ≥ 20 por L) con contornos de Robin por nodo fantasma: R_vol por "
    "trapecios y R_sup por S·p (o por el gradiente si S = ∞); además R_vol + R_sup = G_total", "DE"))


def _velocidad_superficial(txt):
    if txt is None:
        return None
    t = str(txt).strip().lower()
    if t in ("inf", "infinito", "infinita", "∞", "+inf"):
        return None
    v = _num(txt, "S (m/s)")
    if v < 0:
        raise EntradaInvalida("S ≥ 0 (o «inf» para un contacto óhmico)")
    return v


def calc_barra_iluminada_contactos(g: str, a: str, tau: str, *, d: str | None = None, mu: str | None = None,
                                   vt: str | None = None, area: str | None = None, x: list | None = None,
                                   s: str | None = None, s_izq: str | None = None, s_der: str | None = None):
    """``a`` es la MITAD de la longitud (la barra va de −a a +a). La difusividad se da con ``d`` o con la
    movilidad ``mu`` y ``vt`` (relación de Einstein). Con ``area`` las recombinaciones salen en pares/s;
    sin ella, por unidad de área (``*_area``, pares/(m²·s)). ``x`` opcional: posiciones del perfil.

    Velocidad de recombinación superficial: ``s`` para los dos extremos, o ``s_izq``/``s_der`` por separado
    (en «cm/s» o «m/s»; «inf» = contacto óhmico). Por defecto, los dos contactos óhmicos (S = ∞): el
    comportamiento anterior al 2026-12-10. S = 0 es una superficie que no recombina (sin flujo)."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-barra-iluminada-contactos"]
    G = _num(g, "G (m⁻³s⁻¹)")
    AA = _leer(a, "longitud", "a")
    TAU = _q(tau, "s", "τ")
    if (d is None) == (mu is None):
        raise EntradaInvalida("da la difusividad d o la movilidad mu (con vt), una de las dos")
    if d is not None:
        DD = _leer(d, "difusividad", "D")
    else:
        if vt is None:
            raise EntradaInvalida("con la movilidad hace falta kT/q (vt)")
        DD = _num(mu, "μ (m²/V·s)") * _q(vt, "V", "kT/q")
    AR = _leer(area, "area", "A") if area is not None else None
    if G < 0 or min(AA, TAU, DD) <= 0 or (AR is not None and AR <= 0):
        raise EntradaInvalida("G ≥ 0; a, τ, D y A > 0")
    if s is not None and (s_izq is not None or s_der is not None):
        raise EntradaInvalida("da s (los dos extremos) o s_izq/s_der, no las dos formas")
    S1 = _velocidad_superficial(s if s is not None else s_izq)
    S2 = _velocidad_superficial(s if s is not None else s_der)
    xs = [_leer(xx, "longitud", "x") for xx in (x or [])]
    if any(abs(xx) > AA for xx in xs):
        raise EntradaInvalida("las posiciones tienen que estar en [−a, a]")
    tr = Traza()
    with con_precision():
        L = (DD * TAU).sqrt()
        E = (AA / L).exp()
        sh = (E - 1 / E) / 2
        GT = G * TAU
        # contorno: c·p + dd·p′ = 0 en cada extremo
        c1, d1 = (Decimal(1), Decimal(0)) if S1 is None else (S1, -DD)
        c2, d2 = (Decimal(1), Decimal(0)) if S2 is None else (S2, DD)
        m11, m12 = (c1 + d1 / L) / E, (c1 - d1 / L) * E
        m21, m22 = (c2 + d2 / L) * E, (c2 - d2 / L) / E
        det = m11 * m22 - m12 * m21
        if det == 0:
            raise EntradaInvalida("contornos degenerados")
        A_ = (-c1 * GT * m22 + c2 * GT * m12) / det
        B_ = (-c2 * GT * m11 + c1 * GT * m21) / det

        def perfil(xx):
            ex = (xx / L).exp()
            return GT + A_ * ex + B_ / ex

        def deriv(xx):
            ex = (xx / L).exp()
            return (A_ * ex - B_ / ex) / L
        # flujo saliente: S·p en una superficie de S finita (es el contorno); con S = ∞, −D·p′ hacia fuera
        j_izq = DD * deriv(-AA) if S1 is None else S1 * perfil(-AA)
        j_der = -DD * deriv(AA) if S2 is None else S2 * perfil(AA)
        rv_a = (2 * AA * GT + (A_ + B_) * 2 * L * sh) / TAU
        rs_a = j_izq + j_der
        porA = (lambda v: v * AR) if AR is not None else (lambda v: None)
        out = {"L": L, "exceso_centro": perfil(Decimal(0)), "exceso_izq": perfil(-AA), "exceso_der": perfil(AA),
               "R_vol_area": rv_a, "R_sup_area": rs_a, "R_sup_izq_area": j_izq, "R_sup_der_area": j_der,
               "G_total": porA(2 * AA * G), "R_vol": porA(rv_a), "R_sup": porA(rs_a),
               "R_sup_izq": porA(j_izq), "R_sup_der": porA(j_der), "exceso_x": [perfil(xx) for xx in xs]}
        tr.anade("L", "L = √(Dτ)" + ("" if d is not None else ", D = μ·kT/q"), despues=f"D = {DD} m²/s, L = {L} m",
                 motivo="longitud de difusión de los minoritarios")
        tr.anade("contornos", "S·p = flujo saliente en cada extremo (S = ∞: p = 0)",
                 despues=f"S_izq = {'∞' if S1 is None else S1} m/s, S_der = {'∞' if S2 is None else S2} m/s",
                 motivo="la superficie recombina a un ritmo proporcional al exceso que le llega")
        tr.anade("perfil", "p′(x) = Gτ + A e^{x/L} + B e^{−x/L}", despues=f"A = {A_}, B = {B_} m⁻³; "
                 f"p′(0) = {out['exceso_centro']} m⁻³", motivo="solución general de D p″ − p/τ + G = 0")
        tr.anade("recombinacion", "R_vol = ∫p/τ dx; R_sup = flujos salientes (por área)",
                 despues=f"R_vol = {rv_a}, R_sup = {j_izq} + {j_der} m⁻²s⁻¹",
                 motivo="lo generado se recombina en volumen o en las superficies")
    # segundo camino: diferencias finitas en float, ≥ 20 nodos por L; por encima de 400 000 no se intenta
    a_f, L_f, D_f, G_f, t_f = float(AA), float(L), float(DD), float(G), float(TAU)
    n = max(2000, int(40 * a_f / L_f) + 2)
    n += n % 2
    hip = ("baja inyección", "generación uniforme", "S constante en cada superficie", "1D")
    if n > 400000:
        return _res(calc, "p′(x) = Gτ + A e^{x/L} + B e^{−x/L}", out, f"G={g}, a={a}, τ={tau}", tr, False,
                    f"DIFIERE: a/L = {a_f / L_f:.3g} exige más de 400 000 nodos; segundo camino no ejecutado",
                    "pares/s", hipotesis=hip)
    h = 2 * a_f / n
    dg = 2 + h * h / (L_f * L_f)
    rhs = h * h * G_f / D_f
    lo, di, up, b = [0.0] * (n + 1), [dg] * (n + 1), [0.0] * (n + 1), [rhs] * (n + 1)
    for i in range(1, n):
        lo[i], up[i] = -1.0, -1.0
    if S1 is None:
        di[0], up[0], b[0] = 1.0, 0.0, 0.0
    else:
        di[0], up[0] = dg + 2 * h * float(S1) / D_f, -2.0
    if S2 is None:
        di[n], lo[n], b[n] = 1.0, 0.0, 0.0
    else:
        di[n], lo[n] = dg + 2 * h * float(S2) / D_f, -2.0
    cp, dp = [0.0] * (n + 1), [0.0] * (n + 1)
    cp[0], dp[0] = up[0] / di[0], b[0] / di[0]
    for i in range(1, n + 1):
        den = di[i] - lo[i] * cp[i - 1]
        cp[i] = up[i] / den if i < n else 0.0
        dp[i] = (b[i] - lo[i] * dp[i - 1]) / den
    p = [0.0] * (n + 1)
    p[n] = dp[n]
    for i in range(n - 1, -1, -1):
        p[i] = dp[i] - cp[i] * p[i + 1]
    rv2 = sum((p[i] + p[i + 1]) / 2 * h for i in range(n)) / t_f
    ji2 = D_f * (-3 * p[0] + 4 * p[1] - p[2]) / (2 * h) if S1 is None else float(S1) * p[0]
    jd2 = -D_f * (3 * p[n] - 4 * p[n - 1] + p[n - 2]) / (2 * h) if S2 is None else float(S2) * p[n]
    escala = max(G_f * 2 * a_f, 1e-300)
    ok = (abs(rv2 - float(rv_a)) <= 1e-5 * escala and abs(ji2 - float(j_izq)) <= 1e-5 * escala
          and abs(jd2 - float(j_der)) <= 1e-5 * escala
          and abs(float(rv_a + rs_a) - G_f * 2 * a_f) <= 1e-12 * escala)
    return _res(calc, "p′(x) = Gτ + A e^{x/L} + B e^{−x/L}", out, f"G={g}, a={a}, τ={tau}", tr, ok,
                "diferencias finitas dan las mismas recombinaciones y suman la generación" if ok else "DIFIERE",
                "pares/s", hipotesis=hip)


__all__ += ["calc_barra_iluminada_contactos"]


# ------------------------------------------- potencial de equilibrio con dopado compensado (2026-12-10)
registra(Calculadora(
    "CI-CALC-potencial-equilibrio", "dispositivos",
    "Potencial de equilibrio (respecto al nivel intrínseco) de una región con donadores y aceptores",
    (("Nd", "cm-3"), ("Na", "cm-3"), ("ni", "cm-3"), ("vt", "V"), ("phi_decada", "V")),
    ("n0", "p0", "n0_cm3", "p0_cm3", "phi", "tipo"),
    "n_0, p_0 de la neutralidad con el dopado NETO (compensado); φ = V_T·ln(n_0/n_i) = −V_T·ln(p_0/n_i); con la "
    "regla de década, φ = (V/década)·log10(n_0/n_i)",
    "no degenerado, ionización total, equilibrio térmico",
    "calc_portadores_ionizacion (100 %) da las mismas n_0, p_0 y φ se recalcula desde p_0 (el otro portador)",
    "6.012"))


def calc_potencial_equilibrio(nd: str, na: str, ni: str | None = None, *, vt: str | None = None,
                              phi_decada: str | None = None):
    """φ de una región uniforme. Con donadores y aceptores a la vez manda el dopado NETO: en una región
    con N_a = 2·10¹⁶ y N_d = 10¹⁶ cm⁻³, p_0 ≈ 10¹⁶ y no 2·10¹⁶. ``phi_decada`` («0.06 V»: la regla de
    60 mV/década de 6.012) sustituye a V_T·ln por (V/década)·log10."""
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_portadores_ionizacion
    calc = CALC["CI-CALC-potencial-equilibrio"]
    Nd, Na = _num(nd, "Nd (m⁻³)"), _num(na, "Na (m⁻³)")
    NI = _num(ni, "ni (m⁻³)") if ni is not None else Decimal("1e16")
    if min(Nd, Na) < 0 or NI <= 0:
        raise EntradaInvalida("Nd, Na ≥ 0 y ni > 0")
    if vt is not None and phi_decada is not None:
        raise EntradaInvalida("da vt o phi_decada, no los dos")
    tr = Traza()
    with con_precision():
        if phi_decada is not None:
            k = _q(phi_decada, "V", "V/década") / Decimal(10).ln()
        else:
            k = _q(vt, "V", "kT/q") if vt is not None else VT_300
        if k <= 0:
            raise EntradaInvalida("kT/q (o V/década) > 0")
        neto = Nd - Na
        may = abs(neto) / 2 + (neto * neto / 4 + NI * NI).sqrt()
        mino = NI * NI / may
        n0, p0 = (may, mino) if neto >= 0 else (mino, may)
        phi = k * _ln(n0 / NI)
        out = {"n0": n0, "p0": p0, "n0_cm3": n0 / Decimal("1e6"), "p0_cm3": p0 / Decimal("1e6"), "phi": phi,
               "tipo": "N" if neto > 0 else ("P" if neto < 0 else "intrínseco")}
        tr.anade("neto", "N_d − N_a; n_0 p_0 = n_i²", despues=f"n_0 = {n0}, p_0 = {p0} m⁻³",
                 motivo="los donadores y aceptores se compensan: solo el exceso aporta portadores")
        tr.anade("phi", "φ = k·ln(n_0/n_i)" + (" con k = (V/década)/ln 10" if phi_decada is not None else ""),
                 despues=f"φ = {phi} V", motivo="Boltzmann: φ mide la distancia del nivel de Fermi al intrínseco")
    seg = calc_portadores_ionizacion(f"{Nd} m^-3", f"{Na} m^-3", f"{NI} m^-3", "100 %")
    with con_precision():
        phi2 = -k * _ln(seg.valor["p"] / NI)
        ok = (seg.sello.veredicto == "verificado" and abs(seg.valor["n"] - n0) <= n0 * Decimal("1e-25")
              and abs(phi2 - phi) <= Decimal("1e-25"))
    return _res(calc, "φ = k·ln(n_0/n_i)", out, f"Nd={nd}, Na={na}, ni={ni}", tr, ok,
                "calc_portadores_ionizacion da los mismos portadores y φ desde p_0 coincide" if ok else "DIFIERE", "V",
                hipotesis=("no degenerado", "ionización total"))


__all__ += ["calc_potencial_equilibrio"]


# ------------------------------------- fuente de corriente con JFET: rango de cumplimiento (2026-12-10)
registra(Calculadora(
    "CI-CALC-jfet-fuente-corriente", "dispositivos",
    "Carga de corriente constante con JFET (puerta al extremo de R_S; R_S = 0: puerta al surtidor) en serie "
    "con R y, opcionalmente, un diodo (V_γ, R_f) en directa: corriente y rango de la tensión de entrada "
    "con los límites de V_DS,max y de potencia",
    (("Idss", "A"), ("Vp", "V"), ("R", "Ω"), ("RS", "Ω"), ("Vgamma", "V"), ("Rf", "Ω"), ("VDSmax", "V"),
     ("PJmax", "W"), ("PRmax", "W"), ("PDmax", "W")),
    ("I", "VGS", "VDS_sat", "VDS_lim", "limita", "UE_min", "UE_max", "P_R", "P_D", "P_RS", "P_J_max"),
    "saturación con λ = 0: I = Idss·(1 + V_GS/|Vp|)², V_GS = −I·R_S (R_S = 0 ⇒ I = Idss); "
    "U_E = I·(R + R_f + R_S) + V_γ + V_DS; mínimo en el borde de saturación V_DS = V_GS + |Vp|; máximo con "
    "V_DS,lim = mín(V_DS,max, P_J,max/I)",
    "JFET cuadrático de canal n (magnitudes; el de canal p es el mismo con signos cambiados), λ = 0, sin "
    "ruptura; diodo por tramos en directa (V_γ + R_f·I); R y diodo por debajo de sus potencias máximas",
    "Newton/bisección independiente de la malla serie con el JFET completo (óhmica + saturación) en U_E,min y "
    "justo por debajo: da I y deja de ser constante; I = Idss(1 − I·R_S/|Vp|)² por sustitución", "DE"))


def _jfet_malla_serie(ue, idss, vp, rs, rserie, vg):
    """Corriente de la malla serie (R + diodo + JFET con V_GS = −I·R_S) por bisección en I, con el JFET
    completo: óhmica ``I = Idss·(2(V_GS+Vp)V_DS − V_DS²)/Vp²`` y saturación. Devuelve (I, V_DS)."""
    from decimal import localcontext
    with localcontext() as c:
        c.prec = 60

        def vds_de(i):
            vov = vp - i * rs  # V_GS + |Vp|
            if vov <= 0:
                return None
            isat = idss * vov * vov / (vp * vp)
            if i > isat:
                return None  # el JFET no puede dar esa corriente
            disc = vov * vov - i * vp * vp / idss
            return vov - (disc if disc > 0 else Decimal(0)).sqrt()

        lo, hi = Decimal(0), idss
        for _ in range(400):
            mid = (lo + hi) / 2
            v = vds_de(mid)
            if v is not None and mid * (rserie + rs) + vg + v <= ue:
                lo = mid
            else:
                hi = mid
        return lo, vds_de(lo)


def calc_jfet_fuente_corriente(idss: str, vp: str, r: str = "0 ohm", *, rs: str | None = None,
                               vgamma: str | None = None, rf: str | None = None, vds_max: str | None = None,
                               p_max: str | None = None, p_r_max: str | None = None, p_d_max: str | None = None):
    """``vp`` es |V_P| (> 0). El diodo, si lo hay, se da con ``vgamma`` (y ``rf``, por defecto 0). Sin
    ``vds_max`` ni ``p_max`` no hay límite superior en el modelo (``UE_max`` = None). Si R o el diodo pasan de
    su potencia máxima con la corriente de la fuente, no hay rango: error."""
    from decimal import localcontext
    calc = CALC["CI-CALC-jfet-fuente-corriente"]
    IDSS, VP = _q(idss, "A", "Idss"), abs(_q(vp, "V", "|Vp|"))
    R = _q(r, "ohm", "R")
    RS = _q(rs, "ohm", "R_S") if rs is not None else Decimal(0)
    if rf is not None and vgamma is None:
        raise EntradaInvalida("R_f sin V_γ: el diodo se da con vgamma")
    VG = _q(vgamma, "V", "V_γ") if vgamma is not None else Decimal(0)
    RF = _q(rf, "ohm", "R_f") if rf is not None else Decimal(0)
    VDM = _q(vds_max, "V", "V_DS,max") if vds_max is not None else None
    PJ = _q(p_max, "W", "P_J,max") if p_max is not None else None
    PR = _q(p_r_max, "W", "P_R,max") if p_r_max is not None else None
    PD = _q(p_d_max, "W", "P_D,max") if p_d_max is not None else None
    if IDSS <= 0 or VP <= 0:
        raise EntradaInvalida("Idss > 0 y |Vp| > 0")
    if R < 0 or RS < 0 or RF < 0 or VG < 0:
        raise EntradaInvalida("R, R_S, R_f, V_γ ≥ 0")
    for nombre, x in (("V_DS,max", VDM), ("P_J,max", PJ), ("P_R,max", PR), ("P_D,max", PD)):
        if x is not None and x <= 0:
            raise EntradaInvalida(f"{nombre} > 0")
    tr = Traza()
    with con_precision():
        if RS == 0:
            I = IDSS
            tr.anade("I", "V_GS = 0 ⇒ I = Idss", despues=f"I = {I} A", motivo="puerta unida al surtidor")
        else:
            a = RS * IDSS / VP
            x = ((2 * a + 1) - (4 * a + 1).sqrt()) / (2 * a)  # raíz con I·R_S < |Vp|
            I = IDSS * (1 - x) ** 2
            tr.anade("I", "I = Idss(1 − I·R_S/|Vp|)² (raíz con V_GS > −|Vp|)", despues=f"I = {I} A",
                     motivo="autopolarización: V_GS = −I·R_S")
        VGS = -I * RS if RS else Decimal(0)
        vsat = VGS + VP
        serie = I * (R + RF + RS) + VG
        ue_min = serie + vsat
        tr.anade("UE_min", "U_E,min = I(R + R_f + R_S) + V_γ + (V_GS + |Vp|)", despues=f"U_E,min = {ue_min} V",
                 motivo="por debajo el JFET entra en óhmica y la corriente deja de ser constante")
        P_R, P_D, P_RS = I * I * R, VG * I + I * I * RF, I * I * RS
        for nombre, p, pm in (("R", P_R, PR), ("diodo", P_D, PD)):
            if pm is not None and p > pm:
                raise EntradaInvalida(f"P({nombre}) = {p} W supera su máximo {pm} W: no hay rango de U_E")
        cands = []
        if VDM is not None:
            cands.append((VDM, "V_DS,max"))
        if PJ is not None:
            cands.append((PJ / I, "P_J,max"))
        if cands:
            vlim, limita = min(cands, key=lambda t: t[0])
            if vlim < vsat:
                raise EntradaInvalida(f"V_DS,lim = {vlim} V < V_DS,sat = {vsat} V: el JFET nunca está en saturación "
                                      "dentro de sus límites")
            ue_max = serie + vlim
            tr.anade("UE_max", "U_E,max = I(R + R_f + R_S) + V_γ + mín(V_DS,max, P_J,max/I)",
                     despues=f"U_E,max = {ue_max} V (limita {limita})")
        else:
            vlim, limita, ue_max = None, None, None
        out = {"I": I, "VGS": VGS, "VDS_sat": vsat, "VDS_lim": vlim, "limita": limita, "UE_min": ue_min,
               "UE_max": ue_max, "P_R": P_R, "P_D": P_D, "P_RS": P_RS,
               "P_J_max": I * vlim if vlim is not None else None}
    # segundo camino: malla serie con el JFET completo, resuelta por bisección en U_E,min y un poco por debajo
    with localcontext() as c:
        c.prec = 60
        i1, v1 = _jfet_malla_serie(ue_min, IDSS, VP, RS, R + RF, VG)
        i0, _v0 = _jfet_malla_serie(ue_min - VP / 10, IDSS, VP, RS, R + RF, VG)
        tol = Decimal("1e-25")
        ok = (abs(i1 - I) <= I * tol + Decimal("1e-40") and v1 is not None and abs(v1 - vsat) <= VP * Decimal("1e-12")
              and i0 < I * (1 - Decimal("1e-6"))
              and abs(IDSS * (1 + VGS / VP) ** 2 - I) <= I * tol)
    det = ("la malla serie con el JFET completo da I en U_E,min (borde de saturación) y menos corriente por debajo"
           if ok else "DIFIERE")
    return _res(calc, "I = Idss(1 + V_GS/|Vp|)²; U_E ∈ [serie + V_DS,sat, serie + V_DS,lim]", out,
                f"Idss={idss}, |Vp|={vp}, R={r}, RS={rs}, Vγ={vgamma}, Rf={rf}, VDSmax={vds_max}, PJ={p_max}",
                tr, ok, det, "V", hipotesis=("JFET cuadrático, λ = 0", "diodo por tramos en directa"))


__all__ += ["calc_jfet_fuente_corriente"]
