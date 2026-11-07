# SPDX-License-Identifier: MIT
"""CI-2 (§4.7): transitorio con ondas `step` y `pulse`, varios tramos y senoides.

Una onda `step` o `pulse` (trapezoidal de SPICE, de un disparo o periódica) es
**lineal a trozos** en t. Cada tramo del usuario se parte en los quiebres de
todas sus ondas (`t0` del escalón; `td + n·T + {0, tr, tr + w, tr + w + tf}`
del pulso) y en cada trozo la fuente es `V₀ + k·(t − t₀)`: un escalón más una
rampa, que Laplace transforma en `V₀/s + k/s²` (`laplace_circuito.pendiente`).
Cada trozo se resuelve con `transitorio_general.resuelve_tramo` (N almacenadores,
senoides superpuestas por fasores) y el estado de todos los C y L pasa al
siguiente a 50 cifras.

Así también se cubre **conmutar con fuente alterna**: varios `Tramo` con
senoides, cada uno con su circuito.

**Segundos caminos.** El valor y la pendiente de cada trozo se contrastan con
`mna.transient._wave_value` (el evaluador de ondas de `solve_transient`, que
no parte nada) en dos puntos del trozo; cada trozo, contra el MNA exacto en `s`
real y contra `solve_transient` (TR) con el trozo como un `pulse` de una sola
subida.

**Fuera.** `PWL`, `EXP`, `SFFM`, `AM`; un pulso periódico en un tramo sin
final; más de `SEGMENTOS_MAX` trozos.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio_general import (
    SEGMENTOS_MAX, _D, _TerminoDe, almacenadores, contrasta_numerico,
    estado_inicial, resuelve_tramo,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity, parse_unit

__all__ = ["ONDAS_A_TROZOS", "a_tramos", "hay_ondas", "quiebres"]

#: las ondas que se parten en trozos lineales
ONDAS_A_TROZOS = ("step", "pulse")


def _tipo_onda(c) -> str | None:
    w = (c.parameters or {}).get("wave")
    if w is None:
        return None
    return str(w.get("type", "")).lower()


def hay_ondas(tramos, tipos=None) -> bool:
    """¿Alguna fuente de algún tramo lleva una onda de `tipos`?

    Sin `tipos`, cualquier onda que no sea `dc` (también las que no se cubren,
    para que `_parte` las rechace con su nombre en vez de tomarlas como DC).
    """
    for tr in tramos:
        for c in tr.circuito.components:
            t = _tipo_onda(c)
            if t is None:
                continue
            if (t != "dc") if tipos is None else (t in tipos):
                return True
    return False


def _spec(c) -> dict:
    """La onda normalizada a unidades base, con la validación de `solve_transient`."""
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.transient import _validate_wave
    try:
        return _validate_wave(c)
    except InvalidCircuitError as exc:
        raise EntradaInvalida(str(exc)) from exc


def quiebres(spec: dict, a: Decimal, b: Decimal | None, ref: str) -> list:
    """Los instantes de `(a, b)` en que la onda cambia de trozo lineal."""
    with con_precision():
        if spec["type"] == "step":
            puntos = [spec["t0"]]
        else:
            td, per = spec["td"], spec["period"]
            tr, w, tf = spec["tr"], spec["width"], spec["tf"]
            offs = [Decimal(0), tr, tr + w, tr + w + tf]
            if per == 0:
                puntos = [td + o for o in offs]
            else:
                if b is None:
                    raise EntradaInvalida(
                        f"{ref}: un pulso periódico en un tramo sin final cambia "
                        f"siempre; da t_fin")
                offs = sorted({o for o in offs if o < per})
                n = max(0, int(((a - td) / per).to_integral_value(rounding="ROUND_FLOOR")))
                puntos = []
                while td + n * per < b:
                    puntos.extend(td + n * per + o for o in offs)
                    n += 1
                    if len(puntos) > 4 * SEGMENTOS_MAX:
                        raise EntradaInvalida(
                            f"{ref}: más de {SEGMENTOS_MAX} trozos en el tramo")
    return sorted({p for p in puntos if p > a and (b is None or p < b)})


def _trozo(spec: dict, a: Decimal, b: Decimal | None) -> tuple:
    """`(V₀, k)`: la onda vale `V₀ + k·(t − a)` en todo `[a, b)`."""
    with con_precision():
        m = (a + b) / 2 if b is not None else a + 1 + abs(a)
        if spec["type"] == "step":
            return (spec["v1"] if m < spec["t0"] else spec["v2"]), Decimal(0)
        v1, v2, td, per = spec["v1"], spec["v2"], spec["td"], spec["period"]
        tr, w, tf = spec["tr"], spec["width"], spec["tf"]
        if m < td:
            return v1, Decimal(0)
        cs = td
        if per > 0:
            cs = td + per * ((m - td) / per).to_integral_value(rounding="ROUND_FLOOR")
        span = m - cs
        if span < tr:
            k = (v2 - v1) / tr
            return v1 + k * (a - cs), k
        if span < tr + w:
            return v2, Decimal(0)
        if span < tr + w + tf:
            k = -(v2 - v1) / tf
            return v2 + k * (a - cs - tr - w), k
        return v1, Decimal(0)


def _contrasta_trozo(c, spec, a, b, v0, k) -> None:
    """El trozo contra `_wave_value` (el evaluador de `solve_transient`)."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.transient import _wave_value
    with con_precision():
        largo = (b - a) if b is not None else Decimal(1) + abs(a)
        for f in (Decimal(1) / 4, Decimal(3) / 4):
            t = a + largo * f
            esperado = _wave_value(spec, Decimal(c.value.to_base()), t, make_context())
            mio = v0 + k * (t - a)
            escala = max(Decimal(1), abs(esperado))
            if abs(mio - esperado) > Decimal("1e-40") * escala:
                raise InvarianteRota(
                    f"{c.ref}: el trozo [{a}, {b}) da {mio} en t = {t} y la onda "
                    f"vale {esperado}: la partición no se usa")


