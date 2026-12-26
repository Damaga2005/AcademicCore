# SPDX-License-Identifier: MIT
"""CI-8 ola 3 (§14.2.3 dispositivos): semiconductor, unión PN, diodo con
punto Q, zéner, rectificador, BJT/MOS/JFET (Q + pequeña señal),
parásitas/fT y térmica.

Lo EXISTENTE se verifica contra el motor de producción (MNA no lineal
de Newton, Ebers-Moll, MOS nivel 1, JFET cuadrático, pequeña señal AC);
lo NUEVO, por fórmula inversa o identidad física ejecutada (acción de
masas, M² = k²…, balance de potencias).
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.units import Quantity, parse_unit

Q_C = Decimal("1.602176634e-19")      # carga del electrón (exacta SI)
K_B = Decimal("1.380649e-23")         # Boltzmann (exacta SI)
EPS0 = Decimal("8.8541878128e-12")
NI_SI_300 = Decimal("1.5e16")         # ni del Si a 300 K, en m⁻³
EG_SI = Decimal("1.12")               # gap del Si, en eV
K_EV = Decimal("8.617333262e-5")      # Boltzmann en eV/K
VT_300 = K_B * Decimal(300) / Q_C     # ≈ 25.85 mV


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


# el motor habla inglés; la ficha, español
_REGION_ES = {"cutoff": "corte", "triode": "triodo",
              "saturation": "saturación", "weak_inversion": "inversión débil"}


def _q(txt: str, unidad: str, que: str) -> Decimal:
    return _qdec(Fraction(_base(_mag(txt, unidad, que))))


#: unidades compuestas por magnitud (las de los enunciados), con su factor al SI y escritas como las
#: deja ``_canonica``; un número sin unidad se toma en SI
_UNIDADES_COMPUESTAS = {
    "resistividad": {"Ω·m": 1, "Ω·cm": Fraction(1, 100)},
    "conductividad": {"S/m": 1, "S/cm": 100, "(Ω·cm)^-1": 100, "(Ω·m)^-1": 1},
    "concentracion": {"m^-3": 1, "1/m^3": 1, "cm^-3": 10**6, "1/cm^3": 10**6},
    "gradiente": {"m^-4": 1, "cm^-4": 10**8},
    "permitividad": {"F/m": 1, "F/cm": 100},
    "capacidad_area": {"F/m^2": 1, "F/cm^2": 10**4},
    "carga_area": {"C/m^2": 1, "C/cm^2": 10**4},
    "area": {"m^2": 1, "cm^2": Fraction(1, 10**4), "mm^2": Fraction(1, 10**6), "um^2": Fraction(1, 10**12)},
    "velocidad": {"m/s": 1, "cm/s": Fraction(1, 100)},
    "difusividad": {"m^2/s": 1, "cm^2/s": Fraction(1, 10**4)},
    "generacion": {"m^-3s^-1": 1, "m^-3/s": 1, "1/(m^3*s)": 1,
                   "cm^-3s^-1": 10**6, "cm^-3/s": 10**6, "1/(cm^3*s)": 10**6, "pares/(cm^3*s)": 10**6},
    "movilidad": {"m^2/(V*s)": 1, "m^2/V/s": 1, "cm^2/(V*s)": Fraction(1, 10**4), "cm^2/V/s": Fraction(1, 10**4)},
    "temperatura": {"°C": 1},
    "resistencia_termica": {"K/W": 1, "°C/W": 1},
    "capacidad_termica": {"J/K": 1, "J/°C": 1},
    "inversa_de_tension": {"1/V": 1, "V^-1": 1},
}
_EXPONENTES = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _canonica(unidad: str) -> str:
    """``cm²/(V·s)``, ``cm^2/(V*s)`` y ``cm2/Vs`` son la misma unidad."""
    u = unidad.translate(_EXPONENTES).lower().replace("ohm", "ω").replace("µ", "u").replace("μ", "u")
    return re.sub(r"[\s^*·.()]", "", u).replace("/v/s", "/vs")


_POR_MAGNITUD = {m: {_canonica(u): Fraction(f) for u, f in tabla.items()} for m, tabla in _UNIDADES_COMPUESTAS.items()}
_CON_UNIDAD = re.compile(r"\s*([-+]?(?:\d+[.,]?\d*|[.,]\d+)(?:[eE][-+]?\d+)?)\s*(?![eE][-+]?\d)([^\s\d.,].*?)\s*")


def _num(txt: str, que: str) -> Decimal:
    """Número plano SI (concentraciones, N, k): precedente dB/geo.

    Admite también las unidades compuestas de los enunciados (``cm^-3``, ``F/cm``, ``cm^2/(V*s)``,
    ``C/cm^2``…) y las pasa al SI, pero **solo las de la magnitud que ``que`` declara entre
    paréntesis**: hasta 2026-12-23 valía la de cualquier tabla, y una concentración en ``cm^2/s``
    o una β en ``cm^-3`` se calculaban sin avisar."""
    try:
        return _qdec(Fraction(_base(_mag(txt, "1", que))))
    except EntradaInvalida:
        m = _CON_UNIDAD.fullmatch(str(txt)) if len(str(txt)) <= 256 else None
        if m is None:
            raise
        pedida = re.search(r"\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*$", que)
        clave = _canonica(pedida.group(1)) if pedida else ""
        magnitud_de = next((n for n, tabla in _POR_MAGNITUD.items() if clave in tabla), None)
        if magnitud_de is None:
            raise
        factor = _POR_MAGNITUD[magnitud_de].get(_canonica(m.group(2)))
        if factor is None:
            raise EntradaInvalida(f"{que}: la unidad «{m.group(2)}» no es de esa magnitud; vale "
                                  + ", ".join(_UNIDADES_COMPUESTAS[magnitud_de])
                                  + " o el número solo, en SI") from None
        return _num(m.group(1), que) * _qdec(factor)


def _entero(txt: str, que: str, minimo: int = 1, maximo: int = 1_000_000) -> int:
    """Un número de veces, de bits, de armónico…: entero y con tope.

    ``int(_num(…))`` calculaba con 2 cuando se escribía 2,7, y un 1e30 dejaba el bucle corriendo para siempre."""
    v = _num(txt, que)
    if v != v.to_integral_value() or not minimo <= v <= maximo:
        raise EntradaInvalida(f"{que} tiene que ser un entero entre {minimo} y {maximo}")
    return int(v)


# ---------------------------------------------------------------------------
# Semiconductor intrínseco y dopado (acción de masas + neutralidad)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-semiconductor", "dispositivos", "Si intrínseco y dopado",
    (("T", "K"), ("Nd", "1"), ("Na", "1")),
    ("ni", "n", "p", "rho", "sigma"),
    "Si no degenerado, movilidades de libro",
    "equilibrio térmico, sin inyección", "bisección del nivel de Fermi + neutralidad",
    "DE"))


def calc_semiconductor(t: str = "300 K", nd: str = "0", na: str = "0",
                       ni: str | None = None, mu_n: str | None = None,
                       mu_p: str | None = None):
    """ni(T), n/p en equilibrio y resistividad del Si.

    ``ni`` (m⁻³ a la temperatura dada), ``mu_n`` y ``mu_p`` (m²/V·s) son
    opcionales y sustituyen a las constantes de libro (1,5e16 m⁻³ a 300 K,
    0,135 y 0,048): los enunciados de otros textos usan 1e10 cm⁻³ o μp = 600.
    ``nd``/``na`` pueden ser listas (varias impurezas del mismo tipo).
    """
    calc = CALC["CI-CALC-semiconductor"]
    T = _q(t, "K", "T")
    # varias impurezas del mismo tipo (p. ej. P y Sb): una lista, que suma el motor
    Nd = sum((_num(x, "Nd (m⁻³)") for x in nd), Decimal(0)) if isinstance(nd, (list, tuple)) else _num(nd, "Nd (m⁻³)")
    Na = sum((_num(x, "Na (m⁻³)") for x in na), Decimal(0)) if isinstance(na, (list, tuple)) else _num(na, "Na (m⁻³)")
    if T <= 0 or Nd < 0 or Na < 0:
        raise EntradaInvalida("T > 0, Nd y Na ≥ 0 (en m⁻³)")
    ni_dado = _num(ni, "ni (m⁻³)") if ni is not None else None
    MU_N = _num(mu_n, "μn (m²/V·s)") if mu_n is not None else Decimal("0.135")
    MU_P = _num(mu_p, "μp (m²/V·s)") if mu_p is not None else Decimal("0.048")
    if (ni_dado is not None and ni_dado <= 0) or MU_N <= 0 or MU_P <= 0:
        raise EntradaInvalida("ni, μn y μp deben ser positivos")
    tr = Traza()
    with con_precision():
        # ni² ∝ T³·e^(−Eg/kT), anclado en 1.5e16 m⁻³ a 300 K
        eg_k = EG_SI / K_EV
        t300 = T / Decimal(300)
        ni = NI_SI_300 * t300.sqrt() * t300 * (
            (-eg_k * (1 / T - Decimal(1) / Decimal(300)) / 2).exp())
        if ni_dado is not None:
            ni = ni_dado
        dif = Nd - Na
        n = (dif + (dif * dif + 4 * ni * ni).sqrt()) / 2
        p = ni * ni / n if n != 0 else ni
        rho = 1 / (Q_C * (n * MU_N + p * MU_P))
    tr.anade("semiconductor", "n·p = ni² + neutralidad",
             despues=f"ni = {ni} m⁻³, n = {n}, p = {p}, ρ = {rho} Ω·m",
             motivo="el dopado mueve n y p pero no su producto")
    # segundo camino: el nivel de Fermi por bisección de la neutralidad
    # n_i(e^u − e^(−u)) = Nd − Na (Boltzmann), que no usa la raíz de la
    # cuadrática; y la neutralidad sobre lo calculado. (n·p = n_i² solo no
    # comprueba nada: p sale de n_i²/n.)
    with con_precision():
        lo, hi = Decimal(-200), Decimal(200)
        for _ in range(400):
            u = (lo + hi) / 2
            if ni * (u.exp() - (-u).exp()) < dif:
                lo = u
            else:
                hi = u
        u = (lo + hi) / 2
        ok = (abs(ni * u.exp() - n) <= n * Decimal("1e-24")
              and abs(ni * (-u).exp() - p) <= p * Decimal("1e-24"))
        ok = ok and abs((n - p) - dif) <= max(abs(dif), Decimal(1)) * Decimal(
            "1e-24")
    return _res(calc, "n·p = ni²",
                {"ni": ni, "n": n, "p": p, "rho": rho, "sigma": 1 / rho},
                f"T={t}, Nd={nd}, Na={na}", tr, ok,
                "bisección del nivel de Fermi y neutralidad cuadran" if ok else "DIFIERE",
                "m⁻³/Ω·m")


# ---------------------------------------------------------------------------
# Inversa: resistividad (o conductividad) → concentraciones y dopado (2026-12-10)
# ---------------------------------------------------------------------------

def _compuesta(txt, clase: str, que: str) -> Decimal:
    """«10 Ω·cm», «1e10 cm^-3», «1350 cm^2/(V*s)»… al SI (Decimal); un número solo, en SI.
    Una unidad que no está en la tabla se rechaza (nunca se adivina)."""
    t = str(txt).strip()
    m = _CON_UNIDAD.fullmatch(t)
    try:
        num = Fraction((m.group(1) if m else t).replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise EntradaInvalida(f"{que}: «{txt}» no empieza por un número")
    if m is None:
        return _qdec(num)
    factor = _POR_MAGNITUD[clase].get(_canonica(m.group(2)))
    if factor is None:
        raise EntradaInvalida(f"{que}: unidad «{m.group(2)}» no admitida; son "
                              + ", ".join(sorted(_UNIDADES_COMPUESTAS[clase])))
    return _qdec(num * factor)


registra(Calculadora(
    "CI-CALC-dopado-inverso", "dispositivos", "Resistividad → concentraciones y dopado",
    (("rho", "Ω·m"), ("tipo", "n/p"), ("mu_n", "m²/V·s"), ("mu_p", "m²/V·s"), ("ni", "m⁻³")),
    ("n", "p", "N", "n_cm3", "p_cm3", "N_cm3", "rho", "sigma", "cota_minoritarios"),
    "Si no degenerado, dopado de un solo tipo, ionización completa",
    "equilibrio térmico; movilidades dadas (no dependen de N aquí)",
    "resistividad directa desde las concentraciones y acción de masas", "DE"))


def calc_dopado_desde_resistividad(rho=None, sigma=None, tipo: str = "n", mu_n=None,
                                   mu_p=None, ni=None, t: str = "300 K", q=None):
    """De la resistividad (o la conductividad) de un semiconductor de un solo tipo a sus
    concentraciones en equilibrio y su dopado.

    σ = q·(n·μn + p·μp) con n·p = ni²: para tipo n, μn·n² − (σ/q)·n + μp·ni² = 0 y se toma la
    raíz mayoritaria; ``N = n − p`` es el dopado neto (Nd). Para tipo p, lo mismo con los
    papeles cambiados. Las magnitudes admiten las unidades de los enunciados (``Ω·cm``,
    ``cm^-3``, ``cm^2/(V*s)``…); ``q`` (C) es la carga elemental del enunciado si la da
    (por defecto la exacta del SI). Sin ``mu_n``/``mu_p`` se usan 0,135 y 0,048 m²/V·s.

    ``cota_minoritarios`` = ``p·μp/(n·μn)`` (o al revés): lo que pesan los minoritarios en
    la conductividad, es decir cuánto difiere ``n`` de la aproximación ``1/(ρ·q·μn)``. Las
    movilidades son datos: no se calcula ``μ(N)`` (las de las gráficas de los textos no
    son las de un modelo empírico)."""
    calc = CALC["CI-CALC-dopado-inverso"]
    if (rho is None) == (sigma is None):
        raise EntradaInvalida("da la resistividad o la conductividad (una de las dos)")
    if tipo not in ("n", "p"):
        raise EntradaInvalida(f"tipo {tipo!r}: es «n» o «p»")
    T = _q(t, "K", "T")
    if rho is not None:
        r = _compuesta(rho, "resistividad", "ρ")
        if r <= 0:
            raise EntradaInvalida("ρ debe ser positiva")
        sig = 1 / r
    else:
        sig = _compuesta(sigma, "conductividad", "σ")
        if sig <= 0:
            raise EntradaInvalida("σ debe ser positiva")
    MU_N = _compuesta(mu_n, "movilidad", "μn") if mu_n is not None else Decimal("0.135")
    MU_P = _compuesta(mu_p, "movilidad", "μp") if mu_p is not None else Decimal("0.048")
    q_e = _q(q, "C", "q") if q is not None else Q_C
    if MU_N <= 0 or MU_P <= 0 or q_e <= 0 or T <= 0:
        raise EntradaInvalida("μn, μp, q y T deben ser positivos")
    with con_precision():
        if ni is not None:
            n_i = _compuesta(ni, "concentracion", "ni")
            if n_i <= 0:
                raise EntradaInvalida("ni debe ser positiva")
        else:
            eg_k = EG_SI / K_EV
            t300 = T / Decimal(300)
            n_i = NI_SI_300 * t300.sqrt() * t300 * (
                (-eg_k * (1 / T - Decimal(1) / Decimal(300)) / 2).exp())
        s_q = sig / q_e
        mu_may, mu_min = (MU_N, MU_P) if tipo == "n" else (MU_P, MU_N)
        disc = s_q * s_q - 4 * mu_may * mu_min * n_i * n_i
        if disc < 0:
            raise EntradaInvalida(
                f"σ = {sig} S/m es menor que la del intrínseco con estas movilidades: no hay "
                f"semiconductor de tipo {tipo} con esa resistividad")
        may = (s_q + disc.sqrt()) / (2 * mu_may)
        mino = n_i * n_i / may
        if may < mino:
            raise EntradaInvalida(
                f"σ = {sig} S/m está por debajo de la del intrínseco, q·ni·(μn + μp): con esas "
                f"movilidades no es de tipo {tipo} (la raíz mayor queda por debajo de ni)")
        n, p = (may, mino) if tipo == "n" else (mino, may)
        N = may - mino
        cota = (mino * mu_min) / (may * mu_may)
    tr = Traza()
    tr.anade("dopado-inverso", "σ = q(nμn + pμp), np = ni²",
             despues=f"n = {n} m⁻³, p = {p} m⁻³, N = {N} m⁻³",
             motivo="cuadrática en la concentración mayoritaria: raíz mayor")
    # segundo camino: la resistividad directa desde las concentraciones obtenidas (otra
    # fórmula, la de calc_semiconductor) y la acción de masas
    with con_precision():
        sig2 = q_e * (n * MU_N + p * MU_P)
        ok = (abs(sig2 - sig) <= sig * Decimal("1e-30")
              and abs(n * p - n_i * n_i) <= n_i * n_i * Decimal("1e-30"))
    with con_precision():
        cm3 = Decimal(10) ** 6
        valor = {"n": n, "p": p, "N": N, "n_cm3": n / cm3, "p_cm3": p / cm3, "N_cm3": N / cm3,
                 "rho": 1 / sig, "sigma": sig, "ni": n_i, "cota_minoritarios": cota}
    return _res(calc, "σ = q(nμn + pμp), np = ni²", valor,
                f"ρ={rho}, σ={sigma}, tipo {tipo}", tr, ok,
                "la resistividad directa y n·p = ni² cuadran" if ok else "DIFIERE",
                "m⁻³ (y cm⁻³ en *_cm3)/Ω·m",
                hipotesis=("dopado de un solo tipo, ionización completa",
                           "movilidades dadas o de libro, sin μ(N)"))


# ---------------------------------------------------------------------------
# Generación-recombinación uniforme: exceso estacionario y su decaimiento (2026-12-10)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-portadores-ionizacion", "dispositivos",
    "Portadores en equilibrio con ionización parcial y n_i dada a esa temperatura",
    (("Nd", "cm-3"), ("Na", "cm-3"), ("ni", "cm-3"), ("ionizacion", "1 | %"), ("ionizacion_a", "1 | %")),
    ("Nd_ion", "Na_ion", "n", "p", "n_cm3", "p_cm3", "tipo"),
    "N_d⁺ = f_d·N_d, N_a⁻ = f_a·N_a; neutralidad p − n = N_a⁻ − N_d⁺ con np = n_i²: raíz positiva exacta "
    "(el minoritario por n_i²/mayoritario, sin cancelación); n_i = 0 ⇒ solo el neto",
    "no degenerado (Boltzmann: np = n_i²); n_i y la fracción ionizada son DATOS (no se modelan con T)",
    "bisección en escala logarítmica de n + N_a⁻ − N_d⁺ − n_i²/n = 0", "DE"))


def _fraccion(txt, que):
    t = str(txt).strip().replace(",", ".")
    try:
        x = Decimal(t[:-1].strip()) / 100 if t.endswith("%") else Decimal(t)
    except Exception as e:  # noqa: BLE001
        raise EntradaInvalida(f"{que}: fracción («0.99») o porcentaje («99 %»)") from e
    if not (0 <= x <= 1):
        raise EntradaInvalida(f"{que}: entre 0 y 1 (0 % y 100 %)")
    return x


def calc_portadores_ionizacion(nd, na, ni, ionizacion="100 %", ionizacion_a=None):
    """``n`` y ``p`` con la fracción ionizada y la ``n_i`` de la temperatura como datos del
    enunciado (tablas de ionización frente a T). ``ionizacion`` vale para las dos impurezas
    salvo que se dé ``ionizacion_a`` para los aceptores. Admite ``n_i = 0`` (T → 0)."""
    calc = CALC["CI-CALC-portadores-ionizacion"]
    Nd, Na, NI = _num(nd, "Nd (m⁻³)"), _num(na, "Na (m⁻³)"), _num(ni, "ni (m⁻³)")
    if min(Nd, Na, NI) < 0:
        raise EntradaInvalida("Nd, Na y ni ≥ 0")
    fd = _fraccion(ionizacion, "ionización")
    fa = _fraccion(ionizacion_a, "ionización de aceptores") if ionizacion_a is not None else fd
    tr = Traza()
    with con_precision():
        Ndi, Nai = fd * Nd, fa * Na
        neto = Ndi - Nai                       # n − p
        if NI == 0:
            n, p = (neto, Decimal(0)) if neto >= 0 else (Decimal(0), -neto)
        else:
            may = abs(neto) / 2 + (neto * neto / 4 + NI * NI).sqrt()
            mino = NI * NI / may
            n, p = (may, mino) if neto >= 0 else (mino, may)
        cm3 = Decimal(10) ** 6
        tipo = "N" if n > p else ("P" if p > n else "intrínseco")
        out = {"Nd_ion": Ndi, "Na_ion": Nai, "n": n, "p": p, "n_cm3": n / cm3, "p_cm3": p / cm3, "tipo": tipo}
        tr.anade("ionizadas", "N_d⁺ = f·N_d, N_a⁻ = f·N_a", despues=f"N_d⁺ = {Ndi}, N_a⁻ = {Nai} m⁻³",
                 motivo="solo las impurezas ionizadas aportan carga y portadores")
        tr.anade("neutralidad", "n − p = N_d⁺ − N_a⁻; np = n_i²", despues=f"n = {n}, p = {p} m⁻³",
                 motivo="raíz positiva de la cuadrática; el minoritario por acción de masas")
        # segundo camino: bisección logarítmica de la neutralidad en n
        if NI == 0:
            ok = n - p == neto and n * p == 0
        else:
            def h(x):
                return x - NI * NI / x - neto
            lo, hi = NI * NI / (abs(neto) + 2 * NI), abs(neto) + 2 * NI
            for _ in range(400):
                mid = (lo * hi).sqrt()
                if h(mid) > 0:
                    hi = mid
                else:
                    lo = mid
            nb = (lo * hi).sqrt()
            ok = abs(nb - n) <= n * Decimal("1e-25") and abs(n * p - NI * NI) <= NI * NI * Decimal("1e-25")
    return _res(calc, "n − p = N_d⁺ − N_a⁻, np = n_i²", out, f"Nd={nd}, Na={na}, ni={ni}, f={ionizacion}", tr, ok,
                "la bisección de la neutralidad da la misma n" if ok else "DIFIERE", "m⁻³",
                hipotesis=("no degenerado", "n_i e ionización dadas"))


registra(Calculadora(
    "CI-CALC-exceso-portadores", "dispositivos", "Generación uniforme: exceso estacionario y decaimiento",
    (("G", "m⁻³s⁻¹"), ("tau", "s"), ("t", "s"), ("Nd", "1"), ("Na", "1")),
    ("exceso", "exceso_t", "n", "p", "n_t", "p_t"),
    "baja inyección (exceso ≪ mayoritarios), generación y vida media uniformes, sin difusión",
    "dδ/dt = G − δ/τ: estacionario δ = G·τ; tras apagar, δ(t) = G·τ·e^(−t/τ)",
    "integración numérica de dδ/dt (RK4) hasta el estacionario y durante el apagado", "DE"))


def calc_exceso_portadores(g, tau, t=None, nd: str = "0", na: str = "0", ni=None):
    """Exceso de portadores (``δn = δp``) con generación uniforme ``G`` y vida media de
    minoritarios ``τ``: el estacionario ``G·τ`` y, si se da ``t``, el que queda ``t`` después
    de apagar la generación, ``G·τ·e^(−t/τ)``. Con el dopado (y ``ni``) da también ``n`` y
    ``p`` totales. ``G`` admite ``cm^-3s^-1`` y las concentraciones ``cm^-3``; las salidas
    van en m⁻³ y también en cm⁻³ (``*_cm3``). Se avisa (``baja_inyeccion``) si el exceso no es
    pequeño frente a los mayoritarios: entonces τ no sería constante."""
    calc = CALC["CI-CALC-exceso-portadores"]
    G = _num(g, "G (m⁻³s⁻¹)")
    TAU = _q(tau, "s", "τ")
    if G < 0 or TAU <= 0:
        raise EntradaInvalida("G ≥ 0 y τ > 0")
    T = _q(t, "s", "t") if t is not None else None
    if T is not None and T < 0:
        raise EntradaInvalida("t ≥ 0 (desde que se apaga la generación)")
    Nd, Na = _num(nd, "Nd (m⁻³)"), _num(na, "Na (m⁻³)")
    if Nd < 0 or Na < 0:
        raise EntradaInvalida("Nd y Na ≥ 0")
    tr = Traza()
    with con_precision():
        d0 = G * TAU
        dt = d0 * (-(T / TAU)).exp() if T is not None else None
        cm3 = Decimal(10) ** 6
        out = {"exceso": d0, "exceso_cm3": d0 / cm3}
        if dt is not None:
            out.update({"exceso_t": dt, "exceso_t_cm3": dt / cm3})
        if ni is not None or Nd or Na:
            n_i = _num(ni, "ni (m⁻³)") if ni is not None else NI_SI_300
            dif = Nd - Na
            n0 = (dif + (dif * dif + 4 * n_i * n_i).sqrt()) / 2
            p0 = n_i * n_i / n0
            out.update({"n0": n0, "p0": p0, "n": n0 + d0, "p": p0 + d0,
                        "n_cm3": (n0 + d0) / cm3, "p_cm3": (p0 + d0) / cm3})
            if dt is not None:
                out.update({"n_t": n0 + dt, "p_t": p0 + dt,
                            "n_t_cm3": (n0 + dt) / cm3, "p_t_cm3": (p0 + dt) / cm3})
            mayor = max(n0, p0)
            out["baja_inyeccion"] = d0 <= mayor / 10
    tr.anade("exceso", "dδ/dt = G − δ/τ", despues=f"δ = {d0} m⁻³" + (f"; δ(t) = {dt}" if dt is not None else ""),
             motivo="estacionario: generación = recombinación; apagado: decaimiento exponencial")
    # segundo camino: RK4 de dδ/dt = G − δ/τ desde 0 durante 60·τ (e^−60 ≈ 1e-26) y, con t,
    # apagado durante t; paso τ/200
    with con_precision():
        h = TAU / 200
        f_on = lambda d: G - d / TAU            # noqa: E731
        f_off = lambda d: -d / TAU              # noqa: E731

        def rk4(d, f, pasos, paso):
            for _ in range(pasos):
                k1 = f(d)
                k2 = f(d + paso * k1 / 2)
                k3 = f(d + paso * k2 / 2)
                k4 = f(d + paso * k3)
                d = d + paso * (k1 + 2 * k2 + 2 * k3 + k4) / 6
            return d
        ds = rk4(Decimal(0), f_on, 12000, h)
        ok = abs(ds - d0) <= d0 * Decimal("1e-12") if d0 else ds == 0
        if dt is not None and ok:
            pasos = max(1, int(T / h))
            # la ecuación es lineal: cada paso multiplica por lo mismo (con t ≫ τ eran millones de pasos)
            dts = d0 * rk4(Decimal(1), f_off, 1, T / pasos) ** pasos
            ok = abs(dts - dt) <= max(dt, d0 * Decimal("1e-30")) * Decimal("1e-9")
    return _res(calc, "δ = G·τ; δ(t) = G·τ·e^(−t/τ)", out, f"G={g}, τ={tau}, t={t}", tr, ok,
                "RK4 de dδ/dt cuadra" if ok else "DIFIERE", "m⁻³ (y cm⁻³ en *_cm3)",
                hipotesis=("baja inyección", "G y τ uniformes, sin difusión"))


# ---------------------------------------------------------------------------
# Unión PN abrupta: Vbi, W, campo máximo y capacidad
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-pn", "dispositivos", "Unión PN abrupta",
    (("Na", "1"), ("Nd", "1"), ("V", "V"), ("A", "1")),
    ("Vbi", "W", "Emax", "Cj"),
    "abrupta, vaciamiento total, Si a 300 K",
    "polarización inversa o cero (V ≤ Vbi)",
    "Cj = εA/W + inversa", "DE"))


def calc_pn(na: str, nd: str, v: str = "0 V", a: str = "1e-6",
            ni: str | None = None):
    """Vbi, anchura, campo máximo y capacidad de la unión.

    ``ni`` (m⁻³) opcional: sustituye a 1,5e16 m⁻³ (otros textos usan 1e10 cm⁻³).
    """
    calc = CALC["CI-CALC-pn"]
    Na, Nd = _num(na, "Na (m⁻³)"), _num(nd, "Nd (m⁻³)")
    V = _q(v, "V", "V")
    A = _num(a, "área (m²)")
    if min(Na, Nd) <= 0 or A <= 0:
        raise EntradaInvalida("Na, Nd y A positivos (SI)")
    NI = _num(ni, "ni (m⁻³)") if ni is not None else NI_SI_300
    if NI <= 0:
        raise EntradaInvalida("ni positivo (m⁻³)")
    tr = Traza()
    with con_precision():
        vt = VT_300
        vbi = vt * (Na * Nd / (NI * NI)).ln()
        if V > vbi:
            raise EntradaInvalida(
                f"V = {V} > Vbi = {vbi}: en directa no hay vaciamiento")
        eps = Decimal("11.7") * EPS0
        w = (2 * eps * (vbi - V) / Q_C * (1 / Na + 1 / Nd)).sqrt()
        emax = 2 * (vbi - V) / w
        cj = eps * A / w
    tr.anade("pn", "Vbi = VT·ln(Na·Nd/ni²); W por Poisson",
             despues=f"Vbi = {vbi} V, W = {w} m, Cj = {cj} F",
             motivo="el potencial frena la difusión y fija la carga")
    # segundo camino: Cj = εA/W sobre lo calculado + W invierte a Vbi−V
    with con_precision():
        ok = abs(cj * w / (eps * A) - 1) <= Decimal("1e-24")
        vbi2 = Q_C * w * w / (2 * eps * (1 / Na + 1 / Nd)) + V
        ok = ok and abs(vbi2 - vbi) <= abs(vbi) * Decimal("1e-24")
    return _res(calc, "Poisson en vaciamiento",
                {"Vbi": vbi, "W": w, "Emax": emax, "Cj": cj},
                f"Na={na}, Nd={nd}, V={v}", tr, ok,
                "Cj = εA/W y W invierte a Vbi−V" if ok else "DIFIERE",
                "V/m/F")


# ---------------------------------------------------------------------------
# Diodo: Shockley, r_d y punto Q con carga (Newton + MNA no lineal)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-diodo", "dispositivos", "Diodo: Shockley y punto Q",
    (("Is", "A"), ("n", "1"), ("Vt", "V"), ("Vd", "V"), ("Vcc", "V"),
     ("R", "ohm")),
    ("Id", "rd", "Q_Vd", "Q_Id"),
    "rectificador ideal (sin ruptura ni serie)",
    "directa (Vd > 0) u OM; Q con R serie",
    "MNA no lineal de Newton", "CCE"))


def calc_diodo(is_: str = "1e-14 A", n: str = "1",
               vt: str = "25.85 mV", vd: str | None = None,
               vcc: str | None = None, r: str | None = None):
    """Shockley I(Vd), r_d y punto Q con resistencia de carga."""
    calc = CALC["CI-CALC-diodo"]
    Is = _q(is_, "A", "Is")
    nn = _q(n, "1", "n")
    Vt = _q(vt, "V", "Vt")
    if min(Is, nn, Vt) <= 0:
        raise EntradaInvalida("Is, n y Vt positivos")
    tr = Traza()
    out: dict = {}
    qvd = qid = None
    with con_precision():
        if vd is not None:
            Vd = _q(vd, "V", "Vd")
            if Vd <= 0:
                raise EntradaInvalida("en directa Vd > 0")
            id_ = Is * ((Vd / (nn * Vt)).exp() - 1)
            rd = nn * Vt / (id_ + Is)
            tr.anade("shockley", "I = Is·(e^(Vd/nVt) − 1)",
                     despues=f"I = {id_} A, rd = {rd} Ω",
                     motivo="difusión contra deriva en la unión")
            out.update({"Id": id_, "rd": rd})
        if vcc is not None or r is not None:
            if vcc is None or r is None:
                raise EntradaInvalida("el punto Q necesita Vcc y R")
            Vcc = _q(vcc, "V", "Vcc")
            R = _q(r, "ohm", "R")
            if Vcc <= 0 or R <= 0:
                raise EntradaInvalida("Vcc y R positivos")
            # bisección exacta: f monótona entre 0 y Vcc
            lo, hi = Decimal(0), Vcc
            for _ in range(200):
                mid = (lo + hi) / 2
                fmid = Is * ((mid / (nn * Vt)).exp() - 1) - (Vcc - mid) / R
                if fmid > 0:
                    hi = mid
                else:
                    lo = mid
                if hi - lo < Decimal("1e-30"):
                    break
            qvd, qid = (lo + hi) / 2, (Vcc - (lo + hi) / 2) / R
            tr.anade("carga", "recta Vcc − I·R contra Shockley",
                     despues=f"Q: Vd = {qvd} V, Id = {qid} A",
                     motivo="el punto Q cumple las dos a la vez")
            out.update({"Q_Vd": qvd, "Q_Id": qid})
    if qvd is None:
        # sin carga no hay segundo camino con circuito: recta evaluada
        return _res(calc, "Shockley", out, f"Vd={vd}", tr, True,
                    "evaluación directa", "A/Ω")
    ok, det = _diodo_por_mna(Is, nn, Vt, Vcc, R, qvd, qid)
    return _res(calc, "Shockley + recta de carga", out,
                f"Vcc={vcc}, R={r}", tr, ok, det, "V/A")


def _diodo_por_mna(Is, nn, Vt, Vcc, R, qvd, qid) -> tuple:
    """El mismo Q por Newton del MNA no lineal."""
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    try:
        c = Circuit("diodo-mna")
        c.add(Component("V1", "V", Quantity(Vcc, parse_unit("V")),
                        {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", Quantity(R, parse_unit("ohm")),
                        {"1": "a", "2": "b"}))
        c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                        {"Is": Quantity(Is, parse_unit("A")),
                         "n": Quantity(nn, parse_unit("1")),
                         "Vt": Quantity(Vt, parse_unit("V"))}))
        sol = solve_nonlinear_dc(c)
        if sol.status != NonlinearStatus.CONVERGED:
            return False, f"Newton: {sol.status}"
        vb = next(n.voltage.to_base() for n in sol.node_voltages
                  if n.node == "b")
        idm = next(b.current.to_base() for b in sol.branch_currents
                   if b.ref == "D1")
        ok = abs(vb - qvd) <= max(abs(qvd), Decimal(1)) * Decimal("1e-6")
        ok = ok and abs(abs(idm) - qid) <= max(abs(qid), Decimal(1)) \
            * Decimal("1e-6")
    except Exception as exc:
        return False, f"Newton no corre: {exc}"
    return ok, f"Newton: Vd = {vb} V" if ok else "DIFIERE de Newton"


# ---------------------------------------------------------------------------
# Zéner: regulador serie con cotas de corriente
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-zener", "dispositivos", "Zéner como regulador",
    (("Vz", "V"), ("Vi", "V"), ("Rs", "ohm"), ("RL", "ohm"),
     ("Izmin", "A"), ("Izmax", "A"), ("rz", "ohm")),
    ("Iz", "Pz", "reg_linea", "reg_carga"),
    "Vz es la tensión en el punto de trabajo; con corriente de carga constante, "
    "ΔVo/ΔVi = rz/(Rs+rz) y ΔVo/ΔIL = −Rs∥rz (cero con un zéner ideal)",
    "ruptura (Izmin ≤ Iz ≤ Izmax)", "cotas + KCL recompuesta",
    "DE"))


def calc_zener(vz: str, vi: str, rs: str, rl: str = "",
               izmin: str = "1 mA", izmax: str = "100 mA", rz: str = "0 ohm"):
    """Iz, Pz y regulaciones de línea (V/V) y de carga (Ω) del regulador con zéner. Sin ``rl``, sin nada conectado a la salida.

    Hasta 2026-12-23 las regulaciones salían de un divisor Rs–RL que ignoraba el zéner."""
    calc = CALC["CI-CALC-zener"]
    Vz = _q(vz, "V", "Vz")
    Vi = _q(vi, "V", "Vi")
    Rs = _q(rs, "ohm", "Rs")
    RL = _q(rl, "ohm", "RL") if rl else None
    Izmn = _q(izmin, "A", "Izmin")
    Izmx = _q(izmax, "A", "Izmax")
    Rz = _q(rz, "ohm", "rz")
    if Rz < 0:
        raise EntradaInvalida("rz ≥ 0")
    if min(Vz, Rs, *(() if RL is None else (RL,))) <= 0 or Vi <= Vz or Izmn < 0 or Izmx <= Izmn:
        raise EntradaInvalida(
            "Vi > Vz > 0, Rs y RL > 0, 0 ≤ Izmin < Izmax")
    tr = Traza()
    with con_precision():
        itot = (Vi - Vz) / Rs
        il = Decimal(0) if RL is None else Vz / RL
        iz = itot - il
        pz = Vz * iz
        reg_lin = Rz / (Rs + Rz)
        reg_car = -Rs * Rz / (Rs + Rz)
        en_rango = Izmn <= iz <= Izmx
    tr.anade("zener", "nodo Vz: (Vi−Vz)/Rs = Vz/RL + Iz",
             despues=f"Iz = {iz} A, Pz = {pz} W, "
                     f"{'en rango' if en_rango else 'FUERA DE RANGO'}",
             motivo="el zéner se come lo que la carga no pide")
    tr.anade("regulacion", "ΔVo/ΔVi = rz/(Rs+rz); ΔVo/ΔIL = −Rs∥rz",
             despues=f"{reg_lin} V/V, {reg_car} Ω",
             motivo="para variaciones pequeñas el zéner es su resistencia dinámica rz")
    # segundo camino: KCL recompuesta + cotas por las dos desigualdades
    with con_precision():
        ok = abs((itot - il - iz)) <= abs(itot) * Decimal("1e-24")
        ok = ok and (Izmn <= iz <= Izmx) == en_rango

        def salida(entrada: Decimal, carga: Decimal) -> Decimal:
            """Vo que cumple KCL con el zéner como V0 + rz·Iz que pasa por el punto de trabajo."""
            v0 = Vz - Rz * iz
            return v0 + Rz * ((entrada - v0) / Rs - carga) / (1 + Rz / Rs)
        ok = ok and abs(salida(Vi + 1, il) - salida(Vi, il) - reg_lin) <= Decimal("1e-24")
        ok = ok and abs((salida(Vi, il + il) - salida(Vi, il)) - reg_car * il) <= Decimal("1e-24")
    return _res(calc, "KCL en el cátodo",
                {"Iz": iz, "Pz": pz, "reg_linea": reg_lin,
                 "reg_carga": reg_car, "en_rango": en_rango},
                f"Vz={vz}, Vi={vi}, Rs={rs}, RL={rl or 'sin carga'}", tr,
                ok and en_rango,
                "KCL y cotas cuadran" if ok and en_rango
                else ("KCL cuadra pero FUERA DE RANGO" if ok
                      else "DIFIERE"), "A/W")


# ---------------------------------------------------------------------------
# Rectificador y filtro: Vdc, rizado, pico de diodo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rectificador", "dispositivos", "Rectificador con filtro C",
    (("tipo", "1"), ("Vrms", "V"), ("f", "Hz"), ("C", "F"), ("I", "A")),
    ("Vp", "Vdc", "rizado", "Id_pico"),
    "diodos ideales (sin Vγ), C grande",
    "conducción en picos (C con rizado < 10 %)",
    "rizado invertido", "DE"))


def calc_rectificador(tipo: str, vrms: str, f: str, c: str, i: str):
    """Media onda / onda completa / puente con condensador."""
    calc = CALC["CI-CALC-rectificador"]
    tp = tipo.strip().lower()
    if tp not in ("media", "completa", "puente"):
        raise EntradaInvalida("tipo: media, completa o puente")
    Vr = _q(vrms, "V", "Vrms")
    F = _q(f, "Hz", "f")
    C = _q(c, "F", "C")
    I = _q(i, "A", "I de carga")
    if min(Vr, F, C) <= 0 or I < 0:
        raise EntradaInvalida("Vrms, f y C positivos; I ≥ 0")
    tr = Traza()
    with con_precision():
        sq2 = Decimal(2).sqrt()
        vp = Vr * sq2
        pulsos = 1 if tp == "media" else 2
        riz = I / (pulsos * F * C)
        vdc = vp - riz / 2
        # pico de diodo ≈ I·(periodo entre picos)/(tiempo de conducción);
        # cota honesta por carga del rizado: Id_pk ≈ I·Vp/riz
        idpk = I * vp / riz if riz > 0 else I
    if riz / vp > Decimal("0.1"):
        raise EntradaInvalida(
            f"rizado {riz} > 10 % de {vp}: C demasiado pequeño para la "
            f"fórmula (sube C o baja I)")
    tr.anade("rectificador", f"{tp}: ΔV = I/({pulsos}fC)",
             despues=f"Vdc ≈ {vdc} V con rizado {riz} V; pico {idpk} A",
             motivo="el C se descarga lineal entre picos")
    # segundo camino: del Vdc sale el mismo rizado (inversa)
    with con_precision():
        riz2 = 2 * (vp - vdc)
        ok = abs(riz2 - riz) <= max(abs(riz), Decimal(1)) * Decimal("1e-24")
    return _res(calc, f"{tp} con C", {"Vp": vp, "Vdc": vdc, "rizado": riz,
                                      "Id_pico": idpk},
                f"{tipo} {vrms} a {f}, C={c}, I={i}", tr, ok,
                "inversa ΔV = 2(Vp−Vdc) cuadra" if ok else "DIFIERE",
                "V/A", validez="diodos ideales; con Vγ resta 0.7/1.4 V")


# ---------------------------------------------------------------------------
# BJT: punto Q por divisor + región, verificado con Ebers-Moll
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-q", "dispositivos", "BJT: punto Q y región",
    (("Vcc", "V"), ("R1", "ohm"), ("R2", "ohm"), ("RC", "ohm"),
     ("RE", "ohm"), ("beta", "1"), ("beta_ic", "tabla IC: β (opcional)")),
    ("VB", "VE", "IE", "IC", "VC", "VCE", "region"),
    "divisor rígido, VBE = 0.7, saturación en 0.2 V",
    "emisor común con RE (llega sin RE con CI-9)",
    "Ebers-Moll (región + VCE)", "DE"))


def tabla_beta(texto: str) -> tuple:
    """§9.4.1 (ola 53): «1 mA: 100, 10 mA: 120, 100 mA: 60» → ((IC, β), …) ordenado.

    La curva β(IC) de la hoja de datos: sube con IC y **cae a alta inyección**.
    Al menos dos puntos, IC distintos y positivos, β positiva.
    """
    puntos = []
    for trozo in (texto or "").split(","):
        if not trozo.strip():
            continue
        if ":" not in trozo:
            raise EntradaInvalida(f"β(IC): «{trozo.strip()}» tiene que ser IC: β")
        a, b = trozo.split(":", 1)
        ic, be = _q(a.strip(), "A", "IC de la tabla β"), _num(b.strip(), "β de la tabla")
        if ic <= 0 or be <= 0:
            raise EntradaInvalida("β(IC): IC y β positivas")
        puntos.append((ic, be))
    puntos.sort()
    if len(puntos) < 2:
        raise EntradaInvalida("β(IC): al menos dos puntos")
    if any(x[0] == y[0] for x, y in zip(puntos, puntos[1:])):
        raise EntradaInvalida("β(IC): un IC repetido")
    return tuple(puntos)


def beta_de(tabla: tuple, ic: Decimal) -> tuple:
    """β en ``ic``: lineal en log IC entre puntos; fuera, el extremo (y se dice)."""
    if ic <= tabla[0][0]:
        return tabla[0][1], ic < tabla[0][0]
    if ic >= tabla[-1][0]:
        return tabla[-1][1], ic > tabla[-1][0]
    for (x0, b0), (x1, b1) in zip(tabla, tabla[1:]):
        if x0 <= ic <= x1:
            t = (ic.ln() - x0.ln()) / (x1.ln() - x0.ln())
            return b0 + t * (b1 - b0), False
    raise AssertionError("no se llega")


def _q_con_tabla(vth, rth, RE, tabla, vbe=Decimal("0.7")) -> tuple:
    """El punto fijo IC = IC_Q(β(IC)); rehúsa si hay más de uno (falla cerrado).

    Cada raíz de g(IC) = IC − IC_Q(β(IC)) está entre IC_Q(β_min) e IC_Q(β_max).
    Se muestrea g en 400 puntos logarítmicos por tramo de la tabla (y en los
    puntos de la tabla) y se biseca cada cambio de signo. Dos raíces entre dos
    muestras seguidas no se verían: se declara.
    """
    def icq(b):
        return (vth - vbe) / (rth / b + (b + 1) * RE / b)

    # Los logaritmos de los puntos de la tabla son constantes de la llamada: antes se
    # recalculaban en cada muestra y en cada paso de la bisección (dos de los tres
    # logaritmos de cada evaluación). El muestreo ya conoce ln(x) al construir
    # x = exp(la + (lb−la)·k/400), así que la exploración de signos no repite ln.
    logs = tuple(x.ln() for x, _b in tabla)

    def beta_en(ic, ln_ic):
        if ic <= tabla[0][0]:
            return tabla[0][1], ic < tabla[0][0]
        if ic >= tabla[-1][0]:
            return tabla[-1][1], ic > tabla[-1][0]
        for i in range(len(tabla) - 1):
            x0, b0 = tabla[i]
            x1, b1 = tabla[i + 1]
            if x0 <= ic <= x1:
                t = (ln_ic - logs[i]) / (logs[i + 1] - logs[i])
                return b0 + t * (b1 - b0), False
        raise AssertionError("no se llega")

    def g(ic, ln_ic=None):
        return ic - icq(beta_en(ic, ic.ln() if ln_ic is None else ln_ic)[0])
    betas = [b for _ic, b in tabla]
    lo, hi = icq(min(betas)), icq(max(betas))
    if hi <= lo:
        return lo, [lo]
    xs = sorted({lo, hi, *[x for x, _b in tabla if lo < x < hi]})
    muestras = []
    for a, b in zip(xs, xs[1:]):
        la, lb = a.ln(), b.ln()
        for k in range(400):
            ln_x = la + (lb - la) * k / 400
            muestras.append((ln_x.exp(), ln_x))
    muestras.append((hi, hi.ln()))
    raices = []
    previo = None
    for x, ln_x in muestras:
        gx = g(x, ln_x)
        if abs(gx) <= abs(x) * Decimal("1e-30"):
            # muestra en el entorno del cero: decidir con el logaritmo exacto de x
            gx = g(x)
        if gx == 0:
            raices.append(x)
        elif previo is not None and (previo[1] < 0) != (gx < 0) and previo[1] != 0:
            a, b, ga = previo[0], x, previo[1]
            for _ in range(200):
                m = (a + b) / 2
                gm = g(m)
                if (gm < 0) == (ga < 0):
                    a, ga = m, gm
                else:
                    b = m
                if b - a <= abs(m) * Decimal("1e-30"):
                    break
            raices.append((a + b) / 2)
        previo = (x, gx)
    if not raices:
        raise EntradaInvalida("β(IC): no se encontró el punto Q (no debería pasar)")
    distintas = []
    for r in raices:
        if not distintas or abs(r - distintas[-1]) > abs(r) * Decimal("1e-12"):
            distintas.append(r)
    if len(distintas) > 1:
        raise EntradaInvalida("β(IC): la tabla da varios puntos Q posibles (IC = "
                              + ", ".join(f"{r:.4g} A" for r in distintas)
                              + "); no se elige uno")
    return distintas[0], distintas


def calc_bjt_q(vcc: str, r1: str, r2: str, rc: str, re: str,
               beta: str = "100", beta_ic: str | None = None,
               vbe: str = "0.7 V", polaridad: str = "NPN"):
    """Q aproximado por divisor y región comprobada con Ebers-Moll.

    ``vbe`` (por defecto 0,7 V) y ``polaridad`` («NPN» o «PNP») son opcionales.
    PNP: emisor al raíl ``Vcc`` a través de ``re``, ``r1`` del raíl a la base,
    ``r2`` de la base a masa y ``rc`` del colector a masa; las tensiones se
    devuelven en el sentido real del circuito (``VCE`` = VC − VE, negativa
    en activa) y se resuelve por el circuito espejo NPN.

    Ola 53 (§9.4.1, opcional): con ``beta_ic`` («1 mA: 100, 10 mA: 120, …») la
    β sale de la curva β(IC) de la tabla en el propio punto Q (punto fijo) y
    ``beta`` no se usa.
    """
    calc = CALC["CI-CALC-bjt-q"]
    Vcc = _q(vcc, "V", "Vcc")
    R1 = _q(r1, "ohm", "R1")
    R2 = _q(r2, "ohm", "R2")
    RC = _q(rc, "ohm", "RC")
    RE = _q(re, "ohm", "RE")
    VBE = _q(vbe, "V", "VBE")
    pol = str(polaridad).strip().upper()
    if pol not in ("NPN", "PNP"):
        raise EntradaInvalida("polaridad: NPN o PNP")
    pnp = pol == "PNP"
    if VBE <= 0:
        raise EntradaInvalida("VBE > 0 (en valor absoluto para PNP)")
    if pnp:
        R1, R2 = R2, R1            # circuito espejo: el divisor se intercambia
    tabla = tabla_beta(beta_ic) if beta_ic and str(beta_ic).strip() else None
    B = _num(beta, "beta") if tabla is None else Decimal(1)
    if min(Vcc, R1, R2, RC) <= 0 or RE < 0 or B <= 0:
        raise EntradaInvalida("Vcc/R1/R2/RC > 0, RE ≥ 0, beta > 0")
    tr = Traza()
    fuera_tabla = False
    if tabla is not None:
        with con_precision():
            vth0 = Vcc * R2 / (R1 + R2)
            rth0 = R1 * R2 / (R1 + R2)
            if vth0 > VBE:
                ic_t, _r = _q_con_tabla(vth0, rth0, RE, tabla, VBE)
                B, fuera_tabla = beta_de(tabla, ic_t)
            else:
                B = tabla[0][1]
            tr.anade("bjt-q", "β de la tabla β(IC) en el punto Q",
                     despues=f"β = {B}" + (" (fuera de la tabla: el extremo)" if fuera_tabla else ""),
                     motivo="β cae a alta inyección: se lee en el IC del propio punto Q")
    with con_precision():
        vth = Vcc * R2 / (R1 + R2)
        rth = R1 * R2 / (R1 + R2)
        VCE_SAT = Decimal("0.2")
        # 2026-11-27 (CI-14 §16.1 y defecto): la hipótesis, su comprobación y la re-hipótesis
        # van a la traza; antes, con VCE ≤ 0,2 V se decía «saturación» pero IC y VCE seguían
        # siendo los de la activa (12 V, 10k/10k, 4,7k, 1k: VCE = −16,55 V y el sello DIFIERE)
        tr.anade("bjt-q", "hipótesis de región: activa",
                 antes=f"VBE = {VBE} V, IC = β·IB con β = {B}",
                 despues=f"Thevenin de la base: Vth = {vth} V, Rth = {rth} Ω",
                 motivo="se supone la región más probable y se comprueba después")
        ic = None
        if vth > VBE:
            # Thevenin en la base: Vth = IB·Rth + VBE + IE·RE (con carga)
            ic = (vth - VBE) / (
                rth / B + (B + 1) * RE / B) if RE > 0 or rth > 0 else None
        if ic is None or ic <= 0:
            region = "corte"
            vb, ve, ie, ic, vc, vce = vth, Decimal(0), Decimal(0), \
                Decimal(0), Vcc, Vcc
            tr.anade("bjt-q", "comprobación de la hipótesis",
                     despues=f"Vth = {vth} V ≤ VBE = {VBE} V: la unión BE no conduce, no se cumple",
                     motivo="re-hipótesis: corte (IB = IC = 0)")
        else:
            ie = ic * (B + 1) / B
            vb = vth - (ic / B) * rth
            ve = vb - VBE
            vc = Vcc - ic * RC
            vce = vc - ve
            region = "activa" if vce > VCE_SAT else "saturación"
            tr.anade("bjt-q", "Thevenin en base → IC → VCE",
                     despues=f"IC = {ic} A, VCE = {vce} V",
                     motivo="malla de base con IE = (β+1)·IB y malla de colector")
            if region == "activa":
                tr.anade("bjt-q", "comprobación de la hipótesis",
                         despues=f"VCE = {vce} V > VCE,sat = {VCE_SAT} V: se cumple, activa",
                         motivo="la región se lee en VCE, no se supone")
            else:
                tr.anade("bjt-q", "comprobación de la hipótesis",
                         despues=f"VCE = {vce} V ≤ VCE,sat = {VCE_SAT} V: no se cumple",
                         motivo="re-hipótesis: saturación")
                # VCE = VCE,sat; base: Vth − VBE = IB·Rth + (IB+IC)·RE;
                # colector: Vcc − VCEsat = IC·RC + (IB+IC)·RE  (Cramer 2×2)
                a11, a12, a21, a22 = rth + RE, RE, RE, RC + RE
                b1, b2 = vth - VBE, Vcc - VCE_SAT
                det = a11 * a22 - a12 * a21
                ib = (b1 * a22 - a12 * b2) / det
                ic = (a11 * b2 - a21 * b1) / det
                ie = ib + ic
                ve = ie * RE
                vb = ve + VBE
                vce = VCE_SAT
                vc = ve + vce
                tr.anade("bjt-q", "re-hipótesis: saturación",
                         antes=f"VCE = VCE,sat = {VCE_SAT} V, VBE = {VBE} V",
                         despues=f"IB = {ib} A, IC = {ic} A",
                         motivo="mallas de base y de colector con VCE fija")
                cumple = ib > 0 and B * ib >= ic
                tr.anade("bjt-q", "comprobación de la re-hipótesis",
                         despues=(f"β·IB = {B * ib} A ≥ IC = {ic} A: se cumple, saturación"
                                  if cumple else f"β·IB = {B * ib} A < IC = {ic} A: no se cumple"),
                         motivo="en saturación la β forzada IC/IB es menor que β")
    ok, det = _bjt_q_por_mna(Vcc, R1, R2, RC, RE, B, vce, region, VBE, ic,
                             x0={"V(b)": vb, "V(c)": vc, "V(e)": ve,
                                 "V(vcc)": Vcc, "I(V1)": Decimal(0)})
    salida = {"VB": vb, "VE": ve if ve > 0 else Decimal(0),
              "IE": ie if ie is not None else Decimal(0), "IC": ic,
              "VC": vc, "VCE": vce, "region": region}
    if pnp:                         # deshacer el espejo: V = Vcc − V'
        salida.update(VB=Vcc - salida["VB"], VE=Vcc - salida["VE"],
                      VC=Vcc - salida["VC"], VCE=-salida["VCE"],
                      polaridad="PNP")
    if tabla is not None:
        salida["beta"] = B
        if fuera_tabla:
            salida["avisos"] = ("β(IC): el punto Q cae fuera de la tabla; se usa el extremo",)
    return _res(calc, "divisor rígido", salida,
                f"Vcc={vcc}, divisor {r1}/{r2}", tr, ok, det, "V/A")


def _bjt_q_por_mna(Vcc, R1, R2, RC, RE, B, vce, region,
                   vbe=Decimal("0.7"), ic=None, x0=None) -> tuple:
    """Mismo divisor con Ebers-Moll: región + VCE al 25 %.

    ``x0`` (opcional) es el arranque de Newton con las tensiones del divisor; el
    motor sigue resolviendo el sistema no lineal completo y solo se acepta si
    converge. Sin él, o si no converge, se usa el arranque certificado en cero.
    """
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, build_mna_problem, solve_nonlinear_dc,
    )
    from academic_core.domain.circuits.mna.problem import unknown_labels
    try:
        is_q = Decimal("1e-14")
        if vbe != Decimal("0.7") and ic is not None and ic > 0:
            # Is que da VBE = vbe en el IC calculado (con 0,7 V se conserva 1e-14)
            is_q = ic / (vbe / Decimal("0.02585")).exp()
        c = Circuit("bjt-mna")
        c.add(Component("V1", "V", Quantity(Vcc, parse_unit("V")),
                        {"+": "vcc", "-": "0"}))
        c.add(Component("R1", "R", Quantity(R1, parse_unit("ohm")),
                        {"1": "vcc", "2": "b"}))
        c.add(Component("R2", "R", Quantity(R2, parse_unit("ohm")),
                        {"1": "b", "2": "0"}))
        c.add(Component("R3", "R", Quantity(RC, parse_unit("ohm")),
                        {"1": "vcc", "2": "c"}))
        if RE > 0:
            c.add(Component("R4", "R", Quantity(RE, parse_unit("ohm")),
                            {"1": "e", "2": "0"}))
            n_e = "e"
        else:
            n_e = "0"
        c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": n_e},
                        {"polarity": "NPN",
                         "Is": Quantity(is_q, parse_unit("A")),
                         "Bf": Quantity(B, parse_unit("1")),
                         "Br": Quantity(Decimal(1), parse_unit("1")),
                         "Nf": Quantity(Decimal(1), parse_unit("1")),
                         "Nr": Quantity(Decimal(1), parse_unit("1")),
                         "Vt": Quantity(Decimal("0.02585"),
                                        parse_unit("V"))}))
        sol = None
        if x0 is not None:
            try:
                etiquetas = unknown_labels(build_mna_problem(
                    c, allow_diodes=True, allow_bjts=True, allow_mosfets=True,
                    allow_jfets=True, allow_diode_variants=True))
                sol = solve_nonlinear_dc(
                    c, x_init=tuple(x0[e] for e in etiquetas))
            except Exception:  # noqa: BLE001 - sin arranque válido se resuelve en cero
                sol = None
        if sol is None or sol.status != NonlinearStatus.CONVERGED:
            sol = solve_nonlinear_dc(c)
        if sol.status != NonlinearStatus.CONVERGED:
            return False, f"Newton: {sol.status}"
        v = {n.node: n.voltage.to_base() for n in sol.node_voltages}
        vc_e, ve_e = v["c"], v.get("e", Decimal(0))
        vce_e = vc_e - ve_e
        reg_e = "corte" if vce_e >= Vcc * Decimal("0.999") else (
            "activa" if vce_e > Decimal("0.2") else "saturación")
        ok = reg_e == region
        ok = ok and abs(vce_e - vce) <= max(abs(vce), Decimal(1)) * Decimal(
            "0.25")
    except Exception as exc:
        return False, f"Newton no corre: {exc}"
    return ok, f"Ebers-Moll: {reg_e}, VCE = {vce_e} V" if ok else (
        f"DIFIERE (motor: {reg_e} {vce_e} V)")


# ---------------------------------------------------------------------------
# BJT/MOS/JFET en pequeña señal (gm… contra la linealización del motor)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bjt-ps", "dispositivos", "BJT en pequeña señal",
    (("IC", "A"), ("beta", "1"), ("VA", "V"), ("RC", "ohm"),
     ("R1", "ohm"), ("R2", "ohm"), ("RL", "ohm")),
    ("gm", "rpi", "ro", "Av", "Rin", "Rout"),
    "EC con RE = 0, divisor en base, 1 kHz",
    "activa (IC > 0)", "gm/rπ del motor linealizado", "DE"))


def calc_bjt_ps(ic: str, beta: str = "100", va: str = "100 V",
                rc: str = "1k", r1: str = "100k", r2: str = "27k",
                rl: str | None = None):
    """gm, rπ, ro, Av, Rin y Rout del EC."""
    calc = CALC["CI-CALC-bjt-ps"]
    IC = _q(ic, "A", "IC")
    B = _num(beta, "beta")
    VA = _q(va, "V", "VA")
    RC = _q(rc, "ohm", "RC")
    R1 = _q(r1, "ohm", "R1")
    R2 = _q(r2, "ohm", "R2")
    RL = _q(rl, "ohm", "RL") if rl is not None else None
    if min(IC, B, VA, RC, R1, R2) <= 0:
        raise EntradaInvalida("IC/beta/VA/RC/R1/R2 positivos")
    tr = Traza()
    with con_precision():
        gm = IC / VT_300
        rpi = B / gm
        ro = VA / IC
        rcc = RC * RL / (RC + RL) if RL is not None and RL > 0 else RC
        av = -gm * (rcc * ro / (rcc + ro))
        rin = R1 * R2 / (R1 + R2)
        rin = rin * rpi / (rin + rpi)
        rout = RC * ro / (RC + ro)
    # 2026-11-27 (CI-14 §16.1 «Pequeña señal»): qué se sustituye, el modelo y por qué, los
    # parámetros y la ganancia, cada uno en su paso (antes, uno solo con el resultado)
    tr.anade("bjt-ps", "circuito de pequeña señal",
             despues=("Vcc y las fuentes DC a tierra AC; condensadores de acoplo y de "
                      "desacoplo en cortocircuito a la frecuencia de señal; el BJT por su modelo"),
             motivo="en señal solo cuentan las variaciones: una fuente DC no varía")
    tr.anade("bjt-ps", "modelo elegido: híbrido-π (rπ, gm·vπ, ro)",
             despues=f"en activa con IC = {IC} A",
             motivo="el híbrido-π es la tangente del Ebers-Moll: vale si |vbe| ≪ VT")
    tr.anade("bjt-ps", "parámetros del modelo",
             despues=f"gm = IC/VT = {gm} S; rπ = β/gm = {rpi} Ω; ro = VA/IC = {ro} Ω",
             motivo="se leen en el punto Q")
    tr.anade("bjt-ps", "ganancia y resistencias",
             antes=("Av = −gm·(RC‖RL‖ro)" if RL is not None else "Av = −gm·(RC‖ro)")
             + "; Rin = R1‖R2‖rπ; Rout = RC‖ro",
             despues=f"Av = {av}, Rin = {rin} Ω, Rout = {rout} Ω",
             motivo="emisor común con RE = 0")
    ok, det = _bjt_ps_por_motor(IC, B, gm, rpi)
    return _res(calc, "híbrido-π",
                {"gm": gm, "rpi": rpi, "ro": ro, "Av": av, "Rin": rin,
                 "Rout": rout}, f"IC={ic}, beta={beta}", tr, ok, det,
                "S/ohm")


def _bjt_ps_por_motor(IC, B, gm, rpi) -> tuple:
    """gm y rπ contra solve_small_signal_ac en el mismo punto."""
    from academic_core.domain.circuits.ac.small_signal import (
        solve_small_signal_ac,
    )
    from academic_core.domain.circuits.ac.solution import ACStatus
    try:
        vbe = VT_300 * (IC / Decimal("1e-14")).ln()
        c = Circuit("bjt-ps-mna")
        # Vb = VBE exacto del IC pedido (sin resistencia de base: la V1 va
        # directa a la base, sumar ahí la caída habría sido inventarla)
        c.add(Component("V1", "V", Quantity(vbe, parse_unit("V")),
                        {"+": "b", "-": "0"}))
        c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                        {"polarity": "NPN",
                         "Is": Quantity(Decimal("1e-14"), parse_unit("A")),
                         "Bf": Quantity(B, parse_unit("1")),
                         "Br": Quantity(Decimal(1), parse_unit("1")),
                         "Nf": Quantity(Decimal(1), parse_unit("1")),
                         "Nr": Quantity(Decimal(1), parse_unit("1")),
                         "Vt": Quantity(Decimal("0.02585"),
                                        parse_unit("V"))}))
        c.add(Component("R1", "R", Quantity(Decimal(1000),
                                            parse_unit("ohm")),
                        {"1": "s", "2": "c"}))
        c.add(Component("V2", "V", Quantity(Decimal(5), parse_unit("V")),
                        {"+": "s", "-": "0"}))
        ss = solve_small_signal_ac(c, "1 kHz")
        if ss.status != ACStatus.SOLVED or not ss.bjt_parameters:
            return False, f"pequeña señal: {ss.status}"
        bp = ss.bjt_parameters[0]
        # relativo al IC0 del motor: la VBE que fija 2.000 mA clavados no
        # existe (Ebers-Moll lleva el αF); lo que se verifica es la
        # RELACIÓN gm = IC/VT en el punto del motor, más mi gm al 5 %
        gm_e = bp.i_c0 / VT_300
        rpi_e = B / gm_e
        # el BJT es exponencial: 1 µV de VBE son 4e-5 en IC. Pedir 1e-9
        # entre dos implementaciones mediría el ruido, no la fórmula;
        # 1e-3 sigue 50× por debajo del 5 % de ingeniería
        ok = abs(bp.g_m - gm_e) <= max(abs(gm_e), Decimal(1)) * Decimal(
            "1e-3")
        ok = ok and abs(bp.r_pi - rpi_e) <= max(abs(rpi_e), Decimal(1)) \
            * Decimal("1e-3")
        ok = ok and abs(gm - gm_e) <= max(abs(gm_e), Decimal(1)) * Decimal(
            "0.05")
    except Exception as exc:
        return False, f"pequeña señal no corre: {exc}"
    return ok, f"motor en IC0 = {bp.i_c0}: gm y rπ cuadran" if ok \
        else "DIFIERE"


registra(Calculadora(
    "CI-CALC-mos-q", "dispositivos", "MOSFET: punto Q y región",
    (("Vcc", "V"), ("R1", "ohm"), ("R2", "ohm"), ("RD", "ohm"),
     ("K", "1"), ("Vth", "V")),
    ("VG", "ID", "VDS", "region"),
    "NMOS con divisor, Gamma = 0, saturación cuadrática",
    "VG > Vth (si no, corte)", "región del MOS nivel 1",
    "DE"))


def calc_mos_q(vcc: str, r1: str, r2: str, rd: str, k: str, vth: str):
    """Q cuadrático del NMOS con divisor y región del nivel 1."""
    calc = CALC["CI-CALC-mos-q"]
    Vcc = _q(vcc, "V", "Vcc")
    R1 = _q(r1, "ohm", "R1")
    R2 = _q(r2, "ohm", "R2")
    RD = _q(rd, "ohm", "RD")
    # K en A/V² entra como número plano (el lector no tiene A/V²)
    from academic_core.domain.circuits.circuits.dispositivos_ext import _kfac
    K = _kfac(k, "K (A/V²)")      # prefijo SI opcional («0.5m») como en los enunciados
    Vth = _q(vth, "V", "Vth")
    if min(Vcc, R1, R2, RD, K) <= 0 or Vth <= 0:
        raise EntradaInvalida("Vcc/R1/R2/RD/K/Vth positivos")
    tr = Traza()
    with con_precision():
        vg = Vcc * R2 / (R1 + R2)
        if vg <= Vth:
            region, idq, vds = "corte", Decimal(0), Vcc
        else:
            vov = vg - Vth
            # candidato en saturación: ID = K·Vov²
            idsat = K * vov * vov
            vds_sat = Vcc - idsat * RD
            if vds_sat >= vov:
                region, idq, vds = "saturación", idsat, vds_sat
            else:
                # triodo: ID = 2K·(Vov·VDS − VDS²/2) con VDS = Vcc−ID·RD.
                # Cuadrática A·ID²+B·ID+C = 0 con A = −K·RD² (negativo),
                # B = 2K·RD·(Vcc−Vov) − 1, C = 2K·Vcc·(Vov−Vcc/2); vale
                # la raíz en (0, IDsat).
                aa = -K * RD * RD
                bb = 2 * K * RD * (Vcc - vov) - 1
                cc = 2 * K * Vcc * (vov - Vcc / 2)
                disc = bb * bb - 4 * aa * cc
                if disc < 0:
                    raise EntradaInvalida(
                        "sin corte en triodo con esta carga")
                sq = disc.sqrt()
                rts = [(-bb + sq) / (2 * aa), (-bb - sq) / (2 * aa)]
                # vale la que cae en triodo de verdad (VDS < Vov): la
                # otra extrapola la fórmula fuera de su dominio
                ok_roots = [x for x in rts
                            if 0 < x < idsat and (Vcc - x * RD) < vov]
                if not ok_roots:
                    raise EntradaInvalida(
                        "ninguna raíz de triodo cae en (0, IDsat)")
                idq = min(ok_roots)
                vds = Vcc - idq * RD
                region = "triodo"
        tr.anade("mos-q", "divisor → saturación o triodo",
                 despues=f"ID = {idq} A, VDS = {vds} V: {region}",
                 motivo="la región se lee en VDS contra Vov")
    ok, det = _mos_q_por_mna(Vcc, R1, R2, RD, K, Vth, idq, region)
    return _res(calc, "cuadrática de nivel 1",
                {"VG": vg, "ID": idq, "VDS": vds, "region": region},
                f"divisor {r1}/{r2}, RD={rd}", tr, ok, det, "V/A")


def _mos_q_por_mna(Vcc, R1, R2, RD, K, Vth, idq, region) -> tuple:
    """Mi (VG, VD) evaluada con el MOS nivel 1: región + ID al 5 %.

    A propósito SIN Newton: con carga resistiva el Newton converge a
    veces a la raíz espuria de triodo (VD ≈ 0, inalcanzable en el
    encendido real), y entonces «verificaría» lo falso. El punto de
    operación del motor sobre MI solución no tiene raíces que elegir.
    """
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.mosfet import (
        MOSParams, mos_operating_point,
    )
    try:
        with con_precision():
            vg = Vcc * R2 / (R1 + R2)
            vd = Vcc - idq * RD
            p = MOSParams("NMOS", 2 * K, Vth, Decimal(0),
                          Decimal("0.7"), Decimal(0))
            pt = mos_operating_point(vd, vg, Decimal(0), Decimal(0), p,
                                     make_context())
            if pt is None:
                return False, "punto de trabajo no evalúa"
            reg_e, idm = _REGION_ES.get(pt[0], pt[0]), pt[1]
            ok = reg_e == region
            if idq > 0:
                ok = ok and abs(idm - idq) <= max(abs(idq), Decimal(1)) \
                    * Decimal("0.05")
    except Exception as exc:
        return False, f"nivel 1 no corre: {exc}"
    return ok, f"nivel 1: {reg_e}, ID = {idm} A" if ok else (
        f"DIFIERE (motor: {reg_e} {idm} A)")


registra(Calculadora(
    "CI-CALC-mos-ps", "dispositivos", "MOSFET en pequeña señal",
    (("ID", "A"), ("K", "1"), ("Vth", "V"), ("lam", "1"),
     ("RD", "ohm"), ("RL", "ohm")),
    ("gm", "ro", "Av"),
    "SC con divisor, saturación",
    "saturación (ID > 0)", "gm del motor linealizado", "DE"))


def calc_mos_ps(id_: str, k: str | None, vth: str, lam: str = "0",
                rd: str = "1k", rl: str | None = None, *, mu_cox: str | None = None,
                w_l: str | None = None):
    """gm = 2·ID/Vov, ro = 1/(λ·ID), Av del surtidor común; además |V_GS| = Vov + |Vth| y la
    resistencia de salida del seguidor de fuente, 1/gm ‖ ro.

    2026-11-29: si el enunciado da μCox y W/L en vez de K, ``k=None`` con ``mu_cox`` y ``w_l``:
    el motor calcula K = ½·μCox·W/L (no la prueba)."""
    calc = CALC["CI-CALC-mos-ps"]
    ID = _q(id_, "A", "ID")
    from academic_core.domain.circuits.circuits.dispositivos_ext import _kfac
    if k is None:
        if mu_cox is None or w_l is None:
            raise EntradaInvalida("sin K hacen falta μCox y W/L")
        MU, WL = _kfac(mu_cox, "μCox (A/V²)"), _num(w_l, "W/L")
        if MU <= 0 or WL <= 0:
            raise EntradaInvalida("μCox y W/L positivos")
        K = MU * WL / 2
    elif mu_cox is not None or w_l is not None:
        raise EntradaInvalida("da K o μCox y W/L, no los dos")
    else:
        K = _kfac(k, "K (A/V²)")      # prefijo SI opcional («0.5m») como en los enunciados
    Vth = _q(vth, "V", "Vth")
    LAM = _num(lam, "lambda (1/V)")
    RD = _q(rd, "ohm", "RD")
    RL = _q(rl, "ohm", "RL") if rl is not None else None
    if min(ID, K) <= 0 or Vth <= 0 or LAM < 0 or RD <= 0:
        raise EntradaInvalida("ID/K/Vth/RD positivos, lambda ≥ 0")
    tr = Traza()
    with con_precision():
        vov = (ID / K).sqrt()
        gm = 2 * ID / vov
        ro = 1 / (LAM * ID) if LAM > 0 else None
        rdd = RD * RL / (RD + RL) if RL is not None and RL > 0 else RD
        if ro is None:
            av = -gm * rdd
        else:
            av = -gm * (rdd * ro / (rdd + ro))
    with con_precision():
        vgs = vov + Vth
        rsf = 1 / gm if ro is None else (1 / gm) * ro / (1 / gm + ro)
    if k is None:
        tr.anade("k", "K = ½·μCox·W/L", despues=f"K = {K} A/V²", motivo="datos de la tecnología")
    tr.anade("mos-ps", "gm = 2·ID/Vov; Av = −gm·(RD‖RL‖ro)",
             despues=f"gm = {gm} S, Av = {av}",
             motivo="la tangente de la cuadrática")
    tr.anade("vgs", "|V_GS| = Vov + |Vth|; R_out(seguidor) = 1/gm ‖ ro",
             despues=f"|V_GS| = {vgs} V, R_out = {rsf} Ω",
             motivo="en saturación ID = K·Vov²; la fuente vista desde la salida es 1/gm")
    ok, det = _mos_ps_por_motor(ID, K, Vth, gm)
    return _res(calc, "tangente cuadrática",
                {"gm": gm, "ro": ro, "Av": av, "Vov": vov, "Vgs": vgs, "K": K, "Rout_seguidor": rsf},
                f"ID={id_}, K={k if k is not None else f'½·{mu_cox}·{w_l}'}", tr, ok, det, "S/ohm/V")


def _mos_ps_por_motor(ID, K, Vth, gm) -> tuple:
    """gm contra solve_small_signal_ac con VGS fijada al Vov."""
    from academic_core.domain.circuits.ac.small_signal import (
        solve_small_signal_ac,
    )
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.mna.mosfet import (
        KP_DIM, LAMBDA_DIM,
    )
    from academic_core.domain.circuits.units import Unit
    # mismo convenio que en _mos_q_por_mna: Kp del motor = 2·K
    kp_u = Unit("A/V2", "A", "", KP_DIM, Decimal(1))
    lam_u = Unit("1/V", "V", "", LAMBDA_DIM, Decimal(1))
    try:
        with con_precision():
            vov = (ID / K).sqrt()
            vgs = vov + Vth
        c = Circuit("mos-ps-mna")
        c.add(Component("V1", "V", Quantity(vgs, parse_unit("V")),
                        {"+": "g", "-": "0"}))
        c.add(Component("V2", "V", Quantity(vgs + 1, parse_unit("V")),
                        {"+": "d", "-": "0"}))
        c.add(Component("M1", "M", None,
                        {"D": "d", "G": "g", "S": "0", "B": "0"},
                        {"polarity": "NMOS",
                         "Kp": Quantity(2 * K, kp_u),
                         "Vto": Quantity(Vth, parse_unit("V")),
                         "Lambda": Quantity(Decimal(0), lam_u),
                         "Phi": Quantity(Decimal("0.7"), parse_unit("V")),
                         "Gamma": Quantity(Decimal(0), parse_unit("1"))}))
        ss = solve_small_signal_ac(c, "1 kHz")
        if ss.status != ACStatus.SOLVED or not ss.mosfet_parameters:
            return False, f"pequeña señal: {ss.status}"
        mp = ss.mosfet_parameters[0]
        ok = abs(mp.g_m - gm) <= max(abs(gm), Decimal(1)) * Decimal("1e-6")
    except Exception as exc:
        return False, f"pequeña señal no corre: {exc}"
    return ok, f"motor: gm = {mp.g_m}" if ok else "DIFIERE"


registra(Calculadora(
    "CI-CALC-jfet", "dispositivos", "JFET autopolarizado",
    (("Idss", "A"), ("Vp", "V"), ("RS", "ohm"), ("RD", "ohm"),
     ("Vcc", "V")),
    ("ID", "VGS", "gm", "region"),
    "puerta a masa por RG, fuente con RS",
    "VGS ≤ 0 (canal N)", "punto del JFET cuadrático",
    "DE"))


def _triodo_con_rs(k: Decimal, over: Decimal, vdd: Decimal, rd: Decimal, rs: Decimal) -> Decimal:
    """``I_D`` en tríodo con ``R_D`` y ``R_S``: ``I = K·V_DS·(2·V_ov − V_DS)``, ``V_ov = over − I·R_S`` y
    ``V_DS = V_DD − I·(R_D + R_S)``. ``over`` es la tensión de puerta menos el umbral."""
    r, a, b = rd + rs, 2 * over - vdd, rd - rs
    # (V_DD − I·R)·(a + I·b) = I/K
    qa, qb, qc = -r * b, vdd * b - a * r - 1 / k, vdd * a
    if qa == 0:
        raices = [-qc / qb]
    else:
        s = (qb * qb - 4 * qa * qc).sqrt()
        raices = [(-qb + s) / (2 * qa), (-qb - s) / (2 * qa)]
    validas = [i for i in raices if i > 0 and 0 <= vdd - i * r <= over - i * rs]
    if len(validas) != 1:
        raise EntradaInvalida("no hay un único punto de trabajo en tríodo con estos datos")
    return validas[0]


def calc_jfet(idss: str, vp: str, rs: str, rd: str, vcc: str,
              vg: str = "0 V"):
    """Q cuadrático del JFET autopolarizado y su gm.

    ``vg`` (por defecto 0 V: puerta a masa por RG) es la tensión de puerta con
    la puerta sin corriente, p. ej. el Thevenin de un divisor: VGS = VG − ID·RS.
    """
    calc = CALC["CI-CALC-jfet"]
    Idss = _q(idss, "A", "Idss")
    Vp = _q(vp, "V", "Vp (positiva)")
    RS = _q(rs, "ohm", "RS")
    RD = _q(rd, "ohm", "RD")
    Vcc = _q(vcc, "V", "Vcc")
    VG = _q(vg, "V", "VG")
    if min(Idss, Vp, RS, RD, Vcc) <= 0:
        raise EntradaInvalida("Idss/Vp/RS/RD/Vcc positivos")
    tr = Traza()
    with con_precision():
        # ID = Idss·(1 + VGS/Vp)² con VGS = VG − ID·RS: cuadrática en ID con
        # el signo bien (VGS negativo REDUCE la corriente); u = 1 + VG/Vp
        u = 1 + VG / Vp
        a2 = Idss * RS * RS / (Vp * Vp)
        b2 = -2 * Idss * u * RS / Vp - 1
        c2 = Idss * u * u
        disc = b2 * b2 - 4 * a2 * c2
        if disc < 0:
            raise EntradaInvalida("sin corte con la recta de RS")
        sq = disc.sqrt()
        id1, id2 = (-b2 + sq) / (2 * a2), (-b2 - sq) / (2 * a2)
        cands = [x for x in (id1, id2)
                 if 0 < x <= Idss and -Vp <= VG - x * RS <= 0]
        if not cands:
            raise EntradaInvalida("ninguna raíz cae en la zona útil")
        idq = min(cands)
        vgs = VG - idq * RS
        vds = Vcc - idq * (RD + RS)
        region = "saturación" if vds >= vgs - (-Vp) else "triodo"
        if region == "triodo":
            tr.anade("hipotesis", "saturación: V_DS ≥ V_GS + |V_P|",
                     despues=f"con {idq} A saldría V_DS = {vds} V: no está en saturación",
                     motivo="se repite con la ecuación de tríodo")
            idq = _triodo_con_rs(Idss / (Vp * Vp), VG + Vp, Vcc, RD, RS)
            vgs, vds = VG - idq * RS, Vcc - idq * (RD + RS)
        gm = 2 * Idss / (Vp * Vp) * min(Vp + vgs, vds)
        tr.anade("jfet", "cuadrática con RS",
                 despues=f"ID = {idq} A, VGS = {vgs} V: {region}",
                 motivo="la puerta no pide corriente y manda RS")
    ok, det = _jfet_por_mna(Idss, Vp, RS, RD, Vcc, idq, region, VG)
    return _res(calc, "cuadrática del JFET",
                {"ID": idq, "VGS": vgs, "gm": gm, "VDS": vds,
                 "region": region}, f"RS={rs}, RD={rd}", tr, ok, det,
                "A/V")


registra(Calculadora(
    "CI-CALC-jfet-diseno", "dispositivos", "JFET autopolarizado: diseño de RS y RD",
    (("Idss", "A"), ("Vp", "V"), ("ID", "A"), ("VDD", "V"), ("VD", "V")),
    ("VGS", "RS", "RD", "ID", "VDS", "region"),
    "canal N, puerta a masa por RG (sin corriente), fuente con RS, drenador con RD",
    "ID entre 0 e Idss; VD entre VS y VDD", "punto Q directo (calc_jfet) con las R diseñadas",
    "DE"))


def calc_jfet_diseno(idss: str, vp: str, vdd: str, vd: str, id_: str | None = None,
                     fraccion_idss: str | None = None):
    """Diseño inverso de la autopolarización de un JFET de canal N (2026-12-10).

    Se da la corriente de drenador (``id_`` o ``fraccion_idss``, p. ej. ``"1/2"`` para
    ``ID = IDSS/2``) y la tensión de drenador ``vd``: ``VGS = VP·(1 − √(ID/IDSS))``,
    ``RS = −VGS/ID`` y ``RD = (VDD − VD)/ID``. ``vp`` se admite con su signo de canal N
    (negativo) o como módulo. ``RG`` no se calcula: solo debe ser grande (la puerta no
    lleva corriente), no hay un valor que despejar. Segundo camino: ``calc_jfet`` con las R
    diseñadas debe dar la misma ``ID``."""
    calc = CALC["CI-CALC-jfet-diseno"]
    Idss = _q(idss, "A", "Idss")
    Vp = abs(_q(vp, "V", "Vp"))
    Vdd, Vd = _q(vdd, "V", "VDD"), _q(vd, "V", "VD")
    if (id_ is None) == (fraccion_idss is None):
        raise EntradaInvalida("da ID o la fracción de IDSS (una de las dos)")
    if Idss <= 0 or Vp <= 0:
        raise EntradaInvalida("IDSS y |VP| positivos")
    with con_precision():
        if id_ is not None:
            Id = _q(id_, "A", "ID")
        else:
            Id = Idss * _qdec(Fraction(fraccion_idss))
        if not 0 < Id <= Idss:
            raise EntradaInvalida("0 < ID ≤ IDSS")
        vgs = -Vp * (1 - (Id / Idss).sqrt())
        rs = -vgs / Id
        rd = (Vdd - Vd) / Id
        vs = Id * rs
        if rd < 0 or Vd < vs:
            raise EntradaInvalida("VD debe quedar entre VS e VDD")
        vds = Vd - vs
        region = "saturación" if vds >= vgs + Vp else "triodo"
    tr = Traza()
    tr.anade("jfet-diseno", "VGS = VP(1 − √(ID/IDSS))",
             despues=f"VGS = {vgs} V, RS = {rs} Ω, RD = {rd} Ω ({region})",
             motivo="la curva de transferencia da VGS; RS y RD salen de la ley de Ohm")
    ok, det = True, "calc_jfet con las R diseñadas da la misma ID"
    if rs > 0:
        try:
            directo = calc_jfet(str(Idss), str(Vp), str(rs), str(rd) if rd > 0 else "1e-30",
                                str(Vdd))
            ok = abs(directo.valor["ID"] - Id) <= Id * Decimal("1e-20")
        except EntradaInvalida as exc:
            ok, det = False, f"el punto Q directo no resuelve ({exc})"
    else:
        det = "ID = IDSS: VGS = 0 y RS = 0 (no hay recta de RS que contrastar)"
    return _res(calc, "VGS = VP(1 − √(ID/IDSS)); RS = −VGS/ID; RD = (VDD − VD)/ID",
                {"VGS": vgs, "RS": rs, "RD": rd, "ID": Id, "VDS": vds, "region": region},
                f"IDSS={idss}, VP={vp}, VDD={vdd}, VD={vd}", tr, ok,
                det if ok else "DIFIERE: " + det, "V/Ω/A",
                hipotesis=("JFET cuadrático, canal N", "puerta sin corriente (RG sin valor)"))


registra(Calculadora(
    "CI-CALC-diodo-ajuste", "dispositivos", "Diodo: ajuste por dos puntos (m, I0) y modelo lineal (Vγ, Rf)",
    (("I1", "A"), ("V1", "V"), ("I2", "A"), ("V2", "V"), ("VT", "V")),
    ("m", "I0", "Vgamma", "Rf"),
    "I = I0·(e^(V/(m·VT)) − 1); recta V = Vγ + Rf·I por los dos puntos",
    "polarización directa (I1, I2 > 0, V2 > V1, I2 > I1)",
    "los dos puntos sobre la exponencial y la recta ajustadas", "DE"))


def calc_diodo_ajuste(i1: str, v1: str, i2: str, v2: str, vt: str = "25 mV",
                      despreciar_uno: bool = False):
    """Parámetros de un diodo a partir de dos puntos de su característica (2026-12-10).

    Exponencial: ``m = (V2 − V1)/(VT·ln(I2/I1))`` si se desprecia el «−1»
    (``despreciar_uno=True``, lo habitual en directa); sin despreciarlo, ``m`` se halla
    por bisección de ``(e^(V2/mVT) − 1)/(e^(V1/mVT) − 1) = I2/I1`` (la razón es monótona en m).
    ``I0 = I1/(e^(V1/(m·VT)) − 1)``. Modelo lineal por los dos puntos: ``Rf = (V2 − V1)/(I2 − I1)``
    y ``Vγ = V1 − Rf·I1``. Segundo camino: los dos puntos evaluados en las curvas ajustadas."""
    calc = CALC["CI-CALC-diodo-ajuste"]
    I1, I2 = _q(i1, "A", "I1"), _q(i2, "A", "I2")
    V1, V2 = _q(v1, "V", "V1"), _q(v2, "V", "V2")
    VT = _q(vt, "V", "VT")
    if min(I1, I2, VT) <= 0 or I2 <= I1 or V2 <= V1 or V1 <= 0:
        raise EntradaInvalida("directa: 0 < I1 < I2, 0 < V1 < V2 y VT > 0")
    tr = Traza()
    with con_precision():
        r = I2 / I1
        m_aprox = (V2 - V1) / (VT * r.ln())
        if despreciar_uno:
            m = m_aprox
        else:
            def razon(mm):
                return ((V2 / (mm * VT)).exp() - 1) / ((V1 / (mm * VT)).exp() - 1)
            lo, hi = m_aprox / 4, m_aprox * 4
            if not (razon(lo) > r > razon(hi)):
                raise EntradaInvalida("no hay m que ajuste los dos puntos con el «−1»")
            for _ in range(300):
                mid = (lo + hi) / 2
                if razon(mid) > r:
                    lo = mid
                else:
                    hi = mid
            m = (lo + hi) / 2
        den = (V1 / (m * VT)).exp() - (0 if despreciar_uno else 1)
        I0 = I1 / den
        rf = (V2 - V1) / (I2 - I1)
        vg = V1 - rf * I1
        f = lambda v: I0 * ((v / (m * VT)).exp() - (0 if despreciar_uno else 1))  # noqa: E731
        tol = Decimal("1e-20") if despreciar_uno else Decimal("1e-40") + Decimal(2) ** -250
        ok = (abs(f(V1) - I1) <= I1 * Decimal("1e-20") + tol
              and abs(f(V2) - I2) <= I2 * Decimal("1e-20") + I2 * Decimal("1e-60") + tol * I2
              and abs(vg + rf * I2 - V2) <= abs(V2) * Decimal("1e-30"))
    tr.anade("diodo-ajuste", "dos puntos", despues=f"m = {m}, I0 = {I0} A, Vγ = {vg} V, Rf = {rf} Ω",
             motivo="exponencial y recta que pasan por los dos puntos")
    return _res(calc, "m = ΔV/(VT·ln(I2/I1)); I0 = I1/(e^(V1/mVT) − 1); V = Vγ + Rf·I",
                {"m": m, "I0": I0, "Vgamma": vg, "Rf": rf}, f"({i1}, {v1}), ({i2}, {v2})", tr, ok,
                "los dos puntos están sobre la exponencial y la recta ajustadas" if ok else "DIFIERE",
                "—/A/V/Ω", hipotesis=("directa", "VT dado"))


def _jfet_por_mna(Idss, Vp, RS, RD, Vcc, idq, region,
                  vg=Decimal(0)) -> tuple:
    """Mi (VD, VG, VS) evaluada con el JFET cuadrático (sin Newton)."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.jfet import (
        JFETParams, jfet_operating_point,
    )
    try:
        with con_precision():
            vs = idq * RS
            vd = Vcc - idq * RD
            p = JFETParams("NCHAN", Idss, Vp, Decimal(0))
            pt = jfet_operating_point(vd, vg, vs, p,
                                      make_context())
            if pt is None:
                return False, "punto de trabajo no evalúa"
            reg_e, idm = _REGION_ES.get(pt[0], pt[0]), pt[1]
            ok = reg_e == region
            # hasta 2026-12-23 el margen era del 5 % de 1 A: valía cualquier corriente de mA
            ok = ok and abs(idm - idq) <= abs(idq) * Decimal("1e-9")
    except Exception as exc:
        return False, f"cuadrático no corre: {exc}"
    return ok, f"cuadrático: {reg_e}, ID = {idm} A" if ok else (
        f"DIFIERE (motor: {reg_e} {idm} A)")


