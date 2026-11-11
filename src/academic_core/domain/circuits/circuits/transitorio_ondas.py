# SPDX-License-Identifier: MIT
"""CI-2 (§4.7): transitorio con ondas `step`, `pulse`, `pwl`, `exp` y `sffm`.

Las ondas `step`, `pulse` (trapezoidal de SPICE, de un disparo o periódica),
`pwl` y `exp` son **suaves a trozos** en t. Cada tramo del usuario se parte en
los quiebres de todas ellas (`t0`; `td + n·T + {0, tr, tr + w, tr + w + tf}`;
los puntos del PWL; `td1` y `td2`) y en cada trozo la fuente es
`V₀ + k·(t − t₀) + Σ A·e^{−α(t − t₀)}`, que Laplace transforma en
`V₀/s + k/s² + Σ A/(s + α)` (`laplace_circuito.pendiente` y `exponenciales`).
Cada trozo se resuelve con `transitorio_general.resuelve_tramo` (N
almacenadores, senoides y SFFM superpuestos por fasores; el SFFM por su serie
de Bessel truncada con cota) y el estado de todos los C y L pasa al siguiente a
50 cifras. Varios `Tramo` con senoides son la conmutación con fuente alterna.
Un tramo con pulsos periódicos sin final (o con muchos periodos) va por
`transitorio_periodico`, sin tope de trozos.

**Segundos caminos.** Cada trozo se contrasta con `mna.transient._wave_value`
(el evaluador de ondas de `solve_transient`, que no parte nada) en dos puntos;
cada trozo, contra el MNA exacto en `s` real y contra `solve_transient` (TR),
con la rampa como un `pulse` de una sola subida y cada exponencial como una
fuente `exp` nativa más.

**Fuera.** Las ondas de SPICE no listadas. Desde el 2026-11-09 el PWL admite `r`
(SPICE `r=`): desde el último punto repite `[r, t_n]`; en un tramo con final se
parte en las repeticiones y en uno sin final va por `transitorio_periodico`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio_general import (
    PASOS_POR_PERIODO, _D, _TerminoDe, almacenadores, contrasta_numerico,
    estado_inicial, resuelve_tramo, ventana_senoidal,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity, parse_unit

__all__ = ["ONDAS_A_TROZOS", "a_tramos", "hay_ondas", "quiebres"]

#: las ondas que se parten en trozos lineales
ONDAS_A_TROZOS = ("step", "pulse", "pwl", "exp")
#: las que se superponen sin partir (fasores; el SFFM, por su serie de Bessel)
ONDAS_OSCILANTES = ("sine", "sffm", "am")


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
    """Los instantes de `(a, b)` en que la onda cambia de trozo."""
    with con_precision():
        tipo = spec["type"]
        if tipo == "step":
            puntos = [spec["t0"]]
        elif tipo == "pwl":
            puntos = [t for t, _v in spec["points"]]
            r = spec.get("r")
            if r is not None:
                # repetición de [r, t_n] con periodo P = t_n − r (2026-11-09)
                if b is None:
                    raise EntradaInvalida(
                        f"{ref}: un PWL que se repite (r) en un tramo sin final no se "
                        f"parte en trozos (lo resuelve `periodico`)")
                tn = puntos[-1]
                per = tn - r
                offs = [p - r for p in puntos if p >= r]
                n = max(0, int(((a - tn) / per).to_integral_value(rounding="ROUND_FLOOR")))
                while tn + n * per < b:
                    puntos.extend(tn + n * per + o for o in offs)
                    n += 1
        elif tipo == "exp":
            puntos = [spec["td1"], spec["td2"]]
        else:
            td, per = spec["td"], spec["period"]
            tr, w, tf = spec["tr"], spec["width"], spec["tf"]
            offs = [Decimal(0), tr, tr + w, tr + w + tf]
            if per == 0:
                puntos = [td + o for o in offs]
            else:
                if b is None:
                    raise EntradaInvalida(
                        f"{ref}: un pulso periódico en un tramo sin final no se parte "
                        f"en trozos (los resuelve `periodico`)")
                offs = sorted({o for o in offs if o < per})
                n = max(0, int(((a - td) / per).to_integral_value(rounding="ROUND_FLOOR")))
                puntos = []
                while td + n * per < b:
                    puntos.extend(td + n * per + o for o in offs)
                    n += 1
    return sorted({p for p in puntos if p > a and (b is None or p < b)})


def ultimo_quiebre(spec: dict) -> Decimal | None:
    """A partir de cuándo la onda es constante (None si no lo es nunca)."""
    tipo = spec["type"]
    if tipo == "step":
        return spec["t0"]
    if tipo == "pwl":
        return spec["points"][-1][0] if spec.get("r") is None else None
    if tipo == "pulse" and spec["period"] == 0:
        with con_precision():
            return spec["td"] + spec["tr"] + spec["width"] + spec["tf"]
    return None   # exp (decae sin acabar), pulso periódico


def _trozo(spec: dict, a: Decimal, b: Decimal | None) -> tuple:
    """`(V₀, k, ((A, α), ...))`: la onda vale `V₀ + k·(t − a) + Σ A·e^{−α(t − a)}`
    en todo `[a, b)`."""
    cero = Decimal(0)
    with con_precision():
        m = (a + b) / 2 if b is not None else a + 1 + abs(a)
        tipo = spec["type"]
        if tipo == "step":
            return (spec["v1"] if m < spec["t0"] else spec["v2"]), cero, ()
        if tipo == "pwl":
            from academic_core.domain.circuits.mna.transient import pwl_tiempo_base
            pts = spec["points"]
            # con `r`, el trozo se lee en la copia base: m y a se mueven lo mismo
            mb = pwl_tiempo_base(spec, m)
            a, m = mb - (m - a), mb
            if m <= pts[0][0]:
                return pts[0][1], cero, ()
            for (ta, va), (tb, vb) in zip(pts, pts[1:]):
                if m < tb:
                    k = (vb - va) / (tb - ta)
                    return va + k * (a - ta), k, ()
            return pts[-1][1], cero, ()
        if tipo == "exp":
            v1, v2 = spec["v1"], spec["v2"]
            td1, td2, t1, t2 = spec["td1"], spec["td2"], spec["tau1"], spec["tau2"]
            if m < td1:
                return v1, cero, ()
            e1 = ((td1 - a) / t1).exp()
            if m < td2:
                # v2 + (v1 − v2)·e^{−(t − td1)/τ1}
                return v2, cero, (((v1 - v2) * e1, 1 / t1),)
            # v1 + (v2 − v1)·(e^{−(t − td2)/τ2} − e^{−(t − td1)/τ1})
            e2 = ((td2 - a) / t2).exp()
            if t1 == t2:
                return v1, cero, (((v2 - v1) * (e2 - e1), 1 / t1),)
            return v1, cero, ((-(v2 - v1) * e1, 1 / t1), ((v2 - v1) * e2, 1 / t2))
        v1, v2, td, per = spec["v1"], spec["v2"], spec["td"], spec["period"]
        tr, w, tf = spec["tr"], spec["width"], spec["tf"]
        if m < td:
            return v1, cero, ()
        cs = td
        if per > 0:
            cs = td + per * ((m - td) / per).to_integral_value(rounding="ROUND_FLOOR")
        span = m - cs
        if span < tr:
            k = (v2 - v1) / tr
            return v1 + k * (a - cs), k, ()
        if span < tr + w:
            return v2, cero, ()
        if span < tr + w + tf:
            k = -(v2 - v1) / tf
            return v2 + k * (a - cs - tr - w), k, ()
        return v1, cero, ()


def _contrasta_trozo(c, spec, a, b, v0, k, exps) -> None:
    """El trozo contra `_wave_value` (el evaluador de `solve_transient`)."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.transient import _wave_value
    with con_precision():
        largo = (b - a) if b is not None else Decimal(1) + abs(a)
        for f in (Decimal(1) / 4, Decimal(3) / 4):
            t = a + largo * f
            esperado = _wave_value(spec, Decimal(c.value.to_base()), t, make_context())
            mio = v0 + k * (t - a) + sum((A * (-al * (t - a)).exp() for A, al in exps),
                                          Decimal(0))
            escala = max(Decimal(1), abs(esperado), abs(v0))
            if abs(mio - esperado) > Decimal("1e-38") * escala:
                raise InvarianteRota(
                    f"{c.ref}: el trozo [{a}, {b}) da {mio} en t = {t} y la onda "
                    f"vale {esperado}: la partición no se usa")


