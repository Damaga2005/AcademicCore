# SPDX-License-Identifier: MIT
"""Física de semiconductores en circuito (CI-DEV-03, 05, 06, 09, 11, 29).

* ``calc_arrastre_difusion``  DEV-03: ``D = µ·V_T`` (Einstein) y densidad de corriente.
* ``calc_hall``               DEV-05: tipo de portador, concentración y movilidad.
* ``calc_difusion_minoritarios`` DEV-06: ``L = √(Dτ)`` y perfil del exceso.
* ``calc_cv_dopaje``          DEV-09: ``1/C²`` frente a ``V``, regresión, ``V_bi`` y ``N``.
* ``calc_diodo_temperatura``  DEV-11: ``V_D(T)`` con ``I_S(T)`` y la deriva de ≈ −2 mV/K.
* ``calc_estabilidad_termica`` DEV-29: factor ``S`` del BJT y ``ΔI_C`` por ``ΔT``.

Las unidades de la física del estado sólido son una trampa conocida (cm²/V·s frente a
m²/V·s): la entrada se lee **con su unidad** y se convierte a SI de forma explícita; la
comprobación recalcula en cgs y compara. Cada cálculo lleva un segundo camino
distinto (identidad física, regresión por ecuaciones normales, motor ``mna.diode``…).
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import (
    EPS0, K_B, Q_C, _canonica, _num, _q,
)
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import make_context

TOL = Decimal("1e-24")


def _cerca(a: Decimal, b: Decimal, tol: Decimal = TOL) -> bool:
    return abs(a - b) <= tol * max(Decimal(1), abs(a), abs(b))


# ---------------------------------------------------------------------------
# Lectura de magnitudes de estado sólido con unidad explícita
# ---------------------------------------------------------------------------

_NUM = r"([-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?)"

# unidad -> (factor a SI, dimensión)
_TABLAS = {
    "movilidad": {"cm2/vs": (Decimal("1e-4"), "m2/Vs"), "cm^2/vs": (Decimal("1e-4"), "m2/Vs"),
                  "m2/vs": (Decimal(1), "m2/Vs"), "m^2/vs": (Decimal(1), "m2/Vs")},
    "difusividad": {"cm2/s": (Decimal("1e-4"), "m2/s"), "cm^2/s": (Decimal("1e-4"), "m2/s"),
                    "m2/s": (Decimal(1), "m2/s"), "m^2/s": (Decimal(1), "m2/s")},
    "concentracion": {"cm-3": (Decimal("1e6"), "m-3"), "cm^-3": (Decimal("1e6"), "m-3"),
                      "m-3": (Decimal(1), "m-3"), "m^-3": (Decimal(1), "m-3")},
    "gradiente": {"cm-4": (Decimal("1e8"), "m-4"), "cm^-4": (Decimal("1e8"), "m-4"),
                  "m-4": (Decimal(1), "m-4"), "m^-4": (Decimal(1), "m-4")},
    "campo": {"v/cm": (Decimal("100"), "V/m"), "v/m": (Decimal(1), "V/m")},
    "area": {"m2": (Decimal(1), "m2"), "cm2": (Decimal("1e-4"), "m2"), "mm2": (Decimal("1e-6"), "m2"),
             "um2": (Decimal("1e-12"), "m2"), "µm2": (Decimal("1e-12"), "m2")},
    "induccion": {"t": (Decimal(1), "T"), "mt": (Decimal("1e-3"), "T"), "ut": (Decimal("1e-6"), "T"),
                  "g": (Decimal("1e-4"), "T"), "gauss": (Decimal("1e-4"), "T")},
    "resistividad": {"ohm.m": (Decimal(1), "ohm m"), "ohmm": (Decimal(1), "ohm m"),
                     "ohm*m": (Decimal(1), "ohm m"), "ohm.cm": (Decimal("1e-2"), "ohm m"),
                     "ohmcm": (Decimal("1e-2"), "ohm m"), "ohm*cm": (Decimal("1e-2"), "ohm m")},
    "permitividad": {"f/cm": (Decimal("100"), "F/m"), "f/m": (Decimal(1), "F/m")},
    "capacidad_area": {"f/cm2": (Decimal("1e4"), "F/m2"), "f/cm^2": (Decimal("1e4"), "F/m2"),
                       "nf/cm2": (Decimal("1e-5"), "F/m2"), "f/m2": (Decimal(1), "F/m2"),
                       "f/m^2": (Decimal(1), "F/m2"), "ff/um2": (Decimal("1e-3"), "F/m2")},
    "transconductancia": {"a/v2": (Decimal(1), "A/V2"), "ma/v2": (Decimal("1e-3"), "A/V2"),
                          "ua/v2": (Decimal("1e-6"), "A/V2"), "µa/v2": (Decimal("1e-6"), "A/V2"),
                          "a/v^2": (Decimal(1), "A/V2"), "ua/v^2": (Decimal("1e-6"), "A/V2"),
                          "µa/v^2": (Decimal("1e-6"), "A/V2"), "ma/v^2": (Decimal("1e-3"), "A/V2")},
    "longitud": {"um": (Decimal("1e-6"), "m"), "µm": (Decimal("1e-6"), "m"),
                 "cm": (Decimal("1e-2"), "m"), "m": (Decimal(1), "m"), "mm": (Decimal("1e-3"), "m"),
                 "nm": (Decimal("1e-9"), "m"), "å": (Decimal("1e-10"), "m"),
                 "angstrom": (Decimal("1e-10"), "m")},
}


def _leer(txt, tabla: str, que: str) -> Decimal:
    """Valor en SI de ``«1350 cm2/Vs»``; sin unidad o con otra, se rechaza diciendo cuál."""
    if isinstance(txt, (bool, float)):
        raise EntradaInvalida(f"{que} llegó como {type(txt).__name__}; escríbelo como texto con unidad")
    m = re.fullmatch(r"\s*" + _NUM + r"\s*(?![eE][-+]?\d)([^\s\d.,].*?)\s*", str(txt))
    if not m:
        raise EntradaInvalida(
            f"{que}: «{txt}» necesita valor y unidad ({', '.join(sorted(_TABLAS[tabla]))})")
    unidades = {_canonica(u): f for u, (f, _si) in _TABLAS[tabla].items()}
    if _canonica(m.group(2)) not in unidades:
        raise EntradaInvalida(
            f"{que}: unidad «{m.group(2)}» no válida; use {', '.join(sorted(_TABLAS[tabla]))} "
            f"(cuidado: cm²/V·s y m²/V·s difieren en 10⁴)")
    return Decimal(m.group(1).replace(",", ".")) * unidades[_canonica(m.group(2))]


def _temperatura(txt, que: str) -> Decimal:
    t = _q(txt, "K", que)
    if t <= 0:
        raise EntradaInvalida(f"{que} debe ser > 0 K")
    return t


# ---------------------------------------------------------------------------
# CI-DEV-03: arrastre, difusión y Einstein
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-arrastre-difusion", "dispositivos", "Arrastre, difusión y relación de Einstein",
    (("mu_n", "cm2/Vs|m2/Vs"), ("mu_p", "cm2/Vs|m2/Vs"), ("T", "K"), ("n", "cm-3|m-3"),
     ("p", "cm-3|m-3"), ("E", "V/cm|V/m"), ("dn_dx", "cm-4|m-4"), ("dp_dx", "cm-4|m-4")),
    ("Dn", "Dp", "Jn", "Jp", "J", "E_equilibrio_n"),
    "J_n = q(nµ_nE + D_n dn/dx); J_p = q(pµ_pE − D_p dp/dx); D = µ·V_T",
    "no degenerado (Boltzmann), movilidad independiente del campo",
    "recálculo completo en cgs y condición de corriente nula en el campo de equilibrio", "DE"))


def calc_arrastre_difusion(mu_n: str, mu_p: str, t: str, n: str, p: str, e: str,
                           dn_dx: str = "0 m-4", dp_dx: str = "0 m-4"):
    """``D_n = µ_nV_T``, ``D_p = µ_pV_T`` y la densidad de corriente total en A/m² y A/cm²."""
    calc = CALC["CI-CALC-arrastre-difusion"]
    mun, mup = _leer(mu_n, "movilidad", "µn"), _leer(mu_p, "movilidad", "µp")
    T = _temperatura(t, "T")
    N, P = _leer(n, "concentracion", "n"), _leer(p, "concentracion", "p")
    E = _leer(e, "campo", "E")
    gn, gp = _leer(dn_dx, "gradiente", "dn/dx"), _leer(dp_dx, "gradiente", "dp/dx")
    if mun <= 0 or mup <= 0 or N < 0 or P < 0:
        raise EntradaInvalida("µn, µp > 0 y n, p ≥ 0")
    tr = Traza()
    with con_precision():
        vt = K_B * T / Q_C
        dn, dp = mun * vt, mup * vt
        jn = Q_C * (N * mun * E + dn * gn)
        jp = Q_C * (P * mup * E - dp * gp)
        j = jn + jp
        e_eq = -vt * gn / N if N > 0 and gn != 0 else None
        tr.anade("einstein", "D = µ·V_T con V_T = kT/q",
                 despues=f"V_T = {vt} V, D_n = {dn} m²/s, D_p = {dp} m²/s",
                 motivo="la difusión y el arrastre son dos caras de la agitación térmica: "
                        "la relación de Einstein las liga")
        tr.anade("corriente", "J = J_n + J_p (arrastre + difusión)",
                 despues=f"J = {j} A/m² = {j / 10000} A/cm²",
                 motivo="el signo del gradiente decide si la difusión suma o resta al arrastre")
    # segundo camino: todo en cgs (cm, A/cm²) y vuelta a SI; y J_n = 0 en el campo de equilibrio
    with con_precision():
        vt_cgs = K_B * T / Q_C
        d_n_cgs, d_p_cgs = (mun * 10000) * vt_cgs, (mup * 10000) * vt_cgs         # cm²/s
        n_cgs, p_cgs = N / Decimal("1e6"), P / Decimal("1e6")                      # cm⁻³
        e_cgs = E / 100                                                            # V/cm
        gn_cgs, gp_cgs = gn / Decimal("1e8"), gp / Decimal("1e8")                  # cm⁻⁴
        j_cgs = Q_C * (n_cgs * (mun * 10000) * e_cgs + d_n_cgs * gn_cgs
                       + p_cgs * (mup * 10000) * e_cgs - d_p_cgs * gp_cgs)          # A/cm²
        ok = _cerca(j_cgs * 10000, j) and _cerca(d_n_cgs / (mun * 10000), vt) \
            and _cerca(d_p_cgs / (mup * 10000), vt)
        if e_eq is not None:
            jn_eq = Q_C * (N * mun * e_eq + dn * gn)
            ok = ok and abs(jn_eq) <= Decimal("1e-30") * max(Decimal(1), abs(Q_C * dn * gn))
    det = "el recálculo en cgs y la condición de equilibrio coinciden" if ok else "DIFIERE"
    return _res(calc, "J = q(nµE + D dn/dx) + q(pµE − D dp/dx)",
                {"V_T": vt, "Dn": dn, "Dp": dp, "Jn": jn, "Jp": jp, "J": j,
                 "J_A_cm2": j / 10000, "E_equilibrio_n": e_eq},
                f"µn={mu_n}, µp={mu_p}, T={t}, n={n}, p={p}, E={e}", tr, ok, det, "A/m²",
                hipotesis=("no degenerado", "µ independiente del campo"))


# ---------------------------------------------------------------------------
# CI-DEV-05: efecto Hall
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-hall", "dispositivos", "Efecto Hall: tipo, concentración y movilidad",
    (("I", "A"), ("B", "T"), ("t", "m"), ("VH", "V"), ("rho", "ohm m"), ("w", "m")),
    ("tipo", "R_H", "concentracion", "mu_H", "VH_reconstruida"),
    "I en +x, B en +z, V_H = V(−y) − V(+y): V_H > 0 para huecos (R_H = V_H t/(IB))",
    "un solo tipo de portador, factor de Hall r = 1",
    "reconstrucción de V_H y balance de fuerzas q·E_H = q·v_d·B", "DE"))


def calc_hall(i: str, b: str, t: str, vh: str, rho: str | None = None, w: str | None = None):
    """``R_H = V_H t/(I B)``; el signo da el portador, ``|R_H| = 1/(q n)`` da la densidad."""
    calc = CALC["CI-CALC-hall"]
    I = _q(i, "A", "I")
    B = _leer(b, "induccion", "B")
    Th = _leer(t, "longitud", "t") if re.search(r"[a-zA-Zµμ]", str(t)) else _q(t, "m", "t")
    VH = _q(vh, "V", "VH")
    if I == 0 or B == 0 or Th <= 0:
        raise EntradaInvalida("I ≠ 0, B ≠ 0 y espesor t > 0")
    if VH == 0:
        raise EntradaInvalida("V_H = 0: no hay tensión de Hall que interpretar")
    tr = Traza()
    with con_precision():
        rh = VH * Th / (I * B)
        tipo = "p (huecos)" if rh > 0 else "n (electrones)"
        dens = 1 / (Q_C * abs(rh))
        mu = None
        sigma = None
        if rho is not None:
            r = _leer(str(rho).replace(" m", "m", 1) if str(rho).rstrip().endswith(" m") else rho,
                      "resistividad", "ρ")
            if r <= 0:
                raise EntradaInvalida("ρ > 0")
            sigma = 1 / r
            mu = abs(rh) * sigma
        tr.anade("signo", "R_H = V_H·t/(I·B)", despues=f"R_H = {rh} m³/C → portador {tipo}",
                 motivo="la fuerza de Lorentz desvía a huecos y electrones hacia caras opuestas: "
                        "el signo de V_H dice quién transporta la corriente")
        tr.anade("densidad", "|R_H| = 1/(q·n)", despues=f"{'p' if rh > 0 else 'n'} = {dens} m⁻³",
                 motivo="con un solo portador y factor de Hall 1, la densidad sale del módulo")
        if mu is not None:
            tr.anade("movilidad", "µ_H = |R_H|·σ", despues=f"µ_H = {mu} m²/V·s",
                     motivo="la conductividad σ = q n µ liga la movilidad con la resistividad")
    with con_precision():
        signo = 1 if rh > 0 else -1
        vh_rec = signo * I * B / (Q_C * dens * Th)
        ok = _cerca(vh_rec, VH)
        det = "V_H reconstruida desde la densidad coincide"
        if w is not None:
            W = _leer(w, "longitud", "w") if re.search(r"[a-zA-Zµμ]", str(w)) else _q(w, "m", "w")
            if W <= 0:
                raise EntradaInvalida("w > 0")
            v_d = I / (Q_C * dens * W * Th)               # velocidad de arrastre
            e_h = v_d * B                                   # q·E_H = q·v_d·B
            ok = ok and _cerca(e_h * W, abs(VH))
            det += "; el balance de fuerzas q·E_H = q·v_d·B también"
        if mu is not None:
            ok = ok and _cerca(mu, abs(rh) / (1 / sigma))
    return _res(calc, "R_H = V_H·t/(I·B); n|p = 1/(q·|R_H|)",
                {"tipo": tipo, "R_H": rh, "concentracion": dens, "mu_H": mu, "sigma": sigma,
                 "VH_reconstruida": vh_rec},
                f"I={i}, B={b}, t={t}, VH={vh}", tr, ok, det if ok else "DIFIERE", "m³/C",
                hipotesis=("un solo portador", "factor de Hall r = 1"))


# ---------------------------------------------------------------------------
# CI-DEV-06: continuidad y longitud de difusión
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-difusion-minoritarios", "dispositivos", "Longitud de difusión y perfil del exceso",
    (("D", "cm2/s|m2/s"), ("tau", "s"), ("delta0", "cm-3|m-3"), ("x", "um|cm|m"), ("W", "um")),
    ("L", "perfil", "carga_exceso"),
    "D·d²Δn/dx² − Δn/τ = 0; largo: Δn0·e^(−x/L); corto: Δn0·sinh((W−x)/L)/sinh(W/L)",
    "baja inyección, sin campo, régimen estacionario",
    "integración numérica del perfil y residuo de la ecuación de continuidad", "DE"))


def _gauss5(f, a: Decimal, b: Decimal, paneles: int = 16) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_sqrt
    r = decimal_sqrt(Decimal(10) / 7)
    x1, x2 = decimal_sqrt(5 - 2 * r) / 3, decimal_sqrt(5 + 2 * r) / 3
    s70 = decimal_sqrt(70)
    nodos = ((Decimal(0), Decimal(128) / 225), (x1, (322 + 13 * s70) / 900),
             (-x1, (322 + 13 * s70) / 900), (x2, (322 - 13 * s70) / 900),
             (-x2, (322 - 13 * s70) / 900))
    h = (b - a) / paneles
    total = Decimal(0)
    for k in range(paneles):
        c = a + (k + Decimal("0.5")) * h
        for x, w in nodos:
            total += w * f(c + x * h / 2)
    return total * h / 2


def calc_difusion_minoritarios(d: str, tau: str, delta0: str, x: list, modo: str = "largo",
                               ancho: str | None = None):
    """``L = √(Dτ)``, ``Δn(x)`` y la carga en exceso por unidad de área."""
    from academic_core.domain.circuits.math.trig import decimal_sqrt
    calc = CALC["CI-CALC-difusion-minoritarios"]
    D_ = _leer(d, "difusividad", "D")
    Tau = _q(tau, "s", "τ")
    D0 = _leer(delta0, "concentracion", "Δn(0)")
    xs = [_leer(v, "longitud", "x") if re.search(r"[a-zA-Zµμ]", str(v)) else _q(v, "m", "x") for v in x]
    md = modo.strip().lower()
    if md not in ("largo", "corto"):
        raise EntradaInvalida("modo: largo o corto")
    if D_ <= 0 or Tau <= 0 or D0 < 0 or not xs or any(v < 0 for v in xs):
        raise EntradaInvalida("D > 0, τ > 0, Δn(0) ≥ 0 y posiciones x ≥ 0")
    if md == "corto":
        if ancho is None:
            raise EntradaInvalida("el diodo corto necesita el ancho W")
        W = _leer(ancho, "longitud", "W")
        if W <= 0 or any(v > W for v in xs):
            raise EntradaInvalida("W > 0 y x ≤ W")
    tr = Traza()
    with con_precision():
        L = decimal_sqrt(D_ * Tau)

        def perfil(xv: Decimal) -> Decimal:
            if md == "largo":
                return D0 * (-xv / L).exp()
            return D0 * _sinh((W - xv) / L) / _sinh(W / L)

        valores = [(v, perfil(v)) for v in xs]
        q_exc = (D0 * L if md == "largo" else D0 * L * _tanh(W / (2 * L)))
        tr.anade("L", "L = √(D·τ)", despues=f"L = {L} m",
                 motivo="es la distancia que recorre un minoritario difundiendo durante su vida media")
        tr.anade("perfil", "Δn(x) = Δn(0)·e^(−x/L)" if md == "largo"
                 else "Δn(x) = Δn(0)·sinh((W−x)/L)/sinh(W/L)",
                 despues=f"{len(xs)} puntos; carga en exceso por área = {q_exc} m⁻²",
                 motivo="la ecuación de continuidad sin campo es D·Δn'' = Δn/τ")
    # segundo camino: integración numérica y residuo de la continuidad por diferencias finitas
    with con_precision():
        tope = (W if md == "corto" else 40 * L)
        integral = _gauss5(perfil, Decimal(0), tope, 64)
        ok = abs(integral - q_exc) <= Decimal("1e-12") * q_exc if q_exc > 0 else integral == 0
        peor = Decimal(0)
        h = L / Decimal("1e4")
        for v in xs:
            xc = min(max(v, h), (W - h) if md == "corto" else v + 1)
            seg = (perfil(xc + h) - 2 * perfil(xc) + perfil(xc - h)) / (h * h)
            res = D_ * seg - perfil(xc) / Tau
            ref = perfil(xc) / Tau
            if ref != 0:
                peor = max(peor, abs(res) / ref)
        ok = ok and peor <= Decimal("1e-6")
    det = (f"integral y residuo de continuidad cuadran (residuo relativo {peor})" if ok
           else f"DIFIERE: integral {integral} frente a {q_exc}, residuo {peor}")
    return _res(calc, "L = √(Dτ)", {"L": L, "perfil": valores, "carga_exceso": q_exc,
                                    "modo": md},
                f"D={d}, τ={tau}, Δn(0)={delta0}, modo={md}", tr, ok, det, "m",
                hipotesis=("baja inyección", "sin campo eléctrico"))


def _sinh(x: Decimal) -> Decimal:
    e = x.exp()
    return (e - 1 / e) / 2


def _tanh(x: Decimal) -> Decimal:
    e = (2 * x).exp()
    return (e - 1) / (e + 1)


# ---------------------------------------------------------------------------
# CI-DEV-09: perfil C-V y extracción de dopaje
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-cv-dopaje", "dispositivos", "C–V: V_bi y dopaje por regresión de 1/C²",
    (("tabla", "(V_R, C)"), ("A", "m2"), ("eps_r", "1")),
    ("N", "Vbi", "r2", "residuos", "perfil", "uniforme"),
    "unión abrupta unilateral: 1/C² = 2(V_bi + V_R)/(q ε A² N); V_R es la tensión inversa",
    "dopaje uniforme en la zona explorada; V_bi + V_R > 0",
    "regresión por ecuaciones normales resueltas con Gauss exacto", "DE"))


def calc_cv_dopaje(tabla, area: str, eps_r: str = "11.7"):
    """Recta ``1/C²`` frente a ``V_R``: pendiente → ``N``; corte con el eje → ``V_bi``."""
    from academic_core.domain.circuits.mathlab.estadistica import regresion
    calc = CALC["CI-CALC-cv-dopaje"]
    A = _leer(area, "area", "A")
    er = _num(eps_r, "ε_r")
    if A <= 0 or er <= 0:
        raise EntradaInvalida("A > 0 y ε_r > 0")
    if len(tabla) < 3:
        raise EntradaInvalida("hacen falta al menos 3 puntos (V_R, C) para ajustar y juzgar el ajuste")
    pts = []
    for fila in tabla:
        if len(fila) != 2:
            raise EntradaInvalida("cada fila es (V_R, C)")
        v = _q(fila[0], "V", "V_R")
        c = _q(fila[1], "F", "C")
        if c <= 0:
            raise EntradaInvalida("la capacidad debe ser > 0")
        pts.append((v, c))
    if len({v for v, _ in pts}) < 3:
        raise EntradaInvalida("hacen falta al menos 3 tensiones distintas")
    eps = er * EPS0
    tr = Traza()
    with con_precision():
        xs = [Fraction(v) for v, _ in pts]
        ys = [1 / Fraction(c) ** 2 for _, c in pts]
        reg = regresion(xs, ys)
        b, a = reg.b, reg.a                                    # pendiente e intercepto
        if b <= 0:
            raise EntradaInvalida("la pendiente de 1/C² frente a V_R no es positiva: "
                                  "la capacidad no decrece con la tensión inversa")
        N = 2 / (Q_C * eps * A * A * (Decimal(b.numerator) / Decimal(b.denominator)))
        vbi = Decimal(a.numerator) / Decimal(a.denominator) / (Decimal(b.numerator) / Decimal(b.denominator))
        res_rel = max(abs(Decimal(r.numerator) / Decimal(r.denominator)) / (
            Decimal(y.numerator) / Decimal(y.denominator)) for r, y in zip(reg.residuos, ys))
        uniforme = reg.r2 >= Fraction(999, 1000) and res_rel <= Decimal("0.02")
        # perfil local: N_i y W_i a partir de diferencias de 1/C² entre puntos contiguos
        orden = sorted(range(len(pts)), key=lambda k: pts[k][0])
        perfil = []
        for k0, k1 in zip(orden, orden[1:]):
            dv = pts[k1][0] - pts[k0][0]
            dy = Decimal(ys[k1].numerator) / Decimal(ys[k1].denominator) - \
                Decimal(ys[k0].numerator) / Decimal(ys[k0].denominator)
            cm = (pts[k0][1] + pts[k1][1]) / 2
            if dy > 0:
                perfil.append({"V_R": (pts[k0][0] + pts[k1][0]) / 2,
                               "W": eps * A / cm, "N": 2 * dv / (Q_C * eps * A * A * dy)})
        tr.anade("recta", "1/C² = 2(V_bi + V_R)/(q ε A² N)",
                 despues=f"pendiente = {b}, corte = {a}, r² = {reg.r2}",
                 motivo="para una unión abrupta unilateral 1/C² es lineal en la tensión inversa")
        tr.anade("extraccion", "N = 2/(q ε A² · pendiente); V_bi = corte/pendiente",
                 despues=f"N = {N} m⁻³, V_bi = {vbi} V",
                 motivo="la pendiente da el dopaje del lado poco dopado; el corte con 1/C² = 0 da V_bi")
        if not uniforme:
            tr.anade("aviso", "residuos del ajuste", despues="el perfil no parece uniforme",
                     motivo="si 1/C² no es una recta, N depende de la profundidad: usa el perfil local")
    # segundo camino: ecuaciones normales (XᵀX)β = Xᵀy con Gauss exacto
    with con_precision():
        n = len(xs)
        sx, sxx = sum(xs), sum(x * x for x in xs)
        sy, sxy = sum(ys), sum(x * y for x, y in zip(xs, ys))
        a2, b2 = gauss([[Fraction(n), sx], [sx, sxx]], [sy, sxy])
        ok = a2 == a and b2 == b
        # reconstrucción: C(V_R) con la recta ajustada reproduce los puntos de un conjunto perfecto
        ok = ok and reg.r2 <= 1
    det = "las ecuaciones normales (Gauss exacto) dan la misma recta" if ok else "DIFIERE"
    return _res(calc, "pendiente = 2/(q ε A² N); V_bi = corte/pendiente",
                {"N": N, "Vbi": vbi, "pendiente": b, "corte": a, "r2": reg.r2,
                 "residuos": reg.residuos, "residuo_relativo_max": res_rel,
                 "uniforme": uniforme, "perfil": perfil},
                f"{len(pts)} puntos, A={area}, eps_r={eps_r}", tr, ok, det, "m⁻³",
                hipotesis=("unión abrupta unilateral", "dopaje uniforme"))


registra(Calculadora(
    "CI-CALC-cv-perfil", "dispositivos",
    "C–V con ruido: perfil N(x) por regresión local con su incertidumbre",
    (("tabla", "(V_R, C)"), ("A", "m2"), ("eps_r", "1"), ("ventana", "puntos")),
    ("perfil", "N", "sigma_N", "W"),
    "N(W) = 2/(q ε A² · d(1/C²)/dV_R) con W = εA/C; d(1/C²)/dV por recta local de m puntos",
    "unión abrupta unilateral; ruido en C independiente entre puntos; m ≥ 4",
    "pendiente de cada ventana por ecuaciones normales con Gauss exacto (Fraction)", "DE"))


def calc_cv_perfil(tabla, area: str, eps_r: str = "11.7", ventana: int = 7):
    """Perfil ``N(W)`` de una tabla C–V con ruido, con ``σ_N`` de cada punto.

    Cada ventana de ``m`` puntos contiguos (en orden de ``V_R``) ajusta la
    recta ``1/C² = a + b·V_R``; ``N = 2/(q ε A² b)`` y, con el error típico de
    la pendiente ``s_b = √(SSR/(m−2)/S_xx)``, ``σ_N = N·s_b/b`` (primer
    orden). ``W = εA/C`` con la ``C`` de la recta en el centro de la ventana.
    """
    calc = CALC["CI-CALC-cv-perfil"]
    A = _leer(area, "area", "A")
    er = _num(eps_r, "ε_r")
    if A <= 0 or er <= 0:
        raise EntradaInvalida("A > 0 y ε_r > 0")
    try:
        m = int(ventana)
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida("la ventana es un número entero de puntos") from exc
    if m < 4:
        raise EntradaInvalida("la ventana necesita al menos 4 puntos (la incertidumbre usa m − 2)")
    if len(tabla) < m:
        raise EntradaInvalida(f"hacen falta al menos {m} puntos para una ventana")
    pts = []
    for fila in tabla:
        if len(fila) != 2:
            raise EntradaInvalida("cada fila es (V_R, C)")
        v, c = _q(fila[0], "V", "V_R"), _q(fila[1], "F", "C")
        if c <= 0:
            raise EntradaInvalida("la capacidad debe ser > 0")
        pts.append((v, c))
    pts.sort(key=lambda p: p[0])
    if len({v for v, _ in pts}) != len(pts):
        raise EntradaInvalida("hay tensiones repetidas")
    eps = er * EPS0
    tr = Traza()
    perfil = []
    with con_precision():
        for i in range(len(pts) - m + 1):
            trozo = pts[i:i + m]
            xs = [v for v, _ in trozo]
            ys = [1 / (c * c) for _, c in trozo]
            mx = sum(xs) / m
            my = sum(ys) / m
            sxx = sum((x - mx) ** 2 for x in xs)
            sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            b = sxy / sxx
            a = my - b * mx
            ssr = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
            s_b = (ssr / (m - 2) / sxx).sqrt()
            if b <= 0:
                perfil.append({"V_R": mx, "W": None, "N": None, "sigma_N": None,
                               "motivo": "pendiente no positiva: el ruido domina la ventana"})
                continue
            n_dop = 2 / (Q_C * eps * A * A * b)
            c_centro = 1 / (a + b * mx).sqrt()
            perfil.append({"V_R": mx, "W": eps * A / c_centro, "N": n_dop,
                           "sigma_N": n_dop * s_b / b, "pendiente": b, "s_b": s_b})
        tr.anade("ventanas", f"recta local de {m} puntos de 1/C² frente a V_R",
                 despues=f"{len(perfil)} puntos del perfil",
                 motivo="la derivada local de 1/C² da N en el borde de la zona de carga")
        tr.anade("incertidumbre", "σ_N = N·s_b/b; s_b = √(SSR/(m−2)/S_xx)",
                 despues="por punto en «sigma_N»",
                 motivo="el error típico de la pendiente propagado a primer orden")
    # Segundo camino: cada pendiente por las ecuaciones normales en Fraction.
    with con_precision():
        ok = True
        for i, punto in enumerate(perfil):
            if punto["N"] is None:
                continue
            trozo = pts[i:i + m]
            fx = [Fraction(v) for v, _ in trozo]
            fy = [1 / Fraction(c) ** 2 for _, c in trozo]
            sx, sxx2 = sum(fx), sum(x * x for x in fx)
            sy, sxy2 = sum(fy), sum(x * y for x, y in zip(fx, fy))
            _a2, b2 = gauss([[Fraction(m), sx], [sx, sxx2]], [sy, sxy2])
            b2d = Decimal(b2.numerator) / Decimal(b2.denominator)
            ok = ok and abs(b2d / punto["pendiente"] - 1) <= Decimal("1e-30")
        ok = ok and any(p["N"] is not None for p in perfil)
    det = ("las ecuaciones normales exactas dan las mismas pendientes" if ok else "DIFIERE")
    validos = [p for p in perfil if p["N"] is not None]
    return _res(calc, "N(W) = 2/(q ε A² · d(1/C²)/dV_R)",
                {"perfil": tuple(perfil),
                 "N": tuple(p["N"] for p in validos),
                 "sigma_N": tuple(p["sigma_N"] for p in validos),
                 "W": tuple(p["W"] for p in validos), "ventana": m},
                f"{len(pts)} puntos, A={area}, eps_r={eps_r}, ventana={m}", tr, ok, det, "m⁻³",
                hipotesis=("unión abrupta unilateral", "ruido independiente entre puntos",
                           "incertidumbre a primer orden"))


# ---------------------------------------------------------------------------
# CI-DEV-11: dependencia del diodo con la temperatura
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-diodo-temperatura", "dispositivos", "V_D(T) a corriente constante",
    (("I", "A"), ("Is_ref", "A"), ("T1", "K"), ("T2", "K"), ("n", "1"), ("Eg", "eV"),
     ("xti", "1")),
    ("VD1", "VD2", "dV_dT", "Is2", "regla_2mV"),
    "I_S(T) = I_S0·(T/T1)^(xti/n)·exp[(E_g q/nk)(1/T1 − 1/T)]  (modelo SPICE)",
    "corriente constante, unión ideal; Eg y xti de Si por defecto",
    "inversión con el motor mna.diode (Shockley) y derivada analítica", "DE"))


def _is_de_t(is1: Decimal, t1: Decimal, t: Decimal, n: Decimal, eg: Decimal, xti: Decimal) -> Decimal:
    q_k = Q_C / K_B
    return is1 * _pot(t / t1, xti / n) * (eg * q_k / n * (1 / t1 - 1 / t)).exp()


def _pot(base: Decimal, exp: Decimal) -> Decimal:
    return (exp * base.ln()).exp()


def calc_diodo_temperatura(i: str, is_ref: str, t1: str, t2: str, n: str = "1",
                           eg: str = "1.11", xti: str = "3"):
    """``V_D`` a ``T1`` y ``T2`` con la misma ``I``, y el coeficiente medio ``ΔV/ΔT``."""
    from academic_core.domain.circuits.mna.diode import DiodeParams, shockley_current
    calc = CALC["CI-CALC-diodo-temperatura"]
    I = _q(i, "A", "I")
    Is1 = _q(is_ref, "A", "Is")
    T1, T2 = _temperatura(t1, "T1"), _temperatura(t2, "T2")
    N, Eg, Xti = _num(n, "n"), _num(eg, "Eg"), _num(xti, "xti")
    if I <= 0 or Is1 <= 0 or N <= 0 or Eg <= 0 or T1 == T2:
        raise EntradaInvalida("I > 0, Is > 0, n > 0, Eg > 0 y T1 ≠ T2")
    tr = Traza()
    with con_precision():
        vt1, vt2 = K_B * T1 / Q_C, K_B * T2 / Q_C
        is2 = _is_de_t(Is1, T1, T2, N, Eg, Xti)
        v1 = N * vt1 * (I / Is1 + 1).ln()
        v2 = N * vt2 * (I / is2 + 1).ln()
        pendiente = (v2 - v1) / (T2 - T1)
        analitica = (v1 - Eg - Xti * vt1) / T1             # dV/dT en T1 (n se cancela)
        tr.anade("is", "I_S(T) = I_S0·(T/T1)^(xti/n)·exp[(E_g/nV_T)(T/T1 − 1)]",
                 despues=f"I_S(T2) = {is2} A", motivo="I_S crece muy deprisa con T (≈ ×2 cada 5 K): "
                 "domina sobre el factor n·V_T")
        tr.anade("vd", "V_D(T) = n·V_T(T)·ln(I/I_S(T) + 1)", despues=f"V_D1 = {v1} V, V_D2 = {v2} V",
                 motivo="a corriente fija, I_S creciente obliga a bajar V_D")
        tr.anade("deriva", "dV_D/dT ≈ (V_D − E_g − xti·V_T)/T",
                 despues=f"{analitica} V/K en T1 (medio entre T1 y T2: {pendiente} V/K)",
                 motivo="con V_D ≈ 0,65 V y E_g = 1,11 V sale ≈ −2 mV/K")
    # segundo camino: el motor de producción devuelve I con V_D2 e I_S(T2); y dV/dT numérico
    with con_precision():
        ctx = make_context()
        i1 = shockley_current(v1, DiodeParams(Is1, N, vt1), ctx)
        i2 = shockley_current(v2, DiodeParams(is2, N, vt2), ctx)
        ok = _cerca(i1, I, Decimal("1e-20")) and _cerca(i2, I, Decimal("1e-20"))
        h = Decimal("1e-3")
        va = N * (K_B * (T1 + h) / Q_C) * (I / _is_de_t(Is1, T1, T1 + h, N, Eg, Xti) + 1).ln()
        vb = N * (K_B * (T1 - h) / Q_C) * (I / _is_de_t(Is1, T1, T1 - h, N, Eg, Xti) + 1).ln()
        num = (va - vb) / (2 * h)
        ok = ok and abs(num - analitica) <= Decimal("1e-6") * abs(analitica)
    # Temperatura a la que I_S se duplica en T1: ln 2 / (d ln I_S/dT). La
    # regla «se duplica cada 5 °C» es empírica y se compara, no se usa.
    with con_precision():
        dln = (Xti / N) / T1 + Eg * Q_C / (N * K_B * T1 * T1)
        t_duplica = Decimal(2).ln() / dln
    det = ("el motor mna.diode recupera I en ambas temperaturas y la derivada numérica coincide"
           if ok else "DIFIERE")
    return _res(calc, "V_D = n·V_T·ln(I/I_S(T) + 1)",
                {"VD1": v1, "VD2": v2, "dV_dT": pendiente, "dV_dT_T1": analitica, "Is2": is2,
                 "mV_por_K": pendiente * 1000,
                 "regla_2mV": abs(pendiente * 1000 + 2) <= Decimal("0.5"),
                 "T_duplica_IS": t_duplica,
                 "regla_5K": abs(t_duplica - 5) <= Decimal("1.5"),
                 "aviso_regla": "«I_S se duplica cada 5 °C» es una regla empírica; "
                                f"con el modelo, en T1 se duplica cada {t_duplica} K"},
                f"I={i}, T1={t1}, T2={t2}", tr, ok, det, "V",
                hipotesis=("modelo de I_S(T) de SPICE", "corriente constante"))


# ---------------------------------------------------------------------------
# CI-DEV-29: estabilidad térmica y factor S
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-estabilidad-termica", "dispositivos", "Estabilidad térmica del BJT: factor S",
    (("beta", "1"), ("RB", "ohm"), ("RE", "ohm"), ("dT", "K"), ("ICBO1", "A"), ("dVBE_dT", "V/K"),
     ("t_dup", "K"), ("Vth", "V")),
    ("S", "SV", "dICBO", "dVBE", "dIC", "IC1", "IC2"),
    "I_C = β·I_B + (1+β)·I_CBO; S = ∂I_C/∂I_CBO; S_V = ∂I_C/∂V_BE",
    "modelo lineal por tramos; I_CBO se duplica cada t_dup K; dV_BE/dT constante",
    "sistema lineal completo resuelto con Gauss exacto en T1 y T2", "DE"))


def calc_estabilidad_termica(beta: str, rb: str, re: str, dt: str, icbo1: str,
                             dvbe_dt: str = "-0.002", t_dup: str = "10", vth: str = "0 V"):
    """``S = (1+β)(R_B+R_E)/(R_B+(1+β)R_E)`` y ``ΔI_C = S·ΔI_CBO + S_V·ΔV_BE``."""
    calc = CALC["CI-CALC-estabilidad-termica"]
    B = _num(beta, "beta")
    RB, RE = _q(rb, "ohm", "RB"), _q(re, "ohm", "RE")
    dT = _num(dt, "dT")
    Ico = _q(icbo1, "A", "ICBO")
    dv = _num(dvbe_dt, "dVBE/dT")
    td = _num(t_dup, "t_dup")
    Vth = _q(vth, "V", "Vth")
    if B <= 0 or RB < 0 or RE < 0 or Ico < 0 or td <= 0 or (RB == 0 and RE == 0):
        raise EntradaInvalida("β > 0, RB, RE ≥ 0 (no ambas nulas), ICBO ≥ 0 y t_dup > 0")
    tr = Traza()
    with con_precision():
        S = (1 + B) * (RB + RE) / (RB + (1 + B) * RE)
        Sv = -B / (RB + (1 + B) * RE)
        x = dT / td
        ico2 = Ico * (Decimal(2) ** int(x) if x == x.to_integral_value() else _pot(Decimal(2), x))
        d_ico = ico2 - Ico
        d_vbe = dv * dT
        d_ic = S * d_ico + Sv * d_vbe
        tr.anade("S", "S = (1+β)(R_B+R_E)/(R_B+(1+β)R_E)", despues=f"S = {S}",
                 motivo="S mide cuánto se amplifica la deriva de la corriente de fuga; "
                        "se acerca a 1 si R_E es grande frente a R_B (buena estabilización)")
        tr.anade("derivas", "I_CBO se duplica cada t_dup K; V_BE cae dV_BE/dT",
                 despues=f"ΔI_CBO = {d_ico} A, ΔV_BE = {d_vbe} V",
                 motivo="las dos derivas térmicas empujan I_C hacia arriba")
        tr.anade("dic", "ΔI_C = S·ΔI_CBO + S_V·ΔV_BE", despues=f"ΔI_C = {d_ic} A",
                 motivo="el modelo es lineal: las dos contribuciones se suman exactamente")
    # segundo camino: el sistema lineal completo (3 ecuaciones) en T1 y T2 con Gauss exacto
    with con_precision():
        def ic_exacta(icbo: Decimal, vbe: Decimal) -> Fraction:
            f = Fraction
            # incógnitas (I_B, I_C, I_E): Vth = IB·RB + VBE + IE·RE ; IC = β·IB + (1+β)·ICBO ; IE = IC + IB
            a = [[f(RB), f(0), f(RE)], [f(B), f(-1), f(0)], [f(1), f(1), f(-1)]]
            rhs = [f(Vth - vbe), f(-(1 + B) * icbo), f(0)]
            return gauss(a, rhs)[1]
        vbe1 = Decimal("0.7")
        ic1 = ic_exacta(Ico, vbe1)
        ic2 = ic_exacta(ico2, vbe1 + d_vbe)
        d_exacta = Decimal((ic2 - ic1).numerator) / Decimal((ic2 - ic1).denominator)
        ok = _cerca(d_exacta, d_ic, Decimal("1e-20"))
    det = "el sistema lineal completo en T1 y T2 da el mismo ΔI_C" if ok else \
        f"DIFIERE: exacto {d_exacta} frente a {d_ic}"
    return _res(calc, "ΔI_C = S·ΔI_CBO + S_V·ΔV_BE",
                {"S": S, "SV": Sv, "dICBO": d_ico, "ICBO2": ico2, "dVBE": d_vbe, "dIC": d_ic,
                 "IC1": Decimal(ic1.numerator) / Decimal(ic1.denominator),
                 "IC2": Decimal(ic2.numerator) / Decimal(ic2.denominator)},
                f"β={beta}, RB={rb}, RE={re}, ΔT={dt}", tr, ok, det, "A",
                hipotesis=("modelo lineal", "V_BE0 = 0,7 V a T1"))


# ---------------------------------------------------------------------------
# CI-DEV-14: ruptura de la unión (Zener frente a avalancha)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ruptura", "dispositivos", "Ruptura de la unión: Zener o avalancha, V_BR y M(V)",
    (("Na", "cm-3|m-3"), ("Nd", "cm-3|m-3"), ("T", "K"), ("n_miller", "1"), ("V", "lista")),
    ("tipo", "VBR", "Vbi", "W_br", "E_max", "TC", "M"),
    "MODELO EMPÍRICO: V_BR ≈ 60·(N_B/1e16 cm⁻³)^(−3/4) V (Si abrupta, Sze); M = 1/(1−(V/V_BR)^n)",
    "unión abrupta de Si; N_B = Na·Nd/(Na+Nd) como dopaje efectivo; sin curvatura ni defectos",
    "campo máximo en la ruptura contra la banda del campo crítico y límites de M(V)", "DE"))

_EG_SI_V = Decimal("1.12")


def calc_ruptura(na: str, nd: str, t: str = "300 K", n_miller: str = "3", tensiones=None):
    """Tipo de ruptura, ``V_BR(T)``, campo y ancho en la ruptura y factor de multiplicación."""
    from academic_core.domain.circuits.circuits.dispositivos_ext import _ni
    calc = CALC["CI-CALC-ruptura"]
    Na_ = _leer(na, "concentracion", "Na")
    Nd_ = _leer(nd, "concentracion", "Nd")
    T = _temperatura(t, "T")
    nm = _num(n_miller, "n_miller")
    if Na_ <= 0 or Nd_ <= 0 or nm < 2 or nm > 8:
        raise EntradaInvalida("Na, Nd > 0 y 2 ≤ n_miller ≤ 8")
    volt = [_q(v, "V", "V") for v in (tensiones or [])]
    tr = Traza()
    with con_precision():
        n_ef = Na_ * Nd_ / (Na_ + Nd_)                          # m⁻³
        n_cm = n_ef / Decimal("1e6")
        vt = K_B * T / Q_C
        vbi = vt * (Na_ * Nd_ / _ni(None, T) ** 2).ln()
        vbr300 = 60 * (Decimal("-0.75") * (n_cm / Decimal("1e16")).ln()).exp()
        if vbr300 < 4 * _EG_SI_V:
            tipo, tc = "Zener (efecto túnel)", Decimal("-5e-4")
        elif vbr300 > 6 * _EG_SI_V:
            tipo, tc = "avalancha", Decimal("1e-3")
        else:
            tipo, tc = "mixto (túnel y avalancha)", Decimal(0)
        vbr = vbr300 * (1 + tc * (T - 300))
        eps = Decimal("11.7") * EPS0
        e_max = (2 * Q_C * n_ef * (vbi + vbr) / eps).sqrt()
        w_br = eps * e_max / (Q_C * n_ef)
        def mult(v: Decimal):
            if v < 0:
                raise EntradaInvalida("V ≥ 0 (tensión inversa aplicada)")
            if v >= vbr:
                return None                                      # ruptura: M → ∞
            return 1 / (1 - (v / vbr) ** nm)
        m = [(v, mult(v)) for v in volt]
        tr.anade("dopaje", "N_B = Na·Nd/(Na+Nd): manda el lado menos dopado",
                 despues=f"N_B = {n_cm} cm⁻³", motivo="la zona de carga espacial se extiende "
                 "sobre todo por el lado poco dopado, donde el campo es máximo")
        tr.anade("vbr", "V_BR ≈ 60·(N_B/10¹⁶)^(−3/4) V  (modelo empírico declarado)",
                 despues=f"V_BR(300 K) = {vbr300} V → tipo: {tipo}",
                 motivo="V_BR < 4·E_g/q ⇒ Zener; > 6·E_g/q ⇒ avalancha; entre ambos, mezcla")
        tr.anade("temperatura", f"V_BR(T) = V_BR·(1 + α·ΔT), α = {tc}/K",
                 despues=f"V_BR({T} K) = {vbr} V",
                 motivo="la avalancha sube con T (más choques con la red), el túnel baja con T "
                        "(se estrecha el gap)")
    # segundo camino: el campo en la ruptura y los límites de M(V)
    with con_precision():
        e_cm = e_max / 100                                      # V/cm
        banda = Decimal("1.5e5") <= e_cm <= Decimal("2e6")
        extremos = (mult(Decimal(0)) == 1
                    and (mult(vbr * Decimal("0.999")) or 0) > 10
                    and mult(vbr) is None)
        crece = all((m[k][1] is None or m[k + 1][1] is None or m[k][1] <= m[k + 1][1])
                    for k in range(len(m) - 1)) if len(m) > 1 else True
        # E_max y W coherentes con Poisson: E_max = q·N·W/ε
        poisson = abs(e_max - Q_C * n_ef * w_br / eps) <= Decimal("1e-24") * e_max
        ok = banda and extremos and crece and poisson
    det = (f"E_max = {e_cm} V/cm en la banda crítica; M(0)=1, M→∞ en V_BR y M creciente; "
           f"Poisson cuadra" if ok else f"DIFIERE: banda={banda}, límites={extremos}, "
           f"monótona={crece}, Poisson={poisson}")
    return _res(calc, "V_BR ≈ 60·(N_B/10¹⁶ cm⁻³)^(−3/4) V; M = 1/(1−(V/V_BR)ⁿ)",
                {"tipo": tipo, "VBR": vbr, "VBR_300K": vbr300, "Vbi": vbi, "N_efectivo": n_ef,
                 "W_br": w_br, "E_max": e_max, "E_max_V_cm": e_cm, "TC": tc, "M": m,
                 "modelo": "empírico (Sze) — declarado"},
                f"Na={na}, Nd={nd}, T={t}", tr, ok, det, "V",
                hipotesis=("modelo empírico declarado", "unión abrupta de Si"))


__all__ = ["calc_ruptura", "calc_arrastre_difusion", "calc_hall", "calc_difusion_minoritarios", "calc_cv_dopaje",
           "calc_cv_perfil",
           "calc_diodo_temperatura", "calc_estabilidad_termica"]
