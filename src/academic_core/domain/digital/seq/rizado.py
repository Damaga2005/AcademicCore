# SPDX-License-Identifier: MIT
"""DL-14 parte D: **contadores asíncronos (de rizado)**: construcción y análisis (§22.3-D).

Se apoya en la simulación por eventos de ``seq.asincrono`` (retardos exactos, flancos
ascendentes o descendentes, asíncronas CLR/PRE):

- :func:`contador_rizado`: el circuito **dado** (lo que dibuja un enunciado): n biestables
  T (T = 1), JK (J = K = 1) o D (D = Q'), todos con el mismo flanco; el primero lo mueve
  CLK y cada uno de los demás la salida Q o Q' del anterior. Opcionalmente una puesta a
  cero asíncrona por decodificación de los bits a 1 de un módulo N.
- :func:`disenar_rizado`: elige la conexión (Q o Q') que da el sentido pedido con ese flanco
  y, para un módulo N, la puesta a cero (hacia arriba: CLR al llegar a N) o la carga
  asíncrona de N − 1 (hacia abajo: al pasar de 0 a todo unos).
- :func:`analizar_rizado`: **simula** el circuito con un periodo holgado y de ahí saca, sin
  tablas de reglas: la secuencia de cuenta y su sentido (arriba, abajo u otra), el módulo,
  la razón de división y el ciclo de trabajo de cada bit, los estados **transitorios** (los
  del rizado y los que activan una asíncrona), el retardo de cada bit tras el flanco de
  CLK (el peor caso sobre todo el ciclo) y el **asentamiento** (el mayor). Con ``periodo``
  dado, además las muestras tomadas en mitad del rizado.

Convenio del periodo mínimo (declarado, no validado con un caso oficial): el código se lee
entre flancos activos de CLK y tiene que estar asentado, así que
T_min = asentamiento + t_extra (la ventana de lectura o la puerta que decodifica) y
f_max = 1 / T_min. Con la muestra de ``asincrono`` (justo antes de cada flanco de subida de
CLK) y biestables por flanco de bajada solo queda medio periodo: ese caso se ve en
``muestras_sin_asentar``.

Limitación declarada: decodificar un módulo hacia **abajo** con la carga al llegar a todo
unos puede activarse en un estado intermedio del rizado (al pasar de 1000 a 0111 se ve
1111 un instante): la simulación lo muestra y ``cumple`` sale falso; no se corrige solo.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import division as DV
from academic_core.errors import ValidationError

TEXTOS = {
    "riz.e.bits": "entre 1 y {n} biestables",
    "riz.e.tipo": "biestable «{x}»: T, JK o D",
    "riz.e.fuente": "fuente del reloj «{x}»: Q o Q'",
    "riz.e.sentido": "sentido «{x}»: asc o desc",
    "riz.e.modulo": "módulo entre 2 y {n}",
    "riz.e.nombres": "hacen falta {n} nombres de biestable distintos",
    "riz.e.periodo": "el periodo tiene que ser > 0",
    "riz.e.sin_ciclo": "la simulación no ha cerrado un ciclo en {n} flancos",
}
registrar(TEXTOS)

MAX_BITS = 10
TIPOS = ("T", "JK", "D")


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_RIPPLE: {msg}"), msg)


def _nombres(n: int, nombres) -> list[str]:
    nb = list(nombres) if nombres is not None else [f"Q{k}" for k in range(n)]
    if len(nb) != n or len(set(nb)) != n:
        raise _bad(_m("riz.e.nombres", n=n))
    return [str(x) for x in nb]


def _pines(tipo: str, nombre: str) -> dict:
    if tipo == "T":
        return {"T": "1"}
    if tipo == "JK":
        return {"J": "1", "K": "1"}
    return {"D": f"{nombre}'"}


def _producto(nombres: Sequence[str]) -> str:
    return " ".join(nombres)


def contador_rizado(n: int, biestable: str = "T", flanco: str = "desc", fuente: str = "Q",
                    modulo: int | None = None, tpd=1, tpd_clr=None,
                    nombres: Sequence[str] | None = None) -> list[A.BiestableA]:
    """Contador de rizado de ``n`` biestables ``biestable`` por ``flanco``; el reloj del
    biestable k (k ≥ 1) es ``fuente`` (``"Q"`` o ``"Q'"``) del k − 1. ``nombres``: del de
    menos peso al de más peso (por defecto Q0 … Q{n-1}). Con ``modulo`` N, CLR de todos =
    producto de los bits que valen 1 en N (decodificación de los unos). Lista devuelta: el de
    más peso primero (el orden de los códigos)."""
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_BITS:
        raise _bad(_m("riz.e.bits", n=MAX_BITS))
    if biestable not in TIPOS:
        raise _bad(_m("riz.e.tipo", x=_campo(biestable)))
    if fuente not in ("Q", "Q'"):
        raise _bad(_m("riz.e.fuente", x=_campo(fuente)))
    nb = _nombres(n, nombres)
    clr = None
    if modulo is not None:
        if isinstance(modulo, bool) or not isinstance(modulo, int) or not 2 <= modulo < (1 << n):
            raise _bad(_m("riz.e.modulo", n=(1 << n) - 1))
        clr = _producto([nb[k] for k in range(n) if modulo >> k & 1])
    out = []
    for k in range(n - 1, -1, -1):
        reloj = "CLK" if k == 0 else nb[k - 1] + ("" if fuente == "Q" else "'")
        out.append(A.biestable(nb[k], biestable, reloj, _pines(biestable, nb[k]), flanco,
                               clr=clr, tpd=tpd, tpd_clr=tpd_clr))
    return out


@dataclass(frozen=True)
class DisenoRizado:
    sentido: str
    flanco: str
    fuente: str
    modulo: int | None
    biestables: tuple


def disenar_rizado(n: int, sentido: str = "asc", biestable: str = "T", flanco: str = "desc",
                   modulo: int | None = None, tpd=1, tpd_clr=None,
                   nombres: Sequence[str] | None = None) -> DisenoRizado:
    """Contador de rizado que cuenta en ``sentido``. Un biestable que cambia en el flanco
    ``flanco`` de su reloj: hacia arriba, el bit k tiene que cambiar cuando el k − 1 pasa de
    1 a 0, así que con flanco de bajada su reloj es Q(k−1) y con flanco de subida Q(k−1)';
    hacia abajo, al revés. Módulo N hacia arriba: CLR al llegar a N; hacia abajo: carga
    asíncrona de N − 1 (PRE de sus unos, CLR de sus ceros) al llegar a todo unos."""
    if sentido not in ("asc", "desc"):
        raise _bad(_m("riz.e.sentido", x=_campo(sentido)))
    if flanco not in ("asc", "desc"):
        raise _bad(_m("asin.e.flanco", f=_campo(flanco)))
    fuente = "Q" if (sentido == "asc") == (flanco == "desc") else "Q'"
    if modulo is None or sentido == "asc":
        bs = contador_rizado(n, biestable, flanco, fuente, modulo, tpd, tpd_clr, nombres)
        return DisenoRizado(sentido, flanco, fuente, modulo, tuple(bs))
    bs = contador_rizado(n, biestable, flanco, fuente, None, tpd, tpd_clr, nombres)
    if isinstance(modulo, bool) or not isinstance(modulo, int) or not 2 <= modulo < (1 << n):
        raise _bad(_m("riz.e.modulo", n=(1 << n) - 1))
    nb = _nombres(n, nombres)
    todos = _producto(nb)
    carga = modulo - 1
    out = []
    for b in bs:
        k = nb.index(b.nombre)
        uno = carga >> k & 1
        out.append(A.biestable(b.nombre, b.tipo, b.reloj, {p: e for p, e in b.pines.items()},
                               b.flanco, clr=None if uno else todos, pre=todos if uno else None,
                               tpd=b.tpd, tpd_clr=b.tpd_clr))
    return DisenoRizado(sentido, flanco, fuente, modulo, tuple(out))


def secuencia_esperada(d: DisenoRizado) -> tuple[str, ...]:
    """La cuenta que se pide al diseño, desde 0 (hacia abajo: 0, N − 1, …, 1)."""
    n = len(d.biestables)
    m = d.modulo or (1 << n)
    vals = list(range(m)) if d.sentido == "asc" else [0] + list(range(m - 1, 0, -1))
    return tuple(format(v, f"0{n}b") for v in vals)


def cumple(d: DisenoRizado) -> bool:
    """El diseño cuenta lo pedido (simulado con un periodo holgado)."""
    return analizar_rizado(d.biestables).ciclo == secuencia_esperada(d)


@dataclass(frozen=True)
class AnalisisRizado:
    nombres: tuple[str, ...]          # el de más peso primero (orden de los códigos)
    secuencia: tuple[str, ...]        # códigos asentados tras cada flanco activo, desde el inicial
    ciclo: tuple[str, ...]
    sentido: str | None               # asc, desc o None (otra secuencia)
    divisiones: dict                  # bit → division.Division
    transitorios: tuple[str, ...]     # códigos vistos solo un instante en algún momento (rizado)
    decodificados: tuple[str, ...]    # transitorios en los que se activa una CLR/PRE
    retardos: dict                    # bit → peor retardo desde el flanco activo de CLK
    muestras_sin_asentar: tuple       # (t, código) con el ``periodo`` dado

    @property
    def modulo(self) -> int:
        return len(self.ciclo)

    @property
    def falsos(self) -> tuple[str, ...]:
        """Transitorios que no son de la cuenta (fuera del ciclo)."""
        return tuple(c for c in self.transitorios if c not in self.ciclo)

    @property
    def asentamiento(self) -> Decimal:
        return max(self.retardos.values()) if self.retardos else Decimal(0)

    def periodo_minimo(self, t_extra=0) -> Decimal:
        return self.asentamiento + Decimal(str(t_extra))

    def frecuencia_maxima(self, t_extra=0) -> Fraction:
        p = self.periodo_minimo(t_extra)
        return 1 / Fraction(p) if p > 0 else Fraction(0)

    def frecuencia(self, bit: str, f_reloj) -> Decimal:
        """Frecuencia del bit con el reloj ``f_reloj`` (número en Hz o «1.5 kHz»)."""
        return DV.frecuencia(f_reloj) / self.divisiones[bit].periodo


def _holgado(bs: Sequence[A.BiestableA]) -> Decimal:
    total = sum((max(b.tpd, b.tpd_sube or 0) + b.tpd_clr) for b in bs)
    return Decimal(4) * (total + 1)


def analizar_rizado(biestables: Sequence[A.BiestableA], periodo=None) -> AnalisisRizado:
    """Simula ``biestables`` (de ``contador_rizado`` o ``disenar_rizado``, o hechos a mano
    con ``asincrono.biestable``) y analiza el contador (ver el docstring del módulo)."""
    bs = list(biestables)
    if not 1 <= len(bs) <= MAX_BITS:
        raise _bad(_m("riz.e.bits", n=MAX_BITS))
    p = _holgado(bs)
    pulsos = (1 << len(bs)) + 3
    sim = A.simular(bs, p, pulsos)
    nombres = sim.nombres
    sec = list(sim.asentados[:pulsos + 1])
    ciclo: tuple[str, ...] = ()
    pos: dict = {}
    for i, c in enumerate(sec):
        if c in pos:
            ciclo = tuple(sec[pos[c]:i])
            sec = sec[:i + 1]
            break
        pos[c] = i
    if not ciclo:
        raise _bad(_m("riz.e.sin_ciclo", n=pulsos))
    sentido = DV._sentido(ciclo)
    divs = {nm: DV.division([int(c[i]) for c in ciclo]) for i, nm in enumerate(nombres)}
    trans = sorted({c for _, c, _ in sim.transitorios})
    dec = []
    for c in trans:
        env = {nm: int(c[i]) for i, nm in enumerate(nombres)}
        if any((b.clr is not None and evaluate(b.clr, env)) or (b.pre is not None and evaluate(b.pre, env))
               for b in bs):
            dec.append(c)
    # flancos activos de CLK (los de los biestables que mueve CLK)
    flancos_clk = {b.flanco for b in bs if b.reloj == "CLK"}
    t_flancos = [ev.t for ev in sim.eventos if ev.nombre == "CLK"
                 and ((ev.valor == 1 and "asc" in flancos_clk) or (ev.valor == 0 and "desc" in flancos_clk))]
    retardos = {nm: Decimal(0) for nm in nombres}
    for i, t0 in enumerate(t_flancos):
        t1 = t_flancos[i + 1] if i + 1 < len(t_flancos) else None
        for ev in sim.eventos:
            if ev.nombre == "CLK" or ev.t < t0 or (t1 is not None and ev.t >= t1):
                continue
            retardos[ev.nombre] = max(retardos[ev.nombre], ev.t - t0)
    sin = ()
    if periodo is not None:
        pp = A._t(periodo, _m("asin.que.periodo"))
        if pp <= 0:
            raise _bad(_m("riz.e.periodo"))
        sin = tuple(A.simular(bs, pp, pulsos).sin_asentar)
    return AnalisisRizado(tuple(nombres), tuple(sec), ciclo, sentido, divs, tuple(trans), tuple(dec),
                          retardos, sin)


__all__ = [
    "MAX_BITS",
    "TIPOS",
    "AnalisisRizado",
    "DisenoRizado",
    "analizar_rizado",
    "contador_rizado",
    "cumple",
    "disenar_rizado",
    "secuencia_esperada",
]
