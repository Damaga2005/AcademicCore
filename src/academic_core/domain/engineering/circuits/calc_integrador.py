# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador inversores con op-amp ideal o no ideal.

Integrador: ``C·dVo/dt = −Vi/R − Vo/Rp`` con op-amp ideal (``Rp`` es la
resistencia de deriva en paralelo con C; sin ella, ``Vo(t) = Vo(0) −
Vi·t/(R·C)``). Op-amp no ideal opcional: offset ``Vos`` (fuente en la
entrada no inversora), corriente de polarización ``Ib`` (sale del nodo
inversor) y ganancia en lazo abierto ``A0`` constante. Con ``V− = Vos −
Vo/A0`` la ecuación sigue siendo lineal de primer orden:
``C(1 + 1/A0)·Vo' = −(Vi − Vos)/R + Ib + Vos/Rp − Vo·[1/(A0·R) + (1 + 1/A0)/Rp]``.
Con ``gbw`` el op-amp es de un polo (``A0/(1 + s·A0/ωt)``, o ``ωt/s`` sin A0)
y el sistema pasa a dos estados (Vc, Vo), resuelto en forma cerrada por
Cayley–Hamilton (autovalores reales, dobles o complejos, λ = 0 incluido).
Con ``sr`` (slew-rate) el modelo es el de libro: el op-amp es lineal con
V− = V+ o se desliza a ±SR; el tramo deslizante tiene forma cerrada para V−
y termina cuando V− vuelve a V+ (bisección). Solo con ganancia infinita y
sin GBW; combinado con A0 o GBW se rechaza.

Derivador: ``Vo = −R·C·dVi/dt`` con op-amp ideal. Opcionales: op-amp de un
polo ``A(s) = ωt/s`` (``ωt = 2π·GBW``) y ``Rs`` en serie con C, que dan
``H(s) = −sRC / (1 + s(Rs·C + 1/ωt) + s²(R + Rs)·C/ωt)``: con GBW aparece un
par de polos en ``ω0 = √(ωt/((R + Rs)·C))`` y Rs baja su Q. Con rampa y GBW
o Rs se da el transitorio (sobreoscilación, pico, establecimiento al 2 % y si
la rampa dura lo bastante para llegar al régimen). Con ``sr`` se dice si la
salida pide más pendiente que el slew-rate y, en la senoide ideal, la
frecuencia máxima sin recorte; la onda deformada por slew no se calcula.

Convenciones declaradas: entrada que se aplica en ``t = 0``, ``Vo`` medido
respecto a masa, condición inicial dada como ``Vo(0)``; el op-amp satura de
forma simétrica en ``±Vsat`` sin retardo. Cuando la salida alcanza el carril
se queda en él mientras la entrada siga igual: la recuperación del carril
depende del dispositivo (dato de hoja) y no se modela: el cálculo es con
una entrada que no cambia después de saturar. El derivador sin Rs ni GBW es
el modelo del temario (inestable en un circuito real).

Segundo camino, distinto de la forma cerrada: RK4 en ``Decimal`` sobre la
tensión del condensador (integrador; con GBW sobre (Vc, Vo) con paso ligado
a ωt, y sin sello si haría falta más de ``_PASOS_RK4_MAX`` pasos; en slew
sobre V−), diferencias finitas centradas sobre la entrada (derivador ideal),
eliminación de las ecuaciones nodales complejas (derivador con GBW o Rs) y
RK4 del par de polos (transitorio de la rampa).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)

registra(Calculadora(
    "CI-CALC-integrador", "analogico", "Integrador inversor con op-amp",
    (("R", "ohm"), ("C", "F"), ("Vi", "V"), ("Vsat", "V"), ("Vo0", "V"),
     ("Rp", "ohm"), ("t", "s"), ("Vos", "V"), ("Ib", "A"), ("A0", "1"),
     ("GBW", "Hz"), ("SR", "V/s")),
    ("Vo", "t_sat", "tau", "Rp_max"),
    "entrada DC desde t = 0; Vo(0) dado; carril simétrico ±Vsat",
    "op-amp con A0, un polo (GBW), offset Vos y polarización Ib; slew-rate "
    "solo con ganancia infinita y sin GBW; sin recuperación del carril",
    "RK4 en Decimal (Vc, o Vc y Vo con GBW, o V− en slew)", "CA"))

registra(Calculadora(
    "CI-CALC-derivador", "analogico", "Derivador inversor con op-amp",
    (("R", "ohm"), ("C", "F"), ("Va", "V"), ("f", "Hz"), ("Vsat", "V"),
     ("GBW", "Hz"), ("Rs", "ohm"), ("SR", "V/s")),
    ("Vo_pico", "ganancia", "fase"),
    "senoide de amplitud Va o rampa Va en t_rampa; carril simétrico ±Vsat",
    "op-amp ideal o de un polo (A = ωt/s, ωt = 2π·GBW); Rs opcional en serie "
    "con C; senoide en régimen permanente; rampa con transitorio; slew-rate "
    "solo como condición (sin la onda deformada)",
    "diferencias finitas sobre la entrada; con GBW o Rs, ecuaciones nodales "
    "complejas y RK4 del par de polos", "CA"))

_PASOS_RK4 = 2000
_PASOS_RK4_MAX = 300_000


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _positivo(texto, unidad: str, que: str) -> Fraction:
    v = Fraction(_base(_mag(texto, unidad, que)))
    if v <= 0:
        raise EntradaInvalida(f"{que} positivo")
    return v