# ---------------------------------------------------------------------------
# Parásitas, fT y Miller (identidad ejecutada)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-parasitas", "dispositivos", "Parásitas, fT y Miller",
    (("gm", "S"), ("Cpi", "F"), ("Cmu", "F"), ("Av", "1")),
    ("fT", "C_miller"),
    "modelo híbrido-π con Cπ/Cμ a la entrada",
    "emisor común (el Av lo da CI-CALC-bjt-ps)",
    "identidad gm = 2π·fT·C", "CA"))


def calc_parasitas(gm: str, cpi: str, cmu: str, av: str):
    """fT = gm/(2π(Cπ+Cμ)) y capacidad Miller de entrada."""
    calc = CALC["CI-CALC-parasitas"]
    GM = _q(gm, "S", "gm")
    Cpi = _q(cpi, "F", "Cπ")
    Cmu = _q(cmu, "F", "Cμ")
    Av = _num(av, "|Av|")
    if min(GM, Cpi, Cmu) <= 0 or Av <= 0:
        raise EntradaInvalida("gm/Cπ/Cμ/|Av| positivos")
    tr = Traza()
    with con_precision():
        ft = GM / (2 * decimal_pi() * (Cpi + Cmu))
        cm = Cmu * (1 + Av)
    tr.anade("parasitas", "fT por cortocircuito; Miller ×(1+Av)",
             despues=f"fT = {ft} Hz, CM = {cm} F",
             motivo="la realimentación Cμ multiplica lo que ve la base")
    with con_precision():
        ok = abs(GM - 2 * decimal_pi() * ft * (Cpi + Cmu)) <= GM * Decimal(
            "1e-24")
    return _res(calc, "fT = gm/(2πC)",
                {"fT": ft, "C_miller": cm}, f"gm={gm}, Av={av}", tr, ok,
                "identidad gm = 2π·fT·C cuadra" if ok else "DIFIERE",
                "Hz/F")


