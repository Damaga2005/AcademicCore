# SPDX-License-Identifier: MIT
"""L7 (2026-11-10, decimonovena tanda): Laplace con diodos que **cambian de estado**.

Hasta aquí `laplace_circuito.resolver_laplace_con_diodos` rehusaba en cuanto un
diodo cambiaba de estado en t > 0, porque V(s) deja de ser *una* función
racional. Sigue sin serlo, pero la transformada existe y tiene forma cerrada: si
los cambios ocurren en t₀ = 0 < t₁ < … < t_n y en el trozo k la red es lineal,
con v(t) = v_k(t − t_k),

    V(s) = Σ_k e^{−s·t_k} · ∫₀^{Δ_k} v_k(τ)·e^{−sτ} dτ,   Δ_k = t_{k+1} − t_k
                                                          (Δ_n = ∞)

y cada v_k es una suma de modos c·τ^m·e^{pτ}, cuya transformada **truncada** es

    ∫₀^Δ τ^m·e^{−qτ} dτ = m!/q^{m+1} · (1 − e^{−qΔ}·Σ_{j≤m} (qΔ)^j/j!),  q = s − p.

Aquí se hace eso:

1. los instantes y los estados salen del transitorio con diodos sobre un tramo
   sin final (`transitorio_ondas.a_tramos` con ``modelos``; cruces certificados
   de `cruces.py`, bisección a 50 cifras);
2. en cada trozo, v_k es la del equivalente lineal del estado
   (`tramos._equivalente`) por `resolver_laplace`, con el estado de **todos** los
   almacenadores al empezar el trozo como condiciones iniciales (el motor ya lo
   guarda en `TramoResuelto.iniciales`) y las fuentes como escalón en τ = 0;
3. `TransformadaATramos.en_s(s)` evalúa V(s) en un s real o complejo con la
   fórmula de arriba; `evalua(t)` da v(t).

Un **ciclo límite** (fuentes constantes y el estado que se repite en la sección
de Poincaré, `transitorio_general._Ciclo`) tampoco se rehúsa: los trozos del
ciclo, de periodo P, entran con el factor 1/(1 − e^{−sP}) (serie geométrica,
Re s > 0).

Un **régimen periódico** de las fuentes (`transitorio_periodico`, bloque de q
periodos) se cierra cuando el estado cambia ≤ 10⁻²⁵ en un bloque. Desde el
2026-11-11 (vigesimoquinta tanda) no se toma ese bloque tal cual: `_refina` halla
el punto fijo x* del mapa del bloque (un paso de Newton con la jacobiana por
diferencias, n + 1 bloques más) y suma el resto del transitorio, lineal
(`_Lineal`), así que V(s) y v(t) tras el cierre quedan a ~10⁻⁵⁰ en vez de ~10⁻²⁵.
Si un bloque rehecho cambia la secuencia de estados o el residuo |F(x*) − x*|
pasa de 10⁻⁴⁰, no se refina y la traza lo dice. Los trozos del ciclo son los de
la órbita periódica x* (sus instantes de cambio difieren en O(10⁻²⁵) de los del
primer bloque del transitorio, que no se guardan); la corrección entra en
`en_s` y `evalua`.

El **ciclo límite** con fuentes constantes (`_Ciclo`, cerrado a 10⁻²⁵ en la sección
de Poincaré) se refina desde la vigesimosexta tanda con `_refina_ciclo`: el bloque
empieza en la mitad del primer trozo del ciclo, Newton resuelve (x*, T*) con una
condición de fase y el resto lineal usa la monodromía (su autovalor 1 es la fase
asintótica). Desde la vigesimoséptima, el ciclo arranca en t_m − c, con c la fase
asintótica (la componente del error inicial en la dirección del flujo, por el
autovector izquierdo de la monodromía): los instantes de cambio reales tienden a
los guardados con el multiplicador no trivial, en vez de quedar desplazados una
fase constante. Queda la deriva del periodo a 50 cifras (~10⁻⁵¹ s por vuelta en
el oscilador de las pruebas).

Lo que **no** es:

* una función racional ni un resultado exacto: los t_k son numéricos (50
  cifras) y el estado pasa de trozo en trozo redondeado; `exacto` es False
  siempre que haya más de un trozo;
* (hasta la decimonovena tanda: solo fuentes constantes. Desde la vigésima, con
  fuentes con onda cada trozo va por `transitorio_general.resuelve_tramo`, que
  da los modos de Laplace y el régimen senoidal del nodo; ver
  `resolver_laplace_a_tramos`);
* la transformada **entera** cuando el transitorio con diodos sigue **bajo
  demanda** (cambios sin fin que no se cierran en un ciclo): hay infinitos trozos
  sin periodo. Con `horizonte=T` se da la finita, ∫₀^T, y se dice;
* una prueba: la comprobación interna (`comprobacion`) contrasta `en_s` en un s
  real con una cuadratura de Gauss-Legendre de v(t)·e^{−st} sobre los trozos
  finitos (la cola del último trozo, por su forma cerrada sin truncar). Es otro
  camino de cálculo de la misma v(t), no un oráculo independiente de ella.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction
from math import factorial

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import PRECISION, EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza

#: cifras de trabajo de `en_s` (las 50 del motor más la guarda de la serie)
_PREC_S = PRECISION + 45
#: por debajo de este |q·Δ| la transformada truncada va por su serie (sin la
#: cancelación 1 − e^{−z}·Σ z^j/j!, que pierde todas las cifras cuando z → 0)
_Z_SERIE = Decimal(40)
#: tolerancia relativa del contraste por cuadratura
_TOL_CUADRATURA = Decimal("1e-30")
#: tope de paneles de la cuadratura de contraste (por encima no se contrasta y
#: la comprobación lo dice: no se rehúsa por eso)
_TOPE_PANELES = 4000


# --------------------------------------------------------------------------- #
# Complejos en pares de Decimal, a la precisión del contexto
# --------------------------------------------------------------------------- #

def _D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    if isinstance(x, float):
        raise EntradaInvalida(f"llegó un float ({x!r}); el dominio calcula exacto")
    return Decimal(x)


def _c(z) -> tuple:
    """Un s real o complejo `(re, im)` como par de Decimal."""
    if isinstance(z, tuple):
        if len(z) != 2:
            raise EntradaInvalida("un s complejo es un par (re, im)")
        return (_D(z[0]), _D(z[1]))
    if isinstance(z, complex):
        raise EntradaInvalida("s llegó como complex de coma flotante; pásalo como par (re, im)")
    return (_D(z), Decimal(0))


def _mul(a, b):
    return (a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0])


def _div(a, b):
    d = b[0] * b[0] + b[1] * b[1]
    if d == 0:
        raise InvarianteRota("división por cero en la transformada a tramos")
    return ((a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d)


def _abs(a) -> Decimal:
    return (a[0] * a[0] + a[1] * a[1]).sqrt()


def _exp(a):
    from academic_core.domain.circuits.circuits.laplace_numerico import _cos_sen
    e = a[0].exp()
    if a[1] == 0:
        return (e, Decimal(0))
    c, s = _cos_sen(a[1])
    return (e * c, e * s)


def _pot(a, n: int):
    out = (Decimal(1), Decimal(0))
    for _ in range(n):
        out = _mul(out, a)
    return out


def _resuelve_c(A: list, b: list) -> list:
    """A·x = b con A, b de pares complejos (Gauss con pivote por módulo)."""
    n = len(b)
    M = [list(fila) + [b[i]] for i, fila in enumerate(A)]
    for j in range(n):
        piv = max(range(j, n), key=lambda i: _abs(M[i][j]))
        if _abs(M[piv][j]) == 0:
            raise InvarianteRota("sistema singular al refinar el régimen periódico")
        M[j], M[piv] = M[piv], M[j]
        for i in range(j + 1, n):
            f = _div(M[i][j], M[j][j])
            for k in range(j, n + 1):
                t = _mul(f, M[j][k])
                M[i][k] = (M[i][k][0] - t[0], M[i][k][1] - t[1])
    x = [None] * n
    for i in reversed(range(n)):
        acc = M[i][n]
        for k in range(i + 1, n):
            t = _mul(M[i][k], x[k])
            acc = (acc[0] - t[0], acc[1] - t[1])
        x[i] = _div(acc, M[i][i])
    return x


def _en_lista(trozos, t: Decimal) -> Decimal:
    """v(t) absoluto sobre una lista de trozos finitos (el último incluye su final)."""
    for tr in trozos:
        if t >= tr.t_ini and (tr.t_fin is None or t < tr.t_fin):
            return tr.evalua_local(t - tr.t_ini)
    tr = trozos[-1]
    return tr.evalua_local(t - tr.t_ini)


@dataclass(frozen=True)
class _Lineal:
    """(2026-11-11) Lo que queda del transitorio tras el cierre del régimen, lineal.

    El régimen se cierra cuando el estado cambia ≤ `TOL_REPITE` (10⁻²⁵) en un bloque
    de largo L. Con el punto fijo x* refinado (Newton), el estado al empezar el
    bloque m es x_m = x* + J^m·e₀ + O(|e₀|²), e₀ = x_a − x*, y la transformada del
    resto es B*(s)/(1 − e^{−sL}) + DB(s)·(I − e^{−sL}·J)^{−1}·e₀, con J y DB por
    diferencias con paso h desde x_a (error O(h·|e₀|) + O(|e₀|²) ≈ 10⁻⁵⁰)."""

    e0: tuple            # x_a − x*, en el orden de `refs`
    J: tuple             # J[i][j] = ∂x_fin_i/∂x_j (filas)
    h: Decimal
    base: tuple          # trozos del bloque desde x_a (el del transitorio)
    perturbados: tuple   # trozos del bloque desde x_a + h·u_j, uno por j
    refs: tuple

    def J_pot_e0(self, m: int) -> list:
        v = list(self.e0)
        for _ in range(m):
            v = [sum((self.J[i][j] * v[j] for j in range(len(v))), Decimal(0))
                 for i in range(len(v))]
            if max([abs(x) for x in v] + [Decimal(0)]) < Decimal("1e-70"):
                return [Decimal(0)] * len(v)
        return v

    def en_t(self, t: Decimal, m: int) -> Decimal:
        """δv(t) en el bloque m (t llevado al primer bloque)."""
        w = self.J_pot_e0(m)
        if not any(w):
            return Decimal(0)
        va = _en_lista(self.base, t)
        return sum(((_en_lista(p, t) - va) / self.h * w[j]
                    for j, p in enumerate(self.perturbados)), Decimal(0))

    def en_s(self, s, z, en_trozo) -> tuple:
        """DB(s)·(I − z·J)^{−1}·e₀ con z = e^{−sL} (pares complejos)."""
        n = len(self.e0)
        if not any(self.e0):
            return (Decimal(0), Decimal(0))
        A = [[((1 if i == j else 0) - z[0] * self.J[i][j], -z[1] * self.J[i][j])
              for j in range(n)] for i in range(n)]
        w = _resuelve_c(A, [(x, Decimal(0)) for x in self.e0])
        b_a = (Decimal(0), Decimal(0))
        for tr in self.base:
            v = en_trozo(tr, s)
            b_a = (b_a[0] + v[0], b_a[1] + v[1])
        tot = (Decimal(0), Decimal(0))
        for j, lista in enumerate(self.perturbados):
            b = (Decimal(0), Decimal(0))
            for tr in lista:
                v = en_trozo(tr, s)
                b = (b[0] + v[0], b[1] + v[1])
            db = ((b[0] - b_a[0]) / self.h, (b[1] - b_a[1]) / self.h)
            t = _mul(db, w[j])
            tot = (tot[0] + t[0], tot[1] + t[1])
        return tot


def transformada_truncada(q, m: int, delta) -> tuple:
    """`∫₀^Δ τ^m·e^{−qτ} dτ` (Δ = None: hasta ∞, que pide Re q > 0), como par
    `(re, im)` a la precisión del contexto. `q` es un par de Decimal."""
    if delta is None:
        if q[0] <= 0:
            raise EntradaInvalida(
                "Re s no supera la parte real de un modo del último trozo: la integral "
                "hasta ∞ no converge en ese s")
        return _div((Decimal(factorial(m)), Decimal(0)), _pot(q, m + 1))
    z = (q[0] * delta, q[1] * delta)
    if _abs(z) < _Z_SERIE:
        # Σ_n (−z)^n/(n!·(m+1+n)) · Δ^{m+1}: entera en z, sin cancelación en z → 0
        eps = Decimal(10) ** (-(_PREC_S + 5))
        term = (Decimal(1), Decimal(0))            # (−z)^n / n!
        suma = (Decimal(0), Decimal(0))
        n = 0
        while True:
            suma = (suma[0] + term[0] / (m + 1 + n), suma[1] + term[1] / (m + 1 + n))
            n += 1
            term = _mul(term, (-z[0] / n, -z[1] / n))
            if _abs(term) < eps and n > _abs(z):
                break
            if n > 5000:  # pragma: no cover - |z| < 40 converge mucho antes
                raise InvarianteRota("la serie de la transformada truncada no converge")
        esc = delta ** (m + 1)
        return (suma[0] * esc, suma[1] * esc)
    parcial = (Decimal(0), Decimal(0))             # Σ_{j≤m} z^j/j!
    term = (Decimal(1), Decimal(0))
    for j in range(m + 1):
        parcial = (parcial[0] + term[0], parcial[1] + term[1])
        term = _mul(term, (z[0] / (j + 1), z[1] / (j + 1)))
    e = _mul(_exp((-z[0], -z[1])), parcial)
    return _div(_mul((Decimal(factorial(m)), Decimal(0)), (1 - e[0], -e[1])),
                _pot(q, m + 1))


# --------------------------------------------------------------------------- #
# El resultado
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class TrozoLaplace:
    """Un trozo con los diodos en un estado fijo: v(t) = informe.evalua(t − t_ini)."""

    t_ini: Decimal
    t_fin: Decimal | None            # None: el último (hasta ∞)
    estados: dict
    iniciales: dict                  # el estado de cada almacenador en t_ini
    informe: object                  # `InformeLaplace` del equivalente lineal
    #: `[(c, p, m)]` con c, p pares de Decimal: v(τ) = Σ Re(c·τ^m·e^{pτ})
    modos: tuple = ()
    #: `[(peso, orden)]`: impulsos δ^(orden) en τ = 0 (orden 0 es la δ)
    impulsos: tuple = ()

    #: True si `informe` es una `Respuesta` del transitorio (tiempo absoluto: hay
    #: fuentes con onda); False si es el `InformeLaplace` del equivalente (τ local)
    absoluto: bool = False

    def evalua_local(self, tau) -> Decimal:
        if self.absoluto:
            return self.informe.evalua(self.t_ini + tau)
        return self.informe.evalua(tau)

    @property
    def formula(self) -> str:
        return self.informe.formula if self.absoluto else self.informe.vs_texto


@dataclass(frozen=True)
class TransformadaATramos:
    """V(s) = Σ_k e^{−s·t_k}·∫₀^{Δ_k} v_k(τ)·e^{−sτ} dτ, con los diodos cambiando en t_k."""

    nodo: str
    trozos: tuple
    #: `(i_a, P)`: los trozos desde `i_a` se repiten con periodo P (ciclo límite)
    ciclo: tuple | None = None
    exacto: bool = False
    comprobacion: str = ""
    traza: Traza = field(default_factory=Traza)
    #: con `horizonte`: la transformada es la **finita**, ∫₀^T v(t)·e^{−st} dt
    truncada_en: Decimal | None = None
    #: (2026-11-11) con un régimen periódico refinado: el resto del transitorio tras
    #: el cierre, lineal (`_Lineal`); None si no hay ciclo o no se pudo refinar
    lineal: _Lineal | None = None

    def cota_cola(self, s, cota_v) -> Decimal:
        """Con `horizonte`: cuánto puede valer lo que falta, |∫_T^∞ v·e^{−st} dt| ≤
        M·e^{−σT}/σ, **si** |v(t)| ≤ M = `cota_v` para t ≥ T y σ = Re s > 0. La cota
        de v la da quien llama: aquí no se demuestra."""
        if self.truncada_en is None:
            return Decimal(0)
        with localcontext() as ctx:
            ctx.prec = PRECISION
            sigma = _c(s)[0]
            if sigma <= 0:
                raise EntradaInvalida("la cota de la cola pide Re s > 0")
            return +(abs(_D(cota_v)) * (-sigma * self.truncada_en).exp() / sigma)

    @property
    def instantes(self) -> tuple:
        """Los instantes en que algún diodo cambia (sin el 0 inicial)."""
        return tuple(tr.t_ini for tr in self.trozos[1:])

    @property
    def texto(self) -> str:
        partes = []
        for k, tr in enumerate(self.trozos):
            fin = "∞" if tr.t_fin is None else str(tr.t_fin)
            que = "v" if tr.absoluto else "V"
            arg = "t" if tr.absoluto else "s"
            partes.append(f"[{tr.t_ini}, {fin}) {tr.estados}: {que}_{k}({arg}) = {tr.formula}")
        cab = (f"V({self.nodo}, s) = Σ_k e^(−s·t_k)·(V_k(s) − e^(−s·Δ_k)·L{{v_k(τ + Δ_k)}}), "
               f"{len(self.trozos)} trozo(s)")
        if self.ciclo is not None:
            cab += (f"; los trozos desde el {self.ciclo[0]} se repiten con periodo "
                    f"{self.ciclo[1]} s (factor 1/(1 − e^(−s·P)))")
        if self.truncada_en is not None:
            cab += (f"; transformada FINITA hasta T = {self.truncada_en} s (lo de después "
                    f"no entra)")
        return cab + "\n" + "\n".join(partes)

    def _trozo_de(self, td: Decimal):
        if td < 0:
            raise EntradaInvalida(f"t = {td} < 0: la transformada es unilateral")
        if self.truncada_en is not None and td > self.truncada_en:
            raise EntradaInvalida(f"t = {td} pasa del horizonte T = {self.truncada_en} s")
        if self.ciclo is not None:
            i_a, per = self.ciclo
            t_a = self.trozos[i_a].t_ini
            if td >= t_a:
                td = t_a + (td - t_a) % per
        for tr in self.trozos:
            if td >= tr.t_ini and (tr.t_fin is None or td < tr.t_fin):
                return tr, td
        tr = self.trozos[-1]        # td = t_a + P exacto por redondeo: cierra el ciclo
        return tr, td

    def evalua(self, t) -> Decimal:
        """v(t) del nodo, a 50 cifras (en un t_k, el valor por la derecha)."""
        with localcontext() as ctx:
            ctx.prec = PRECISION
            tr, td = self._trozo_de(_D(t))
            v = tr.evalua_local(td - tr.t_ini)
            if self.lineal is not None:
                i_a, per = self.ciclo
                t_a = self.trozos[i_a].t_ini
                if _D(t) >= t_a:
                    m = int(((_D(t) - t_a) / per).to_integral_value(rounding="ROUND_FLOOR"))
                    v += self.lineal.en_t(td, m)
            return +v

    def estados_en(self, t) -> dict:
        with localcontext() as ctx:
            ctx.prec = PRECISION
            return dict(self._trozo_de(_D(t))[0].estados)

    def _trozo_en_s(self, tr, s) -> tuple:
        """`e^{−s·t_k}·∫₀^{Δ_k} v_k(τ)·e^{−sτ} dτ` de un trozo."""
        delta = None if tr.t_fin is None else tr.t_fin - tr.t_ini
        acc = (Decimal(0), Decimal(0))
        for c, p, m in tr.modos:
            # Re(c·τ^m·e^{pτ}) = (c·e^{pτ} + c̄·e^{p̄τ})·τ^m/2
            f1 = transformada_truncada((s[0] - p[0], s[1] - p[1]), m, delta)
            if p[1] == 0 and c[1] == 0:
                acc = (acc[0] + c[0] * f1[0], acc[1] + c[0] * f1[1])
                continue
            f2 = transformada_truncada((s[0] - p[0], s[1] + p[1]), m, delta)
            a = _mul(c, f1)
            b = _mul((c[0], -c[1]), f2)
            acc = (acc[0] + (a[0] + b[0]) / 2, acc[1] + (a[1] + b[1]) / 2)
        for peso, orden in tr.impulsos:
            w = _pot(s, orden)
            acc = (acc[0] + peso * w[0], acc[1] + peso * w[1])
        return _mul(_exp((-s[0] * tr.t_ini, -s[1] * tr.t_ini)), acc)

    def en_s(self, s) -> tuple:
        """V(s) en un s real o complejo (`(re, im)`): par `(re, im)` de Decimal.

        Pide Re s por encima de la parte real de los modos del último trozo (y
        Re s > 0 con un ciclo límite): si no, la integral no converge y se rehúsa."""
        with localcontext() as ctx:
            ctx.prec = _PREC_S
            sc = _c(s)
            if self.ciclo is None:
                total = (Decimal(0), Decimal(0))
                for tr in self.trozos:
                    v = self._trozo_en_s(tr, sc)
                    total = (total[0] + v[0], total[1] + v[1])
            else:
                i_a, per = self.ciclo
                if sc[0] <= 0:
                    raise EntradaInvalida(
                        "con un ciclo límite la transformada pide Re s > 0")
                antes = (Decimal(0), Decimal(0))
                dentro = (Decimal(0), Decimal(0))
                for k, tr in enumerate(self.trozos):
                    v = self._trozo_en_s(tr, sc)
                    if k < i_a:
                        antes = (antes[0] + v[0], antes[1] + v[1])
                    else:
                        dentro = (dentro[0] + v[0], dentro[1] + v[1])
                e = _exp((-sc[0] * per, -sc[1] * per))
                rep = _div(dentro, (1 - e[0], -e[1]))
                total = (antes[0] + rep[0], antes[1] + rep[1])
                if self.lineal is not None:
                    c = self.lineal.en_s(sc, e, self._trozo_en_s)
                    total = (total[0] + c[0], total[1] + c[1])
        with localcontext() as ctx:
            ctx.prec = PRECISION
            return (+total[0], +total[1])


# --------------------------------------------------------------------------- #
# Construcción
# --------------------------------------------------------------------------- #

class _SoloTerminos:
    """Lo que `cruces._modos_complejos` mira de una respuesta."""

    def __init__(self, terminos):
        self.terminos = terminos
        self.senos = ()
        self.t0 = Decimal(0)


def _modos_e_impulsos(informe) -> tuple:
    from academic_core.domain.circuits.circuits.cruces import _modos_complejos
    modos = tuple((c, p, m) for c, p, m, _rel in
                  _modos_complejos(_SoloTerminos(informe.terminos)))
    impulsos = []
    for term in informe.terminos:
        num = getattr(term, "resp", None)
        if num is not None:
            for orden, peso in (getattr(num, "impulsos", ()) or ()):
                if peso != 0:
                    impulsos.append((_D(peso), int(orden)))
            continue
        if term.kind == "delta":
            impulsos.append((_D(term.params[0]), 0))
        elif term.kind == "delta_n":
            impulsos.append((_D(term.params[0]), int(term.params[1])))
    return modos, tuple(impulsos)


def _hay_onda(circuito: Circuit) -> str | None:
    from academic_core.domain.circuits.circuits.transitorio_ondas import _tipo_onda
    for c in circuito.components:
        t = _tipo_onda(c)
        if t is not None and t != "dc":
            return f"{c.ref} ({t})"
    return None


def _cuadratura(trozos, ciclo, s: Decimal) -> tuple:
    """`∫ v(t)·e^{−st} dt` en un s real por Gauss-Legendre de orden 24 con paneles
    de |q|·h ≤ 1 sobre cada trozo finito; la cola del último, por su forma cerrada
    sin truncar. Devuelve `(valor | None, paneles)`; None si pasa del tope."""
    from academic_core.domain.circuits.circuits.fasores_gran_senal import _gauss_legendre
    xs, ws = _gauss_legendre(24)
    total = Decimal(0)
    paneles = 0
    partes = []
    for k, tr in enumerate(trozos):
        if tr.t_fin is None:
            cola = Decimal(0)
            for c, p, m in tr.modos:
                f1 = transformada_truncada((s - p[0], -p[1]), m, None)
                cola += _mul(c, f1)[0]
            for peso, orden in tr.impulsos:
                cola += peso * s ** orden
            partes.append((k, cola * (-s * tr.t_ini).exp()))
            continue
        delta = tr.t_fin - tr.t_ini
        ritmo = max([abs(s)] + [_abs((s - p[0], p[1])) for _c2, p, _m in tr.modos])
        n = max(1, int((ritmo * delta).to_integral_value(rounding="ROUND_CEILING")))
        paneles += n
        if paneles > _TOPE_PANELES:
            return None, paneles
        h = delta / n
        acc = Decimal(0)
        for i in range(n):
            a = h * i
            medio, semi = a + h / 2, h / 2
            for x, w in zip(xs, ws):
                tau = medio + semi * x
                acc += w * semi * tr.evalua_local(tau) * (-s * tau).exp()
        for peso, orden in tr.impulsos:
            acc += peso * s ** orden
        partes.append((k, acc * (-s * tr.t_ini).exp()))
    if ciclo is None:
        total = sum((v for _k, v in partes), Decimal(0))
    else:
        i_a, per = ciclo
        antes = sum((v for k, v in partes if k < i_a), Decimal(0))
        dentro = sum((v for k, v in partes if k >= i_a), Decimal(0))
        total = antes + dentro / (1 - (-s * per).exp())
    return total, paneles


def _modos_de_respuesta(resp, t0: Decimal) -> tuple:
    """Los modos de una `Respuesta` del transitorio, todos en tiempo local τ = t − t0:
    un modo del régimen senoidal, Re(P·e^{jωt}), pasa a Re((P·e^{jω·t0})·e^{jωτ})."""
    from academic_core.domain.circuits.circuits.cruces import _modos_complejos
    modos = []
    with localcontext() as ctx:
        ctx.prec = _PREC_S
        for c, p, m, rel in _modos_complejos(resp):
            if not rel:
                c = _mul(c, _exp((p[0] * t0, p[1] * t0)))
            modos.append((c, p, m))
    impulsos = []
    for term in resp.terminos:
        num = getattr(term, "resp", None)
        if num is not None:
            for orden, peso in (getattr(num, "impulsos", ()) or ()):
                if peso != 0:
                    impulsos.append((_D(peso), int(orden)))
            continue
        if term.kind == "delta":
            impulsos.append((_D(term.params[0]), 0))
        elif term.kind == "delta_n":
            impulsos.append((_D(term.params[0]), int(term.params[1])))
    return tuple(modos), tuple(impulsos)


#: el almacenador de relleno de una red sin C ni L (ver `_con_relleno`)
_RELLENO = ("C9990", "R9990", "relleno_9990")


def _con_relleno(circuito: Circuit) -> Circuit:
    """Una red sin almacenadores no tiene estado, pero el transitorio con diodos
    pide una variable que seguir: se añade una C con una R en paralelo, de un nodo
    nuevo a masa, **sin conexión con el resto** (su tensión es 0 siempre). Solo da
    al motor algo que integrar; no cambia ninguna tensión de la red."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c_ref, r_ref, nudo = _RELLENO
    usados = {c.ref.upper() for c in circuito.components}
    nets = {n for c in circuito.components for n in c.pins.values()}
    if c_ref in usados or r_ref in usados or nudo in nets:
        raise EntradaInvalida(f"{c_ref}, {r_ref} y el nodo {nudo} están reservados")
    out = Circuit(circuito.name)
    for c in circuito.components:
        out.add(c)
    out.add(Component(c_ref, "C", Quantity(Decimal(1), parse_unit("F")),
                      {"1": nudo, "2": "0"}))
    out.add(Component(r_ref, "R", Quantity(Decimal(1), parse_unit("ohm")),
                      {"1": nudo, "2": "0"}))
    out.nets.update(circuito.nets)
    return out


