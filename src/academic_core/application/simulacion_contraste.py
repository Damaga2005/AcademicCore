# SPDX-License-Identifier: MIT
"""CI-6 §8.1 (D6) y §8.13: el backend de la simulación y el contraste con ngspice.

El backend **nativo** (`domain/circuits/circuits/simulacion.corre`) es el
predeterminado; ngspice, si está instalado, actúa de **oráculo**: una
implementación independiente cuyo acuerdo da el sello «Contrastado con
ngspice» (§8.13). `simula(circuito, analisis, backend=...)`:

* `"nativo"`: solo el motor propio;
* `"contraste"`: el motor propio **y** ngspice, con el veredicto
  `match` / `differs` / `unavailable` / `unsupported` / `error`. Nunca se
  ajusta el resultado nativo al de ngspice.

Qué se contrasta: **OP** (tensiones de nodo, `application/oracle.compare_op`),
**AC** (|V(salida)| y fase en las frecuencias que ngspice elige, contra el
barrido nativo evaluado en esas mismas frecuencias; la fuente de entrada se
escribe con `AC 1`) y **TRAN** (`v(salida)` en la rejilla `.print` de ngspice
contra la traza nativa interpolada; fuentes DC, escalón como PULSE, pulso,
seno, PWL y EXP). Tolerancias: OP las de `oracle.py`; AC 10⁻⁵ relativo en
magnitud y 10⁻⁵ rad en fase (ngspice imprime 7 cifras); TRAN 2·10⁻³ del pico
(el control de error por defecto de ngspice, `RELTOL = 10⁻³`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit

TOL_AC_MAG = 1e-5
TOL_AC_FASE = 1e-5
TOL_TRAN = 2e-3


@dataclass(frozen=True)
class Contraste:
    estado: str           # match | differs | unavailable | unsupported | error
    detalle: str
    version: str = ""
    comparados: int = 0
    peor: float = 0.0


@dataclass(frozen=True)
class SimulacionConBackend:
    resultado: object     # ResultadoSim nativo
    backend: str
    contraste: Contraste | None

    @property
    def sello(self) -> str:
        if self.contraste is not None and self.contraste.estado == "match":
            return "Contrastado con ngspice"
        return self.resultado.segundo


def _tabla(stdout: str, columnas: int) -> list:
    filas = []
    for linea in stdout.splitlines():
        trozos = linea.split()
        if len(trozos) != columnas + 1 or not trozos[0].isdigit():
            continue
        try:
            filas.append([float(t) for t in trozos[1:]])
        except ValueError:
            continue
    return filas


def _num(v: Decimal) -> str:
    return format(Decimal(v), "G")


def _onda_spice(c) -> str | None:
    from academic_core.domain.circuits.mna.transient import _validate_wave
    spec = _validate_wave(c)
    if spec is None:
        return f"DC {_num(c.value.to_base())}"
    t = spec["type"]
    if t == "step":
        return (f"PULSE({_num(spec['v1'])} {_num(spec['v2'])} {_num(spec['t0'])} 1e-12 1e-12 "
                f"1e9 0)")
    if t == "pulse":
        return (f"PULSE({_num(spec['v1'])} {_num(spec['v2'])} {_num(spec['td'])} "
                f"{_num(spec['tr']) if spec['tr'] else '1e-12'} "
                f"{_num(spec['tf']) if spec['tf'] else '1e-12'} {_num(spec['width'])} "
                f"{_num(spec['period']) if spec['period'] else '0'})")
    if t == "sine":
        # este motor trata td como desfase puro (no apaga antes de td): SIN de SPICE
        # con td = 0 y fase equivalente
        fase = -360 * spec["freq"] * spec["td"]
        return (f"SIN({_num(spec['vo'])} {_num(spec['va'])} {_num(spec['freq'])} 0 0 "
                f"{_num(fase)})")
    if t == "pwl" and spec.get("r") is None:
        pts = " ".join(f"{_num(tt)} {_num(vv)}" for tt, vv in spec["points"])
        return f"PWL({pts})"
    if t == "exp":
        return (f"EXP({_num(spec['v1'])} {_num(spec['v2'])} {_num(spec['td1'])} "
                f"{_num(spec['tau1'])} {_num(spec['td2'])} {_num(spec['tau2'])})")
    return None


def _cubierta(circuito: Circuit, fuente_ac: str | None, transitorio: bool):
    """El netlist de `oracle.to_spice` sin `.op`, con la fuente en AC u ondas."""
    from academic_core.application.oracle import to_spice
    net, info = to_spice(circuito)
    if net is None:
        return None, info
    lineas = [ln for ln in net.splitlines() if ln.strip().lower() not in (".op", ".end")]
    por_ref = {c.ref.upper(): c for c in circuito.components}
    out = []
    for ln in lineas:
        trozos = ln.split()
        ref = trozos[0].upper() if trozos else ""
        c = por_ref.get(ref)
        if c is not None and c.type.upper() in ("V", "I"):
            base = " ".join(trozos[:3])
            if transitorio:
                onda = _onda_spice(c)
                if onda is None:
                    return None, f"{ref}: onda sin equivalente SPICE en el contraste"
                ln = f"{base} {onda}"
            elif fuente_ac and ref == fuente_ac.upper():
                ln = f"{ln} AC 1"
        out.append(ln)
    return out, info


def _contraste_op(circuito, resultado, backend) -> Contraste:
    from academic_core.application.oracle import compare_op
    from academic_core.domain.circuits.units import Quantity, parse_unit

    class _NV:
        def __init__(self, n, v):
            self.node, self.voltage = n, Quantity(Decimal(v), parse_unit("V"))
    v = compare_op(circuito, [_NV(n, x) for n, x in resultado.puntos], backend)
    return Contraste(v.status, v.detail, v.version, getattr(v, "compared", 0),
                     float(Decimal(getattr(v, "worst", "0") or "0")))


def _contraste_ac(circuito, analisis, backend) -> Contraste:
    from academic_core.domain.circuits.circuits import sim_ac
    p = analisis.params
    lineas, info = _cubierta(circuito, p["fuente"], False)
    if lineas is None:
        return Contraste("unsupported", info)
    ppd = max(1, int(p.get("n", 20)))
    deck = "\n".join(lineas + [f".ac dec {ppd} {p['f1']} {p['f2']}",
                               f".print ac vm({p['salida']}) vp({p['salida']})", ".end"]) + "\n"
    e = backend.run(deck)
    if e.status != "COMPLETED":
        return Contraste("error", f"ngspice: {e.status}", e.backend_version)
    filas = _tabla(e.stdout, 3)
    if not filas:
        return Contraste("error", "ngspice no imprimió la tabla AC", e.backend_version)
    peor, malos = 0.0, []
    comun = p.get("comun", "0")
    v_in = next(c.value.to_base() for c in circuito.components
                if c.ref.upper() == p["fuente"].upper())
    for f, vm, vp in filas:
        h = sim_ac.transferencia(circuito, p["fuente"], p["entrada"], p["salida"], comun,
                                 [Decimal(repr(f))])[0][1]
        # ngspice excita con AC 1: |V(salida)| = |H|·1 (la nativa es por voltio de entrada)
        mag, fase = float(h.modulus()), math.atan2(float(h.im), float(h.re))
        dm = abs(mag - vm) / max(abs(vm), 1e-30)
        df = abs((fase - vp + math.pi) % (2 * math.pi) - math.pi)
        peor = max(peor, dm)
        if dm > TOL_AC_MAG or df > TOL_AC_FASE:
            malos.append(f"{f:g} Hz")
    del v_in
    est = "differs" if malos else "match"
    return Contraste(est, f"difieren en {', '.join(malos)}" if malos
                     else f"{len(filas)} frecuencias dentro de la tolerancia",
                     e.backend_version, len(filas), peor)


def _contraste_tran(circuito, resultado, analisis, backend) -> Contraste:
    p = analisis.params
    nudo = p.get("mira", "out")
    nudo = nudo[0] if isinstance(nudo, (list, tuple)) else nudo
    if p.get("inicio", "reposo") != "op" or p.get("ic"):
        return Contraste("unsupported", "contraste TRAN solo desde el punto de trabajo previo "
                                        "(inicio = op, sin ic): ngspice arranca en su .op")
    lineas, info = _cubierta(circuito, None, True)
    if lineas is None:
        return Contraste("unsupported", info)
    tstop = Decimal(str(p.get("tstop", "0.01")))
    paso = tstop / 200
    # 2026-12-02: el paso máximo de ngspice no mayor que el del motor (con su valor
    # por defecto, tstop/50, la línea T de ngspice daba 4 mV de error frente al
    # diagrama de rebotes exacto; con él, el oráculo es más fino, no más laxo)
    tmax = min(paso, Decimal(str(p["h"]))) if "h" in p else paso
    deck = "\n".join(lineas + [f".tran {_num(paso)} {_num(tstop)} 0 {_num(tmax)}",
                               f".print tran v({nudo})", ".end"]) + "\n"
    e = backend.run(deck)
    if e.status != "COMPLETED":
        return Contraste("error", f"ngspice: {e.status}", e.backend_version)
    filas = _tabla(e.stdout, 2)
    if not filas:
        return Contraste("error", "ngspice no imprimió la tabla TRAN", e.backend_version)
    ts = [float(t) for t, _ in resultado.puntos]
    ys = [float(y) for _, y in resultado.puntos]
    pico = max(1.0, max(abs(y) for y in ys))
    peor = 0.0
    j = 0
    for t, v in filas:
        while j < len(ts) - 2 and ts[j + 1] < t:
            j += 1
        a, b = ts[j], ts[j + 1]
        y = ys[j] + (ys[j + 1] - ys[j]) * (t - a) / (b - a) if b > a else ys[j]
        peor = max(peor, abs(y - v))
    est = "match" if peor <= TOL_TRAN * pico else "differs"
    return Contraste(est, f"máx |Δv| = {peor:.3g} V en {len(filas)} instantes "
                     f"(tolerancia {TOL_TRAN}·pico)", e.backend_version, len(filas), peor)


def simula(circuito: Circuit, analisis, backend: str = "nativo", ngspice=None
           ) -> SimulacionConBackend:
    from academic_core.domain.circuits.circuits.simulacion import corre
    if backend not in ("nativo", "contraste"):
        raise ValueError("backend: nativo o contraste")
    resultado = corre(circuito, analisis)
    if backend == "nativo":
        return SimulacionConBackend(resultado, "nativo", None)
    if ngspice is None:
        from academic_core.infrastructure.ngspice import NgSpiceBackend
        ngspice = NgSpiceBackend()
    info = ngspice.detect()
    if not getattr(info, "available", False):
        return SimulacionConBackend(resultado, "contraste", Contraste(
            "unavailable", "ngspice no está instalado o no se encuentra"))
    tipo = analisis.tipo
    if tipo == "OP":
        c = _contraste_op(circuito, resultado, ngspice)
    elif tipo == "AC":
        c = _contraste_ac(circuito, analisis, ngspice)
    elif tipo == "TRAN":
        c = _contraste_tran(circuito, resultado, analisis, ngspice)
    else:
        c = Contraste("unsupported", f"el contraste cubre OP, AC y TRAN; no {tipo}")
    return SimulacionConBackend(resultado, "contraste", c)


__all__ = ["Contraste", "SimulacionConBackend", "simula"]
