# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador inversores con op-amp ideal.

Integrador: ``C·dVo/dt = −Vi/R − Vo/Rp`` (``Rp`` es la resistencia de deriva en
paralelo con C; sin ella, ``Vo(t) = Vo(0) − Vi·t/(R·C)``). Derivador:
``Vo = −R·C·dVi/dt``.

Convenciones declaradas: entrada que se aplica en ``t = 0``, ``Vo`` medido
respecto a masa, condición inicial dada como ``Vo(0)``; el op-amp es ideal y
satura de forma simétrica en ``±Vsat`` sin retardo. Cuando la salida alcanza
el carril se queda en él mientras la entrada siga igual (no se modela la
recuperación). El derivador ideal, sin la resistencia en serie con C, es
inestable en un circuito real; aquí es el modelo del temario.

Segundo camino, distinto de la forma cerrada: RK4 en ``Decimal`` sobre la
ecuación diferencial (integrador) y diferencias finitas centradas sobre la
entrada (derivador).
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
     ("Rp", "ohm"), ("t", "s")),
    ("Vo", "t_sat", "tau", "Rp_max"),
    "entrada DC desde t = 0; Vo(0) dado; carril simétrico ±Vsat",
    "op-amp ideal (sin offset, bias, GBW ni slew-rate); sin recuperación del carril",
    "RK4 de la ecuación diferencial en Decimal", "CA"))

