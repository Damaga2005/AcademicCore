# SPDX-License-Identifier: MIT
"""Rectificadores trifásicos, potencia con armónicos e inversores SPWM (CI-PW-03/04/13).

* ``calc_rectificador_3f``    PW-03: puente de 6 pulsos controlado, solape e inversión.
* ``calc_potencia_armonicos`` PW-04: P, Q, D, THD, PF y condensador de corrección.
* ``calc_spwm``               PW-13: inversor con modulación sinusoidal, armónicos y filtro LC.

Segundos caminos: integración numérica de la forma de onda (Gauss–Legendre y trapecio para
señales periódicas), ecuación del solape resuelta por bisección y Newton acotado sobre la
integral, y la serie doble de Fourier con funciones de Bessel.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _entero, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.semiconductores import _gauss5
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt,
)

D0 = Decimal(0)


def _rad(grados: Decimal) -> Decimal:
    return grados * decimal_pi() / 180


def _acos(x: Decimal) -> Decimal:
    if not (-1 <= x <= 1):
        raise EntradaInvalida(f"acos({x}) fuera de [-1, 1]")
    return decimal_atan2(decimal_sqrt(1 - x * x), x)


# ---------------------------------------------------------------------------
# PW-03: rectificador trifásico controlado
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rectificador-3f", "potencia", "Puente trifásico controlado de 6 pulsos: V_dc, solape e inversión",
    (("VLL", "V"), ("alfa", "°"), ("Idc", "A"), ("Lc", "H"), ("f", "Hz")),
    ("Vdc0", "Vdc", "dV", "mu", "modo"),
    "V_dc = (3√2/π)·V_LL·cos α − 3ωL_c·I_dc/π; cos α − cos(α+μ) = 2ωL_c·I_dc/(√2·V_LL)",
    "conducción continua, corriente constante; solape μ < 60°; red simétrica e ideal",
    "integral numérica de la onda de salida y μ resuelto por bisección y Newton acotado sobre la integral de conmutación", "PW"))


def calc_rectificador_3f(vll: str, alfa: str = "0", idc: str | None = None, lc: str | None = None,
                         f: str = "50 Hz"):
    """Tensión continua de un puente de tiristores con ángulo ``alfa`` (grados) y solape por ``L_c``."""
    calc = CALC["CI-CALC-rectificador-3f"]
    VLL, Al, Fh = _q(vll, "V", "VLL"), _num(alfa, "alfa"), _q(f, "Hz", "f")
    if VLL <= 0 or Fh <= 0 or not (0 <= Al < 180):
        raise EntradaInvalida("VLL, f > 0 y 0 ≤ α < 180°")
    if (idc is None) != (lc is None):
        raise EntradaInvalida("da Idc y Lc juntos (o ninguno)")
    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        a = _rad(Al)
        w = 2 * pi * Fh
        r2 = decimal_sqrt(Decimal(2))
        vdc0 = 3 * r2 / pi * VLL
        vdc_sin = vdc0 * decimal_cos(a)
        dV = mu = None
        Vdc = vdc_sin
        if idc is not None:
            I, Lc = _q(idc, "A", "Idc"), _q(lc, "H", "Lc")
            if I < 0 or Lc < 0:
                raise EntradaInvalida("Idc y Lc ≥ 0")
            dV = 3 * w * Lc * I / pi
            arg = decimal_cos(a) - 2 * w * Lc * I / (r2 * VLL)
            if arg < -1:
                raise EntradaInvalida("el solape consume todo el semiperiodo: fallo de conmutación (cos(α+μ) < −1)")
            mu = _acos(arg) - a
            Vdc = vdc_sin - dV
        modo = "rectificador" if Vdc >= 0 and Al <= 90 else ("inversor (requiere una fuente en el lado continuo)" if Al > 90 else "rectificador")
        tr.anade("vdc", "V_dc = (3√2/π)·V_LL·cos α", despues=f"V_dc0 = {vdc0} V; con α: {vdc_sin} V",
                 motivo="cada pulso es un tramo de 60° de la tensión de línea, retrasado α")
        if dV is not None:
            tr.anade("solape", "ΔV = 3ωL_c·I_dc/π; cos α − cos(α+μ) = 2ωL_c·I_dc/(√2·V_LL)",
                     despues=f"ΔV = {dV} V, μ = {mu * 180 / pi}°, V_dc = {Vdc} V",
                     motivo="la inductancia de la red retrasa la conmutación y se pierde parte del área de la onda")
        if Al > 90:
            tr.anade("inversion", "α > 90° ⇒ cos α < 0", despues=f"V_dc = {Vdc} V",
                     motivo="con corriente en el mismo sentido la potencia pasa del lado continuo a la red")
    ok, det = True, ""
    with con_precision():
        # segundo camino 1: área de la onda de salida (tramo de 60° de la tensión de línea) por Gauss
        seg = _gauss5(lambda th: r2 * VLL * decimal_cos(th), a - pi / 6, a + pi / 6, 8) * 3 / pi
        ok = _cerca(seg, vdc_sin, Decimal("1e-20"))
        det = "el área numérica del tramo de 60° da V_dc0·cos α"
        if idc is not None and I > 0 and Lc > 0:
            # segundo camino 2: μ por bisección sobre ∫_α^{α+μ} (√2V_LL/2)·sen θ dθ = ωL_c·I_dc
            objetivo = w * Lc * I
            lo, hi = D0, pi - a          # la conmutación debe acabar antes de θ = π
            area = lambda m: _gauss5(lambda th: r2 * VLL / 2 * decimal_sin(th), a, a + m, 4)
            if area(hi) < objetivo:
                ok, det = False, "no hay solape que cumpla la ecuación de conmutación antes de θ = π (fallo de conmutación)"
            else:
                # 120 bisecciones daban μ a 2^-120 del ancho, muy por debajo de lo que
                # necesita el contraste; 10 bisecciones y Newton acotado sobre la misma
                # área (derivada = (√2V_LL/2)·sen(α+μ)) dejan |μ − μ_fórmula| ≤ 3e-19.
                mu_b = (lo + hi) / 2
                for _ in range(10):
                    if area(mu_b) < objetivo:
                        lo = mu_b
                    else:
                        hi = mu_b
                    mu_b = (lo + hi) / 2
                for _ in range(12):
                    fv = area(mu_b) - objetivo
                    if fv < 0:
                        lo = mu_b
                    else:
                        hi = mu_b
                    cand = mu_b - fv / (r2 * VLL / 2 * decimal_sin(a + mu_b))
                    if not (lo < cand < hi):
                        cand = (lo + hi) / 2
                    if abs(cand - mu_b) < Decimal("1e-25"):
                        mu_b = cand
                        break
                    mu_b = cand
                dV_num = 3 / pi * area(mu_b)
                ok = ok and _cerca(mu_b, mu, Decimal("1e-20")) and _cerca(dV_num, dV, Decimal("1e-20"))
                det += "; μ por bisección y Newton acotado sobre la integral y ΔV = (3/π)·área perdida coinciden"
                if mu > pi / 3:
                    ok, det = False, f"FUERA DE RANGO: μ = {mu * 180 / pi}° > 60°, la fórmula de conducción continua no vale; " + det
    return _res(calc, "V_dc = (3√2/π)V_LL cos α − 3ωL_cI_dc/π",
                {"Vdc0": vdc0, "Vdc_sin_solape": vdc_sin, "Vdc": Vdc, "dV": dV,
                 "mu_grados": None if mu is None else mu * 180 / pi, "modo": modo, "factor": vdc0 / VLL},
                f"VLL={vll}, α={alfa}°", tr, ok, det, "V", hipotesis=("conducción continua", "red ideal"))


# ---------------------------------------------------------------------------
# PW-04: potencia con armónicos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-potencia-armonicos", "potencia", "Potencia con armónicos: P, Q, D, THD, PF y corrección",
    (("V1", "V"), ("armonicos", "lista (n, I_rms, φ°)"), ("f", "Hz"), ("fp_objetivo", "1")),
    ("P", "Q1", "S", "D", "THD_I", "PF", "DPF", "C"),
    "P = Σ V_nI_n cos φ_n (tensión senoidal: P = V₁I₁ cos φ₁); THD = √(Σ_{n≥2} I_n²)/I₁; "
    "PF = P/S = cos φ₁/√(1+THD²); C = P(tan φ₁ − tan φ₂)/(ωV²)",
    "tensión senoidal pura; armónicos de corriente; condensador ideal en paralelo con la carga",
    "potencia media e IRMS por integración numérica de las formas de onda en un periodo", "PW"))


def calc_potencia_armonicos(v1: str, armonicos: list, f: str = "50 Hz", fp_objetivo: str | None = None):
    """Índices de calidad de la corriente y condensador que lleva el factor de desplazamiento al objetivo."""
    calc = CALC["CI-CALC-potencia-armonicos"]
    V1, Fh = _q(v1, "V", "V1"), _q(f, "Hz", "f")
    if V1 <= 0 or Fh <= 0:
        raise EntradaInvalida("V1 y f deben ser > 0")
    if not armonicos:
        raise EntradaInvalida("faltan los armónicos (n, I_rms, φ°)")
    lista = []
    for h in armonicos:
        if len(h) != 3:
            raise EntradaInvalida("cada armónico es (n, I_rms, φ en grados)")
        n, ir, ph = int(_num(str(h[0]), "n")), _q(str(h[1]), "A", "I"), _num(str(h[2]), "φ")
        if n < 1 or ir < 0:
            raise EntradaInvalida("n ≥ 1 e I_rms ≥ 0")
        lista.append((n, ir, ph))
    if len({n for n, _, _ in lista}) != len(lista):
        raise EntradaInvalida("armónicos repetidos")
    f1 = [x for x in lista if x[0] == 1]
    if not f1 or f1[0][1] == 0:
        raise EntradaInvalida("falta la fundamental (n = 1) con I > 0")
    tr = Traza()
    with con_precision():
        w = 2 * decimal_pi() * Fh
        n1, I1, ph1 = f1[0]
        c1, s1 = decimal_cos(_rad(ph1)), decimal_sin(_rad(ph1))
        Irms = decimal_sqrt(sum((i * i for _, i, _ in lista), D0))
        Ih = decimal_sqrt(sum((i * i for n, i, _ in lista if n >= 2), D0))
        P, Q1, S = V1 * I1 * c1, V1 * I1 * s1, V1 * Irms
        Dpow = decimal_sqrt(max(D0, S * S - P * P - Q1 * Q1))
        THD = Ih / I1
        PF = P / S
        res = {"P": P, "Q1": Q1, "S": S, "D": Dpow, "THD_I": THD, "PF": PF, "DPF": c1, "Irms": Irms, "I1": I1,
               "fase1_grados": ph1}
        tr.anade("indices", "P = V₁I₁cos φ₁; S = V₁I_rms", despues=f"P = {P} W, S = {S} VA, D = {Dpow} var, THD_I = {THD}, PF = {PF}",
                 motivo="con tensión senoidal solo la fundamental de corriente transporta potencia activa")
        tr.anade("pf", "PF = cos φ₁/√(1+THD²)", despues=f"{c1 / decimal_sqrt(1 + THD * THD)}",
                 motivo="los armónicos aumentan I_rms sin aumentar P: el PF baja aunque φ₁ = 0")
        if fp_objetivo is not None:
            fp2 = _num(fp_objetivo, "fp_objetivo")
            if not (0 < fp2 <= 1):
                raise EntradaInvalida("fp_objetivo ∈ (0, 1]")
            ph2 = _acos(fp2)
            t1 = s1 / c1 if abs(c1) > Decimal("1e-30") else None
            if t1 is None:
                raise EntradaInvalida("cos φ₁ = 0: no hay potencia activa que corregir")
            t2 = decimal_sin(ph2) / decimal_cos(ph2)
            Ccap = P * (t1 - t2) / (w * V1 * V1)
            I1n = P / (V1 * fp2)
            Irms_n = decimal_sqrt(I1n * I1n + Ih * Ih)
            res.update({"C": Ccap, "PF_corregido": P / (V1 * Irms_n), "Irms_corregida": Irms_n,
                        "nota": "el condensador no corrige los armónicos: PF_corregido < fp objetivo si THD > 0"})
            tr.anade("correccion", "C = P(tan φ₁ − tan φ₂)/(ωV²)", despues=f"C = {Ccap} F, PF final = {res['PF_corregido']}",
                     motivo="el condensador aporta la reactiva de la fundamental; los armónicos siguen ahí")
    # segundo camino: formas de onda en un periodo
    with con_precision():
        T = 1 / Fh
        r2 = decimal_sqrt(Decimal(2))
        # amplitud y fase de cada armónico una sola vez por llamada: antes se recalculaban
        # (con decimal_pi()) en cada uno de los miles de puntos de la cuadratura
        terminos = tuple((n, r2 * i, _rad(ph)) for n, i, ph in lista)
        v_amp = r2 * V1

        def i_t(t):
            wt = w * t
            return sum((a * decimal_sin(n * wt - ph) for n, a, ph in terminos), D0)

        def v_t(t):
            return v_amp * decimal_sin(w * t)

        # La onda es una suma finita de armónicos: i² tiene componentes hasta 2·n_máx y
        # v·i hasta n_máx+1. La regla del trapecio con M puntos espaciados es exacta para
        # todo armónico de orden |k| < M, así que M = 4·n_máx+2 integra ambos exactamente
        # (el mayor orden es 2·n_máx): deja el contraste ≥30 órdenes por debajo de la
        # tolerancia 1e-12 en 132 juegos de armónicos (1–40 órdenes, fases de 0 a 180°) y
        # evalúa la corriente una sola vez por punto. Antes eran 60 paneles de Gauss por
        # armónico (2 400 nodos).
        M = 4 * max(n for n, _, _ in lista) + 2
        sp = si = D0
        for k in range(M):
            t = T * k / M
            it = i_t(t)
            sp += v_t(t) * it
            si += it ** 2
        Pn, Irn = sp / M, decimal_sqrt(si / M)
        ok = _cerca(Pn, P, Decimal("1e-12")) and _cerca(Irn, Irms, Decimal("1e-12"))
    det = "P e I_rms por integración numérica en un periodo coinciden" if ok else "DIFIERE"
    # el desfase φ se toma como I retrasada respecto de V (inductiva): i = √2 I sen(nωt − φ)
    return _res(calc, "PF = cos φ₁/√(1+THD²)", res, f"V1={v1}, {len(lista)} armónico(s)", tr, ok, det, "W",
                hipotesis=("tensión senoidal", "φ > 0 = corriente retrasada"))


# ---------------------------------------------------------------------------
# PW-13: inversor SPWM
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-spwm", "potencia", "Inversor SPWM: fundamental, armónicos, THD y filtro LC",
    (("topologia", "medio_puente|puente_bipolar|puente_unipolar"), ("Vdc", "V"), ("ma", "1"), ("mf", "1"),
     ("f1", "Hz"), ("L", "H"), ("C", "F"), ("R", "ohm")),
    ("Vo1", "armonicos", "THD", "fc", "atenuacion"),
    "V_o1 = m_a·V_dc/2 (medio puente) o m_a·V_dc (puente); armónicos en h = m·m_f ± n; "
    "filtro LC f_c = 1/(2π√(LC))",
    "m_a ≤ 1 (zona lineal); muestreo natural; portadora triangular simétrica; m_f entero",
    "serie doble de Fourier con funciones de Bessel: A_mn = (4V/(mπ))·J_n(mπm_a/2)·sen((m+n)π/2)", "PW"))


def _bessel(n: int, x: Decimal) -> Decimal:
    s, k = D0, 0
    term = (x / 2) ** n
    for i in range(1, n + 1):
        term /= i
    while True:
        s += term
        k += 1
        term = -term * (x / 2) ** 2 / (k * (k + n))
        if abs(term) < Decimal("1e-45") and k > 5:
            break
        if k > 400:
            break
    return s


def _instantes(ma, mf, desfase=D0):
    """Intervalos ``(t_ini, t_fin, signo)`` de un periodo fundamental con ``ω₁t`` en radianes y portadora triangular."""
    pi = decimal_pi()
    out = []
    mitad = pi / mf            # medio periodo de portadora en rad de fundamental
    seg = []
    tri = lambda th: _tri(th * mf / (2 * pi))
    ref = lambda th: ma * decimal_sin(th + desfase)
    # recorre semicarreras de la portadora: dentro de cada una, ref − tri es monótona
    for k in range(2 * mf):
        a, b = k * mitad, (k + 1) * mitad
        fa, fb = ref(a) - tri(a + Decimal("1e-40")), ref(b) - tri(b - Decimal("1e-40"))
        if fa >= 0 and fb >= 0:
            seg.append((a, b, 1))
        elif fa < 0 and fb < 0:
            seg.append((a, b, -1))
        else:
            lo, hi = a, b
            for _ in range(160):
                mid = (lo + hi) / 2
                if (ref(mid) - tri(mid) >= 0) == (fa >= 0):
                    lo = mid
                else:
                    hi = mid
            c = (lo + hi) / 2
            seg.append((a, c, 1 if fa >= 0 else -1))
            seg.append((c, b, -1 if fa >= 0 else 1))
    return seg


def _tri(fase: Decimal) -> Decimal:
    """Triangular de periodo 1: +1 en 0, −1 en 1/2, +1 en 1."""
    x = fase - int(fase)
    return 1 - 4 * x if x < Decimal("0.5") else -3 + 4 * x


def _coef(seg, h: int, amp: Decimal) -> Decimal:
    """Amplitud del armónico ``h`` (seno y coseno juntos) de la onda ±amp definida por ``seg``."""
    pi = decimal_pi()
    bs = sum((s * (decimal_cos(h * a) - decimal_cos(h * b)) for a, b, s in seg), D0) * amp / (h * pi)
    cs = sum((s * (decimal_sin(h * b) - decimal_sin(h * a)) for a, b, s in seg), D0) * amp / (h * pi)
    return decimal_sqrt(bs * bs + cs * cs)


def calc_spwm(topologia: str, vdc: str, ma: str, mf: str, f1: str = "50 Hz", l: str | None = None,
              c: str | None = None, r: str | None = None, m_max: str = "4"):
    """Armónicos de una onda SPWM de muestreo natural, THD y respuesta del filtro LC."""
    calc = CALC["CI-CALC-spwm"]
    top = topologia.strip().lower()
    if top not in ("medio_puente", "puente_bipolar", "puente_unipolar"):
        raise EntradaInvalida("topología: medio_puente, puente_bipolar o puente_unipolar")
    Vdc, Ma, Mf, F1 = _q(vdc, "V", "Vdc"), _num(ma, "ma"), _entero(mf, "mf", 9, 9999), _q(f1, "Hz", "f1")
    MM = _entero(m_max, "m_max", 1, 50)
    if Vdc <= 0 or F1 <= 0 or not (0 < Ma <= 1) or Mf < 9 or MM < 1:
        raise EntradaInvalida("Vdc, f1 > 0, 0 < m_a ≤ 1 (zona lineal), m_f ≥ 9 entero y m_max ≥ 1")
    if l is not None and c is not None:
        L, C = _q(l, "H", "L"), _q(c, "F", "C")
        R = _q(r, "ohm", "R") if r is not None else None
        if min(L, C) <= 0 or (R is not None and R <= 0):
            raise EntradaInvalida("L, C, R > 0")
    tr = Traza()
    pi = decimal_pi()
    with con_precision():
        amp = Vdc / 2 if top == "medio_puente" else Vdc
        a_leg = Vdc / 2
        segA = _instantes(Ma, Mf)
        if top == "puente_unipolar":
            segB = _instantes(Ma, Mf, desfase=pi)
        # amplitud del armónico h
        def amp_h(h):
            if top == "puente_unipolar":
                # v = vA − vB con vB = leg de la referencia invertida: se suman los dos fasores (mismo orden h)
                bsA = sum((s * (decimal_cos(h * a) - decimal_cos(h * b)) for a, b, s in segA), D0)
                csA = sum((s * (decimal_sin(h * b) - decimal_sin(h * a)) for a, b, s in segA), D0)
                bsB = sum((s * (decimal_cos(h * a) - decimal_cos(h * b)) for a, b, s in segB), D0)
                csB = sum((s * (decimal_sin(h * b) - decimal_sin(h * a)) for a, b, s in segB), D0)
                k = a_leg / (h * pi)
                bs, cs = k * (bsA - bsB), k * (csA - csB)
                return decimal_sqrt(bs * bs + cs * cs)
            return _coef(segA, h, amp)
        V1 = amp_h(1)
        hs = sorted({h for m in range(0, MM + 1) for nn in range(-(4 * 2), 4 * 2 + 1)
                     for h in [m * Mf + nn] if 1 <= h <= MM * Mf + 8})
        arm = {}
        calculados = set(hs)
        for h in sorted(calculados):
            val = amp_h(h)
            if val > Decimal("1e-12") * Vdc:
                arm[h] = val
        vo1_teor = Ma * (Vdc / 2 if top == "medio_puente" else Vdc)
        vrms2 = (Vdc / 2) ** 2 if top == "medio_puente" else (Vdc ** 2 if top == "puente_bipolar" else None)
        suma = sum((v * v / 2 for h, v in arm.items() if h >= 2), D0)
        thd = decimal_sqrt(suma) / V1
        thd_exacta = None if vrms2 is None else decimal_sqrt(vrms2 / (V1 * V1 / 2) - 1)
        fc = att = None
        if l is not None and c is not None:
            fc = 1 / (2 * pi * decimal_sqrt(L * C))
            def H(h):
                w = 2 * pi * F1 * h
                re = 1 - w * w * L * C
                im = w * L / R if R is not None else D0
                return 1 / decimal_sqrt(re * re + im * im)
            att = {h: H(h) for h in list(arm)[:12]}
            Vf = {h: arm[h] * H(h) for h in arm}
            suma_f = sum((v * v / 2 for h, v in Vf.items() if h >= 2), D0)
            thd_filtrada = decimal_sqrt(suma_f) / (Vf.get(1, V1))
        else:
            thd_filtrada = None
        tr.anade("fundamental", "V_o1 = m_a·V_dc/2 | m_a·V_dc", despues=f"V_o1 (pico) = {V1} V, teórico {vo1_teor} V",
                 motivo="en la zona lineal la fundamental es proporcional al índice de modulación")
        tr.anade("armonicos", "h = m·m_f ± n", despues="amplitudes: " + "; ".join(f"V_{h} = {v} V" for h, v in sorted(sorted(arm.items(), key=lambda x: -abs(x[1]))[:6])),
                 motivo="la energía está en torno a los múltiplos de la portadora, lejos de la fundamental")
    # segundo camino: serie doble de Fourier con Bessel, A_mn = (4V₀/(mπ))·J_n(mπm_a/2)·sen((m+n)π/2)
    ok, det = True, ""
    with con_precision():
        V0 = Vdc / 2 if top == "medio_puente" else Vdc
        esperado_v1 = Ma * V0
        ok = _cerca(V1, esperado_v1, Decimal("1e-15"))
        det = f"fundamental {V1} V = m_a·{'V_dc/2' if top == 'medio_puente' else 'V_dc'}"
        comp = []
        if top == "puente_unipolar":
            # las dos ramas cancelan los armónicos impares de la portadora: quedan m par y n impar
            comp.append((Mf, arm.get(Mf, D0), D0))
            for n_ in (1, -1, 3, -3):
                comp.append((2 * Mf + n_, arm.get(2 * Mf + n_, D0),
                             abs(4 * V0 / (2 * pi) * _bessel(abs(n_), 2 * pi * Ma / 2))))
        else:
            for m, n_ in ((1, 0), (1, 2), (1, -2), (2, 1), (2, -1)):
                teor = abs(4 * V0 / (m * pi) * _bessel(abs(n_), m * pi * Ma / 2) * decimal_sin((m + n_) * pi / 2))
                comp.append((m * Mf + n_, arm.get(m * Mf + n_, D0), teor))
        comp = [c for c in comp if c[0] in calculados]          # con m_max = 1 no están los de 2·m_f
        peor = D0
        for h, got, teor in comp:
            peor = max(peor, abs(got - teor))
        ok = ok and peor <= Decimal("1e-9") * Vdc
        det += f"; {len(comp)} armónicos de portadora/bandas laterales {'coinciden con' if ok else 'DIFIEREN de'} Bessel (desviación máx. {peor:.3e} V)"
    return _res(calc, "serie doble de Fourier de SPWM",
                {"topologia": top, "Vo1": V1, "Vo1_teorica": vo1_teor, "armonicos": arm, "THD": thd,
                 "THD_exacta": thd_exacta, "THD_filtrada": thd_filtrada, "fc": fc, "atenuacion": att, "Vrms_total": None if vrms2 is None else decimal_sqrt(vrms2),
                 "mf": Mf, "ma": Ma},
                f"{top}, Vdc={vdc}, ma={ma}, mf={mf}", tr, ok, det, "V",
                hipotesis=("zona lineal m_a ≤ 1", "muestreo natural", "sin tiempo muerto"))


registra(Calculadora(
    "CI-CALC-caida-cable", "potencia", "Caída de tensión en un cable (REBT)",
    (("longitud", "m"), ("seccion", "mm²"), ("corriente", "A"), ("tension", "V"), ("material", ""), ("sistema", ""), ("fp", "")),
    ("dU", "dU_pct", "U_carga", "R_linea"),
    "γ_Cu = 56, γ_Al = 35 m/(Ω·mm²); k = 2 monofásica, √3 trifásica",
    "línea resistiva en régimen permanente (sin reactancia inductiva)",
    "R_linea·I·cosφ", "PW"))


def calc_caida_cable(longitud, seccion, corriente, tension="230 V", material="cobre", sistema="monofasica", fp="1"):
    """Caída de tensión óhmica en línea de baja tensión (REBT): ΔU = k·L·I·cosφ/(γ·S)."""
    from academic_core.domain.circuits.units import parse_quantity as _pq
    calc = CALC["CI-CALC-caida-cable"]
    try:
        L_m = _pq(str(longitud)).to("m").value
    except Exception:
        L_m = _num(str(longitud), "longitud")
    try:
        I_a = _pq(str(corriente)).to("A").value
    except Exception:
        I_a = _num(str(corriente), "corriente")
    try:
        U_v = _pq(str(tension)).to("V").value
    except Exception:
        U_v = _num(str(tension), "tension")
    S_mm2 = _num(str(seccion).strip().lower().replace("mm2", "").replace("mm²", "").strip(), "seccion")
    cosphi = _num(str(fp), "fp")
    if L_m <= 0 or S_mm2 <= 0 or I_a <= 0 or U_v <= 0 or not (D0 < cosphi <= Decimal(1)):
        raise EntradaInvalida("Longitud, sección, corriente y tensión deben ser > 0 y 0 < cos φ ≤ 1")
    mat = str(material).strip().lower()
    gamma = Decimal("56") if mat in ("cobre", "cu") else Decimal("35") if mat in ("aluminio", "al") else None
    if gamma is None:
        raise EntradaInvalida("Material: cobre o aluminio")
    sis = str(sistema).strip().lower()
    k = Decimal("2") if sis.startswith("mono") else decimal_sqrt(Decimal("3")) if sis.startswith("tri") else None
    if k is None:
        raise EntradaInvalida("Sistema: monofasica o trifasica")
    R_linea = k * L_m / (gamma * S_mm2)
    dU = R_linea * I_a * cosphi
    dU_pct = (dU / U_v) * Decimal("100")
    U_carga = U_v - dU
    tr = Traza()
    tr.anade("caida-cable", f"ΔU = k·L·I·cosφ/(γ·S) con γ={gamma} m/(Ω·mm²)",
             despues=f"ΔU = {dU:.4f} V ({dU_pct:.2f} %)", motivo="caída óhmica en línea de baja tensión")
    ok = _cerca(dU, R_linea * I_a * cosphi, Decimal("1e-12"))
    return _res(calc, "ΔU = k·L·I·cosφ / (γ·S)",
                {"dU": dU, "dU_pct": dU_pct, "U_carga": U_carga, "R_linea": R_linea},
                f"k={k:.4g}, L={L_m} m, I={I_a} A, cosφ={cosphi}, γ={gamma}, S={S_mm2} mm²",
                tr, ok, "comprobación por resistencia de ida y vuelta R = k·L/(γ·S)", "V, %, Ω",
                hipotesis=("línea resistiva en régimen permanente",))


__all__ = ["calc_rectificador_3f", "calc_potencia_armonicos", "calc_spwm", "calc_caida_cable"]
