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

- **Latch de pulso** (``latch(..., pulso=w)``): se abre en su flanco y se cierra w después. El
  pulso no se estira con el periodo. Es lo que hace un biestable, pero dejando pasar el dato
  mientras dura: el dato que sale al abrirse un pulso lo captura **la primera ventana que se
  abre después**, no el mismo pulso, y el hold se mira contra el cierre de la ventana de antes.
  Un latch normal abierto a la vez que otro sí deja pasar el dato en esa misma ventana. El
  periodo no puede ser menor que w.

Con un solo reloj y todos los biestables de subida coincide con :mod:`temporizacion` (es la
prueba diferencial). :func:`periodo_exacto` escala T conservando las fases como
**fracciones** del periodo y da el intervalo exacto de periodos que cumplen (mínimo y, si lo
hay, máximo), sin suponer monotonía: la viabilidad es convexa en la escala (demostración en
el comentario de esa sección) y los extremos se hallan por Newton en aritmética racional.

Además de la peor holgura de cada par, el informe da la de **cada ventana** (``setup_ventanas``,
``hold_ventanas``): con periodos distintos un par puede cumplir en unas ventanas y no en otras.

**Incertidumbre de reloj** (``crear_red(..., incertidumbre=u)``, como
``set_clock_uncertainty``): cada holgura de setup y de hold entre elementos distintos pierde u.
Un desfase concreto por elemento se modela moviendo las fases.

Alcance de lo que se demuestra (comentarios de las secciones de abajo):

- **Variación de los retardos**: si cada retardo real está en [tcd, tpd] (y, en los latches,
  en [tcdq, tpdq]) y cada reloj llega dentro de la incertidumbre u respecto a los demás, toda
  llegada real está entre la temprana y la tardía del modelo, así que holguras ≥ 0 del
  modelo implican que en el circuito ningún dato cambia dentro de la ventana de setup/hold de
  ninguna captura. Es una cota **conservadora**, no exacta (los caminos falsos cuentan).
- **No incluye la metaestabilidad**: el análisis da condiciones *suficientes* para que no la
  haya entre elementos de la red; cuando una holgura es negativa (o el dato viene de otro
  dominio sin restricción) no dice qué pasa. La probabilidad de fallo de un sincronizador la
  estima :mod:`metaestabilidad` (MTBF, un modelo estadístico).
  :func:`puntos_de_metaestabilidad` dice **dónde** no hay garantía: los elementos que
  capturan una entrada sin restricción, y si tienen la forma de un sincronizador de dos
  etapas.
- Tampoco: fases que se muevan entre sí con el periodo (se escalan juntas), retardos que
  dependan de la carga, del flanco o de la temperatura más allá del rango dado, y relojes
  con jitter distinto de ciclo a ciclo más allá de u.

Límites: fases fijas entre relojes (todos arrancan alineados como se dan), retardos de latch
D→Q y C→Q iguales para subida y bajada.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from math import ceil, floor, gcd

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

