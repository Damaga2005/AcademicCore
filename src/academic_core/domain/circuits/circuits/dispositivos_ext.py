# SPDX-License-Identifier: MIT
"""Dispositivos: lo que faltaba tras la auditoría de la matriz (CI-DEV y CI-AC).

* ``calc_union_pn``            DEV-07/08: ``V_bi``, ``W``, ``x_n``, ``x_p``, ``E_max`` y ``C_j(V)``.
* ``calc_temperatura_intrinseca`` DEV-02: ``n_i(T)`` y la temperatura en que ``n_i = N_d``.
* ``calc_resistencia_barra``   DEV-04: ``µ(N)``, ``σ`` y ``R`` por dos vías.
* ``calc_is_diodo``            DEV-10: ``I_S`` desde la física (diodo largo o corto).
* ``calc_capacidad_difusion``  DEV-12: ``Q``, ``r_d`` y ``C_d = τ_F/r_d``.
* ``calc_zener_peor_caso``     DEV-19: ``R_s`` de diseño y las cuatro esquinas.
* ``calc_led_serie``           DEV-21: ``R`` serie, potencias e ``I_F`` real.
* ``calc_umbral_mos``          DEV-30: ``φ_F``, ``C_ox``, ``γ`` y ``V_T(V_SB)``.
* ``calc_mos_q_rs``            DEV-32 / AC-04: autopolarización con la raíz espuria descartada.
* ``calc_mos_ron``             DEV-33: ``R_on`` del MOS en tríodo.
* ``calc_mos_subumbral``       §9.5.2 (opc.): inversión débil, ``S`` y ``g_m/I_D``.
* ``calc_mos_gmb``             DEV-35: ``g_m`` y ``g_mb`` con efecto cuerpo.
* ``calc_mos_diseno``          AC-05: divisor de puerta para un ``V_GSQ`` dado.
* ``calc_linealizacion``       AC-01: ``g`` en ``Q`` y margen de validez del modelo lineal.

Cada cálculo lleva un segundo camino distinto (identidad física, derivada numérica,
motor de producción ``mna``…). Los modelos empíricos se declaran como tales.
"""

from __future__ import annotations

import re
from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import (
    EPS0, K_B, NI_SI_300, Q_C, _num, _q, _triodo_con_rs,
)
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.semiconductores import (
    _cerca, _leer, _temperatura,
)
from academic_core.domain.circuits.math.trig import decimal_sqrt, make_context

NI_CM3 = Decimal("1.5e10")
EG_SI = Decimal("1.12")
EPS_SI, EPS_OX = Decimal("11.7"), Decimal("3.9")


def _ni(txt, t: Decimal = Decimal(300)) -> Decimal:
    """``n_i`` dada, o la del silicio a la temperatura ``t`` (hasta 2026-12-23, la de 300 K a cualquiera)."""
    if txt is not None:
        return _leer(txt, "concentracion", "ni")
    if t == 300:
        return NI_SI_300
    with con_precision():
        return _ni_t(NI_SI_300, Decimal(300), t, EG_SI, False)


_PREF = {"k": Decimal("1e3"), "m": Decimal("1e-3"), "u": Decimal("1e-6"), "µ": Decimal("1e-6"),
         "n": Decimal("1e-9")}


def _kfac(txt, que: str) -> Decimal:
    """Transconductancia en A/V²: número plano, con prefijo SI opcional («0.5m») y/o «A/V2»."""
    t = re.sub(r"A/V(²|\^?2)", "", str(txt)).replace(" ", "").replace("\u03bc", "\u00b5")
    f = Decimal(1)
    if t and t[-1] in _PREF:
        f, t = _PREF[t[-1]], t[:-1]
    return _num(t, que) * f


def _positivo(valor: Decimal, que: str) -> Decimal:
    if valor <= 0:
        raise EntradaInvalida(f"{que} debe ser > 0")
    return valor


# ---------------------------------------------------------------------------
# DEV-07 / DEV-08: unión PN abrupta
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-union-pn", "dispositivos", "Unión PN abrupta: V_bi, W, x_n, x_p, E_max y C_j",
    (("Na", "cm-3|m-3"), ("Nd", "cm-3|m-3"), ("V", "V"), ("A", "cm2|m2"), ("ni", "cm-3|m-3")),
    ("Vbi", "W", "xn", "xp", "Emax", "Cj", "unilateral"),
    "V_bi = V_T ln(NaNd/ni²); W = √(2ε(V_bi−V)(1/Na+1/Nd)/q); x_n = W·Na/(Na+Nd)",
    "unión abrupta, V < V_bi, aproximación de vaciamiento",
    "E_max = 2(V_bi−V)/W, balance de carga q·Na·x_p = q·Nd·x_n y C–V invertido → N", "DE"))


def calc_union_pn(na: str, nd: str, v: str = "0 V", area: str = "1e-6 m2",
                  ni: str | None = None, eps_r: str = "11.7", t: str = "300 K"):
    """Todo lo de la unión en un punto de polarización (``V`` positiva = directa)."""
    calc = CALC["CI-CALC-union-pn"]
    NA, ND = _leer(na, "concentracion", "Na"), _leer(nd, "concentracion", "Nd")
    A = _leer(area, "area", "A")
    V = _q(v, "V", "V")
    T = _temperatura(t, "T")
    NI = _ni(ni, T)
    er = _num(eps_r, "ε_r")
    if min(NA, ND, A, NI, er) <= 0:
        raise EntradaInvalida("Na, Nd, A, ni y ε_r deben ser > 0")
    tr = Traza()
    with con_precision():
        vt = K_B * T / Q_C
        vbi = vt * (NA * ND / (NI * NI)).ln()
        if V >= vbi:
            raise EntradaInvalida(f"V = {V} V ≥ V_bi = {vbi} V: el vaciamiento no vale en directa fuerte")
        eps = er * EPS0
        w = decimal_sqrt(2 * eps * (vbi - V) * (1 / NA + 1 / ND) / Q_C)
        xn, xp = w * NA / (NA + ND), w * ND / (NA + ND)
        emax = Q_C * ND * xn / eps
        cj = eps * A / w
        razon = max(NA, ND) / min(NA, ND)
        unilateral = razon > 10
        lado = "p⁺n (la zona n manda)" if NA > ND else "n⁺p (la zona p manda)"
        tr.anade("vbi", "V_bi = V_T·ln(Na·Nd/n_i²)", despues=f"V_bi = {vbi} V",
                 motivo="es la tensión que equilibra difusión y arrastre en equilibrio")
        tr.anade("ancho", "W = √(2ε(V_bi−V)/q·(1/Na+1/Nd)); x_n = W·Na/(Na+Nd)",
                 despues=f"W = {w} m, x_n = {xn} m, x_p = {xp} m",
                 motivo="la carga positiva y negativa del vaciamiento se igualan: la zona penetra más "
                        "en el lado menos dopado")
        tr.anade("campo", "E_max = q·Nd·x_n/ε = 2(V_bi−V)/W", despues=f"E_max = {emax} V/m",
                 motivo="el campo es triangular: su área es V_bi − V")
        tr.anade("unilateral", f"Na/Nd o Nd/Na = {razon}",
                 despues=("unión unilateral: " + lado) if unilateral else "no es unilateral",
                 motivo="con una razón de dopajes > 10 la zona penetra casi toda en el lado poco dopado")
    # segundo camino: E_max por el área del triángulo, balance de carga y C–V invertido
    with con_precision():
        ok_e = _cerca(emax, 2 * (vbi - V) / w, Decimal("1e-24"))
        ok_q = _cerca(NA * xp, ND * xn, Decimal("1e-24"))
        # N(x) invertido: dos tensiones próximas dan N = 2/(q ε A² d(1/C²)/dV) = Na·Nd/(Na+Nd)
        h = Decimal("1e-6")
        def c_de(vv):
            return eps * A / decimal_sqrt(2 * eps * (vbi - vv) * (1 / NA + 1 / ND) / Q_C)
        d = (1 / c_de(V + h) ** 2 - 1 / c_de(V - h) ** 2) / (2 * h)
        n_inv = -2 / (Q_C * eps * A * A * d)
        ok_n = _cerca(n_inv, NA * ND / (NA + ND), Decimal("1e-9"))
    ok = ok_e and ok_q and ok_n
    det = ("E_max, balance de carga y N(x) invertido (N = Na·Nd/(Na+Nd)) cuadran" if ok else
           f"DIFIERE: E={ok_e}, Q={ok_q}, N(x)={ok_n}")
    return _res(calc, "W = √(2ε(V_bi−V)(1/Na+1/Nd)/q)",
                {"Vbi": vbi, "W": w, "xn": xn, "xp": xp, "Emax": emax, "Emax_V_cm": emax / 100,
                 "Cj": cj, "unilateral": unilateral, "razon_dopajes": razon, "N_invertido": n_inv},
                f"Na={na}, Nd={nd}, V={v}, A={area}", tr, ok, det, "m",
                hipotesis=("unión abrupta", "vaciamiento total"))


# ---------------------------------------------------------------------------
# DEV-02: n_i(T) y temperatura de intrínseco
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ni-temperatura", "dispositivos", "n_i(T) y temperatura de intrínseco",
    (("T1", "K"), ("T2", "K"), ("Eg", "eV"), ("Nd", "cm-3|m-3")),
    ("ni1", "ni2", "razon", "T_intrinseco", "dobla_cada"),
    "n_i ∝ T^(3/2)·exp(−E_g/2kT); trampa: E_g(T) de Varshni frente a E_g constante",
    "silicio; n_i(300 K) = 1,5·10¹⁰ cm⁻³ (valor de la biblioteca)",
    "integración de d ln n_i/dT (práctica) frente a la razón directa", "DE"))

_VARSHNI = (Decimal("1.17"), Decimal("4.73e-4"), Decimal("636"))      # Eg0, α, β (Si)


def _eg_varshni(t: Decimal) -> Decimal:
    e0, a, b = _VARSHNI
    return e0 - a * t * t / (t + b)


def _ni_t(ni1, t1, t, eg, varshni):
    """n_i(T) a partir de n_i(T1); con Varshni, ``E_g`` cambia con la temperatura."""
    q_k = Q_C / K_B
    if not varshni:
        return ni1 * (t / t1) ** Decimal("1.5") * (-(eg * q_k / 2) * (1 / t - 1 / t1)).exp()
    return ni1 * (t / t1) ** Decimal("1.5") * (-(_eg_varshni(t) * q_k / (2 * t))
                                               + (_eg_varshni(t1) * q_k / (2 * t1))).exp()


def calc_temperatura_intrinseca(t1: str = "300 K", t2: str = "400 K", eg: str = "1.12",
                                nd: str | None = None, varshni: bool = False):
    """``n_i(T2)``, su razón con ``n_i(T1)`` y la temperatura a la que ``n_i = N_d``."""
    calc = CALC["CI-CALC-ni-temperatura"]
    T1, T2 = _temperatura(t1, "T1"), _temperatura(t2, "T2")
    Eg = _num(eg, "Eg")
    ND = _leer(nd, "concentracion", "Nd") if nd is not None else None
    if Eg <= 0 or T1 == T2:
        raise EntradaInvalida("Eg > 0 y T1 ≠ T2")
    ni1 = NI_SI_300 if T1 == 300 else None
    tr = Traza()
    with con_precision():
        base = NI_SI_300                                         # n_i(300 K) en m⁻³
        ni_t1 = _ni_t(base, Decimal(300), T1, Eg, varshni)
        ni_t2 = _ni_t(base, Decimal(300), T2, Eg, varshni)
        razon = ni_t2 / ni_t1
        dln = lambda t: Decimal("1.5") / t + (Eg * Q_C / K_B) / (2 * t * t)         # d ln n_i/dT
        dobla = Decimal(2).ln() / dln((T1 + T2) / 2)
        t_int = None
        if ND is not None:
            if ND <= ni_t1:
                t_int = T1
            else:
                lo, hi = T1, Decimal(3000)
                if _ni_t(base, Decimal(300), hi, Eg, varshni) < ND:
                    raise EntradaInvalida("ni no llega a Nd ni a 3000 K: el modelo deja de valer")
                for _ in range(160):
                    mid = (lo + hi) / 2
                    if _ni_t(base, Decimal(300), mid, Eg, varshni) < ND:
                        lo = mid
                    else:
                        hi = mid
                t_int = (lo + hi) / 2
        tr.anade("ni", "n_i(T) = n_i(T₁)·(T/T₁)^(3/2)·exp[−(E_g/2k)(1/T − 1/T₁)]",
                 despues=f"n_i({T1} K) = {ni_t1} m⁻³, n_i({T2} K) = {ni_t2} m⁻³ (razón {razon})",
                 motivo="n_i² ∝ N_cN_v·e^(−E_g/kT) crece exponencialmente con T")
        if t_int is not None:
            tr.anade("intrinseco", "n_i(T) = N_d", despues=f"T = {t_int} K",
                     motivo="por encima de esa temperatura el dopaje deja de mandar: el silicio se "
                            "comporta como intrínseco")
        if varshni:
            tr.anade("trampa", "E_g(T) de Varshni", despues=f"E_g({T2} K) = {_eg_varshni(T2)} eV",
                     motivo="E_g baja con la temperatura: ignorarlo subestima n_i")
    # segundo camino: ln(razón) = ∫ d ln n_i/dT (Gauss–Legendre) en la forma práctica
    with con_precision():
        if not varshni:
            from academic_core.domain.circuits.circuits.semiconductores import _gauss5
            integral = _gauss5(dln, T1, T2, 16)
            ok = abs(integral - razon.ln()) <= Decimal("1e-20") * max(Decimal(1), abs(integral))
        else:
            ok = razon > 1 if T2 > T1 else razon < 1
        if t_int is not None and ND is not None and t_int != T1:
            ok = ok and abs(_ni_t(base, Decimal(300), t_int, Eg, varshni) - ND) <= Decimal("1e-20") * ND
    det = ("∫ d ln n_i/dT reproduce la razón y n_i(T*) = N_d" if ok else "DIFIERE")
    return _res(calc, "n_i ∝ T^(3/2)·exp(−E_g/2kT)",
                {"ni1": ni_t1, "ni2": ni_t2, "razon": razon, "T_intrinseco": t_int,
                 "dobla_cada": dobla, "ni1_cm3": ni_t1 / Decimal("1e6"),
                 "ni2_cm3": ni_t2 / Decimal("1e6"), "varshni": varshni},
                f"T1={t1}, T2={t2}, Eg={eg}", tr, ok, det, "m⁻³",
                hipotesis=("silicio", "E_g constante" if not varshni else "E_g de Varshni"))