def trocea(circuito: Circuit, a: Decimal, b: Decimal | None) -> Circuit:
    """El circuito con cada onda a trozos cambiada por su trozo en `[a, b)`."""
    out = Circuit(f"{circuito.name}@[{a},{'∞' if b is None else b})")
    for c in circuito.components:
        if _tipo_onda(c) not in ONDAS_A_TROZOS:
            out.add(c)
            continue
        spec = _spec(c)
        v0, k, exps = _trozo(spec, a, b)
        _contrasta_trozo(c, spec, a, b, v0, k, exps)
        params = {x: y for x, y in (c.parameters or {}).items() if x != "wave"}
        if k:
            params["rampa"] = (Fraction(k), Fraction(a))
        exps = tuple((Fraction(A), Fraction(al)) for A, al in exps if A)
        if exps:
            params["exps"] = (exps, Fraction(a))
        unidad = parse_unit("V" if c.type.upper() == "V" else "A")
        out.add(Component(c.ref, c.type, Quantity(v0, unidad), dict(c.pins), params,
                          dict(c.metadata or {})))
    out.nets.update(circuito.nets)
    return out


def _valida_ondas(tramos) -> None:
    for tr in tramos:
        for c in tr.circuito.components:
            tipo = _tipo_onda(c)
            if tipo not in (None, "dc") + ONDAS_OSCILANTES + ONDAS_A_TROZOS:
                raise UnsupportedElementError(
                    f"{c.ref}: onda {tipo!r} fuera de alcance (dc, sine, sffm, am, step, "
                    f"pulse, pwl, exp)")