#: textos del análisis con fases (DL-13 corte 20): nombres y tiempos como campos
TEXTOS = {
    "sta.e.exacto": "{que}: usa un número exacto (texto, entero, Decimal o fracción), no {x}",
    "sta.e.no_numero": "{que}: «{x}» no es un número",
    "sta.e.negativo": "{que} no puede ser negativo",
    "sta.que.periodo": "periodo de {n}",
    "sta.que.subida": "subida de {n}",
    "sta.que.bajada": "bajada de {n}",
    "sta.que.tcd": "tcd de {n}",
    "sta.que.tpd": "tpd de {n}",
    "sta.que.ts": "ts de {n}",
    "sta.que.th": "th de {n}",
    "sta.que.tcdq": "tcdq de {n}",
    "sta.que.tpdq": "tpdq de {n}",
    "sta.que.min": "retardo mínimo de {n}",
    "sta.que.max": "retardo máximo de {n}",
    "sta.que.incertidumbre": "incertidumbre",
    "sta.que.precision": "precisión",
    "sta.e.periodo_positivo": "periodo de {n}: tiene que ser positivo",
    "sta.e.fases": "{n}: subida y bajada distintas y dentro de [0, periodo)",
    "sta.e.flanco": "{n}: flanco asc o desc",
    "sta.e.tcd_tpd": "{n}: tcd > tpd",
    "sta.e.nivel": "{n}: transparente con el reloj alto o bajo",
    "sta.que.pulso": "pulso de {n}",
    "sta.e.pulso_corto": "{n}: el pulso tiene que durar algo",
    "sta.e.pulso_largo": "{n}: el pulso ({w}) dura más que el periodo de su reloj ({t})",
    "sta.pulso_largo": "el pulso dura más que el periodo: {lista}",
    "sta.e.tcd_tpd_latch": "{n}: un tcd mayor que su tpd",
    "sta.e.min_max": "{n}: retardo mínimo mayor que el máximo",
    "sta.e.reloj_repetido": "reloj repetido «{n}»",
    "sta.e.sin_reloj": "hace falta al menos un reloj",
    "sta.e.hiperperiodo": ("el hiperperiodo ({h}) contiene más de {max} periodos de {n}: no se "
                           "analiza"),
    "sta.e.elemento_repetido": "elemento repetido «{n}»",
    "sta.e.reloj_desconocido": "{n}: reloj desconocido «{r}»",
    "sta.e.nombres": "nombres repetidos entre relojes, elementos y entradas",
    "sta.e.origen": "origen desconocido «{o}»",
    "sta.e.destino": "destino desconocido «{d}» (tiene que ser un elemento)",
    "sta.e.salida_ext": "«{o}» es una salida externa: no alimenta a nada",
    "sta.e.entrada_ext": "«{d}» es una entrada externa: no se le conecta nada",
    "sta.e.sin_entrada": "«{n}» no tiene ninguna entrada conectada",
    "sta.e.bucle": "bucle combinacional (sin elemento secuencial) entre: {lista}",
    "sta.no_converge": ("no hay solución: un bucle de latches transparentes es más lento que los "
                        "periodos que recorre (las llegadas crecen sin límite)"),
    "sta.se_cumple": "se cumple",
    "sta.fallan": "fallan: {lista}",
    "sta.e.intervalo": "intervalo no válido",
    "sta.e.precision": "precisión: tiene que ser positiva",
    "sta.e.ciclo": "periodo exacto: no se encontró el ciclo que no converge (error interno)",
    "sta.e.peso": "periodo exacto: ciclo sin peso positivo (error interno)",
    "sta.e.iteraciones": "periodo exacto: demasiadas iteraciones (no concluye)",
    "sta.e.incoherencia": ("periodo exacto: incoherencia (cumple en un punto y en ningún otro por "
                           "arriba); error interno"),
    "sta.e.incoherencia_sup": "periodo exacto: incoherencia en el extremo superior (error interno)",
    "sta.e.minimo": "periodo exacto: el mínimo no se confirma con analizar (error interno)",
    "sta.e.maximo": "periodo exacto: el máximo no se confirma con analizar (error interno)",
}
registrar(TEXTOS)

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
    return con_detalle(ValidationError(f"INVALID_TIMING: {msg}"), msg)


def _f(x, que: str, negativo: bool = False) -> Fraction:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal, Fraction)):
        raise _bad(_m("sta.e.exacto", que=que, x=_campo(x, repr)))
    try:
        v = x if isinstance(x, Fraction) else (
            Fraction(x) if isinstance(x, (int, Decimal)) else Fraction(str(x).strip()))
    except Exception:  # noqa: BLE001 - texto no numérico
        raise _bad(_m("sta.e.no_numero", que=que, x=_campo(x))) from None
    if v < 0 and not negativo:
        raise _bad(_m("sta.e.negativo", que=que))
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


def _tt(v: Fraction):
    """Un tiempo como campo: el número si su texto es el de :func:`texto`, si no ese texto."""
    from academic_core.domain.digital.mensajes import campo
    return campo(v, texto)


def _q(que: str, nombre) -> str:
    """«tcd de R1» y compañía (qué dato está mal), como ``Mensaje``."""
    return _m(f"sta.que.{que}", n=_campo(nombre))


@dataclass(frozen=True)
class Reloj:
    nombre: str
    periodo: Fraction
    subida: Fraction
    bajada: Fraction


def reloj(nombre, periodo, subida, bajada) -> Reloj:
    t = _f(periodo, _m("sta.que.periodo", n=_campo(nombre)))
    s = _f(subida, _m("sta.que.subida", n=_campo(nombre)))
    b = _f(bajada, _m("sta.que.bajada", n=_campo(nombre)))
    if t <= 0:
        raise _bad(_m("sta.e.periodo_positivo", n=_campo(nombre)))
    if not (0 <= s < t and 0 <= b < t) or s == b:
        raise _bad(_m("sta.e.fases", n=_campo(nombre)))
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
    pulso: Fraction | None = None    # latch de pulso: cuánto está abierto, sea cual sea el periodo


