# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador inversores con op-amp ideal o no ideal.

Integrador: ``C·dVo/dt = −Vi/R − Vo/Rp`` con op-amp ideal (``Rp`` es la
resistencia de deriva en paralelo con C; sin ella, ``Vo(t) = Vo(0) −
Vi·t/(R·C)``). Op-amp no ideal opcional: offset ``Vos`` (fuente en la
entrada no inversora), corriente de polarización ``Ib`` (sale del nodo
inversor) y ganancia en lazo abierto ``A0`` constante. Con ``V− = Vos −
Vo/A0`` la ecuación sigue siendo lineal de primer orden:
``C(1 + 1/A0)·Vo' = −(Vi − Vos)/R + Ib + Vos/Rp − Vo·[1/(A0·R) + (1 + 1/A0)/Rp]``.

Derivador: ``Vo = −R·C·dVi/dt`` con op-amp ideal. Opcionales: op-amp de un
polo ``A(s) = ωt/s`` (``ωt = 2π·GBW``) y ``Rs`` en serie con C, que dan
``H(s) = −sRC / (1 + s(Rs·C + 1/ωt) + s²(R + Rs)·C/ωt)``: con GBW aparece un
par de polos en ``ω0 = √(ωt/((R + Rs)·C))`` y Rs baja su Q.

Convenciones declaradas: entrada que se aplica en ``t = 0``, ``Vo`` medido
respecto a masa, condición inicial dada como ``Vo(0)``; el op-amp satura de
forma simétrica en ``±Vsat`` sin retardo. Cuando la salida alcanza el carril
se queda en él mientras la entrada siga igual: la recuperación del carril
depende del dispositivo (dato de hoja) y no se modela. Sin slew-rate; en el
integrador no se modela el GBW. El derivador sin Rs ni GBW es el modelo del
temario (inestable en un circuito real).

Segundo camino, distinto de la forma cerrada: RK4 en ``Decimal`` sobre la
tensión del condensador (integrador), diferencias finitas centradas sobre la
entrada (derivador ideal) y eliminación de las ecuaciones nodales complejas
(derivador con GBW o Rs).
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
     ("Rp", "ohm"), ("t", "s"), ("Vos", "V"), ("Ib", "A"), ("A0", "1")),
    ("Vo", "t_sat", "tau", "Rp_max"),
    "entrada DC desde t = 0; Vo(0) dado; carril simétrico ±Vsat",
    "op-amp de ganancia A0 constante (sin GBW ni slew-rate), offset Vos y "
    "corriente de polarización Ib en la entrada inversora; sin recuperación del carril",
    "RK4 en Decimal sobre la tensión del condensador", "CA"))

registra(Calculadora(
    "CI-CALC-derivador", "analogico", "Derivador inversor con op-amp",
    (("R", "ohm"), ("C", "F"), ("Va", "V"), ("f", "Hz"), ("Vsat", "V"),
     ("GBW", "Hz"), ("Rs", "ohm")),
    ("Vo_pico", "ganancia", "fase"),
    "senoide de amplitud Va o rampa Va en t_rampa; carril simétrico ±Vsat",
    "op-amp ideal o de un polo (A = ωt/s, ωt = 2π·GBW); Rs opcional en serie "
    "con C; régimen permanente senoidal",
    "diferencias finitas sobre la entrada; con GBW o Rs, ecuaciones nodales "
    "complejas resueltas por eliminación", "CA"))

_PASOS_RK4 = 2000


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


def calc_integrador(r: str, c: str, vi: str, vsat: str, vo0: str = "0 V",
                    rp: str | None = None, t: str | None = None,
                    vos: str = "0 V", ib: str = "0 A", a0: str | None = None):
    """Integrador inversor: ``Vo(t)``, ``τ``, tiempo de saturación y ``Rp`` máxima.

    Op-amp no ideal opcional: ``Vos`` (offset, fuente en la entrada no
    inversora), ``Ib`` (corriente que sale del nodo inversor hacia el
    op-amp) y ``A0`` (ganancia en lazo abierto constante). Con los valores
    por defecto es el integrador ideal.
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
    if T is not None and T < 0:
        raise EntradaInvalida("t no negativo")
    if abs(Vo0) > Vs:
        raise EntradaInvalida("Vo(0) fuera del carril: el integrador arranca saturado")
    ideal = Vos == 0 and Ib == 0 and A0 is None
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
        def v_menos(vc: Decimal) -> Decimal:
            return (vos_d - vc * inv_a) / (1 + inv_a)

        def dvc(vc: Decimal) -> Decimal:
            i = -(vi_d - v_menos(vc)) / r_d + ib_d
            if rp_d:
                i -= vc / rp_d
            return i / c_d

        vc0 = vo0_d - (vos_d - vo0_d * inv_a)
        t_comp = min(t_eval, t_sat) if t_sat is not None else t_eval
        if t_comp == 0:
            ok = vo_cerrada(Decimal(0)) == vo0_d
        else:
            vc_n = _rk4(dvc, vc0, t_comp, _PASOS_RK4)
            vo_num = v_menos(vc_n) + vc_n
            ok = abs(vo_num - vo_cerrada(t_comp)) <= vs_d * Decimal("1e-9")
        if t_sat is not None and t_sat > 0:
            vc_s = _rk4(dvc, vc0, t_sat, _PASOS_RK4)
            ok = ok and abs(v_menos(vc_s) + vc_s - carril) <= vs_d * Decimal("1e-9")
    valor = {"Vo": vo_real, "Vo_sin_recorte": vo_t, "t": t_eval, "tau": tau,
             "t_sat": t_sat, "Rp_max": rp_max, "V_inf": v_inf,
             "saturada": saturada,
             "deriva_offset": (vos_d / rc + ib_d / c_d) if not ideal else Decimal(0)}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Vi={vi}, Vsat={vsat}", tr, ok,
                "RK4 sobre la tensión del condensador coincide con la forma cerrada"
                if ok else "DIFIERE", "V")


def _seno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_sin, make_context
    return decimal_sin(x, make_context())


def _coseno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_cos, make_context
    return decimal_cos(x, make_context())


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


def calc_derivador(r: str, c: str, forma: str, va: str, vsat: str,
                   f: str | None = None, t_rampa: str | None = None,
                   gbw: str | None = None, rs: str | None = None):
    """Derivador inversor: pico de ``Vo`` para una senoide, o ``Vo`` constante para una rampa.

    ``gbw``: op-amp de un polo (``A = ωt/s``); ``rs``: resistencia en serie
    con C. Con cualquiera de los dos la senoide se resuelve en régimen
    permanente con ``H(jω)``, y con GBW se dan ``f0`` y ``Q`` del par de polos.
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
        else:
            raise EntradaInvalida("forma: seno o rampa")
        saturada = pico > vs_d
        salida = vs_d if saturada else pico
        tr.anade("saturacion", "pico frente al carril",
                 despues=f"{'satura' if saturada else 'no satura'}: |Vo|max = {pico} V, Vsat = {vs_d} V",
                 motivo="el derivador amplifica en proporción a la frecuencia o a la pendiente")
    valor = {"Vo_pico": pico, "Vo_pico_real": salida, "ganancia": ganancia,
             "fase": fase, "saturada": saturada, **polos}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Va={va}, Vsat={vsat}", tr, ok,
                "diferencias finitas sobre la entrada coinciden con la forma cerrada"
                if ok else "DIFIERE", "V")


__all__ = ["calc_integrador", "calc_derivador"]
