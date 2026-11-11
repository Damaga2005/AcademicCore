# SPDX-License-Identifier: MIT
"""CI-2 (§4.7.7): cruces de umbral certificados en el transitorio con diodos (2026-11-08).

Antes, el próximo cambio de estado se buscaba muestreando las holguras de cada
diodo con un paso de 1/16 de la escala más rápida: **un cambio que entraba y salía
entre dos muestras no se veía**, y en un tramo sin final se daba por definitivo lo
que no cambiaba en 40 constantes de tiempo. Aquí las dos cosas pasan a ser
**certificados**:

* **Entre dos muestras.** Cada magnitud del segmento es una suma de modos
  `c·τ^m·e^{(σ + jω)τ}` (fracciones parciales exactas, polos numéricos de Aberth o
  el régimen senoidal), y de ahí sale una cota rigurosa de `|h'|` y `|h''|` en un
  intervalo. Con ella, `h ≥ −tol` en `[a, b]` queda probado si
  `(h(a) + h(b) − D₁·w)/2 ≥ −tol`, o por Taylor de orden 2 desde un extremo
  (`h(a) + h'(a)·w − D₂·w²/2 ≥ −tol`). Si no, se parte el intervalo; si un punto
  cae bajo `−tol` hay cruce y se busca el **primero** por bisección a 10⁻⁴⁵.
  Si a esa anchura aún no se certifica, se rehúsa (falla cerrado).
* **Tras el horizonte** (tramo sin final). Con la parte constante `c₀`, la cota
  de los modos que decaen `B(τ)` y la de los oscilantes sin pérdidas `A`: no hay
  más cruces si `c₀ − A − B(τ) ≥ −tol`; si domina un modo real que crece con
  coeficiente positivo, si su cociente con los demás lo prueba; si `c₀ < −tol`,
  o domina un modo que crece en negativo u oscila creciendo, hay cruce y se sigue
  buscando; si no, se dobla el horizonte (las cotas bajan). Lo que no se puede
  decidir (varias frecuencias sin pérdidas cuyo mínimo no se conoce) se rehúsa.

Lo que **no** es: un despeje exacto de t* (sigue siendo bisección a 50 cifras), ni
una prueba sobre la aritmética (las cotas se calculan a 50 cifras con un margen
relativo de 10⁻⁴⁰).
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb, factorial

from academic_core.domain.circuits.circuits.contrato import con_precision
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

#: margen relativo sobre las cotas (redondeo a 50 cifras)
_MARGEN = Decimal("1e-40")


def _D(x) -> Decimal:
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(x)


def _pot(x: Decimal, k: int) -> Decimal:
    """`x**k` con `0**0 = 1` (Decimal lo da por inválido)."""
    return Decimal(1) if k == 0 else x ** k


def modos(resp) -> list:
    """`[(σ, ω, m, c)]` de una `Respuesta`: `c` con signo si `ω = 0`; si no, una
    cota de la amplitud (`|Re(·)| ≤ c·τ^m·e^{στ}`). `τ = t − resp.t0`."""
    out = []
    with con_precision():
        for term in resp.terminos:
            num = getattr(term, "resp", None)
            if num is not None:
                for p, r, m in zip(num.polos, num.residuos, num.potencias):
                    if p.im == 0:
                        out.append((+p.re, Decimal(0), m, +r.re))
                    else:
                        out.append((+p.re, abs(p.im), m, (r.re * r.re + r.im * r.im).sqrt()))
                continue
            k = term.kind
            if k in ("delta", "delta_n"):
                continue
            if k == "exp":
                kk, a = term.params
                out.append((-_D(a), Decimal(0), 0, _D(kk)))
            elif k == "t_exp":
                kk, a, pot = term.params
                out.append((-_D(a), Decimal(0), int(pot), _D(kk)))
            elif k == "sen_cos":
                kc, ks, sig, w2 = (_D(v) for v in term.params)
                w = w2.sqrt()
                out.append((sig, w, 0, (kc * kc + ks * ks / w2).sqrt()))
            elif k in ("modo", "raices"):
                for (cr, ci), (pr, pi), m in term.modos_complejos():
                    if pi == 0:
                        out.append((pr, Decimal(0), m, cr))
                    else:
                        out.append((pr, abs(pi), m, (cr * cr + ci * ci).sqrt()))
            else:  # pragma: no cover - tipos de `laplace.Termino`
                raise InvarianteRota(f"término {k!r} sin cota")
        for w, pr, pi in resp.senos:
            out.append((Decimal(0), _D(w), 0, (pr * pr + pi * pi).sqrt()))
    return out


def cota(ms: list, ta: Decimal, tb: Decimal, n: int) -> Decimal:
    """`sup |h⁽ⁿ⁾|` en `τ ∈ [ta, tb]` (`0 ≤ ta ≤ tb`), por modos."""
    with con_precision():
        ta = max(ta, Decimal(0))
        total = Decimal(0)
        for sig, w, m, c in ms:
            if c == 0:
                continue
            mod = (sig * sig + w * w).sqrt()
            env = (sig * (tb if sig > 0 else ta)).exp()
            s = Decimal(0)
            for j in range(min(n, m) + 1):
                s += comb(n, j) * (factorial(m) // factorial(m - j)) \
                    * _pot(tb, m - j) * _pot(mod, n - j)
            total += abs(c) * env * s
        return total * (1 + _MARGEN)


def deriva(resp, t) -> Decimal:
    """`x'(t)` de una `Respuesta`, exacta salvo el redondeo a 50 cifras."""
    from academic_core.domain.circuits.circuits.laplace_numerico import _cos_sen
    from academic_core.domain.circuits.math.trig import (
        decimal_cos, decimal_sin, make_context,
    )
    with con_precision():
        t = _D(t)
        tau = t - resp.t0
        ctx = make_context()
        total = Decimal(0)
        for term in resp.terminos:
            num = getattr(term, "resp", None)
            if num is not None:
                with localcontext() as lc:
                    lc.prec = max(num.cifras, lc.prec)
                    for p, r, m in zip(num.polos, num.residuos, num.potencias):
                        # d/dτ Re(r·τ^m·e^{pτ}) = Re(r·(p·τ^m + m·τ^{m−1})·e^{pτ})
                        wr = p.re * _pot(tau, m) + (m * _pot(tau, m - 1) if m else 0)
                        wi = p.im * _pot(tau, m)
                        a = r.re * wr - r.im * wi
                        b = r.re * wi + r.im * wr
                        c, s = _cos_sen(p.im * tau) if p.im else (Decimal(1), Decimal(0))
                        total += (p.re * tau).exp() * (a * c - b * s)
                continue
            k = term.kind
            if k in ("delta", "delta_n"):
                continue
            if k == "exp":
                kk, a = (_D(v) for v in term.params)
                total += -a * kk * (-a * tau).exp()
            elif k == "t_exp":
                kk, a, pot = term.params
                kk, a, pot = _D(kk), _D(a), int(pot)
                total += kk * (-a * tau).exp() * (
                    pot * _pot(tau, pot - 1) - a * _pot(tau, pot))
            elif k in ("modo", "raices"):
                for (cr, ci), (pr, pi), m in term.modos_complejos():
                    if tau < 0:
                        continue
                    cs = _cos_sen(pi * tau) if pi else (Decimal(1), Decimal(0))
                    e = (pr * tau).exp()
                    ez = _cmul((cr, ci), (e * cs[0], e * cs[1]))
                    # d/dτ [τ^m e^{pτ}] = (m·τ^{m−1} + p·τ^m)·e^{pτ}
                    f = (m * _pot(tau, m - 1) if m else Decimal(0))
                    s = (f + pr * _pot(tau, m), pi * _pot(tau, m))
                    total += _cmul(ez, s)[0]
            else:  # sen_cos
                kc, ks, sig, w2 = (_D(v) for v in term.params)
                w = ctx.sqrt(w2)
                wt = w * tau
                total += (sig * tau).exp() * (
                    (sig * kc + ks) * decimal_cos(wt, ctx)
                    + (sig * ks / w - kc * w) * decimal_sin(wt, ctx))
        for w, pr, pi in resp.senos:
            total += -w * (pr * decimal_sin(w * t, ctx) + pi * decimal_cos(w * t, ctx))
        return total


class Holgura:
    """`h(t) = signo·x(t) + desplaza` de una magnitud del segmento, con sus cotas."""

    def __init__(self, resp, signo, desplaza, tol: Decimal):
        self.resp = resp
        self.signo = _D(signo)
        self.desplaza = _D(desplaza)
        self.tol = tol
        self.modos = [(s, w, m, self.signo * c if w == 0 else c)
                      for s, w, m, c in modos(resp)]

    def __call__(self, t) -> Decimal:
        with con_precision():
            return self.signo * self.resp.evalua(t) + self.desplaza

    def d1(self, t) -> Decimal:
        with con_precision():
            return self.signo * deriva(self.resp, t)

    def _certifica(self, a, b, ha, hb) -> bool:
        with con_precision():
            w = b - a
            ta, tb = a - self.resp.t0, b - self.resp.t0
            d1 = cota(self.modos, ta, tb, 1)
            if (ha + hb - d1 * w) / 2 >= -self.tol:
                return True
            d2 = cota(self.modos, ta, tb, 2)
            if ha + self.d1(a) * w - d2 * w * w / 2 >= -self.tol:
                return True
            return hb - self.d1(b) * w - d2 * w * w / 2 >= -self.tol

    def primer_cruce(self, a, b, ha=None, hb=None):
        """El primer `t ∈ (a, b]` con `h(t) < −tol` (a 10⁻⁴⁵), o None si se
        certifica que no hay. `h(a) ≥ −tol` por hipótesis."""
        ha = self(a) if ha is None else ha
        hb = self(b) if hb is None else hb
        pila = [(a, b, ha, hb)]
        fin = None
        while pila:
            a1, b1, h1, h2 = pila.pop()
            if fin is not None and a1 >= fin:
                continue
            with con_precision():
                estrecho = b1 - a1 <= Decimal("1e-45") * max(Decimal(1), abs(b1))
                m = (a1 + b1) / 2
            if h2 < -self.tol:
                if estrecho:
                    fin = b1
                    continue
            elif self._certifica(a1, b1, h1, h2):
                continue
            elif estrecho:
                raise InvarianteRota(
                    f"no se certifica que la holgura no cruce el umbral cerca de "
                    f"t = {float(b1):.6g} (tangente al umbral a 10⁻⁴⁵): no se adivina")
            hm = self(m)
            pila.append((m, b1, hm, h2))
            pila.append((a1, m, h1, hm))
        return fin if fin is None else self._afina(a, fin)

    def _afina(self, a, fin):
        """De «el primer t con h < −tol» al cero de h (2026-11-10, decimonovena tanda).

        La bisección localiza a 10⁻⁴⁵ el punto donde la holgura baja de **−tol**
        (10⁻³⁰ de su escala), no su cero: t* quedaba desplazado tol/|h'| (medido
        3·10⁻³¹ relativo en un RC con diodo). Si el cruce es transversal, unos
        pasos de Newton desde `fin` hacia atrás dan el cero. Se acepta solo si no
        sale de `(a, fin]`, si el paso total es del tamaño que explica la
        tolerancia (≤ 4·tol/|h'|) y si |h| queda a 10⁻⁴⁰ de su escala: en una
        tangencia (h' ≈ 0) Newton no vale y se deja `fin`, como antes."""
        with con_precision():
            t = fin
            for _ in range(4):
                d = self.d1(t)
                if d >= 0:
                    return fin
                h = self(t)
                paso = h / d
                if abs(paso) > 4 * self.tol / abs(d) + Decimal("1e-45") * max(Decimal(1), abs(fin)):
                    return fin
                t = t - paso
                if not (a < t <= fin):
                    return fin
                if abs(paso) <= Decimal("1e-48") * max(Decimal(1), abs(t)):
                    break
            if abs(self(t)) > Decimal("1e-10") * self.tol:
                return fin
            return t

    def cola(self, t_fin: Decimal) -> str:
        """Tras `t_fin`, para siempre: "seguro" (no cruza), "cruza" (cruzará),
        "sigue" (aún no se sabe: dobla el horizonte) o "indecidible"."""
        with con_precision():
            tau = max(t_fin - self.resp.t0, Decimal(0))
            tol = self.tol
            c0 = self.desplaza
            vivos = []
            for s, w, m, c in self.modos:
                if c == 0:
                    continue
                if s == 0 and w == 0 and m == 0:
                    c0 += c
                else:
                    vivos.append((s, w, m, c))
            crecen = [v for v in vivos if v[0] > 0 or (v[0] == 0 and (v[2] > 0))]
            if crecen:
                return self._cola_crece(vivos, c0, tau)
            # todo acotado: constantes, oscilantes sin pérdidas y modos que decaen
            B = sum((abs(c) * _sup_decae(m, -s, tau) for s, w, m, c in vivos if s < 0),
                    Decimal(0)) * (1 + _MARGEN)
            osc = [abs(c) for s, w, m, c in vivos if s == 0]
            A = sum(osc, Decimal(0))
            if c0 - A - B >= -tol:
                return "seguro"
            if c0 < -tol or (len(osc) == 1 and c0 - A < -tol):
                # la media (o el mínimo de una sola senoide) queda bajo el umbral
                return "cruza"
            if B > tol * Decimal("1e-20"):
                return "sigue"
            return "indecidible"

    def _cola_crece(self, vivos, c0, tau) -> str:
        clave = max((s, m) for s, _w, m, _c in vivos)
        s_d, m_d = clave
        reales = sum((c for s, w, m, c in vivos if (s, m) == clave and w == 0), Decimal(0))
        osc = sum((c for s, w, m, c in vivos if (s, m) == clave and w != 0), Decimal(0))
        if reales - osc < 0:
            return "cruza"            # domina un modo negativo o una oscilación que crece
        if tau <= 0:
            return "sigue"
        resto = Decimal(0)
        otros = [v for v in vivos if (v[0], v[2]) != clave or v[1] != 0]
        for s, w, m, c in otros:
            if (s, m) == clave:       # oscilante del mismo orden: cociente 1
                resto += abs(c)
                continue
            resto += abs(c) * _sup_cociente(m - m_d, s_d - s, tau)
        if c0:
            resto += abs(c0) * _sup_cociente(-m_d, s_d, tau)
        if reales - resto * (1 + _MARGEN) > 0:
            return "seguro"
        return "sigue"


def _sup_decae(m: int, d: Decimal, tau: Decimal) -> Decimal:
    """`sup_{τ' ≥ τ} τ'^m·e^{−dτ'}` con `d > 0`."""
    pico = Decimal(m) / d
    x = tau if tau >= pico else pico
    return _pot(x, m) * (-d * x).exp()


def _sup_cociente(k: int, d: Decimal, tau: Decimal) -> Decimal:
    """`sup_{τ' ≥ τ} τ'^k·e^{−dτ'}` con `d ≥ 0`, `τ > 0` y (`d > 0` o `k < 0`)."""
    if d == 0:
        return tau ** k              # k < 0: decrece
    if k <= 0:
        return tau ** k * (-d * tau).exp()
    return _sup_decae(k, d, tau)


__all__ = ["Holgura", "cota", "deriva", "modos"]


# --------------------------------------------------------------------------- #
# Derivadas sucesivas en un punto (séptima ronda): la elección del estado en la
# frontera mira el signo de la primera derivada no nula de cada holgura
# --------------------------------------------------------------------------- #

def _modos_complejos(resp) -> list:
    """`[(c, p, m, t_rel)]`: `x(t) = Σ Re(c·τ^m·e^{pτ})` con c, p pares `(re, im)`
    y `τ = t − resp.t0` (o `t` si `t_rel` es False: el régimen senoidal)."""
    out = []
    with con_precision():
        for term in resp.terminos:
            num = getattr(term, "resp", None)
            if num is not None:
                for p, r, m in zip(num.polos, num.residuos, num.potencias):
                    out.append(((+r.re, +r.im), (+p.re, +p.im), m, True))
                continue
            k = term.kind
            if k in ("delta", "delta_n"):
                continue
            if k == "exp":
                kk, a = term.params
                out.append(((_D(kk), Decimal(0)), (-_D(a), Decimal(0)), 0, True))
            elif k == "t_exp":
                kk, a, pot = term.params
                out.append(((_D(kk), Decimal(0)), (-_D(a), Decimal(0)), int(pot), True))
            elif k == "sen_cos":
                kc, ks, sig, w2 = (_D(v) for v in term.params)
                w = w2.sqrt()
                out.append(((kc, -ks / w), (sig, w), 0, True))
            elif k in ("modo", "raices"):
                for c, p, m in term.modos_complejos():
                    out.append((c, p, m, True))
            else:  # pragma: no cover - tipos de `laplace.Termino`
                raise InvarianteRota(f"término {k!r} sin derivadas")
        for w, pr, pi in resp.senos:
            out.append(((_D(pr), _D(pi)), (Decimal(0), _D(w)), 0, False))
    return out


def _cmul(a, b):
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def chorro(resp, t, n: int) -> list:
    """`[(x⁽ʲ⁾(t), escala_j)]` para `j = 0..n`, con `escala_j = Σ |sumando|` (para
    decidir qué es cero a 50 cifras). Exacto salvo el redondeo."""
    from academic_core.domain.circuits.circuits.laplace_numerico import _cos_sen
    out = [[Decimal(0), Decimal(0)] for _ in range(n + 1)]
    with con_precision():
        t = _D(t)
        for c, p, m, rel in _modos_complejos(resp):
            tau = t - resp.t0 if rel else t
            if rel and tau < 0:
                continue
            cs = _cos_sen(p[1] * tau) if p[1] else (Decimal(1), Decimal(0))
            e = _cmul(c, ((p[0] * tau).exp() * cs[0], (p[0] * tau).exp() * cs[1]))
            # d^j/dτ^j [τ^m e^{pτ}] = e^{pτ}·Σ_i C(j,i)·m!/(m−i)!·τ^{m−i}·p^{j−i}
            pot = [(Decimal(1), Decimal(0))]
            for _ in range(n):
                pot.append(_cmul(pot[-1], p))
            for j in range(n + 1):
                s = (Decimal(0), Decimal(0))
                for i in range(min(j, m) + 1):
                    f = comb(j, i) * (factorial(m) // factorial(m - i)) * _pot(tau, m - i)
                    s = (s[0] + f * pot[j - i][0], s[1] + f * pot[j - i][1])
                v = _cmul(e, s)[0]
                out[j][0] += v
                out[j][1] += abs(v)
    return [tuple(x) for x in out]