def ff(nombre, tcd, tpd, ts, th, reloj, flanco="asc") -> Elemento:
    if flanco not in ("asc", "desc"):
        raise _bad(_m("sta.e.flanco", n=_campo(nombre)))
    e = Elemento(str(nombre), "ff", _f(tcd, _q("tcd", nombre)), _f(tpd, _q("tpd", nombre)),
                 _f(ts, _q("ts", nombre)), _f(th, _q("th", nombre), True), str(reloj), flanco)
    if e.tcd > e.tpd:
        raise _bad(_m("sta.e.tcd_tpd", n=_campo(nombre)))
    return e


def latch(nombre, tcd, tpd, tcdq, tpdq, ts, th, reloj, nivel="alto",
          pulso=None) -> Elemento:
    """``pulso``: si se da, el latch se abre donde se abriría (subida con «alto», bajada con
    «bajo») y se cierra ese tiempo después, no en el otro flanco."""
    if nivel not in ("alto", "bajo"):
        raise _bad(_m("sta.e.nivel", n=_campo(nombre)))
    e = Elemento(str(nombre), "latch", _f(tcd, _q("tcd", nombre)), _f(tpd, _q("tpd", nombre)),
                 _f(ts, _q("ts", nombre)), _f(th, _q("th", nombre), True), str(reloj), nivel,
                 _f(tcdq, _q("tcdq", nombre)), _f(tpdq, _q("tpdq", nombre)),
                 None if pulso is None else _f(pulso, _q("pulso", nombre)))
    if e.pulso == 0:
        raise _bad(_m("sta.e.pulso_corto", n=_campo(nombre)))
    if e.tcd > e.tpd or e.tcdq > e.tpdq:
        raise _bad(_m("sta.e.tcd_tpd_latch", n=_campo(nombre)))
    return e


def entrada_ext(nombre, reloj, minimo, maximo, flanco="asc") -> Elemento:
    """Entrada externa que cambia entre ``minimo`` y ``maximo`` después de un flanco de
    ``reloj`` (``set_input_delay -min/-max``)."""
    if flanco not in ("asc", "desc"):
        raise _bad(_m("sta.e.flanco", n=_campo(nombre)))
    e = Elemento(str(nombre), "ent", _f(minimo, _q("min", nombre)),
                 _f(maximo, _q("max", nombre)), reloj=str(reloj), modo=flanco)
    if e.tcd > e.tpd:
        raise _bad(_m("sta.e.min_max", n=_campo(nombre)))
    return e


def salida_ext(nombre, reloj, maximo, minimo=0, flanco="asc") -> Elemento:
    """Salida externa capturada en un flanco de ``reloj`` por un circuito que necesita el
    dato ``maximo`` antes del flanco y estable hasta ``minimo`` antes de él
    (``set_output_delay -max/-min``; los dos pueden ser negativos)."""
    if flanco not in ("asc", "desc"):
        raise _bad(_m("sta.e.flanco", n=_campo(nombre)))
    mx = _f(maximo, _q("max", nombre), True)
    mn = _f(minimo, _q("min", nombre), True)
    if mn > mx:
        raise _bad(_m("sta.e.min_max", n=_campo(nombre)))
    return Elemento(str(nombre), "sal", Fraction(0), Fraction(0), mx, -mn, str(reloj), flanco)


def comb(nombre, tcd, tpd) -> Elemento:
    e = Elemento(str(nombre), "comb", _f(tcd, _q("tcd", nombre)), _f(tpd, _q("tpd", nombre)))
    if e.tcd > e.tpd:
        raise _bad(_m("sta.e.tcd_tpd", n=_campo(nombre)))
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
    incertidumbre: Fraction = Fraction(0)   # desfase/incertidumbre de reloj (ver crear_red)