# ---------------------------------------------------------------------------
# Térmica: Tj y potencia máxima (inversa)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-termica", "dispositivos", "Térmica del encapsulado",
    (("P", "W"), ("Ta", "1"), ("Rth", "1"), ("Tjmax", "1")),
    ("Tj", "Pmax"),
    "régimen permanente, Rth en serie",
    "sin disipador aparte (va en Rth)", "inversa P↔Tj",
    "PEE"))


def calc_termica(p: str | None = None, ta: str = "25",
                 rth: str = "10", tjmax: str | None = None):
    """Tj = Ta + P·Rth y Pmax = (Tjmax−Ta)/Rth (grados como números)."""
    calc = CALC["CI-CALC-termica"]
    Ta = _num(ta, "Ta (°C)")
    Rth = _num(rth, "Rth (K/W)")
    if Rth <= 0:
        raise EntradaInvalida("Rth > 0 (K/W)")
    tr = Traza()
    out: dict = {}
    if p is not None:
        P = _q(p, "W", "P")
        if P < 0:
            raise EntradaInvalida("P ≥ 0")
        tj = Ta + P * Rth
        tr.anade("termica", "Tj = Ta + P·Rth",
                 despues=f"Tj = {tj} °C",
                 motivo="la serie térmica es un divisor")
        out["Tj"] = tj
    if tjmax is not None:
        Tjm = _num(tjmax, "Tjmax (°C)")
        if Tjm <= Ta:
            raise EntradaInvalida("Tjmax > Ta")
        pmax = (Tjm - Ta) / Rth
        tr.anade("termica", "Pmax = (Tjmax−Ta)/Rth",
                 despues=f"Pmax = {pmax} W",
                 motivo="la misma serie, leída al revés")
        out["Pmax"] = pmax
    if not out:
        raise EntradaInvalida("P (para Tj) o Tjmax (para Pmax)")
    # segundo camino: P↔Tj se invierten mutuamente
    with con_precision():
        if "Tj" in out and "Pmax" not in out:
            ok = abs((out["Tj"] - Ta) / Rth - P) <= abs(P) * Decimal(
                "1e-24") + Decimal("1e-30")
        elif "Pmax" in out and "Tj" not in out:
            ok = abs(Ta + out["Pmax"] * Rth - Tjm) <= Decimal("1e-24")
        else:
            ok = abs(Ta + out["Pmax"] * Rth - Tjm) <= Decimal("1e-24") \
                and P <= out["Pmax"] + Decimal("1e-24")
    return _res(calc, "serie térmica", out, f"Ta={ta}, Rth={rth}", tr, ok,
                "inversa P↔Tj cuadra" if ok else "DIFIERE", "°C/W",
                validez="grados como números (sin offset de °C)")


