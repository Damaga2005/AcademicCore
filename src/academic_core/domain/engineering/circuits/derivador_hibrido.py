# SPDX-License-Identifier: MIT
"""CI-AN-17: derivador con op-amp de un polo y slew-rate: la onda deformada.

Circuito: ``Vin = Va·sin(ωt)`` → Rs (opcional) → C → nodo V− → R → salida;
op-amp de un polo ``Vo' = −ωt·V−`` (``ωt = 2π·GBW``) limitado a ``±SR`` y
al carril ``±Vsat``. Estados: tensión del condensador ``Vc`` y ``Vo``:

    V− = (R·(Vin − Vc) + Rs·Vo)/(R + Rs),   Vc' = (Vin − Vc − Vo)/((R + Rs)·C)

Modos y transiciones como en ``integrador_hibrido``: lineal ↔ slew cuando la
pendiente pedida ``−ωt·V−`` cruza ``±SR``; carril cuando ``Vo = ±Vsat``,
y fuera de él cuando la pendiente pedida cambia de signo. Con ganancia
infinita (sin GBW) el problema no está bien planteado: para salir del slew
harían falta a la vez ``V− = 0`` y ``Vo = −R·C·Vin'``, y en general no
ocurre; por eso la onda deformada pide GBW.

Formas cerradas: en lineal, ``x' = M·x + e·Vin`` con solución particular
``U·sin + W·cos`` (``(M² + ω²)·W = −ω·e``, ``U = M·W/ω``) más ``e^{Mτ}`` por
Cayley–Hamilton; en slew o carril, ``Vc`` de primer orden con forzamiento
senoidal y lineal. Régimen permanente: punto fijo de la aplicación de un
periodo (tres periodos de transitorio y luego extrapolación de Aitken
repetida), aceptado solo si un periodo simulado desde él vuelve a él con
tolerancia ``1e−12·Vsat``; si no se logra en ``_MAX_PERIODOS`` periodos
simulados, falla cerrado. Segundo camino: RK4 de cada tramo de ese periodo.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_MALLA = 1000
_MAX_PERIODOS = 24
_MAX_TRAMOS = 2000
_MUESTRAS = 512
_ARMONICOS = 9


@dataclass(frozen=True)
class Tramo:
    modo: str
    t0: Decimal
    t1: Decimal
    vc0: Decimal
    vo0: Decimal


def _ci():
    from academic_core.domain.engineering.circuits import calc_integrador
    return calc_integrador


def _exp(x):
    from academic_core.domain.engineering.math.trig import make_context
    return make_context().exp(x)


def _sin(x):
    from academic_core.domain.engineering.math.trig import decimal_sin, make_context
    return decimal_sin(x, make_context())


def _cos(x):
    from academic_core.domain.engineering.math.trig import decimal_cos, make_context
    return decimal_cos(x, make_context())


class SinRegimen(Exception):
    pass


class Derivador:
    def __init__(self, r, c, rs, wt, sr, vs, va, w):
        self.r, self.c, self.rs, self.wt, self.sr, self.vs = r, c, rs, wt, sr, vs
        self.va, self.w = va, w
        self.t1c = (r + rs) * c
        self.kr = r / (r + rs)
        self.ks = rs / (r + rs)
        self.m = ((-1 / self.t1c, -1 / self.t1c), (wt * self.kr, -wt * self.ks))
        self.e = (1 / self.t1c, -wt * self.kr)
        # particular del modo lineal: (M² + ω²)·W = −ω·e, U = M·W/ω
        (a, b), (cc, d) = self.m
        m2 = ((a * a + b * cc + w * w, a * b + b * d), (cc * a + d * cc, cc * b + d * d + w * w))
        det = m2[0][0] * m2[1][1] - m2[0][1] * m2[1][0]
        rhs = (-w * self.e[0], -w * self.e[1])
        self.W = ((m2[1][1] * rhs[0] - m2[0][1] * rhs[1]) / det,
                  (-m2[1][0] * rhs[0] + m2[0][0] * rhs[1]) / det)
        self.U = ((a * self.W[0] + b * self.W[1]) / w, (cc * self.W[0] + d * self.W[1]) / w)
        self.tramos: list[Tramo] = []

    # -- modelo -------------------------------------------------------------
    def vin(self, t):
        return self.va * _sin(self.w * t)

    def v_menos(self, vc, vo, t):
        return self.kr * (self.vin(t) - vc) + self.ks * vo

    def demanda(self, vc, vo, t):
        return -self.wt * self.v_menos(vc, vo, t)

    def _xp(self, t):
        s, co = _sin(self.w * t), _cos(self.w * t)
        return (self.va * (self.U[0] * s + self.W[0] * co),
                self.va * (self.U[1] * s + self.W[1] * co))

    def forma(self, modo, t0, vc0, vo0):
        """(vc, vo) en el instante absoluto t del tramo que empieza en t0."""
        ci = _ci()
        if modo == "lineal":
            xp0 = self._xp(t0)
            h0 = (vc0 - xp0[0], vo0 - xp0[1])

            def f(t):
                xh = ci._lineal_2x2(self.m, (Decimal(0), Decimal(0)), h0, t - t0)
                xp = self._xp(t)
                return xh[0] + xp[0], xh[1] + xp[1]
            return f
        s = Decimal(0) if modo.startswith("carril") else (
            self.sr if modo.endswith("+") else -self.sr)
        k = 1 / self.t1c
        a_ = self.va / self.t1c                     # · sin(ωt)
        c_ = -vo0 / self.t1c                        # constante (en τ)
        d_ = -s / self.t1c                          # · τ
        den = self.w * self.w + k * k
        P, Q = a_ * k / den, -self.w * a_ / den     # P·sin + Q·cos
        F = d_ / k
        E = (c_ - F) / k

        def part(t):
            return P * _sin(self.w * t) + Q * _cos(self.w * t) + E + F * (t - t0)
        K = vc0 - part(t0)

        def f(t):
            return part(t) + K * _exp(-k * (t - t0)), vo0 + s * (t - t0)
        return f

    def _eventos(self, modo, f):
        ev = []
        if modo == "lineal" or modo.startswith("slew"):
            if modo != "slew-":
                ev.append(("carril+", lambda t: f(t)[1] - self.vs))
            if modo != "slew+":
                ev.append(("carril-", lambda t: f(t)[1] + self.vs))
        if modo == "lineal" and self.sr is not None:
            ev.append(("slew+", lambda t: self.demanda(*f(t), t) - self.sr))
            ev.append(("slew-", lambda t: self.demanda(*f(t), t) + self.sr))
        if modo.startswith("slew"):
            sg = 1 if modo.endswith("+") else -1
            ev.append(("lineal", lambda t: self.demanda(*f(t), t) - sg * self.sr))
        if modo.startswith("carril"):
            ev.append(("deja_carril", lambda t: self.demanda(*f(t), t)))
        return ev

    def _modo(self, vc, vo, t, libre=False):
        if not libre and abs(vo) >= self.vs:
            sg = 1 if vo > 0 else -1
            if self.demanda(vc, vo, t) * sg > 0:
                return f"carril{'+' if sg > 0 else '-'}", sg * self.vs
        if self.sr is not None:
            d = self.demanda(vc, vo, t)
            if abs(d) > self.sr * (1 + Decimal("1e-30")):
                return ("slew+" if d > 0 else "slew-"), vo
        return "lineal", vo

    # -- simulación -----------------------------------------------------------
    def avanza(self, t, t_fin, vc, vo, modo):
        ci = _ci()
        while t < t_fin:
            if len(self.tramos) >= _MAX_TRAMOS:
                raise SinRegimen(f"más de {_MAX_TRAMOS} tramos")
            f = self.forma(modo, t, vc, vo)
            span = t_fin - t
            ev, te = None, None
            for nombre, fn in self._eventos(modo, f):
                x = ci._primer_cruce(lambda tau, fn=fn: fn(t + tau), Decimal(0), span, _MALLA)
                if x is not None and (te is None or x < te):
                    ev, te = nombre, x
            tau = te if te is not None else span
            self.tramos.append(Tramo(modo, t, t + tau, vc, vo))
            vc, vo = f(t + tau)
            t = t + tau
            if ev is None:
                break
            if ev in ("carril+", "carril-"):
                vo = self.vs if ev == "carril+" else -self.vs
                modo = ev
            elif ev in ("slew+", "slew-"):
                modo = ev
            elif ev == "lineal":
                previo = modo
                modo, vo = self._modo(vc, vo, t)
                if modo == previo:
                    modo = "lineal"
            else:
                modo, vo = self._modo(vc, vo, t, libre=True)
        return t, vc, vo, modo

    def _periodo(self, x, periodo):
        """Un periodo desde el estado ``x`` en t = 0 (la entrada es periódica)."""
        self.tramos = []
        vc, vo = x
        modo, vo = self._modo(vc, vo, Decimal(0))
        _, vc, vo, _ = self.avanza(Decimal(0), periodo, vc, vo, modo)
        return (vc, vo), list(self.tramos)

    def regimen(self):
        """Punto fijo de la aplicación de un periodo: unos periodos de
        transitorio y luego extrapolación de Aitken (Δ²) repetida. Se acepta
        solo cuando un periodo simulado desde el punto vuelve a él (tolerancia
        ``1e−12·Vsat``); si no se logra, falla cerrado."""
        from academic_core.domain.engineering.math.trig import decimal_pi
        periodo = 2 * decimal_pi() / self.w
        tol = self.vs * Decimal("1e-12")
        x = (Decimal(0), Decimal(0))
        usados = 0
        for _ in range(3):
            x, _t = self._periodo(x, periodo)
            usados += 1

        def cerca(a, b):
            return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol
        while usados < _MAX_PERIODOS:
            x1, tr1 = self._periodo(x, periodo)
            usados += 1
            if cerca(x1, x):
                return Decimal(0), periodo, tr1
            x2, tr2 = self._periodo(x1, periodo)
            usados += 1
            if cerca(x2, x1):
                return Decimal(0), periodo, tr2
            nuevo = []
            for a, b, c in zip(x, x1, x2):
                den = c - 2 * b + a
                nuevo.append(c if den == 0 else a - (b - a) * (b - a) / den)
            x = (nuevo[0], max(-self.vs, min(self.vs, nuevo[1])))
        raise SinRegimen(f"sin régimen permanente en {_MAX_PERIODOS} periodos simulados")

    def vo_en(self, tramos, t):
        for tr in tramos:
            if tr.t0 <= t <= tr.t1:
                return self.forma(tr.modo, tr.t0, tr.vc0, tr.vo0)(t)[1]
        tr = tramos[-1]
        return self.forma(tr.modo, tr.t0, tr.vc0, tr.vo0)(tr.t1)[1]

    def medidas(self, t_ini, periodo, tramos):
        """Pico, fundamental, THD y fracción en slew sobre el último periodo."""
        from academic_core.domain.engineering.math.trig import decimal_pi
        n = _MUESTRAS
        muestras = [self.vo_en(tramos, t_ini + periodo * i / n) for i in range(n)]
        pico = max(abs(v) for v in muestras)
        amps = []
        for h in range(1, _ARMONICOS + 1):
            re = sum(v * _cos(2 * decimal_pi() * h * i / n) for i, v in enumerate(muestras))
            im = sum(v * _sin(2 * decimal_pi() * h * i / n) for i, v in enumerate(muestras))
            amps.append(2 * (re * re + im * im).sqrt() / n)
        thd = (sum(a * a for a in amps[1:])).sqrt() / amps[0] if amps[0] else None
        en_slew = sum((tr.t1 - tr.t0) for tr in tramos if tr.modo.startswith("slew")) / periodo
        return {"Vo_pico_slew": pico, "fundamental": amps[0], "thd": thd,
                "fraccion_slew": en_slew}

    def comprueba(self, tramos) -> bool:
        ci = _ci()
        tol = self.vs * Decimal("1e-9")
        for tr in tramos:
            span = tr.t1 - tr.t0
            if span == 0:
                continue
            cerrada = self.forma(tr.modo, tr.t0, tr.vc0, tr.vo0)(tr.t1)
            if tr.modo == "lineal":
                n = max(4000, int(2 * self.wt * span) + 1)

                def f3(x):           # (vc, vo, t)
                    vin = self.va * _sin(self.w * x[2])
                    return ((vin - x[0] - x[1]) / self.t1c,
                            -self.wt * (self.kr * (vin - x[0]) + self.ks * x[1]))
            else:
                s = Decimal(0) if tr.modo.startswith("carril") else (
                    self.sr if tr.modo.endswith("+") else -self.sr)
                n = 2000

                def f3(x, s=s):
                    vin = self.va * _sin(self.w * x[2])
                    return ((vin - x[0] - x[1]) / self.t1c, s)
            x = (tr.vc0, tr.vo0, tr.t0)
            h = span / n
            for _ in range(n):
                def g(y):
                    d = f3(y)
                    return (d[0], d[1], Decimal(1))
                k1 = g(x)
                k2 = g(tuple(a + h * b / 2 for a, b in zip(x, k1)))
                k3 = g(tuple(a + h * b / 2 for a, b in zip(x, k2)))
                k4 = g(tuple(a + h * b for a, b in zip(x, k3)))
                x = tuple(a + h * (p + 2 * q + 2 * r + s4) / 6
                          for a, p, q, r, s4 in zip(x, k1, k2, k3, k4))
            if abs(x[0] - cerrada[0]) > tol or abs(x[1] - cerrada[1]) > tol:
                return False
        return True
