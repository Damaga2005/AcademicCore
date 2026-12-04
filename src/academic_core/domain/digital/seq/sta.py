# SPDX-License-Identifier: MIT
"""Temporización con **varias fases de reloj** y **latches** (préstamo de tiempo).

Amplía :mod:`temporizacion` (un solo reloj, solo biestables de flanco de subida):

- **Relojes**: varios, cada uno con su periodo y su instante de subida y de bajada dentro de
  [0, periodo). Así se modelan un reloj y su complemento, dos fases que no se solapan, un
  biestable de flanco de bajada o un reloj dividido. Con periodos distintos se analiza el
  **hiperperiodo** (mínimo común múltiplo, como mucho 64 ventanas de cada reloj): todas las
  ventanas de cada elemento, con todas las ventanas que le lanzan datos.
- **Elementos**: biestables (``ff``, flanco de subida o de bajada de su reloj), **latches**
  transparentes (``latch``, con el reloj alto o bajo) y bloques combinacionales (``comb``).
- **Entradas y salidas externas con restricción** (como ``set_input_delay`` y
  ``set_output_delay``): :func:`entrada_ext` lanza en un flanco de su reloj con retardo
  entre ``minimo`` y ``maximo`` (es un biestable virtual con tcd = mínimo y tpd = máximo);
  :func:`salida_ext` captura en un flanco de su reloj y exige el dato ``maximo`` antes del
  flanco (setup = máximo) y que no cambie hasta ``minimo`` antes de él (hold = −mínimo; un
  mínimo negativo pide mantenerlo después del flanco). Las entradas sin restricción
  (``entradas`` de :func:`crear_red`) alimentan, pero no se comprueban.
  Un elemento secuencial puede tener varias entradas de dato (J y K, S y R): todas tienen
  que cumplir setup y hold.

Cada elemento secuencial i tiene una **apertura** o_i (flanco del biestable; subida o bajada
que abre el latch) y un **cierre** c_i (flanco del biestable; flanco que cierra el latch, que
puede pasar de T). Un dato lanzado por i (referencia o_i) lo captura la ventana de j cuyo
cierre es el **primero estrictamente posterior** a o_i: c_j + k·T con
k = ⌊(o_i − c_j)/T⌋ + 1; el hold se mira contra el cierre anterior, c_j + (k − 1)·T.

- **Salida tardía** (setup): biestable Q_i = o_i + tpd_i; latch
  Q_i = máx(o_i + tpd_i, A_i + tpdq_i), con A_i la llegada tardía a su D. Las llegadas y las
  salidas se calculan a punto fijo (camino más largo, tipo Bellman-Ford); si tras n + 1
  rondas siguen creciendo hay un **bucle de latches transparentes** más lento que los
  periodos que recorre: no hay solución (``converge`` = False).
- **Setup** del par i → j: holgura = (c_j + k·T − ts_j) − (Q_i + L_ij).
- **Préstamo** del latch j: máx(0, A_j − o_j) (cuánto llega después de abrirse).
- **Hold** del par i → j: salida temprana q_i = o_i + tcd_i (biestable) u
  o_i + mín(tcd_i, tcdq_i) (latch: antes de abrirse no cambia; después, como pronto, con
  tcdq); holgura = q_i + S_ij − (c_j + (k − 1)·T + th_j).

Con un solo reloj y todos los biestables de subida coincide con :mod:`temporizacion` (es la
prueba diferencial). :func:`periodo_minimo` escala T conservando las fases como
**fracciones** del periodo y busca por bisección exacta (``Fraction``): devuelve un
intervalo (inviable, viable], con el supuesto, comprobado en pruebas pero no demostrado, de
que la viabilidad es monótona en T.

Además de la peor holgura de cada par, el informe da la de **cada ventana** (``setup_ventanas``,
``hold_ventanas``): con periodos distintos un par puede cumplir en unas ventanas y no en otras.

Límites: sin desfase de reloj por registro (se modela moviendo las fases), fases fijas entre
relojes (todos arrancan alineados como se dan), retardos de latch D→Q y C→Q iguales para
subida y bajada.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from math import ceil, floor, gcd

from academic_core.errors import ValidationError

TIPOS = ("ff", "latch", "comb", "ent", "sal")
_FLANCO = ("ff", "ent", "sal")   # elementos que lanzan o capturan en un flanco
MAX_INSTANCIAS = 64        # ventanas de un mismo reloj en un hiperperiodo


def _mcm(vals) -> Fraction:
    """Mínimo común múltiplo de racionales positivos."""
    den = 1
    for v in vals:
        den = den * v.denominator // gcd(den, v.denominator)
    m = 1
    for v in vals:
        n = int(v * den)
        m = m * n // gcd(m, n)
    return Fraction(m, den)


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_TIMING: {msg}")


def _f(x, que: str, negativo: bool = False) -> Fraction:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal, Fraction)):
        raise _bad(f"{que}: usa un número exacto (texto, entero, Decimal o fracción), no {x!r}")
    try:
        v = x if isinstance(x, Fraction) else (
            Fraction(x) if isinstance(x, (int, Decimal)) else Fraction(str(x).strip()))
    except Exception:  # noqa: BLE001 - texto no numérico
        raise _bad(f"{que}: «{x}» no es un número") from None
    if v < 0 and not negativo:
        raise _bad(f"{que} no puede ser negativo")
    return v


def texto(v: Fraction) -> str:
    """Un tiempo exacto en texto: decimal si termina, fracción si no."""
    if v.denominator == 1:
        return str(v.numerator)
    d = v.denominator
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    if d == 1:
        return format(Decimal(v.numerator) / Decimal(v.denominator), "f")
    return f"{v.numerator}/{v.denominator}"


@dataclass(frozen=True)
class Reloj:
    nombre: str
    periodo: Fraction
    subida: Fraction
    bajada: Fraction


def reloj(nombre, periodo, subida, bajada) -> Reloj:
    t = _f(periodo, f"periodo de {nombre}")
    s, b = _f(subida, f"subida de {nombre}"), _f(bajada, f"bajada de {nombre}")
    if t <= 0:
        raise _bad(f"periodo de {nombre}: tiene que ser positivo")
    if not (0 <= s < t and 0 <= b < t) or s == b:
        raise _bad(f"{nombre}: subida y bajada distintas y dentro de [0, periodo)")
    return Reloj(str(nombre), t, s, b)


@dataclass(frozen=True)
class Elemento:
    nombre: str
    tipo: str
    tcd: Fraction
    tpd: Fraction
    ts: Fraction | None = None
    th: Fraction | None = None
    reloj: str | None = None
    modo: str | None = None          # ff: "asc"/"desc"; latch: "alto"/"bajo"
    tcdq: Fraction | None = None     # latch: D → Q
    tpdq: Fraction | None = None


def ff(nombre, tcd, tpd, ts, th, reloj, flanco="asc") -> Elemento:
    if flanco not in ("asc", "desc"):
        raise _bad(f"{nombre}: flanco asc o desc")
    e = Elemento(str(nombre), "ff", _f(tcd, f"tcd de {nombre}"), _f(tpd, f"tpd de {nombre}"),
                 _f(ts, f"ts de {nombre}"), _f(th, f"th de {nombre}", True), str(reloj), flanco)
    if e.tcd > e.tpd:
        raise _bad(f"{nombre}: tcd > tpd")
    return e


def latch(nombre, tcd, tpd, tcdq, tpdq, ts, th, reloj, nivel="alto") -> Elemento:
    if nivel not in ("alto", "bajo"):
        raise _bad(f"{nombre}: transparente con el reloj alto o bajo")
    e = Elemento(str(nombre), "latch", _f(tcd, f"tcd de {nombre}"), _f(tpd, f"tpd de {nombre}"),
                 _f(ts, f"ts de {nombre}"), _f(th, f"th de {nombre}", True), str(reloj), nivel,
                 _f(tcdq, f"tcdq de {nombre}"), _f(tpdq, f"tpdq de {nombre}"))
    if e.tcd > e.tpd or e.tcdq > e.tpdq:
        raise _bad(f"{nombre}: un tcd mayor que su tpd")
    return e


def entrada_ext(nombre, reloj, minimo, maximo, flanco="asc") -> Elemento:
    """Entrada externa que cambia entre ``minimo`` y ``maximo`` después de un flanco de
    ``reloj`` (``set_input_delay -min/-max``)."""
    if flanco not in ("asc", "desc"):
        raise _bad(f"{nombre}: flanco asc o desc")
    e = Elemento(str(nombre), "ent", _f(minimo, f"retardo mínimo de {nombre}"),
                 _f(maximo, f"retardo máximo de {nombre}"), reloj=str(reloj), modo=flanco)
    if e.tcd > e.tpd:
        raise _bad(f"{nombre}: retardo mínimo mayor que el máximo")
    return e


def salida_ext(nombre, reloj, maximo, minimo=0, flanco="asc") -> Elemento:
    """Salida externa capturada en un flanco de ``reloj`` por un circuito que necesita el
    dato ``maximo`` antes del flanco y estable hasta ``minimo`` antes de él
    (``set_output_delay -max/-min``; los dos pueden ser negativos)."""
    if flanco not in ("asc", "desc"):
        raise _bad(f"{nombre}: flanco asc o desc")
    mx = _f(maximo, f"retardo máximo de {nombre}", True)
    mn = _f(minimo, f"retardo mínimo de {nombre}", True)
    if mn > mx:
        raise _bad(f"{nombre}: retardo mínimo mayor que el máximo")
    return Elemento(str(nombre), "sal", Fraction(0), Fraction(0), mx, -mn, str(reloj), flanco)


def comb(nombre, tcd, tpd) -> Elemento:
    e = Elemento(str(nombre), "comb", _f(tcd, f"tcd de {nombre}"), _f(tpd, f"tpd de {nombre}"))
    if e.tcd > e.tpd:
        raise _bad(f"{nombre}: tcd > tpd")
    return e


@dataclass
class RedSTA:
    relojes: dict
    elementos: dict
    entradas: tuple
    preds: dict
    orden: tuple
    periodo: Fraction          # el del primer reloj (referencia para escalar)
    hiper: Fraction            # hiperperiodo: mínimo común múltiplo de los periodos


def crear_red(relojes: Iterable[Reloj], elementos: Iterable[Elemento], entradas: Iterable[str],
              conexiones: Iterable[tuple[str, str]]) -> RedSTA:
    rel = {}
    for r in relojes:
        if r.nombre in rel:
            raise _bad(f"reloj repetido «{r.nombre}»")
        rel[r.nombre] = r
    if not rel:
        raise _bad("hace falta al menos un reloj")
    hiper = _mcm([r.periodo for r in rel.values()])
    for r in rel.values():
        if hiper / r.periodo > MAX_INSTANCIAS:
            raise _bad(f"el hiperperiodo ({texto(hiper)}) contiene más de {MAX_INSTANCIAS} "
                       f"periodos de {r.nombre}: no se analiza")
    els = {}
    for e in elementos:
        if e.nombre in els:
            raise _bad(f"elemento repetido «{e.nombre}»")
        if e.tipo != "comb" and e.reloj not in rel:
            raise _bad(f"{e.nombre}: reloj desconocido «{e.reloj}»")
        els[e.nombre] = e
    ent = tuple(map(str, entradas))
    nombres = list(rel) + list(els) + list(ent)
    if len(set(nombres)) != len(nombres):
        raise _bad("nombres repetidos entre relojes, elementos y entradas")
    preds: dict = {n: [] for n in els}
    for o, d in conexiones:
        if o not in els and o not in ent:
            raise _bad(f"origen desconocido «{o}»")
        if d not in els:
            raise _bad(f"destino desconocido «{d}» (tiene que ser un elemento)")
        if o in els and els[o].tipo == "sal":
            raise _bad(f"«{o}» es una salida externa: no alimenta a nada")
        if els[d].tipo == "ent":
            raise _bad(f"«{d}» es una entrada externa: no se le conecta nada")
        preds[d].append(o)
    for n, ps in preds.items():
        if not ps and els[n].tipo != "ent":
            raise _bad(f"«{n}» no tiene ninguna entrada conectada")
    combs = [n for n, e in els.items() if e.tipo == "comb"]
    grado = {n: sum(1 for p in preds[n] if p in els and els[p].tipo == "comb") for n in combs}
    sucs: dict = {n: [] for n in combs}
    for n in combs:
        for p in preds[n]:
            if p in els and els[p].tipo == "comb":
                sucs[p].append(n)
    listos = [n for n in combs if grado[n] == 0]
    orden = []
    while listos:
        n = listos.pop(0)
        orden.append(n)
        for s in sucs[n]:
            grado[s] -= 1
            if grado[s] == 0:
                listos.append(s)
    if len(orden) != len(combs):
        raise _bad("bucle combinacional (sin elemento secuencial) entre: "
                   + ", ".join(sorted(set(combs) - set(orden))))
    return RedSTA(rel, els, ent, {k: tuple(v) for k, v in preds.items()}, tuple(orden),
                  next(iter(rel.values())).periodo, hiper)


def ventana(red: RedSTA, nombre: str, escala: Fraction = Fraction(1)) -> tuple[Fraction, Fraction]:
    """(apertura, cierre) de la primera ventana del elemento secuencial (cierre ≥ apertura;
    puede pasar del periodo de su reloj). ``escala`` multiplica las fases y los periodos."""
    e = red.elementos[nombre]
    r = red.relojes[e.reloj]
    T, s, b = r.periodo * escala, r.subida * escala, r.bajada * escala
    if e.tipo in _FLANCO:
        t = s if e.modo == "asc" else b
        return t, t
    o, c = (s, b) if e.modo == "alto" else (b, s)
    return o, c if c > o else c + T


def caminos(red: RedSTA) -> dict:
    """destino secuencial → {origen secuencial: (S, L)} (más corto por tcd, más largo por tpd)
    a través de la lógica combinacional; las entradas externas no cuentan."""
    els = red.elementos
    lleg: dict = {}

    def de(o):
        if o in red.entradas:
            return {}
        if els[o].tipo != "comb":
            return {o: (Fraction(0), Fraction(0))}
        return lleg[o]

    def juntar(ps, extra_s, extra_l):
        out: dict = {}
        for p in ps:
            for f, (s, l) in de(p).items():
                s2, l2 = s + extra_s, l + extra_l
                if f in out:
                    out[f] = (min(out[f][0], s2), max(out[f][1], l2))
                else:
                    out[f] = (s2, l2)
        return out

    for n in red.orden:
        lleg[n] = juntar(red.preds[n], els[n].tcd, els[n].tpd)
    return {d: juntar(red.preds[d], 0, 0) for d, e in els.items() if e.tipo != "comb"}


def periodo_de(red: RedSTA, nombre: str, escala: Fraction = Fraction(1)) -> Fraction:
    return red.relojes[red.elementos[nombre].reloj].periodo * escala


def instancias(red: RedSTA, nombre: str) -> int:
    """Ventanas del elemento en un hiperperiodo."""
    return int(red.hiper / red.relojes[red.elementos[nombre].reloj].periodo)


def captura(red: RedSTA, i: str, m: int, j: str, escala: Fraction = Fraction(1)):
    """Qué ventana de ``j`` captura el dato lanzado por la ventana ``m`` de ``i``: la del
    primer cierre de ``j`` estrictamente posterior a la apertura. Devuelve
    (lanzamiento, n, k, cierre, cierre_anterior): ventana n de j desplazada k hiperperiodos."""
    oi = ventana(red, i, escala)[0] + m * periodo_de(red, i, escala)
    cj = ventana(red, j, escala)[1]
    Tj = periodo_de(red, j, escala)
    ell = floor((oi - cj) / Tj) + 1
    N = instancias(red, j)
    return oi, ell % N, ell // N, cj + ell * Tj, cj + (ell - 1) * Tj


@dataclass
class Par:
    origen: str
    destino: str
    k: int                     # cierres de j (de su periodo) tras el periodo base de i
    holgura: Fraction          # la peor de todas las ventanas del hiperperiodo
    lanzamiento: Fraction = Fraction(0)   # de la ventana con la peor holgura
    cierre: Fraction = Fraction(0)        # cierre contra el que se mira
    ventana_origen: int = 0               # m: ventana de i en el hiperperiodo
    ventana_destino: int = 0              # n: ventana de j que captura


@dataclass
class InformeSTA:
    periodo: Fraction
    converge: bool
    setup: list = field(default_factory=list)       # Par (holgura de setup)
    hold: list = field(default_factory=list)        # Par (holgura de hold)
    llegada: dict = field(default_factory=dict)     # elemento → llegada tardía, 1.ª ventana
    salida: dict = field(default_factory=dict)      # elemento → Q tardía, 1.ª ventana
    prestamo: dict = field(default_factory=dict)    # latch → préstamo (el mayor)
    salidas: dict = field(default_factory=dict)     # (elemento, ventana) → Q tardía
    setup_ventanas: list = field(default_factory=list)   # Par por (i, m) → (j, n)
    hold_ventanas: list = field(default_factory=list)
    hiper: Fraction = Fraction(0)
    motivo: str = ""

    @property
    def cumple(self) -> bool:
        return (self.converge and all(p.holgura >= 0 for p in self.setup)
                and all(p.holgura >= 0 for p in self.hold))


def analizar(red: RedSTA, escala: Fraction = Fraction(1)) -> InformeSTA:
    """Setup, hold y préstamo con fases y periodos escalados por ``escala`` (1 = como se
    dieron), sobre todas las ventanas de un hiperperiodo."""
    els = red.elementos
    H = red.hiper * escala
    seq = [n for n, e in els.items() if e.tipo != "comb"]
    nodos = [(j, n) for j in seq for n in range(instancias(red, j))]
    abre = {(j, n): ventana(red, j, escala)[0] + n * periodo_de(red, j, escala)
            for j, n in nodos}
    cam = caminos(red)
    # quién llega a cada ventana: (j, n) → [(i, m, L, S, k, cierre, cierre_anterior)]
    entra: dict = {nd: [] for nd in nodos}
    for j in seq:
        for i, (S, L) in cam[j].items():
            for m in range(instancias(red, i)):
                _o, n, k, c, c0 = captura(red, i, m, j, escala)
                entra[(j, n)].append((i, m, L, S, k, c, c0))
    Q = {nd: abre[nd] + els[nd[0]].tpd for nd in nodos}
    A: dict = {}
    converge = False
    for _ in range(len(nodos) + 2):
        A = {nd: (max(Q[(i, m)] + L - k * H for i, m, L, _S, k, _c, _c0 in entra[nd])
                  if entra[nd] else None) for nd in nodos}
        nuevo = {}
        for nd in nodos:
            e = els[nd[0]]
            q = abre[nd] + e.tpd
            if e.tipo == "latch" and A[nd] is not None:
                q = max(q, A[nd] + e.tpdq)
            nuevo[nd] = q
        if nuevo == Q:
            converge = True
            break
        Q = nuevo
    inf = InformeSTA(red.periodo * escala, converge, llegada={j: A.get((j, 0)) for j in seq},
                     salida={j: Q[(j, 0)] for j in seq}, salidas=dict(Q), hiper=H)
    if not converge:
        inf.motivo = ("no hay solución: un bucle de latches transparentes es más lento que los "
                      "periodos que recorre (las llegadas crecen sin límite)")
        return inf
    peor_s: dict = {}
    peor_h: dict = {}
    for (j, n), lista in entra.items():
        e = els[j]
        for i, m, L, S, k, c, c0 in lista:
            ei = els[i]
            hs = c - e.ts - (Q[(i, m)] + L)
            q = abre[(i, m)] + (min(ei.tcd, ei.tcdq) if ei.tipo == "latch" else ei.tcd)
            hh = q + S - (c0 + e.th)
            # cierres de j tras su primera ventana (con periodos iguales hay una sola
            # ventana por hiperperiodo y coincide con la k de siempre)
            ks = int((c - ventana(red, j, escala)[1]) / periodo_de(red, j, escala))
            ps_ = Par(i, j, ks, hs, abre[(i, m)], c, m, n)
            ph_ = Par(i, j, ks, hh, abre[(i, m)], c0, m, n)
            inf.setup_ventanas.append(ps_)
            inf.hold_ventanas.append(ph_)
            if (i, j) not in peor_s or hs < peor_s[(i, j)].holgura:
                peor_s[(i, j)] = ps_
            if (i, j) not in peor_h or hh < peor_h[(i, j)].holgura:
                peor_h[(i, j)] = ph_
    orden = [(i, j) for j in seq for i in cam[j]]
    inf.setup = [peor_s[p] for p in orden]
    inf.hold = [peor_h[p] for p in orden]
    for j in seq:
        if els[j].tipo == "latch":
            inf.prestamo[j] = max((max(Fraction(0), A[(j, n)] - abre[(j, n)])
                                   for n in range(instancias(red, j)) if A[(j, n)] is not None),
                                  default=Fraction(0))
    malos = [p for p in inf.setup if p.holgura < 0] + [p for p in inf.hold if p.holgura < 0]
    inf.motivo = "se cumple" if not malos else "fallan: " + ", ".join(
        f"{p.origen}→{p.destino}" for p in malos)
    return inf


def mas_simple(lo: Fraction, hi: Fraction) -> Fraction:
    """La fracción de menor denominador en (lo, hi] (fracciones continuas); 0 ≤ lo < hi."""
    if lo < 0 or hi <= lo:
        raise _bad("intervalo no válido")
    return _abierto_cerrado(Fraction(lo), Fraction(hi))


def _abierto_cerrado(lo: Fraction, hi: Fraction) -> Fraction:      # (lo, hi]
    f = floor(lo)
    if f + 1 <= hi:
        return Fraction(f + 1)
    return f + 1 / _cerrado_abierto(1 / (hi - f), 1 / (lo - f) if lo > f else None)


def _cerrado_abierto(lo: Fraction, hi: Fraction | None) -> Fraction:   # [lo, hi), hi None = ∞
    n = ceil(lo)
    if hi is None or n < hi:
        return Fraction(n)
    f = floor(lo)
    return f + 1 / _abierto_cerrado(1 / (hi - f), 1 / (lo - f))


def periodo_minimo(red: RedSTA, precision="0.001") -> tuple[Fraction, Fraction] | None:
    """Intervalo (lo, hi] del periodo mínimo escalando las fases (fracciones de T fijas):
    ``hi`` cumple y ``lo`` no (comprobados exactamente), con hi − lo ≤ ``precision``.
    El valor más sencillo del intervalo (:func:`mas_simple`) suele ser el exacto, pero solo
    se sabe que cumple si se comprueba (:func:`analizar`).
    ``None`` si ni con un periodo muy grande se cumple (p. ej. falla un hold que no depende
    del periodo). Supone viabilidad monótona en T (comprobado en pruebas, no demostrado)."""
    eps = _f(precision, "precisión")
    if eps <= 0:
        raise _bad("precisión: tiene que ser positiva")
    total = sum((e.tpd + abs(e.ts or 0) + abs(e.th or 0) + (e.tpdq or 0)
                 for e in red.elementos.values()), Fraction(0))
    T0 = red.periodo
    # con el periodo escalado, cada hueco positivo entre flancos (apertura de i → cierre de j
    # en setup; cierre anterior de j → apertura de i en hold) crece en proporción: se elige
    # uno en el que el menor hueco ya supera la suma de todos los retardos
    huecos = []
    for j, ps in caminos(red).items():
        for i in ps:
            for m in range(instancias(red, i)):
                o, _n, _k, c, c0 = captura(red, i, m, j)
                huecos += [c - o, o - c0]
    positivos = [h for h in huecos if h > 0]
    hi = T0 * (total + 1) / min(positivos) if positivos else T0
    hi = max(hi, T0)
    if not analizar(red, hi / T0).cumple:
        return None
    lo = Fraction(0)
    while hi - lo > eps:
        mid = (lo + hi) / 2
        if mid > 0 and analizar(red, mid / T0).cumple:
            hi = mid
        else:
            lo = mid
    return lo, hi