def parte_tramo(tr, a: Decimal, b: Decimal | None, traza: Traza, i: int = 0) -> list:
    """`[a, b)` del tramo `tr` partido en trozos (cada uno con su `Tramo`)."""
    from academic_core.domain.circuits.circuits.transitorio import Tramo
    cortes = set()
    for c in tr.circuito.components:
        if _tipo_onda(c) in ONDAS_A_TROZOS:
            cortes.update(quiebres(_spec(c), a, b, c.ref))
    cortes = sorted(cortes)
    bordes = [a] + cortes + [b]
    out = [Tramo(trocea(tr.circuito, x, y), Fraction(x), None if y is None else Fraction(y))
           for x, y in zip(bordes, bordes[1:])]
    if cortes:
        traza.anade("ASSUME", "TRANSITORIO",
                    f"tramo {i}: {len(cortes)} quiebre(s) de step/pulse/pwl/exp",
                    despues=", ".join(f"{float(t):.6g}" for t in cortes[:12])
                    + (" …" if len(cortes) > 12 else ""),
                    motivo="en cada trozo la onda es V₀ + k·(t − t₀) + Σ A·e^{−α(t − t₀)}: "
                           "V₀/s + k/s² + Σ A/(s + α) en s")
    return out


def _parte(tramos, traza: Traza) -> list:
    _valida_ondas(tramos)
    out = []
    for i, tr in enumerate(tramos):
        a = _D(tr.t_ini)
        b = None if tr.t_fin is None else _D(tr.t_fin)
        out.extend(parte_tramo(tr, a, b, traza, i))
    return out


def a_tramos(tramos, ref: str, estado, traza: Traza | None = None,
             modelos: dict | None = None, verifica: bool = True):
    """Transitorio con fuentes dc, sine, sffm, step, pulse, pwl y exp en uno o
    varios tramos.

    Sin diodos, cada tramo va por trozos o, si tiene un pulso periódico con al
    menos `transitorio_periodico.PERIODOS_MIN` periodos (o no tiene final), por
    el mapa de un periodo. Con diodos, por `con_diodos_orden_n`, y un tramo sin
    final con fuentes periódicas, periodo a periodo hasta que se repite.
    """
    from academic_core.domain.circuits.circuits import transitorio_periodico as P
    traza = Traza() if traza is None else traza
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    for i in range(1, len(tramos)):
        if tramos[i].t_ini != tramos[i - 1].t_fin:
            raise EntradaInvalida(f"hueco o solape entre tramos en t = {tramos[i].t_ini}")
    _valida_ondas(tramos)
    if modelos:
        return P.con_diodos(tramos, ref, modelos, estado, traza)
    return _lineal(tramos, ref, estado, traza, verifica)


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


def _todos(circuitos) -> dict:
    todos: dict = {}
    for circ in circuitos:
        for r, v in almacenadores(circ).items():
            if r in todos and todos[r][:2] != v[:2]:
                raise EntradaInvalida(f"{r} cambia de tipo o de valor entre tramos")
            todos[r] = v
    return todos