def crear_red(relojes: Iterable[Reloj], elementos: Iterable[Elemento], entradas: Iterable[str],
              conexiones: Iterable[tuple[str, str]], incertidumbre=0) -> RedSTA:
    """``incertidumbre`` ≥ 0 (como ``set_clock_uncertainty``): cada comprobación de setup y
    de hold entre dos elementos **distintos** pierde esa holgura (sus relojes pueden llegar
    hasta ese tiempo antes o después uno del otro; de un elemento a sí mismo, no: es el mismo
    flanco). No cambia la propagación ni el préstamo de los latches."""
    u = _f(incertidumbre, _m("sta.que.incertidumbre"))
    rel = {}
    for r in relojes:
        if r.nombre in rel:
            raise _bad(_m("sta.e.reloj_repetido", n=r.nombre))
        rel[r.nombre] = r
    if not rel:
        raise _bad(_m("sta.e.sin_reloj"))
    hiper = _mcm([r.periodo for r in rel.values()])
    for r in rel.values():
        if hiper / r.periodo > MAX_INSTANCIAS:
            raise _bad(_m("sta.e.hiperperiodo", h=_tt(hiper), max=MAX_INSTANCIAS, n=r.nombre))
    els = {}
    for e in elementos:
        if e.nombre in els:
            raise _bad(_m("sta.e.elemento_repetido", n=e.nombre))
        if e.tipo != "comb" and e.reloj not in rel:
            raise _bad(_m("sta.e.reloj_desconocido", n=e.nombre, r=_campo(e.reloj)))
        if e.pulso is not None and e.pulso > rel[e.reloj].periodo:
            raise _bad(_m("sta.e.pulso_largo", n=_campo(e.nombre), w=_tt(e.pulso),
                          t=_tt(rel[e.reloj].periodo)))
        els[e.nombre] = e
    ent = tuple(map(str, entradas))
    nombres = list(rel) + list(els) + list(ent)
    if len(set(nombres)) != len(nombres):
        raise _bad(_m("sta.e.nombres"))
    preds: dict = {n: [] for n in els}
    for o, d in conexiones:
        if o not in els and o not in ent:
            raise _bad(_m("sta.e.origen", o=_campo(o)))
        if d not in els:
            raise _bad(_m("sta.e.destino", d=_campo(d)))
        if o in els and els[o].tipo == "sal":
            raise _bad(_m("sta.e.salida_ext", o=_campo(o)))
        if els[d].tipo == "ent":
            raise _bad(_m("sta.e.entrada_ext", d=_campo(d)))
        preds[d].append(o)
    for n, ps in preds.items():
        if not ps and els[n].tipo != "ent":
            raise _bad(_m("sta.e.sin_entrada", n=_campo(n)))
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
        raise _bad(_m("sta.e.bucle", lista=", ".join(sorted(set(combs) - set(orden)))))
    return RedSTA(rel, els, ent, {k: tuple(v) for k, v in preds.items()}, tuple(orden),
                  next(iter(rel.values())).periodo, hiper, u)


def ventana(red: RedSTA, nombre: str, escala: Fraction = Fraction(1)) -> tuple[Fraction, Fraction]:
    """(apertura, cierre) de la primera ventana del elemento secuencial (cierre ≥ apertura;
    puede pasar del periodo de su reloj). ``escala`` multiplica las fases y los periodos, pero
    no lo que dura un pulso."""
    e = red.elementos[nombre]
    r = red.relojes[e.reloj]
    T, s, b = r.periodo * escala, r.subida * escala, r.bajada * escala
    if e.tipo in _FLANCO:
        t = s if e.modo == "asc" else b
        return t, t
    o, c = (s, b) if e.modo == "alto" else (b, s)
    if e.pulso is not None:
        return o, o + e.pulso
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


@dataclass(frozen=True)
class PuntoMetaestable:
    """Un elemento secuencial que captura una entrada **sin restricción** (asíncrona para el
    análisis): ahí el setup/hold no se puede garantizar y puede haber metaestabilidad.
    ``sincronizador``: el elemento la recibe **directamente** (sin lógica) y alimenta
    directamente a un biestable del mismo reloj y flanco (segunda etapa), que es la
    estructura de un sincronizador de dos etapas; su fiabilidad la estima el MTBF
    (:mod:`metaestabilidad`), no este análisis."""
    elemento: str
    entradas: tuple
    directa: bool
    sincronizador: bool


