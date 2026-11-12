# SPDX-License-Identifier: MIT
"""CI-6 §8.5: el transitorio de `simulacion.corre("TRAN")`.

Antes `corre("TRAN")` integraba de un tirón con TR de paso fijo `tstop/400`,
desde reposo, y comparaba TR contra TR/2 con un criterio **puramente
relativo**: una rampa PWL que arranca en 0 V fallaba en el primer paso
(0,39 mV contra 0,39 mV, 0,15 % de diferencia relativa) aunque el resultado
fuera bueno. Ahora:

* **Método** BE, TR (por defecto) o BDF2 (Gear 2); paso **fijo** (`h`, por
  defecto `tstop/400`) o **adaptativo** por LTE (`RELTOL`, `ABSTOL`).
* **Condición inicial**: `"reposo"` (por defecto, compatible con lo de
  antes), `"op"` (el punto de trabajo previo, §8.5 a) o `ic` explícitas por
  pieza (UIC, §8.5 b), que mandan sobre las otras dos.
* **Eventos**: el intervalo se **trocea** en los quiebros de las fuentes
  (flancos del pulso, puntos del PWL, `t0` del escalón, `td1`/`td2` de la
  exponencial) y en `checkpoints` puntos equiespaciados. Cada trozo arranca
  con el estado (tensión de cada C, corriente de cada L) en que acabó el
  anterior y con la fuente evaluada **en** el quiebro: el integrador nunca
  pisa una discontinuidad y el quiebro es un instante de la traza.
* **Cruces de umbral** (`cruces`): el paso en que la tensión cruza el nivel
  se repite desde su estado inicial con longitud τ y τ se biseca hasta que
  el intervalo es < `h·10⁻¹²`: el instante es el del integrador, no el de
  una interpolación lineal entre muestras.
* **Segundo camino**: la misma integración con paso mitad (fijo) o
  tolerancias /10 (adaptativo), comparada en los instantes comunes (los
  límites de cada trozo los pisan las dos) con `|a − b| ≤ 10⁻³·máx(|a|,|b|)
  + 10⁻⁶·máx(1, pico)`: la parte absoluta (VNTOL escalado al pico) es la que
  faltaba.

En un quiebro la traza guarda **una** muestra, la del límite por la
izquierda (la del final del trozo previo): un nudo que salta con la fuente
(p. ej. la propia entrada) aparece con su valor anterior en el quiebro y el
nuevo en el paso siguiente, así que un cruce interpolado sobre esa entrada
lleva hasta h/2 de error.

Límites: el trozo que arranca en un salto instantáneo de una fuente que fija
la tensión de un C (C en lazo con fuentes V) es inconsistente y falla
cerrado; los cruces se buscan en la traza del primer camino.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza

METODOS = ("BE", "TR", "BDF2")
INICIOS = ("reposo", "op")
#: tolerancia relativa y absoluta (×máx(1, pico)) del segundo camino
REL_SEGUNDO = Decimal("1e-3")
ABS_SEGUNDO = Decimal("1e-6")
#: tope de bisecciones al localizar un cruce
MAX_BISECCIONES = 80


def _ondas(circuito: Circuit) -> dict:
    from academic_core.domain.circuits.mna.transient import _validate_wave
    out = {}
    for c in circuito.components:
        if c.type.upper() in ("V", "I"):
            spec = _validate_wave(c)
            if spec is not None:
                out[c.ref.upper()] = spec
    return out


def quiebros(circuito: Circuit, tstop: Decimal) -> list:
    """Instantes de (0, tstop) en que alguna fuente cambia de trozo."""
    from academic_core.domain.circuits.circuits.transitorio_ondas import quiebres
    out: set = set()
    for ref, spec in _ondas(circuito).items():
        if spec["type"] in ("step", "pwl", "exp", "pulse"):
            out.update(quiebres(spec, Decimal(0), tstop, ref))
    return sorted(out)


_AFINES = ("step", "pulse", "pwl")


def _fuentes_del_trozo(circuito: Circuit, a: Decimal, b: Decimal) -> Circuit:
    """Entre dos quiebros consecutivos un escalón, un pulso o un PWL son
    **afines**: se sustituyen por el PWL de dos puntos `(a, s(a⁺))`,
    `(b, s(b⁻))`. Así el último paso del trozo usa el límite por la izquierda
    del quiebro y no el valor de después (un flanco en `b` ya no se adelanta
    al paso que acaba en `b`)."""
    from decimal import Context

    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value
    from academic_core.domain.circuits.units import Quantity, parse_unit
    ctx = Context(prec=50)
    out = Circuit(circuito.name)
    for c in circuito.components:
        spec = _validate_wave(c) if c.type.upper() in ("V", "I") else None
        if spec is None or spec["type"] not in _AFINES:
            out.add(c)
            continue
        dc = c.value.to_base()
        sa = _wave_value(spec, dc, a, ctx)
        sm = _wave_value(spec, dc, (a + b) / 2, ctx)
        sb = 2 * sm - sa                    # límite por la izquierda (afín en (a, b))
        u = parse_unit("V" if c.type.upper() == "V" else "A")
        onda = {"type": "pwl", "points": ((a, Quantity(sa, u)), (b, Quantity(sb, u)))}
        out.add(Component(c.ref, c.type, c.value, dict(c.pins),
                          {**{k: v for k, v in (c.parameters or {}).items() if k != "wave"},
                           "wave": onda}, dict(c.metadata or {})))
    return out


def _con_ic(circuito: Circuit, ics: dict, nombre: str) -> Circuit:
    from academic_core.domain.circuits.units import Quantity, parse_unit
    gemelo = Circuit(nombre)
    for c in circuito.components:
        ref = c.ref.upper()
        if c.type.upper() in ("C", "L") and ref in ics:
            unidad = parse_unit("V" if c.type.upper() == "C" else "A")
            gemelo.add(Component(
                c.ref, c.type, c.value, dict(c.pins),
                {**(c.parameters or {}), "ic": Quantity(Decimal(ics[ref]), unidad)},
                dict(c.metadata or {})))
        else:
            gemelo.add(c)
    return gemelo


def _estado_final(circuito: Circuit, res, i: int = -1) -> dict:
    """Tensión de cada C y corriente de cada L en la muestra `i`."""
    out = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            a = res.node_trajectories.get(c.pins["1"])
            b = res.node_trajectories.get(c.pins["2"])
            va = a[i] if a is not None else Decimal(0)
            vb = b[i] if b is not None else Decimal(0)
            out[c.ref.upper()] = va - vb
        elif t == "L":
            out[c.ref.upper()] = res.inductor_currents[c.ref.upper()][i]
    return out


def _config(metodo, dur, h, adaptativo, reltol, abstol, t0):
    from academic_core.domain.circuits.mna.transient import TransientConfig
    if adaptativo:
        hmax = min(h, dur)
        hmin = min(hmax, max(dur * Decimal("1e-9"), Decimal("1e-15")))
        return TransientConfig(method=metodo, tstop=dur, h_init=min(hmax, dur / 50),
                               h_min=hmin, h_max=hmax, reltol=reltol,
                               abstol=abstol, adaptive=True, t_origin=t0)
    hh = min(h, dur)
    return TransientConfig(method=metodo, tstop=dur, h_init=hh, h_min=hh, h_max=hh,
                           reltol=Decimal("1e-9"), abstol=Decimal("1e-12"),
                           adaptive=False, t_origin=t0)


def integra(circuito: Circuit, *, tstop: Decimal, metodo: str = "TR",
            h: Decimal | None = None, adaptativo: bool = False,
            reltol: Decimal = Decimal("1e-3"), abstol: Decimal = Decimal("1e-12"),
            inicio: str = "reposo", ic: dict | None = None,
            checkpoints: int = 10) -> dict:
    """Integra por trozos. Devuelve tiempos, trayectorias de nudos, corrientes
    de L, los límites de trozo y el estado al inicio de cada paso (para los
    cruces)."""
    from academic_core.domain.circuits.mna.transient import (
        TransientStatus, solve_transient,
    )
    metodo = metodo.upper()
    if metodo not in METODOS:
        raise EntradaInvalida(f"método {metodo!r}; son {', '.join(METODOS)}")
    if inicio not in INICIOS:
        raise EntradaInvalida(f"inicio {inicio!r}; son {', '.join(INICIOS)} (o ic)")
    if tstop <= 0:
        raise EntradaInvalida("tstop debe ser > 0")
    h = tstop / 400 if h is None else h
    if h <= 0:
        raise EntradaInvalida("h debe ser > 0")
    ic = {k.upper(): Decimal(str(v)) for k, v in (ic or {}).items()}
    dinamicos = {c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L")}
    sobra = set(ic) - dinamicos
    if sobra:
        raise EntradaInvalida(f"ic de piezas que no son C ni L: {sorted(sobra)}")
    if inicio == "reposo":
        ics = {r: Decimal(0) for r in dinamicos}
        ics.update(ic)
    else:
        ics = dict(ic)
    cortes = set(quiebros(circuito, tstop))
    if checkpoints > 1:
        cortes.update(tstop * k / checkpoints for k in range(1, checkpoints))
    limites = [Decimal(0)] + sorted(t for t in cortes if 0 < t < tstop) + [tstop]
    tiempos: list = []
    nudos: dict = {}
    corrientes: dict = {}
    from academic_core.domain.circuits.circuits.sim_control import punto
    for k, (a, b) in enumerate(zip(limites, limites[1:])):
        punto("TRAN: trozo", k, len(limites) - 1)
        tramo = _con_ic(_fuentes_del_trozo(circuito, a, b), ics, f"{circuito.name}@{a}")
        res = solve_transient(tramo, _config(metodo, b - a, h, adaptativo, reltol,
                                             abstol, a))
        if res.status != TransientStatus.COMPLETED:
            raise InvarianteRota(
                f"transitorio {metodo} en el trozo [{a}, {b}] s: {res.status.value} "
                f"({'; '.join(res.diagnostics[-2:])})")
        salta = 0 if k == 0 else 1          # el primer punto es el último del trozo previo
        tiempos.extend(a + t for t in res.times[salta:])
        for net, tray in res.node_trajectories.items():
            nudos.setdefault(net, []).extend(tray[salta:])
        for ref, tray in res.inductor_currents.items():
            corrientes.setdefault(ref, []).extend(tray[salta:])
        ics = _estado_final(circuito, res)
    return {"tiempos": tiempos, "nudos": nudos, "corrientes": corrientes,
            "limites": limites, "metodo": metodo, "h": h, "adaptativo": adaptativo}


def compara(r1: dict, r2: dict, nudo: str) -> Decimal:
    """Peor diferencia (en unidades de la tolerancia) en los instantes comunes."""
    d2 = dict(zip(r2["tiempos"], r2["nudos"][nudo]))
    y1 = r1["nudos"][nudo]
    escala = max(Decimal(1), max(abs(y) for y in y1))
    peor = Decimal(0)
    comunes = 0
    for t, a in zip(r1["tiempos"], y1):
        b = d2.get(t)
        if b is None:
            continue
        comunes += 1
        tol = REL_SEGUNDO * max(abs(a), abs(b)) + ABS_SEGUNDO * escala
        peor = max(peor, abs(a - b) / tol)
    if comunes < 2:
        raise InvarianteRota("el segundo camino no comparte instantes con el primero")
    return peor


def localiza_cruce(circuito: Circuit, r: dict, nudo: str, nivel: Decimal,
                   sentido: str = "ambos") -> list:
    """Instantes en que `v(nudo)` cruza `nivel`, localizados por bisección del
    paso del integrador (§8.5: «localización exacta del instante»)."""
    from academic_core.domain.circuits.mna.transient import (
        TransientStatus, solve_transient,
    )
    if sentido not in ("sube", "baja", "ambos"):
        raise EntradaInvalida("sentido: sube, baja o ambos")
    ts, ys = r["tiempos"], r["nudos"][nudo]
    out = []
    for i in range(1, len(ts)):
        a, b = ys[i - 1] - nivel, ys[i] - nivel
        if a == 0:
            if i == 1 or (ys[i - 2] - nivel) * b < 0:
                out.append(ts[i - 1])
            continue
        if a * b >= 0:
            continue
        if (sentido == "sube" and b < a) or (sentido == "baja" and b > a):
            continue
        # estado al inicio del paso: tensiones de C y corrientes de L en ts[i-1]
        est = {}
        for c in circuito.components:
            t = c.type.upper()
            if t == "C":
                va = r["nudos"].get(c.pins["1"], [Decimal(0)] * len(ts))[i - 1]
                vb = r["nudos"].get(c.pins["2"], [Decimal(0)] * len(ts))[i - 1]
                est[c.ref.upper()] = va - vb
            elif t == "L":
                est[c.ref.upper()] = r["corrientes"][c.ref.upper()][i - 1]
        # el trozo que contiene el paso: sus fuentes afines con el límite izquierdo
        lim = r["limites"]
        k = max(j for j in range(len(lim) - 1) if lim[j] <= ts[i - 1])
        tramo = _con_ic(_fuentes_del_trozo(circuito, lim[k], lim[k + 1]), est,
                        f"{circuito.name}@cruce")
        lo, hi = Decimal(0), ts[i] - ts[i - 1]
        tol = hi * Decimal("1e-12")

        def v(tau):
            if tau == 0:
                return ys[i - 1]
            res = solve_transient(tramo, _config(r["metodo"], tau, tau, False,
                                                 Decimal("1e-3"), Decimal("1e-12"),
                                                 ts[i - 1]))
            if res.status != TransientStatus.COMPLETED:
                raise InvarianteRota(f"cruce: el paso de bisección no se integra "
                                     f"({res.status.value})")
            return res.node_trajectories[nudo][-1]
        fa = a
        from academic_core.domain.circuits.circuits.sim_control import punto
        for _ in range(MAX_BISECCIONES):
            punto("TRAN: bisección del cruce")
            if hi - lo <= tol:
                break
            m = (lo + hi) / 2
            fm = v(m) - nivel
            if fm == 0:
                lo = hi = m
                break
            if (fm < 0) == (fa < 0):
                lo, fa = m, fm
            else:
                hi = m
        out.append(ts[i - 1] + (lo + hi) / 2)
    return out


def corre_tran(circuito: Circuit, params: dict, traza: Traza) -> tuple:
    """El análisis TRAN de `corre`: devuelve (tiempos, valores, medidas extra,
    descripción del segundo camino)."""
    nudo = params.get("mira", "out")
    if isinstance(nudo, (list, tuple)):
        nudo = nudo[0]
    tstop = Decimal(str(params.get("tstop", "0.01")))
    metodo = str(params.get("metodo", "TR")).upper()
    adapt = params.get("paso", "fijo") == "adaptativo"
    if params.get("paso", "fijo") not in ("fijo", "adaptativo"):
        raise EntradaInvalida("paso: fijo o adaptativo")
    h = Decimal(str(params["h"])) if "h" in params else None
    reltol = Decimal(str(params.get("reltol", "1e-3")))
    abstol = Decimal(str(params.get("abstol", "1e-12")))
    inicio = params.get("inicio", "reposo")
    ic = params.get("ic", {})
    if inicio == "reposo":
        traza.anade("ASSUME", "TRAN", "condición inicial de reposo",
                    motivo="sin ic pedidas: escalón desde cero" if not ic
                    else f"reposo salvo las ic pedidas ({sorted(ic)})")
    else:
        traza.anade("ASSUME", "TRAN", "condición inicial: punto de trabajo previo",
                    motivo="C abiertos y L en corto en t = 0⁻ (§8.5 a)"
                    + (f"; ic pedidas en {sorted(ic)} (UIC)" if ic else ""))
    kw = dict(tstop=tstop, metodo=metodo, adaptativo=adapt, inicio=inicio, ic=ic,
              reltol=reltol, abstol=abstol)
    r1 = integra(circuito, h=h, **kw)
    if nudo not in r1["nudos"]:
        raise EntradaInvalida(f"sin trayectoria de {nudo}")
    q = [t for t in r1["limites"][1:-1] if t in set(quiebros(circuito, tstop))]
    traza.anade("SOLVE", "TRAN", f"{metodo} {'adaptativo' if adapt else 'paso fijo'} "
                f"hasta {tstop} s",
                despues=f"{len(r1['tiempos'])} instantes; {len(r1['limites']) - 1} trozos",
                motivo=f"quiebros de las fuentes pisados: {q}" if q
                else "sin quiebros de fuente en el intervalo")
    if adapt:
        r2 = integra(circuito, h=h, **{**kw, "reltol": reltol / 10, "abstol": abstol / 10})
        segundo = f"{metodo} adaptativo con tolerancias /10"
    else:
        r2 = integra(circuito, h=r1["h"] / 2, **kw)
        segundo = f"{metodo} contra {metodo}/2" if metodo != "TR" else "TR contra TR/2"
    peor = compara(r1, r2, nudo)
    if peor > 1:
        raise InvarianteRota(f"{segundo}: difieren {peor} veces la tolerancia "
                             f"(10⁻³ relativo + 10⁻⁶·máx(1, pico))")
    traza.anade("VERIFY", "TRAN", segundo,
                despues=f"peor diferencia = {peor:.3g} × tolerancia",
                motivo="el refinamiento confirma la convergencia")
    extra = {"quiebros": q, "trozos": len(r1["limites"]) - 1}
    for k, cr in enumerate(params.get("cruces", ())):
        nivel = Decimal(str(cr["nivel"]))
        ins = localiza_cruce(circuito, r1, cr.get("nodo", nudo), nivel,
                             cr.get("sentido", "ambos"))
        extra[f"cruce_{k}"] = ins
        traza.anade("SOLVE", "TRAN", f"cruce de {nivel} en {cr.get('nodo', nudo)}",
                    despues=str(ins), motivo="bisección del paso del integrador")
    return r1["tiempos"], r1["nudos"][nudo], extra, segundo, r1


__all__ = ["METODOS", "INICIOS", "quiebros", "integra", "compara", "localiza_cruce",
           "corre_tran"]