# ---------------------------------------------------------------------------
# DEV-04: resistividad y resistencia de barra
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-resistencia-barra", "dispositivos", "Resistividad y resistencia de una barra de Si",
    (("N", "cm-3|m-3"), ("tipo", "n|p"), ("L", "length"), ("W", "length"), ("t", "length")),
    ("mu", "sigma", "rho", "R", "R_cuadrado", "cuadrados"),
    "µ(N) de Caughey–Thomas (EMPÍRICO, 300 K); σ = q(nµ_n + pµ_p); R = ρL/(W·t) = R□·(L/W)",
    "Si a 300 K; ionización total; n,p por neutralidad de carga",
    "R por dos vías (ρL/A y R□·cuadrados) y np = n_i²", "DE"))

# (µmin, µmax, N_ref cm⁻³, α) para electrones y huecos, Si 300 K (Caughey–Thomas / Arora)
_CT = {"n": (Decimal("68.5"), Decimal("1414"), Decimal("9.2e16"), Decimal("0.711")),
       "p": (Decimal("44.9"), Decimal("470.5"), Decimal("2.23e17"), Decimal("0.719"))}


def _mu(tipo: str, n_cm3: Decimal) -> Decimal:
    """Movilidad en cm²/V·s (Si)."""
    mn, mx, nref, a = _CT[tipo]
    potencia = (a * (n_cm3 / nref).ln()).exp() if n_cm3 > 0 else Decimal(0)
    return mn + (mx - mn) / (1 + potencia)


#: µ(N) a 300 K por material y portador: (modelo, parámetros, fuente).
#: - «ct»: Caughey–Thomas µ_mín + (µ_máx − µ_mín)/(1 + (N/N_ref)^α).
#: - «hilsum»: µ_0/(1 + N/N_ref)^½ (Hilsum, Electron. Lett. 10, 1974).
#: Huecos del Ge: el modelo de Philips (Klaassen) ajustado por Bradley, con
#: 1/µ = 1/µ_máx + 1/µ_A; a 300 K, sin compensar y para el mayoritario
#: (N_sc = N_sc,eff = n + p = N), se reduce exactamente a Caughey–Thomas.
MOVILIDAD = {
    ("Si", "n"): ("ct", _CT["n"], "Caughey–Thomas / Arora (Si, 300 K)"),
    ("Si", "p"): ("ct", _CT["p"], "Caughey–Thomas / Arora (Si, 300 K)"),
    ("GaAs", "n"): ("ct", (Decimal("500"), Decimal("9400"), Decimal("6.0e16"),
                           Decimal("0.394")),
                    "Sotoodeh, Khalid, Rezazadeh, J. Appl. Phys. 87, 2890 (2000)"),
    ("GaAs", "p"): ("ct", (Decimal("20"), Decimal("491.5"), Decimal("1.48e17"),
                           Decimal("0.38")),
                    "Sotoodeh, Khalid, Rezazadeh, J. Appl. Phys. 87, 2890 (2000)"),
    ("Ge", "n"): ("hilsum", (Decimal("3900"), Decimal("1e17")),
                  "Hilsum, Electron. Lett. 10, 259 (1974), vía Ioffe NSM"),
    ("Ge", "p"): ("ct", (Decimal("100"), Decimal("2100"), Decimal("4e17"), Decimal("0.55")),
                  "Bradley, tesis Newcastle (2020), tabla 3.2 (Philips a 300 K); "
                  "mismo grupo que IEEE TED 67, 4099 (2020)"),
}


#: Dependencia en T del Ge (Bradley 2020, ecs. 3.52–3.55 y tabla 3.2):
#: (µ_mín, µ_máx, N_ref cm⁻³, α, θ) e intervalo de validez de la tesis
#: («from room temperature down to 20 K», §3.4.3). Electrones: la tabla da
#: µ_máx = 3900 y el texto 3500; se toma la tabla porque la fig. 3.8(a) de la
#: tesis vale 3945 a 298 K con 1,4·10¹⁴ cm⁻³ (con 3500 queda un 12–14 % por
#: debajo cerca de 300 K) y coincide con el µ0 de Hilsum de la tabla de 300 K.
GE_BRADLEY = {
    "p": (Decimal("100"), Decimal("2100"), Decimal("4e17"), Decimal("0.55"), Decimal("2")),
    "n": (Decimal("100"), Decimal("3900"), Decimal("3e17"), Decimal("0.55"), Decimal("1.65")),
}
GE_P_THETA = GE_BRADLEY["p"][4]
GE_P_T_MIN, GE_P_T_MAX = Decimal(20), Decimal(300)
#: Por debajo de esta T la ionización total no vale en el Ge dopado: en la
#: fig. 3.1 de la misma tesis (digitalizada) la fracción ionizada es 0,97 a
#: 150 K y 0,88 a 100 K (huecos, 2,4·10¹⁶ cm⁻³), 0,988 y 0,918 (electrones,
#: 7,5·10¹⁵ cm⁻³), y ~0,3 a 30 K. N_sc del modelo es la concentración
#: **ionizada**; por debajo, quien llama tiene que darla.
GE_P_T_IONIZACION = Decimal(150)


def _philips_ge(portador: str, n: Decimal, t: Decimal) -> Decimal:
    """Philips (Klaassen) con los parámetros de Bradley para el Ge:
    1/µ = 1/µ_L + 1/µ_A, µ_L = µ_máx·(T/300)^−θ,
    µ_A = µ_N·(N_ref/N)^α + µ_c (mayoritario sin compensar, ionización total:
    N_sc = N_sc,eff = n + p = N), µ_N = µ_máx²/(µ_máx − µ_mín)·(T/300)^(3α − 1,5),
    µ_c = µ_máx·µ_mín/(µ_máx − µ_mín)·(300/T)^0,5."""
    mn, mx, nref, a, theta = GE_BRADLEY[portador]
    r = t / 300
    mu_l = mx * (-theta * r.ln()).exp()
    if n == 0:
        return mu_l
    mu_n = mx * mx / (mx - mn) * ((3 * a - Decimal("1.5")) * r.ln()).exp()
    mu_c = mx * mn / (mx - mn) / decimal_sqrt(r)
    mu_a = mu_n * (a * (nref / n).ln()).exp() + mu_c
    return 1 / (1 / mu_l + 1 / mu_a)


def _philips_ge_p(n: Decimal, t: Decimal) -> Decimal:
    return _philips_ge("p", n, t)


def movilidad(material: str, portador: str, n_cm3, temperatura=None, *,
              ionizada: bool = False) -> tuple:
    """``(µ cm²/V·s, modelo, fuente)``.

    Sin `temperatura` es la µ(N) de 300 K de `MOVILIDAD`. Con `temperatura`
    solo hay modelo para el Ge (Bradley 2020, 20–300 K, electrones y huecos),
    y se usa ese modelo también a 300 K: para huecos coincide con la tabla;
    para electrones no (la tabla es Hilsum; la diferencia se declara). En el
    resto falla cerrado: los ajustes de la tabla son de 300 K.
    `n_cm3` es la concentración de impurezas **ionizadas**. Por debajo de
    `GE_P_T_IONIZACION` no se toma la total por ella: hay que pasar
    `ionizada=True` (la congelación no se modela aquí)."""
    clave = (material, portador)
    if clave not in MOVILIDAD:
        raise EntradaInvalida(
            f"sin modelo de movilidad para {material} ({portador}); "
            f"hay: {', '.join(f'{m} {q}' for m, q in sorted(MOVILIDAD))}")
    modelo, par, fuente = MOVILIDAD[clave]
    n = Decimal(n_cm3)
    if n < 0:
        raise EntradaInvalida("la concentración de impurezas no puede ser negativa")
    if temperatura is not None:
        t = Decimal(temperatura)
        if material != "Ge":
            if t == 300:
                temperatura = None          # la ley de la tabla ya es la de 300 K
            else:
                raise EntradaInvalida(
                    f"µ(N) de {material} ({portador}) solo a 300 K: el ajuste de la fuente "
                    f"({fuente}) no tiene dependencia en T")
    if temperatura is not None:
        if not (GE_P_T_MIN <= t <= GE_P_T_MAX):
            raise EntradaInvalida(
                f"µ(N, T) del Ge solo entre {GE_P_T_MIN} y {GE_P_T_MAX} K "
                f"(intervalo de la tesis de Bradley)")
        if t < GE_P_T_IONIZACION and n > 0 and not ionizada:
            raise EntradaInvalida(
                f"por debajo de {GE_P_T_IONIZACION} K la ionización del Ge no es total: "
                f"pasa la concentración ionizada (N_A⁻ o N_D⁺) e indica ionizada=True")
        theta = GE_BRADLEY[portador][4]
        with con_precision():
            return (_philips_ge(portador, n, t), "philips",
                    f"Bradley, tesis Newcastle (2020), ecs. 3.52–3.55 y tabla 3.2 (θ = {theta})")
    with con_precision():
        if modelo == "ct":
            mn, mx, nref, a = par
            potencia = (a * (n / nref).ln()).exp() if n > 0 else Decimal(0)
            return mn + (mx - mn) / (1 + potencia), modelo, fuente
        mu0, nref = par
        return mu0 / decimal_sqrt(1 + n / nref), modelo, fuente


def calc_resistencia_barra(dopaje: str, tipo: str, largo: str, ancho: str, espesor: str,
                           material: str = "Si", temperatura: str | None = None,
                           ionizada: bool = False):
    """``ρ``, ``R`` y ``R□`` de una barra de dopaje uniforme (Si, Ge o GaAs).

    Con `temperatura` (solo Ge, 20–300 K): µ de Bradley para los dos
    portadores y n_i(T) del modelo «práctica» con E_g de Varshni; `dopaje` es
    la concentración ionizada (por debajo de 150 K hay que indicar
    `ionizada=True`)."""
    calc = CALC["CI-CALC-resistencia-barra"]
    tp = tipo.strip().lower()
    if tp not in ("n", "p"):
        raise EntradaInvalida("tipo: n o p")
    if temperatura is not None and material != "Ge":
        raise EntradaInvalida("la barra con temperatura solo para Ge (µ de Bradley 2020)")
    if material != "Si":
        return _resistencia_material(calc, dopaje, tp, largo, ancho, espesor, material,
                                     temperatura, ionizada)
    N = _leer(dopaje, "concentracion", "dopaje")
    L, W, Th = (_leer(x, "longitud", n) for x, n in ((largo, "L"), (ancho, "W"), (espesor, "t")))
    if min(N, L, W, Th) <= 0:
        raise EntradaInvalida("dopaje, L, W y t deben ser > 0")
    tr = Traza()
    with con_precision():
        ni = NI_SI_300
        ext = N / 2 + decimal_sqrt(N * N / 4 + ni * ni)         # portador mayoritario (m⁻³)
        mino = ni * ni / ext
        n_e, p_h = (ext, mino) if tp == "n" else (mino, ext)
        # µ(N) depende de las impurezas ionizadas (N), no de la concentración
        # de cada portador: con la de los minoritarios salía µ_máx.
        mu_n = _mu("n", N / Decimal("1e6")) * Decimal("1e-4")       # m²/V·s
        mu_p = _mu("p", N / Decimal("1e6")) * Decimal("1e-4")
        sigma = Q_C * (n_e * mu_n + p_h * mu_p)
        rho = 1 / sigma
        r = rho * L / (W * Th)
        r_cuad = rho / Th
        cuadrados = L / W
        tr.anade("neutralidad", "n o p mayoritario = N/2 + √(N²/4 + n_i²)",
                 despues=f"mayoritarios = {ext} m⁻³, minoritarios = {mino} m⁻³",
                 motivo="la neutralidad de carga y n·p = n_i² fijan los dos portadores")
        tr.anade("movilidad", "µ(N) = µ_mín + (µ_máx − µ_mín)/(1 + (N/N_ref)^α)",
                 despues=f"µ_n = {mu_n} m²/V·s, µ_p = {mu_p} m²/V·s",
                 motivo="la movilidad cae con el dopaje por la dispersión por impurezas (modelo empírico)")
        tr.anade("resistencia", "R = ρ·L/(W·t) = R□·(L/W)",
                 despues=f"ρ = {rho} Ω·m, R□ = {r_cuad} Ω, {cuadrados} cuadrados, R = {r} Ω",
                 motivo="una barra de L/W cuadrados de resistencia de lámina R□ en serie")
    with con_precision():
        ok = (_cerca(r, r_cuad * cuadrados, Decimal("1e-24"))
              and _cerca(n_e * p_h, ni * ni, Decimal("1e-20"))
              and abs(sigma - Q_C * (ext * (mu_n if tp == "n" else mu_p)
                                     + mino * (mu_p if tp == "n" else mu_n))) <= Decimal("1e-24") * sigma
              and _mu("n", Decimal(0)) == _CT["n"][1] and _mu("p", Decimal("1e30")) < _CT["p"][0] * Decimal("1.0001"))
    det = "R = ρL/A = R□·cuadrados, n·p = n_i² y los límites de µ(N) cuadran" if ok else "DIFIERE"
    return _res(calc, "R = ρ·L/(W·t)",
                {"mu_n": mu_n, "mu_p": mu_p, "mu_n_cm2": mu_n * Decimal("1e4"),
                 "mu_p_cm2": mu_p * Decimal("1e4"), "sigma": sigma, "rho": rho,
                 "rho_ohm_cm": rho * 100, "R": r, "R_cuadrado": r_cuad, "cuadrados": cuadrados,
                 "n": n_e, "p": p_h, "modelo_movilidad": "Caughey–Thomas (empírico)"},
                f"N={dopaje} ({tp}), L={largo}, W={ancho}, t={espesor}", tr, ok, det, "Ω",
                hipotesis=("Si a 300 K", "ionización total", "modelo de movilidad empírico"))


