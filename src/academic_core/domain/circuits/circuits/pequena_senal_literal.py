# SPDX-License-Identifier: MIT
"""2026-11-29: el **circuito de pequeña señal** a frecuencia media, montado por el motor.

Lo que un examen pide al alumno antes de calcular ganancias, R_in y R_out: a frecuencia media
los condensadores son cortocircuitos y las bobinas circuitos abiertos; las fuentes de continua se
anulan (V → cortocircuito, I → abierto) salvo las de **señal**; el MOSFET se sustituye por
``g_m·v_gs`` (más ``r_o`` si se da) y el BJT por ``r_π`` entre base y emisor y ``g_m·v_be`` (más
``r_o``). El resultado es un circuito lineal que resuelven el MNA simbólico
(:mod:`mna_simbolico`, también con ``g_m``, ``r_π``… simbólicos) o ``resolver_dc``.

Convenios (los del motor): la fuente ``G`` inyecta ``gm·(V(cp) − V(cn))`` hacia su pin «+»; el
drenador (colector) **pierde** esa corriente, así que «+» es la fuente (emisor) y «−» el drenador
(colector). Los parámetros del transistor (``gm``, ``rpi``, ``ro``) son **datos** (del enunciado o
del punto de trabajo que da el motor); este módulo no calcula el punto de trabajo.

Fuera: JFET, modelos con ``C_gs``/``C_μ`` (alta frecuencia), fuentes dependientes ya presentes con
control por corriente de un condensador sustituido.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity


@dataclass(frozen=True)
class CircuitoPS:
    circuito: Circuit
    simbolos: dict                 # ref del circuito nuevo -> símbolo (para mna_simbolico)
    sustituciones: tuple           # textos: «C1 → cortocircuito», «M1 → gm·vgs»…
    nombres: dict = field(default_factory=dict)   # (transistor, parámetro) -> ref nueva


def _libre(usados: set, letra: str, _base: str = "") -> str:
    """La primera referencia ``letra`` + número libre desde 900 (las del enunciado suelen ser bajas)."""
    n = 900
    while f"{letra}{n}".upper() in usados:
        n += 1
    ref = f"{letra}{n}"
    usados.add(ref.upper())
    return ref


def _valor(p, unidad: str):
    """Un parámetro numérico (texto con unidad o número) o simbólico (``("sim", "gm")``)."""
    if isinstance(p, str):
        try:
            return parse_quantity(p if any(ch.isalpha() for ch in p.replace("e", "")) else f"{p} {unidad}"), None
        except Exception:  # noqa: BLE001 - un nombre: símbolo
            return parse_quantity(f"1 {unidad}"), p
    from fractions import Fraction
    from decimal import Decimal
    if isinstance(p, (int, Fraction, Decimal)):
        f = Fraction(p)
        d = Decimal(f.numerator) / Decimal(f.denominator)
        return parse_quantity(f"{d} {unidad}"), None
    raise EntradaInvalida(f"parámetro de pequeña señal no reconocido: {p!r}")


def modelo_pequena_senal(circuito: Circuit, senal, parametros: dict | None = None) -> CircuitoPS:
    """El circuito de pequeña señal a frecuencia media.

    ``senal``: ref (o refs) de las fuentes independientes que son la señal (se conservan con su
    valor). ``parametros``: ``ref del transistor → {"gm": …, "rpi": …, "ro": …}``; cada valor es
    un número (``Fraction``/``int``/texto con unidad) o un **nombre** (símbolo, p. ej. ``"gm"``).
    """
    senal = {senal} if isinstance(senal, str) else set(senal)
    parametros = {k.upper(): v for k, v in (parametros or {}).items()}
    refs = {c.ref.upper() for c in circuito.components}
    if not senal <= {r for r in refs} | {s.upper() for s in senal} or not all(s.upper() in refs for s in senal):
        raise EntradaInvalida(f"fuente de señal desconocida: {sorted(senal)}")
    usados = set(refs)
    nuevo = Circuit(f"{circuito.name}·ps")
    simb: dict = {}
    sust: list = []
    nombres: dict = {}
    for c in circuito.components:
        t = c.type.upper()
        if c.ref in senal or c.ref.upper() in {s.upper() for s in senal}:
            nuevo.add(c)
        elif t == "C":
            ref = _libre(usados, "V", f"C_{c.ref}")
            nuevo.add(Component(ref, "V", parse_quantity("0 V"), {"+": c.pins["1"], "-": c.pins["2"]}))
            nombres[(c.ref, "corto")] = ref
            sust.append(f"{c.ref} → cortocircuito (frecuencia media)")
        elif t == "L":
            sust.append(f"{c.ref} → circuito abierto (frecuencia media)")
        elif t == "V":
            nuevo.add(Component(c.ref, "V", parse_quantity("0 V"), dict(c.pins)))
            sust.append(f"{c.ref} → cortocircuito (fuente de continua anulada)")
        elif t == "I":
            sust.append(f"{c.ref} → circuito abierto (fuente de continua anulada)")
        elif t in ("M", "Q"):
            p = parametros.get(c.ref.upper())
            if not p or "gm" not in p:
                raise EntradaInvalida(f"{c.ref}: falta gm (y rpi si es un BJT) para la pequeña señal")
            if t == "M":
                ctl, sal, com = c.pins["G"], c.pins["D"], c.pins["S"]
                sust.append(f"{c.ref} → gm·vgs entre drenador y fuente" + (" con ro" if "ro" in p else ""))
            else:
                ctl, sal, com = c.pins["B"], c.pins["C"], c.pins["E"]
                if "rpi" not in p:
                    raise EntradaInvalida(f"{c.ref}: un BJT necesita rpi")
                q, s = _valor(p["rpi"], "ohm")
                ref = _libre(usados, "R", f"PI_{c.ref}")
                nuevo.add(Component(ref, "R", q, {"1": ctl, "2": com}))
                nombres[(c.ref, "rpi")] = ref
                if s:
                    simb[ref] = s
                sust.append(f"{c.ref} → rπ entre base y emisor y gm·vbe entre colector y emisor"
                            + (" con ro" if "ro" in p else ""))
            q, s = _valor(p["gm"], "S")
            ref = _libre(usados, "G", f"M_{c.ref}")
            nuevo.add(Component(ref, "G", q, {"+": com, "-": sal}, {"cp": ctl, "cn": com}))
            nombres[(c.ref, "gm")] = ref
            if s:
                simb[ref] = s
            if "ro" in p:
                q, s = _valor(p["ro"], "ohm")
                ref = _libre(usados, "R", f"O_{c.ref}")
                nuevo.add(Component(ref, "R", q, {"1": sal, "2": com}))
                nombres[(c.ref, "ro")] = ref
                if s:
                    simb[ref] = s
        elif t in ("D", "J"):
            raise EntradaInvalida(f"{c.ref}: tipo {t} sin modelo de pequeña señal aquí")
        else:
            nuevo.add(c)
    return CircuitoPS(nuevo, simb, tuple(sust), nombres)


__all__ = ["CircuitoPS", "modelo_pequena_senal"]
