# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador inversor con op-amp por tramos (lineal, slew, carril).

Modelo físico, el mismo en todos los tramos: ``C·Vc' = −(Vi − V−)/R + Ib −
Vc/Rp`` con ``Vc = Vo − V−``. El op-amp está en uno de tres modos:

- **lineal**: ganancia infinita (``V− = Vos``), ``A0`` constante
  (``Vo = A0·(Vos − V−)``) o un polo (``Vo' = ωt·(Vos − V−) − (ωt/A0)·Vo``);
- **slew** ``±SR``: ``Vo' = ±SR`` y ``V−`` libre;
- **carril** ``±Vsat``: ``Vo`` fijo y ``V−`` libre.

Transiciones (cada una con su condición, localizada con malla y bisección
sobre la forma cerrada del tramo):

- lineal → slew cuando la pendiente que pide el modo lineal supera ``SR``;
- slew → lineal cuando el modo lineal vuelve a ser posible (``V−`` vuelve a
  ``Vos``; con ``A0``, ``Vo = A0·(Vos − V−)``; con GBW, la pendiente pedida
  vuelve a ``±SR``);
- lineal o slew → carril cuando ``Vo`` llega a ``±Vsat``;
- carril → lineal cuando el op-amp deja de empujar hacia el carril (``V−``
  cruza ``Vos``; con ``A0``, ``A0·(Vos − V−)`` vuelve dentro; con GBW, la
  pendiente pedida cambia de signo), más el retardo propio del dispositivo
  ``t_rec`` (dato de hoja, por defecto 0) durante el que sigue en el carril.
  Al salir sin GBW y con ``t_rec > 0`` la salida salta al valor lineal (op-amp
  sin slew) o se desliza hacia él (con SR).

La entrada es un escalón opcional ``Vi → Vi2`` en ``t_cambio``.

Cada tramo tiene forma cerrada: en slew y en el carril ``Vc`` sigue una
ecuación lineal de primer orden con forzamiento lineal en t; en lineal, la
exponencial de un estado o el sistema 2×2 por Cayley–Hamilton. Segundo camino:
RK4 del tramo desde su estado inicial, comparado con la forma cerrada al final
del tramo (con GBW, paso ligado a ωt).

Límites declarados: un evento que ocurre y se deshace dentro de una celda de la
malla (4000 por tramo) no se ve; durante ``t_rec`` el op-amp sigue en el carril
aunque la entrada vuelva a empujar hacia él.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_MALLA = 4000
_MAX_TRAMOS = 200
_RK4_PASOS = 2000
_RK4_MAX = 300_000


@dataclass(frozen=True)
class Parametros:
    r: Decimal
    c: Decimal
    vs: Decimal                 # carril simétrico ±vs
    vos: Decimal = Decimal(0)
    ib: Decimal = Decimal(0)
    rp: Decimal | None = None
    a0: Decimal | None = None
    wt: Decimal | None = None   # 2π·GBW
    sr: Decimal | None = None
    t_rec: Decimal = Decimal(0)


@dataclass(frozen=True)
class Tramo:
    modo: str                   # lineal, slew+, slew-, carril+, carril-
    t0: Decimal
    t1: Decimal
    vc0: Decimal
    vo0: Decimal
    vi: Decimal


def _exp(x: Decimal) -> Decimal:
    from academic_core.domain.engineering.math.trig import make_context
    return make_context().exp(x)


def _ci():
    from academic_core.domain.engineering.circuits import calc_integrador
    return calc_integrador


class Integrador:
    """Simulación por tramos con forma cerrada; ``estado(t)`` exacto dentro de
    cada tramo."""

    def __init__(self, p: Parametros, vo0: Decimal, vi: Decimal, t_fin: Decimal,
                 vi2: Decimal | None = None, t_cambio: Decimal | None = None):
        self.p = p
        self.ia = Decimal(0) if p.a0 is None else 1 / p.a0
        self.g = (1 / p.r + (1 / p.rp if p.rp else 0)) / p.c
        self.vi1, self.vi2, self.t_cambio = vi, vi2, t_cambio
        self.tramos: list[Tramo] = []
        self.t_sat: Decimal | None = None          # primera llegada al carril
        self.t_libera: list[Decimal] = []           # salidas del carril
        self.t_evento_salida: list[Decimal] = []    # cuándo deja de empujar
        # equilibrio del op-amp en t = 0: V− = Vos − Vo/A0 (con y sin GBW)
        vc0 = vo0 - (p.vos - vo0 * self.ia)
        self._simula(vc0, vo0, t_fin)

    # -- modelo -----------------------------------------------------------
    def _vo_lineal(self, vc: Decimal) -> Decimal:
        """Vo del modo lineal sin GBW (algebraico) dado Vc."""
        return (self.p.vos + vc) / (1 + self.ia)

    def _demanda(self, vc: Decimal, vo: Decimal, vi: Decimal) -> Decimal:
        """Pendiente de Vo que pide el modo lineal en ese estado."""
        p = self.p
        if p.wt is not None:
            return p.wt * (p.vos - (vo - vc)) - p.wt * self.ia * vo
        lam, mu = self._lin1(vi)
        return (lam * vc + mu) / (1 + self.ia)

    def _lin1(self, vi: Decimal):
        """Vc' = λ·Vc + μ del modo lineal algebraico."""
        p, ia = self.p, self.ia
        lam = -ia / ((1 + ia) * p.r * p.c) - (1 / (p.rp * p.c) if p.rp else 0)
        mu = (-vi + p.vos / (1 + ia)) / (p.r * p.c) + p.ib / p.c
        return lam, mu

    def _m2(self, vi: Decimal):
        p = self.p
        m = ((-self.g, 1 / (p.r * p.c)), (p.wt, -p.wt * (1 + self.ia)))
        u = ((-vi / p.r + p.ib) / p.c, p.wt * p.vos)
        return m, u

    def _forma(self, modo: str, vc0: Decimal, vo0: Decimal, vi: Decimal):
        """(vc(τ), vo(τ)) del tramo, en forma cerrada."""
        p = self.p
        if modo == "lineal" and p.wt is not None:
            m, u = self._m2(vi)
            ci = _ci()
            return lambda tau: ci._lineal_2x2(m, u, (vc0, vo0), tau)
        if modo == "lineal":
            lam, mu = self._lin1(vi)
            if lam == 0:
                def f(tau):
                    vc = vc0 + mu * tau
                    return vc, self._vo_lineal(vc)
            else:
                inf = -mu / lam

                def f(tau):
                    vc = inf + (vc0 - inf) * _exp(lam * tau)
                    return vc, self._vo_lineal(vc)
            return f
        s = Decimal(0) if modo.startswith("carril") else (
            p.sr if modo.endswith("+") else -p.sr)
        pp = (vo0 - vi) / (p.r * p.c) + p.ib / p.c
        qq = s / (p.r * p.c)
        bb = qq / self.g
        aa = (pp - bb) / self.g

        def f(tau):
            return aa + bb * tau + (vc0 - aa) * _exp(-self.g * tau), vo0 + s * tau
        return f

    def _eventos(self, modo: str, f, vi: Decimal):
        """[(nombre, función de τ cuyo cero es el evento)]."""
        p = self.p
        ev = []
        if modo == "lineal" or modo.startswith("slew"):
            if modo != "slew-":
                ev.append(("carril+", lambda tau: f(tau)[1] - p.vs))
            if modo != "slew+":
                ev.append(("carril-", lambda tau: f(tau)[1] + p.vs))
        if modo == "lineal" and p.wt is not None and p.sr is not None:
            ev.append(("slew+", lambda tau: self._demanda(*f(tau), vi) - p.sr))
            ev.append(("slew-", lambda tau: self._demanda(*f(tau), vi) + p.sr))
        if modo.startswith("slew"):
            sgn = 1 if modo.endswith("+") else -1
            if p.wt is not None:
                ev.append(("lineal", lambda tau: self._demanda(*f(tau), vi) - sgn * p.sr))
            else:
                ev.append(("lineal", lambda tau: f(tau)[1] - self._vo_lineal(f(tau)[0])))
        if modo.startswith("carril"):
            if p.wt is not None:
                ev.append(("deja_carril", lambda tau: self._demanda(*f(tau), vi)))
            else:
                sgn = 1 if modo.endswith("+") else -1
                ev.append(("deja_carril",
                           lambda tau: self._vo_lineal(f(tau)[0]) - sgn * p.vs))
        return ev

    def _modo_inicial(self, vc: Decimal, vo: Decimal, vi: Decimal, libre: bool = False):
        """Modo y (vc, vo) al empezar un tramo; ``libre`` = acaba de salir del
        carril (no vuelve a él aunque esté justo en el borde)."""
        p = self.p
        if not libre and abs(vo) >= p.vs:
            sgn = 1 if vo > 0 else -1
            empuja = self._demanda(vc, vo, vi) * sgn > 0 if p.wt is not None \
                else self._vo_lineal(vc) * sgn >= p.vs
            if empuja:
                return f"carril{'+' if sgn > 0 else '-'}", vc, sgn * p.vs
        if p.wt is None:
            objetivo = self._vo_lineal(vc)
            if objetivo != vo:
                # incoherente (sale del carril con t_rec > 0 o del slew por
                # bisección): sin SR salta; con SR se desliza hacia él
                if p.sr is None or abs(objetivo - vo) <= p.vs * Decimal("1e-30"):
                    vo = max(-p.vs, min(p.vs, objetivo))
                else:
                    return ("slew+" if objetivo > vo else "slew-"), vc, vo
        if p.sr is not None:
            d = self._demanda(vc, vo, vi)
            if abs(d) > p.sr * (1 + Decimal("1e-30")):
                return ("slew+" if d > 0 else "slew-"), vc, vo
        return "lineal", vc, vo

    # -- simulación -------------------------------------------------------
    def _simula(self, vc: Decimal, vo: Decimal, t_fin: Decimal) -> None:
        ci = _ci()
        t, vi = Decimal(0), self.vi1
        libera_en: Decimal | None = None
        modo, vc, vo = self._modo_inicial(vc, vo, vi)
        while t < t_fin:
            if len(self.tramos) >= _MAX_TRAMOS:
                raise _Inconcluso(f"más de {_MAX_TRAMOS} tramos")
            fronteras = [t_fin]
            if self.t_cambio is not None and t < self.t_cambio:
                fronteras.append(self.t_cambio)
            if libera_en is not None:
                fronteras.append(libera_en)
            t_front = min(fronteras)
            span = t_front - t
            f = self._forma(modo, vc, vo, vi)
            evento, tau_e = None, None
            if not (modo.startswith("carril") and libera_en is not None):
                for nombre, fn in self._eventos(modo, f, vi):
                    te = ci._primer_cruce(fn, Decimal(0), span, _MALLA)
                    if te is not None and (tau_e is None or te < tau_e):
                        evento, tau_e = nombre, te
            tau = tau_e if tau_e is not None else span
            self.tramos.append(Tramo(modo, t, t + tau, vc, vo, vi))
            vc, vo = f(tau)
            t = t + tau
            if evento is None:
                if self.t_cambio is not None and t == self.t_cambio:
                    vi = self.vi2
                if libera_en is not None and t == libera_en:
                    libera_en = None
                    self.t_libera.append(t)
                    modo, vc, vo = self._modo_inicial(vc, vo, vi, libre=True)
                    continue
                if t >= t_fin:
                    break
                if not modo.startswith("carril"):
                    modo, vc, vo = self._modo_inicial(vc, vo, vi)
                continue
            if evento in ("carril+", "carril-"):
                sgn = 1 if evento == "carril+" else -1
                vo = sgn * self.p.vs
                if self.t_sat is None:
                    self.t_sat = t
                modo = evento
            elif evento in ("slew+", "slew-"):
                modo = evento
            elif evento == "lineal":
                previo = modo
                modo, vc, vo = self._modo_inicial(vc, vo, vi)
                if modo == previo:      # borde numérico del mismo slew: lineal
                    modo = "lineal"
            elif evento == "deja_carril":
                self.t_evento_salida.append(t)
                if self.p.t_rec > 0:
                    libera_en = t + self.p.t_rec
                else:
                    self.t_libera.append(t)
                    modo, vc, vo = self._modo_inicial(vc, vo, vi, libre=True)

    # -- consulta -----------------------------------------------------------
    def estado(self, t: Decimal):
        """(vc, vo, modo) en t."""
        if t <= 0:
            tr0 = self.tramos[0]
            return tr0.vc0, tr0.vo0, tr0.modo
        for tr in self.tramos:
            if tr.t0 <= t <= tr.t1:
                vc, vo = self._forma(tr.modo, tr.vc0, tr.vo0, tr.vi)(t - tr.t0)
                return vc, vo, tr.modo
        tr = self.tramos[-1]
        vc, vo = self._forma(tr.modo, tr.vc0, tr.vo0, tr.vi)(tr.t1 - tr.t0)
        return vc, vo, tr.modo

    def comprueba(self) -> bool:
        """Segundo camino: RK4 de cada tramo desde su estado inicial."""
        p = self.p
        ci = _ci()
        tol = p.vs * Decimal("1e-9")
        for tr in self.tramos:
            span = tr.t1 - tr.t0
            if span == 0:
                continue
            cerrada = self._forma(tr.modo, tr.vc0, tr.vo0, tr.vi)(span)
            if tr.modo == "lineal" and p.wt is not None:
                m, u = self._m2(tr.vi)
                n = max(4 * _RK4_PASOS, int(2 * p.wt * span) + 1)
                if n > _RK4_MAX:
                    return False

                def f2(x, m=m, u=u):
                    return (m[0][0] * x[0] + m[0][1] * x[1] + u[0],
                            m[1][0] * x[0] + m[1][1] * x[1] + u[1])
                num = ci._rk4_2(f2, (tr.vc0, tr.vo0), span, n)
            elif tr.modo == "lineal":
                lam, mu = self._lin1(tr.vi)
                vc_n = ci._rk4(lambda y, lam=lam, mu=mu: lam * y + mu, tr.vc0, span, _RK4_PASOS)
                num = (vc_n, self._vo_lineal(vc_n))
            else:
                s = Decimal(0) if tr.modo.startswith("carril") else (
                    p.sr if tr.modo.endswith("+") else -p.sr)

                # (Vc, t) como estado: Vc' = −g·Vc + (Vo(t) − Vi)/(RC) + Ib/C
                def f2(x, tr=tr, s=s):
                    vo_t = tr.vo0 + s * x[1]
                    return (-self.g * x[0] + (vo_t - tr.vi) / (p.r * p.c) + p.ib / p.c,
                            Decimal(1))
                vc_n = ci._rk4_2(f2, (tr.vc0, Decimal(0)), span, _RK4_PASOS)[0]
                num = (vc_n, tr.vo0 + s * span)
            if abs(num[0] - cerrada[0]) > tol or abs(num[1] - cerrada[1]) > tol:
                return False
        return True


class _Inconcluso(Exception):
    pass


def simula(p: Parametros, vo0: Decimal, vi: Decimal, t_fin: Decimal,
           vi2: Decimal | None = None, t_cambio: Decimal | None = None) -> Integrador:
    try:
        return Integrador(p, vo0, vi, t_fin, vi2, t_cambio)
    except _Inconcluso as exc:
        from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
        raise EntradaInvalida(f"simulación por tramos sin terminar: {exc}") from exc