def trocea(circuito: Circuit, a: Decimal, b: Decimal | None) -> Circuit:
    """El circuito con cada `step`/`pulse` cambiada por su trozo `V₀ + k·(t − a)`."""
    out = Circuit(f"{circuito.name}@[{a},{'∞' if b is None else b})")
    for c in circuito.components:
        if _tipo_onda(c) not in ONDAS_A_TROZOS:
            out.add(c)
            continue
        spec = _spec(c)
        v0, k = _trozo(spec, a, b)
        _contrasta_trozo(c, spec, a, b, v0, k)
        params = {x: y for x, y in (c.parameters or {}).items() if x != "wave"}
        if k:
            params["rampa"] = (Fraction(k), Fraction(a))
        unidad = parse_unit("V" if c.type.upper() == "V" else "A")
        out.add(Component(c.ref, c.type, Quantity(v0, unidad), dict(c.pins), params,
                          dict(c.metadata or {})))
    out.nets.update(circuito.nets)
    return out


def _parte(tramos, traza: Traza) -> list:
    from academic_core.domain.circuits.circuits.transitorio import Tramo
    out = []
    for i, tr in enumerate(tramos):
        for c in tr.circuito.components:
            tipo = _tipo_onda(c)
            if tipo not in (None, "dc", "sine") + ONDAS_A_TROZOS:
                raise UnsupportedElementError(
                    f"{c.ref}: onda {tipo!r} fuera de alcance (dc, sine, step, pulse)")
        a = _D(tr.t_ini)
        b = None if tr.t_fin is None else _D(tr.t_fin)
        cortes = set()
        for c in tr.circuito.components:
            if _tipo_onda(c) in ONDAS_A_TROZOS:
                cortes.update(quiebres(_spec(c), a, b, c.ref))
        cortes = sorted(cortes)
        bordes = [a] + cortes + [b]
        for x, y in zip(bordes, bordes[1:]):
            out.append(Tramo(trocea(tr.circuito, x, y), Fraction(x),
                             None if y is None else Fraction(y)))
            if len(out) > SEGMENTOS_MAX:
                raise EntradaInvalida(f"más de {SEGMENTOS_MAX} trozos: acorta t_fin")
        if cortes:
            traza.anade("ASSUME", "TRANSITORIO",
                        f"tramo {i}: {len(cortes)} quiebre(s) de step/pulse",
                        despues=", ".join(f"{float(t):.6g}" for t in cortes[:12])
                        + (" …" if len(cortes) > 12 else ""),
                        motivo="la onda es lineal a trozos: en cada trozo, escalón "
                               "V₀/s más rampa k/s²")
    return out