def _exp(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import make_context
    return make_context().exp(x)


def _ln(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import make_context
    return make_context().ln(x)


def _rk4(f, y0: Decimal, t_fin: Decimal, n: int) -> Decimal:
    """RK4 de ``y' = f(y)`` autónoma, ``n`` pasos, de 0 a ``t_fin``."""
    h = t_fin / n
    y = y0
    for _ in range(n):
        k1 = f(y)
        k2 = f(y + h * k1 / 2)
        k3 = f(y + h * k2 / 2)
        k4 = f(y + h * k3)
        y += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return y


def _rk4_2(f, x0: tuple, t_fin: Decimal, n: int) -> tuple:
    """RK4 de ``x' = f(x)`` con ``x`` de dos componentes."""
    h = t_fin / n
    x = x0
    for _ in range(n):
        k1 = f(x)
        k2 = f(tuple(xi + h * ki / 2 for xi, ki in zip(x, k1)))
        k3 = f(tuple(xi + h * ki / 2 for xi, ki in zip(x, k2)))
        k4 = f(tuple(xi + h * ki for xi, ki in zip(x, k3)))
        x = tuple(xi + h * (a + 2 * b + 2 * cc + d) / 6
                  for xi, a, b, cc, d in zip(x, k1, k2, k3, k4))
    return x


def _sin(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_sin, make_context
    return decimal_sin(x, make_context())


def _cos(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_cos, make_context
    return decimal_cos(x, make_context())


def _g(lam: Decimal, t: Decimal) -> Decimal:
    """``∫₀ᵗ e^{λs} ds`` (= t con λ = 0), sin cancelación para |λt| pequeño."""
    z = lam * t
    if abs(z) < Decimal("1e-12"):
        return t * (1 + z / 2 + z * z / 6 + z * z * z / 24)
    return (_exp(z) - 1) / lam


def _h(lam: Decimal, t: Decimal) -> Decimal:
    """``∫₀ᵗ s·e^{λs} ds`` (= t²/2 con λ = 0)."""
    z = lam * t
    if abs(z) < Decimal("1e-12"):
        return t * t * (Decimal(1) / 2 + z / 3 + z * z / 8 + z * z * z / 30)
    return (_exp(z) * (z - 1) + 1) / (lam * lam)


def _lineal_2x2(m, u, x0, t: Decimal):
    """``x(t)`` de ``x' = M·x + u`` (2×2) por Cayley–Hamilton:
    ``e^{Mt} = α0·I + α1·M`` y ``∫₀ᵗ e^{Ms} ds = β0·I + β1·M``, con los
    casos de autovalores reales distintos, dobles o complejos (λ = 0 incluido)."""
    (a, b), (c, d) = m
    tr_m, det = a + d, a * d - b * c
    disc = tr_m * tr_m / 4 - det
    if disc > 0:
        r = disc.sqrt()
        l1, l2 = tr_m / 2 + r, tr_m / 2 - r
        e1, e2 = _exp(l1 * t), _exp(l2 * t)
        # e^{Mt} = [e1(M − l2) − e2(M − l1)]/(l1 − l2)
        al1, al0 = (e1 - e2) / (l1 - l2), (l1 * e2 - l2 * e1) / (l1 - l2)
        g1, g2 = _g(l1, t), _g(l2, t)
        be1, be0 = (g1 - g2) / (l1 - l2), (l1 * g2 - l2 * g1) / (l1 - l2)
    elif disc == 0:
        lam = tr_m / 2
        el = _exp(lam * t)
        # e^{Mt} = e^{λt}(I + t(M − λ))
        al1, al0 = t * el, el * (1 - lam * t)
        gg, hh = _g(lam, t), _h(lam, t)
        be1, be0 = hh, gg - lam * hh
    else:
        sig, w = tr_m / 2, (-disc).sqrt()
        es = _exp(sig * t)
        cw, sw = _cos(w * t), _sin(w * t)
        # e^{Mt} = e^{σt}[cos ωt·I + (sin ωt/ω)(M − σ)]
        al1, al0 = es * sw / w, es * (cw - sig * sw / w)
        k = sig * sig + w * w
        gc = (es * (sig * cw + w * sw) - sig) / k
        gs = (es * (sig * sw - w * cw) + w) / k
        be1, be0 = gs / w, gc - sig * gs / w

    def _ap(al0_, al1_, v):
        return (al0_ * v[0] + al1_ * (a * v[0] + b * v[1]),
                al0_ * v[1] + al1_ * (c * v[0] + d * v[1]))
    ex, iu = _ap(al0, al1, x0), _ap(be0, be1, u)
    return (ex[0] + iu[0], ex[1] + iu[1])


def _primer_cruce(f, objetivo: Decimal, t_fin: Decimal, n: int = 4000):
    """Primer ``t`` en ``(0, t_fin]`` con ``f(t) = objetivo`` (malla de ``n``
    puntos y bisección; se devuelve el extremo posterior), o ``None``. Si
    ``f(0)`` ya vale ``objetivo``, ese
    punto de partida no cuenta: se busca la vuelta a él."""
    prev_t, prev_v, desde = Decimal(0), f(Decimal(0)) - objetivo, 1
    if prev_v == 0:
        prev_t, desde = t_fin / n, 2
        prev_v = f(prev_t) - objetivo
    for i in range(desde, n + 1):
        tt = t_fin * i / n
        v = f(tt) - objetivo
        if v == 0:
            return tt
        if (v > 0) != (prev_v > 0):
            lo, hi, vlo = prev_t, tt, prev_v
            for _ in range(200):
                mid = (lo + hi) / 2
                vm = f(mid) - objetivo
                if (vm > 0) == (vlo > 0):
                    lo, vlo = mid, vm
                else:
                    hi = mid
                if hi - lo <= t_fin * Decimal("1e-40"):
                    break
            # el extremo de después del cruce: un tramo que empiece ahí ya
            # está del lado nuevo de la condición (a ≤ 1e−40·t_fin del cruce)
            return hi
        prev_t, prev_v = tt, v
    return None


def calc_integrador(r: str, c: str, vi: str, vsat: str, vo0: str = "0 V",
                    rp: str | None = None, t: str | None = None,
                    vos: str = "0 V", ib: str = "0 A", a0: str | None = None,
                    gbw: str | None = None, sr: str | None = None,
                    vi2: str | None = None, t_cambio: str | None = None,
                    t_rec: str = "0 s"):
    """Integrador inversor: ``Vo(t)``, ``τ``, tiempo de saturación y ``Rp`` máxima.

    Op-amp no ideal opcional: ``Vos`` (offset, fuente en la entrada no
    inversora), ``Ib`` (corriente que sale del nodo inversor hacia el
    op-amp), ``A0`` (ganancia en lazo abierto), ``gbw`` (op-amp de un polo:
    ``A(s) = A0/(1 + s·A0/ωt)``, o ``ωt/s`` sin A0) y ``sr`` (slew-rate en
    V/s: el op-amp es lineal o se desliza a ±SR). Entrada que cambia: ``vi2``
    a partir de ``t_cambio`` (pide ``t``); ``t_rec`` es el retardo propio del
    op-amp al salir del carril (dato de hoja). Slew con A0 o GBW, cambio de
    entrada o ``t_rec`` usan el modelo por tramos de ``integrador_hibrido``.
    Con los valores por defecto es el ideal.
    """
    calc = CALC["CI-CALC-integrador"]
    R = _positivo(r, "ohm", "R")
    C = _positivo(c, "F", "C")
    Vi = Fraction(_base(_mag(vi, "V", "Vi")))
    Vs = _positivo(vsat, "V", "Vsat")
    Vo0 = Fraction(_base(_mag(vo0, "V", "Vo0")))
    Rp = None if rp is None else _positivo(rp, "ohm", "Rp")
    T = None if t is None else Fraction(_base(_mag(t, "s", "t")))
    Vos = Fraction(_base(_mag(vos, "V", "Vos")))
    Ib = Fraction(_base(_mag(ib, "A", "Ib")))
    A0 = None if a0 is None else _positivo(a0, "1", "A0")
    GBW = None if gbw is None else _positivo(gbw, "Hz", "GBW")
    SR = None if sr is None else _positivo(sr, "V/s", "SR")
    Vi2 = None if vi2 is None else Fraction(_base(_mag(vi2, "V", "Vi2")))
    Tc = None if t_cambio is None else Fraction(_base(_mag(t_cambio, "s", "t_cambio")))
    Trec = Fraction(_base(_mag(t_rec, "s", "t_rec")))
    if (Vi2 is None) != (Tc is None):
        raise EntradaInvalida("el cambio de entrada pide vi2 y t_cambio juntos")
    if Tc is not None and (Tc <= 0 or t is None):
        raise EntradaInvalida("t_cambio positivo y t (instante a evaluar) dado")
    if Trec < 0:
        raise EntradaInvalida("t_rec no negativo")
    hibrido = (SR is not None and (A0 is not None or GBW is not None)) \
        or Vi2 is not None or Trec > 0
    if T is not None and T < 0:
        raise EntradaInvalida("t no negativo")
    if abs(Vo0) > Vs:
        raise EntradaInvalida("Vo(0) fuera del carril: el integrador arranca saturado")
    ideal = Vos == 0 and Ib == 0 and A0 is None and GBW is None and SR is None
    tr = Traza()
    with con_precision():
        r_d, c_d = _dec(R), _dec(C)
        rc = _dec(R * C)
        vi_d, vs_d, vo0_d = _dec(Vi), _dec(Vs), _dec(Vo0)
        vos_d, ib_d = _dec(Vos), _dec(Ib)
        inv_a = Decimal(0) if A0 is None else 1 / _dec(A0)
        rp_d = None if Rp is None else _dec(Rp)
        # KCL en el nodo inversor, con V− = Vos − Vo/A0 y Vc = Vo − V−:
        #   k·Vo' = a·k − b·k·Vo
        k = c_d * (1 + inv_a)
        num_a = -(vi_d - vos_d) / r_d + ib_d + (vos_d / rp_d if rp_d else 0)
        num_b = inv_a / r_d + ((1 + inv_a) / rp_d if rp_d else 0)
        a, b = num_a / k, num_b / k
        if b == 0:
            tau = rc
            v_inf = None
            ecuacion = ("Vo(t) = Vo(0) − Vi·t/(R·C)" if ideal else
                        "Vo(t) = Vo(0) + [−(Vi − Vos)/R + Ib]·t/C")
            tr.anade("modelo", "integrador sin pérdidas" + ("" if ideal else
                     " con offset y polarización"), despues=ecuacion,
                     motivo="con ganancia infinita V− = Vos y toda la corriente "
                     "(Vi − Vos)/R − Ib carga C")

            def vo_cerrada(tt: Decimal) -> Decimal:
                return vo0_d + a * tt
        else:
            tau = 1 / b
            v_inf = a / b
            ecuacion = "Vo(t) = V∞ + (Vo(0) − V∞)·e^{−t/τ}"
            if ideal:
                ecuacion += ",  V∞ = −Rp·Vi/R, τ = Rp·C"
            tr.anade("modelo", "integrador con pérdidas" + (
                     " por Rp" if rp_d else "") + (
                     " por ganancia finita" if A0 is not None else ""),
                     despues=f"{ecuacion};  V∞ = {v_inf} V, τ = {tau} s",
                     motivo="Rp en paralelo con C y/o 1/A0 dan un polo real: "
                     "la salida tiende a V∞ en vez de crecer sin límite")

            def vo_cerrada(tt: Decimal) -> Decimal:
                return v_inf + (vo0_d - v_inf) * _exp(-tt / tau)
        if not ideal:
            tr.anade("op-amp", "no ideal",
                     despues=f"Vos = {vos_d} V, Ib = {ib_d} A, "
                     f"A0 = {'∞' if A0 is None else _dec(A0)}",
                     motivo="la deriva por offset es Vos/(R·C) + Ib/C con Vi = 0")
        # carril: el del sentido en que se mueve la salida en t = 0
        pendiente0 = a - b * vo0_d
        carril = None if pendiente0 == 0 else (-vs_d if pendiente0 < 0 else vs_d)
        t_sat = None
        if carril is not None:
            if b == 0:
                t_sat = (carril - vo0_d) / a
            elif (carril < 0 and v_inf < carril) or (carril > 0 and v_inf > carril):
                # alcanza el carril solo si V∞ lo rebasa estrictamente
                t_sat = -tau * _ln((carril - v_inf) / (vo0_d - v_inf))
        if t_sat is not None:
            tr.anade("saturacion", "tiempo hasta el carril",
                     despues=f"t_sat = {t_sat} s",
                     motivo=f"Vo llega a {carril} V en el sentido de su pendiente inicial")
        else:
            tr.anade("saturacion", "no llega al carril",
                     motivo="la salida no alcanza ±Vsat con esta entrada")
        vc0 = vo0_d - (vos_d - vo0_d * inv_a)
        extra = {}
        if hibrido:
            return _integrador_por_tramos(
                calc, tr, r, c, vi, vsat, R, C, Vs, Vo0, Vi, Rp, T, Vos, Ib, A0,
                GBW, SR, Vi2, Tc, Trec, t_sat, tau)
        if GBW is not None:
            from academic_core.domain.engineering.math.trig import decimal_pi
            wt = 2 * decimal_pi() * _dec(GBW)
            g_c = (1 / r_d + (1 / rp_d if rp_d else 0)) / c_d
            m2 = ((-g_c, 1 / (r_d * c_d)), (wt, -wt * (1 + inv_a)))
            u2 = ((-vi_d / r_d + ib_d) / c_d, wt * vos_d)

            def vo_cerrada(tt: Decimal) -> Decimal:       # noqa: F811
                return _lineal_2x2(m2, u2, (vc0, vo0_d), tt)[1]
            det2 = m2[0][0] * m2[1][1] - m2[0][1] * m2[1][0]
            v_inf = None if det2 == 0 else \
                (m2[1][0] * u2[0] - m2[0][0] * u2[1]) / det2
            # primer cruce de ±Vsat: horizonte del modelo de un polo + 50/ωt
            t_sat_1 = t_sat
            horizonte = (2 * t_sat_1 if t_sat_1 else 5 * tau) + 50 / wt
            cruces = [(tc, cv) for cv in (-vs_d, vs_d)
                      for tc in [_primer_cruce(vo_cerrada, cv, horizonte)]
                      if tc is not None]
            t_sat, carril = min(cruces) if cruces else (None, carril)
            ecuacion = "x' = M·x + u, x = (Vc, Vo), op-amp de un polo (GBW)"
            tr.anade("modelo", "op-amp de un polo", despues=f"{ecuacion}; V∞ = {v_inf} V",
                     motivo="con GBW finito V− no está fijo: dos estados (Vc y Vo), "
                     "resueltos por Cayley–Hamilton")
            extra["retardo_gbw"] = (t_sat - t_sat_1) if (t_sat is not None and t_sat_1 is not None) else None
            if t_sat is not None:
                tr.anade("saturacion", "primer cruce del carril con GBW",
                         despues=f"t_sat = {t_sat} s", motivo="malla de 4000 puntos y bisección")
        if SR is not None:
            sr_d = _dec(SR)
            pend0 = a - b * vo0_d
            extra["slew_inicial"] = abs(pend0) > sr_d
            if abs(pend0) > sr_d:
                sgn = Decimal(1) if pend0 > 0 else Decimal(-1)
                s_v = sgn * sr_d
                g_n = (1 / r_d + (1 / rp_d if rp_d else 0)) / c_d
                p_n = s_v + (vi_d / r_d - ib_d + (vo0_d / rp_d if rp_d else 0)) / c_d
                q_n = s_v / (rp_d * c_d) if rp_d else Decimal(0)
                b_n = q_n / g_n
                a_n = (p_n - b_n) / g_n

                def v_menos_slew(tt: Decimal) -> Decimal:
                    return a_n + b_n * tt + (vos_d - a_n) * _exp(-g_n * tt)
                carril_s = sgn * vs_d
                t_carril = (carril_s - vo0_d) / s_v
                t1 = _primer_cruce(v_menos_slew, vos_d, t_carril) if b_n != 0 else None
                if t1 is None:          # se desliza hasta el carril (o para siempre)
                    t_sat, carril = t_carril, carril_s

                    def vo_cerrada(tt: Decimal) -> Decimal:   # noqa: F811
                        return vo0_d + s_v * tt
                    tr.anade("slew", "la salida se desliza a ±SR sin volver a la zona lineal",
                             despues=f"Vo = Vo(0) {'+' if sgn > 0 else '−'} SR·t; "
                             f"V− tiende a {a_n} V (≠ Vos)",
                             motivo="la corriente que pide C para seguir la entrada es mayor que C·SR")
                else:
                    vo1 = vo0_d + s_v * t1

                    def vo_cerrada(tt: Decimal) -> Decimal:   # noqa: F811
                        if tt <= t1:
                            return vo0_d + s_v * tt
                        return v_inf + (vo1 - v_inf) * _exp(-(tt - t1) / tau)
                    t_sat = None
                    if (carril_s < 0 and v_inf < carril_s) or (carril_s > 0 and v_inf > carril_s):
                        t_sat = t1 - tau * _ln((carril_s - v_inf) / (vo1 - v_inf))
                        carril = carril_s
                    tr.anade("slew", "tramo a ±SR y vuelta a la zona lineal",
                             despues=f"sale del slew en t1 = {t1} s con Vo = {vo1} V",
                             motivo="V− vuelve a Vos en t1 (cruce exacto, bisección)")
                    extra["t_fin_slew"] = t1
        # resistencia de deriva máxima para que V∞ no sature (op-amp ideal)
        rp_max = None if Vi == 0 or not ideal else r_d * vs_d / abs(vi_d)
        t_eval = _dec(T) if T is not None else (t_sat if t_sat is not None else 5 * tau)
        vo_t = vo_cerrada(t_eval)
        saturada = t_sat is not None and t_eval >= t_sat
        vo_real = carril if saturada else vo_t
        tr.anade("salida", f"Vo({t_eval} s)", despues=f"{vo_real} V",
                 motivo="valor de la forma cerrada, recortado al carril si ya saturó")

        # segundo camino: RK4 sobre la tensión del condensador Vc (estado
        # distinto de Vo), con V− = (Vos − Vc/A0)/(1 + 1/A0) y Vo = V− + Vc:
        #   C·Vc' = −(Vi − V−)/R + Ib − Vc/Rp
        # con GBW, RK4 sobre (Vc, Vo); en slew, RK4 sobre V− en el tramo
        # deslizante y sobre Vc después
        def v_menos(vc: Decimal) -> Decimal:
            return (vos_d - vc * inv_a) / (1 + inv_a)

        def dvc(vc: Decimal) -> Decimal:
            i = -(vi_d - v_menos(vc)) / r_d + ib_d
            if rp_d:
                i -= vc / rp_d
            return i / c_d

        def vo_rk4(tt: Decimal) -> Decimal:
            if tt == 0:
                return vo0_d
            if GBW is not None:
                def f2(x):
                    return (m2[0][0] * x[0] + m2[0][1] * x[1] + u2[0],
                            m2[1][0] * x[0] + m2[1][1] * x[1] + u2[1])
                # sistema rígido (ωt ≫ 1/RC): RK4 estable con ωt·h ≤ 1/2
                n2 = max(4 * _PASOS_RK4, int(2 * wt * tt) + 1)
                if n2 > _PASOS_RK4_MAX:
                    extra["_sin_verificar"] = True
                    return vo_cerrada(tt) + vs_d          # fuerza DIFIERE
                return _rk4_2(f2, (vc0, vo0_d), tt, n2)[1]
            if SR is not None and extra.get("slew_inicial"):
                t1_ = extra.get("t_fin_slew")
                t_sl = tt if t1_ is None else min(tt, t1_)

                # V− en el tramo deslizante (Vo lineal en t): RK4 no autónomo
                h_ = t_sl / _PASOS_RK4
                vn, t_ = vos_d, Decimal(0)

                def fn(tq, vq):
                    vo_q = vo0_d + s_v * tq
                    return s_v + (vi_d / r_d - ib_d + (vo_q / rp_d if rp_d else 0)) / c_d - g_n * vq
                for _ in range(_PASOS_RK4):
                    k1 = fn(t_, vn)
                    k2 = fn(t_ + h_ / 2, vn + h_ * k1 / 2)
                    k3 = fn(t_ + h_ / 2, vn + h_ * k2 / 2)
                    k4 = fn(t_ + h_, vn + h_ * k3)
                    vn += h_ * (k1 + 2 * k2 + 2 * k3 + k4) / 6
                    t_ += h_
                extra.setdefault("_vn_rk4", vn)
                if t1_ is None or tt <= t1_:
                    return vo0_d + s_v * tt
                vc1 = vo0_d + s_v * t1_ - vos_d
                vc_n = _rk4(dvc, vc1, tt - t1_, _PASOS_RK4)
                return v_menos(vc_n) + vc_n
            vc_n = _rk4(dvc, vc0, tt, _PASOS_RK4)
            return v_menos(vc_n) + vc_n

        t_comp = min(t_eval, t_sat) if t_sat is not None else t_eval
        ok = abs(vo_rk4(t_comp) - vo_cerrada(t_comp)) <= vs_d * Decimal("1e-9")
        if t_sat is not None and t_sat > 0:
            ok = ok and abs(vo_rk4(t_sat) - carril) <= vs_d * Decimal("1e-9")
        if SR is not None and extra.get("t_fin_slew") is not None:
            # al salir del slew, V− (por RK4) vuelve a Vos y la pendiente
            # lineal no supera SR
            extra.pop("_vn_rk4", None)
            vo_rk4(extra["t_fin_slew"])
            ok = ok and abs(extra.pop("_vn_rk4") - vos_d) <= vs_d * Decimal("1e-9")
            ok = ok and abs(a - b * (vo0_d + s_v * extra["t_fin_slew"])) <= sr_d * (1 + Decimal("1e-9"))
        extra.pop("_vn_rk4", None)
        sin_verificar = extra.pop("_sin_verificar", False)
        if sin_verificar:
            tr.anade("comprobacion", "segundo camino no evaluado",
                     motivo=f"RK4 estable pide más de {_PASOS_RK4_MAX} pasos "
                     f"(ωt·t demasiado grande): sin sello")
    valor = {"Vo": vo_real, "Vo_sin_recorte": vo_t, "t": t_eval, "tau": tau,
             "t_sat": t_sat, "Rp_max": rp_max, "V_inf": v_inf,
             "saturada": saturada,
             "deriva_offset": (vos_d / rc + ib_d / c_d) if not ideal else Decimal(0),
             **extra}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Vi={vi}, Vsat={vsat}", tr, ok,
                "RK4 coincide con la forma cerrada" if ok else
                "SIN VERIFICAR: RK4 demasiado largo para el sistema rígido"
                if sin_verificar else "DIFIERE", "V")


def _seno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_sin, make_context
    return decimal_sin(x, make_context())


def _coseno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_cos, make_context
    return decimal_cos(x, make_context())


def _integrador_por_tramos(calc, tr, r, c, vi, vsat, R, C, Vs, Vo0, Vi, Rp, T,
                           Vos, Ib, A0, GBW, SR, Vi2, Tc, Trec, t_sat_ref, tau_ref):
    """Integrador con el modelo por tramos (lineal / slew / carril)."""
    from academic_core.domain.engineering.circuits import integrador_hibrido as ih
    from academic_core.domain.engineering.math.trig import decimal_pi
    wt = None if GBW is None else 2 * decimal_pi() * _dec(GBW)
    p = ih.Parametros(r=_dec(R), c=_dec(C), vs=_dec(Vs), vos=_dec(Vos), ib=_dec(Ib),
                      rp=None if Rp is None else _dec(Rp),
                      a0=None if A0 is None else _dec(A0), wt=wt,
                      sr=None if SR is None else _dec(SR), t_rec=_dec(Trec))
    if T is not None:
        t_fin = _dec(T)
    else:
        t_fin = max(2 * t_sat_ref if t_sat_ref else Decimal(0), 5 * tau_ref) + \
            (50 / wt if wt else 0)
    sim = ih.simula(p, _dec(Vo0), _dec(Vi), t_fin,
                    None if Vi2 is None else _dec(Vi2), None if Tc is None else _dec(Tc))
    t_eval = t_fin if T is not None else (sim.t_sat if sim.t_sat is not None else 5 * tau_ref)
    vc_t, vo_t, modo_t = sim.estado(t_eval)
    tr.anade("modelo", "op-amp por tramos: lineal, slew o carril",
             despues=" → ".join(f"{x.modo} [{x.t0}, {x.t1}] s" for x in sim.tramos[:12])
             + (" …" if len(sim.tramos) > 12 else ""),
             motivo="cada tramo en forma cerrada; los cambios de modo, por su condición "
             "física (pendiente frente a SR, V− frente a V+, salida frente al carril)")
    if sim.t_libera:
        tr.anade("recuperacion", "salida del carril",
                 despues=f"deja de empujar en {sim.t_evento_salida[0]} s; sale en "
                 f"{sim.t_libera[0]} s (t_rec = {p.t_rec} s)",
                 motivo="sin GBW el op-amp vuelve a la zona lineal cuando V− cruza el "
                 "valor que da Vo dentro del carril; t_rec es el retardo del dispositivo")
    ok = sim.comprueba()
    valor = {"Vo": vo_t, "Vo_sin_recorte": vo_t, "t": t_eval, "tau": tau_ref,
             "t_sat": sim.t_sat, "Rp_max": None, "V_inf": None,
             "saturada": modo_t.startswith("carril"), "modo": modo_t,
             "tramos": tuple((x.modo, x.t0, x.t1) for x in sim.tramos),
             "t_deja_carril": sim.t_evento_salida[0] if sim.t_evento_salida else None,
             "t_sale_carril": sim.t_libera[0] if sim.t_libera else None,
             "recuperacion": (sim.t_libera[0] - _dec(Tc))
             if (sim.t_libera and Tc is not None) else None,
             "deriva_offset": _dec(Vos) / _dec(R * C) + _dec(Ib) / _dec(C)}
    return _res(calc, "modelo por tramos (lineal / slew / carril)", valor,
                f"R={r}, C={c}, Vi={vi}, Vsat={vsat}", tr, ok,
                "RK4 de cada tramo coincide con su forma cerrada" if ok else "DIFIERE", "V")


def _h_derivador(s, r_d, c_d, rs_d, wt):
    """``H(s) = −sRC / (1 + s(Rs·C + 1/ωt) + s²(R + Rs)·C/ωt)``; ``wt`` None = ideal."""
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
    uno = DecimalComplex(Decimal(1), Decimal(0))
    den = uno + s * (rs_d * c_d + (1 / wt if wt else 0))
    if wt:
        den = den + s * s * ((r_d + rs_d) * c_d / wt)
    return -(s * (r_d * c_d)) / den


def _h_nodal(s, r_d, c_d, rs_d, wt):
    """Segundo camino: V− y Vo por eliminación de las ecuaciones nodales
    (entrada 1 V) con el op-amp ``Vo = −A(s)·V−``, ``A = ωt/s``."""
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
    uno = DecimalComplex(Decimal(1), Decimal(0))
    y1 = uno / (uno * rs_d + uno / (s * c_d))       # admitancia de Rs + C
    y2 = uno / r_d
    if wt is None:                                   # A infinita: V− = 0
        return -y1 / y2
    a_s = uno * wt / s
    # KCL en V−: y1·(1 − V−) + y2·(Vo − V−) = 0 con Vo = −A·V−
    v_menos = y1 / (y1 + y2 + y2 * a_s)
    return -a_s * v_menos


def _transitorio_rampa(r_d, c_d, rs_d, wt, t_rampa, tr):
    """Respuesta a la rampa: ``Vo(t) = −R·C·k·s(t)`` con ``s`` la respuesta al
    escalón de ``1/(1 + s(Rs·C + 1/ωt) + s²(R + Rs)·C/ωt)`` (sin GBW, primer
    orden con τ = Rs·C). Devuelve los datos y la comprobación por RK4."""
    from academic_core.domain.engineering.math.trig import decimal_pi
    out = {}
    if wt is None:                           # primer orden
        tau = rs_d * c_d
        out.update(sobreoscilacion=Decimal(0), t_pico=None,
                   t_establecimiento=tau * _ln(Decimal(50)),
                   pendiente_max_norm=1 / tau)

        def s_t(tt):
            return 1 - _exp(-tt / tau)

        def f2(x):
            return ((1 - x[0]) / tau, Decimal(0))
        t_chk = out["t_establecimiento"]
    else:
        w0 = (wt / ((r_d + rs_d) * c_d)).sqrt()
        zeta = (rs_d * c_d + 1 / wt) * w0 / 2
        m2 = ((Decimal(0), Decimal(1)), (-w0 * w0, -2 * zeta * w0))
        u2 = (Decimal(0), w0 * w0)

        def s_t(tt):
            return _lineal_2x2(m2, u2, (Decimal(0), Decimal(0)), tt)[0]

        def f2(x):
            return (x[1], -w0 * w0 * x[0] - 2 * zeta * w0 * x[1] + w0 * w0)
        if zeta < 1:
            raiz = (1 - zeta * zeta).sqrt()
            wd = w0 * raiz
            mp_ = _exp(-decimal_pi() * zeta / raiz)
            out.update(sobreoscilacion=mp_, t_pico=decimal_pi() / wd,
                       f_oscilacion=wd / (2 * decimal_pi()))
            # pendiente máxima de s: primer máximo de s', en atan(raíz/ζ)/ωd
            t_sm = _atan(raiz / zeta) / wd
            out["pendiente_max_norm"] = w0 / raiz * _exp(-zeta * w0 * t_sm) * _sin(wd * t_sm)
            # 2 %: último cruce de |s − 1| = 0,02 antes de que la envolvente baje
            t_env = _ln(1 / (Decimal("0.02") * raiz)) / (zeta * w0)
            n = 20000
            ultimo = None
            for i in range(n, -1, -1):
                if abs(s_t(t_env * i / n) - 1) > Decimal("0.02"):
                    ultimo = i
                    break
            lo, hi = t_env * ultimo / n, t_env * (ultimo + 1) / n
            for _ in range(200):
                mid = (lo + hi) / 2
                if abs(s_t(mid) - 1) > Decimal("0.02"):
                    lo = mid
                else:
                    hi = mid
                if hi - lo <= t_env * Decimal("1e-40"):
                    break
            out["t_establecimiento"] = (lo + hi) / 2
        else:
            out.update(sobreoscilacion=Decimal(0), t_pico=None)
            horizonte = (50 * zeta + 10) / w0
            out["t_establecimiento"] = _primer_cruce(s_t, Decimal("0.98"), horizonte)
            # sobreamortiguado: s'(0) = 0 y un único máximo; se busca en malla
            n = 4000
            dt = horizonte / n
            out["pendiente_max_norm"] = max((s_t(dt * (i + 1)) - s_t(dt * i)) / dt for i in range(n))
        t_chk = out["t_pico"] or out["t_establecimiento"]
    out["regimen_alcanzado"] = out["t_establecimiento"] < t_rampa
    tr.anade("transitorio", "respuesta a la rampa",
             despues=f"sobreoscilación = {out['sobreoscilacion']}, t_pico = {out['t_pico']} s, "
             f"t_2% = {out['t_establecimiento']} s",
             motivo="Vo(t) = −R·C·k·s(t): s es la respuesta al escalón del par de polos")
    if not out["regimen_alcanzado"]:
        tr.anade("transitorio", "la rampa acaba antes de establecerse",
                 motivo="el valor −R·C·k no se alcanza dentro del 2 % durante la rampa")
    s_num = _rk4_2(f2, (Decimal(0), Decimal(0)), t_chk, 8 * _PASOS_RK4)[0]
    ok = abs(s_num - s_t(t_chk)) <= Decimal("1e-9")
    if out["t_pico"] is not None:
        ok = ok and abs(s_t(out["t_pico"]) - 1 - out["sobreoscilacion"]) <= Decimal("1e-30")
    return out, ok


def _atan(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_atan, make_context
    return decimal_atan(x, make_context())


def calc_derivador(r: str, c: str, forma: str, va: str, vsat: str,
                   f: str | None = None, t_rampa: str | None = None,
                   gbw: str | None = None, rs: str | None = None,
                   sr: str | None = None):
    """Derivador inversor: pico de ``Vo`` para una senoide, o ``Vo`` constante para una rampa.

    ``gbw``: op-amp de un polo (``A = ωt/s``); ``rs``: resistencia en serie
    con C. Con cualquiera de los dos la senoide se resuelve en régimen
    permanente con ``H(jω)``, y con GBW se dan ``f0`` y ``Q`` del par de polos;
    la rampa da además el transitorio (sobreoscilación, pico, establecimiento
    al 2 %). ``sr`` (V/s): dice si la salida pide más pendiente que el
    slew-rate; la forma de onda recortada por slew no se calcula.
    """
    from academic_core.domain.engineering.math.trig import decimal_pi
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
    calc = CALC["CI-CALC-derivador"]
    R = _positivo(r, "ohm", "R")
    C = _positivo(c, "F", "C")
    Va = _positivo(va, "V", "Va")
    Vs = _positivo(vsat, "V", "Vsat")
    GBW = None if gbw is None else _positivo(gbw, "Hz", "GBW")
    Rs = None if rs is None else _positivo(rs, "ohm", "Rs")
    SR = None if sr is None else _positivo(sr, "V/s", "SR")
    forma_n = forma.strip().lower()
    tr = Traza()
    with con_precision():
        rc, va_d, vs_d = _dec(R * C), _dec(Va), _dec(Vs)
        r_d, c_d = _dec(R), _dec(C)
        rs_d = Decimal(0) if Rs is None else _dec(Rs)
        wt = None if GBW is None else 2 * decimal_pi() * _dec(GBW)
        polos = {}
        if wt is not None:
            w0 = (wt / ((r_d + rs_d) * c_d)).sqrt()
            q = 1 / (w0 * (rs_d * c_d + 1 / wt))
            polos = {"f0": w0 / (2 * decimal_pi()), "Q": q}
            tr.anade("polos", "par de polos por el GBW",
                     despues=f"f0 = {polos['f0']} Hz, Q = {q}",
                     motivo="ω0² = ωt/((R + Rs)·C), 1/(ω0·Q) = Rs·C + 1/ωt: "
                     "sin Rs, Q = √(ωt·R·C) y el derivador resuena")
        no_ideal = wt is not None or Rs is not None
        if forma_n in ("seno", "senoide") and no_ideal:
            if f is None:
                raise EntradaInvalida("senoide: falta la frecuencia f")
            F = _positivo(f, "Hz", "f")
            w = 2 * decimal_pi() * _dec(F)
            jw = DecimalComplex(Decimal(0), w)
            h = _h_derivador(jw, r_d, c_d, rs_d, wt)
            ganancia = h.modulus()
            pico = ganancia * va_d
            fase = h.phase() * 180 / decimal_pi()
            ecuacion = "H(s) = −sRC / (1 + s(Rs·C + 1/ωt) + s²(R + Rs)·C/ωt)"
            tr.anade("modelo", "derivador con " + " y ".join(
                     x for x, y in (("GBW finito", wt), ("Rs", Rs)) if y is not None),
                     despues=f"{ecuacion};  |H(jω)| = {ganancia}, fase = {fase}°",
                     motivo="régimen permanente senoidal del circuito con el op-amp de un polo")
            h2 = _h_nodal(jw, r_d, c_d, rs_d, wt)
            ok = (h - h2).modulus() <= ganancia * Decimal("1e-30")
        elif forma_n in ("seno", "senoide"):
            if f is None:
                raise EntradaInvalida("senoide: falta la frecuencia f")
            F = _positivo(f, "Hz", "f")
            w = 2 * decimal_pi() * _dec(F)
            pico = rc * w * va_d
            fase = Decimal(-90)
            ecuacion = "Vo(t) = −R·C·Va·ω·cos(ωt);  |H| = ω·R·C, fase −90°"
            tr.anade("modelo", "derivador ideal con senoide", despues=ecuacion,
                     motivo="la corriente del condensador es C·dVi/dt y circula por R")
            periodo = 1 / _dec(F)
            h = periodo / Decimal(100000)
            ok = True
            for k in range(1, 8):               # 7 instantes repartidos en el periodo
                t0 = periodo * k / 8
                d_num = (va_d * _seno(w * (t0 + h)) - va_d * _seno(w * (t0 - h))) / (2 * h)
                vo_num = -rc * d_num
                vo_cer = -rc * w * va_d * _coseno(w * t0)
                ok = ok and abs(vo_num - vo_cer) <= pico * Decimal("1e-8")
            ganancia = rc * w
        elif forma_n == "rampa":
            if t_rampa is None:
                raise EntradaInvalida("rampa: falta t_rampa")
            Tr = _positivo(t_rampa, "s", "t_rampa")
            pendiente = va_d / _dec(Tr)
            pico = rc * pendiente
            fase = None
            ganancia = rc
            ecuacion = "Vo = −R·C·(Va/t_rampa), constante mientras dura la rampa"
            if no_ideal:
                ecuacion += " (régimen permanente; GBW y Rs solo cambian el transitorio)"
            tr.anade("modelo", "derivador ideal con rampa", despues=ecuacion,
                     motivo="la derivada de una recta es su pendiente")
            h = _dec(Tr) / 1000
            ok = True
            for k in (1, 250, 500, 750, 999):
                t0 = _dec(Tr) * k / 1000
                d_num = (pendiente * (t0 + h / 2) - pendiente * (t0 - h / 2)) / h
                ok = ok and abs(-rc * d_num + pico) <= pico * Decimal("1e-20")
            if no_ideal:
                trans, ok_t = _transitorio_rampa(r_d, c_d, rs_d, wt, _dec(Tr), tr)
                polos.update(trans)
                ok = ok and ok_t
        else:
            raise EntradaInvalida("forma: seno o rampa")
        pico_max = pico * (1 + polos.get("sobreoscilacion", 0))
        saturada = pico_max > vs_d
        salida = vs_d if saturada else pico
        if SR is not None:
            sr_d = _dec(SR)
            if forma_n in ("seno", "senoide"):
                pend = pico * w                     # máx. |dVo/dt| de la senoide
                polos["f_max_slew"] = None if no_ideal else \
                    (sr_d / (rc * va_d)).sqrt() / (2 * decimal_pi())
            elif no_ideal:
                pend = pico * polos["pendiente_max_norm"]
            else:
                pend = None                         # salto ideal: pendiente infinita
            polos["pendiente_max_salida"] = pend
            polos["slew_limitado"] = pend is None or pend > sr_d
            if forma_n == "rampa" and not no_ideal:
                polos["t_slew"] = pico / sr_d
            tr.anade("slew", "pendiente de la salida frente a SR",
                     despues=f"{'limitada' if polos['slew_limitado'] else 'no limitada'} por slew-rate "
                     f"(máx. |dVo/dt| = {'∞ (salto ideal)' if pend is None else pend} V/s, SR = {sr_d} V/s)",
                     motivo="si la salida pide más pendiente que SR la forma de onda se deforma")
            if forma_n in ("seno", "senoide") and wt is not None:
                from academic_core.domain.engineering.circuits import derivador_hibrido as dh
                sim = dh.Derivador(r_d, c_d, rs_d, wt, sr_d, vs_d, va_d, w)
                try:
                    t_ini, periodo, ultimo = sim.regimen()
                except dh.SinRegimen as exc:
                    ok = False
                    tr.anade("slew", "onda en régimen permanente no calculada",
                             motivo=f"falla cerrado: {exc}")
                else:
                    polos.update(sim.medidas(t_ini, periodo, ultimo))
                    polos["tramos_periodo"] = tuple(
                        (x.modo, x.t0 - t_ini, x.t1 - t_ini) for x in ultimo)
                    ok = ok and sim.comprueba(ultimo)
                    tr.anade("slew", "onda deformada en régimen permanente",
                             despues=f"pico = {polos['Vo_pico_slew']} V, fundamental = "
                             f"{polos['fundamental']} V, THD = {polos['thd']}, "
                             f"en slew el {polos['fraccion_slew']} del periodo",
                             motivo="op-amp de un polo limitado a ±SR, simulado por tramos "
                             "en forma cerrada hasta que el periodo se repite")
            elif forma_n in ("seno", "senoide"):
                tr.anade("slew", "onda deformada no calculada",
                         motivo="con ganancia infinita el derivador con slew no está bien "
                         "planteado (no puede volver a la zona lineal); pide GBW")
        tr.anade("saturacion", "pico frente al carril",
                 despues=f"{'satura' if saturada else 'no satura'}: |Vo|max = {pico} V, Vsat = {vs_d} V",
                 motivo="el derivador amplifica en proporción a la frecuencia o a la pendiente")
    valor = {"Vo_pico": pico, "Vo_pico_real": salida, "ganancia": ganancia,
             "fase": fase, "saturada": saturada, "Vo_max_transitorio": pico_max,
             **polos}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Va={va}, Vsat={vsat}", tr, ok,
                "diferencias finitas sobre la entrada coinciden con la forma cerrada"
                if ok else "DIFIERE", "V")


__all__ = ["calc_integrador", "calc_derivador"]
