# SPDX-License-Identifier: MIT
"""CI-7 ola 23 (§8.9.1): el diagrama fasorial del laboratorio.

El catálogo §8.9.1 pide un **diagrama fasorial** con «fasores, suma
vectorial, triángulo de potencias». Los fasores salen del motor AC de
producción (``ac.solver.solve_ac``), que reconstruye la tensión y la
corriente de cada rama y comprueba KCL y KVL; aquí no se resuelve nada.

* **Fasores**: la tensión de cada rama (convenio ``V1 − V2`` o ``V+ − V−``) y
  su corriente (``1 → 2`` o ``+ → −``), en el convenio del motor (amplitud de
  pico, ``e^{+jωt}``).
* **Potencias**: la compleja **absorbida** por cada rama,
  ``S = ½·V·I*`` (convenio pasivo); una fuente que entrega tiene ``P < 0``.
  Se comprueba **Tellegen**, ``Σ S = 0``, como verificación independiente.
* **Triángulo de potencias** de lo que entregan las fuentes:
  ``P``, ``Q``, ``|S|``, ``cos φ`` y si es inductivo (``Q > 0``) o capacitivo.
* **Suma vectorial**: si el circuito es **un solo lazo** con una fuente de
  tensión, las caídas de los elementos recorridos desde el ``+`` de la fuente
  puestas punta con cola, que deben cerrar en el fasor de la fuente (KVL).
  En otra topología no se inventa un lazo: se dice.

Límites: sin enlazar el diagrama con el esquema (§6.6.5 lo pide; no está);
una sola frecuencia.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_CIFRAS = 40


@dataclass(frozen=True)
class Fasor:
    ref: str
    tipo: str            # "V" | "I"
    re: Decimal
    im: Decimal

    @property
    def modulo(self) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = _CIFRAS
            return (self.re * self.re + self.im * self.im).sqrt()


@dataclass(frozen=True)
class Diagrama:
    frecuencia: object = None
    fasores: tuple = ()                  # (Fasor, ...)
    potencias: tuple = ()                # ((ref, P, Q), ...) absorbidas
    tellegen: tuple = ()                 # (ΣP, ΣQ): ≈ 0
    p_fuentes: object = None             # entregada
    q_fuentes: object = None
    s_fuentes: object = None
    cos_phi: object = None
    caracter: str = ""
    cadena: tuple = ()                   # ((ref, re_acum, im_acum), ...) punta con cola
    fuente_lazo: object = None           # el fasor de la fuente del lazo
    avisos: tuple = field(default_factory=tuple)


def _dec(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    try:                                  # RationalComplex: partes Fraction
        return Decimal(x.numerator) / Decimal(x.denominator)
    except AttributeError:
        return Decimal(str(x))


def _partes(ph) -> tuple:
    return _dec(ph.re), _dec(ph.im)


def _lazo(circuito, fuente):
    """Los elementos del lazo en orden desde el ``+`` de ``fuente``, con el
    signo de su tensión en el sentido del recorrido; ``None`` si no es un lazo
    simple (cada red con exactamente dos pines)."""
    grado: dict = {}
    for c in circuito.components:
        for red in c.pins.values():
            grado[red] = grado.get(red, 0) + 1
    if any(g != 2 for g in grado.values()):
        return None
    orden, red, previo = [], fuente.pins["+"], fuente.ref
    for _ in range(len(circuito.components)):
        sig = [c for c in circuito.components
               if c.ref != previo and red in c.pins.values()]
        if len(sig) != 1:
            return None
        c = sig[0]
        if c.ref == fuente.ref:
            return orden if red == fuente.pins["-"] else None
        pins = list(c.pins.items())
        if len(pins) != 2:
            return None
        (pa, ra), (pb, rb) = pins
        # caída en el sentido del recorrido: V(entrada) − V(salida)
        if ra == red:
            orden.append((c.ref, Decimal(1)))      # convenio V(pin a) − V(pin b)
            red = rb
        else:
            orden.append((c.ref, Decimal(-1)))
            red = ra
        previo = c.ref
    return None


def diagrama_fasorial(circuito, frecuencia) -> Diagrama:
    """El diagrama fasorial de ``circuito`` a ``frecuencia`` (texto con Hz)."""
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    sol = solve_ac(circuito, frecuencia)
    if sol.status != ACStatus.SOLVED:
        return Diagrama(frecuencia, avisos=(
            f"el motor AC no resolvió el circuito ({sol.status.value}): sin diagrama",)
            + tuple(sol.diagnostics))
    tensiones = {bv.ref.upper(): _partes(bv.voltage) for bv in sol.branch_voltages}
    corrientes = {bc.ref.upper(): _partes(bc.current) for bc in sol.branch_currents}
    fasores, potencias = [], []
    avisos = []
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        sp = sq = Decimal(0)
        pf = qf = Decimal(0)
        for c in circuito.components:
            r = c.ref.upper()
            if r not in tensiones or r not in corrientes:
                avisos.append(f"{c.ref}: el motor no da su tensión y su corriente")
                continue
            (vr, vi), (ir, ii) = tensiones[r], corrientes[r]
            fasores.append(Fasor(c.ref, "V", vr, vi))
            fasores.append(Fasor(c.ref, "I", ir, ii))
            # S = ½ V I*
            p = (vr * ir + vi * ii) / 2
            q = (vi * ir - vr * ii) / 2
            potencias.append((c.ref, p, q))
            sp += p
            sq += q
            if c.type.upper() in ("V", "I"):
                pf -= p
                qf -= q
        s = (pf * pf + qf * qf).sqrt()
        cos_phi = None if s == 0 else pf / s
        caracter = ("inductivo" if qf > 0 else "capacitivo" if qf < 0 else "resistivo")
        cadena, fuente_lazo = (), None
        fuentes_v = [c for c in circuito.components if c.type.upper() == "V"]
        if len(fuentes_v) == 1:
            orden = _lazo(circuito, fuentes_v[0])
            if orden is None:
                avisos.append("no es un solo lazo: la suma vectorial no se dibuja")
            else:
                ar = ai = Decimal(0)
                pasos = []
                for ref, signo in orden:
                    vr, vi = tensiones[ref.upper()]
                    ar += signo * vr
                    ai += signo * vi
                    pasos.append((ref, +ar, +ai))
                cadena = tuple(pasos)
                fuente_lazo = tensiones[fuentes_v[0].ref.upper()]
        else:
            avisos.append("la suma vectorial se dibuja con una sola fuente de tensión")
        return Diagrama(frecuencia, tuple(fasores), tuple(potencias), (sp, sq),
                        pf, qf, s, cos_phi, caracter, cadena, fuente_lazo,
                        tuple(avisos))


def texto_diagrama(d: Diagrama) -> str:
    """Resumen verbal (§17.7)."""
    if not d.fasores:
        return "; ".join(d.avisos)
    def g(x):
        return "—" if x is None else f"{float(x):.5g}"
    lineas = [f"f = {d.frecuencia} · fuentes: P = {g(d.p_fuentes)} W, "
              f"Q = {g(d.q_fuentes)} var, |S| = {g(d.s_fuentes)} VA, "
              f"cos φ = {g(d.cos_phi)} ({d.caracter})",
              f"Tellegen: ΣP = {g(d.tellegen[0])}, ΣQ = {g(d.tellegen[1])}",
              "convenio del motor: amplitud de pico, e^{+jωt}; S = ½·V·I*"]
    if d.cadena:
        fin = d.cadena[-1]
        lineas.append(f"suma de caídas = {g(fin[1])} {'+' if fin[2] >= 0 else '−'} "
                      f"j{g(abs(fin[2]))} V (fuente {g(d.fuente_lazo[0])} "
                      f"{'+' if d.fuente_lazo[1] >= 0 else '−'} j{g(abs(d.fuente_lazo[1]))} V)")
    if d.avisos:
        lineas.append("; ".join(d.avisos))
    return "\n".join(lineas)