def _resistencia_material(calc, dopaje, tp, largo, ancho, espesor, material,
                          temperatura=None, ionizada=False):
    """La barra de Ge o GaAs con la movilidad de `MOVILIDAD` (falla cerrado)."""
    from academic_core.domain.circuits.circuits.fisica_semiconductores import (
        MATERIALES,
        _ni_de,
    )
    if material not in MATERIALES:
        raise EntradaInvalida(f"material desconocido {material!r}")
    N = _leer(dopaje, "concentracion", "dopaje")
    L, W, Th = (_leer(x, "longitud", n) for x, n in ((largo, "L"), (ancho, "W"), (espesor, "t")))
    if min(N, L, W, Th) <= 0:
        raise EntradaInvalida("dopaje, L, W y t deben ser > 0")
    mayor, menor = tp, ("p" if tp == "n" else "n")
    tr = Traza()
    with con_precision():
        if temperatura is None:
            T = Decimal(300)
            ni = MATERIALES[material].ni * Decimal("1e6")
        else:
            T = temperatura if isinstance(temperatura, Decimal) else _temperatura(temperatura, "T")
            ni = _ni_de(MATERIALES[material], T, "practica", True)
        ext = N / 2 + decimal_sqrt(N * N / 4 + ni * ni)
        mino = ni * ni / ext
        n_cm3 = N / Decimal("1e6")
        t_mu = None if temperatura is None else T
        mu_M, _m1, f_M = movilidad(material, mayor, n_cm3, t_mu, ionizada=ionizada)
        mu_m, _m2, f_m = movilidad(material, menor, n_cm3, t_mu, ionizada=ionizada)
        mu_M, mu_m = mu_M * Decimal("1e-4"), mu_m * Decimal("1e-4")
        sigma_M = Q_C * ext * mu_M
        sigma_m = Q_C * mino * mu_m
        sigma = sigma_M + sigma_m
        rho = 1 / sigma
        r = rho * L / (W * Th)
        r_cuad = rho / Th
        cuadrados = L / W
        avisos = []
        if f_m.split(" (θ")[0] != f_M.split(" (θ")[0]:      # Bradley e y h: misma fuente
            avisos.append(f"µ del minoritario de otra fuente ({f_m}): "
                          f"aporta {sigma_m / sigma} de σ")
        # Con µ del minoritario entre 0 y su valor: R en este intervalo.
        r_max = L / (W * Th * sigma_M)
        tr.anade("movilidad", f"µ({material}) por {MOVILIDAD[(material, mayor)][0]}",
                 despues=f"µ_{mayor} = {mu_M} m²/V·s, µ_{menor} = {mu_m} m²/V·s",
                 motivo=f"{f_M}")
        tr.anade("resistencia", "R = ρ·L/(W·t) = R□·(L/W)",
                 despues=f"ρ = {rho} Ω·m, R = {r} Ω", motivo="barra uniforme")
        ok = (_cerca(r, r_cuad * cuadrados, Decimal("1e-24"))
              and _cerca(ext * mino, ni * ni, Decimal("1e-20")))
    det = "R por dos vías y n·p = n_i²" if ok else "DIFIERE"
    mu_n, mu_p = (mu_M, mu_m) if tp == "n" else (mu_m, mu_M)
    return _res(calc, "R = ρ·L/(W·t)",
                {"mu_n": mu_n, "mu_p": mu_p, "mu_n_cm2": mu_n * Decimal("1e4"),
                 "mu_p_cm2": mu_p * Decimal("1e4"), "sigma": sigma, "rho": rho,
                 "rho_ohm_cm": rho * 100, "R": r, "R_cuadrado": r_cuad,
                 "cuadrados": cuadrados, "R_intervalo": (r, r_max),
                 "n": ext if tp == "n" else mino,
                 "p": mino if tp == "n" else ext, "material": material,
                 "modelo_movilidad": f"{f_M}", "avisos": tuple(avisos)},
                f"{material}, N={dopaje} ({tp}), L={largo}, W={ancho}, t={espesor}",
                tr, ok, det, "Ω",
                hipotesis=((f"{material} a 300 K", "ionización total")
                           if temperatura is None else
                           (f"{material} a {T} K", "dopaje = concentración ionizada",
                            "n_i(T) «práctica» con E_g de Varshni")) +
                          ("modelo de movilidad empírico (fuente en la traza)",))


# ---------------------------------------------------------------------------
# DEV-10: I_S del diodo desde la física
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-is-diodo", "dispositivos", "I_S de un diodo de unión desde su física",
    (("Dn", "cm2/s"), ("Dp", "cm2/s"), ("Ln", "um"), ("Lp", "um"), ("Na", "cm-3"),
     ("Nd", "cm-3"), ("A", "cm2"), ("ni", "cm-3"), ("Wp", "um"), ("Wn", "um")),
    ("IS", "regimen", "I(V)", "rd", "fraccion_electrones", "Ln", "Lp"),
    "L = √(Dτ) si se dan τ_n, τ_p; largo: I_S = qA·n_i²(D_n/(L_nNa) + D_p/(L_pNd)); corto: L → ancho neutro W",
    "diodo de unión abrupta, inyección baja",
    "dI/dV = I/(nV_T) ⇒ r_d por derivada numérica y reconstrucción de I_S desde I(V)", "DE"))


def _area(txt: str) -> Decimal:
    """Un área, o el **producto de dos longitudes** («0.25 um * 10 um», «0.25 um × 10 um»): así
    el motor, no quien escribe el enunciado, multiplica las cotas de la figura (2026-11-29)."""
    import re
    trozos = [x for x in re.split(r"\s*[*×]\s*", str(txt).strip()) if x]
    if len(trozos) == 1:
        return _leer(trozos[0], "area", "A")
    if len(trozos) != 2:
        raise EntradaInvalida(f"área: da un área o el producto de dos longitudes, no {txt!r}")
    with con_precision():
        return _leer(trozos[0], "longitud", "A (cota 1)") * _leer(trozos[1], "longitud", "A (cota 2)")


def calc_is_diodo(dn: str, dp: str, ln: str | None, lp: str | None, na: str, nd: str, area: str,
                  ni: str | None = None, wp: str | None = None, wn: str | None = None,
                  v: str = "0.6 V", t: str = "300 K", *, vt: str | None = None,
                  tau_n: str | None = None, tau_p: str | None = None):
    """``I_S`` con la decisión largo/corto justificada, ``I(V)`` y ``r_d``.

    ``vt``: kT/q como **dato** del enunciado («25 mV»); si se da, manda sobre ``t``.
    ``tau_n``/``tau_p`` (2026-12-10): vidas medias de los minoritarios en lugar de ``ln``/``lp``
    (que se pasan entonces como ``None``): ``L = √(D·τ)``. ``fraccion_electrones`` es la parte de
    la corriente que llevan los electrones inyectados en la zona p (igual a cualquier tensión)."""
    calc = CALC["CI-CALC-is-diodo"]
    Dn_, Dp_ = _leer(dn, "difusividad", "Dn"), _leer(dp, "difusividad", "Dp")

    def _l(l_txt, tau_txt, D, nombre):
        if (l_txt is None) == (tau_txt is None):
            raise EntradaInvalida(f"{nombre}: da la longitud de difusión o la vida media, una de las dos")
        if l_txt is not None:
            return _leer(l_txt, "longitud", nombre)
        tau = _q(tau_txt, "s", "τ")
        if tau <= 0 or D <= 0:
            raise EntradaInvalida("τ y D deben ser > 0")
        with con_precision():
            return (D * tau).sqrt()
    Ln_, Lp_ = _l(ln, tau_n, Dn_, "Ln"), _l(lp, tau_p, Dp_, "Lp")
    NA, ND = _leer(na, "concentracion", "Na"), _leer(nd, "concentracion", "Nd")
    A = _area(area)
    VT_dato = _q(vt, "V", "kT/q") if vt is not None else None
    if VT_dato is not None and VT_dato <= 0:
        raise EntradaInvalida("kT/q debe ser > 0")
    V = _q(v, "V", "V")
    T = _temperatura(t, "T")
    NI = _ni(ni, T)
    if min(Dn_, Dp_, Ln_, Lp_, NA, ND, A, NI) <= 0:
        raise EntradaInvalida("difusividades, longitudes, dopajes, área y ni deben ser > 0")
    Wp = _leer(wp, "longitud", "Wp") if wp is not None else None
    Wn = _leer(wn, "longitud", "Wn") if wn is not None else None
    tr = Traza()
    with con_precision():
        def lado(l, w):
            if w is None or w >= 3 * l:
                return l, "largo (el exceso se recombina antes de llegar al contacto)"
            return w, "corto (el contacto está más cerca que L: manda el ancho neutro)"
        l_n, reg_n = lado(Ln_, Wp)          # electrones inyectados en la zona p
        l_p, reg_p = lado(Lp_, Wn)          # huecos inyectados en la zona n
        i_s = Q_C * A * NI * NI * (Dn_ / (l_n * NA) + Dp_ / (l_p * ND))
        f_e = (Dn_ / (l_n * NA)) / (Dn_ / (l_n * NA) + Dp_ / (l_p * ND))
        if tau_n is not None or tau_p is not None:
            tr.anade("L", "L = √(D·τ)", despues=f"L_n = {Ln_} m, L_p = {Lp_} m",
                     motivo="distancia media que difunde un minoritario antes de recombinarse")
        vt = VT_dato if VT_dato is not None else K_B * T / Q_C
        if VT_dato is not None:
            tr.anade("vt", "kT/q dado por el enunciado", despues=f"V_T = {vt} V",
                     motivo="el enunciado fija kT/q; no se deduce de T")
        i_v = i_s * (V / vt).exp() - i_s
        # r_d = V_T/(I + I_S) = V_T/(I_S·e^(V/V_T)). En inversa, I + I_S se
        # cancela a 0 con la precisión del contexto y la exponencial puede
        # subdesbordar: se usa la forma equivalente sin cancelación.
        x = V / vt
        rd = (vt / i_s) * (-x).exp() if x < 0 else vt / (i_s * x.exp())
        tr.anade("regimen", "largo si W ≥ 3L; corto si W < 3L (por cada lado)",
                 despues=f"zona p: {reg_n}; zona n: {reg_p}",
                 motivo="la longitud efectiva de difusión es la menor entre L y el ancho neutro")
        tr.anade("is", "I_S = q·A·n_i²·(D_n/(L_n·Na) + D_p/(L_p·Nd))", despues=f"I_S = {i_s} A",
                 motivo="la corriente inversa son los minoritarios que difunden hasta la zona "
                        "de vaciamiento: crece con n_i² y baja con el dopaje")
        tr.anade("iv", "I(V) = I_S·(e^(V/V_T) − 1)", despues=f"I({V} V) = {i_v} A, r_d = {rd} Ω",
                 motivo="r_d = V_T/I es la derivada de la exponencial")
    with con_precision():
        h = Decimal("1e-9")
        didv = (i_s * ((V + h) / vt).exp() - i_s * ((V - h) / vt).exp()) / (2 * h)
        i_n = Q_C * A * NI * NI * Dn_ / (l_n * NA)
        ok = (_cerca(1 / didv, rd, Decimal("1e-12"))
              and (V == 0 or _cerca(i_v / ((V / vt).exp() - 1), i_s, Decimal("1e-20")))
              and _cerca(i_n / i_s, f_e, Decimal("1e-20")))
    det = "r_d = 1/(dI/dV) numérica y I_S reconstruida desde I(V) cuadran" if ok else "DIFIERE"
    return _res(calc, "I_S = qAn_i²(D_n/(L_nN_a) + D_p/(L_pN_d))",
                {"IS": i_s, "regimen_p": reg_n, "regimen_n": reg_p, "I": i_v, "rd": rd, "VT": vt,
                 "fraccion_electrones": f_e, "Ln": Ln_, "Lp": Lp_},
                f"Dn={dn}, Dp={dp}, Na={na}, Nd={nd}, A={area}", tr, ok, det, "A",
                hipotesis=("inyección baja", "diodo de unión abrupta"))


# ---------------------------------------------------------------------------
# DEV-12: capacidad de difusión
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-capacidad-difusion", "dispositivos", "Control de carga: Q, C_d y r_d",
    (("tauF", "s"), ("IF", "A"), ("n", "1"), ("T", "K")),
    ("Q", "rd", "Cd"),
    "Q = I_F·τ_F; r_d = nV_T/I_F; C_d = τ_F/r_d = dQ/dV",
    "inyección baja, diodo largo, régimen cuasi-estático",
    "C_d = dQ/dV por derivada numérica de Q(V) = τ_F·I_S(e^(V/nV_T)−1)", "DE"))