def puntos_de_metaestabilidad(red: RedSTA) -> list[PuntoMetaestable]:
    """Elementos secuenciales (biestables y latches) a los que llega, directamente o por
    lógica combinacional, alguna entrada sin restricción. Es una lista de **dónde** el
    análisis de tiempos no da garantías; no estima probabilidades."""
    els = red.elementos
    alcanza: dict = {}

    def entradas_de(o):
        if o in red.entradas:
            return {o}
        if els[o].tipo != "comb":
            return set()
        return alcanza[o]

    for n in red.orden:
        alcanza[n] = set().union(*(entradas_de(p) for p in red.preds[n]))
    sale: dict = {}
    for d, ps in red.preds.items():
        for o in ps:
            sale.setdefault(o, []).append(d)
    out = []
    for j, e in els.items():
        if e.tipo not in ("ff", "latch"):
            continue
        ent = set().union(*(entradas_de(p) for p in red.preds[j]))
        if not ent:
            continue
        directa = all(p in red.entradas for p in red.preds[j])
        segunda = any(els[d].tipo == "ff" and els[d].reloj == e.reloj
                      and els[d].modo == e.modo and red.preds[d] == (j,)
                      for d in sale.get(j, []))
        # un latch nunca es primera etapa: su modo (alto/bajo) no es el de un biestable
        out.append(PuntoMetaestable(j, tuple(sorted(ent)), directa, directa and segunda))
    return out


def resolucion_disponible(red: RedSTA, primera: str,
                          escala: Fraction = Fraction(1)) -> Fraction | None:
    """Tiempo de resolución que la red deja a la **primera etapa** ``primera`` de un
    sincronizador (ver :func:`puntos_de_metaestabilidad`): el periodo de su reloj menos su tpd,
    el ts de la segunda etapa y la incertidumbre de reloj, t_r = T − tpd₁ − ts₂ − u (el peor
    de sus segundas etapas). Las dos etapas tienen el mismo reloj y flanco y no hay lógica
    entre ellas. ``None`` si ``primera`` no es la primera etapa de un sincronizador; 0 si no
    queda tiempo. Es la t_r que pide el modelo del MTBF (``seq.metaestabilidad``). ``escala``
    multiplica el periodo, como en :func:`analizar`."""
    pm = next((p for p in puntos_de_metaestabilidad(red) if p.elemento == primera), None)
    if pm is None or not pm.sincronizador:
        return None
    e = red.elementos[primera]
    segundas = [d for d, ps in red.preds.items() if ps == (primera,)
                and red.elementos[d].tipo == "ff" and red.elementos[d].reloj == e.reloj
                and red.elementos[d].modo == e.modo]
    T = red.relojes[e.reloj].periodo * Fraction(escala)
    return max(Fraction(0), min(T - e.tpd - red.elementos[d].ts - red.incertidumbre
                                for d in segundas))


def periodo_de(red: RedSTA, nombre: str, escala: Fraction = Fraction(1)) -> Fraction:
    return red.relojes[red.elementos[nombre].reloj].periodo * escala


def instancias(red: RedSTA, nombre: str) -> int:
    """Ventanas del elemento en un hiperperiodo."""
    return int(red.hiper / red.relojes[red.elementos[nombre].reloj].periodo)


def captura(red: RedSTA, i: str, m: int, j: str, escala: Fraction = Fraction(1)):
    """Qué ventana de ``j`` captura el dato lanzado por la ventana ``m`` de ``i``: la del
    primer cierre de ``j`` estrictamente posterior a la apertura; si ``j`` es un latch de
    pulso, la primera que se abre estrictamente después. Devuelve
    (lanzamiento, n, k, cierre, cierre_anterior): ventana n de j desplazada k hiperperiodos."""
    oi = ventana(red, i, escala)[0] + m * periodo_de(red, i, escala)
    oj, cj = ventana(red, j, escala)
    Tj = periodo_de(red, j, escala)
    ell = floor((oi - (cj if red.elementos[j].pulso is None else oj)) / Tj) + 1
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
    pulsos_largos: tuple = ()  # latches de pulso que no caben en el periodo

    @property
    def cumple(self) -> bool:
        return self.cumple_setup and all(p.holgura >= 0 for p in self.hold)

    @property
    def cumple_setup(self) -> bool:
        """Solo el lado del setup (y la convergencia de los latches), sin mirar el hold."""
        return (self.converge and not self.pulsos_largos
                and all(p.holgura >= 0 for p in self.setup))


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
                     salida={j: Q[(j, 0)] for j in seq}, salidas=dict(Q), hiper=H,
                     pulsos_largos=tuple(j for j in seq if els[j].pulso is not None
                                         and els[j].pulso > periodo_de(red, j, escala)))
    if not converge:
        inf.motivo = _m("sta.no_converge")
        return inf
    peor_s: dict = {}
    peor_h: dict = {}
    for (j, n), lista in entra.items():
        e = els[j]
        for i, m, L, S, k, c, c0 in lista:
            ei = els[i]
            u = red.incertidumbre if i != j else 0
            hs = c - e.ts - (Q[(i, m)] + L) - u
            q = abre[(i, m)] + (min(ei.tcd, ei.tcdq) if ei.tipo == "latch" else ei.tcd)
            hh = q + S - (c0 + e.th) - u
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
    inf.motivo = _m("sta.se_cumple") if not malos else _m("sta.fallan", lista=", ".join(
        f"{p.origen}→{p.destino}" for p in malos))
    if inf.pulsos_largos:
        inf.motivo = _m("sta.pulso_largo", lista=", ".join(inf.pulsos_largos))
    return inf