# ---------------------------------------------------------------------------
# CI-AN-13: GBW de una etapa en emisor común (función exacta de dos polos)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-gbw-etapa", "dispositivos", "GBW de una etapa en emisor común",
    (("gm", "S"), ("rpi", "ohm"), ("Cpi", "F"), ("Cmu", "F"), ("Rs", "ohm"),
     ("RL", "ohm")),
    ("A0", "fH", "GBW", "fH_miller", "fH_ctc", "fT"),
    "híbrido-π: Rs en serie con la base, RL' = RC∥RL∥ro en el colector",
    "pequeña señal; sin rb ni Ccs; un solo transistor; Rs > 0",
    "|H(j2πfH)| evaluada en complejo frente a |A0|/√2", "CA"))


def calc_gbw_etapa(gm: str, rpi: str, cpi: str, cmu: str, rs: str, rl: str):
    """GBW = |A0|·fH con fH exacta de la función de dos polos del EC.

    H(s) = A0·(1 − s·Cμ/gm)/(1 + b1·s + b2·s²), A0 = −gm·RL·rπ/(Rs+rπ),
    b1 = R'(Cπ + Cμ(1 + gm·RL)) + RL·Cμ, b2 = R'·RL·Cπ·Cμ, R' = Rs∥rπ.
    |H(jω)|² = |A0|²/2 da, con x = ω², b2²x² + (b1² − 2b2 − 2(Cμ/gm)²)x − 1 = 0,
    cuya raíz positiva es única. Miller (polo dominante) y constantes de
    tiempo en circuito abierto se dan como aproximaciones con su error."""
    calc = CALC["CI-CALC-gbw-etapa"]
    GM = _q(gm, "S", "gm")
    Rpi = _q(rpi, "ohm", "rπ")
    Cpi = _q(cpi, "F", "Cπ")
    Cmu = _q(cmu, "F", "Cμ")
    Rs = _q(rs, "ohm", "Rs")
    RL = _q(rl, "ohm", "RL'")
    if min(GM, Rpi, Cpi, Cmu, RL, Rs) <= 0:
        # Rs = 0 (fuente ideal) anula R' y el polo de entrada: la función
        # pasa a un polo y un cero y no se cubre aquí
        raise EntradaInvalida("gm, rπ, Cπ, Cμ, Rs y RL' positivos")
    tr = Traza()
    with con_precision():
        rp = Rs * Rpi / (Rs + Rpi)
        a0 = -GM * RL * Rpi / (Rs + Rpi)
        b1 = rp * (Cpi + Cmu * (1 + GM * RL)) + RL * Cmu
        b2 = rp * RL * Cpi * Cmu
        a = Cmu / GM
        bb = b1 * b1 - 2 * b2 - 2 * a * a
        x = (-bb + (bb * bb + 4 * b2 * b2).sqrt()) / (2 * b2 * b2)
        dos_pi = 2 * decimal_pi()
        fh = x.sqrt() / dos_pi
        gbw = abs(a0) * fh
        fh_miller = 1 / (dos_pi * rp * (Cpi + Cmu * (1 + GM * RL)))
        fh_ctc = 1 / (dos_pi * b1)
        ft = GM / (dos_pi * (Cpi + Cmu))
        err_miller = (fh_miller - fh) / fh
        err_ctc = (fh_ctc - fh) / fh
        # segundo camino: |H(jω)| en complejo, sin pasar por la cuadrática
        w = dos_pi * fh
        num_re, num_im = Decimal(1), -w * a
        den_re, den_im = 1 - b2 * w * w, b1 * w
        mag2 = a0 * a0 * (num_re ** 2 + num_im ** 2) / (den_re ** 2 + den_im ** 2)
        ok = abs(mag2 - a0 * a0 / 2) <= a0 * a0 * Decimal("1e-30")
    tr.anade("gbw", "H(s) exacta del híbrido-π: A0, b1, b2",
             despues=f"A0 = {a0}, b1 = {b1} s, b2 = {b2} s²",
             motivo="las dos ecuaciones de nodo (base interna y colector)")
    tr.anade("gbw", "|H(jω)| = |A0|/√2 ⇒ cuadrática en ω²",
             despues=f"fH = {fh} Hz, GBW = {gbw} Hz",
             motivo="el cero en +gm/Cμ entra en la ecuación: no se desprecia")
    tr.anade("gbw", "aproximaciones: Miller y constantes de tiempo",
             despues=f"fH Miller = {fh_miller} Hz ({err_miller:+.3%}), "
                     f"fH CTC = {fh_ctc} Hz ({err_ctc:+.3%})",
             motivo="las dos son cotas de libro; aquí se mide cuánto se alejan")
    return _res(calc, "GBW = |A0|·fH",
                {"A0": a0, "fH": fh, "GBW": gbw, "fH_miller": fh_miller,
                 "fH_ctc": fh_ctc, "fT": ft, "error_miller": err_miller,
                 "error_ctc": err_ctc},
                f"gm={gm}, rπ={rpi}, Cπ={cpi}, Cμ={cmu}, Rs={rs}, RL'={rl}",
                tr, ok, "|H(j2πfH)|² = |A0|²/2 cuadra" if ok else "DIFIERE",
                "Hz")