def _lineal(tramos, ref: str, estado, traza: Traza, verifica: bool):
    from academic_core.domain.circuits.circuits import transitorio_periodico as P
    from academic_core.domain.circuits.circuits.transitorio import SolucionTransitorio
    ref = ref.upper()
    todos = _todos(tr.circuito for tr in tramos)
    if ref not in todos:
        raise EntradaInvalida(f"no hay ningún {ref} (C o L)")
    x = estado_inicial(estado, todos, ref, traza)
    tipo = todos[ref][0]
    traza.anade("CLASSIFY", "TRANSITORIO",
                f"{len(todos)} almacenador(es), {len(tramos)} tramo(s)",
                motivo="cada trozo por Laplace (escalón, rampa y exponenciales) y fasores; "
                       "el estado de todos los C y L pasa al siguiente a 50 cifras")
    sol = SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", [], None,
                              True, almacenadores=len(todos))
    for i, tr in enumerate(tramos):
        a = _D(tr.t_ini)
        b = None if tr.t_fin is None else _D(tr.t_fin)
        try:
            plan = P.plan_periodico(tr.circuito, a, b)
        except P.SinPeriodoComun as exc:
            _superpone(tr, a, exc.refs, x, ref, sol, traza, verifica, i)
            continue
        if plan is None:
            x = cadena(parte_tramo(tr, a, b, traza, i), x, todos, ref, sol, traza, verifica)
            continue
        t_p, periodo, t_rep = plan
        if t_p > a:
            x = cadena(parte_tramo(tr, a, t_p, traza, i), x, todos, ref, sol, traza, verifica)
        x = P.lineal(tr, t_p, periodo, t_rep, x, todos, ref, sol, traza, verifica, i)
        if b is not None and t_rep < b:
            x = cadena(parte_tramo(tr, t_rep, b, traza, i), x, todos, ref, sol, traza,
                       verifica)
    # para quien encadena llamadas (como hace el camino con diodos): el estado de
    # todos los almacenadores al final del último tramo, si tiene final
    if tramos[-1].t_fin is not None:
        sol.estado_final = dict(x)
    return sol


@dataclass
class _TerminoSolucion:
    """Adaptador: una solución entera (en tiempo absoluto) como sumando de un tramo."""

    sol: object
    t_ini: Decimal

    def evalua(self, dt) -> Decimal:
        with con_precision():
            return self.sol.evalua(self.t_ini + _D(dt))


