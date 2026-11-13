# SPDX-License-Identifier: MIT
"""CI-7 ola 34 (§8.10, «Multímetro: … R, continuidad, diodo, capacidad»).

Las cuatro funciones que se miden con el circuito **sin alimentar**, como en
el banco: se apagan las fuentes independientes (V → cortocircuito, I →
circuito abierto; las dependientes se quedan) y el instrumento inyecta su
propia señal de prueba entre las puntas ``p`` (roja) y ``n`` (negra). Todo lo
resuelve el motor de siempre sobre una **copia** del circuito:

* **R** (óhmetro): corriente de prueba continua ``I_PRUEBA`` (1 mA) que entra
  por ``p``; ``R = (V(p) − V(n))/I``. Es la resistencia en continua vista
  desde las puntas (condensadores abiertos, bobinas en corto: el equivalente DC
  de ``solve_point``).
* **Continuidad**: la misma medida; «hay continuidad» si ``R < 50 Ω``
  (umbral declarado, el típico de un polímetro de banco).
* **Diodo**: el probador es una fuente de ``V_DIODO`` = 3,3 V con
  ``R_DIODO`` = 2,7 kΩ en serie (≈ 1 mA con 0,6 V en el diodo), de ``p`` a
  ``n``, y se lee la tensión entre las puntas. Una fuente ideal de corriente no
  sirve: el Newton del motor se estanca en la exponencial desde tensión cero.
  Con el diodo al revés (o abierto) la tensión supera ``TOPE_DIODO`` = 2 V y
  se lee «OL».
* **Capacidad**: corriente alterna de 1 A a ``F_CAPACIDAD`` (1 kHz)
  y ``Z = V/I``; ``C = −1/(ω·Im Z)`` es la **capacidad serie equivalente**
  (la que daría un C puro con esa reactancia). Si ``Im Z ≥ 0`` (inductivo o
  resistivo) no hay capacidad que leer y se dice.

Lo que no converge, es singular (punta al aire en un nudo flotante, por
ejemplo) o no tiene sentido se devuelve con ``valor=None`` y el motivo: nunca
un número inventado.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

I_PRUEBA = Decimal("0.001")          # A
UMBRAL_CONTINUIDAD = Decimal("50")   # Ω
TOPE_DIODO = Decimal("2")            # V (por encima: «OL»)
V_DIODO = Decimal("3.3")             # V en vacío del probador de diodos
R_DIODO = Decimal("2700")            # Ω en serie
F_CAPACIDAD = Decimal("1000")        # Hz
_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_DEPENDIENTES = ("E", "F", "G", "H")


@dataclass(frozen=True)
class LecturaPasiva:
    funcion: str            # "R" | "continuidad" | "diodo" | "C"
    valor: object = None    # Decimal | None
    unidad: str = ""
    pita: bool | None = None   # continuidad
    detalle: str = ""


def apaga_fuentes(circuito: Circuit) -> Circuit:
    """Copia con las fuentes independientes apagadas (V = 0, I = 0, sin onda
    ni AC). Las dependientes no se tocan: son parte de la red."""
    from academic_core.domain.circuits.units import Quantity, parse_unit
    salida = Circuit(circuito.name)
    for c in circuito.components:
        t = c.type.upper()
        if t in ("V", "I"):
            unidad = parse_unit("V" if t == "V" else "A")
            c = Component(c.ref, c.type, Quantity(Decimal(0), unidad), dict(c.pins), {},
                          dict(c.metadata or {}))
        salida.add(c)
    return salida


def _nodos(circuito: Circuit) -> set:
    return {n for c in circuito.components for n in c.pins.values()}


def _con_prueba(circuito: Circuit, p: str, n: str, corriente: Decimal, ac: bool,
                diodo: bool = False) -> Circuit:
    from academic_core.domain.circuits.units import Quantity, parse_unit
    nodos = _nodos(circuito)
    for punta, nombre in ((p, "roja"), (n, "negra")):
        if punta not in nodos and punta != "0":
            raise EntradaInvalida(f"punta {nombre}: no hay nudo {punta!r} en el circuito")
    if p == n:
        raise EntradaInvalida("las dos puntas en el mismo nudo")
    usados = {c.ref.upper() for c in circuito.components}
    ref = next(f"I{k}" for k in range(9000, 10**6) if f"I{k}" not in usados)
    copia = apaga_fuentes(circuito)
    if diodo:
        vref = next(f"V{k}" for k in range(9000, 10**6) if f"V{k}" not in usados)
        rref = next(f"R{k}" for k in range(9000, 10**6) if f"R{k}" not in usados)
        interno = next(f"_prueba{k}" for k in range(10**6) if f"_prueba{k}" not in nodos)
        copia.add(Component(vref, "V", Quantity(V_DIODO, parse_unit("V")),
                            {"+": interno, "-": n}, {}, {}))
        copia.add(Component(rref, "R", Quantity(R_DIODO, parse_unit("ohm")),
                            {"1": interno, "2": p}, {}, {}))
        return copia
    a = parse_unit("A")
    # en `solve_ac` el fasor de una fuente es su valor (1 A, fase 0)
    copia.add(Component(ref, "I", Quantity(Decimal(1) if ac else corriente, a),
                        {"+": p, "-": n}, {}, {}))
    return copia


def _tension_dc(circuito: Circuit, p: str, n: str):
    from academic_core.domain.circuits.mna.analysis import solve_point
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus
    resultado, _estado = solve_point(circuito)
    if resultado.status != NonlinearStatus.CONVERGED:
        motivo = "; ".join(resultado.diagnostics) or resultado.status.value
        return None, f"el motor no da punto de trabajo ({motivo})"
    v = {nv.node: nv.voltage.to_base() for nv in resultado.node_voltages}
    v.setdefault("0", Decimal(0))
    return v.get(p, Decimal(0)) - v.get(n, Decimal(0)), ""


def mide_resistencia(circuito: Circuit, p: str, n: str = "0") -> LecturaPasiva:
    """Óhmetro: ``R`` en continua entre las puntas, con las fuentes apagadas."""
    try:
        dv, motivo = _tension_dc(_con_prueba(circuito, p, n, I_PRUEBA, False), p, n)
    except EntradaInvalida as exc:
        return LecturaPasiva("R", None, "Ω", detalle=str(exc))
    if dv is None:
        return LecturaPasiva("R", None, "Ω", detalle=motivo)
    with localcontext() as ctx:
        ctx.prec = 50
        r = dv / I_PRUEBA
    return LecturaPasiva("R", r, "Ω", detalle=f"fuentes apagadas, {I_PRUEBA * 1000} mA de prueba")


def mide_continuidad(circuito: Circuit, p: str, n: str = "0") -> LecturaPasiva:
    """Continuidad: pita si ``R < UMBRAL_CONTINUIDAD``."""
    r = mide_resistencia(circuito, p, n)
    if r.valor is None:
        return LecturaPasiva("continuidad", None, "Ω", None, r.detalle)
    pita = abs(r.valor) < UMBRAL_CONTINUIDAD
    return LecturaPasiva("continuidad", r.valor, "Ω", pita,
                         f"umbral {UMBRAL_CONTINUIDAD} Ω: " + ("continuidad" if pita else "abierto"))


def mide_diodo(circuito: Circuit, p: str, n: str = "0") -> LecturaPasiva:
    """Prueba de diodo: tensión con el probador de ``p`` a ``n``; «OL» por encima del tope."""
    try:
        dv, motivo = _tension_dc(_con_prueba(circuito, p, n, I_PRUEBA, False, diodo=True),
                                 p, n)
    except EntradaInvalida as exc:
        return LecturaPasiva("diodo", None, "V", detalle=str(exc))
    if dv is None:
        return LecturaPasiva("diodo", None, "V", detalle=motivo)
    if dv > TOPE_DIODO:
        return LecturaPasiva("diodo", None, "V",
                             detalle=f"OL: más de {TOPE_DIODO} V (abierto o diodo en inversa)")
    with localcontext() as ctx:
        ctx.prec = 50
        ma = ((V_DIODO - dv) / R_DIODO * 1000).quantize(Decimal("0.001"))
    return LecturaPasiva("diodo", dv, "V",
                         detalle=f"probador de {V_DIODO} V con {R_DIODO} Ω: {ma} mA "
                                 "de la roja a la negra")


def mide_capacidad(circuito: Circuit, p: str, n: str = "0") -> LecturaPasiva:
    """Capacidad serie equivalente a ``F_CAPACIDAD`` entre las puntas."""
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.units import Quantity, parse_unit
    try:
        copia = _con_prueba(circuito, p, n, I_PRUEBA, True)
    except EntradaInvalida as exc:
        return LecturaPasiva("C", None, "F", detalle=str(exc))
    sol = solve_ac(copia, Quantity(F_CAPACIDAD, parse_unit("Hz")))
    if sol.status != ACStatus.SOLVED:
        return LecturaPasiva("C", None, "F", detalle=f"el motor AC no resuelve ({sol.status.value})")
    v = {f.node: f.phasor for f in sol.node_voltages}

    def comp(x):
        if x is None:
            return Decimal(0), Decimal(0)
        def dec(v):
            # el motor AC devuelve ``Fraction`` exactas o ``Decimal``
            if hasattr(v, "numerator") and not isinstance(v, Decimal):
                return Decimal(v.numerator) / Decimal(v.denominator)
            return Decimal(v)
        return dec(x.re), dec(x.im)
    with localcontext() as ctx:
        ctx.prec = 50
        rp, ip = comp(v.get(p)) if p != "0" else (Decimal(0), Decimal(0))
        rn, in_ = comp(v.get(n)) if n != "0" else (Decimal(0), Decimal(0))
        im_z = ip - in_                    # Z = V/(1 A)
        if im_z >= 0:
            return LecturaPasiva("C", None, "F",
                                 detalle="la reactancia no es capacitiva (Im Z ≥ 0): no hay C que leer")
        w = 2 * _PI * F_CAPACIDAD
        c = -1 / (w * im_z)
    return LecturaPasiva("C", c, "F", detalle=f"capacidad serie equivalente a {F_CAPACIDAD} Hz "
                                              f"(Re Z = {rp - rn} Ω)")


FUNCIONES = {"R": mide_resistencia, "continuidad": mide_continuidad,
             "diodo": mide_diodo, "C": mide_capacidad}
