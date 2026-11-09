# SPDX-License-Identifier: MIT
"""L5 (2026-11-09): transitorio por tramos con transistores (Q, M, J), **numérico**.

`solve_transitorio` resuelve exacto (tres constantes, orden N por Laplace) o a
trozos con diodos ideales a tramos; un BJT, un MOSFET o un JFET no tienen modelo
a tramos lineal y su camino se paraba en la Rth del almacenador. Aquí cada tramo
va por `mna.transient.solve_transient` (Newton en cada paso, BE/TR/BDF2), con el
estado pasado de un tramo al siguiente como condición inicial (`ic`) de **cada**
C (su tensión pin 1 − pin 2) y de cada L (su corriente):

* estado inicial: `"valores"` (uno por almacenador del primer tramo), `"valor"`
  (si hay un solo almacenador) o `"permanente"` (punto de trabajo del circuito
  previo por `dc_completo`, Newton de CI-9 si es no lineal: C abiertas, L en
  corto);
* el resultado es **numérico y se rotula así** (`exacto = False`); entre los
  instantes que calcula el integrador se interpola linealmente;
* **estimación del error** (no es una cota): cada tramo se repite con la mitad del
  paso máximo y se compara el estado final; la diferencia va en `comprobaciones`
  y en `error_estimado`. Si supera `tolerancia` (por defecto 10⁻⁴ relativo al
  estado), se rehúsa (falla cerrado).

Fuera (con motivo): una onda (`wave`) en un tramo que no empieza en t = 0 (el
integrador cuenta el tiempo desde el principio de cada tramo); un almacenador que
aparece en un tramo sin estar en el anterior; un tramo sin final sin `horizonte`.

No cubre: la precisión más allá de lo que da el integrador (reltol/abstol del
`TransientConfig`); los cambios de estado dentro de un paso los resuelve el Newton,
no se localizan como en los diodos a tramos.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import Quantity, parse_quantity

__all__ = ["SolucionTransitorioNumerica", "TramoNumerico", "TIPOS_TRANSISTOR",
           "hay_transistores", "solve_transitorio_numerico"]

TIPOS_TRANSISTOR = ("Q", "M", "J")
_TOLERANCIA = Decimal("1e-4")


def hay_transistores(tramos) -> bool:
    return any(c.type.upper() in TIPOS_TRANSISTOR
               for tr in tramos for c in tr.circuito.components)


def _dec(x) -> Decimal:
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(x)


@dataclass
class TramoNumerico:
    t_ini: Decimal
    t_fin: Decimal
    tiempos: tuple            # absolutos
    x: tuple                  # el almacenador pedido en cada instante
    estado_final: dict        # ref → v_C o i_L al final del tramo
    error_estimado: Decimal
    exacto: bool = False


@dataclass
class SolucionTransitorioNumerica:
    """Misma lectura que `SolucionTransitorio` (`evalua`, `exacto`, `tramos`)."""

    elemento: str
    tipo: str
    unidad_x: str
    tramos: list = field(default_factory=list)
    comprobaciones: list = field(default_factory=list)
    almacenadores: int = 1
    reduccion: str | None = None
    x_es_de_ref: bool = True
    continuacion_unica: bool = True

    @property
    def exacto(self) -> bool:
        return False

    @property
    def error_estimado(self) -> Decimal:
        return max((tr.error_estimado for tr in self.tramos), default=Decimal(0))

    def evalua(self, t) -> Decimal:
        if isinstance(t, float):
            raise EntradaInvalida(f"t llegó como float ({t!r}); el dominio calcula exacto")
        td = _dec(t)
        for tr in self.tramos:
            if tr.t_ini <= td <= tr.t_fin:
                ts, xs = tr.tiempos, tr.x
                lo, hi = 0, len(ts) - 1
                while hi - lo > 1:                  # bisección del intervalo
                    mid = (lo + hi) // 2
                    if ts[mid] <= td:
                        lo = mid
                    else:
                        hi = mid
                if ts[hi] == ts[lo]:
                    return xs[lo]
                return xs[lo] + (xs[hi] - xs[lo]) * (td - ts[lo]) / (ts[hi] - ts[lo])
        raise EntradaInvalida(
            f"t = {td} fuera de lo calculado ({self.tramos[0].t_ini}–{self.tramos[-1].t_fin} s)")


def _almacenadores(circuito: Circuit) -> dict:
    return {c.ref.upper(): c for c in circuito.components if c.type.upper() in ("C", "L")}


def _con_ic(circuito: Circuit, estado: dict) -> Circuit:
    out = Circuit(circuito.name)
    for c in circuito.components:
        if c.type.upper() in ("C", "L"):
            u = "V" if c.type.upper() == "C" else "A"
            v = estado[c.ref.upper()]
            ic = parse_quantity(f"{v} {u}")
            c = Component(c.ref, c.type, c.value, dict(c.pins),
                          {**(c.parameters or {}), "ic": ic})
        out.add(c)
    return out


def _estado_inicial(tramo0, estado, traza) -> dict:
    alm = _almacenadores(tramo0.circuito)
    if not alm:
        raise EntradaInvalida("sin C ni L no hay transitorio")
    if estado.kind == "valores":
        dados = {str(k).upper(): _dec(Fraction(v)) for k, v in estado.valores.items()}
        falta = sorted(set(alm) - set(dados))
        if falta:
            raise EntradaInvalida(f"'valores' sin la condición de {', '.join(falta)}")
        return {k: dados[k] for k in alm}
    if estado.kind == "valor":
        if len(alm) != 1:
            raise EntradaInvalida(
                f"un solo valor inicial con {len(alm)} almacenadores ({', '.join(sorted(alm))}): "
                f"da uno por almacenador ('valores'); no se supone reposo")
        (k,) = alm
        return {k: _dec(estado.valor)}
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    dc = resuelve_dc_completo(estado.circuito_previo, traza)
    out = {}
    for k, c in alm.items():
        if c.type.upper() == "C":
            a, b = dc.tension(c.pins["1"]), dc.tension(c.pins["2"])
            if c.pins["1"] == "0":
                a = 0
            if c.pins["2"] == "0":
                b = 0
            if a is None or b is None:
                raise EntradaInvalida(f"el permanente previo no fija la tensión de {k}")
            out[k] = _dec(a) - _dec(b)
        else:
            i = dc.corriente(k)
            if i is None:
                raise EntradaInvalida(f"el permanente previo no fija la corriente de {k}")
            out[k] = _dec(i)
    traza.anade("ASSUME", "TRANSITORIO_NUMERICO", "estado inicial: permanente previo",
                despues=", ".join(f"{k} = {v}" for k, v in sorted(out.items())),
                motivo="dc_completo (C abiertas, L en corto; Newton si es no lineal)")
    return out


def _config_por_defecto(dur: Decimal):
    from academic_core.domain.circuits.mna.transient import TransientConfig
    return TransientConfig(method="TR", tstop=dur, h_init=dur / 10000, h_min=dur / 10 ** 12,
                           h_max=dur / 400, reltol=Decimal("1e-6"), abstol=Decimal("1e-9"))


def _corre(circuito, cfg):
    from academic_core.domain.circuits.mna.transient import TransientStatus, solve_transient
    r = solve_transient(circuito, cfg)
    if r.status != TransientStatus.COMPLETED:
        raise EntradaInvalida(f"solve_transient: {r.status.value}: {'; '.join(r.diagnostics)}")
    return r


def _lee(r, comp, k_idx=-1) -> Decimal:
    t = comp.type.upper()
    if t == "C":
        def v(n):
            if n == "0":
                return Decimal(0)
            tr = r.node_trajectory(n)
            return Decimal(0) if tr is None else tr[k_idx]
        return v(comp.pins["1"]) - v(comp.pins["2"])
    return r.inductor_current(comp.ref)[k_idx]


def solve_transitorio_numerico(tramos, ref: str, estado, traza: Traza | None = None, *,
                               config=None, horizonte=None,
                               tolerancia: Decimal = _TOLERANCIA) -> SolucionTransitorioNumerica:
    """Tramos con Q/M/J (o cualquier no lineal que `solve_transient` admita).

    ``config``: `TransientConfig` para cada tramo (se cambia su `tstop` por la
    duración); por defecto TR con paso máximo duración/400. ``horizonte``: fin del
    último tramo si no lo tiene.
    """
    traza = Traza() if traza is None else traza
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    alm0 = _almacenadores(tramos[0].circuito)
    if ref.upper() not in alm0:
        raise EntradaInvalida(f"{ref} no es una C ni una L del primer tramo")
    tipo = alm0[ref.upper()].type.upper()
    estado_k = _estado_inicial(tramos[0], estado, traza)
    traza.anade("CLASSIFY", "TRANSITORIO_NUMERICO",
                "transistores (Q/M/J) en los tramos: sin modelo lineal a tramos",
                motivo="cada tramo por solve_transient (numérico), el estado de cada C y L "
                       "pasa al siguiente como 'ic'; se rotula como no exacto")
    sol = SolucionTransitorioNumerica(ref, tipo, "V" if tipo == "C" else "A",
                                      almacenadores=len(alm0))
    for k, tramo in enumerate(tramos):
        t_ini = _dec(tramo.t_ini)
        fin = tramo.t_fin if tramo.t_fin is not None else horizonte
        if fin is None:
            raise EntradaInvalida(
                f"el tramo {k} no tiene final: con transistores (numérico) da 'horizonte'")
        t_fin = _dec(fin)
        if t_fin <= t_ini:
            raise EntradaInvalida(f"el tramo {k} no avanza ({t_ini} → {t_fin})")
        alm = _almacenadores(tramo.circuito)
        nuevos = sorted(set(alm) - set(estado_k))
        if nuevos:
            raise EntradaInvalida(
                f"el tramo {k} añade {', '.join(nuevos)}, que no estaba antes: sin su estado")
        if ref.upper() not in alm:
            raise EntradaInvalida(f"el tramo {k} quita {ref}")
        if t_ini != 0 and any("wave" in (c.parameters or {}) for c in tramo.circuito.components):
            raise EntradaInvalida(
                f"el tramo {k} empieza en t = {t_ini} y lleva una onda: el integrador cuenta el "
                f"tiempo desde el principio del tramo (da la onda en un tramo desde t = 0)")
        dur = t_fin - t_ini
        cfg = replace(config, tstop=dur) if config is not None else _config_por_defecto(dur)
        circ = _con_ic(tramo.circuito, {r: estado_k[r] for r in alm})
        r1 = _corre(circ, cfg)
        r2 = _corre(circ, replace(cfg, h_max=cfg.h_max / 2,
                                  h_init=min(cfg.h_init, cfg.h_max / 2),
                                  reltol=cfg.reltol / 4, abstol=cfg.abstol / 4))
        fin1 = {r: _lee(r1, c) for r, c in alm.items()}
        fin2 = {r: _lee(r2, c) for r, c in alm.items()}
        escala = max([Decimal(1)] + [abs(v) for v in fin2.values()])
        err = max(abs(fin1[r] - fin2[r]) for r in alm) / escala
        if err > tolerancia:
            raise InvarianteRota(
                f"tramo {k}: el estado final cambia {err:.3g} (relativo) al partir el paso por 2 "
                f"(> {tolerancia}): no se da por bueno")
        tiempos = tuple(t_ini + t for t in r2.times)
        x = tuple(_lee(r2, alm[ref.upper()], i) for i in range(len(r2.times)))
        sol.tramos.append(TramoNumerico(t_ini, t_fin, tiempos, x, fin2, err))
        traza.anade("SOLVE", "TRANSITORIO_NUMERICO",
                    f"tramo {k}: [{t_ini}, {t_fin}] s, {len(r2.times)} pasos ({cfg.method})",
                    despues=", ".join(f"{r} = {v:.12g}" for r, v in sorted(fin2.items())),
                    motivo=f"estado final; con el paso a la mitad cambia {err:.3g} (relativo)")
        estado_k = fin2
    sol.comprobaciones.append(
        f"numérico (solve_transient, Newton por paso); error estimado al partir el paso: "
        f"{sol.error_estimado:.3g} relativo (≤ {tolerancia}); no es una cota")
    return sol