def _solo_fuentes(circuito, vivas: set, nombre: str):
    """Copia con las fuentes V/I que no están en `vivas` a 0 y sin onda (una V a 0
    es un corto; una I a 0, un abierto). Las dependientes no se tocan."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    out = Circuit(f"{circuito.name}-{nombre}")
    for c in circuito.components:
        if c.type.upper() not in ("V", "I") or c.ref.upper() in vivas:
            out.add(c)
            continue
        params = {k: v for k, v in (c.parameters or {}).items()
                  if k not in ("wave", "rampa", "exps")}
        unidad = parse_unit("V" if c.type.upper() == "V" else "A")
        out.add(Component(c.ref, c.type, Quantity(Decimal(0), unidad), dict(c.pins), params,
                          dict(c.metadata or {})))
    out.nets.update(circuito.nets)
    return out


def _superpone(tr, a: Decimal, raras: list, x: dict, ref: str, sol, traza: Traza,
               verifica: bool, i: int) -> None:
    """L6 (2026-11-10, decimonovena tanda): una onda que no se repite (`exp`) junto a
    un pulso o un PWL periódicos en un tramo **sin final**. Antes se rehusaba («no
    se repite(n) nunca junto al periodo»). La red es lineal: x = x_A + x_B con

    * A: las fuentes que no se repiten a 0 y el estado inicial entero → mapa de
      un periodo, como siempre;
    * B: solo las fuentes que no se repiten, desde reposo → cadena de trozos (el
      último, sin final, con la exponencial como A/(s + α)).

    Cada mitad lleva sus propios contrastes; la suma, además, se contrasta con el
    TR sobre la red entera en una ventana (si `verifica`)."""
    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, Tramo, TramoResuelto,
    )
    alm = almacenadores(tr.circuito)
    if ref not in alm:
        raise EntradaInvalida(f"{ref} no está en el tramo {i}")
    vivas_b = {r.upper() for r in raras}
    fuentes = {c.ref.upper() for c in tr.circuito.components if c.type.upper() in ("V", "I")}
    ini = {r: x[r] for r in alm}
    traza.anade("CLASSIFY", "TRANSITORIO",
                f"tramo {i}: superposición de {', '.join(sorted(vivas_b))} (no se repite) "
                f"y el resto (periódico)",
                motivo="red lineal: x = x_A (las periódicas y el estado inicial, por el "
                       "mapa de un periodo) + x_B (la que no se repite, desde reposo)")
    t_ini = Fraction(a)
    from academic_core.domain.circuits.circuits import transitorio_periodico as P
    mitad_b = _solo_fuentes(tr.circuito, vivas_b, "B")
    try:
        plan_b = P.plan_periodico(mitad_b, a, None)
    except P.SinPeriodoComun as exc:
        raise InvarianteRota(f"la mitad B de la superposición aún mezcla fuentes "
                             f"periódicas con las que no se repiten: {exc}") from exc
    if plan_b is not None:
        raise InvarianteRota("la mitad B de la superposición tiene fuentes periódicas")
    sol_a = _lineal([Tramo(_solo_fuentes(tr.circuito, fuentes - vivas_b, "A"), t_ini, None)],
                    ref, EstadoInicial("valores", valores={r: Fraction(v) for r, v in ini.items()}),
                    traza, verifica)
    sol_b = _lineal([Tramo(mitad_b, t_ini, None)],
                    ref, EstadoInicial("valores", valores={r: Fraction(0) for r in alm}),
                    traza, verifica)
    with con_precision():
        x0 = sol_a.evalua(a) + sol_b.evalua(a)
    sol.tramos.append(TramoResuelto(
        a, None, None, None, x0, None,
        "x(t) = x_A(t) + x_B(t) (superposición: periódicas + la que no se repite)",
        terminos=(_TerminoSolucion(sol_a, a), _TerminoSolucion(sol_b, a)), exacto=False,
        iniciales=dict(ini)))
    if verifica:
        # la suma contra el TR de la red ENTERA (las mitades se contrastaron por
        # separado; esto mira la superposición misma). Solo desde t = 0: el gemelo
        # numérico no corre el origen de un pulso o de una exp.
        if a != 0:
            traza.anade("VERIFY", "TRANSITORIO", f"tramo {i}: la suma no se contrasta",
                        motivo="el tramo no empieza en 0 y el numérico no corre el origen "
                               "de estas ondas; quedan los contrastes de cada mitad")
            return
        ventana = _ventana_superposicion(tr.circuito)
        if not contrasta_numerico(tr.circuito, a, a + ventana, ini, ref, sol.evalua, traza,
                                  f"tramo {i} (superposición)", pasos_min=3000):
            traza.anade("VERIFY", "TRANSITORIO", f"tramo {i} (superposición): sin contraste "
                        "numérico", motivo="solve_transient no arranca con estas ic")


def _ventana_superposicion(circuito) -> Decimal:
    """Unos periodos de la onda periódica más lenta (para ver varias repeticiones)."""
    pers = []
    for c in circuito.components:
        t = _tipo_onda(c)
        if t == "pulse":
            sp = _spec(c)
            if sp["period"] > 0:
                pers.append(sp["period"])
        elif t == "pwl":
            sp = _spec(c)
            if sp.get("r") is not None:
                pers.append(sp["points"][-1][0] - sp["r"])
    with con_precision():
        return 3 * max(pers) if pers else Decimal(1)


def cadena(trozos, x: dict, todos: dict, ref: str, sol, traza: Traza,
           verifica: bool) -> dict:
    """Resuelve los trozos uno tras otro (añadiéndolos a `sol`); devuelve el estado final."""
    from academic_core.domain.circuits.circuits.transitorio import TramoResuelto
    x = dict(x)
    for tr in trozos:
        alm = almacenadores(tr.circuito)
        i = len(sol.tramos)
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
        sol.tramos.append(TramoResuelto(
            t, t1, None, None, resp.evalua(t), None, f"x(t) = {resp.formula}",
            terminos=(_TerminoDe(resp, t),), exacto=False, iniciales=dict(ini)))
        if verifica:
            fin = t1 if t1 is not None else t + _duracion(resp, [w for w, _a, _b in resp.senos])
            # 2026-11-10: pasos por periodo de la senoide más rápida; si no caben,
            # se contrasta el principio (antes, 600 pasos para todo: rechazo en falso)
            dur, pasos_min, recortada = ventana_senoidal(resp.senos, fin - t)
            if recortada:
                with con_precision():
                    fin = t + dur
                traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: contraste numérico parcial",
                            motivo=f"con senoides, {PASOS_POR_PERIODO} pasos de TR por "
                                   f"periodo: se contrastan los primeros {float(dur):.3g} s")
            if not contrasta_numerico(tr.circuito, t, fin, ini, ref, sol.evalua, traza,
                                      etiqueta, pasos_min=pasos_min):
                traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: sin contraste numérico",
                            motivo="solve_transient no arranca con estas ic (lazo de C o "
                                   "corte de L); queda el contraste en s")
        if t1 is not None:
            # los que no están en el trozo conservan su estado (C desconectado)
            x.update({r: Fraction(e.evalua(t1)) for r, e in zip(sorted(alm), est)})
    return x