def mas_simple(lo: Fraction, hi: Fraction) -> Fraction:
    """La fracción de menor denominador en (lo, hi] (fracciones continuas); 0 ≤ lo < hi."""
    if lo < 0 or hi <= lo:
        raise _bad(_m("sta.e.intervalo"))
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
    """Intervalo (lo, hi] con ``hi`` el periodo mínimo **exacto** (:func:`periodo_exacto`) y
    lo = máx(0, hi − ``precision``), que no cumple. ``None`` si ningún periodo cumple.

    Hasta 2026-12-04 era una bisección con el supuesto de viabilidad monótona en T, que no
    siempre vale (con una salida externa de máximo negativo puede haber periodo máximo) y que
    entonces respondía «no hay periodo» aunque lo hubiera. Si hay periodo máximo, consúltalo
    en :func:`periodo_exacto`."""
    eps = _f(precision, _m("sta.que.precision"))
    if eps <= 0:
        raise _bad(_m("sta.e.precision"))
    p = periodo_exacto(red)
    if p.vacio:
        return None
    if p.minimo == 0:
        hi = eps if p.maximo is None else min(eps, p.maximo)
        return Fraction(0), hi
    return max(Fraction(0), p.minimo - eps), p.minimo


# --- periodo exacto (sin supuesto de monotonía) -------------------------------------------------
#
# Con la escala s > 0 (fases y periodos multiplicados por s), *qué* ventana captura cada dato
# solo depende del orden de las fases, que no cambia con s. Fijada esa estructura:
#
# - cada apertura y cada cierre es (fase)·s, y la salida tardía de un elemento es el máximo,
#   sobre los recorridos del grafo de ventanas, de funciones a·s + b (a: fase de la apertura
#   de partida menos los hiperperiodos que cruza; b: suma de retardos). Las llegadas convergen
#   si y solo si ningún ciclo tiene peso positivo, y el peso de un ciclo es G·s + D;
# - cada holgura de setup es mínimo de funciones lineales (cierre − ts − recorrido − L) y
#   cada holgura de hold es lineal ((apertura − cierre anterior)·s + tcd + S − th).
#
# Así que «cumple» es la conjunción de desigualdades a·s + b ≥ 0 (una por recorrido, por
# holgura y por ciclo). La intersección de semirrectas es un **intervalo**: la viabilidad no
# es en general monótona (puede haber un periodo máximo), pero sí convexa. La función
# g(s) = mínimo de todas esas rectas es cóncava a trozos, y g(s) ≥ 0 es «cumple».
#
# La incertidumbre de reloj u es una constante: resta u al término independiente de las
# rectas de setup y de hold entre elementos distintos, así que todo lo anterior sigue valiendo.
#
# Variación de los retardos (lo que el modelo garantiza del circuito): por inducción sobre el
# orden de los sucesos, si cada retardo real de un elemento o bloque está en [tcd, tpd] y las
# llegadas reales a sus entradas están entre las tempranas y las tardías del modelo, su salida
# real también lo está, porque la salida es una función monótona (suma, máximo, mínimo) de
# las llegadas y del retardo. Para un latch la salida tardía es máx(apertura + tpd,
# llegada + tpdq) y la temprana apertura + mín(tcd, tcdq): las dos cotas son monótonas en sus
# argumentos. Con la incertidumbre, cada captura real está a ±u de la del modelo respecto al
# lanzamiento, que es lo que se resta. Así que holgura ≥ 0 en el modelo ⇒ el dato real llega
# antes del setup y no cambia antes del hold en cada captura. Lo prueba la simulación de
# eventos con retardos distintos de subida y de bajada dentro del rango y, desde la quinta
# tanda, con un retardo sorteado **en cada suceso** (``Simulador(..., retardo_de=...)``)
# (``tests/test_dl8b_sta_robustez.py``): es una muestra, el argumento es este párrafo.
#
# Corolario: si todo ts ≥ 0 (solo una salida externa con máximo negativo lo rompe), cada
# recta tiene término independiente b ≤ 0 (setup: −ts − u − retardos; ciclo: −retardos) o
# pendiente ≥ 0 (hold: la apertura que lanza nunca es anterior al cierre anterior que mira);
# una recta a·s + b con b ≤ 0 y a < 0 es negativa en todo s > 0. Entonces cada desigualdad
# vale en un [x, ∞) o en ninguna parte, y la viabilidad sí es monótona (no hay máximo).
#
# Latches de pulso: el cierre es (apertura)·s + w, con w fijo, así que las rectas siguen siendo
# rectas (w va al término independiente) y qué ventana captura sigue sin depender de s, porque
# para ellos se decide con las aperturas. Se añade la recta T·s − w ≥ 0. El corolario también
# vale: en sus rectas la pendiente es ≥ 0 (la captura se abre después de lanzar, y la ventana
# de antes se abrió antes o a la vez).
#
# :func:`periodo_exacto` busca los extremos con el método de Newton sobre g: en un punto que
# no cumple toma la recta activa (la que da el mínimo, o la de un ciclo positivo) y salta a su
# raíz. Como esa recta acota g por encima en todo s, la raíz nunca pasa del extremo; como la
# recta usada es positiva desde su raíz, no se vuelve a usar; las rectas activas salen de un
# conjunto finito (recorridos simples, ciclos simples), así que termina, y en el extremo exacto
# (aritmética racional). Para arrancar se evalúa en s → 0⁺ y en s → ∞ comparando las rectas
# lexicográficamente ((b, a) y (a, b)).

