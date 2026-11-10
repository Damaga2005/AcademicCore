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

Lo que **no** es:

* una función racional ni un resultado exacto: los t_k son numéricos (50
  cifras) y el estado pasa de trozo en trozo redondeado; `exacto` es False
  siempre que haya más de un trozo;
* general en las fuentes: solo fuentes constantes (escalón en t = 0). Con una
  onda (`sine`, `pulse`…) cada trozo no arranca en fase 0 y `resolver_laplace`
  no la transforma; se rehúsa y se remite al transitorio con diodos;
* una respuesta cuando el transitorio con diodos sigue **bajo demanda** (cambios
  sin fin que no se cierran en un ciclo): hay infinitos trozos sin periodo y se
  rehúsa;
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

    def evalua_local(self, tau) -> Decimal:
        return self.informe.evalua(tau)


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

    @property
    def instantes(self) -> tuple:
        """Los instantes en que algún diodo cambia (sin el 0 inicial)."""
        return tuple(tr.t_ini for tr in self.trozos[1:])

    @property
    def texto(self) -> str:
        partes = []
        for k, tr in enumerate(self.trozos):
            fin = "∞" if tr.t_fin is None else str(tr.t_fin)
            partes.append(f"[{tr.t_ini}, {fin}) {tr.estados}: V_{k}(s) = {tr.informe.vs_texto}")
        cab = (f"V({self.nodo}, s) = Σ_k e^(−s·t_k)·(V_k(s) − e^(−s·Δ_k)·L{{v_k(τ + Δ_k)}}), "
               f"{len(self.trozos)} trozo(s)")
        if self.ciclo is not None:
            cab += (f"; los trozos desde el {self.ciclo[0]} se repiten con periodo "
                    f"{self.ciclo[1]} s (factor 1/(1 − e^(−s·P)))")
        return cab + "\n" + "\n".join(partes)

    def _trozo_de(self, td: Decimal):
        if td < 0:
            raise EntradaInvalida(f"t = {td} < 0: la transformada es unilateral")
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
        """v(t) del nudo, a 50 cifras (en un t_k, el valor por la derecha)."""
        with localcontext() as ctx:
            ctx.prec = PRECISION
            tr, td = self._trozo_de(_D(t))
            return +tr.evalua_local(td - tr.t_ini)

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


def resolver_laplace_a_tramos(circuito: Circuit, nodo: str, modelos: dict,
                              condiciones=None, traza: Traza | None = None
                              ) -> TransformadaATramos:
    """La transformada de la tensión de `nodo` con diodos a tramos que **cambian**.

    `condiciones`: v_C(0⁻) o i_L(0⁻) de cada almacenador (los que falten, 0, como
    en `resolver_laplace_con_diodos`). Las fuentes, constantes (escalón en 0).

    Rehúsa (falla cerrado): fuentes con onda; un transitorio que sigue bajo
    demanda (cambios sin fin que no se cierran en un ciclo); un trozo cuyo
    equivalente lineal `resolver_laplace` no resuelve; el contraste por cuadratura
    que no cuadra a 10⁻³⁰ relativo.
    """
    from academic_core.domain.circuits.circuits.laplace_circuito import resolver_laplace
    from academic_core.domain.circuits.circuits.tramos import _equivalente, solve_piecewise
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_general import _Ciclo, _TerminoDe
    from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos
    traza = Traza() if traza is None else traza
    if not modelos:
        raise EntradaInvalida("sin diodos: usa `resolver_laplace`")
    onda = _hay_onda(circuito)
    if onda is not None:
        raise EntradaInvalida(
            f"{onda}: la transformada a tramos solo admite fuentes constantes (cada "
            f"trozo arrancaría con la onda a medias); resuélvelo con el transitorio "
            f"con diodos")
    modelos = {str(r).upper(): m for r, m in modelos.items()}
    alm = sorted(c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L"))
    ini = {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}
    plan = []          # (t_ini, t_fin, estados, iniciales)
    ciclo = None
    if alm:
        vals = {r: ini.get(r, Fraction(0)) for r in alm}
        sol = a_tramos([Tramo(circuito, Fraction(0), None)], alm[0],
                       EstadoInicial("valores", valores=vals), traza, modelos=modelos)
        for i, tr in enumerate(sol.tramos):
            term = tr.terminos[0] if tr.terminos else None
            if isinstance(term, _Ciclo):
                if i != len(sol.tramos) - 1:
                    raise InvarianteRota("un ciclo límite que no es el último tramo")
                arranque = next((j for j, (t0, _f, _e, _x) in enumerate(plan)
                                 if t0 == _D(term.inicio)), None)
                if arranque is None:
                    raise InvarianteRota(
                        "el ciclo límite no empieza en un cambio de estado conocido")
                ciclo = (arranque, _D(term.periodo))
                break
            if not isinstance(term, _TerminoDe) or not tr.iniciales:
                raise EntradaInvalida(
                    f"desde t = {tr.t_ini} s el transitorio con diodos sigue bajo demanda "
                    f"(cambios de estado sin fin que no se cierran en un ciclo): hay "
                    f"infinitos trozos sin periodo y V(s) no tiene una forma finita aquí")
            plan.append((_D(tr.t_ini), None if tr.t_fin is None else _D(tr.t_fin),
                         dict(tr.estados), dict(tr.iniciales)))
        if ciclo is None and plan[-1][1] is not None:
            raise InvarianteRota("el último trozo del transitorio con diodos tiene final")
    else:
        plan.append((Decimal(0), None,
                     dict(solve_piecewise(circuito, modelos, traza).estados), {}))
    trozos = []
    exacto = len(plan) == 1
    for k, (t0, t1, estados, x0) in enumerate(plan):
        equiv, _sust = _equivalente(circuito, modelos, estados)
        cond = {r: Fraction(v) for r, v in x0.items()} if alm else None
        if k == 0 and alm:
            cond = {r: ini.get(r, Fraction(0)) for r in alm}
        inf = resolver_laplace(equiv, nodo, cond, True, traza, True)
        if not inf.ok:
            raise EntradaInvalida(
                f"trozo {k} ({estados}, desde t = {t0} s): el circuito transformado no "
                f"se resuelve: {inf.estado}: {inf.motivo or inf.comprobacion}")
        exacto = exacto and inf.exacto
        modos, impulsos = _modos_e_impulsos(inf)
        trozos.append(TrozoLaplace(t0, t1, estados, x0, inf, modos, impulsos))
        traza.anade("SOLVE", "LAPLACE_TRAMOS",
                    f"trozo {k}: [{t0}, {'∞' if t1 is None else t1}) con {estados}",
                    despues=f"V_{k}(s) = {inf.vs_texto}",
                    motivo="con los diodos fijos la red es lineal: equivalente del "
                           "estado y condiciones iniciales del trozo")
    comprobacion = _contrasta(trozos, ciclo, traza)
    return TransformadaATramos(nodo, tuple(trozos), ciclo, exacto, comprobacion, traza)


def _contrasta(trozos, ciclo, traza: Traza) -> str:
    """El segundo camino: Gauss-Legendre de v(t)·e^{−st} en un s real."""
    provisional = TransformadaATramos("", tuple(trozos), ciclo)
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