def calc_capacidad_difusion(tau_f: str | None, i_f: str, n: str = "1", t: str = "300 K",
                            ancho_neutro: str | None = None, d: str | None = None,
                            l_difusion: str | None = None, *, vt: str | None = None,
                            area: str | None = None):
    """Carga almacenada, resistencia dinámica y capacidad de difusión.

    Con ``ancho_neutro`` (W′) y ``d`` (D de los minoritarios) se decide diodo
    corto o largo comparando W′ con ``l_difusion`` (L): en el corto, τF es el
    tiempo de tránsito ``τt = W′²/(2D)`` (§9.2.2); en el largo, la vida media.

    ``vt``: kT/q del enunciado (si no, el de ``t``). ``area`` (diodo corto): perfil lineal de
    minoritarios ``I = qAD·Δp(0)/W′``: exceso en el borde ``p_borde``, velocidad de inyección
    ``v_borde = I/(qAΔp(0))`` y flujo que llega al contacto ``flujo_contacto = I/(qA)``.
    """
    calc = CALC["CI-CALC-capacidad-difusion"]
    regimen = "largo"
    if ancho_neutro is not None or d is not None:
        if ancho_neutro is None or d is None:
            raise EntradaInvalida("para el diodo corto hacen falta W′ y D")
        wn = _leer(ancho_neutro, "longitud", "W′")
        dd = _leer(d, "difusividad", "D")
        if wn <= 0 or dd <= 0:
            raise EntradaInvalida("W′ y D deben ser > 0")
        ll = _leer(l_difusion, "longitud", "L") if l_difusion is not None else None
        if ll is not None and wn >= ll:
            regimen = "largo"
            if tau_f is None:
                raise EntradaInvalida("diodo largo (W′ ≥ L): τF es la vida media, dala")
        else:
            regimen = "corto"
            with con_precision():
                tau_f = f"{wn * wn / (2 * dd)} s"
    if tau_f is None:
        raise EntradaInvalida("falta τF (o W′ y D del diodo corto)")
    tau = _q(tau_f, "s", "τF")
    If = _q(i_f, "A", "IF")
    N = _num(n, "n")
    T = _temperatura(t, "T")
    if min(tau, If, N) <= 0:
        raise EntradaInvalida("τF, IF y n deben ser > 0")
    tr = Traza()
    VT_dato = _q(vt, "V", "kT/q") if vt is not None else None
    if VT_dato is not None and VT_dato <= 0:
        raise EntradaInvalida("kT/q > 0")
    perfil = {}
    if area is not None:
        if regimen != "corto":
            raise EntradaInvalida("el perfil por el área solo se calcula en el diodo corto (W′ y D)")
        A = _leer(area, "area", "A")
        if A <= 0:
            raise EntradaInvalida("A > 0")
        with con_precision():
            p0 = If * wn / (Q_C * A * dd)
            perfil = {"p_borde": p0, "v_borde": If / (Q_C * A * p0), "flujo_contacto": If / (Q_C * A)}
            # segundo camino: la carga del triángulo q·A·p0·W′/2 es I·τt
            if not _cerca(Q_C * A * p0 * wn / 2, If * wn * wn / (2 * dd), Decimal("1e-20")):
                raise EntradaInvalida("perfil incoherente con τt (no debería ocurrir)")
    with con_precision():
        vt = VT_dato if VT_dato is not None else K_B * T / Q_C
        q = If * tau
        rd = N * vt / If
        cd = tau / rd
        tr.anade("carga", "Q = I_F·τ_F", despues=f"Q = {q} C",
                 motivo="el exceso de minoritarios almacenado es la corriente por su vida media")
        tr.anade("rd", "r_d = n·V_T/I_F", despues=f"r_d = {rd} Ω",
                 motivo="derivada de la característica exponencial en el punto de trabajo")
        tr.anade("cd", "C_d = τ_F/r_d = dQ/dV", despues=f"C_d = {cd} F",
                 motivo="variar la tensión varía la carga almacenada: es una capacidad de difusión")
    with con_precision():
        i_s = If / (Decimal(30)).exp()                 # I_S arbitraria: la derivada no la usa
        v0 = N * vt * (If / i_s + 1).ln()
        h = Decimal("1e-9")
        q_de = lambda vv: tau * i_s * ((vv / (N * vt)).exp() - 1)
        dq = (q_de(v0 + h) - q_de(v0 - h)) / (2 * h)
        ok = _cerca(dq, cd, Decimal("1e-12")) and _cerca(cd * rd, tau, Decimal("1e-24"))
    det = "C_d = dQ/dV numérica y C_d·r_d = τ_F cuadran" if ok else "DIFIERE"
    return _res(calc, "C_d = τ_F/r_d", {"Q": q, "rd": rd, "Cd": cd, "VT": vt,
                                         "tauF": tau, "regimen": regimen, **perfil},
                f"τF={tau_f}, IF={i_f}", tr, ok, det, "F",
                hipotesis=("inyección baja",
                           "diodo corto: τF = τt = W′²/(2D)" if regimen == "corto"
                           else "diodo largo: τF = vida media"))


# ---------------------------------------------------------------------------
# DEV-19: zener, peor caso
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-zener-peor-caso", "dispositivos", "Regulador zener: R_s de diseño y las cuatro esquinas",
    (("Vz", "V"), ("rz", "ohm"), ("IZmin", "A"), ("PZmax", "W"), ("Vin_min", "V"), ("Vin_max", "V"),
     ("RL_min", "ohm"), ("RL_max", "ohm")),
    ("Rs_max", "Rs_min", "Rs", "esquinas", "rizado"),
    "V_o = V_z + r_z·I_z; I_z = [(V_in−V_z)/R_s − V_z/R_L]/(1 + r_z/R_s + r_z/R_L)",
    "zener con modelo V_z + r_z; carga resistiva",
    "las cuatro esquinas resueltas con el MNA de producción (solve_linear_dc)", "DE"))


def calc_zener_peor_caso(vz: str, rz: str, izmin: str, pzmax: str, vin_min: str, vin_max: str,
                         rl_min: str, rl_max: str, rs: str | None = None):
    """``R_s`` que cumple ``I_z ≥ I_Zmin`` y ``P_z ≤ P_Zmax`` en las cuatro esquinas."""
    calc = CALC["CI-CALC-zener-peor-caso"]
    Vz, Rz = _q(vz, "V", "Vz"), _q(rz, "ohm", "rz")
    Izm, Pzm = _q(izmin, "A", "IZmin"), _q(pzmax, "W", "PZmax")
    Va, Vb = _q(vin_min, "V", "Vin_min"), _q(vin_max, "V", "Vin_max")
    Rla, Rlb = _q(rl_min, "ohm", "RL_min"), _q(rl_max, "ohm", "RL_max")
    if min(Vz, Izm, Pzm, Rla) <= 0 or Rz < 0 or Va <= Vz or Vb < Va or Rlb < Rla:
        raise EntradaInvalida("Vz, IZmin, PZmax, RL > 0; rz ≥ 0; Vin_min > Vz; Vin_max ≥ Vin_min; "
                              "RL_max ≥ RL_min")
    Rs_dada = _q(rs, "ohm", "Rs") if rs is not None else None
    if Rs_dada is not None and Rs_dada <= 0:
        raise EntradaInvalida("Rs debe ser > 0")
    tr = Traza()
    with con_precision():
        izmax = Pzm / Vz
        # R_s máxima: con Vin_min y RL_min (máxima carga) todavía I_z ≥ IZmin
        rs_max = (Va - Vz) / (Izm + Vz / Rla)
        # R_s mínima: con Vin_max y RL_max (mínima carga) I_z ≤ IZmax
        rs_min = (Vb - Vz) / (izmax + Vz / Rlb)
        viable = rs_min <= rs_max
        elegida = Rs_dada if rs is not None else (rs_min * rs_max).sqrt() if viable else None
        def esquina(vin, rl, r_s):
            iz = ((vin - Vz) / r_s - Vz / rl) / (1 + Rz / r_s + Rz / rl)
            return iz, Vz + Rz * iz, (Vz + Rz * iz) * iz
        esq = []
        if elegida is not None:
            for nombre, vin, rl in (("Vin mín, RL mín", Va, Rla), ("Vin mín, RL máx", Va, Rlb),
                                    ("Vin máx, RL mín", Vb, Rla), ("Vin máx, RL máx", Vb, Rlb)):
                iz, vo, pz = esquina(vin, rl, elegida)
                esq.append({"esquina": nombre, "Vin": vin, "RL": rl, "Iz": iz, "Vo": vo, "Pz": pz,
                            "regula": iz >= Izm, "potencia_ok": pz <= Pzm})
        rizado = (Rz * Rla / (Rz + Rla)) / (elegida + Rz * Rla / (Rz + Rla)) if elegida else None
        tr.anade("limites", "R_s,máx = (V_in,mín−V_z)/(I_Zmín + V_z/R_L,mín); "
                 "R_s,mín = (V_in,máx−V_z)/(P_Zmáx/V_z + V_z/R_L,máx)",
                 despues=f"{rs_min} Ω ≤ R_s ≤ {rs_max} Ω" + ("" if viable else " — NO HAY R_s VÁLIDA"),
                 motivo="con la entrada más baja y la carga más pesada hay que seguir en ruptura; con la "
                        "entrada más alta y la carga más ligera no hay que pasarse de potencia")
        if elegida is not None:
            tr.anade("eleccion", "R_s = media geométrica de los límites" if rs is None else "R_s dada",
                     despues=f"R_s = {elegida} Ω",
                     motivo="queda margen por los dos lados frente a tolerancias")
    ok, det = True, ""
    if elegida is not None:
        ok, det = _zener_vs_motor(Vz, Rz, elegida, esq)
        ok = ok and all(e["regula"] and e["potencia_ok"] for e in esq) if rs is None else ok
    else:
        ok, det = False, "FUERA DE RANGO: ninguna R_s cumple las dos condiciones a la vez"
    return _res(calc, "R_s,mín ≤ R_s ≤ R_s,máx",
                {"Rs_max": rs_max, "Rs_min": rs_min, "Rs": elegida, "viable": viable,
                 "esquinas": esq, "rizado": rizado, "IZmax": izmax},
                f"Vz={vz}, rz={rz}, Vin∈[{vin_min},{vin_max}], RL∈[{rl_min},{rl_max}]", tr, ok,
                det, "Ω", hipotesis=("zener V_z + r_z", "carga resistiva"))


def _zener_vs_motor(Vz, Rz, Rs, esq) -> tuple:
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.solver import solve_linear_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    peor = Decimal(0)
    for e in esq:
        c = Circuit("zener")
        c.add(Component("V1", "V", Quantity(e["Vin"], parse_unit("V")), {"+": "in", "-": "0"}))
        c.add(Component("R1", "R", Quantity(Rs, parse_unit("ohm")), {"1": "in", "2": "o"}))
        c.add(Component("V2", "V", Quantity(Vz, parse_unit("V")), {"+": "z", "-": "0"}))
        c.add(Component("R2", "R", Quantity(Rz if Rz > 0 else Decimal("1e-9"), parse_unit("ohm")),
                        {"1": "o", "2": "z"}))
        c.add(Component("R3", "R", Quantity(e["RL"], parse_unit("ohm")), {"1": "o", "2": "0"}))
        try:
            r = solve_linear_dc(c)
        except Exception as exc:
            return False, f"el MNA no resolvió la esquina {e['esquina']}: {exc}"
        vo = next(n.voltage.value for n in r.node_voltages if n.node == "o")
        peor = max(peor, abs(vo - e["Vo"]) / max(Decimal(1), abs(vo)))
    return peor <= Decimal("1e-20"), (f"las 4 esquinas coinciden con el MNA (desviación {peor})"
                                      if peor <= Decimal("1e-20") else f"DIFIERE: {peor}")


# ---------------------------------------------------------------------------
# DEV-21: LED en circuito
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-led-serie", "dispositivos", "LED con resistencia serie: R, potencias e I_F real",
    (("Vs", "V"), ("VF", "V"), ("IF", "A"), ("serie", "E12|E24")),
    ("R", "R_normalizada", "IF_real", "P_R", "P_LED"),
    "R = (V_s − V_F)/I_F; I_F,real con la R de la serie y el LED como Shockley (n = 2)",
    "V_F medido a I_F; unión ideal con n = 2 para el punto real",
    "punto de trabajo real con el Newton de producción (solve_nonlinear_dc)", "DE"))

_E24 = (Decimal("1.0"), Decimal("1.1"), Decimal("1.2"), Decimal("1.3"), Decimal("1.5"), Decimal("1.6"),
        Decimal("1.8"), Decimal("2.0"), Decimal("2.2"), Decimal("2.4"), Decimal("2.7"), Decimal("3.0"),
        Decimal("3.3"), Decimal("3.6"), Decimal("3.9"), Decimal("4.3"), Decimal("4.7"), Decimal("5.1"),
        Decimal("5.6"), Decimal("6.2"), Decimal("6.8"), Decimal("7.5"), Decimal("8.2"), Decimal("9.1"))
_E12 = tuple(x for x in _E24 if x in (Decimal(v) for v in
                                       ("1.0", "1.2", "1.5", "1.8", "2.2", "2.7", "3.3", "3.9", "4.7", "5.6",
                                        "6.8", "8.2")))


def _normaliza(r: Decimal, serie) -> tuple:
    """Valores de la serie inmediatamente por debajo y por encima de ``r``."""
    dec = 0
    while r >= 10 ** (dec + 1):
        dec += 1
    while r < 10 ** dec:
        dec -= 1
    cand = sorted(v * Decimal(10) ** (dec + k - 0) for k in (0, 1) for v in serie)
    cand = sorted({v * Decimal(10) ** dec for v in serie} | {v * Decimal(10) ** (dec + 1) for v in serie}
                  | {v * Decimal(10) ** (dec - 1) for v in serie})
    bajo = max(v for v in cand if v <= r)
    alto = min(v for v in cand if v >= r)
    return bajo, alto