_EPS, _INF_S = "eps", "inf"


def _clave(linea, s):
    a, b = linea
    if s == _EPS:
        return (b, a)
    if s == _INF_S:
        return (a, b)
    return a * s + b


def _estructura(red: RedSTA):
    els = red.elementos
    seq = [n for n, e in els.items() if e.tipo != "comb"]
    nodos = [(j, n) for j in seq for n in range(instancias(red, j))]
    abre = {(j, n): ventana(red, j)[0] + n * periodo_de(red, j) for j, n in nodos}
    cam = caminos(red)
    entra: dict = {nd: [] for nd in nodos}
    for j in seq:
        for i, (S, L) in cam[j].items():
            for m in range(instancias(red, i)):
                _o, n, k, c, c0 = captura(red, i, m, j)
                w = els[j].pulso or Fraction(0)
                entra[(j, n)].append((i, m, L, S, k, (c - w, w), (c0 - w, w)))
    return nodos, abre, entra


def _evaluar(red: RedSTA, est, s, solo_setup: bool = False):
    """(cumple, recta): con ``cumple`` False, una recta a·s + b que acota g por encima y es
    negativa en ``s``; con True, la recta que da el mínimo de g en ``s`` (≥ 0)."""
    els = red.elementos
    nodos, abre, entra = est
    H = red.hiper
    Q = {nd: (abre[nd], els[nd[0]].tpd) for nd in nodos}
    rondas: list = []
    converge = False
    cambiados: list = []
    for _ in range(len(nodos) + 2):
        nuevo, npred = {}, {}
        for nd in nodos:
            e = els[nd[0]]
            mejor, de = (abre[nd], e.tpd), None
            if e.tipo == "latch":
                for i, m, L, _S, k, _c, _c0 in entra[nd]:
                    qa, qb = Q[(i, m)]
                    cand = (qa - k * H, qb + L + e.tpdq)
                    if _clave(cand, s) > _clave(mejor, s):
                        mejor, de = cand, ((i, m), (-k * H, L + e.tpdq))
            nuevo[nd], npred[nd] = mejor, de
        cambiados = [nd for nd in nodos if _clave(nuevo[nd], s) != _clave(Q[nd], s)]
        Q = nuevo
        rondas.append(npred)
        if not cambiados:
            converge = True
            break
    if not converge:
        # Un nodo que aún crece en la última ronda debe su valor a un recorrido con tantos arcos
        # como rondas: más que nodos, así que repite alguno. Quitar un ciclo de peso ≤ 0 daría
        # el mismo valor o más con menos arcos, y habría salido antes: todo ciclo de ese
        # recorrido pesa > 0. Por eso se vuelve atrás ronda a ronda y no con los últimos
        # predecesores, que con empates pueden formar otro ciclo de peso 0.
        nd = cambiados[0]
        visto, arcos, ciclo = {nd: 0}, [], []
        for pred in reversed(rondas):
            if pred[nd] is None:
                break
            nd, arco = pred[nd]
            arcos.append(arco)
            if nd in visto:
                ciclo = arcos[visto[nd]:]
                break
            visto[nd] = len(arcos)
        if not ciclo:
            raise _bad(_m("sta.e.ciclo"))
        G = sum((p[0] for p in ciclo), Fraction(0))
        D = sum((p[1] for p in ciclo), Fraction(0))
        if not _clave((G, D), s) > _clave((Fraction(0), Fraction(0)), s):
            raise _bad(_m("sta.e.peso"))
        return False, (-G, -D)
    peor = None
    for j in {n for n, _k in nodos if els[n].pulso is not None}:
        linea = (periodo_de(red, j), -els[j].pulso)
        if peor is None or _clave(linea, s) < _clave(peor, s):
            peor = linea
    for (j, _n), lista in entra.items():
        e = els[j]
        for i, m, L, S, _k, c, c0 in lista:
            ei = els[i]
            qa, qb = Q[(i, m)]
            u = red.incertidumbre if i != j else 0
            rectas = [(c[0] - qa, c[1] - e.ts - qb - L - u)]
            if not solo_setup:
                rectas.append((abre[(i, m)] - c0[0], -c0[1] + (min(ei.tcd, ei.tcdq) if ei.tipo == "latch"
                                                   else ei.tcd) + S - e.th - u))
            for linea in rectas:
                if peor is None or _clave(linea, s) < _clave(peor, s):
                    peor = linea
    if peor is None:
        return True, None
    return _clave(peor, s) >= _clave((Fraction(0), Fraction(0)), s), peor