def a_tramos(tramos, ref: str, estado, traza: Traza | None = None,
             modelos: dict | None = None, verifica: bool = True):
    """Transitorio con fuentes dc, sine, step y pulse en uno o varios tramos.

    Con `modelos` (diodos) cada trozo va a `con_diodos_orden_n`; sin ellos, a
    la cadena lineal de abajo. Devuelve una `SolucionTransitorio`.
    """
    traza = Traza() if traza is None else traza
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    for i in range(1, len(tramos)):
        if tramos[i].t_ini != tramos[i - 1].t_fin:
            raise EntradaInvalida(f"hueco o solape entre tramos en t = {tramos[i].t_ini}")
    trozos = _parte(tramos, traza)
    if modelos:
        from academic_core.domain.circuits.circuits.transitorio_general import (
            con_diodos_orden_n,
        )
        return con_diodos_orden_n(trozos, ref, modelos, estado, traza)
    return _lineal(trozos, ref, estado, traza, verifica)


def _duracion(resp, senos: list) -> Decimal:
    """Cuánto contrastar un trozo sin final: unas constantes lentas o periodos."""
    periodo = 1 / max(float(w) for w in senos) * 6.283185307179586 if senos else 0.0
    lento = 1 / resp.sigma if resp.sigma else 0.0
    rapido = 1 / max(resp.polos) if resp.polos else 1.0
    if senos:
        dur = max(3 * periodo, min(5 * lento, 40 * periodo))
    else:
        dur = 5 * lento if lento else 50 * rapido
    return Decimal(repr(dur))


def _lineal(trozos, ref: str, estado, traza: Traza, verifica: bool):
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )
    ref = ref.upper()
    todos: dict = {}
    for tr in trozos:
        for r, v in almacenadores(tr.circuito).items():
            if r in todos and todos[r][:2] != v[:2]:
                raise EntradaInvalida(f"{r} cambia de tipo o de valor entre tramos")
            todos[r] = v
    if ref not in todos:
        raise EntradaInvalida(f"no hay ningún {ref} (C o L)")
    x = estado_inicial(estado, todos, ref, traza)
    tipo = todos[ref][0]
    traza.anade("CLASSIFY", "TRANSITORIO",
                f"{len(todos)} almacenador(es), {len(trozos)} trozo(s) lineal(es)",
                motivo="cada trozo por Laplace (escalón + rampa) y fasores; el estado "
                       "de todos los C y L pasa al siguiente a 50 cifras")
    resueltos: list = []
    sol = SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", resueltos, None,
                              True, almacenadores=len(todos))
    for i, tr in enumerate(trozos):
        alm = almacenadores(tr.circuito)
        if ref not in alm:
            raise EntradaInvalida(f"{ref} no está en el trozo {i}")
        for r, v in x.items():
            if r not in alm and todos[r][0] == "L" and v != 0:
                raise EntradaInvalida(f"{r} sale del circuito en el trozo {i} con i = {v} A")
        t = _D(tr.t_ini)
        t1 = None if tr.t_fin is None else _D(tr.t_fin)
        ini = {r: x[r] for r in alm}
        etiqueta = f"trozo {i} [{float(t):.6g}, {'∞' if t1 is None else f'{float(t1):.6g}'})"
        est, _ = resuelve_tramo(tr.circuito, t, ini, [], traza, etiqueta)
        resp = est[sorted(alm).index(ref)]
        resueltos.append(TramoResuelto(
            t, t1, None, None, resp.evalua(t), None, f"x(t) = {resp.formula}",
            terminos=(_TerminoDe(resp, t),), exacto=False, iniciales=dict(ini)))
        if verifica:
            fin = t1 if t1 is not None else t + _duracion(resp, [w for w, _a, _b in resp.senos])
            if not contrasta_numerico(tr.circuito, t, fin, ini, ref, sol.evalua, traza,
                                      etiqueta):
                traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: sin contraste numérico",
                            motivo="solve_transient no arranca con estas ic (lazo de C o "
                                   "corte de L); queda el contraste en s")
        if t1 is not None:
            # los que no están en el trozo conservan su estado (C desconectado)
            x.update({r: Fraction(e.evalua(t1)) for r, e in zip(sorted(alm), est)})
    return sol