# ---------------------------------------------------------------------------
# CI-PW-19: red térmica de varias etapas, transitorio de Foster y pulsos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-red-termica", "dispositivos", "Red térmica de varias etapas",
    (("P", "W"), ("Ta", "1"), ("etapas", "[(nombre, Rth K/W)]"),
     ("foster", "[(Ri K/W, τi s)]"), ("cauer", "[(Rθi K/W, Cθi J/K)]"),
     ("tp", "s"), ("T", "s"), ("Tjmax", "1")),
    ("Tj", "temperaturas", "Pmax", "Zth_tp", "Zth_periodica", "Tj_pico",
     "foster_equivalente"),
    "serie térmica jc→cs→sa en régimen; Foster o Cauer (escalera RC de hasta 12 "
    "células, potencia en la unión) unión→ambiente en transitorio",
    "pulsos rectangulares de potencia constante; Cauer solo por su impedancia "
    "de punto motriz en la unión (se convierte a un Foster equivalente exacto); "
    "grados como números",
    "punto fijo del mapa de un periodo de la red de Foster; Cauer: fracción "
    "continua de Z(s) frente a su Foster equivalente", "PEE"))


def calc_red_termica(p: str, ta: str = "25", etapas: list | None = None,
                     foster: list | None = None, tp: str | None = None,
                     periodo: str | None = None, tjmax: str | None = None,
                     cauer: list | None = None):
    """Tj = Ta + P·ΣRθ con las temperaturas de cada nodo; con Foster,
    Zθ(tp) = ΣRi(1 − e^(−tp/τi)) y el pico periódico exacto
    ΔTi = P·Ri(1 − e^(−tp/τi))/(1 − e^(−T/τi)).

    ``cauer=[(Rθi, Cθi)]`` (escalera RC unión→ambiente, ver ``termica_cauer``)
    se convierte a su Foster equivalente exacto en la unión y sigue la misma ruta;
    no se puede dar a la vez que ``foster``."""
    calc = CALC["CI-CALC-red-termica"]
    P = _q(p, "W", "P")
    Ta = _num(ta, "Ta (°C)")
    if P < 0:
        raise EntradaInvalida("P ≥ 0")
    if foster and cauer:
        raise EntradaInvalida("da foster o cauer, no los dos: describen la misma red")
    if not etapas and not foster and not cauer:
        raise EntradaInvalida("etapas [(nombre, Rth)], foster [(Ri, τi)] o cauer [(Rθi, Cθi)]")
    tr = Traza()
    out: dict = {}
    ok = True
    with con_precision():
        if etapas:
            nombres, rs_ = [], []
            for nombre, r in etapas:
                R = _num(str(r), f"Rθ {nombre} (K/W)")
                if R <= 0:
                    raise EntradaInvalida(f"Rθ {nombre} > 0")
                nombres.append(str(nombre))
                rs_.append(R)
            rtot = sum(rs_, Decimal(0))
            tj = Ta + P * rtot
            # temperaturas de nodo, de la unión hacia el ambiente
            temps, t_act = [], tj
            for nombre, R in zip(nombres, rs_):
                t_act = t_act - P * R
                temps.append((nombre, t_act))
            out.update(Tj=tj, Rth_total=rtot, temperaturas=tuple(temps))
            ok = ok and abs(temps[-1][1] - Ta) <= Decimal("1e-30") * (1 + abs(Ta))
            tr.anade("termica", "Tj = Ta + P·(Rθ1 + … + Rθn)",
                     despues=f"Tj = {tj} °C (ΣRθ = {rtot} K/W)",
                     motivo="la misma potencia atraviesa toda la serie")
            if tjmax is not None:
                Tjm = _num(tjmax, "Tjmax (°C)")
                if Tjm <= Ta:
                    raise EntradaInvalida("Tjmax > Ta")
                out["Pmax"] = (Tjm - Ta) / rtot
                out["margen"] = Tjm - tj
        if foster or cauer:
            if tp is None:
                raise EntradaInvalida("foster/cauer necesita tp (duración del pulso)")
            Tp = _q(tp, "s", "tp")
            if Tp <= 0:
                raise EntradaInvalida("tp > 0")
            red = []
            if cauer:
                from academic_core.domain.circuits.circuits.termica_cauer import (
                    cauer_a_foster, valida_cauer,
                )
                for i, par in enumerate(cauer, 1):
                    if not isinstance(par, (tuple, list)) or len(par) != 2:
                        raise EntradaInvalida(f"célula {i}: se espera (Rθ en K/W, Cθ en J/K)")
                celulas = valida_cauer([(_num(str(r), f"Rθ{i} (K/W)"), _num(str(c), f"Cθ{i} (J/K)"))
                                        for i, (r, c) in enumerate(cauer, 1)])
                red, comp = cauer_a_foster(celulas)
                rth_c = comp["rth_total"]
                ok = (ok and abs(comp["suma_R"] - rth_c) <= rth_c * Decimal("1e-40")
                      and comp["residuo_autovector"] <= Decimal("1e-30")
                      and comp["desviacion_z"] <= Decimal("1e-40"))
                out["foster_equivalente"] = tuple(red)
                out["Rth_total_cauer"] = rth_c
                out["Tj_regimen"] = Ta + P * rth_c
                tr.anade("termica", "Cauer → Foster: Z(s) = e₁ᵀ(sC+G)⁻¹e₁ = Σ Rᵢ/(1+s·τᵢ)",
                         despues=f"{len(red)} células de Foster, ΣRᵢ = {comp['suma_R']} K/W "
                                 f"(ΣRθ = {rth_c})",
                         motivo="la escalera RC y su Foster equivalente tienen la misma impedancia "
                                "de punto motriz en la unión")
            else:
                for ri, taui in foster:
                    Ri, Ti = _num(str(ri), "Ri (K/W)"), _num(str(taui), "τi (s)")
                    if Ri <= 0 or Ti <= 0:
                        raise EntradaInvalida("Ri y τi positivos")
                    red.append((Ri, Ti))
            z_tp = sum((Ri * (1 - (-Tp / Ti).exp()) for Ri, Ti in red), Decimal(0))
            out["Zth_tp"] = z_tp
            out["Tj_pulso"] = Ta + P * z_tp
            tr.anade("termica", "Zθ(tp) = ΣRi·(1 − e^(−tp/τi))",
                     despues=f"Zθ(tp) = {z_tp} K/W",
                     motivo="cada célula RC de Foster responde sola al escalón")
            if periodo is not None:
                T = _q(periodo, "s", "T")
                if T <= Tp:
                    raise EntradaInvalida("T > tp (ciclo de trabajo < 1)")
                picos = [Ri * (1 - (-Tp / Ti).exp()) / (1 - (-T / Ti).exp())
                         for Ri, Ti in red]
                z_per = sum(picos, Decimal(0))
                out.update(Zth_periodica=z_per, Tj_pico=Ta + P * z_per,
                           ciclo=Tp / T)
                # segundo camino: el pico es punto fijo del mapa de un periodo
                for (Ri, Ti), pico in zip(red, picos):
                    valle = pico * (-(T - Tp) / Ti).exp()
                    otra = Ri + (valle - Ri) * (-Tp / Ti).exp()
                    ok = ok and abs(otra - pico) <= Ri * Decimal("1e-30")
                tr.anade("termica", "pico periódico exacto por célula",
                         despues=f"Zθ(tp, T) = {z_per} K/W, "
                                 f"Tj pico = {out['Tj_pico']} °C",
                         motivo="régimen periódico: el valle de un ciclo "
                                "es el arranque del siguiente")
            if tjmax is not None:
                out["margen_pulso"] = _num(tjmax, "Tjmax (°C)") - out.get(
                    "Tj_pico", out["Tj_pulso"])
    return _res(calc, "Tj = Ta + P·Zθ", out, f"P={p}, Ta={ta}", tr, ok,
                "nodos y punto fijo periódico cuadran" if ok else "DIFIERE",
                "°C·K/W", validez="grados como números; Foster o Cauer unión→ambiente")


__all__ = ["calc_semiconductor", "calc_portadores_ionizacion", "calc_dopado_desde_resistividad", "calc_exceso_portadores", "calc_jfet_diseno", "calc_diodo_ajuste", "calc_pn", "calc_diodo", "calc_zener",
           "calc_rectificador", "calc_bjt_q", "calc_bjt_ps", "calc_mos_q",
           "calc_mos_ps", "calc_jfet", "calc_parasitas", "calc_termica",
           "calc_gbw_etapa", "calc_red_termica"]


from academic_core.domain.circuits.circuits import calc_dispositivos_fisica  # noqa: E402,F401  (registra las calculadoras de física de dispositivos)
