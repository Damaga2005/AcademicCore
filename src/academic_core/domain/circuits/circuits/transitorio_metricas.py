# SPDX-License-Identifier: MIT
"""Métricas de una `SolucionTransitorio` ya resuelta (2026-11-30).

* :func:`extremo`: el máximo (o mínimo, o |x| máximo) de x(t) en todos los tramos y el
  instante en que se alcanza.
* :func:`energia_almacenada`: ½·C·v² + ½·L·i² de cada almacenador para un estado dado.
* :func:`balance_energia`: la energía almacenada al empezar y al final, y lo que
  disipa la red entre medias si no hay fuentes independientes.

Son lecturas de la solución del motor, no otro modelo del circuito.

Hipótesis declaradas y casos que se rehúsan:

- **extremo** muestrea cada tramo. En un tramo finito usa su duración; en el último
  tramo, que no tiene final, va hasta 40 veces la constante de decaimiento más lenta
  (el decaimiento de cada término está en el motor). Después afina con una sección
  áurea alrededor de la mejor muestra. Si el último tramo no decae (oscila sin
  pérdidas, ciclo límite o tiene senoides), no hay horizonte y se rehúsa. Un extremo
  más estrecho que la rejilla de muestreo podría pasar inadvertido: la rejilla se
  ajusta a la frecuencia más alta del tramo (al menos 16 muestras por periodo y
  400 por tramo).
- **balance_energia** exige que el circuito no tenga fuentes independientes con valor
  distinto de cero. Entonces lo disipado entre t = 0 y ∞ es E(0) − E(∞). E(∞) sale del
  régimen DC del último tramo (`transitorio_orden_n.permanente_de_todos` sobre su
  equivalente lineal). Si el último tramo no decae, se rehúsa. Con diodos que no son
  IDEAL, parte de la energía va a su Vγ y a su Rs: se da el total y se avisa de que
  no es solo la de las resistencias.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.pasos import Traza

_MUESTRAS_MIN = 400
_MUESTRAS_MAX = 20000
_POR_PERIODO = 16
_HORIZONTE_TAUS = 40


@dataclass(frozen=True)
class Extremo:
    valor: Decimal        # x en el extremo
    t: Decimal            # instante (s)
    tramo: int            # índice del tramo
    en_frontera: bool     # True si cae en el inicio o el fin de un tramo


@dataclass(frozen=True)
class BalanceEnergia:
    inicial: dict         # ref → J al empezar
    final: dict           # ref → J en t → ∞
    e_inicial: Fraction
    e_final: Fraction
    disipada: Fraction    # e_inicial − e_final (red sin fuentes)
    solo_resistencias: bool   # False si hay diodos con Vγ o Rs que también absorben
    aviso: str


def _respuestas(tramo) -> list:
    return [getattr(t, "resp", None) for t in tramo.terminos]


def _decae(tramo) -> bool:
    """True si x(t) del tramo tiende a un valor fijo (sin oscilar para siempre)."""
    if tramo.tau is not None:
        return tramo.tau > 0
    resps = _respuestas(tramo)
    if not resps or any(r is None for r in resps):
        return False
    return all(r.decaen and not r.senos and r.sigma for r in resps)


def _escalas(tramo) -> tuple:
    """(decaimiento más lento σ > 0 o None, frecuencia más alta |p| o None) del tramo."""
    if tramo.tau is not None:
        return (Fraction(1) / tramo.tau if tramo.tau > 0 else None), None
    sig, rap = None, None
    for r in _respuestas(tramo):
        if r is None:
            continue
        if r.sigma:
            sig = r.sigma if sig is None else min(sig, r.sigma)
        for modulo in r.polos:
            m = float(modulo)
            rap = m if rap is None else max(rap, m)
        for w, _pr, _pi in r.senos:
            rap = float(w) if rap is None else max(rap, float(w))
    return sig, rap


def _ventana(sol, i: int) -> tuple:
    tr = sol.tramos[i]
    ini = Decimal(tr.t_ini.numerator) / Decimal(tr.t_ini.denominator) if isinstance(tr.t_ini, Fraction) else Decimal(tr.t_ini)
    if tr.t_fin is not None:
        fin = (Decimal(tr.t_fin.numerator) / Decimal(tr.t_fin.denominator)
               if isinstance(tr.t_fin, Fraction) else Decimal(tr.t_fin))
        return ini, fin
    if not _decae(tr):
        raise EntradaInvalida("el último tramo no decae (oscila sin pérdidas, ciclo límite o "
                              "senoides): x(t) no tiene un extremo en un horizonte finito")
    sig, _ = _escalas(tr)
    if not sig:
        raise EntradaInvalida("el último tramo no da su decaimiento: no hay horizonte")
    return ini, ini + Decimal(_HORIZONTE_TAUS) / Decimal(str(float(sig)))


def extremo(sol, cual: str = "max") -> Extremo:
    """Extremo global de x(t) en la solución: ``cual`` = "max", "min" o "abs" (|x| máximo).

    Muestreo por tramo más sección áurea alrededor de la mejor muestra; ver el
    docstring del módulo para el horizonte y el tamaño de la rejilla."""
    if cual not in ("max", "min", "abs"):
        raise EntradaInvalida(f"cual = {cual!r}: «max», «min» o «abs»")
    signo = {"max": 1, "min": -1}.get(cual)

    def f(t: Decimal) -> Decimal:
        x = sol.evalua(t)
        return abs(x) if signo is None else signo * x

    mejor = None
    with con_precision():
        for i, tr in enumerate(sol.tramos):
            ini, fin = _ventana(sol, i)
            dur = fin - ini
            if dur <= 0:
                continue
            _, rap = _escalas(tr)
            n = _MUESTRAS_MIN
            if rap:
                n = max(n, int(float(dur) * rap / 6.283185307179586 * _POR_PERIODO) + 1)
            if n > _MUESTRAS_MAX:
                raise EntradaInvalida(f"el tramo {i} necesitaría {n} muestras (> {_MUESTRAS_MAX}): "
                                      f"demasiados periodos para buscar el extremo")
            ts = [ini + dur * k / n for k in range(n + 1)]
            # el fin de un tramo se evalúa justo antes (en t_fin el siguiente tramo manda)
            vals = [f(t) for t in ts]
            k = max(range(len(vals)), key=lambda j: vals[j])
            if 0 < k < n:
                a, b = ts[k - 1], ts[k + 1]
                g = (Decimal(5).sqrt() - 1) / 2
                c, d = b - g * (b - a), a + g * (b - a)
                fc, fd = f(c), f(d)
                for _ in range(200):
                    if fc > fd:
                        b, d, fd = d, c, fc
                        c = b - g * (b - a)
                        fc = f(c)
                    else:
                        a, c, fc = c, d, fd
                        d = a + g * (b - a)
                        fd = f(d)
                    if b - a <= abs(ts[k]) * Decimal("1e-40") + Decimal("1e-60"):
                        break
                t_op = (a + b) / 2
                cand = (f(t_op), t_op, i, False)
            else:
                cand = (vals[k], ts[k], i, True)
            if mejor is None or cand[0] > mejor[0]:
                mejor = cand
    if mejor is None:
        raise EntradaInvalida("la solución no tiene tramos con duración")
    _, t, i, frontera = mejor
    return Extremo(sol.evalua(t), t, i, frontera)


def energia_almacenada(circuito: Circuit, estado: dict) -> dict:
    """``ref → ½·C·v² o ½·L·i²`` (J, exacto) para cada C y L de ``circuito`` con
    ``estado`` (``ref → v_C`` o ``i_L``); falta un almacenador → ``EntradaInvalida``."""
    from academic_core.domain.circuits.circuits.transitorio_orden_n import almacenadores
    est = {str(k).upper(): Fraction(v) for k, v in estado.items()}
    out = {}
    for ref, (_tipo, valor, _pins) in almacenadores(circuito).items():
        if ref not in est:
            raise EntradaInvalida(f"falta el estado de {ref}")
        out[ref] = valor * est[ref] ** 2 / 2
    return out


def _fuentes_activas(circuito: Circuit) -> list:
    activas = []
    for c in circuito.components:
        if c.type.upper() in ("V", "I"):
            if c.value is None or Decimal(c.value.value) != 0 or getattr(c, "params", None):
                activas.append(c.ref)
    return activas


def balance_energia(circuito: Circuit, sol, modelos: dict | None = None,
                    traza: Traza | None = None) -> BalanceEnergia:
    """Energía almacenada al empezar y al final y lo que disipa la red (sin fuentes).

    ``circuito`` es el del último tramo (y el del primero: sin fuentes no hay
    conmutaciones de fuentes, solo de diodos). ``modelos``: los de los diodos."""
    from academic_core.domain.circuits.circuits.tramos import _equivalente
    from academic_core.domain.circuits.circuits.transitorio_orden_n import permanente_de_todos
    traza = Traza() if traza is None else traza
    activas = _fuentes_activas(circuito)
    if activas:
        raise EntradaInvalida(f"hay fuentes independientes ({', '.join(activas)}): la energía que "
                              f"entregan no se cuenta en este balance")
    if not sol.tramos:
        raise EntradaInvalida("la solución no tiene tramos")
    primero, ultimo = sol.tramos[0], sol.tramos[-1]
    if ultimo.t_fin is not None:
        raise EntradaInvalida("la solución acaba en un instante finito: no llega a t → ∞")
    if not _decae(ultimo):
        raise EntradaInvalida("el último tramo no decae: la energía no llega a un valor final")
    inicial_x = dict(primero.iniciales)
    if not inicial_x:
        inicial_x = {sol.elemento.upper(): Fraction(primero.x0)}
    e0 = energia_almacenada(circuito, inicial_x)
    modelos = {k.upper(): v for k, v in (modelos or {}).items()}
    diodos = [c.ref.upper() for c in circuito.components if c.type.upper() == "D"]
    if diodos and not modelos:
        raise EntradaInvalida("el circuito tiene diodos: da sus modelos")
    equiv = circuito
    if diodos:
        equiv, _ = _equivalente(circuito, modelos, {r: ultimo.estados.get(r, "OFF") for r in diodos})
    final_x = permanente_de_todos(equiv, traza)
    e_inf = energia_almacenada(circuito, final_x)
    # el x(t) del motor en el horizonte debe acercarse al régimen que se toma como final
    ref = sol.elemento.upper()
    if ref in final_x:
        _, t_h = _ventana(sol, len(sol.tramos) - 1)
        x_h = Fraction(sol.evalua(t_h))
        escala = max([abs(Fraction(tr.x0)) for tr in sol.tramos] + [abs(final_x[ref]), Fraction(1, 10 ** 30)])
        if abs(x_h - final_x[ref]) > escala * Fraction(1, 10 ** 9):
            raise EntradaInvalida(f"{ref}: x(t) en el horizonte ({float(x_h)}) no se acerca al régimen "
                                  f"DC ({float(final_x[ref])}): el balance no se puede cerrar")
    ei, ef = sum(e0.values(), Fraction(0)), sum(e_inf.values(), Fraction(0))
    no_ideales = [r for r in diodos if modelos.get(r) is not None and modelos[r].kind != "IDEAL"]
    aviso = ("" if not no_ideales else
             f"los diodos {', '.join(no_ideales)} no son ideales: parte de la energía va a su Vγ/Rs")
    traza.anade("SOLVE", "ENERGIA", "E(0) − E(∞) = energía disipada (red sin fuentes)",
                despues=f"E(0) = {float(ei)} J, E(∞) = {float(ef)} J",
                motivo="sin fuentes independientes, lo que pierden los almacenadores lo disipa la red")
    return BalanceEnergia(e0, e_inf, ei, ef, ei - ef, not no_ideales, aviso)


__all__ = ["Extremo", "BalanceEnergia", "extremo", "energia_almacenada", "balance_energia"]