@dataclass
class Periodos:
    """Periodos del reloj de referencia con los que se cumple (fases como fracciones del
    periodo). ``vacio``: ninguno. ``minimo`` = 0: cualquier periodo positivo pequeño vale (no
    hay mínimo positivo). ``maximo`` None: sin límite superior."""
    vacio: bool
    minimo: Fraction | None = None
    maximo: Fraction | None = None
    iteraciones: int = 0


_MAX_NEWTON = 100_000


def periodo_exacto(red: RedSTA, solo_setup: bool = False) -> Periodos:
    """Intervalo **exacto** [mínimo, máximo] de periodos que cumplen (ver el comentario de la
    sección: la viabilidad es convexa en la escala, no necesariamente monótona). Se comprueba
    cada extremo con :func:`analizar` antes de devolverlo (falla cerrado si no cuadra).

    Con ``solo_setup``, sin las rectas de hold: los periodos que cumplen el setup (y la
    convergencia de los latches), como preguntan muchos ejercicios con desfase de reloj. Es
    un subconjunto de las mismas rectas, así que sigue siendo un intervalo exacto."""
    est = _estructura(red)
    it = 0

    def newton(s, hacia_arriba):
        nonlocal it
        while True:
            it += 1
            if it > _MAX_NEWTON:
                raise _bad(_m("sta.e.iteraciones"))
            ok, (a, b) = _evaluar(red, est, s, solo_setup)
            if ok:
                return s
            if (a <= 0) if hacia_arriba else (a >= 0):
                return None
            s = Fraction(-b, 1) / a

    ok0, linea0 = _evaluar(red, est, _EPS, solo_setup)
    if ok0:
        lo = Fraction(0)
    else:
        a, b = linea0
        lo = newton(-b / a, True) if a > 0 else None
    if lo is None:
        return Periodos(True, iteraciones=it)
    okI, lineaI = _evaluar(red, est, _INF_S, solo_setup)
    if okI:
        hi = None
    else:
        a, b = lineaI
        if a >= 0:
            raise _bad(_m("sta.e.incoherencia"))
        hi = newton(-b / a, False)
        if hi is None or hi < lo:
            raise _bad(_m("sta.e.incoherencia_sup"))
    # comprobación independiente con analizar en los extremos y justo fuera
    T0 = red.periodo
    def vale(x):
        inf = analizar(red, x)
        return inf.cumple_setup if solo_setup else inf.cumple

    if lo > 0 and (not vale(lo) or vale(lo * (1 - Fraction(1, 10**9)))):
        raise _bad(_m("sta.e.minimo"))
    if hi is not None and (not vale(hi) or vale(hi * (1 + Fraction(1, 10**9)))):
        raise _bad(_m("sta.e.maximo"))
    return Periodos(False, lo * T0, None if hi is None else hi * T0, it)