registra(Calculadora(
    "CI-CALC-derivador", "analogico", "Derivador inversor con op-amp",
    (("R", "ohm"), ("C", "F"), ("Va", "V"), ("f", "Hz"), ("Vsat", "V")),
    ("Vo_pico", "ganancia", "fase"),
    "senoide de amplitud Va o rampa Va en t_rampa; carril simétrico ±Vsat",
    "derivador ideal: sin Rs en serie con C, inestable en la práctica",
    "diferencias finitas centradas sobre la entrada", "CA"))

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
                    rp: str | None = None, t: str | None = None):
    """Integrador inversor: ``Vo(t)``, ``τ``, tiempo de saturación y ``Rp`` máxima."""
    calc = CALC["CI-CALC-integrador"]
    R = _positivo(r, "ohm", "R")
    C = _positivo(c, "F", "C")
    Vi = Fraction(_base(_mag(vi, "V", "Vi")))
    Vs = _positivo(vsat, "V", "Vsat")
    Vo0 = Fraction(_base(_mag(vo0, "V", "Vo0")))
    Rp = None if rp is None else _positivo(rp, "ohm", "Rp")
    T = None if t is None else Fraction(_base(_mag(t, "s", "t")))
    if T is not None and T < 0:
        raise EntradaInvalida("t no negativo")
    if abs(Vo0) > Vs:
        raise EntradaInvalida("Vo(0) fuera del carril: el integrador arranca saturado")
    tr = Traza()
    with con_precision():
        rc = _dec(R * C)
        vi_d, vs_d, vo0_d, r_d = _dec(Vi), _dec(Vs), _dec(Vo0), _dec(R)
        carril = None if Vi == 0 else (-vs_d if Vi > 0 else vs_d)
        if Rp is None:
            tau = rc
            ecuacion = "Vo(t) = Vo(0) − Vi·t/(R·C)"
            tr.anade("modelo", "integrador ideal sin Rp", despues=ecuacion,
                     motivo="con op-amp ideal V− = 0 y toda la corriente Vi/R carga C")

            def vo_ideal(tt: Decimal) -> Decimal:
                return vo0_d - vi_d * tt / rc
            t_sat = None if carril is None else (vo0_d - carril) * rc / vi_d
            v_inf = None
            derivada = lambda y: -vi_d / rc          # noqa: E731
        else:
            rp_d = _dec(Rp)
            tau = rp_d * _dec(C)
            v_inf = -(rp_d / r_d) * vi_d
            ecuacion = "Vo(t) = V∞ + (Vo(0) − V∞)·e^{−t/(Rp·C)},  V∞ = −Rp·Vi/R"
            tr.anade("modelo", "integrador con resistencia de deriva Rp", despues=ecuacion,
                     motivo="Rp en paralelo con C da un polo en 1/(Rp·C) y limita la salida a V∞")

            def vo_ideal(tt: Decimal) -> Decimal:
                return v_inf + (vo0_d - v_inf) * _exp(-tt / tau)
            t_sat = None
            if carril is not None:
                # alcanza el carril solo si V∞ lo rebasa estrictamente
                if (Vi > 0 and v_inf < carril) or (Vi < 0 and v_inf > carril):
                    razon = (carril - v_inf) / (vo0_d - v_inf)
                    t_sat = -tau * _ln(razon)
            derivada = lambda y: -vi_d / (r_d * _dec(C)) - y / tau   # noqa: E731
        if t_sat is not None:
            tr.anade("saturacion", "tiempo hasta el carril",
                     despues=f"t_sat = {t_sat} s",
                     motivo=f"Vo llega a {carril} V, el carril opuesto al signo de Vi")
        else:
            tr.anade("saturacion", "no llega al carril",
                     motivo="la salida no alcanza ±Vsat con esta entrada")
        # resistencia de deriva máxima para que V∞ no sature
        rp_max = None if Vi == 0 else r_d * vs_d / abs(vi_d)
        t_eval = _dec(T) if T is not None else (t_sat if t_sat is not None else 5 * tau)
        vo_t = vo_ideal(t_eval)
        saturada = t_sat is not None and t_eval >= t_sat
        vo_real = carril if saturada else vo_t
        tr.anade("salida", f"Vo({t_eval} s)", despues=f"{vo_real} V",
                 motivo="valor de la forma cerrada, recortado al carril si ya saturó")
        # segundo camino: RK4 sobre la ecuación diferencial hasta t_eval (o
        # hasta t_sat si es anterior, que es donde la forma cerrada vale)
        t_comp = min(t_eval, t_sat) if t_sat is not None else t_eval
        if t_comp == 0:
            ok = vo_ideal(Decimal(0)) == vo0_d
            vo_num = vo0_d
        else:
            vo_num = _rk4(derivada, vo0_d, t_comp, _PASOS_RK4)
            ok = abs(vo_num - vo_ideal(t_comp)) <= vs_d * Decimal("1e-9")
        if t_sat is not None and t_sat > 0:
            en_carril = _rk4(derivada, vo0_d, t_sat, _PASOS_RK4)
            ok = ok and abs(en_carril - carril) <= vs_d * Decimal("1e-9")
    valor = {"Vo": vo_real, "Vo_sin_recorte": vo_t, "t": t_eval, "tau": tau,
             "t_sat": t_sat, "Rp_max": rp_max, "V_inf": v_inf,
             "saturada": saturada}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Vi={vi}, Vsat={vsat}", tr, ok,
                "RK4 de la ecuación diferencial coincide con la forma cerrada"
                if ok else "DIFIERE", "V")


def _seno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_sin, make_context
    return decimal_sin(x, make_context())


def _coseno(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import decimal_cos, make_context
    return decimal_cos(x, make_context())


def calc_derivador(r: str, c: str, forma: str, va: str, vsat: str,
                   f: str | None = None, t_rampa: str | None = None):
    """Derivador inversor: pico de ``Vo`` para una senoide, o ``Vo`` constante para una rampa."""
    from academic_core.domain.engineering.math.trig import decimal_pi
    calc = CALC["CI-CALC-derivador"]
    R = _positivo(r, "ohm", "R")
    C = _positivo(c, "F", "C")
    Va = _positivo(va, "V", "Va")
    Vs = _positivo(vsat, "V", "Vsat")
    forma_n = forma.strip().lower()
    tr = Traza()
    with con_precision():
        rc, va_d, vs_d = _dec(R * C), _dec(Va), _dec(Vs)
        if forma_n in ("seno", "senoide"):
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
             "fase": fase, "saturada": saturada}
    return _res(calc, ecuacion, valor, f"R={r}, C={c}, Va={va}, Vsat={vsat}", tr, ok,
                "diferencias finitas sobre la entrada coinciden con la forma cerrada"
                if ok else "DIFIERE", "V")


__all__ = ["calc_integrador", "calc_derivador"]
