# SPDX-License-Identifier: MIT
"""CI-3 ola 1 (dibujo dinámico, dominio): el esquema se transforma según
el modo de análisis y cada sustitución dice qué cambia y por qué.

P2: las transformaciones son DATOS puros (lista de operaciones sobre un
`Circuit`), no código de pintura. La UI (ola 2) las anima paso a paso;
aquí se calculan, se explican y se comprueban.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

MODOS = (
    "continua", "media_banda", "transitorio", "pequena_senal", "thevenin",
    "fasores", "dos_puertos", "diodo_tramos", "conmutacion",
)

LEYENDAS = {
    "continua": "C abiertos, L cortocircuitadas (régimen permanente DC)",
    "media_banda": "C cortos, L abiertos, fuentes DC a tierra AC",
    "transitorio": "C/L a fuentes con la condición inicial",
    "pequena_senal": "punto Q → circuito incremental (rd, híbrido-π)",
    "thevenin": "toda la red vista como Vth + Rth desde el puerto",
    "fasores": "misma topología en régimen sinusoidal (una frecuencia)",
    "dos_puertos": "misma red con la matriz del cuadripolo calculada",
    "diodo_tramos": "cada diodo según su estado supuesto (ON/OFF/Vγ)",
    "conmutacion": "circuito del tramo con fuentes de estado inicial",
}


@dataclass(frozen=True)
class Sustitucion:
    """Qué sustituye a qué y por qué (una fila de la leyenda animada)."""
    ref: str
    antes: str
    despues: str
    motivo: str


@dataclass(frozen=True)
class Transformacion:
    """El circuito transformado con su explicación y sus datos."""
    modo: str
    circuito: Circuit
    sustituciones: tuple = ()
    aplicable: bool = True
    motivo_no: str = ""
    datos: dict = field(default_factory=dict)

    @property
    def leyenda(self) -> str:
        return LEYENDAS[self.modo]

    def lineas(self) -> list[str]:
        if not self.aplicable:
            return [f"no aplicable: {self.motivo_no}"]
        return [f"{s.ref}: {s.antes} → {s.despues} ({s.motivo})"
                for s in self.sustituciones]


def _nuevo(nombre: str, componentes: list[Component],
           notas: str = "") -> Circuit:
    c = Circuit(nombre)
    c.notes = notas
    for comp in componentes:
        c.add(Component(comp.ref, comp.type, comp.value,
                        dict(comp.pins), dict(comp.parameters),
                        dict(comp.metadata or {})))
    return c


def _funde(circuito: Circuit, queda: str, quita: str) -> Circuit:
    """Cortocircuito: todo lo que iba a `quita` va a `queda`."""
    if queda == quita:
        return circuito
    out = []
    for c in circuito.components:
        pines = {p: (queda if n == quita else n)
                 for p, n in c.pins.items()}
        out.append(Component(c.ref, c.type, c.value, pines,
                             dict(c.parameters), dict(c.metadata or {})))
    return _nuevo(circuito.name, out, circuito.notes)


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _nudos_flotantes(comps: list[Component]) -> list[Component]:
    """Pega a «0» lo que quedó colgando al quitar dinámica/fuentes.

    Si un C sale de media banda, sus nudos quedan con ese pin suelto:
    en el dibujo eso es un cuelgue visible y en el solver un error. El
    pin se suelta y el nudo que queda sin nada desaparece con el nudo.
    """
    if not comps:
        return comps
    uso: dict[str, int] = {}
    for c in comps:
        for net in c.pins.values():
            uso[net] = uso.get(net, 0) + 1
    sueltos = {n for n, k in uso.items() if k <= 1}
    if not sueltos:
        return comps
    out = []
    for c in comps:
        if c.type.upper() in ("V", "E") and all(
                n in sueltos for n in c.pins.values()):
            continue
        pines = {p: (n if n not in sueltos or n in ("0", "GND") else "0")
                 for p, n in c.pins.items()}
        out.append(Component(c.ref, c.type, c.value, pines,
                             dict(c.parameters), dict(c.metadata or {})))
    return out


# ---------------------------------------------------------------------------
# DC: C fuera, L a fuente de 0 V (el equivalente certificado + leyenda)
# ---------------------------------------------------------------------------

def a_continua(circuito: Circuit) -> Transformacion:
    """Régimen permanente DC con la sustitución explicada."""
    from academic_core.domain.engineering.mna.analysis import dc_equivalent
    from academic_core.domain.engineering.mna.errors import InvalidCircuitError
    sust = []
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            sust.append(Sustitucion(
                c.ref, f"C {c.pins['1']}-{c.pins['2']}", "abierto",
                "en continua el condensador cargado no deja pasar"))
        elif t == "L":
            sust.append(Sustitucion(
                c.ref, f"L {c.pins['1']}-{c.pins['2']}",
                "fuente de 0 V (cortocircuito)",
                "en continua la bobina es un hilo"))
    try:
        nuevo = dc_equivalent(circuito)
    except InvalidCircuitError as exc:
        return Transformacion("continua", circuito, (), False, str(exc))
    # segundo camino: sin C y cada L puenteada por una V de 0 V
    tipos = {c.type.upper() for c in nuevo.components}
    ok = "C" not in tipos
    for c in circuito.components:
        if c.type.upper() == "L":
            puentes = [x for x in nuevo.components
                       if x.type.upper() == "V"
                       and set(x.pins.values()) == {c.pins["1"],
                                                    c.pins["2"]}]
            ok = ok and len(puentes) == 1
    if not ok:
        return Transformacion("continua", nuevo, tuple(sust), False,
                              "la estructura no cuadra con lo declarado")
    return Transformacion("continua", nuevo, tuple(sust))


# ---------------------------------------------------------------------------
# Media banda: C a hilo, L fuera, fuentes DC a tierra AC
# ---------------------------------------------------------------------------

def a_media_banda(circuito: Circuit) -> Transformacion:
    """Media banda con cada sustitución registrada."""
    for c in circuito.components:
        if c.type.upper() in ("D", "Q", "M", "J"):
            return Transformacion(
                "media_banda", circuito, (), False,
                f"{c.ref} ({c.type}) pide su incremental: "
                "usa el modo pequena_senal")
    sust: list[Sustitucion] = []
    comps = list(circuito.components)
    for c in circuito.components:
        t = c.type.upper()
        if t == "V" and "ac_mag" not in (c.parameters or {}):
            sust.append(Sustitucion(c.ref, "fuente DC", "cortocircuito",
                                    "en alterna la continua es tierra"))
        elif t == "I" and "ac_mag" not in (c.parameters or {}):
            sust.append(Sustitucion(c.ref, "fuente DC", "abierto",
                                    "en alterna la continua no pasa"))
        elif t == "C":
            sust.append(Sustitucion(c.ref, "condensador", "cortocircuito",
                                    "a media banda el C es un hilo"))
        elif t == "L":
            sust.append(Sustitucion(c.ref, "bobina", "abierto",
                                    "a media banda la L no deja pasar"))
    base = _nuevo(circuito.name, comps, circuito.notes)
    for s in sust:
        comp = next(x for x in base.components if x.ref == s.ref)
        if s.despues == "cortocircuito":
            # el hilo se hace fundiendo sus nudos; el componente se va
            nets = list(comp.pins.values())
            base = _funde(base, nets[0], nets[1])
        base = _nuevo(base.name, [x for x in base.components
                                  if x.ref != s.ref], base.notes)
    # segundo camino: ni C, ni L, ni fuente DC intacta sobreviven
    for c in base.components:
        if c.type.upper() in ("C", "L"):
            return Transformacion("media_banda", base, tuple(sust), False,
                                  f"{c.ref} sobrevivió a la banda")
        if c.type.upper() in ("V", "I") and "ac_mag" not in (
                c.parameters or {}):
            return Transformacion("media_banda", base, tuple(sust), False,
                                  f"fuente DC {c.ref} sobrevivió")
    if not any(n.upper() in ("0", "GND") for n in base.nets):
        return Transformacion("media_banda", base, tuple(sust), False,
                              "la banda se llevó la referencia: la salida "
                              "ha quedado en tierra (ganancia 0)")
    for c in base.components:
        if len(set(c.pins.values())) == 1:
            return Transformacion("media_banda", base, tuple(sust), False,
                                  f"{c.ref} queda con los dos pines en "
                                  f"{list(c.pins.values())[0]}: la banda "
                                  "ha colapsado (ganancia 0)")
    return Transformacion("media_banda", base, tuple(sust))


# ---------------------------------------------------------------------------
# Transitorio y conmutación: C/L a fuentes con condición inicial
# ---------------------------------------------------------------------------

def _a_fuentes(circuito: Circuit, condiciones: dict, modo: str,
               t_txt: str = "") -> Transformacion:
    if not any(c.type.upper() in ("C", "L") for c in circuito.components):
        return Transformacion(modo, circuito, (), False,
                              "sin dinámica que sustituir: el circuito ya "
                              "es el del instante")
    faltan = [c.ref for c in circuito.components
              if c.type.upper() in ("C", "L")
              and c.ref not in (condiciones or {})]
    if faltan:
        return Transformacion(modo, circuito, (), False,
                              f"falta la condición inicial de {faltan}")
    sust: list[Sustitucion] = []
    nuevos: list[Component] = []
    k = 0
    for c in circuito.components:
        t = c.type.upper()
        if t not in ("C", "L"):
            nuevos.append(c)
            continue
        from academic_core.domain.engineering.circuits.contrato import (
            magnitud,
        )
        txt = condiciones[c.ref]
        if t == "C":
            q = magnitud(txt, "V", f"vc({c.ref})")
            k += 1
            nuevos.append(Component(
                f"V{9000 + k}", "V",
                Quantity(q.to_base(), parse_unit("V")),
                {"+": c.pins["1"], "-": c.pins["2"]}))
            sust.append(Sustitucion(
                c.ref, "condensador", f"fuente de {txt} (+ en 1)",
                "el C con carga es una pila que se agota"))
        else:
            q = magnitud(txt, "A", f"il({c.ref})")
            k += 1
            nuevos.append(Component(
                f"I{9000 + k}", "I",
                Quantity(q.to_base(), parse_unit("A")),
                {"+": c.pins["1"], "-": c.pins["2"]}))
            sust.append(Sustitucion(
                c.ref, "bobina", f"fuente de {txt} (1 → 2)",
                "la L con corriente es un chorro que se apaga"))
    nuevo = _nuevo(circuito.name + t_txt, nuevos, circuito.notes)
    ok = not any(x.type.upper() in ("C", "L") for x in nuevo.components)
    if not ok:
        return Transformacion(modo, nuevo, tuple(sust), False,
                              "quedó dinámica sin sustituir")
    return Transformacion(modo, nuevo, tuple(sust),
                          datos={"condiciones": dict(condiciones or {})})


def a_transitorio(circuito: Circuit, condiciones: dict) -> Transformacion:
    """Circuito del instante con C/L a fuentes (condición dada)."""
    return _a_fuentes(circuito, condiciones, "transitorio", "_t0")


def a_conmutacion(circuito: Circuit, condiciones: dict,
                  tramo: str = "") -> Transformacion:
    """Circuito del tramo tras conmutar (misma física, otro instante)."""
    tr = _a_fuentes(circuito, condiciones, "conmutacion",
                    f"_{tramo}" if tramo else "_tramo")
    return Transformacion(tr.modo, tr.circuito, tr.sustituciones,
                          tr.aplicable, tr.motivo_no,
                          {**tr.datos, "tramo": tramo})


# ---------------------------------------------------------------------------
# Pequeña señal: Q por Newton, incremental dibujado y comprobado en AC
# ---------------------------------------------------------------------------

def a_pequena_senal(circuito: Circuit, f: str = "1 kHz") -> Transformacion:
    """Punto Q → circuito incremental con la comprobación en AC.

    D→rd, BJT→híbrido-π, MOS/JFET→G+ro, fuentes DC a tierra AC, C/L
    intactas (su frecuencia la pone el análisis). Sin no linealidad ni
    fuente DC que quitar, no hay nada que transformar.
    """
    from academic_core.domain.engineering.ac.small_signal import (
        solve_small_signal_ac,
    )
    from academic_core.domain.engineering.ac.solution import ACStatus
    from academic_core.domain.engineering.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    hay_nl = any(c.type.upper() in ("D", "Q", "M", "J")
                 for c in circuito.components)
    hay_dc = any(c.type.upper() in ("V", "I")
                 and "ac_mag" not in (c.parameters or {})
                 for c in circuito.components)
    if not hay_nl and not hay_dc:
        return Transformacion("pequena_senal", circuito, (), False,
                              "sin no linealidad ni fuente DC: ya es "
                              "incremental")
    try:
        ss = solve_small_signal_ac(circuito, f)
    except Exception as exc:
        return Transformacion("pequena_senal", circuito, (), False,
                              f"el punto Q no converge: {exc}")
    if ss.status != ACStatus.SOLVED:
        return Transformacion("pequena_senal", circuito, (), False,
                              f"pequeña señal: {ss.status}")
    sust: list[Sustitucion] = []
    nuevos: list[Component] = []
    k = 0

    def fresca(tipo: str) -> str:
        nonlocal k
        k += 1
        return f"{tipo}{9100 + k}"

    for c in circuito.components:
        t = c.type.upper()
        if t == "V" and "ac_mag" not in (c.parameters or {}):
            sust.append(Sustitucion(c.ref, "fuente DC", "tierra AC",
                                    "la continua no suena"))
            nuevos.append(Component(c.ref, "V",
                                    Quantity(Decimal(0), parse_unit("V")),
                                    dict(c.pins), dict(c.parameters),
                                    dict(c.metadata or {})))
        elif t == "I" and "ac_mag" not in (c.parameters or {}):
            sust.append(Sustitucion(c.ref, "fuente DC", "abierto",
                                    "la continua no suena"))
        elif t == "D":
            p = next((x for x in ss.diode_parameters if x.ref == c.ref),
                     None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            r = fresca("R")
            nuevos.append(Component(
                r, "R", Quantity(p.r_d, parse_unit("ohm")),
                {"1": c.pins["A"], "2": c.pins["K"]}))
            sust.append(Sustitucion(c.ref, "diodo", f"{r} = rd",
                                    f"rd = 1/gd con ID0 = {p.i_d0} A"))
        elif t == "Q":
            p = next((x for x in ss.bjt_parameters if x.ref == c.ref),
                     None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            b, e, cc = c.pins["B"], c.pins["E"], c.pins["C"]
            r = fresca("R")
            nuevos.append(Component(
                r, "R", Quantity(p.r_pi, parse_unit("ohm")),
                {"1": b, "2": e}))
            g = fresca("G")
            # convención canónica: la corriente sale del + ; para que el
            # colector se hunda (como en el motor) el + va al emisor
            nuevos.append(Component(
                g, "G", Quantity(p.g_m, parse_unit("S")),
                {"+": e, "-": cc}, {"cp": b, "cn": e}))
            sust.append(Sustitucion(
                c.ref, "BJT", f"{r} + {g} (híbrido-π)",
                f"gm = {p.g_m} S con IC0 = {p.i_c0} A"))
        elif t in ("M", "J"):
            ps = ss.mosfet_parameters if t == "M" else ss.jfet_parameters
            p = next((x for x in ps if x.ref == c.ref), None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            gs = c.pins["G"], c.pins["S"]
            dd = c.pins["D"]
            g = fresca("G")
            # misma convención que en el BJT: el + al fuente, el − al drain
            nuevos.append(Component(
                g, "G", Quantity(p.g_m, parse_unit("S")),
                {"+": gs[1], "-": dd}, {"cp": gs[0], "cn": gs[1]}))
            txt = f"{g} (gm)"
            if getattr(p, "g_ds", Decimal(0)) and p.g_ds > 0:
                r = fresca("R")
                nuevos.append(Component(
                    r, "R", Quantity(1 / p.g_ds, parse_unit("ohm")),
                    {"1": dd, "2": gs[1]}))
                txt += f" + {r} (ro)"
            sust.append(Sustitucion(c.ref, f"{t}MOS" if t == "M" else
                                    "JFET", txt,
                                    f"gm = {p.g_m} S en su punto"))
        else:
            nuevos.append(c)
    nuevo = _nuevo(circuito.name + "_ps",
                   _nudos_flotantes(nuevos), circuito.notes)
    if not any("ac_mag" in (c.parameters or {})
               for c in nuevo.components):
        return Transformacion("pequena_senal", nuevo, tuple(sust), False,
                              "sin fuente de alterna que lo excite: marca "
                              "la fuente con su magnitud de fasor")
    ok, det = _ps_por_ac(circuito, nuevo, f, ss)
    if not ok:
        return Transformacion("pequena_senal", nuevo, tuple(sust), False,
                              det)
    return Transformacion("pequena_senal", nuevo, tuple(sust),
                          datos={"f": f, "ac": det})


def _ps_por_ac(original: Circuit, incremental: Circuit, f: str,
               ss) -> tuple:
    """El incremental excitado en AC contra las tensiones del motor.

    `solve_ac` no lee `ac_mag` (usa el valor DC): en el incremental los
    valores DC SON las magnitudes de fasor, así que se ponen ahí. Se
    compara módulo (5 %) y fase (0.05 rad con distancia circular).
    """
    from academic_core.domain.engineering.ac.solution import ACStatus
    from academic_core.domain.engineering.ac.solver import solve_ac
    from academic_core.domain.engineering.circuits.contrato import (
        con_precision,
    )
    from academic_core.domain.engineering.math.trig import (
        decimal_atan2, decimal_pi,
    )

    def _partes(z):
        # DecimalComplex, RationalComplex o Decimal pelado
        if isinstance(z, Decimal):
            return z, Decimal(0)
        r, i = z.re, z.im
        rd = Decimal(r.numerator) / Decimal(r.denominator) \
            if isinstance(r, Fraction) else r
        id_ = Decimal(i.numerator) / Decimal(i.denominator) \
            if isinstance(i, Fraction) else i
        return rd, id_

    def _nodo(v):
        # NodeVoltage trae .value; NodePhasor trae .phasor
        return getattr(v, "value", getattr(v, "phasor", None))

    try:
        # `solve_ac` no lee `ac_mag` (usa el valor DC): en el incremental
        # el valor DC ES la magnitud del fasor, así que se copia ahí.
        excitados = []
        for c in incremental.components:
            ac = (c.parameters or {}).get("ac_mag", None)
            if c.type.upper() in ("V", "I") and ac is not None and \
                    c.value is not None:
                excitados.append(Component(
                    c.ref, c.type, ac, dict(c.pins),
                    dict(c.parameters), dict(c.metadata or {})))
            else:
                excitados.append(c)
        exc = Circuit(incremental.name + "_ac")
        for c in excitados:
            exc.add(c)
        sol = solve_ac(exc, f)
        if sol.status != ACStatus.SOLVED:
            return False, f"AC del incremental: {sol.status}"
        with con_precision():
            dos_pi = 2 * decimal_pi()
            nodos = {v.node: _nodo(v) for v in sol.node_voltages}
            peor_m, peor_f, nd_m, nd_f = Decimal(0), Decimal(0), "?", "?"
            vistos = []
            vistos = []
            for ph in ss.node_voltages:
                if ph.node not in nodos or ph.node == "0":
                    continue
                a, b = nodos[ph.node], _nodo(ph)
                if a is None or b is None:
                    continue
                ra, ia = _partes(a)
                rb, ib = _partes(b)
                ma, mb = (ra * ra + ia * ia).sqrt(), (
                    rb * rb + ib * ib).sqrt()
                if mb == 0:
                    continue
                vistos.append(ph.node)
                err = abs(ma - mb) / mb
                if nd_m == "?" or err > peor_m:
                    peor_m, nd_m = err, ph.node
                if ma > 0 and mb > 0:
                    fa = decimal_atan2(ia, ra)
                    fb = decimal_atan2(ib, rb)
                    dd = fa - fb
                    if dd > decimal_pi():
                        dd = dd - dos_pi
                    elif dd <= -decimal_pi():
                        dd = dd + dos_pi
                    if nd_f == "?" or abs(dd) > peor_f:
                        peor_f, nd_f = abs(dd), ph.node
            if not vistos:
                return False, "sin nudos que comparar"
            if peor_m > Decimal("0.05"):
                return False, (f"el incremental difiere en módulo en "
                               f"{nd_m} ({peor_m})")
            if peor_f > Decimal("0.05"):
                return False, (f"el incremental difiere en fase en "
                               f"{nd_f} ({peor_f} rad)")
    except Exception as exc_:
        return False, f"AC no corre: {exc_}"
    return True, (f"AC coincide ({len(vistos)} nudos; peor módulo "
                  f"{peor_m} en {nd_m}, peor fase {peor_f} en {nd_f})")


# ---------------------------------------------------------------------------
# Thévenin visto: la red colapsa a Vth + Rth en el puerto
# ---------------------------------------------------------------------------

def a_thevenin(circuito: Circuit, polo_a: str, polo_b: str
               ) -> Transformacion:
    """Toda la red lineal como su equivalente en el puerto dado."""
    from academic_core.domain.engineering.thevenin.analysis import (
        analyze_thevenin,
    )
    from academic_core.domain.engineering.thevenin.port import TheveninPort
    from academic_core.domain.engineering.thevenin.verification import (
        verify_equivalent_with_loads,
    )
    try:
        port = TheveninPort(polo_a, polo_b)
        res = analyze_thevenin(circuito, port)
    except Exception as exc:
        return Transformacion("thevenin", circuito, (), False, str(exc))
    if str(res.status) not in ("EquivalentStatus.SOLVED",
                                 "EquivalentStatus.VERIFIED"):
        return Transformacion("thevenin", circuito, (), False,
                              f"thévenin: {res.status}")

    def _qd(f):
        return Decimal(f.numerator) / Decimal(f.denominator) \
            if isinstance(f, Fraction) else f

    nuevo = Circuit(circuito.name + "_th")
    nuevo.add(Component("V1", "V",
                        Quantity(_qd(res._v_th_exact), parse_unit("V")),
                        {"+": polo_a, "-": polo_b}))
    if res._r_th_exact is not None and res._r_th_exact != 0:
        nuevo.add(Component("R1", "R",
                            Quantity(_qd(res._r_th_exact), parse_unit("ohm")),
                            {"1": polo_a, "2": polo_b}))
    sust = (Sustitucion("red", f"{len(circuito.components)} componentes",
                        f"Vth = {res.v_th.format()}, "
                        f"Rth = {res.r_th.format()}",
                        "vista desde el puerto es indistinguible"),)
    try:
        verifs = verify_equivalent_with_loads(
            circuito, port, res._v_th_exact, res._r_th_exact,
            res.resistance_kind)
        malas = [v for v in verifs if not getattr(v, "passed", True)]
    except Exception as exc:
        return Transformacion("thevenin", nuevo, sust, False,
                              f"cargas de prueba no corren: {exc}")
    if malas:
        return Transformacion("thevenin", nuevo, sust, False,
                              f"{len(malas)} cargas no cuadran")
    return Transformacion("thevenin", nuevo, sust,
                          datos={"Vth": str(res.v_th),
                                 "Rth": str(res.r_th),
                                 "cargas": len(verifs)})


# ---------------------------------------------------------------------------
# Fasores: misma red, una frecuencia (chequeo real, no poesía)
# ---------------------------------------------------------------------------

def a_fasores(circuito: Circuit, f: str) -> Transformacion:
    """El esquema en régimen sinusoidal: topología intacta, convenio fijo."""
    from academic_core.domain.engineering.circuits.contrato import magnitud
    q = magnitud(f, "Hz", "f")
    if q.to_base() <= 0:
        raise EntradaInvalida("f positiva")
    for c in circuito.components:
        fr = (c.parameters or {}).get("frequency", None)
        if fr is not None and str(fr) != f:
            return Transformacion(
                "fasores", circuito, (), False,
                f"{c.ref} va a otra frecuencia ({fr}): el fasorial "
                "pide una sola")
    return Transformacion(
        "fasores", circuito, (),
        datos={"f": f, "convenio": "pico, e^+jωt",
               "nudos": sorted(circuito.nets)})


# ---------------------------------------------------------------------------
# Dos puertos: la matriz del cuadripolo, calculada
# ---------------------------------------------------------------------------

def a_dos_puertos(circuito: Circuit, a1: str, b1: str, a2: str, b2: str,
                  f: str = "1 kHz", parametros: str = "z"
                  ) -> Transformacion:
    """Puertos validados y matriz Z/Y/H/ABCD por el motor."""
    from academic_core.domain.engineering.ac.impedance import PortDefinition
    from academic_core.domain.engineering.ac import twoport as T
    fn = {"z": T.z_parameters, "y": T.y_parameters, "h": T.h_parameters,
          "g": T.g_parameters, "abcd": T.abcd_parameters}.get(
              parametros.strip().lower())
    if fn is None:
        raise EntradaInvalida("parámetros: z, y, h, g o abcd")
    try:
        mat = fn(circuito, PortDefinition(a1, b1), PortDefinition(a2, b2),
                 f)
    except Exception as exc:
        return Transformacion("dos_puertos", circuito, (), False, str(exc))
    vals = {}
    pref = parametros.strip().lower()[0]
    for k in ("a11", "a12", "a21", "a22"):
        e = getattr(mat, k, None)
        if e is None:
            # cada familia nombra sus entradas (z11, y11, h11, ...)
            e = getattr(mat, pref + k[1:], None)
        vals[k] = None if e is None or e.value is None else str(e.value)
    sust = (Sustitucion(f"{a1}/{b1}→{a2}/{b2}", "red completa",
                        f"matriz {parametros}",
                        "desde fuera solo se ven cuatro números"),)
    return Transformacion("dos_puertos", circuito, sust,
                          datos={"matriz": parametros, "valores": vals,
                                 "f": f})


# ---------------------------------------------------------------------------
# Diodo por tramos: ON/OFF/Vγ con topología comprobada
# ---------------------------------------------------------------------------

def a_diodo_tramos(circuito: Circuit, estados: dict) -> Transformacion:
    """Cada diodo según su estado supuesto (hipótesis explícita)."""
    diodos = [c.ref for c in circuito.components
              if c.type.upper() == "D"]
    sin_estado = [r for r in diodos if r not in (estados or {})]
    if sin_estado:
        return Transformacion(
            "diodo_tramos", circuito, (), False,
            f"sin estado supuesto: {sin_estado} (ON, OFF o Vγ)")
    sust: list[Sustitucion] = []
    comps = list(circuito.components)
    k = 0
    for c in circuito.components:
        if c.type.upper() != "D":
            continue
        est = estados[c.ref].strip().lower()
        if est in ("on", "conduce"):
            sust.append(Sustitucion(c.ref, "diodo", "cortocircuito",
                                    "supuesto en conducción"))
        elif est in ("off", "corte"):
            sust.append(Sustitucion(c.ref, "diodo", "abierto",
                                    "supuesto en corte"))
        elif est in ("vγ", "vgamma", "vg", "vγ", "gamma"):
            k += 1
            sust.append(Sustitucion(c.ref, "diodo", f"V{9200 + k} = 0.7 V",
                                    "modelo de batería"))
        else:
            raise EntradaInvalida(
                f"{c.ref}: estado {est!r} (ON, OFF o Vγ)")
    base = _nuevo(circuito.name, comps, circuito.notes)
    for s in sust:
        comp = next(x for x in base.components if x.ref == s.ref)
        if s.despues == "cortocircuito":
            nets = list(comp.pins.values())
            base = _funde(base, nets[0], nets[1])
            base = _nuevo(base.name, [x for x in base.components
                                     if x.ref != s.ref], base.notes)
        elif s.despues == "abierto":
            base = _nuevo(base.name, [x for x in base.components
                                     if x.ref != s.ref], base.notes)
        else:
            a_net, k_net = list(comp.pins.values())
            base = _nuevo(base.name, [x for x in base.components
                                     if x.ref != s.ref], base.notes)
            vref = s.despues.split("=")[0].strip()
            base.add(Component(vref, "V",
                               Quantity(Decimal("0.7"), parse_unit("V")),
                               {"+": a_net, "-": k_net}))
    # segundo camino: la topología final cuadra con los estados
    tipos = {c.ref: c.type.upper() for c in base.components}
    for c in circuito.components:
        if c.type.upper() != "D":
            continue
        est = estados[c.ref].strip().lower()
        if est in ("on", "conduce") and c.ref in tipos:
            return Transformacion("diodo_tramos", base, tuple(sust),
                                  False, f"{c.ref} debió fundirse")
        if est in ("off", "corte") and c.ref in tipos:
            return Transformacion("diodo_tramos", base, tuple(sust),
                                  False, f"{c.ref} debió quitarse")
    return Transformacion("diodo_tramos", base, tuple(sust))


__all__ = ["MODOS", "LEYENDAS", "Sustitucion", "Transformacion",
           "a_continua", "a_media_banda", "a_transitorio", "a_conmutacion",
           "a_pequena_senal", "a_thevenin", "a_fasores", "a_dos_puertos",
           "a_diodo_tramos"]
