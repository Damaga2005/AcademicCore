# SPDX-License-Identifier: MIT
"""ngspice as an independent oracle for operating-point results.

The exact MNA engine is the authority; ngspice is a second, unrelated implementation. This module
writes a SPICE netlist for a circuit, runs ``.op`` in ngspice and compares node voltages. It never
replaces or adjusts a result: it reports ``match``, ``differs``, ``unavailable`` or ``unsupported``
(with the reason) and the largest difference it saw. No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.units import Quantity, parse_unit

# Element types this exporter writes faithfully. Others (M, J, O, T) are reported as unsupported
# rather than approximated, so a "match" always means a like-for-like comparison.
SUPPORTED = frozenset("RCLVIEGHFDQZ")
ABS_TOL = Decimal("1E-4")          # volts
REL_TOL_LINEAR = Decimal("1E-4")
REL_TOL_SEMI = Decimal("2E-3")     # ngspice models carry small extras (gmin, temperature rounding)
_K_OVER_Q = Decimal("8.617333262E-5")  # eV/K: Vt = (k/q) * T


@dataclass(frozen=True)
class OracleView:
    status: str          # match | differs | unavailable | unsupported | error
    detail: str = ""
    version: str = ""
    nodes: int = 0
    max_abs_diff: str = ""   # volts, as written by the comparison


@dataclass(frozen=True)
class NodoVoltaje:
    """Una tensión de nodo con su unidad, lo que `compare_op` sabe leer."""

    node: str
    voltage: Quantity


_VOLT = None


def _volt():
    global _VOLT
    if _VOLT is None:
        _VOLT = parse_unit("V")
    return _VOLT


def _dec(valor) -> Decimal:
    """`SolucionDC` guarda `Fraction`; el oráculo compara en `Decimal`."""
    if isinstance(valor, Decimal):
        return valor
    return Decimal(valor.numerator) / Decimal(valor.denominator)


def nodos_de_solucion(solucion) -> list:
    """Las tensiones de nodo de una `SolucionDC`, listas para `compare_op`."""
    return [NodoVoltaje(n, Quantity(_dec(v), _volt()))
            for n, v in sorted(solucion.tensiones.items())]


def _num(q) -> str:
    return format(q.to_base(), "f") if isinstance(q.to_base(), Decimal) else str(q.to_base())


def _spice_num(t: str, q) -> str:
    """The value as SPICE reads it. I, G and F deliver the other way round in the canonical
    convention (see ``circuits/spice.py``): their sign flips on the way out. Without this the
    oracle compared the engine against the mirror-image circuit and reported ``differs``."""
    if t in "IGF":
        return _num(Quantity(-q.value, q.unit))
    return _num(q)


def to_spice(circuit: Circuit, dc_overrides: dict | None = None):
    """``(netlist, semiconductor?)`` or ``(None, reason)`` when a component has no faithful SPICE form."""
    bad = sorted({c.type.upper() for c in circuit.components if c.type.upper() not in SUPPORTED})
    if bad:
        return None, f"componentes sin equivalente fiel en SPICE: {', '.join(bad)}"
    overrides = dc_overrides or {}
    lines, models, temps = [f"* {circuit.name}"], [], set()
    for c in sorted(circuit.components, key=lambda c: c.ref.upper()):
        t, ref, p = c.type.upper(), c.ref.upper(), c.pins
        value = overrides.get(ref, c.value)
        params = c.parameters or {}
        if t in "RCLVI":
            dc = "DC " if t in "VI" else ""
            lines.append(f"{ref} {p['1' if t in 'RCL' else '+']} {p['2' if t in 'RCL' else '-']} {dc}{_spice_num(t, value)}")
        elif t in "EG":
            lines.append(f"{ref} {p['+']} {p['-']} {params['cp']} {params['cn']} {_spice_num(t, value)}")
        elif t in "HF":
            lines.append(f"{ref} {p['+']} {p['-']} {str(params['control_ref']).upper()} {_spice_num(t, value)}")
        elif t == "D":
            temps.add(params["Vt"].to_base())
            _extra_d = "".join(
                f" {clave}={_num(params[motor])}"
                for motor, clave in (("Ikf", "IKF"), ("Isr", "ISR"), ("Nr", "NR"),
                                     ("Vj", "VJ"), ("M", "M"), ("Tt", "TT"),
                                     ("Cjo", "CJO"), ("Fc", "FC"))
                if motor in params)
            models.append(f".model DM_{ref} D(IS={_num(params['Is'])} N={_num(params['n'])}{_extra_d})")
            lines.append(f"{ref} {p['A']} {p['K']} DM_{ref}")
        elif t == "Q":
            temps.add(params["Vt"].to_base())
            pol = str(params["polarity"]).upper()
            _extra_q = "".join(
                f" {clave}={_num(params[motor])}"
                for motor, clave in (("Vaf", "VAF"), ("Var", "VAR"), ("Ikf", "IKF"),
                                     ("Ikr", "IKR"), ("Ise", "ISE"), ("Ne", "NE"),
                                     ("Isc", "ISC"), ("Nc", "NC"), ("Cje", "CJE"),
                                     ("Vje", "VJE"), ("Mje", "MJE"), ("Cjc", "CJC"),
                                     ("Vjc", "VJC"), ("Mjc", "MJC"), ("Tf", "TF"),
                                     ("Tr", "TR"), ("Fc", "FC"))
                if motor in params)
            models.append(f".model QM_{ref} {pol}(IS={_num(params['Is'])} BF={_num(params['Bf'])} "
                          f"BR={_num(params['Br'])} NF={_num(params['Nf'])} NR={_num(params['Nr'])}{_extra_q})")
            lines.append(f"{ref} {p['C']} {p['B']} {p['E']} QM_{ref}")
        elif t == "Z":
            # CI-6 (2026-12-02): la línea sin pérdidas es el elemento T de SPICE y la
            # con pérdidas el O con su .model LTRA (totales con LEN = 1)
            from academic_core.domain.circuits.mna.linea import parametros
            pl = parametros(c)
            nodos = f"{p['1']} {p['2']} {p['3']} {p['4']}"
            if pl.g > 0:
                return None, (f"{ref}: el LTRA de ngspice no admite G > 0 (solo líneas "
                              "RLC, RC y LC); sin oráculo externo para esta línea")
            if pl.con_perdidas:
                models.append(f".model LTRA_{ref} LTRA(R={pl.r} L={pl.l_total} G={pl.g} "
                              f"C={pl.c_total} LEN=1)")
                lines.append(f"O{ref} {nodos} LTRA_{ref}")
            else:
                lines.append(f"T{ref} {nodos} Z0={pl.z0} TD={pl.td}")
    if len(temps) > 1:
        return None, "los semiconductores usan tensiones térmicas Vt distintas"
    if temps:  # make ngspice's thermal voltage equal the circuit's Vt
        celsius = next(iter(temps)) / _K_OVER_Q - Decimal("273.15")
        lines.append(f".options temp={celsius:.4f} tnom={celsius:.4f}")
    lines += models + [".op", ".end"]
    return "\n".join(lines) + "\n", bool(temps)


def compare_op(circuit: Circuit, node_voltages, backend, dc_overrides: dict | None = None) -> OracleView:
    """Compare the engine's node voltages (``NodeVoltage`` items) against ngspice's ``.op``."""
    netlist, info = to_spice(circuit, dc_overrides)
    if netlist is None:
        return OracleView("unsupported", info)
    runtime = backend.detect()
    if not getattr(runtime, "available", False):
        return OracleView("unavailable", "ngspice no está instalado o no se encuentra")
    version = getattr(runtime, "version", "") or ""
    try:
        result = backend.simulate(netlist, analyses=("op",))
    except Exception as exc:  # the oracle must never break a run
        return OracleView("error", f"ngspice falló: {type(exc).__name__}", version)
    if result.status != "COMPLETED":
        return OracleView("error", f"ngspice terminó con estado {result.status}", version)
    signals = {name.lower(): sig.samples[0] for name, sig in result.signals.items() if sig.samples}
    rel = REL_TOL_SEMI if info else REL_TOL_LINEAR
    worst, compared, differs = Decimal(0), 0, []
    for nv in node_voltages:
        node = str(nv.node)
        if node in ("0", "GND"):
            continue
        ref = signals.get(f"v({node.lower()})")
        if ref is None:
            continue
        ours = nv.voltage.to_base()
        diff = abs(Decimal(ours) - Decimal(ref))
        compared += 1
        worst = max(worst, diff)
        if diff > ABS_TOL + rel * abs(Decimal(ours)):
            differs.append(node)
    if compared == 0:
        return OracleView("error", "ngspice no devolvió tensiones de nodo comparables", version)
    status = "differs" if differs else "match"
    detail = (f"difieren en: {', '.join(differs)}" if differs
              else f"{compared} nodos dentro de la tolerancia")
    return OracleView(status, detail, version, compared, format(worst, ".3E") if worst else "0")