def resolver_laplace_a_tramos(circuito: Circuit, nodo: str, modelos: dict,
                              condiciones=None, traza: Traza | None = None,
                              horizonte=None) -> TransformadaATramos:
    """La transformada de la tensión de `nodo` con diodos a tramos que **cambian**.

    `condiciones`: v_C(0⁻) o i_L(0⁻) de cada almacenador (los que falten, 0, como
    en `resolver_laplace_con_diodos`).

    **Fuentes con onda** (vigésima tanda): `sine`, `sffm`, `am`, `step`, `pulse`,
    `pwl` y `exp`, las que admite el transitorio con diodos. Cada trozo (entre dos
    cambios de estado o dos quiebres de una onda) se resuelve con
    `transitorio_general.resuelve_tramo` sobre el equivalente del estado, que da
    la tensión del nodo como modos de Laplace más el régimen senoidal; un régimen
    periódico (`transitorio_periodico`: el estado y la secuencia de estados se
    repiten, también cada q periodos) entra con 1/(1 − e^{−s·qT}). Sin onda, cada
    trozo sigue yendo por `resolver_laplace` (V_k(s) racional exacta).

    `horizonte` (s): la transformada **finita** ∫₀^T v(t)·e^{−st} dt. Es la salida
    cuando el transitorio sigue **bajo demanda** (cambios sin fin que no se
    cierran en un ciclo ni en un régimen periódico): no hay una forma finita de la
    transformada entera, y sin `horizonte` se rehúsa. Lo que queda después de T no
    entra en el resultado; `cota_cola` lo acota **si** quien llama da una cota de
    |v| (aquí no se demuestra ninguna).

    Rehúsa (falla cerrado): un transitorio bajo demanda sin `horizonte`; un trozo
    que el motor no resuelve; el contraste por cuadratura que no cuadra a 10⁻³⁰.
    """
    from academic_core.domain.circuits.circuits.laplace_circuito import resolver_laplace
    from academic_core.domain.circuits.circuits.tramos import _equivalente
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_general import (
        _Ciclo, _TerminoDe, resuelve_tramo,
    )
    from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos, trocea
    from academic_core.domain.circuits.circuits.transitorio_periodico import _Bloque
    traza = Traza() if traza is None else traza
    if not modelos:
        raise EntradaInvalida("sin diodos: usa `resolver_laplace`")
    con_onda = _hay_onda(circuito) is not None
    t_hor = None
    if horizonte is not None:
        t_hor = Fraction(str(horizonte)) if not isinstance(horizonte, Fraction) else horizonte
        if isinstance(horizonte, float):
            raise EntradaInvalida("`horizonte` llegó como float; pásalo como texto o Fraction")
        if t_hor <= 0:
            raise EntradaInvalida("`horizonte` > 0 (s)")
    modelos = {str(r).upper(): m for r, m in modelos.items()}
    ini = {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}
    reales = sorted(c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L"))
    red = circuito if reales else _con_relleno(circuito)
    alm = sorted(c.ref.upper() for c in red.components if c.type.upper() in ("C", "L"))
    vals = {r: ini.get(r, Fraction(0)) for r in alm}
    if not reales:
        traza.anade("ASSUME", "LAPLACE_TRAMOS", "red sin almacenadores",
                    motivo="se añade una C con su R, sin conexión con la red, para que el "
                           "transitorio con diodos tenga un estado que seguir; no cambia "
                           "ninguna tensión")
    sol = a_tramos([Tramo(red, Fraction(0), t_hor)], alm[0],
                   EstadoInicial("valores", valores=vals), traza, modelos=modelos)
    plan = []          # (t_ini, t_fin, estados, iniciales)
    ciclo = None
    bloque, x_b, es_ciclo = None, None, False
    for i, tr in enumerate(sol.tramos):
        term = tr.terminos[0] if tr.terminos else None
        if isinstance(term, (_Ciclo, _Bloque)):
            if isinstance(term, _Bloque):
                bloque, x_b = term, dict(tr.iniciales or {})
            else:
                es_ciclo = True
            if i != len(sol.tramos) - 1:
                raise InvarianteRota("un régimen que se repite y no es el último tramo")
            inicio = _D(term.inicio)
            arranque = next((j for j, (t0, _f, _e, _x) in enumerate(plan) if t0 == inicio),
                            None)
            if arranque is None:
                raise InvarianteRota(
                    "el régimen que se repite no empieza en un trozo conocido")
            with localcontext() as ctx:
                ctx.prec = PRECISION
                ciclo = (arranque, _D(tr.t_ini) - inicio)
            break
        if not isinstance(term, _TerminoDe) or not tr.iniciales:
            raise EntradaInvalida(
                f"desde t = {tr.t_ini} s el transitorio con diodos sigue bajo demanda "
                f"(cambios de estado sin fin que no se cierran en un ciclo): hay "
                f"infinitos trozos sin periodo y la transformada entera no tiene una "
                f"forma finita; con `horizonte=T` se da la finita, ∫₀^T v·e^(−st) dt")
        plan.append((_D(tr.t_ini), None if tr.t_fin is None else _D(tr.t_fin),
                     dict(tr.estados), dict(tr.iniciales)))
    if ciclo is None and t_hor is None and plan[-1][1] is not None:
        raise InvarianteRota("el último trozo del transitorio con diodos tiene final")
    trozos = []
    exacto = len(plan) == 1 and not con_onda and t_hor is None
    _equiv_cache: dict = {}

    def _equiv_const(estados):
        clave = tuple(sorted(estados.items()))
        eq = _equiv_cache.get(clave)
        if eq is None:
            eq, _sust = _equivalente(red, modelos, estados)
            eq.nets.update(red.nets)
            _equiv_cache[clave] = eq
        return eq

    def construye(k, t0, t1, estados, x0, traza):
        """El `TrozoLaplace` de un trozo del plan (y si es exacto)."""
        if con_onda or not reales:
            if con_onda:
                pieza = trocea(red, t0, t1)
                equiv, _sust = _equivalente(pieza, modelos, estados)
                equiv.nets.update(red.nets)
            else:
                equiv = _equiv_const(estados)
            etiqueta = f"trozo {k} [{t0}, {'∞' if t1 is None else t1}) {estados}"
            if str(nodo) == "0":
                raise EntradaInvalida("el nodo es la referencia: su tensión es 0")
            try:
                _est, mon = resuelve_tramo(equiv, t0, {r: Fraction(v) for r, v in x0.items()},
                                           [("v", nodo, "0")], traza, etiqueta)
            except KeyError as exc:
                raise EntradaInvalida(f"{etiqueta}: el nodo {nodo} no está en la red "
                                      f"de ese estado ({exc})") from exc
            resp = mon[0]
            modos, impulsos = _modos_de_respuesta(resp, t0)
            hecho = TrozoLaplace(t0, t1, estados, x0, resp, modos, impulsos, True)
            es_exacto = False
            formula = resp.formula
        else:
            equiv = _equiv_const(estados)
            cond = {r: Fraction(v) for r, v in x0.items()}
            if k == 0:
                cond = {r: ini.get(r, Fraction(0)) for r in alm}
            inf = resolver_laplace(equiv, nodo, cond, True, traza, True)
            if not inf.ok:
                raise EntradaInvalida(
                    f"trozo {k} ({estados}, desde t = {t0} s): el circuito transformado no "
                    f"se resuelve: {inf.estado}: {inf.motivo or inf.comprobacion}")
            es_exacto = inf.exacto
            modos, impulsos = _modos_e_impulsos(inf)
            hecho = TrozoLaplace(t0, t1, estados, x0, inf, modos, impulsos)
            formula = inf.vs_texto
        traza.anade("SOLVE", "LAPLACE_TRAMOS",
                    f"trozo {k}: [{t0}, {'∞' if t1 is None else t1}) con {estados}",
                    despues=formula,
                    motivo="con los diodos fijos la red es lineal: equivalente del "
                           "estado y condiciones iniciales del trozo")
        return hecho, es_exacto

    for k, (t0, t1, estados, x0) in enumerate(plan):
        hecho, es_exacto = construye(k, t0, t1, estados, x0, traza)
        trozos.append(hecho)
        exacto = exacto and es_exacto
    lineal = None
    if ciclo is not None and bloque is not None and bloque.simula is not None and x_b:
        trozos, lineal = _refina(trozos, plan, ciclo, bloque, x_b, construye, traza)
    elif ciclo is not None and es_ciclo and t_hor is None:
        trozos, ciclo, lineal = _refina_ciclo(trozos, plan, ciclo, red, modelos, alm[0],
                                              construye, traza)
    comprobacion = _contrasta(trozos, ciclo, traza, lineal)
    truncada = None if t_hor is None else _D(t_hor)
    if truncada is not None:
        comprobacion += f"; transformada finita hasta T = {truncada} s"
    return TransformadaATramos(nodo, tuple(trozos), ciclo, exacto, comprobacion, traza,
                               truncada, lineal)


#: (2026-11-11) residuo relativo máximo del punto fijo refinado, |F(x*) − x*|
_TOL_PUNTO_FIJO = Decimal("1e-40")


def _refina(trozos, plan, ciclo, bloque, x_b, construye, traza):
    """El punto fijo del régimen periódico, refinado (2026-11-11).

    `transitorio_periodico` cierra el régimen cuando el estado cambia ≤ 10⁻²⁵ en un
    bloque: x_a (estado al empezar el bloque) no es el punto fijo x*, y tomar el
    bloque desde x_a como periódico deja errores de ~10⁻²⁵. Aquí: J (jacobiana del
    mapa del bloque) por diferencias con paso h = 10⁻²⁵·escala desde x_a (n bloques
    más), un paso de Newton x* = x_a − (J − I)^{−1}·(x_b − x_a) (error O(h·r) +
    O(r²) ≈ 10⁻⁵⁰), el bloque desde x* (uno más) y el resto del transitorio, lineal,
    en `_Lineal`. Falla cerrado: si un bloque cambia la secuencia de estados de los
    diodos o el residuo |F(x*) − x*| pasa de 10⁻⁴⁰, no se refina (se queda el
    cierre a 10⁻²⁵) y se dice."""
    from academic_core.domain.circuits.circuits.transitorio_general import _TerminoDe
    i_a, _L = ciclo
    x_a = plan[i_a][3]
    refs = tuple(sorted(x_a))
    firma = [p[2] for p in plan[i_a:]]

    def sin_refinar(motivo):
        traza.anade("VERIFY", "LAPLACE_TRAMOS", "régimen periódico sin refinar",
                    despues=motivo,
                    motivo="queda el cierre numérico del transitorio: el estado se repite "
                           "a 10⁻²⁵ y lo que queda del transitorio no entra")
        return trozos, None

    if set(x_b) != set(refs):
        return sin_refinar("el estado del cierre no tiene los mismos almacenadores")

    def corre(x):
        sols, xf = bloque.simula({r: x[i] for i, r in enumerate(refs)})
        pl = []
        for sk in sols:
            for tr in sk.tramos:
                term = tr.terminos[0] if tr.terminos else None
                if not isinstance(term, _TerminoDe) or not tr.iniciales:
                    return None
                pl.append((_D(tr.t_ini), None if tr.t_fin is None else _D(tr.t_fin),
                           dict(tr.estados), dict(tr.iniciales)))
        if [p[2] for p in pl] != firma or set(xf) != set(refs):
            return None
        with localcontext() as ctx:
            ctx.prec = PRECISION
            return pl, [+_D(xf[r]) for r in refs]

    n = len(refs)
    with localcontext() as ctx:
        ctx.prec = PRECISION
        xa = [+_D(x_a[r]) for r in refs]
        xb = [+_D(x_b[r]) for r in refs]
        escala = max([Decimal(1)] + [abs(v) for v in xa])
        h = escala * Decimal("1e-25")
    pert = []
    for j in range(n):
        with localcontext() as ctx:
            ctx.prec = PRECISION
            x = list(xa)
            x[j] += h
        r = corre(x)
        if r is None:
            return sin_refinar(f"al mover {refs[j]} en {h} cambia la secuencia de estados")
        pert.append(r)
    with localcontext() as ctx:
        ctx.prec = PRECISION
        J = [[(pert[j][1][i] - xb[i]) / h for j in range(n)] for i in range(n)]
        A = [[(J[i][j] - (1 if i == j else 0), Decimal(0)) for j in range(n)]
             for i in range(n)]
        e0 = [z[0] for z in _resuelve_c(A, [(xb[i] - xa[i], Decimal(0)) for i in range(n)])]
        xs = [xa[i] - e0[i] for i in range(n)]
    r = corre(xs)
    if r is None:
        return sin_refinar("desde el punto fijo refinado cambia la secuencia de estados")
    pl_s, xf_s = r
    with localcontext() as ctx:
        ctx.prec = PRECISION
        resid = max(abs(xf_s[i] - xs[i]) for i in range(n)) / escala
        cambio = max(abs(xb[i] - xa[i]) for i in range(n)) / escala
    if resid > _TOL_PUNTO_FIJO:
        return sin_refinar(f"residuo del punto fijo refinado {resid:.3e} > {_TOL_PUNTO_FIJO}")
    nuevos = [construye(k, *p, Traza())[0] for k, p in enumerate(pl_s, start=i_a)]
    perts = tuple(tuple(construye(k, *p, Traza())[0] for k, p in enumerate(pl, start=i_a))
                  for pl, _x in pert)
    traza.anade("SOLVE", "LAPLACE_TRAMOS", "régimen periódico refinado",
                despues=f"cambio del estado en el bloque al cerrar {cambio:.3e}; residuo "
                        f"del punto fijo refinado {resid:.3e}",
                motivo="Newton sobre el mapa del bloque (jacobiana por diferencias, paso "
                       f"{h:.1e}) y el resto del transitorio, lineal: "
                       "DB(s)·(I − e^(−sL)·J)^(−1)·e₀")
    lineal = _Lineal(tuple(e0), tuple(tuple(f) for f in J), h, tuple(trozos[i_a:]), perts,
                     refs)
    return trozos[:i_a] + nuevos, lineal


def _refina_ciclo(trozos, plan, ciclo, red, modelos, ref, construye, traza):
    """El ciclo límite con fuentes constantes, refinado (2026-11-11, vigesimosexta).

    `transitorio_general._Poincare` cierra el ciclo cuando el estado en la sección
    se repite a 10⁻²⁵: el periodo P y el ciclo guardado son los de la última vuelta,
    no los del ciclo límite. Aquí, con el bloque empezando en la mitad t_m del primer
    trozo del ciclo (dentro de un trozo: perturbar el estado no cambia los diodos):
    Newton sobre (x, T) con F(x, T) = x (estado tras un tiempo T desde x) y la
    condición de fase f·(x − x_m) = 0 (f, el campo al final), con las derivadas por
    diferencias (n + 1 tramos más); el ciclo desde x* durante T*; y el resto lineal
    del transitorio con la monodromía M (autovalor 1 en la dirección del flujo: la
    fase asintótica; I − e^{−sT*}·M es invertible con Re s > 0). Desde la
    vigesimoséptima tanda el ciclo arranca en t_m − c (c, la fase asintótica) y el
    resto lineal parte del estado real en ese instante, así que los instantes de
    cambio guardados son el límite de los reales. Devuelve `(trozos, ciclo, lineal)`;
    falla cerrado como `_refina` (también si c saca el arranque de su trozo o el
    autovalor 1 no es simple)."""
    from dataclasses import replace

    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_general import (
        _TerminoDe, con_diodos_orden_n,
    )
    i_a, P = ciclo
    t0a, t1a, est_a, x_ta = plan[i_a]
    refs = tuple(sorted(x_ta))
    n = len(refs)

    def sin_refinar(motivo):
        traza.anade("VERIFY", "LAPLACE_TRAMOS", "ciclo límite sin refinar",
                    despues=motivo,
                    motivo="queda el cierre numérico del transitorio: el estado en la "
                           "sección se repite a 10⁻²⁵ y lo que queda no entra")
        return trozos, ciclo, None

    if t1a is None:
        return sin_refinar("el primer trozo del ciclo no tiene final")

    def corre(x, a, dur, mas=Decimal(0)):
        # todo a 50 cifras: `dur + mas` fuera del contexto se redondearía a 28
        with localcontext() as ctx:
            ctx.prec = PRECISION
            b = a + dur + mas
        sk = con_diodos_orden_n([Tramo(red, a, b)], ref, modelos,
                                EstadoInicial("valores", valores={r: x[i] for i, r in
                                                                 enumerate(refs)}),
                                Traza(), diodos_ini=dict(est_a))
        pl = []
        for tr in sk.tramos:
            term = tr.terminos[0] if tr.terminos else None
            if not isinstance(term, _TerminoDe) or not tr.iniciales:
                return None
            pl.append((_D(tr.t_ini), None if tr.t_fin is None else _D(tr.t_fin),
                       dict(tr.estados), dict(tr.iniciales)))
        with localcontext() as ctx:
            ctx.prec = PRECISION
            return pl, [+_D(sk.estado_final[r]) for r in refs]

    with localcontext() as ctx:
        ctx.prec = PRECISION
        t_m = t0a + (t1a - t0a) / 2
        xa = [+_D(x_ta[r]) for r in refs]
    with localcontext() as ctx:
        ctx.prec = PRECISION
        hasta_m = t_m - t0a
    r = corre(xa, t0a, hasta_m)
    if r is None:
        return sin_refinar("no se pudo seguir hasta la mitad del primer trozo del ciclo")
    xm = r[1]
    base0 = corre(xm, t_m, P)
    if base0 is None:
        return sin_refinar("la vuelta desde la mitad del trozo no se resuelve")
    firma = [p[2] for p in base0[0]]
    with localcontext() as ctx:
        ctx.prec = PRECISION
        escala = max([Decimal(1)] + [abs(v) for v in xm])
        h = escala * Decimal("1e-25")
        hT = P * Decimal("1e-25")
        cambio = max(abs(base0[1][i] - xm[i]) for i in range(n)) / escala
    xs, Ts, rs, normal, residuos = list(xm), P, base0, None, []
    for _it in range(4):
        F0 = rs[1]
        cols = []
        for j in range(n):
            with localcontext() as ctx:
                ctx.prec = PRECISION
                x = list(xs)
                x[j] += h
            rj = corre(x, t_m, Ts)
            if rj is None or [p[2] for p in rj[0]] != firma:
                return sin_refinar(f"al mover {refs[j]} en {h} cambia la secuencia de estados")
            cols.append(rj[1])
        rT = corre(xs, t_m, Ts, hT)
        if rT is None or [p[2] for p in rT[0]] != firma:
            return sin_refinar("al alargar la vuelta cambia la secuencia de estados")
        with localcontext() as ctx:
            ctx.prec = PRECISION
            Jx = [[(cols[j][i] - F0[i]) / h for j in range(n)] for i in range(n)]
            f = [(rT[1][i] - F0[i]) / hT for i in range(n)]
            if normal is None:
                normal = list(f)           # el hiperplano de fase, fijo: pasa por x_m
            # [[Jx − I, f], [normalᵀ, 0]]·[dx; dT] = [−(F0 − x); −normal·(x − x_m)]
            A = [[(Jx[i][j] - (1 if i == j else 0), Decimal(0)) for j in range(n)]
                 + [(f[i], Decimal(0))] for i in range(n)]
            A.append([(normal[j], Decimal(0)) for j in range(n)] + [(Decimal(0), Decimal(0))])
            fase = sum((normal[i] * (xs[i] - xm[i]) for i in range(n)), Decimal(0))
            b = ([(-(F0[i] - xs[i]), Decimal(0)) for i in range(n)]
                 + [(-fase, Decimal(0))])
            paso = [z[0] for z in _resuelve_c(A, b)]
            xs = [xs[i] + paso[i] for i in range(n)]
            Ts = Ts + paso[n]
        rs = corre(xs, t_m, Ts)
        if rs is None or [p[2] for p in rs[0]] != firma:
            return sin_refinar("desde el punto refinado cambia la secuencia de estados")
        with localcontext() as ctx:
            ctx.prec = PRECISION
            resid = max(abs(rs[1][i] - xs[i]) for i in range(n)) / escala
        residuos.append(resid)
        if resid <= _TOL_PUNTO_FIJO:
            break
    traza.anade("VERIFY", "LAPLACE_TRAMOS", "residuos de Newton del ciclo límite",
                despues=", ".join(f"{v:.3e}" for v in residuos))
    if resid > _TOL_PUNTO_FIJO:
        return sin_refinar(f"residuo del ciclo refinado {resid:.3e} > {_TOL_PUNTO_FIJO}")
    perts, mon_cols = [], []
    for j in range(n):
        with localcontext() as ctx:
            ctx.prec = PRECISION
            x = list(xs)
            x[j] += h
        rj = corre(x, t_m, Ts)
        if rj is None or [p[2] for p in rj[0]] != firma:
            return sin_refinar(f"al mover {refs[j]} en {h} cambia la secuencia de estados")
        perts.append(rj[0])
        mon_cols.append(rj[1])
    with localcontext() as ctx:
        ctx.prec = PRECISION
        M = tuple(tuple((mon_cols[j][i] - rs[1][i]) / h for j in range(n)) for i in range(n))
        e_m = [xm[i] - xs[i] for i in range(n)]
        # (2026-11-11, vigesimoséptima) la fase asintótica: e_m = c·f + r, con f el
        # campo (autovector de M con autovalor 1) y r en el subespacio que contrae; la
        # trayectoria tiende a γ(t − t_m + c). Con w, el autovector por la izquierda
        # (wᵀ·M = wᵀ, w·f = 1): [[Mᵀ − I, f], [fᵀ, 0]]·[w; μ] = [0; 1] (no singular con
        # el autovalor 1 simple) y c = w·e_m. El ciclo empieza en s0 = t_m − c: así sus
        # instantes de cambio son los límite de los reales (error O(|r|·|λ|^k)).
        B = [[(M[j][i] - (1 if i == j else 0), Decimal(0)) for j in range(n)]
             + [(f[i], Decimal(0))] for i in range(n)]
        B.append([(f[j], Decimal(0)) for j in range(n)] + [(Decimal(0), Decimal(0))])
        sol = [z[0] for z in _resuelve_c(B, [(Decimal(0), Decimal(0))] * n
                                         + [(Decimal(1), Decimal(0))])]
        w_izq, mu = sol[:n], sol[n]
        c_fase = sum((w_izq[i] * e_m[i] for i in range(n)), Decimal(0))
        s0 = t_m - c_fase
        hasta_s0 = s0 - t0a
    if not (t0a < s0 < t1a) or abs(mu) > Decimal("1e-20"):
        return sin_refinar(f"la fase asintótica {c_fase:.3e} (μ = {mu:.3e}) saca el "
                           f"arranque del ciclo de su trozo o el autovalor 1 no es simple")
    r0 = corre(xa, t0a, hasta_s0)
    if r0 is None or [p[2] for p in r0[0]] != [est_a]:
        return sin_refinar("no se pudo seguir hasta el arranque del ciclo con su fase")
    with localcontext() as ctx:
        ctx.prec = PRECISION
        e0 = tuple(r0[1][i] - xs[i] for i in range(n))
        c_resto = sum((w_izq[i] * e0[i] for i in range(n)), Decimal(0))

        def mueve(pl):              # fuentes constantes: la red no depende de t
            return [(p[0] - c_fase, None if p[1] is None else p[1] - c_fase, p[2], p[3])
                    for p in pl]
        rs_pl = mueve(rs[0])
        perts = [mueve(pl) for pl in perts]
    k0 = i_a + 1
    nuevos = [construye(k, *p, Traza())[0] for k, p in enumerate(rs_pl, start=k0)]
    base = tuple(nuevos)
    pert_trozos = tuple(tuple(construye(k, *p, Traza())[0] for k, p in enumerate(pl, start=k0))
                        for pl in perts)
    with localcontext() as ctx:
        ctx.prec = PRECISION
        dP = Ts - P
    traza.anade("SOLVE", "LAPLACE_TRAMOS", "ciclo límite refinado",
                despues=f"cambio en la vuelta al cerrar {cambio:.3e}; periodo {P} → {Ts} "
                        f"(Δ = {dP:.3e}); residuo del ciclo refinado {resid:.3e}; fase "
                        f"asintótica {c_fase:.3e} s (el ciclo arranca en t_m − fase; lo "
                        f"que queda en la dirección del flujo, {c_resto:.3e} s)",
                motivo="Newton sobre (x, T) con la condición de fase, el arranque del "
                       "ciclo con la fase asintótica y el resto lineal del transitorio "
                       "con la monodromía")
    partido = replace(trozos[i_a], t_fin=s0)
    lineal = _Lineal(e0, M, h, base, pert_trozos, refs)
    return trozos[:i_a] + [partido] + nuevos, (k0, Ts), lineal


def _contrasta(trozos, ciclo, traza: Traza, lineal=None) -> str:
    """El segundo camino: Gauss-Legendre de v(t)·e^{−st} en un s real."""
    provisional = TransformadaATramos("", tuple(trozos), ciclo, lineal=lineal)
    with localcontext() as ctx:
        ctx.prec = _PREC_S
        fin = trozos[-1]
        techo = max([Decimal(0)] + [p[0] for _c2, p, _m in fin.modos])
        ultimo = fin.t_ini if fin.t_ini > 0 else None
        escala = (1 / ultimo) if ultimo else max(
            [Decimal(1)] + [_abs(p) for _c2, p, _m in fin.modos])
        s = techo + escala
        directo = provisional.en_s(s)[0]
        cuad, paneles = _cuadratura(trozos, ciclo, s)
        if cuad is not None and lineal is not None and any(lineal.e0):
            # el resto lineal, por la misma cuadratura sobre los bloques perturbados
            z = (-s * ciclo[1]).exp()
            n = len(lineal.e0)
            A = [[((1 if i == j else 0) - z * lineal.J[i][j], Decimal(0)) for j in range(n)]
                 for i in range(n)]
            w = _resuelve_c(A, [(x, Decimal(0)) for x in lineal.e0])
            qa, pa = _cuadratura(lineal.base, None, s)
            paneles += pa
            for j, lista in enumerate(lineal.perturbados):
                qj, pj = _cuadratura(lista, None, s)
                paneles += pj
                if qa is None or qj is None:
                    cuad = None
                    break
                cuad += (qj - qa) / lineal.h * w[j][0]
        if cuad is None:
            nota = (f"sin contraste por cuadratura (más de {_TOPE_PANELES} paneles en "
                    f"s = {+s:.6g}: escalas muy separadas)")
            traza.anade("VERIFY", "LAPLACE_TRAMOS", nota,
                        motivo="la fórmula cerrada no se ha contrastado en este caso")
            return nota
        escala_v = max(abs(directo), abs(cuad), Decimal("1e-40"))
        dif = abs(directo - cuad) / escala_v
    if dif > _TOL_CUADRATURA:
        raise InvarianteRota(
            f"la transformada a tramos no cuadra con la cuadratura de v(t)·e^(−st) en "
            f"s = {s:.6g}: diferencia relativa {dif:.3e}")
    nota = (f"forma cerrada contra Gauss-Legendre (orden 24, {paneles} panel(es)) de "
            f"v(t)·e^(−st) en s = {s:.6g}: diferencia relativa {dif:.1e}")
    traza.anade("VERIFY", "LAPLACE_TRAMOS", "transformada a tramos contrastada",
                despues=nota,
                motivo="otro camino de cálculo sobre la misma v(t): no es un oráculo "
                       "independiente de ella")
    return nota


__all__ = ["TransformadaATramos", "TrozoLaplace", "resolver_laplace_a_tramos",
           "transformada_truncada"]