def calc_led_serie(vs: str, vf: str, i_f: str, serie: str = "E24"):
    """Resistencia serie, su valor normalizado y la corriente real que resulta."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    calc = CALC["CI-CALC-led-serie"]
    Vs, Vf, If = _q(vs, "V", "Vs"), _q(vf, "V", "VF"), _q(i_f, "A", "IF")
    se = serie.strip().upper()
    if se not in ("E12", "E24"):
        raise EntradaInvalida("serie: E12 o E24")
    if Vs <= Vf or Vf <= 0 or If <= 0:
        raise EntradaInvalida("Vs > VF > 0 e IF > 0 (la fuente debe superar la tensión del LED)")
    tr = Traza()
    with con_precision():
        r = (Vs - Vf) / If
        bajo, alto = _normaliza(r, _E24 if se == "E24" else _E12)
        r_n = alto                                                  # por exceso: IF no supera la nominal
        if_lineal = (Vs - Vf) / r_n
        p_r, p_led = if_lineal ** 2 * r_n, Vf * if_lineal
        tr.anade("resistencia", "R = (V_s − V_F)/I_F", despues=f"R = {r} Ω",
                 motivo="la resistencia absorbe la diferencia entre la fuente y la tensión del LED")
        tr.anade("serie", f"valor {se} por exceso", despues=f"{bajo} Ω ≤ R ≤ {alto} Ω → {r_n} Ω",
                 motivo="se redondea por exceso para que la corriente no supere la del LED")
        tr.anade("potencia", "P_R = I²R; P_LED = V_F·I", despues=f"P_R = {p_r} W, P_LED = {p_led} W",
                 motivo="la resistencia debe soportar su potencia (con margen) y el LED la suya")
    # segundo camino: punto de trabajo real con el LED como Shockley calibrado en (V_F, I_F), n = 2
    ok, det, i_real = False, "", None
    with con_precision():
        nvt = 2 * Decimal("0.02585")
        i_s = If / ((Vf / nvt).exp() - 1)
        c = Circuit("led")
        c.add(Component("V1", "V", Quantity(Vs, parse_unit("V")), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", Quantity(r_n, parse_unit("ohm")), {"1": "a", "2": "k"}))
        c.add(Component("D1", "D", None, {"A": "k", "K": "0"}, parameters={
            "Is": Quantity(i_s, parse_unit("A")), "n": Quantity(Decimal(2), parse_unit("1")),
            "Vt": Quantity(Decimal("0.02585"), parse_unit("V"))}))
        try:
            res = solve_nonlinear_dc(c)
            if res.status == NonlinearStatus.CONVERGED:
                vk = next(n.voltage.value for n in res.node_voltages if n.node == "k")
                i_real = (Vs - vk) / r_n
                ok = abs(i_real - if_lineal) / if_lineal < Decimal("0.05") and i_real <= If * Decimal("1.0001")
                det = (f"I_F real con Shockley = {i_real} A frente a {if_lineal} A (lineal): "
                       f"{'dentro del 5 %' if ok else 'fuera del 5 %'}")
            else:
                det = f"el Newton de producción no convergió ({res.status.value})"
        except Exception as exc:
            det = f"el solucionador falló: {exc}"
    return _res(calc, "R = (V_s − V_F)/I_F",
                {"R": r, "R_normalizada": r_n, "R_inferior": bajo, "IF_real": i_real,
                 "IF_lineal": if_lineal, "P_R": p_r, "P_LED": p_led, "potencia_resistencia_comercial":
                 "1/4 W" if p_r < Decimal("0.2") else "1/2 W o más"},
                f"Vs={vs}, VF={vf}, IF={i_f}", tr, ok, det, "Ω",
                hipotesis=("V_F medida a I_F", "Shockley n = 2 para el punto real"))


# ---------------------------------------------------------------------------
# DEV-30: umbral del MOS y efecto cuerpo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-umbral-mos", "dispositivos", "Umbral del MOS: φ_F, C_ox, γ y V_T(V_SB), V_SB de cualquier signo",
    (("NA", "cm-3|m-3"), ("tox", "nm"), ("VSB", "V"), ("VFB", "V"), ("T", "K")),
    ("phiF", "Cox", "gamma", "Vt0", "Vt"),
    "φ_F = V_T ln(N_A/n_i); γ = √(2qε_sN_A)/C_ox; V_T = V_FB + 2φ_F + γ√(2φ_F+V_SB)",
    "substrato p uniforme, puerta de n⁺-poli (V_FB = −(E_g/2 + φ_F)) si no se da, sin cargas de óxido",
    "tensión de puerta que da ψ_s = 2φ_F + V_SB resuelta con la carga de vaciamiento", "DE"))


def calc_umbral_mos(na: str, tox: str, vsb: str = "0 V", vfb: str | None = None, t: str = "300 K",
                    ni: str | None = None):
    """Tensión umbral de un NMOS y su corrimiento por polarización de sustrato."""
    calc = CALC["CI-CALC-umbral-mos"]
    NA = _leer(na, "concentracion", "NA")
    Tox = _leer(tox, "longitud", "tox")
    VSB = _q(vsb, "V", "VSB")
    T = _temperatura(t, "T")
    NI = _ni(ni, T)
    if NA <= 0 or Tox <= 0:
        raise EntradaInvalida("NA > 0 y tox > 0")
    tr = Traza()
    with con_precision():
        vt = K_B * T / Q_C
        phi_f = vt * (NA / NI).ln()
    # 2026-11-28: V_SB < 0 (sustrato en directa respecto a la fuente) baja el umbral; vale mientras
    # 2φ_F + V_SB > 0 (antes se rechazaba todo V_SB < 0)
    if 2 * phi_f + VSB <= 0:
        raise EntradaInvalida(f"2φ_F + V_SB = {2 * phi_f + VSB} V ≤ 0: fuera del modelo de vaciamiento")
    with con_precision():
        cox = EPS_OX * EPS0 / Tox
        eps_s = EPS_SI * EPS0
        gamma = decimal_sqrt(2 * Q_C * eps_s * NA) / cox
        v_fb = _q(vfb, "V", "VFB") if vfb is not None else -(EG_SI / 2 + phi_f)
        vt0 = v_fb + 2 * phi_f + gamma * decimal_sqrt(2 * phi_f)
        vt_t = v_fb + 2 * phi_f + VSB + gamma * decimal_sqrt(2 * phi_f + VSB)
        vt_t = vt_t - VSB                                     # referido a la fuente
        tr.anade("fermi", "φ_F = V_T·ln(N_A/n_i)", despues=f"φ_F = {phi_f} V",
                 motivo="el nivel de Fermi del sustrato dista φ_F del intrínseco")
        tr.anade("cox_gamma", "C_ox = ε_ox/t_ox; γ = √(2qε_sN_A)/C_ox",
                 despues=f"C_ox = {cox} F/m², γ = {gamma} √V",
                 motivo="γ mide cuánto cambia el umbral con la carga de vaciamiento del sustrato")
        tr.anade("umbral", "V_T = V_FB + 2φ_F + γ·√(2φ_F + V_SB)",
                 despues=f"V_T0 = {vt0} V; V_T({VSB} V) = {vt_t} V",
                 motivo=("con V_SB > 0 hace falta más carga de vaciamiento: sube el umbral (efecto cuerpo)"
                         if VSB >= 0 else "con V_SB < 0 (directa) hace falta menos carga: baja el umbral"))
    # segundo camino: la puerta que produce ψ_s = 2φ_F + V_SB, resolviendo ψ_s(V_GB) por bisección
    with con_precision():
        qd = lambda psi: decimal_sqrt(2 * Q_C * eps_s * NA * psi)
        vgb = lambda psi: v_fb + psi + qd(psi) / cox          # V_GB en función de ψ_s (vaciamiento)
        objetivo = vgb(2 * phi_f + VSB)                       # V_GB necesaria
        lo, hi = Decimal(0), Decimal(5)
        for _ in range(200):
            mid = (lo + hi) / 2
            if vgb(mid) < objetivo:
                lo = mid
            else:
                hi = mid
        psi = (lo + hi) / 2
        ok = _cerca(psi, 2 * phi_f + VSB, Decimal("1e-20")) and _cerca(objetivo - VSB, vt_t, Decimal("1e-20"))
    det = "ψ_s = 2φ_F + V_SB se alcanza con la V_GB calculada" if ok else "DIFIERE"
    return _res(calc, "V_T = V_FB + 2φ_F + γ√(2φ_F+V_SB)",
                {"phiF": phi_f, "Cox": cox, "gamma": gamma, "VFB": v_fb, "Vt0": vt0, "Vt": vt_t,
                 "dVt": vt_t - vt0},
                f"NA={na}, tox={tox}, VSB={vsb}", tr, ok, det, "V",
                hipotesis=("sustrato uniforme", "sin carga de óxido", "puerta n⁺-poli por defecto"))


def _cox(txt: str) -> Decimal:
    """C_ox en F/m² a partir de «2.3e-7 F/cm2», «2.3e-3 F/m2» o un número en F/m²."""
    import re
    m = re.fullmatch(r"\s*([+-]?\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?)\s*(F/cm2|F/cm²|F/m2|F/m²)?\s*", str(txt))
    if not m:
        raise EntradaInvalida(f"C_ox: «{str(txt)[:30]}»; escribe p. ej. «2.3e-7 F/cm2»")
    v = Decimal(m.group(1).replace(",", "."))
    if m.group(2) and "cm" in m.group(2):
        v = v * Decimal(10000)
    return _positivo(v, "C_ox")


registra(Calculadora(
    "CI-CALC-mos-vaciamiento", "dispositivos", "Vaciamiento bajo la puerta del MOS: φ_s y x_d(V_GB)",
    (("Cox", "F/cm2|F/m2"), ("gamma", "V^1/2"), ("V", "V"), ("eps_s", "1")),
    ("phis", "xd"),
    "V_GB − V_FB = φ_s + γ√φ_s; x_d = (ε_s/C_ox)·(√(1 + 4(V_GB−V_FB)/γ²) − 1)",
    "aproximación de vaciamiento, sin inversión (φ_s < 2φ_F), sustrato uniforme",
    "bisección de φ_s en V = φ_s + γ√φ_s y x_d = 2ε_s√φ_s/(γ·C_ox)", "DE"))


def calc_mos_vaciamiento(cox: str, gamma: str, v: str, eps_s: str | None = None, *,
                         vfb: str | None = None):
    """Profundidad de vaciamiento bajo la puerta con ``v`` = V_GB − V_FB > 0 (vaciamiento), a
    partir de C_ox y γ (los datos que suele dar un examen). No comprueba la inversión: φ_s < 2φ_F
    queda como hipótesis (sin N_A no se conoce φ_F).

    Con ``vfb`` (2026-11-29), ``v`` es V_GB y el motor resta V_FB."""
    calc = CALC["CI-CALC-mos-vaciamiento"]
    C = _cox(cox)
    G = _positivo(_num(gamma, "γ"), "γ")
    V = _q(v, "V", "V_GB" if vfb is not None else "V_GB − V_FB")
    if vfb is not None:
        V = V - _q(vfb, "V", "V_FB")
    E = (_positivo(_num(eps_s, "ε_s"), "ε_s") if eps_s is not None else EPS_SI) * EPS0
    if V <= 0:
        raise EntradaInvalida("V_GB − V_FB ≤ 0: no hay vaciamiento (acumulación o banda plana)")
    tr = Traza()
    with con_precision():
        raiz = decimal_sqrt(1 + 4 * V / (G * G))
        xd = E / C * (raiz - 1)
        phis = ((raiz - 1) * G / 2) ** 2
        tr.anade("vaciamiento", "V_GB − V_FB = φ_s + γ√φ_s ⇒ √φ_s = (γ/2)(√(1 + 4V/γ²) − 1)",
                 despues=f"φ_s = {phis} V", motivo="en vaciamiento la caída en el óxido es γ√φ_s")
        tr.anade("xd", "x_d = (ε_s/C_ox)(√(1 + 4V/γ²) − 1)", despues=f"x_d = {xd} m",
                 motivo="x_d = √(2ε_sφ_s/(qN_A)) con qN_A = γ²C_ox²/(2ε_s)")
        lo, hi = Decimal(0), V
        for _ in range(200):
            mid = (lo + hi) / 2
            if mid + G * decimal_sqrt(mid) < V:
                lo = mid
            else:
                hi = mid
        phi2 = (lo + hi) / 2
        xd2 = 2 * E * decimal_sqrt(phi2) / (G * C)
        ok = _cerca(phi2, phis, Decimal("1e-20")) and _cerca(xd2, xd, Decimal("1e-20"))
    return _res(calc, "x_d = (ε_s/C_ox)(√(1 + 4(V_GB−V_FB)/γ²) − 1)", {"phis": phis, "xd": xd},
                f"Cox={cox}, γ={gamma}, V_GB−V_FB={v}", tr, ok,
                "φ_s por bisección coincide" if ok else "DIFIERE", "V/m",
                hipotesis=("vaciamiento sin inversión (φ_s < 2φ_F)", "sustrato uniforme"))


registra(Calculadora(
    "CI-CALC-vt-cuerpo", "dispositivos", "Efecto cuerpo: V_T(V_BS) con V_T0, γ y 2φ_F",
    (("VT0", "V"), ("gamma", "V^1/2"), ("2phiF", "V"), ("VBS", "V")),
    ("Vt", "dVt"),
    "V_T = V_T0 + γ(√(2φ_F − V_BS) − √(2φ_F)) (NMOS; V_BS > 0 en directa baja el umbral)",
    "aproximación de vaciamiento, 2φ_F − V_BS > 0, sustrato uniforme",
    "tensión de puerta que da ψ_s = 2φ_F − V_BS con V_FB = V_T0 − 2φ_F − γ√(2φ_F), por bisección", "DE"))


def calc_vt_cuerpo(vt0: str, gamma: str, phi2: str, vbs: str):
    """Umbral con efecto cuerpo para cualquier signo de V_BS (NMOS) a partir de V_T0, γ y 2φ_F."""
    calc = CALC["CI-CALC-vt-cuerpo"]
    VT0 = _q(vt0, "V", "V_T0")
    G = _positivo(_num(gamma, "γ"), "γ")
    P2 = _positivo(_q(phi2, "V", "2φ_F"), "2φ_F")
    VBS = _q(vbs, "V", "V_BS")
    if P2 - VBS <= 0:
        raise EntradaInvalida(f"2φ_F − V_BS = {P2 - VBS} V ≤ 0: fuera del modelo de vaciamiento")
    tr = Traza()
    with con_precision():
        vt = VT0 + G * (decimal_sqrt(P2 - VBS) - decimal_sqrt(P2))
        tr.anade("cuerpo", "V_T = V_T0 + γ(√(2φ_F − V_BS) − √(2φ_F))",
                 despues=f"V_T = {vt} V (ΔV_T = {vt - VT0} V)",
                 motivo=("con V_BS > 0 (directa) hace falta menos carga de vaciamiento: baja el umbral"
                         if VBS > 0 else "con V_BS < 0 (inversa) sube el umbral"))
        vfb = VT0 - P2 - G * decimal_sqrt(P2)
        objetivo = P2 - VBS
        # La comprobación es una doble bisección: para cada V_GB candidato se busca ψ_s y se
        # compara con 2φ_F − V_BS. Antes se gastaban 250×200 iteraciones fijas, muy por encima
        # de las 50 cifras del contexto (a partir de ~166 pasos el intervalo ya es menor que un
        # ulp). Ahora cada bucle para al llegar a 1e-20 relativo, cinco órdenes por debajo de la
        # tolerancia 1e-15 con la que se compara el resultado; el veredicto es el mismo.
        lo, hi = vfb, vfb + objetivo + G * decimal_sqrt(objetivo)
        tope = abs(hi) * Decimal("1e-20")
        for _ in range(250):          # V_GB que lleva ψ_s a 2φ_F − V_BS
            mid = (lo + hi) / 2
            lo_p, hi_p = Decimal(0), objetivo
            tope_p = objetivo * Decimal("1e-20")
            for _ in range(200):
                if hi_p - lo_p <= tope_p:
                    break
                m2 = (lo_p + hi_p) / 2
                if vfb + m2 + G * decimal_sqrt(m2) < mid:
                    lo_p = m2
                else:
                    hi_p = m2
            if (lo_p + hi_p) / 2 < objetivo:
                lo = mid
            else:
                hi = mid
            if hi - lo <= tope:
                break
        vt2 = (lo + hi) / 2 + VBS                  # V_GS = V_GB + V_BS
        ok = _cerca(vt2, vt, Decimal("1e-15"))
    return _res(calc, "V_T = V_T0 + γ(√(2φ_F − V_BS) − √(2φ_F))", {"Vt": vt, "dVt": vt - VT0},
                f"VT0={vt0}, γ={gamma}, 2φF={phi2}, VBS={vbs}", tr, ok,
                "V_GB por bisección coincide" if ok else "DIFIERE", "V",
                hipotesis=("NMOS", "aproximación de vaciamiento"))


# ---------------------------------------------------------------------------
# DEV-32 / AC-04: autopolarización con la raíz espuria
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-mos-q-rs", "dispositivos", "MOS con R_S: cuadrática en I_D y raíz espuria",
    (("VDD", "V"), ("RG1", "ohm"), ("RG2", "ohm"), ("RD", "ohm"), ("RS", "ohm"), ("K", "A/V2"),
     ("Vt", "V")),
    ("VG", "raices", "ID", "VGS", "VDS", "region", "gm"),
    "K·R_S²·I_D² − (2K·R_S·(V_G−V_T) + 1)·I_D + K(V_G−V_T)² = 0 con I_D = K(V_GS−V_T)²",
    "saturación, λ = 0; K es el de la ecuación I_D = K(V_GS−V_T)² (K = K_p/2 del motor)",
    "sustitución en las dos ecuaciones y Newton de producción (solve_nonlinear_dc)", "DE"))


def calc_mos_q_rs(vdd: str, rg1: str, rg2: str, rd: str, rs: str, k: str, vt: str):
    """Punto Q con ``R_S``: las dos raíces, la espuria (``V_GS ≤ V_T``) descartada y la región."""
    calc = CALC["CI-CALC-mos-q-rs"]
    VDD, R1, R2 = _q(vdd, "V", "VDD"), _q(rg1, "ohm", "RG1"), _q(rg2, "ohm", "RG2")
    RD, RS = _q(rd, "ohm", "RD"), _q(rs, "ohm", "RS")
    K = _kfac(k, "K")
    Vt = _q(vt, "V", "Vt")
    if min(VDD, R1, R2, K) <= 0 or RD < 0 or RS <= 0 or Vt <= 0:
        raise EntradaInvalida("VDD, RG1, RG2, K, Vt > 0; RD ≥ 0 y RS > 0")
    tr = Traza()
    with con_precision():
        vg = VDD * R2 / (R1 + R2)
        a = K * RS * RS
        b = -(2 * K * RS * (vg - Vt) + 1)
        c_ = K * (vg - Vt) ** 2
        disc = b * b - 4 * a * c_
        if disc < 0:
            raise EntradaInvalida("la cuadrática no tiene raíces reales: no hay punto de trabajo en saturación")
        s = decimal_sqrt(disc)
        raices = sorted([(-b - s) / (2 * a), (-b + s) / (2 * a)])
        info = []
        for i_d in raices:
            vgs = vg - i_d * RS
            info.append({"ID": i_d, "VGS": vgs, "valida": vgs > Vt and i_d > 0})
        validas = [x for x in info if x["valida"]]
        if len(validas) != 1:
            raise EntradaInvalida("ninguna raíz cumple V_GS > V_T: el transistor está cortado")
        sol = validas[0]
        i_d, vgs = sol["ID"], sol["VGS"]
        vds = VDD - i_d * (RD + RS)
        region = "saturación" if vds >= vgs - Vt else "tríodo"
        if region == "tríodo":
            i_sat = i_d
            i_d = _triodo_con_rs(K, vg - Vt, VDD, RD, RS)
            vgs, vds = vg - i_d * RS, VDD - i_d * (RD + RS)
        gm = 2 * K * min(vgs - Vt, vds)
        tr.anade("divisor", "V_G = V_DD·R_G2/(R_G1+R_G2)", despues=f"V_G = {vg} V",
                 motivo="la puerta no toma corriente: el divisor se resuelve sin carga")
        tr.anade("cuadratica", "K(V_G − V_T − I_D·R_S)² = I_D",
                 despues=f"raíces I_D = {raices[0]} A y {raices[1]} A",
                 motivo="V_GS depende de I_D a través de R_S: queda una ecuación de 2.º grado en I_D")
        for x in info:
            if not x["valida"]:
                tr.anade("espuria", f"I_D = {x['ID']} A", despues=f"V_GS = {x['VGS']} V ≤ V_T: DESCARTADA",
                         motivo="con V_GS ≤ V_T el transistor está cortado: no cumple la ecuación de saturación "
                                "que se resolvió (error clásico de examen)")
        if region == "saturación":
            tr.anade("region", "V_DS ≥ V_GS − V_T", despues=f"V_DS = {vds} V → {region}",
                     motivo="la hipótesis de saturación se comprueba al final")
        else:
            tr.anade("region", "V_DS ≥ V_GS − V_T",
                     despues=f"con {i_sat} A saldría V_DS = {VDD - i_sat * (RD + RS)} V: no está en saturación",
                     motivo="la hipótesis de saturación se comprueba al final, y aquí falla")
            tr.anade("triodo", "I_D = K·[2(V_GS − V_T)·V_DS − V_DS²], con las rectas de R_D y R_S",
                     despues=f"I_D = {i_d} A, V_GS = {vgs} V, V_DS = {vds} V",
                     motivo="se repite con la ecuación de tríodo: vuelve a salir una de 2.º grado en I_D")
    ok, det = _mos_rs_vs_motor(VDD, R1, R2, RD, RS, K, Vt, i_d, vds)
    return _res(calc, "K·R_S²·I_D² − (2K·R_S(V_G−V_T)+1)·I_D + K(V_G−V_T)² = 0",
                {"VG": vg, "raices": info, "ID": i_d, "VGS": vgs, "VDS": vds, "region": region,
                 "gm": gm, "descartada": [x for x in info if not x["valida"]],
                 # 2026-11-29: lo que entrega la fuente (divisor de puerta + drenador)
                 "I_fuente": VDD / (R1 + R2) + i_d},
                f"VDD={vdd}, RG1={rg1}, RG2={rg2}, RD={rd}, RS={rs}, K={k}, Vt={vt}", tr, ok, det,
                "A", hipotesis=(region, "λ = 0", "corriente de puerta nula"))


def _mos_rs_vs_motor(VDD, R1, R2, RD, RS, K, Vt, i_d, vds) -> tuple:
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    from academic_core.domain.circuits.units import Quantity, Unit, parse_unit
    kp_dim, lam_dim, adim = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7
    V = lambda x: Quantity(x, parse_unit("V"))
    Rr = lambda x: Quantity(x, parse_unit("ohm"))
    c = Circuit("mos-rs")
    c.add(Component("V1", "V", V(VDD), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", Rr(R1), {"1": "vdd", "2": "g"}))
    c.add(Component("R2", "R", Rr(R2), {"1": "g", "2": "0"}))
    c.add(Component("R3", "R", Rr(RD if RD > 0 else Decimal("1e-6")), {"1": "vdd", "2": "d"}))
    c.add(Component("R4", "R", Rr(RS), {"1": "s", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}, parameters={
        "polarity": "NMOS", "Kp": Quantity(2 * K, Unit("A/V2", "A", "", kp_dim, Decimal(1))),
        "Vto": V(Vt), "Lambda": Quantity(Decimal(0), Unit("1/V", "V", "", lam_dim, Decimal(1))),
        "Phi": V(Decimal("0.6")), "Gamma": Quantity(Decimal(0), Unit("1", "1", "", adim, Decimal(1)))}))
    try:
        r = solve_nonlinear_dc(c)
        if r.status != NonlinearStatus.CONVERGED:
            return False, f"el Newton de producción no convergió ({r.status.value})"
        v = {n.node: n.voltage.value for n in r.node_voltages}
        i_motor = v["s"] / RS
        ok = abs(i_motor - i_d) <= Decimal("1e-6") * i_d and abs((v["d"] - v["s"]) - vds) <= Decimal("1e-5")
        return ok, (f"el Newton de producción da I_D = {i_motor} A" if ok else
                    f"DIFIERE: motor {i_motor} A frente a {i_d} A")
    except Exception as exc:
        return False, f"el solucionador falló: {exc}"


# ---------------------------------------------------------------------------
# DEV-33: R_on del MOS
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-mos-ron", "dispositivos", "MOS como resistencia: R_on en tríodo",
    (("Kp", "A/V2"), ("VGS", "V"), ("Vt", "V")),
    ("Ron", "gds", "region"),
    "R_on = 1/[K_p(V_GS − V_T)] para V_DS pequeña (K_p = µC_ox·W/L)",
    "tríodo, V_DS ≪ V_GS − V_T, λ = 0",
    "I_D/V_DS del motor MOS de producción con V_DS = 1 mV", "DE"))


def calc_mos_ron(kp: str, vgs: str, vt: str):
    """Resistencia de canal de un MOS en tríodo con ``V_DS`` pequeña."""
    from academic_core.domain.circuits.mna.mosfet import MOSParams, mos_terminal_currents
    calc = CALC["CI-CALC-mos-ron"]
    Kp = _kfac(kp, "Kp")
    Vgs, Vt = _q(vgs, "V", "VGS"), _q(vt, "V", "Vt")
    if Kp <= 0 or Vt <= 0:
        raise EntradaInvalida("Kp > 0 y Vt > 0")
    if Vgs <= Vt:
        raise EntradaInvalida("V_GS ≤ V_T: el canal no existe, R_on = ∞")
    tr = Traza()
    with con_precision():
        ron = 1 / (Kp * (Vgs - Vt))
        tr.anade("ron", "R_on = 1/[K_p(V_GS − V_T)]", despues=f"R_on = {ron} Ω",
                 motivo="para V_DS pequeña el canal es una resistencia controlada por la puerta")
    with con_precision():
        vds = Decimal("0.001")
        p = MOSParams("NMOS", Kp, Vt, Decimal(0), Decimal("0.6"), Decimal(0))
        i_d = mos_terminal_currents(vds, Vgs, Decimal(0), Decimal(0), p, make_context())[0]
        ron_motor = vds / i_d
        # I = Kp[(V_GS−V_T)V_DS − V_DS²/2]: el error de usar V_DS finito es V_DS/(2(V_GS−V_T))
        esperado = ron * (1 + vds / (2 * (Vgs - Vt)) + (vds / (2 * (Vgs - Vt))) ** 2 +
                          (vds / (2 * (Vgs - Vt))) ** 3 + (vds / (2 * (Vgs - Vt))) ** 4 +
                          (vds / (2 * (Vgs - Vt))) ** 5 + (vds / (2 * (Vgs - Vt))) ** 6)
        ok = abs(ron_motor - ron) / ron <= vds / (Vgs - Vt) and _cerca(ron_motor, esperado, Decimal("1e-15"))
    det = "el motor MOS con V_DS = 1 mV da la misma resistencia (con el error de V_DS finito)" \
        if ok else "DIFIERE"
    return _res(calc, "R_on = 1/[K_p(V_GS−V_T)]", {"Ron": ron, "gds": 1 / ron, "region": "tríodo",
                                                      "Ron_motor": ron_motor},
                f"Kp={kp}, VGS={vgs}, Vt={vt}", tr, ok, det, "Ω",
                hipotesis=("V_DS ≪ V_GS−V_T", "λ = 0"))


# ---------------------------------------------------------------------------
# §9.5.2 (opcional): inversión débil (subumbral)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-mos-subumbral", "dispositivos",
    "MOS en inversión débil (subumbral): I_D, pendiente S y g_m/I_D",
    (("I0", "A"), ("VGS", "V"), ("Vt", "V"), ("n", "1"), ("VT", "V")),
    ("ID", "S", "gm", "gm_ID", "decadas_bajo_Vt"),
    "I_D = I0·e^{(V_GS−V_t)/(n·V_T)}; S = n·V_T·ln 10 por década; g_m = I_D/(n·V_T)",
    "V_GS < V_t (corte del modelo cuadrático), V_DS ≫ V_T; I0 es la corriente en V_GS = V_t "
    "de la exponencial (dato)",
    "la pendiente y g_m/I_D del modelo EKV del motor (`mna.mosfet`, otro código) en inversión débil "
    "profunda con N = n y U_T = V_T", "DE"))


def calc_mos_subumbral(i0: str | None, vgs: str, vt: str, n: str = "1.5", vt_termica: str = "0.025852 V", *,
                       w: str | None = None, l: str | None = None, mu: str | None = None, cox: str | None = None,
                       vdd: str | None = None):
    """§9.5.2: la rama exponencial de corte, ``I_D = I0·e^{(V_GS−V_t)/(n·V_T)}``.

    2026-11-30: ``I0`` puede salir de la geometría y el proceso, como en los apuntes de 6.012:
    I0 = (W/L)·μ·C*ox·(n − 1)·V_T² (``w``, ``l``, ``mu`` en cm²/V·s o m²/V·s, ``cox`` en F/cm² o F/m²;
    ``i0=None``). Con ``vdd``, también la potencia estática P = I_D·V_DD."""
    from decimal import localcontext

    from academic_core.domain.circuits.mna.mosfet import MOSParams, mos_operating_point
    calc = CALC["CI-CALC-mos-subumbral"]
    Vgs, Vt = _q(vgs, "V", "VGS"), _q(vt, "V", "Vt")
    N = _num(n, "n")
    VT = _q(vt_termica, "V", "V_T")
    geometria = (w, l, mu, cox)
    if i0 is None:
        if any(x is None for x in geometria):
            raise EntradaInvalida("sin I0 hay que dar W, L, μ y C*ox")
        from academic_core.domain.circuits.circuits.semiconductores import _leer
        W, Lc = _leer(w, "longitud", "W"), _leer(l, "longitud", "L")
        Mu, Cx = _leer(mu, "movilidad", "μ"), _leer(cox, "capacidad_area", "C*ox")
        if min(W, Lc, Mu, Cx) <= 0 or N <= 1:
            raise EntradaInvalida("W, L, μ, C*ox > 0 y n > 1 (con n = 1 el prefactor (n − 1) se anula)")
        with con_precision():
            I0 = W / Lc * Mu * Cx * (N - 1) * VT * VT
    else:
        if any(x is not None for x in geometria):
            raise EntradaInvalida("da I0 o la geometría (W, L, μ, C*ox), no las dos cosas")
        I0 = _q(i0, "A", "I0")
    if I0 <= 0 or VT <= 0 or Vt <= 0:
        raise EntradaInvalida("I0 > 0, V_t > 0 y V_T > 0")
    if N < 1:
        raise EntradaInvalida("el factor de pendiente n es ≥ 1")
    if Vgs >= Vt:
        raise EntradaInvalida("V_GS ≥ V_t: no es inversión débil (usa el modelo cuadrático)")
    tr = Traza()
    with con_precision():
        x = (Vgs - Vt) / (N * VT)
        i_d = I0 * x.exp()
        S = N * VT * Decimal(10).ln()
        gm = i_d / (N * VT)
        decadas = (Vt - Vgs) / S
        gm_id = 1 / (N * VT)
        tr.anade("id", "I_D = I0·e^{(V_GS−V_t)/(n·V_T)}", despues=f"I_D = {i_d} A",
                 motivo="por debajo del umbral la corriente es de difusión: exponencial en V_GS")
        tr.anade("s", "S = n·V_T·ln 10", despues=f"S = {S * 1000} mV/década",
                 motivo="cuántos voltios de V_GS multiplican I_D por 10")
        tr.anade("gm", "g_m = ∂I_D/∂V_GS = I_D/(n·V_T)", despues=f"g_m = {gm} S",
                 motivo="g_m/I_D = 1/(n·V_T) es el máximo posible: el de la inversión débil")
    # segundo camino: el EKV del motor con N = n y U_T = V_T, en inversión débil profunda
    with localcontext() as cx:
        cx.prec = 50
        from academic_core.domain.circuits.math.trig import make_context
        ctx = make_context()
        p = MOSParams("NMOS", Decimal("1e-4"), Decimal("0.7"), Decimal(0), Decimal(0), Decimal(0),
                      model="EKV", N=N, Ut=VT)
        v1 = Decimal("0.7") - 40 * N * VT          # ~20 décadas por debajo: e^x ≈ 2·10⁻⁹
        a = mos_operating_point(Decimal(1), v1, Decimal(0), Decimal(0), p, ctx)
        b = mos_operating_point(Decimal(1), v1 + N * VT, Decimal(0), Decimal(0), p, ctx)
        s_motor = (N * VT) / (b[1] / a[1]).log10()
        gmid_motor = a[2] / a[1]
        tol = Decimal("1e-7")
        ok = (a[0] == "weak_inversion" and abs(s_motor - S) / S < tol
              and abs(gmid_motor * N * VT - 1) < tol)
    det = (f"EKV del motor: S = {s_motor * 1000:.9g} mV/década y g_m/I_D·n·V_T = "
           f"{gmid_motor * N * VT:.9g} (a 1e-7)" if ok else "DIFIERE del EKV del motor")
    avisos = ()
    if (Vt - Vgs) < 4 * N * VT:
        avisos = ("V_GS a menos de 4·n·V_T del umbral: es inversión moderada, donde ni la "
                  "exponencial ni el modelo cuadrático valen (el EKV sí)",)
    P = None
    if vdd is not None:
        Vdd = _q(vdd, "V", "VDD")
        if Vdd <= 0:
            raise EntradaInvalida("VDD > 0")
        with con_precision():
            P = i_d * Vdd
    return _res(calc, "I_D = I0·e^{(V_GS−V_t)/(n·V_T)}",
                {"ID": i_d, "S": S, "gm": gm, "gm_ID": gm_id, "decadas_bajo_Vt": decadas, "I0": I0, "P": P},
                f"I0={i0 if i0 is not None else 'de W/L, μ, C*ox'}, VGS={vgs}, Vt={vt}, n={n}, VT={vt_termica}",
                tr, ok, det, "A",
                hipotesis=("V_GS < V_t", "V_DS ≫ V_T (el factor 1 − e^{−V_DS/V_T} ≈ 1)",
                           "I0 dado: no se ajusta a la rama cuadrática") + avisos)


# ---------------------------------------------------------------------------
# DEV-35: g_mb con efecto cuerpo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-mos-gmb", "dispositivos", "MOS en pequeña señal con efecto cuerpo: g_m y g_mb",
    (("Kp", "A/V2"), ("VGS", "V"), ("VSB", "V"), ("Vt0", "V"), ("gamma", "sqrtV"), ("phi", "V")),
    ("Vt", "ID", "gm", "gmb", "eta", "ro"),
    "V_T = V_T0 + γ(√(φ+V_SB) − √φ); g_m = K_p(V_GS−V_T); g_mb = g_m·γ/(2√(φ+V_SB))",
    "saturación, λ = 0 (ro → ∞ salvo que se dé λ)",
    "g_m y g_mb por diferencias finitas del motor MOS de producción", "DE"))


def calc_mos_gmb(kp: str, vgs: str, vsb: str, vt0: str, gamma: str, phi: str = "0.6 V",
                 lam: str = "0"):
    """``g_m`` y ``g_mb`` y su cociente ``η = g_mb/g_m``."""
    from academic_core.domain.circuits.mna.mosfet import MOSParams, mos_terminal_currents
    calc = CALC["CI-CALC-mos-gmb"]
    Kp = _kfac(kp, "Kp")
    Vgs, Vsb, Vt0 = _q(vgs, "V", "VGS"), _q(vsb, "V", "VSB"), _q(vt0, "V", "Vt0")
    g = _num(gamma, "gamma")
    ph = _q(phi, "V", "phi")
    lm = _num(lam, "lambda")
    if Kp <= 0 or Vsb < 0 or g < 0 or ph <= 0 or lm < 0 or Vt0 <= 0:
        raise EntradaInvalida("Kp, φ, Vt0 > 0; VSB, γ, λ ≥ 0")
    tr = Traza()
    with con_precision():
        vt = Vt0 + g * (decimal_sqrt(ph + Vsb) - decimal_sqrt(ph))
        if Vgs <= vt:
            raise EntradaInvalida(f"V_GS = {Vgs} V ≤ V_T = {vt} V (por el efecto cuerpo): el MOS está cortado")
        vov = Vgs - vt
        i_d = Kp / 2 * vov * vov
        gm = Kp * vov
        eta = g / (2 * decimal_sqrt(ph + Vsb))
        gmb = gm * eta
        ro = 1 / (lm * i_d) if lm > 0 else None
        tr.anade("umbral", "V_T = V_T0 + γ(√(φ+V_SB) − √φ)", despues=f"V_T = {vt} V",
                 motivo="el sustrato polarizado ensancha el vaciamiento y sube el umbral")
        tr.anade("gm_gmb", "g_m = K_p(V_GS−V_T); g_mb = η·g_m con η = γ/(2√(φ+V_SB))",
                 despues=f"g_m = {gm} S, g_mb = {gmb} S, η = {eta}",
                 motivo="el sustrato actúa como una segunda puerta, η veces menos eficaz")
    # segundo camino: el motor MOS de producción por diferencias finitas
    with con_precision():
        ctx = make_context()
        p = MOSParams("NMOS", Kp, Vt0, lm, ph, g)
        h = Decimal("1e-8")
        def idd(vg, vb):
            return mos_terminal_currents(Decimal(5) + Vsb, vg + Vsb, Vsb, vb, p, ctx)[0]
        # nodo fuente en V_S = Vsb, sustrato a 0: V_SB = Vsb
        gm_n = (idd(Vgs + h, Decimal(0)) - idd(Vgs - h, Decimal(0))) / (2 * h)
        def i_vb(vb):
            return mos_terminal_currents(Decimal(5) + Vsb, Vgs + Vsb, Vsb, vb, p, ctx)[0]
        gmb_n = (i_vb(h) - i_vb(-h)) / (2 * h)
        id_motor = idd(Vgs, Decimal(0))
        if lm == 0:
            ok = (_cerca(gm_n, gm, Decimal("1e-6")) and _cerca(gmb_n, gmb, Decimal("1e-6"))
                  and _cerca(id_motor, i_d, Decimal("1e-12")))
        else:
            ok = _cerca(gm_n, gm * (1 + lm * Decimal(5)), Decimal("1e-3"))
    det = ("g_m y g_mb del motor MOS (diferencias finitas) coinciden" if ok else
           f"DIFIERE: motor g_m = {gm_n}, g_mb = {gmb_n}")
    return _res(calc, "g_mb = g_m·γ/(2√(φ+V_SB))",
                {"Vt": vt, "ID": i_d, "gm": gm, "gmb": gmb, "eta": eta, "ro": ro,
                 "gm_motor": gm_n, "gmb_motor": gmb_n},
                f"Kp={kp}, VGS={vgs}, VSB={vsb}, Vt0={vt0}, gamma={gamma}", tr, ok, det, "S",
                hipotesis=("saturación", "λ = 0 por defecto"))


# ---------------------------------------------------------------------------
# AC-05: diseño del divisor de puerta
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-mos-diseno", "dispositivos", "MOS: divisor de puerta para un V_GSQ dado",
    (("IDQ", "A"), ("VDD", "V"), ("RD", "ohm"), ("RS", "ohm"), ("K", "A/V2"), ("Vt", "V"),
     ("RG_paralelo", "ohm")),
    ("VGSQ", "VDSQ", "VG", "RB_RA", "RG1", "RG2"),
    "V_GSQ = V_T + √(I_DQ/K); V_G = V_GSQ + I_DQ·R_S; R_G2/R_G1 = V_G/(V_DD − V_G)",
    "saturación, λ = 0, corriente de puerta nula",
    "calc_mos_q_rs con las R de diseño devuelve I_DQ", "AC"))


def calc_mos_diseno(idq: str, vdd: str, rd: str, rs: str, k: str, vt: str,
                    rg_total: str = "1 Mohm"):
    """Relación del divisor y valores ``R_G1``, ``R_G2`` con ``R_G1 + R_G2 = rg_total``."""
    calc = CALC["CI-CALC-mos-diseno"]
    Id, VDD = _q(idq, "A", "IDQ"), _q(vdd, "V", "VDD")
    RD, RS = _q(rd, "ohm", "RD"), _q(rs, "ohm", "RS")
    K = _kfac(k, "K")
    Vt = _q(vt, "V", "Vt")
    Rt = _q(rg_total, "ohm", "RG1+RG2")
    if min(Id, VDD, K, Vt, Rt) <= 0 or RD < 0 or RS <= 0:
        raise EntradaInvalida("IDQ, VDD, K, Vt y RG1+RG2 > 0; RD ≥ 0; RS > 0")
    tr = Traza()
    with con_precision():
        vgs = Vt + decimal_sqrt(Id / K)
        vds = VDD - Id * (RD + RS)
        vg = vgs + Id * RS
        if not (0 < vg < VDD):
            raise EntradaInvalida(f"V_G = {vg} V fuera de (0, V_DD): el diseño no es realizable con esa I_DQ")
        razon = vg / (VDD - vg)                                   # R_G2/R_G1
        rg2 = Rt * vg / VDD
        rg1 = Rt - rg2
        tr.anade("vgs", "V_GSQ = V_T + √(I_DQ/K)", despues=f"V_GSQ = {vgs} V",
                 motivo="se invierte la ecuación de saturación para el sobrevoltaje que da esa corriente")
        tr.anade("vg", "V_G = V_GSQ + I_DQ·R_S", despues=f"V_G = {vg} V, R_G2/R_G1 = {razon}",
                 motivo="la puerta debe quedar por encima de la fuente en V_GS")
        tr.anade("region", "V_DSQ ≥ V_GSQ − V_T", despues=f"V_DSQ = {vds} V frente a {vgs - Vt} V",
                 motivo="el diseño solo vale si el MOS queda en saturación")
    ok_region = vds >= vgs - Vt
    ok, det = False, ""
    with con_precision():
        try:
            r = calc_mos_q_rs(f"{VDD} V", f"{rg1} ohm", f"{rg2} ohm", f"{RD} ohm", f"{RS} ohm", f"{K}", f"{Vt} V")
            ok = _cerca(r.valor["ID"], Id, Decimal("1e-20")) and ok_region
            det = f"calc_mos_q_rs con el divisor diseñado devuelve I_D = {r.valor['ID']} A"
        except EntradaInvalida as exc:
            det = f"la comprobación inversa falló: {exc}"
    if not ok_region:
        det = f"FUERA DE RANGO: V_DSQ < V_GSQ − V_T ⇒ no queda en saturación ({det})"
    return _res(calc, "R_G2/R_G1 = V_G/(V_DD − V_G)",
                {"VGSQ": vgs, "VDSQ": vds, "VG": vg, "RB_RA": razon, "RG1": rg1, "RG2": rg2,
                 "saturacion": ok_region},
                f"IDQ={idq}, VDD={vdd}, RD={rd}, RS={rs}, K={k}, Vt={vt}", tr, ok, det, "Ω",
                hipotesis=("saturación", "λ = 0"))


# ---------------------------------------------------------------------------
# AC-01: linealización y margen de validez
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-linealizacion", "dispositivos", "Modelo lineal en torno a Q y su margen de validez",
    (("modelo", "diodo|bjt|mos"), ("Iq", "A"), ("Vq", "V"), ("n", "1"), ("Vt", "V"), ("tol", "1")),
    ("g", "r", "margen_pos", "margen_neg", "error(dv)"),
    "exponencial: g = (I_q+I_S)/(nV_T), error = |e^x − 1 − x|/|e^x − 1|, x = Δv/(nV_T); "
    "cuadrático: g = 2K(V_GS−V_T), error = |Δv|/|2(V_GS−V_T) + Δv|",
    "una variable, componente sin memoria",
    "g por derivada numérica y el error en el margen reproduce la tolerancia", "AC"))


def calc_linealizacion(modelo: str, iq: str | None = None, n: str = "1", vt: str = "25.85 mV",
                       vov: str | None = None, tol: str = "0.05", k: str | None = None):
    """``g = ∂i/∂v`` en ``Q`` y el mayor ``|Δv|`` con error relativo ≤ ``tol``.

    En el MOS, ``g`` va en siemens si se da ``k`` (A/V²) y dividida entre K si no."""
    calc = CALC["CI-CALC-linealizacion"]
    md = modelo.strip().lower()
    if md not in ("diodo", "bjt", "mos"):
        raise EntradaInvalida("modelo: diodo, bjt o mos")
    tl = _num(tol, "tol")
    if not (0 < tl < 1):
        raise EntradaInvalida("0 < tol < 1")
    tr = Traza()
    with con_precision():
        if md in ("diodo", "bjt"):
            if iq is None:
                raise EntradaInvalida("falta la corriente de polarización Iq")
            Iq = _q(iq, "A", "Iq")
            N, Vt = _num(n, "n"), _q(vt, "V", "Vt")
            if min(Iq, N, Vt) <= 0:
                raise EntradaInvalida("Iq, n y Vt > 0")
            nvt = N * Vt
            g = Iq / nvt
            err = lambda x: ((x.exp() - 1 - x).copy_abs()) / ((x.exp() - 1).copy_abs())
            def margen(signo):
                lo, hi = Decimal("1e-30"), Decimal(40)
                for _ in range(200):
                    mid = (lo + hi) / 2
                    if err(signo * mid) <= tl:
                        lo = mid
                    else:
                        hi = mid
                return signo * lo * nvt
            mp, mn = margen(1), margen(-1)
            tr.anade("g", "g = ∂i/∂v|_Q = I_q/(n·V_T)", despues=f"g = {g} S, r = {1 / g} Ω",
                     motivo="la derivada de la exponencial en el punto de trabajo es la propia corriente "
                            "entre n·V_T")
            tr.anade("margen", "error = |e^x − 1 − x|/|e^x − 1|, x = Δv/(n·V_T)",
                     despues=f"Δv ∈ [{mn} V, +{mp} V] para error ≤ {tl}",
                     motivo="el modelo lineal subestima la subida y sobrestima la bajada: el margen es "
                            "asimétrico; a primer orden Δv ≈ 2·tol·n·V_T")
            f_err = lambda dv: err(dv / nvt)
        else:
            if vov is None:
                raise EntradaInvalida("falta el sobrevoltaje V_GS − V_T")
            Vov = _q(vov, "V", "Vov")
            if Vov <= 0:
                raise EntradaInvalida("V_ov > 0")
            Kk = Decimal(1) if k is None else _kfac(k, "K")   # sin K, g sale dividida entre K
            if Kk <= 0:
                raise EntradaInvalida("K > 0")
            g = 2 * Kk * Vov
            err = lambda dv: abs(dv) / abs(2 * Vov + dv)
            mp = 2 * tl * Vov / (1 - tl)
            mn = -2 * tl * Vov / (1 + tl)
            tr.anade("g", "g = 2K·(V_GS − V_T)", despues=f"g = 2K·{Vov} V" if k is None else f"g = {g} S, r = {1 / g} Ω",
                     motivo="derivada de la ley cuadrática en el punto de trabajo")
            tr.anade("margen", "error = |Δv|/|2(V_GS−V_T) + Δv|",
                     despues=f"Δv ∈ [{mn} V, +{mp} V] para error ≤ {tl}",
                     motivo="el término cuadrático K·Δv² es lo que el modelo lineal ignora")
            f_err = err
    # segundo camino: g por derivada numérica y el error evaluado en cada margen
    with con_precision():
        if md in ("diodo", "bjt"):
            h = Decimal("1e-12")
            i_exp = lambda dv: Iq * ((dv / nvt).exp() - 1)
            g_num = (i_exp(h) - i_exp(-h)) / (2 * h)
            ok = _cerca(g_num, g, Decimal("1e-15"))
        else:
            h = Decimal("1e-12")
            i_cuad = lambda dv: Kk * (Vov + dv) ** 2
            g_num = (i_cuad(h) - i_cuad(-h)) / (2 * h)
            ok = _cerca(g_num, g, Decimal("1e-15"))
        ok = ok and abs(f_err(mp) - tl) <= Decimal("1e-15") and abs(f_err(mn) - tl) <= Decimal("1e-15")
    det = "g por derivada numérica y error = tol en ambos márgenes" if ok else "DIFIERE"
    return _res(calc, "g = ∂i/∂v|_Q; error(Δv) ≤ tol",
                {"modelo": md, "g": g, "r": 1 / g, "margen_pos": mp, "margen_neg": mn,
                 "tol": tl, "simetrico": md == "mos" and False},
                f"{md}, tol={tol}", tr, ok, det, "S",
                hipotesis=("una variable", "sin memoria"))


__all__ = [
    "calc_union_pn", "calc_temperatura_intrinseca", "calc_resistencia_barra", "calc_is_diodo",
    "MOVILIDAD", "movilidad", "GE_BRADLEY", "GE_P_THETA", "GE_P_T_MIN", "GE_P_T_MAX", "GE_P_T_IONIZACION",
    "calc_capacidad_difusion", "calc_zener_peor_caso", "calc_led_serie", "calc_umbral_mos",
    "calc_mos_q_rs", "calc_mos_ron", "calc_mos_subumbral", "calc_mos_gmb", "calc_mos_diseno", "calc_linealizacion",
]


# ---------------------------------------------------------------------------
# 2026-11-29: escalado de r_d y C_d de un diodo ideal muy asimétrico (base corta)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-escalado-diodo", "dispositivos", "Escalado de r_d y C_d al cambiar área, dopado o espesor",
    (("rd", "ohm"), ("Cd", "F"), ("cambio", "txt"), ("factor", "1"), ("a_igual", "txt")),
    ("rd", "Cd", "I_relativa", "tau_relativa"),
    "diodo ideal dominado por el lado poco dopado y de base corta: I_S ∝ A·n_i²·D/(N·W′), τ_t = W′²/(2D); "
    "r_d = V_T/I, C_d = τ_t·I/V_T",
    "C_d de difusión dominante (la de vaciamiento despreciable); base corta (W′ ≪ L); inyección baja",
    "calc_is_diodo + calc_capacidad_difusion con un diodo físico sembrado y escalado", "DE"))


def calc_escalado_diodo(rd: str, cd: str, cambio: str, factor: str, a_igual: str):
    """r_d y C_d del diodo modificado (área, dopado del lado poco dopado o su espesor por ``factor``),
    polarizado a la misma ``corriente`` o a la misma ``tension`` que el original."""
    calc = CALC["CI-CALC-escalado-diodo"]
    RD, CD = _q(rd, "ohm", "r_d"), _q(cd, "F", "C_d")
    F = _num(factor, "factor")
    cambio, a_igual = cambio.strip().lower(), a_igual.strip().lower().replace("ó", "o")
    if cambio not in ("area", "área", "dopado", "espesor") or a_igual not in ("corriente", "tension"):
        raise EntradaInvalida("cambio: area, dopado o espesor; a_igual: corriente o tension")
    if min(RD, CD, F) <= 0:
        raise EntradaInvalida("r_d, C_d y el factor deben ser > 0")
    cambio = "area" if cambio == "área" else cambio
    tr = Traza()
    with con_precision():
        # I_S ∝ A/(N·W′); τ_t ∝ W′²
        k_is = {"area": F, "dopado": 1 / F, "espesor": 1 / F}[cambio]
        k_tau = F * F if cambio == "espesor" else Decimal(1)
        k_i = k_is if a_igual == "tension" else Decimal(1)
        rd_n = RD / k_i
        cd_n = CD * k_tau * k_i
        tr.anade("escalado", "I_S ∝ A·n_i²·D/(N·W′); τ_t = W′²/(2D); r_d = V_T/I; C_d = τ_t/r_d",
                 despues=f"I × {k_i}, τ_t × {k_tau}: r_d = {rd_n} Ω, C_d = {cd_n} F",
                 motivo="a igual tensión la corriente sigue a I_S; a igual corriente r_d no cambia")
    # segundo camino: un diodo físico sembrado (sus valores no importan: solo los cocientes)
    # muy asimétrico de verdad: el término del lado n+ queda en ~1e-11 del total
    base = dict(dn="10 cm2/s", dp="10 cm2/s", ln="100 um", lp="1 cm", na="1e17 cm^-3", nd="1e24 cm^-3",
                area="1e-8 cm2", wp="1 um", wn="1 cm")
    mod = dict(base)
    if cambio == "area":
        mod["area"] = f"{Decimal('1e-8') * F} cm2"
    elif cambio == "dopado":
        mod["na"] = f"{Decimal('1e17') * F} cm^-3"
    else:
        mod["wp"] = f"{F} um"
    def corriente(d):
        return calc_is_diodo(d["dn"], d["dp"], d["ln"], d["lp"], d["na"], d["nd"], d["area"],
                             ni="1e10 cm^-3", wp=d["wp"], wn=d["wn"], v="0.6 V").valor["I"]
    i0, i1 = corriente(base), corriente(mod)
    i_rel = i1 / i0 if a_igual == "tension" else Decimal(1)
    c0 = calc_capacidad_difusion(None, f"{i0} A", ancho_neutro=base["wp"], d=base["dn"])
    c1 = calc_capacidad_difusion(None, f"{i0 * i_rel} A", ancho_neutro=mod["wp"], d=mod["dn"])
    rd2 = RD * c1.valor["rd"] / c0.valor["rd"]
    cd2 = CD * c1.valor["Cd"] / c0.valor["Cd"]
    tol = Decimal("1e-8")
    ok = abs(rd2 - rd_n) <= tol * rd_n and abs(cd2 - cd_n) <= tol * cd_n
    det = f"diodo sembrado: r_d = {rd2} Ω, C_d = {cd2} F"
    return _res(calc, "r_d = V_T/I, C_d = τ_t·I/V_T", {"rd": rd_n, "Cd": cd_n, "I_relativa": k_i, "tau_relativa": k_tau},
                f"rd={rd}, Cd={cd}, {cambio} × {factor} a igual {a_igual}", tr, ok,
                det if ok else "DIFIERE: " + det, "Ω/F",
                hipotesis=("diodo ideal muy asimétrico", "base corta", "C_d de difusión dominante"))
