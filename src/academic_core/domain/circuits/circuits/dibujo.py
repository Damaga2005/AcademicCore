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

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

MODOS = (
    "continua", "media_banda", "transitorio", "pequena_senal", "thevenin",
    "fasores", "laplace", "laplace_simbolico", "dos_puertos", "diodo_tramos",
    "conmutacion",
)

LEYENDAS = {
    "continua": "C abiertos, L cortocircuitadas (régimen permanente DC)",
    "media_banda": "C cortos, L abiertos, fuentes DC a tierra AC",
    "transitorio": "C/L a fuentes con la condición inicial",
    "pequena_senal": "punto Q → circuito incremental (rd, híbrido-π)",
    "thevenin": "toda la red vista como Vth + Rth desde el puerto",
    "fasores": "misma topología en régimen sinusoidal (una frecuencia)",
    "laplace": "transformado en s real (resistivo): s·L, 1/(s·C) y las c.i. como fuentes",
    "laplace_simbolico": "transformado en s con etiquetas simbólicas: s*L1, 1/(s*C1), V1/s",
    "dos_puertos": "misma red con la matriz del cuadripolo calculada",
    "diodo_tramos": "cada diodo según su estado supuesto (ON/OFF/Vγ)",
    "conmutacion": "circuito del tramo con fuentes de estado inicial",
}


@dataclass(frozen=True)
class Sustitucion:
    """Qué sustituye a qué y por qué (una fila de la leyenda animada).

    ``regla`` es el id fino de la tabla §6.5/§6.6 (``TR-DC-1``…);
    ``destinos`` son las refs nuevas que crea la sustitución (para colocar
    cada una en el hueco del elemento sustituido, §6.9).
    """
    ref: str
    antes: str
    despues: str
    motivo: str
    regla: str = ""
    destinos: tuple = ()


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


# ---------------------------------------------------------------------------
# Paso a paso: la misma transformación como estados completos y reversibles
# ---------------------------------------------------------------------------

# Familia del modo (tabla §6.5/§6.6); cada sustitución lleva además su id
# fino (``Sustitucion.regla``, p. ej. ``TR-SS-5-D``) y aquí solo queda el
# respaldo cuando el modo no declara uno (paso 0, resultado, puertos).
_REGLA = {
    "continua": "M1", "media_banda": "M2a", "pequena_senal": "M2a",
    "transitorio": "M4", "conmutacion": "M4", "thevenin": "M3",
    "fasores": "M5", "laplace": "M6", "laplace_simbolico": "M6",
    "dos_puertos": "M7",
    "diodo_tramos": "M8",
}

# Modos cuyo estado es una red lineal DC: se pueden anotar V de nodo (L3) y
# potencia por elemento (L9) resolviendo el propio paso con el motor.
_MODOS_DC = ("continua", "diodo_tramos", "thevenin")

# Rol de la sustitución para el resaltado: no es el único canal (cada paso
# trae además su descripción textual, §6.10 accesibilidad).
_ROLES = ("changed", "new", "removed", "focus")

_DURACION_BASE = 700     # ms por paso; crece con lo que el paso cambia


def _rol(despues: str) -> str:
    d = (despues or "").strip().lower()
    if d == "abierto":
        return "removed"
    if d in ("cortocircuito", "tierra ac"):
        return "changed"
    return "new"


def _duracion(resaltado: tuple) -> int:
    """Duración del paso para la animación: más elementos, algo más de tiempo."""
    return max(400, min(1600, _DURACION_BASE + 250 * len(resaltado)))


def _region(despues: str) -> str:
    """Etiqueta de región (L4) a partir del destino de la sustitución."""
    d = (despues or "").lower()
    if "cortocircuito" in d:
        return "ON"
    if "abierto" in d:
        return "OFF"
    if "=" in d:
        return "Vγ"
    return "?"


def _dc_resumen(circuito: Circuit):
    """(tensiones de nodo, potencia por elemento) si el paso es DC lineal.

    Devuelve ``None`` cuando el motor no resuelve el estado (circuito no
    lineal o incompleto): la capa simplemente no tiene datos que mostrar.
    """
    if not circuito.components:
        return None
    try:
        from academic_core.domain.circuits.mna.result import SolveStatus
        from academic_core.domain.circuits.mna.solver import solve_linear_dc
        r = solve_linear_dc(circuito)
    except Exception:  # noqa: BLE001 - cualquier rechazo del motor = sin capa
        return None
    if r.status != SolveStatus.SOLVED:
        return None
    tensiones = {nv.node: nv.voltage.format() for nv in r.node_voltages}
    potencia = {ep.ref: ep.power.format() for ep in r.element_powers}
    return tensiones, potencia


def _capas_para(modo: str, circuito: Circuit, s: Sustitucion) -> dict:
    """Datos listos para las capas L3/L4/L7/L9 de un paso (según el modo)."""
    capas: dict = {}
    if modo == "diodo_tramos":
        capas["region"] = {s.ref: _region(s.despues)}
        capas["hipotesis"] = [f"{s.ref}: supuesto {_region(s.despues)}"]
    if modo in _MODOS_DC:
        res = _dc_resumen(circuito)
        if res:
            capas["resultados"], capas["potencia"] = res
    return capas


@dataclass(frozen=True)
class Paso:
    """Un fotograma: estado completo (reversible) y su explicación.

    El circuito es el estado *después* de aplicar la sustitución. Los pasos
    se recorren hacia atrás sin re-calcular nada (cada uno ya es un estado).
    ``capas`` trae los datos listos para dibujar las capas que dependen del
    modo (L3 resultados, L4 región, L7 hipótesis, L9 potencia).
    """
    indice: int
    titulo: str
    regla: str
    circuito: Circuit
    sustitucion: "Sustitucion | None" = None
    motivo: str = ""
    resaltado: tuple = ()                        # ((ref, rol), ...)
    datos: dict = field(default_factory=dict)
    duracion_ms: int = _DURACION_BASE
    easing: str = "ease-in-out"
    capas: dict = field(default_factory=dict)
    origen: str = ""                             # ref sustituida (para colocar lo nuevo)
    destinos: tuple = ()                         # refs creadas por este paso

    @property
    def descripcion(self) -> str:
        """Texto para lector de pantalla (nunca depende solo del color)."""
        if self.sustitucion is None:
            return self.motivo or self.titulo
        s = self.sustitucion
        cola = f" porque {self.motivo}" if self.motivo else ""
        return f"{s.ref} ({s.antes}) → {s.despues}{cola}"

    @property
    def refs(self) -> tuple:
        return tuple(ref for ref, _rol in self.resaltado)


@dataclass(frozen=True)
class Pregunta:
    """Pregunta de tutor para un paso: predecir la sustitución antes de verla."""
    enunciado: str
    opciones: tuple
    correcta: int


# respuestas plausibles para armar los distractores del tutor (§6.10)
_DISTRACTORES = ("abierto", "cortocircuito", "tierra AC",
                 "fuente de 0 V (cortocircuito)", "sin cambio")


def pregunta(paso: Paso) -> "Pregunta | None":
    """Pregunta de tutor de un paso (``None`` si no hay sustitución que predecir)."""
    if paso.sustitucion is None:
        return None
    s = paso.sustitucion
    distractores = [d for d in _DISTRACTORES if d.lower() != s.despues.lower()][:2]
    opciones = tuple(sorted(set(distractores + [s.despues])))
    return Pregunta(
        f"¿Qué le pasa a {s.ref} ({s.antes}) en este modo?",
        opciones, opciones.index(s.despues))


class _Colector:
    """Recoge el estado tras cada sustitución mientras el modo se aplica.

    Es un testigo pasivo: no cambia la transformación, solo fotografía el
    circuito que el propio modo va construyendo. Si el paso a paso y el
    resultado certificado discreparan, ``pasos`` lo detecta al final.
    """

    def __init__(self, circuito: Circuit, modo: str):
        self.modo = modo
        self.pasos: list[Paso] = [Paso(
            0, "M0 original", _REGLA.get(modo, ""), circuito, None,
            "circuito de partida")]

    def paso(self, circuito: Circuit, s: Sustitucion) -> None:
        self.pasos.append(Paso(
            len(self.pasos), f"{s.ref}: {s.antes} → {s.despues}",
            s.regla or _REGLA.get(self.modo, ""), circuito, s, s.motivo,
            ((s.ref, _rol(s.despues)),), duracion_ms=_duracion((s.ref,)),
            capas=_capas_para(self.modo, circuito, s),
            origen=s.ref, destinos=tuple(s.destinos)))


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
    if quita in ("0", "GND"):                 # la referencia no se pierde nunca
        queda, quita = quita, queda
    out = []
    for c in circuito.components:
        pines = {p: (queda if n == quita else n)
                 for p, n in c.pins.items()}
        parametros = {k: (queda if k in ("cp", "cn") and v == quita else v)
                      for k, v in c.parameters.items()}
        out.append(Component(c.ref, c.type, c.value, pines,
                             parametros, dict(c.metadata or {})))
    return _nuevo(circuito.name, out, circuito.notes)


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _nudos_flotantes(comps: list[Component]) -> list[Component]:
    """Limpia lo que quedó colgando al quitar dispositivos y fuentes.

    Una fuente de tensión con los dos bornes al aire se va. Una pieza que
    conserva un borne en el circuito se queda como está: por ella no pasa
    corriente, y atarla a «0» daría otro circuito (la R de puerta de un MOSFET,
    cuyo nodo sigue mandando en ``gm·vgs``, dejaba de existir).
    Solo una fuente de corriente con un borne al aire se ata a «0»: no tiene
    otra solución.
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
        pines = {p: (n if c.type.upper() not in ("I", "G", "F") or n not in sueltos
                     or n in ("0", "GND") else "0")
                 for p, n in c.pins.items()}
        out.append(Component(c.ref, c.type, c.value, pines,
                             dict(c.parameters), dict(c.metadata or {})))
    return out


# ---------------------------------------------------------------------------
# DC: C fuera, L a fuente de 0 V (el equivalente certificado + leyenda)
# ---------------------------------------------------------------------------

def a_continua(circuito: Circuit, _col: "_Colector | None" = None
               ) -> Transformacion:
    """Régimen permanente DC con la sustitución explicada."""
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    numeros = [int("".join(ch for ch in c.ref if ch.isdigit()) or 0)
               for c in circuito.components if c.type.upper() == "V"]
    base_num = max(numeros + [9000])
    from academic_core.domain.circuits.circuits.bobinas_en_continua import corto_en_continua
    if porque := corto_en_continua(circuito):
        return Transformacion("continua", circuito, (), False, porque)
    sust = []
    k = 0
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            sust.append(Sustitucion(
                c.ref, f"C {c.pins['1']}-{c.pins['2']}", "abierto",
                "en continua el condensador cargado no deja pasar", "TR-DC-1"))
        elif t == "L":
            k += 1
            sust.append(Sustitucion(
                c.ref, f"L {c.pins['1']}-{c.pins['2']}",
                "fuente de 0 V (cortocircuito)",
                "en continua la bobina es un hilo", "TR-DC-2",
                (f"V{base_num + k}",)))
    try:
        nuevo = dc_equivalent(circuito)
    except InvalidCircuitError as exc:
        return Transformacion("continua", circuito, (), False, str(exc))
    if _col is not None:
        _replay_continua(circuito, sust, _col)
    # segundo camino: sin C y cada L puenteada por una V de 0 V
    tipos = {c.type.upper() for c in nuevo.components}
    ok = "C" not in tipos
    for c in circuito.components:
        if c.type.upper() == "L":
            aqui = {c.pins["1"], c.pins["2"]}
            puentes = [x for x in nuevo.components
                       if x.type.upper() == "V" and not x.value.value
                       and set(x.pins.values()) == aqui]
            gemelas = [x for x in circuito.components      # las que están en paralelo con ella, y ella; y fuentes de 0 V del dibujo
                       if set(x.pins.values()) == aqui
                       and (x.type.upper() == "L" or x.type.upper() == "V" and not x.value.value)]
            ok = ok and len(puentes) == len(gemelas)
    if not ok:
        return Transformacion("continua", nuevo, tuple(sust), False,
                              "la estructura no cuadra con lo declarado")
    return Transformacion("continua", nuevo, tuple(sust))


def _replay_continua(circuito: Circuit, sust, col: "_Colector") -> None:
    """Fotografía C fuera / L a fuente, en orden, para el paso a paso.

    Es el camino didáctico: no sustituye a ``dc_equivalent`` (que sigue
    siendo el resultado certificado); ``pasos`` comprueba que termina en él.
    """
    base = circuito
    k = 0
    for s in sust:
        comp = next(x for x in base.components if x.ref == s.ref)
        otros = [x for x in base.components if x.ref != s.ref]
        if s.despues == "abierto":
            base = _nuevo(base.name, otros, base.notes)
        else:
            k += 1
            ref = s.destinos[0] if s.destinos else f"V{9000 + k}"
            base = _nuevo(base.name, otros + [Component(
                ref, "V", Quantity(Decimal(0), parse_unit("V")),
                {"+": comp.pins["1"], "-": comp.pins["2"]})], base.notes)
        col.paso(base, s)


# ---------------------------------------------------------------------------
# Media banda: C a hilo, L fuera, fuentes DC a tierra AC
# ---------------------------------------------------------------------------

_NO_LINEALES = ("D", "Q", "M", "J")


def _tiene_alterna(c: Component) -> bool:
    return "ac_mag" in (c.parameters or {})


def a_media_banda(circuito: Circuit, _col: "_Colector | None" = None, *,
                  abiertos=(), modelo_bjt: str = "pi", va: dict | None = None,
                  simplificar: bool = False, conserva=()) -> Transformacion:
    """Media banda con cada sustitución registrada.

    Con diodos o transistores (CI-18) la secuencia empieza por su pequeña señal
    —fuentes de continua a tierra de alterna y cada dispositivo por su
    incremental— y sigue con los C en corto y las L abiertas, todo seguido.

    ``abiertos``: refs de los C que a media banda **no** son de paso (los de
    décimas de pF, que solo cuentan en alta frecuencia) y quedan abiertos.

    Una R que se queda con los dos extremos en el mismo nodo (la de emisor con
    su condensador de desacoplo) no hace nada: se quita y se dice.
    """
    fuera = {str(r).upper() for r in abiertos}
    sobran = fuera - {c.ref.upper() for c in circuito.components if c.type.upper() == "C"}
    if sobran:
        raise EntradaInvalida(f"abiertos: {', '.join(sorted(sobran))} no es un condensador del circuito")
    sust: list[Sustitucion] = []
    previo = circuito
    if any(c.type.upper() in _NO_LINEALES for c in circuito.components):
        ps = a_pequena_senal(circuito, _col=_col, modelo_bjt=modelo_bjt, va=va)
        if not ps.aplicable:
            return Transformacion("media_banda", ps.circuito, ps.sustituciones, False, ps.motivo_no)
        previo = ps.circuito
        sust.extend(ps.sustituciones)
    propias: list[Sustitucion] = []
    for c in previo.components:
        t = c.type.upper()
        if t in ("V", "I") and not _tiene_alterna(c) and previo is circuito:
            propias.append(Sustitucion(c.ref, "fuente DC", "cortocircuito",
                                       "en alterna la continua es tierra", "TR-SS-2")
                           if t == "V" else
                           Sustitucion(c.ref, "fuente DC", "abierto",
                                       "en alterna la continua no pasa", "TR-SS-2"))
        elif t == "C" and c.ref.upper() in fuera:
            propias.append(Sustitucion(c.ref, "condensador", "abierto",
                                       "es tan pequeño que a media banda no deja pasar",
                                       "TR-SS-3"))
        elif t == "C":
            propias.append(Sustitucion(c.ref, "condensador", "cortocircuito",
                                       "a media banda el C es un hilo", "TR-SS-3"))
        elif t == "L":
            propias.append(Sustitucion(c.ref, "bobina", "abierto",
                                       "a media banda la L no deja pasar", "TR-SS-4"))
    base = _nuevo(circuito.name, list(previo.components), circuito.notes)
    unidos: dict[str, str] = {}         # nodo que desaparece → el que ocupa su sitio

    def quita(ref: str, funde: bool) -> None:
        nonlocal base
        comp = next(x for x in base.components if x.ref == ref)
        if funde:                       # el hilo se hace fundiendo sus nodos
            nets = list(comp.pins.values())
            antes = set(base.nets)
            base = _funde(base, nets[0], nets[1])
            for n in antes - set(base.nets):
                otro = nets[0] if n == nets[1] else nets[1]
                unidos.update({k: otro for k, v in unidos.items() if v == n} | {n: otro})
        base = _nuevo(base.name, [x for x in base.components if x.ref != ref], base.notes)

    def aplica(s: Sustitucion) -> None:
        sust.append(s)
        if _col is not None:
            _col.paso(base, s)

    if previo is not circuito:          # las de continua ya son tierra de alterna: sus nodos se unen
        for c in previo.components:
            if c.type.upper() == "V" and not _tiene_alterna(c) and c.value is not None and c.value.value == 0:
                quita(c.ref, True)
    for s in propias:
        quita(s.ref, s.despues == "cortocircuito")
        aplica(s)
    for c in list(base.components):
        if c.type.upper() == "R" and len(set(c.pins.values())) == 1:
            quita(c.ref, False)
            aplica(Sustitucion(c.ref, "resistencia", "sin efecto",
                               "sus dos extremos han quedado en el mismo nodo", "TR-SS-3"))

    if simplificar:                     # TR-SS-7: R en paralelo y en serie, de una en una
        lista = list(base.components)
        k = 0

        def fresca(tipo: str) -> str:
            nonlocal k
            k += 1
            return f"{tipo}{9150 + k}"

        def foto(s: Sustitucion) -> None:
            nonlocal base
            base = _nuevo(base.name, list(lista), base.notes)
            aplica(s)
        modelo = {d.upper() for x in sust if x.regla.startswith("TR-SS-5") for d in x.destinos}
        _asocia_resistencias(base, lista, [], fresca, [unidos.get(str(n), n) for n in conserva or ()], modelo, foto)

    def no(motivo: str) -> Transformacion:
        return Transformacion("media_banda", base, tuple(sust), False, motivo)

    # segundo camino: ni C, ni L, ni fuente DC intacta sobreviven
    for c in base.components:
        if c.type.upper() in ("C", "L"):
            return no(f"{c.ref} sobrevivió a la banda")
        if c.type.upper() in ("V", "I") and not _tiene_alterna(c):
            return no(f"fuente DC {c.ref} sobrevivió")
    if not base.components:
        return no("la banda ha colapsado: no queda ningún elemento (ganancia 0)")
    if not any(n.upper() in ("0", "GND") for n in base.nets):
        return no("la banda se llevó la referencia: la salida ha quedado en tierra (ganancia 0)")
    for c in base.components:
        if len(set(c.pins.values())) == 1:
            return no(f"{c.ref} queda con los dos pines en {list(c.pins.values())[0]}: "
                      "la banda ha colapsado (ganancia 0)")
    if any(_tiene_alterna(c) for c in base.components):
        ok, det, nodos = _banda_por_ac(previo, base, fuera)
        if not ok:
            return no(det)
        return Transformacion("media_banda", base, tuple(sust), datos={"ac": det, "nodos": nodos, "unidos": unidos})
    return Transformacion("media_banda", base, tuple(sust))


def _con_valor(c: Component, v: Decimal) -> Component:
    return Component(c.ref, c.type, Quantity(v, c.value.unit), dict(c.pins),
                     dict(c.parameters), dict(c.metadata or {}))


def _excitado(circuito: Circuit, solo_alterna: bool = True) -> Circuit:
    """``solve_ac`` lee el valor de cada fuente como fasor: se pone ahí el de alterna (con su fase)."""
    out = []
    for c in circuito.components:
        p = c.parameters or {}
        if c.type.upper() in ("V", "I") and "ac_mag" in p:
            mag = p["ac_mag"]
            mag = mag if hasattr(mag, "to_base") else Quantity(Decimal(str(mag)), c.value.unit)
            nuevo = Component(c.ref, c.type, mag, dict(c.pins), dict(p), dict(c.metadata or {}))
            if Decimal(str(p.get("ac_phase") or 0)):
                nuevo.parameters["phase"] = Decimal(str(p["ac_phase"]))
            out.append(nuevo)
        elif c.type.upper() in ("V", "I") and solo_alterna and c.value is not None:
            out.append(_con_valor(c, Decimal(0)))
        else:
            out.append(c)
    return _nuevo(circuito.name + "_ac", out, circuito.notes)


def _fasores_de(circuito: Circuit, f: str) -> dict:
    """``{nodo: (re, im)}`` del circuito ya excitado."""
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.circuits.contrato import magnitud
    # «1k» vale en todos los campos de frecuencia, pero `solve_ac` pide la unidad
    sol = solve_ac(circuito, magnitud(f, "Hz", "f") if isinstance(f, str) else f)
    if sol.status != ACStatus.SOLVED:
        raise EntradaInvalida(f"no se resuelve en alterna: {sol.status.value}")
    out = {}
    for v in sol.node_voltages:
        z = getattr(v, "value", getattr(v, "phasor", None))
        partes = (z, Decimal(0)) if isinstance(z, Decimal) else (z.re, z.im)
        out[str(v.node)] = tuple(_qdec(x) if isinstance(x, Fraction) else x for x in partes)
    return out


def impedancia_entre(circuito: Circuit, a: str, b: str, f: str) -> tuple:
    """``(re, im)`` de la impedancia entre dos nodos, con las fuentes independientes apagadas y 1 A de prueba."""
    from academic_core.domain.circuits.ac.impedance import deactivate_sources
    red = deactivate_sources(circuito)
    usados = {c.ref.upper() for c in red}
    ref = next(f"I{k}" for k in range(9000, 9999) if f"I{k}" not in usados)
    red.append(Component(ref, "I", Quantity(Decimal(1), parse_unit("A")), {"+": a, "-": b}, {}))
    v = _fasores_de(_nuevo(circuito.name + "_z", red, circuito.notes), f)
    cero = (Decimal(0), Decimal(0))
    va, vb = v.get(a, cero), v.get(b, cero)
    return va[0] - vb[0], va[1] - vb[1]


def _banda_por_ac(previo: Circuit, banda: Circuit, abiertos: set) -> tuple:
    """El circuito sin C ni L contra el de antes con los C y L llevados al límite.

    Cada C de paso se hace 10¹² veces mayor (y cada C declarado abierto o cada L
    al revés): las tensiones de los nodos que quedan tienen que coincidir. No
    dice a qué frecuencias vale la aproximación, solo que el redibujado es fiel.
    """
    mil = Decimal(10) ** 12
    limite = _nuevo(previo.name, [
        _con_valor(c, c.value.value * mil) if c.type.upper() == "L"
        or c.type.upper() == "C" and c.ref.upper() not in abiertos
        else _con_valor(c, c.value.value / mil) if c.type.upper() == "C" else c
        for c in previo.components], previo.notes)
    try:
        a = _fasores_de(_excitado(banda), "1 kHz")
        b = _fasores_de(_excitado(limite), "1 kHz")
    except Exception as exc:  # noqa: BLE001 - cualquier rechazo del motor se declara
        return False, f"el circuito de media banda no se resuelve: {exc}", {}
    comunes = [n for n in a if n in b and n.upper() not in ("0", "GND")]
    if not comunes:
        return False, "sin nodos que comparar", {}
    techo = max(max(abs(x) for x in b[n]) for n in comunes) or Decimal(1)
    peor = max(max(abs(x - y) for x, y in zip(a[n], b[n], strict=True)) for n in comunes) / techo
    if peor > Decimal("1e-4"):
        return False, f"el circuito de media banda no coincide con el completo ({peor:.2g})", {}
    return True, f"coincide con el completo con los C y L en el límite ({len(comunes)} nodos)", a


# ---------------------------------------------------------------------------
# Transitorio y conmutación: C/L a fuentes con condición inicial
# ---------------------------------------------------------------------------

def _a_fuentes(circuito: Circuit, condiciones: dict, modo: str,
               t_txt: str = "", _col: "_Colector | None" = None
               ) -> Transformacion:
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
    # se parte del circuito COMPLETO y se sustituye en su sitio: cada paso es
    # un estado completo, no un circuito a medio construir (§6.9)
    nuevos: list[Component] = list(circuito.components)
    k = 0
    for c in circuito.components:
        t = c.type.upper()
        if t not in ("C", "L"):
            continue
        from academic_core.domain.circuits.circuits.contrato import (
            magnitud,
        )
        txt = condiciones[c.ref]
        idx = next(j for j, x in enumerate(nuevos)
                   if x.ref.upper() == c.ref.upper())
        if t == "C":
            q = magnitud(txt, "V", f"vc({c.ref})")
            k += 1
            vref = f"V{9000 + k}"
            nuevos[idx] = Component(
                vref, "V",
                Quantity(q.to_base(), parse_unit("V")),
                {"+": c.pins["1"], "-": c.pins["2"]})
            s = Sustitucion(
                c.ref, "condensador", f"fuente de {txt} (+ en 1)",
                "el C con carga es una pila que se agota",
                "TR-TR-2" if modo == "transitorio" else "TR-TR-5",
                (vref,))
        else:
            q = magnitud(txt, "A", f"il({c.ref})")
            k += 1
            iref = f"I{9000 + k}"
            nuevos[idx] = Component(
                iref, "I",
                Quantity(q.to_base(), parse_unit("A")),
                {"+": c.pins["1"], "-": c.pins["2"]})
            s = Sustitucion(
                c.ref, "bobina", f"fuente de {txt} (1 → 2)",
                "la L con corriente es un chorro que se apaga",
                "TR-TR-2" if modo == "transitorio" else "TR-TR-5",
                (iref,))
        sust.append(s)
        if _col is not None:
            _col.paso(_nuevo(circuito.name + t_txt, list(nuevos),
                             circuito.notes), s)
    nuevo = _nuevo(circuito.name + t_txt, nuevos, circuito.notes)
    ok = not any(x.type.upper() in ("C", "L") for x in nuevo.components)
    if not ok:
        return Transformacion(modo, nuevo, tuple(sust), False,
                              "quedó dinámica sin sustituir")
    return Transformacion(modo, nuevo, tuple(sust),
                          datos={"condiciones": dict(condiciones or {})})


def a_transitorio(circuito: Circuit, condiciones: dict,
                  _col: "_Colector | None" = None) -> Transformacion:
    """Circuito del instante con C/L a fuentes (condición dada)."""
    return _a_fuentes(circuito, condiciones, "transitorio", "_t0", _col)


def a_conmutacion(circuito: Circuit, condiciones: dict,
                  tramo: str = "", _col: "_Colector | None" = None
                  ) -> Transformacion:
    """Circuito del tramo tras conmutar (misma física, otro instante)."""
    tr = _a_fuentes(circuito, condiciones, "conmutacion",
                    f"_{tramo}" if tramo else "_tramo", _col)
    return Transformacion(tr.modo, tr.circuito, tr.sustituciones,
                          tr.aplicable, tr.motivo_no,
                          {**tr.datos, "tramo": tramo})


# ---------------------------------------------------------------------------
# Pequeña señal: Q por Newton, incremental dibujado y comprobado en AC
# ---------------------------------------------------------------------------

def _punto_q(ss) -> dict:
    """Punto Q por dispositivo, para el contexto del grafo (§6.4)."""
    pq = {
        "diodo": {p.ref: {"Vd0": str(p.v_d0), "Id0": str(p.i_d0),
                          "rd": str(p.r_d), "tipo": p.kind}
                  for p in ss.diode_parameters},
        "bjt": {p.ref: {"Vbe0": str(p.v_be0), "Vce0": str(p.v_ce0),
                        "Ic0": str(p.i_c0), "Ib0": str(p.i_b0),
                        "gm": str(p.g_m), "rpi": str(p.r_pi)}
                for p in ss.bjt_parameters},
        "mosfet": {p.ref: {"region": p.region, "Vgs0": str(p.v_gs0),
                           "Vds0": str(p.v_ds0), "Id0": str(p.i_d0),
                           "gm": str(p.g_m), "gds": str(p.g_ds)}
                   for p in ss.mosfet_parameters},
        "jfet": {p.ref: {"region": p.region, "Vgs0": str(p.v_gs0),
                         "Vds0": str(p.v_ds0), "Id0": str(p.i_d0),
                         "gm": str(p.g_m), "gds": str(p.g_ds)}
                 for p in ss.jfet_parameters},
    }
    return {k: v for k, v in pq.items() if v}


MODELOS_BJT = ("pi", "T")


def _asocia_resistencias(original: Circuit, nuevos: list, base: list, fresca,
                         conserva, modelo: set, foto=None) -> list:
    """TR-SS-7 (ola 53): asociaciones serie/paralelo de R, una por paso, sobre las dos listas.

    - **Paralelo**: dos R entre los mismos dos nodos. Un nodo a tierra de alterna
      (una fuente de tensión a 0 V sin ``ac_mag`` contra «0», lo que deja TR-SS-2)
      cuenta como «0»: así sale la ``R1 ∥ R2`` de la base.
    - **Serie**: un nodo que tocan solo dos terminales, de dos R distintas. Solo
      se quita un nodo que en el **original** no tocaba más que resistencias, ni
      es nodo de control de una fuente dependiente, ni se pidió conservar.

    Las piezas del **modelo** de un dispositivo (``rπ``, ``ro``, ``rbb′``…: las
    que crea TR-SS-5) no se asocian: perderlas en una R equivalente borraría el
    modelo del dibujo, aunque fuese exacto.

    Lo mismo se aplica a ``base`` (el incremental que se compara con el motor),
    con las mismas reglas.
    """
    tierra_ac = set()
    for c in nuevos:
        if c.type.upper() == "V" and "ac_mag" not in (c.parameters or {}) and \
                c.value is not None and c.value.value == 0 and "0" in c.pins.values():
            tierra_ac.update(n for n in c.pins.values() if n != "0")
    funcionales = {n for c in original.components if c.type.upper() != "R"
                   for n in c.pins.values()}
    protegidos = {str(n) for n in conserva} | {"0"} | funcionales

    def eq(n):
        return "0" if n in tierra_ac else n

    def control(lista):
        out = set()
        for c in lista:
            for k in ("cp", "cn"):
                v = (c.parameters or {}).get(k)
                if v is not None:
                    out.add(str(v))
        return out

    def asociable(c):
        return c.type.upper() == "R" and c.value is not None and c.ref.upper() not in modelo

    def un_paso(lista):
        rs = [c for c in lista if asociable(c)]
        vistos: dict = {}
        for c in rs:
            a, b = eq(c.pins["1"]), eq(c.pins["2"])
            if a == b:
                continue
            clave = frozenset((a, b))
            if clave in vistos:
                return ("p", vistos[clave], c)
            vistos[clave] = c
        ctl = control(lista)
        toques: dict = {}
        for c in lista:
            for n in c.pins.values():
                toques.setdefault(n, []).append(c)
        for n, cs in toques.items():
            if n in protegidos or n in ctl or n in tierra_ac or len(cs) != 2:
                continue
            x, y = cs
            if x is y or not asociable(x) or not asociable(y):
                continue
            return ("s", x, y, n)
        return None

    def aplica(lista, op, ref_nuevo):
        ohmios = parse_unit("ohm")
        if op[0] == "p":
            _t, x, y = op
            vx, vy = Decimal(x.value.to_base()), Decimal(y.value.to_base())
            valor = vx * vy / (vx + vy)
            pines = {"1": eq(x.pins["1"]), "2": eq(x.pins["2"])}
        else:
            _t, x, y, n = op
            valor = Decimal(x.value.to_base()) + Decimal(y.value.to_base())
            ex = x.pins["1"] if x.pins["2"] == n else x.pins["2"]
            ey = y.pins["1"] if y.pins["2"] == n else y.pins["2"]
            pines = {"1": ex, "2": ey}
        j = min(i for i, c in enumerate(lista) if c is x or c is y)
        lista[:] = [c for c in lista if c is not x and c is not y]
        lista.insert(j, Component(ref_nuevo, "R", Quantity(valor, ohmios), pines))
        # una fuente anulada (tierra de alterna) que se queda sola en su nodo ya no
        # marca nada: se quita (si no, el nodo queda colgando de ella y el MNA de
        # alterna lo da por singular)
        for c in list(lista):
            if c.type.upper() == "V" and "ac_mag" not in (c.parameters or {}) and \
                    c.value is not None and c.value.value == 0:
                otros = [n for n in c.pins.values() if n != "0"]
                if otros and not any(o is not c and otros[0] in o.pins.values() for o in lista):
                    lista.remove(c)
        return valor

    pasos = []
    for _ in range(len(nuevos) + 1):
        op = un_paso(nuevos)
        if op is None:
            break
        r = fresca("R")
        x, y = op[1], op[2]
        valor = aplica(nuevos, op, r)
        if op[0] == "p":
            s_ = Sustitucion(f"{x.ref}∥{y.ref}", f"{x.ref} ∥ {y.ref}", f"{r} = {valor} Ω",
                             f"{x.ref}·{y.ref}/({x.ref} + {y.ref}) = {valor} Ω",
                             "TR-SS-7-P", (r,))
        else:
            s_ = Sustitucion(f"{x.ref}+{y.ref}", f"{x.ref} + {y.ref} (serie por {op[3]})",
                             f"{r} = {valor} Ω", f"{x.ref} + {y.ref} = {valor} Ω",
                             "TR-SS-7-S", (r,))
        pasos.append(s_)
        if foto is not None:
            foto(s_)
    k = 0
    for _ in range(len(base) + 1):
        op = un_paso(base)
        if op is None:
            break
        k += 1
        aplica(base, op, f"R{8900 + k}")
    return pasos


def _por_pieza(valores, unidad: str, nombre: str, bjts: set) -> dict:
    """``{"Q1": "50 V"}`` → ``{"Q1": Decimal}`` en unidades base, con su comprobación."""
    from academic_core.domain.circuits.units import parse_quantity
    out = {}
    for ref, v in (valores or {}).items():
        r = str(ref).upper()
        if r not in bjts:
            raise EntradaInvalida(f"{nombre}: {ref} no es un BJT del circuito")
        cant = v if hasattr(v, "to_base") else parse_quantity(str(v) if not isinstance(
            v, (int, float, Decimal)) else f"{v} {unidad}")
        x = Decimal(cant.to_base())
        if x <= 0:
            raise EntradaInvalida(f"{nombre} de {ref} tiene que ser positiva")
        out[r] = x
    return out


def a_pequena_senal(circuito: Circuit, f: str = "1 kHz",
                    _col: "_Colector | None" = None, *, modelo_bjt: str = "pi",
                    va: dict | None = None, rbb: dict | None = None,
                    simplificar: bool = False, conserva=()) -> Transformacion:
    """Punto Q → circuito incremental con la comprobación en AC.

    D→rd, BJT→híbrido-π, MOS/JFET→G+ro, fuentes DC a tierra AC, C/L
    intactas (su frecuencia la pone el análisis). Sin no linealidad ni
    fuente DC que quitar, no hay nada que transformar.

    Ola 53 (§9.4.2, opcionales del BJT):

    - ``modelo_bjt="T"``: equivalente en T (``re = α/gm`` de base a emisor y
      ``gm·v_be`` de colector a base) en vez del híbrido-π. Es el mismo
      circuito visto desde fuera, así que pasa la misma comprobación en AC.
    - ``va={"Q1": "50 V"}``: ``ro = VA/IC`` entre colector y emisor. El
      Ebers-Moll del motor **no** tiene Early (ni admite ``VA`` en la pieza):
      el punto Q es el de sin Early y ``ro`` se añade después, como en los libros.
    - ``rbb={"Q1": "200 ohm"}``: ``rbb′`` en serie con la base.

    Con ``ro`` o ``rbb′`` el incremental ya no es el del motor: la
    comprobación en AC se hace sobre el incremental **sin** esos añadidos y
    ``datos["hipotesis_bjt"]`` lo dice.

    ``simplificar=True`` (TR-SS-7, ola 53): al final, asocia resistencias en
    paralelo y en serie, una asociación por paso (ver ``_asocia_resistencias``).
    Es exacto, así que el resultado pasa la misma comprobación en AC. Miller y
    la reflexión de impedancias (las otras dos partes de TR-SS-7) **no** se hacen.
    """
    if modelo_bjt not in MODELOS_BJT:
        raise EntradaInvalida(f"modelo del BJT: uno de {MODELOS_BJT}")
    bjts = {c.ref.upper() for c in circuito.components if c.type.upper() == "Q"}
    va = _por_pieza(va, "V", "VA", bjts)
    rbb = _por_pieza(rbb, "ohm", "rbb′", bjts)
    from academic_core.domain.circuits.ac.small_signal import (
        solve_small_signal_ac,
    )
    from academic_core.domain.circuits.ac.solution import ACStatus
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
    # circuito COMPLETO con las sustituciones en su sitio: cada paso dibuja
    # el estado entero (§6.9), no solo lo ya procesado
    nuevos: list[Component] = list(circuito.components)
    # el mismo incremental sin ro ni rbb′: el que se compara con el motor
    base: list[Component] = list(circuito.components)
    hip_bjt: list[str] = []
    hay_extras = False
    k = 0

    def fresca(tipo: str) -> str:
        nonlocal k
        k += 1
        return f"{tipo}{9100 + k}"

    def _sustituye(ref: str, *reemplazos: Component, en_base=None) -> None:
        for lista, comps in ((nuevos, reemplazos),
                             (base, reemplazos if en_base is None else en_base)):
            j = next(i for i, x in enumerate(lista)
                     if x.ref.upper() == ref.upper())
            del lista[j]
            for off, comp in enumerate(comps):
                lista.insert(j + off, comp)

    def _foto(s: Sustitucion) -> None:
        if _col is not None:
            _col.paso(_nuevo(circuito.name + "_ps", list(nuevos),
                             circuito.notes), s)

    for c in circuito.components:
        t = c.type.upper()
        if t == "V" and "ac_mag" not in (c.parameters or {}):
            s = Sustitucion(c.ref, "fuente DC", "tierra AC",
                            "la continua no suena", "TR-SS-2")
            sust.append(s)
            _sustituye(c.ref, Component(
                c.ref, "V", Quantity(Decimal(0), parse_unit("V")),
                dict(c.pins), dict(c.parameters), dict(c.metadata or {})))
            _foto(s)
        elif t == "I" and "ac_mag" not in (c.parameters or {}):
            s = Sustitucion(c.ref, "fuente DC", "abierto",
                            "la continua no suena", "TR-SS-2")
            sust.append(s)
            _sustituye(c.ref)
            _foto(s)
        elif t == "D":
            p = next((x for x in ss.diode_parameters if x.ref == c.ref),
                     None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            r = fresca("R")
            _sustituye(c.ref, Component(
                r, "R", Quantity(p.r_d, parse_unit("ohm")),
                {"1": c.pins["A"], "2": c.pins["K"]}))
            s = Sustitucion(c.ref, "diodo", f"{r} = rd",
                            f"rd = 1/gd con ID0 = {p.i_d0} A",
                            "TR-SS-5-D", (r,))
            sust.append(s)
            _foto(s)
        elif t == "Q":
            p = next((x for x in ss.bjt_parameters if x.ref == c.ref),
                     None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            b, e, cc = c.pins["B"], c.pins["E"], c.pins["C"]
            ohm, siemens = parse_unit("ohm"), parse_unit("S")
            r_bb = rbb.get(c.ref.upper())
            va_q = va.get(c.ref.upper())
            bi = f"{c.ref.lower()}_bi" if r_bb is not None else b   # la base interna b′

            def _nucleo(bb: str) -> list:
                if modelo_bjt == "T":
                    # re = α/gm = rπ/(β+1); la fuente gm·v_b′e va de colector a base
                    re_ = p.r_pi * p.g_m / (p.g_m * p.r_pi + 1) / p.g_m
                    return [Component(r, "R", Quantity(re_, ohm), {"1": bb, "2": e}),
                            Component(g, "G", Quantity(p.g_m, siemens),
                                      {"+": bb, "-": cc}, {"cp": bb, "cn": e})]
                # convención canónica: la corriente sale del + ; para que el
                # colector se hunda (como en el motor) el + va al emisor
                return [Component(r, "R", Quantity(p.r_pi, ohm), {"1": bb, "2": e}),
                        Component(g, "G", Quantity(p.g_m, siemens),
                                  {"+": e, "-": cc}, {"cp": bb, "cn": e})]
            r = fresca("R")
            g = fresca("G")
            comps = _nucleo(bi)
            dest = [r, g]
            if r_bb is not None:
                rb_ref = fresca("R")
                comps.insert(0, Component(rb_ref, "R", Quantity(r_bb, ohm), {"1": b, "2": bi}))
                dest.insert(0, rb_ref)
            if va_q is not None:
                ro_ref = fresca("R")
                comps.append(Component(ro_ref, "R", Quantity(va_q / abs(p.i_c0), ohm),
                                       {"1": cc, "2": e}))
                dest.append(ro_ref)
                hip_bjt.append(f"{c.ref}: ro = VA/IC = {va_q} V / {abs(p.i_c0)} A con el punto Q "
                               "sin Early (el Ebers-Moll del motor no lo tiene)")
            if r_bb is not None:
                hip_bjt.append(f"{c.ref}: rbb′ = {r_bb} Ω en serie con la base "
                               "(el motor no la tiene)")
            hay_extras = hay_extras or r_bb is not None or va_q is not None
            _sustituye(c.ref, *comps, en_base=_nucleo(b))
            nombre = "equivalente en T" if modelo_bjt == "T" else "híbrido-π"
            extras = (" + rbb′" if r_bb is not None else "") + (" + ro" if va_q is not None else "")
            s = Sustitucion(
                c.ref, "BJT", f"{' + '.join(dest)} ({nombre}{extras})",
                f"gm = {_cifras(p.g_m, 'S')} con IC0 = {_cifras(p.i_c0, 'A')}",
                "TR-SS-5-Q-T" if modelo_bjt == "T" else "TR-SS-5-Q", tuple(dest))
            sust.append(s)
            _foto(s)
        elif t in ("M", "J"):
            ps = ss.mosfet_parameters if t == "M" else ss.jfet_parameters
            p = next((x for x in ps if x.ref == c.ref), None)
            if p is None:
                return Transformacion("pequena_senal", circuito, (), False,
                                      f"sin parámetros para {c.ref}")
            gs = c.pins["G"], c.pins["S"]
            dd = c.pins["D"]
            g = fresca("G")
            dests = [g]
            # misma convención que en el BJT: el + al fuente, el − al drain
            comps = [Component(
                g, "G", Quantity(p.g_m, parse_unit("S")),
                {"+": gs[1], "-": dd}, {"cp": gs[0], "cn": gs[1]})]
            txt = f"{g} (gm)"
            if getattr(p, "g_ds", Decimal(0)) and p.g_ds > 0:
                r = fresca("R")
                dests.append(r)
                comps.append(Component(
                    r, "R", Quantity(1 / p.g_ds, parse_unit("ohm")),
                    {"1": dd, "2": gs[1]}))
                txt += f" + {r} (ro)"
            _sustituye(c.ref, *comps)
            s = Sustitucion(c.ref, f"{t}MOS" if t == "M" else
                            "JFET", txt,
                            f"gm = {_cifras(p.g_m, 'S')} en su punto",
                            f"TR-SS-5-{t}", tuple(dests))
            sust.append(s)
            _foto(s)
    if simplificar:
        modelo = {d.upper() for x in sust if x.regla.startswith("TR-SS-5") for d in x.destinos}
        sust.extend(_asocia_resistencias(circuito, nuevos, base, fresca, conserva or (),
                                         modelo, _foto))
    nuevo = _nuevo(circuito.name + "_ps",
                   _nudos_flotantes(nuevos), circuito.notes)
    if not any("ac_mag" in (c.parameters or {})
               for c in nuevo.components):
        return Transformacion("pequena_senal", nuevo, tuple(sust), False,
                              "sin fuente de alterna que lo excite: marca "
                              "la fuente con su magnitud de fasor")
    # Tierras virtuales: nodos (no tierra física ni rail de alimentación DC)
    # cuya tensión de alterna es ~0 (§6.4). Solo pequeña señal.
    comprobado = nuevo if not hay_extras else _nuevo(
        circuito.name + "_ps", _nudos_flotantes(base), circuito.notes)
    ok, det = _ps_por_ac(circuito, comprobado, f, ss)
    if not ok:
        return Transformacion("pequena_senal", nuevo, tuple(sust), False,
                              det)
    supply_rails = set()
    for c in circuito.components:
        if c.type.upper() in ("V", "I") and "ac_mag" not in (c.parameters or {}):
            for n in (c.pins or {}).values():
                supply_rails.add(str(n))
    virtuales = []
    for nv in getattr(ss, "node_voltages", ()) or ():
        node = nv.node
        if node is None:
            continue
        ns = str(node)
        if ns.upper() in ("0", "GND") or ns in supply_rails:
            continue
        ph = getattr(nv, "phasor", None)
        val = ph if not hasattr(ph, "value") else ph.value
        if val is None:
            continue
        try:
            mag2 = val.re * val.re + val.im * val.im
        except Exception:
            continue
        if mag2 < (Decimal("1e-9") ** 2):
            virtuales.append(ns)
    return Transformacion("pequena_senal", nuevo, tuple(sust),
                          datos={"f": f, "ac": det,
                                 "hipotesis_bjt": tuple(hip_bjt),
                                 "comprobado_sin_extras": hay_extras,
                                 "punto_q": _punto_q(ss),
                                 "virtual_grounds": tuple(sorted(virtuales))})


def _ps_por_ac(original: Circuit, incremental: Circuit, f: str,
               ss) -> tuple:
    """El incremental excitado en AC contra las tensiones del motor.

    `solve_ac` no lee `ac_mag` (usa el valor DC): en el incremental los
    valores DC SON las magnitudes de fasor, así que se ponen ahí. Se
    compara módulo (5 %) y fase (0.05 rad con distancia circular).
    """
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.circuits.contrato import (
        con_precision,
    )
    from academic_core.domain.circuits.math.trig import (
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
                return False, "sin nodos que comparar"
            if peor_m > Decimal("0.05"):
                return False, (f"el incremental difiere en módulo en "
                               f"{nd_m} ({peor_m})")
            if peor_f > Decimal("0.05"):
                return False, (f"el incremental difiere en fase en "
                               f"{nd_f} ({peor_f} rad)")
    except Exception as exc_:
        return False, f"AC no corre: {exc_}"
    return True, (f"AC coincide ({len(vistos)} nodos; peor módulo "
                  f"{peor_m} en {nd_m}, peor fase {peor_f} en {nd_f})")


# ---------------------------------------------------------------------------
# Thévenin visto: la red colapsa a Vth + Rth en el puerto
# ---------------------------------------------------------------------------

def a_thevenin(circuito: Circuit, polo_a: str, polo_b: str,
               _col: "_Colector | None" = None
               ) -> Transformacion:
    """Toda la red lineal como su equivalente en el puerto dado."""
    from academic_core.domain.circuits.thevenin.analysis import (
        analyze_thevenin,
    )
    from academic_core.domain.circuits.thevenin.port import TheveninPort
    from academic_core.domain.circuits.thevenin.verification import (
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
                              "entre esos dos nodos no hay un equivalente de Thévenin: o están al aire, o la red "
                              "que se ve desde ellos no tiene una solución única")

    def _qd(f):
        return Decimal(f.numerator) / Decimal(f.denominator) \
            if isinstance(f, Fraction) else f

    nuevo = Circuit(circuito.name + "_th")
    con_r = res._r_th_exact is not None and res._r_th_exact != 0
    # Vth en serie con Rth hasta el puerto: el nodo entre las dos es interno (CI-16)
    dentro = "th"
    while dentro in circuito.nets:
        dentro += "_"
    nuevo.add(Component("V1", "V",
                        Quantity(_qd(res._v_th_exact), parse_unit("V")),
                        {"+": dentro if con_r else polo_a, "-": polo_b}))
    dests = ["V1"]
    if con_r:
        nuevo.add(Component("R1", "R",
                            Quantity(_qd(res._r_th_exact), parse_unit("ohm")),
                            {"1": dentro, "2": polo_a}))
        dests.append("R1")
    sust = (Sustitucion("red", f"{len(circuito.components)} componentes",
                        f"Vth = {res.v_th.format()}, "
                        f"Rth = {res.r_th.format()}",
                        "vista desde el puerto es indistinguible",
                        "TR-TH-2", tuple(dests)),)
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
                                 "vth": _qd(res._v_th_exact),
                                 "rth": _qd(res._r_th_exact or 0),
                                 "cargas": len(verifs)})


# ---------------------------------------------------------------------------
# Fasores: misma red, una frecuencia (chequeo real, no poesía)
# ---------------------------------------------------------------------------

def _cifras(v: Decimal, unidad: str) -> str:
    from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
    return magnitud(v, unidad)


def a_fasores(circuito: Circuit, f: str,
              _col: "_Colector | None" = None) -> Transformacion:
    """El esquema en régimen sinusoidal: misma topología, cada elemento por su impedancia (CI-19).

    La R se queda en R, el C pasa a ``1/(jωC)`` y la L a ``jωL``; cada fuente, a
    su fasor. Si ninguna fuente dice su alterna (``AC 1``), su valor se toma como
    amplitud, y se declara. Con alguna de alterna, las de continua valen 0: a esta
    frecuencia no hay continua. ``datos["nodos"]`` son los fasores ya resueltos.
    Los dispositivos no lineales entran por su pequeña señal.
    """
    from academic_core.domain.circuits.circuits.contrato import con_precision, magnitud
    from academic_core.domain.circuits.math.trig import decimal_pi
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
    sust: list[Sustitucion] = []
    base = circuito
    if any(c.type.upper() in _NO_LINEALES for c in circuito.components):
        ps = a_pequena_senal(circuito, f, _col=_col)
        if not ps.aplicable:
            return Transformacion("fasores", ps.circuito, ps.sustituciones, False, ps.motivo_no)
        base = ps.circuito
        sust.extend(ps.sustituciones)
    alterna = any(_tiene_alterna(c) for c in base.components)
    zetas: dict = {}
    fuentes: dict = {}
    with con_precision():
        w = 2 * decimal_pi() * q.to_base()
        for c in base.components:
            t = c.type.upper()
            if t in ("C", "L", "R") and c.value is not None:
                v = Decimal(c.value.to_base())
                if t == "C" and v == 0:
                    return Transformacion("fasores", circuito, tuple(sust), False, f"{c.ref} vale 0: no tiene impedancia")
                zetas[c.ref] = (v, Decimal(0)) if t == "R" else (Decimal(0), -1 / (w * v) if t == "C" else w * v)
                x = zetas[c.ref][0 if t == "R" else 1]
                signo = "" if t == "R" else "−j" if t == "C" else "j"
                s = Sustitucion(c.ref, {"C": "condensador", "L": "bobina", "R": "resistencia"}[t],
                                f"Z = {signo}{_cifras(abs(x), 'Ω')}",
                                {"C": "Z = 1/(jωC): la corriente adelanta 90° a la tensión",
                                 "L": "Z = jωL: la corriente retrasa 90° a la tensión",
                                 "R": "una resistencia es igual a cualquier frecuencia"}[t], "TR-F-1")
            elif t in ("V", "I") and c.value is not None:
                p = c.parameters or {}
                if base is not circuito and not _tiene_alterna(c):
                    continue                       # la pequeña señal ya la ha puesto a cero
                mag = p.get("ac_mag", c.value)
                mag = Decimal(mag.to_base() if hasattr(mag, "to_base") else str(mag))
                fase = Decimal(str(p.get("ac_phase") or 0))
                if alterna and not _tiene_alterna(c):
                    mag = Decimal(0)
                fuentes[c.ref] = (mag, fase)
                motivo = ("a esta frecuencia no hay continua" if alterna and not _tiene_alterna(c) else
                          "su amplitud y su fase" if alterna else
                          "no dice su alterna: se toma su valor como amplitud")
                s = Sustitucion(c.ref, "fuente", f"fasor {_cifras(mag, 'V' if t == 'V' else 'A')} ∠ {fase.normalize():f}°",
                                motivo, "TR-F-1")
            else:
                continue
            sust.append(s)
            if _col is not None:
                _col.paso(base, s)
    datos = {"f": f, "convenio": "pico, e^+jωt", "nudos": sorted(circuito.nets),
             "impedancias": zetas, "fuentes": fuentes}
    try:
        datos["nodos"] = _fasores_de(_excitado(base, solo_alterna=alterna), f)
    except Exception as exc:  # noqa: BLE001 - el esquema vale aunque la red no tenga solución
        datos["sin_nodos"] = str(exc)
    return Transformacion("fasores", base, tuple(sust), datos=datos)


# ---------------------------------------------------------------------------
# Dominio s: el transformado en s real, dibujado (§6.6.5, TR-S-1)
# ---------------------------------------------------------------------------

def _inicial_en_s(circuito: Circuit, condiciones: dict | None) -> dict:
    """Las condiciones iniciales como `Fraction` en unidades base (V, A).

    Acepta lo que se escribe: un número (`Fraction`/`int`), un `Quantity` o un
    texto con unidad (`«3 V»`, `«2 mA»`), como hacen los modos de dibujo.
    """
    from academic_core.domain.circuits.circuits.contrato import magnitud

    unidades = {c.ref.upper(): ("V" if c.type.upper() == "C" else "A")
                for c in circuito.components if c.type.upper() in ("C", "L")}
    out: dict = {}
    for k, v in (condiciones or {}).items():
        ref = str(k).upper()
        u = unidades.get(ref)
        if u is None:      # no hay tal almacenador: se ignora el dato sobrante
            continue
        if isinstance(v, bool):
            raise EntradaInvalida(f"{ref}: un booleano no es una condición "
                                  f"inicial")
        if isinstance(v, float):
            # P1 también aquí: un float ya viene redondeado; se dice con la
            # forma buena en vez de arrastrarlo.
            raise EntradaInvalida(
                f"{ref} llegó como float ({v!r}); el dominio calcula exacto. "
                f"Escríbelo como texto («0,5 V») o como fracción exacta")
        if isinstance(v, Quantity):
            out[ref] = Fraction(v.to_base())
        elif isinstance(v, str):
            out[ref] = Fraction(magnitud(v, u, ref).to_base())
        else:
            out[ref] = Fraction(v)
    return out


def a_laplace(circuito: Circuit, s, condiciones: dict | None = None,
              escalon: bool = True, _col: "_Colector | None" = None
              ) -> Transformacion:
    """El circuito transformado en un `s` **real**, dibujado (M6, §6.6.5).

    En `s` real toda impedancia es una resistencia (`s·L`, `1/(s·C)`) y cada
    condición inicial es una fuente, así que el transformado se vuelve
    **resistivo** y se dibuja con sus valores exactos: es el **mismo** circuito
    que resuelve el segundo camino de §4.8/§4.12 (`circuito_en_s`), del que
    esta vista toma su paso a paso. Pedir un `s` real (y no la variable
    simbólica) es lo que cabe en el modelo de dibujo —`Component.value` es un
    número—; la vista **simbólica** (`s·L` como etiqueta del símbolo) pide el
    grafo de valores simbólicos de §6.4, y aquí se **declara** en vez de
    dibujar algo que no es.
    """
    from academic_core.domain.circuits.circuits.laplace_circuito import (
        TIPOS, TIPOS_DEPENDIENTES, circuito_en_s,
    )
    from academic_core.domain.circuits.circuits.solver import resolver_dc

    fuera = sorted({c.type.upper() for c in circuito.components
                    if c.type.upper() not in TIPOS + TIPOS_DEPENDIENTES})
    if fuera:
        return Transformacion(
            "laplace", circuito, (), False,
            f"el transformado a s cubre R, L, C, V, I, E, G, H, F, O y T; "
            f"fuera: {', '.join(fuera)} (eso es CI-9/CI-5)")
    try:
        sigma = Fraction(str(s).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise EntradaInvalida(f"s: un número real (dado {s!r})")
    if sigma <= 0:
        raise EntradaInvalida("s real positiva (donde el transformado es "
                              "resistivo y se dibuja)")
    iniciales = _inicial_en_s(circuito, condiciones)

    sust: list[Sustitucion] = []

    def emitir(estado, ref, antes, despues, motivo, regla, destinos):
        sup = Sustitucion(ref, antes, despues, motivo, regla, destinos)
        sust.append(sup)
        if _col is not None:
            _col.paso(estado, sup)

    chk = circuito_en_s(circuito, sigma, iniciales, escalon, emitir=emitir)
    if any(x.type.upper() in ("L", "C") for x in chk.components):
        return Transformacion("laplace", chk, tuple(sust), False,
                              "quedó dinámica sin sustituir")
    # segundo camino: el transformado resistivo lo resuelve el motor exacto
    try:
        resolver_dc(chk)
    except Exception as exc:  # noqa: BLE001 - cualquier rechazo del motor se declara
        return Transformacion(
            "laplace", chk, tuple(sust), False,
            f"el transformado en s={sigma} no se resuelve: {exc}")
    return Transformacion("laplace", chk, tuple(sust),
                          datos={"s": str(sigma), "escalon": escalon})


def a_laplace_simbolico(circuito: Circuit, condiciones: dict | None = None,
                        escalon: bool = True, _col: "_Colector | None" = None
                        ) -> Transformacion:
    """El transformado en `s` con etiquetas **simbólicas** (M6, §6.6.5).

    La ola 4 dibujaba el transformado en un `s` **real** con sus valores
    numéricos; aquí no hay `s` numérico: cada elemento se dibuja con la etiqueta
    de su **símbolo** —`R1`, `s*L1`, `1/(s*C1)`, `V1/s`— y las condiciones
    iniciales como fuentes simbólicas (`−i_L1(0⁻)/s`, `C1*v_C1(0⁻)`).

    El grafo de valores simbólicos (`grafo_simbolico`, §6.4) se **deriva del
    mismo** transformado que resuelve el motor (`circuito_en_s`) y un **segundo
    camino exacto** lo certifica: al sustituir `s = σ` (real) cada etiqueta da el
    valor exacto del elemento del transformado numérico en ese `σ`. Lo que no
    entra (fuera de R/L/C/V/I) o no cuadra se **declara**; nunca se dibuja un
    número que no es.
    """
    from academic_core.domain.circuits.circuits import grafo_simbolico as G

    iniciales = _inicial_en_s(circuito, condiciones)
    grafo, motivo = G.construye_laplace(circuito, iniciales, escalon)
    if grafo is None:
        return Transformacion("laplace_simbolico", circuito, (), False, motivo)

    por_ref = {c.ref: c for c in circuito.components}
    etiq = grafo.etiquetas()
    grupos = G.agrupa_por_origen(grafo)
    nombre = f"{circuito.name}·s(simbolico)"

    sust: list[Sustitucion] = []
    _sin_cambio = ("R", "E", "G", "H", "F", "O", "T")

    def _estado(hasta: int) -> Circuit:
        # estado **completo** (§6.10): los grupos ya tratados (y los que no
        # cambian en s) en su forma simbólica; los pendientes, como en el
        # original. Antes del 2026-11-14 el paso solo traía lo acumulado.
        hechos, crudos = [], []
        for j, (r, els) in enumerate(grupos):
            o = por_ref.get(r)
            if j <= hasta or o is None or o.type.upper() in _sin_cambio:
                hechos.extend(els)
            else:
                crudos.append(o)
        c = G.circuito_de_dibujo(grafo, nombre, hechos)
        for o in crudos:
            c.add(o)
        return c

    for j_grupo, (ref, elems) in enumerate(grupos):
        oc = por_ref.get(ref)
        t = oc.type.upper() if oc is not None else ""
        if t in ("R", "E", "G", "H", "F", "O", "T"):
            continue    # no cambia en s: el paso 0 ya lo trae
        if t in ("L", "C"):
            antes = "bobina" if t == "L" else "condensador"
            motivo_p = ("en s la bobina es s·L (en serie con −L·i(0⁻))"
                        if t == "L" else
                        "en s el condensador es 1/(s·C) (en serie con v(0⁻)/s)")
            imped = [e for e in elems if e.tipo == "R"]
            fuente = [e for e in elems if e.tipo == "I"]
            amper = [e for e in elems if e.tipo == "V"]
            despues = etiq[imped[0].ref]
            if fuente:
                despues += f" ∥ {etiq[fuente[0].ref]} (c.i. como fuente)"
            if amper:
                despues += f", con amperímetro {amper[0].ref} (0 V) en serie"
                motivo_p += "; su corriente controla una H o una F"
        else:           # V, I: la DC como escalón
            u0 = "V₀/s" if t == "V" else "I₀/s"
            if (oc.metadata or {}).get("solo_ac"):
                # NX-3 (f): «AC 1» no tiene continua; llamarla «fuente DC» era falso
                antes = "fuente de alterna"
                motivo_p = f"en este modo la fuente entra como un escalón, {u0}"
            else:
                antes = "fuente DC"
                motivo_p = f"la transformada unilateral de una DC es {u0}"
            despues = etiq[elems[0].ref]
        sup = Sustitucion(ref, antes, despues, motivo_p, "TR-S-1",
                          tuple(e.ref for e in elems))
        sust.append(sup)
        if _col is not None:
            _col.paso(_estado(j_grupo), sup)

    final = G.circuito_de_dibujo(grafo, nombre)
    return Transformacion(
        "laplace_simbolico", final, tuple(sust),
        datos={"grafo": grafo.to_dict(), "puntos": grafo.puntos,
               "etiquetas": etiq, "escalon": bool(escalon),
               "comprobacion": grafo.comprobacion})


# ---------------------------------------------------------------------------
# Dos puertos: la matriz del cuadripolo, calculada
# ---------------------------------------------------------------------------

def a_dos_puertos(circuito: Circuit, a1: str, b1: str, a2: str, b2: str,
                  f: str = "1 kHz", parametros: str = "z",
                  _col: "_Colector | None" = None
                  ) -> Transformacion:
    """Puertos validados y matriz Z/Y/H/ABCD por el motor."""
    from academic_core.domain.circuits.ac.impedance import PortDefinition
    from academic_core.domain.circuits.ac import twoport as T
    fn = {"z": T.z_parameters, "y": T.y_parameters, "h": T.h_parameters,
          "g": T.g_parameters, "abcd": T.abcd_parameters}.get(
              parametros.strip().lower())
    if fn is None:
        raise EntradaInvalida("parámetros: z, y, h, g o abcd")
    # lo que excita un puerto no es del cuadripolo (CI-17): una V entre sus dos
    # bornes lo cortocircuitaría al anularla. Las demás independientes se anulan.
    puertos = ({a1, b1}, {a2, b2})
    fuentes = [c.ref for c in circuito.components if c.type.upper() == "V"
               and set(c.pins.values()) in puertos]
    red = circuito
    try:
        if any(c.type.upper() in _NO_LINEALES for c in circuito.components):
            ps = a_pequena_senal(circuito, f)
            if not ps.aplicable:
                return Transformacion("dos_puertos", circuito, (), False, ps.motivo_no)
            red = ps.circuito
        if fuentes:
            red = _nuevo(red.name, [c for c in red.components if c.ref not in fuentes], red.notes)
        mat = fn(red, PortDefinition(a1, b1), PortDefinition(a2, b2),
                 f)
    except Exception as exc:
        return Transformacion("dos_puertos", circuito, (), False, str(exc))
    vals, partes = {}, {}
    pref = parametros.strip().lower()[0]
    for k in ("a11", "a12", "a21", "a22"):
        e = getattr(mat, k, None)
        if e is None:
            # cada familia nombra sus entradas (z11, y11, h11, ...)
            e = getattr(mat, pref + k[1:], None)
        vals[k] = None if e is None or e.value is None else str(e.value)
        z = None if e is None else e.value
        if z is not None:
            par = (z, Decimal(0)) if isinstance(z, (Decimal, Fraction)) else (z.re, z.im)
            partes[k] = tuple(_qdec(x) if isinstance(x, Fraction) else x for x in par)
    sust = (Sustitucion(f"{a1}/{b1}→{a2}/{b2}", "red completa",
                        f"matriz {parametros}",
                        "desde fuera solo se ven cuatro números",
                        "TR-2P-2"),)
    return Transformacion("dos_puertos", circuito, sust,
                          datos={"matriz": parametros, "valores": vals,
                                 "partes": partes, "sin_fuentes": tuple(fuentes),
                                 "f": f})


# ---------------------------------------------------------------------------
# Diodo por tramos: ON/OFF/Vγ con topología comprobada
# ---------------------------------------------------------------------------

def a_diodo_tramos(circuito: Circuit, estados: dict,
                   _col: "_Colector | None" = None) -> Transformacion:
    """Cada diodo según su estado supuesto (hipótesis explícita)."""
    diodos = [c.ref for c in circuito.components
              if c.type.upper() == "D"]
    sin_estado = [r for r in diodos if r not in (estados or {})]
    if sin_estado:
        return Transformacion(
            "diodo_tramos", circuito, (), False,
            f"sin estado supuesto: {', '.join(sin_estado)} (ON, OFF o Vγ)")
    sust: list[Sustitucion] = []
    comps = list(circuito.components)
    k = 0
    for c in circuito.components:
        if c.type.upper() != "D":
            continue
        est = estados[c.ref].strip().lower()
        if est in ("on", "conduce"):
            sust.append(Sustitucion(c.ref, "diodo", "cortocircuito",
                                    "supuesto en conducción", "TR-PW-2"))
        elif est in ("off", "corte"):
            sust.append(Sustitucion(c.ref, "diodo", "abierto",
                                    "supuesto en corte", "TR-PW-2"))
        elif est in ("vγ", "vgamma", "vg", "vγ", "gamma"):
            k += 1
            sust.append(Sustitucion(c.ref, "diodo", f"V{9200 + k} = 0.7 V",
                                    "modelo de batería", "TR-PW-2",
                                    (f"V{9200 + k}",)))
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
        if _col is not None:
            _col.paso(base, s)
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


# ---------------------------------------------------------------------------
# Paso a paso: despacho y secuencia verificada
# ---------------------------------------------------------------------------

def _transforma(circuito: Circuit, modo: str, *, col: "_Colector | None" = None,
                **kw) -> Transformacion:
    if modo == "continua":
        return a_continua(circuito, _col=col)
    if modo == "media_banda":
        return a_media_banda(circuito, _col=col, abiertos=tuple(kw.get("abiertos", ()) or ()),
                             modelo_bjt=kw.get("modelo_bjt", "pi"), va=kw.get("va"),
                             simplificar=bool(kw.get("simplificar", False)),
                             conserva=tuple(kw.get("conserva", ()) or ()))
    if modo == "transitorio":
        return a_transitorio(circuito, kw.get("condiciones", {}), _col=col)
    if modo == "conmutacion":
        return a_conmutacion(circuito, kw.get("condiciones", {}),
                             kw.get("tramo", ""), _col=col)
    if modo == "pequena_senal":
        return a_pequena_senal(circuito, kw.get("f", "1 kHz"), _col=col,
                               modelo_bjt=kw.get("modelo_bjt", "pi"),
                               va=kw.get("va"), rbb=kw.get("rbb"),
                               simplificar=bool(kw.get("simplificar", False)),
                               conserva=tuple(kw.get("conserva", ()) or ()))
    if modo == "thevenin":
        return a_thevenin(circuito, kw["polo_a"], kw["polo_b"], _col=col)
    if modo == "fasores":
        return a_fasores(circuito, kw["f"], _col=col)
    if modo == "laplace":
        return a_laplace(circuito, kw["s"], kw.get("condiciones", {}),
                         kw.get("escalon", True), _col=col)
    if modo == "laplace_simbolico":
        return a_laplace_simbolico(circuito, kw.get("condiciones", {}),
                                   kw.get("escalon", True), _col=col)
    if modo == "dos_puertos":
        return a_dos_puertos(circuito, kw["a1"], kw["b1"], kw["a2"], kw["b2"],
                             kw.get("f", "1 kHz"),
                             kw.get("parametros", "z"), _col=col)
    if modo == "diodo_tramos":
        return a_diodo_tramos(circuito, kw.get("estados", {}), _col=col)
    raise EntradaInvalida(f"modo: uno de {MODOS}")


def transformacion(circuito: Circuit, modo: str, **kw) -> Transformacion:
    """El resultado certificado de un modo (sin paso a paso)."""
    modo = (modo or "").strip().lower()
    if modo not in MODOS:
        raise EntradaInvalida(f"modo: uno de {MODOS}")
    return _transforma(circuito, modo, **kw)


def familia(modo: str) -> str:
    """La familia (§6.5/§6.6) del modo (``M2a``…), o ``""`` si no existe."""
    return _REGLA.get((modo or "").strip().lower(), "")


def grafo(circuito: Circuit, modo: str, **kw):
    """El **grafo transformado** completo del modo (§6.4, CI-3 ola 6).

    Se deriva de la secuencia certificada (:func:`pasos`): el dominio del
    dibujo no recalcula física, solo le da forma de grafo (nodos con sus
    fusiones, procedencia de cada elemento, equivalencias y pasos).
    """
    from academic_core.domain.circuits.circuits.grafo_transformado import (
        construye,
    )
    return construye(circuito, modo, **kw)


def ruido_de(contribuciones) -> dict:
    """``{ref: texto}`` de la contribución de ruido de cada fuente (L10, §6.8.1).

    La capa L10 solo la llena el modo **M11** (ruido), que hoy **no existe**
    (solo hay especificación y parser de ngspice, CI-9): esto es el **enganche
    de datos**, no un cálculo. Normaliza una lista ``[(ref, texto), …]`` o un
    ``{ref: texto}`` a ``{ref: texto}`` sin inventar ninguna cantidad.
    """
    if isinstance(contribuciones, dict):
        return {str(k): str(v) for k, v in contribuciones.items()}
    return {str(ref): str(texto) for ref, texto in contribuciones}


def _capas_resultado(modo: str, tr: Transformacion, kw: dict) -> dict:
    """Datos de capa del paso final (resultado/puertos/fase), según el modo."""
    capas: dict = {
        "resultados": {}, "potencia": {}, "region": {}, "hipotesis": [],
        "puertos": [], "fase": {}, "ruido": {},
    }
    if modo in _MODOS_DC:
        res = _dc_resumen(tr.circuito)
        if res:
            capas["resultados"], capas["potencia"] = res
    if modo == "thevenin":
        capas["puertos"] = [kw.get("polo_a", ""), kw.get("polo_b", "")]
    elif modo == "dos_puertos":
        capas["puertos"] = [kw.get("a1", ""), kw.get("b1", ""),
                            kw.get("a2", ""), kw.get("b2", "")]
    elif modo == "fasores":
        capas["fase"] = {"convenio": (tr.datos or {}).get("convenio", ""),
                         "f": (tr.datos or {}).get("f", "")}
    elif modo == "pequena_senal":
        det = (tr.datos or {}).get("ac", "")
        if det:
            capas["hipotesis"] = [f"✓ punto Q y AC: {det}"]
        if (tr.datos or {}).get("comprobado_sin_extras"):
            capas.setdefault("hipotesis", []).append(
                "comprobado en AC sin ro ni rbb′ (el motor no los tiene)")
        for h in (tr.datos or {}).get("hipotesis_bjt", ()):
            capas.setdefault("hipotesis", []).append(h)
    if kw.get("ruido"):
        # L10 (§6.8.1): contribución de ruido por fuente, solo la llena M11.
        capas["ruido"] = ruido_de(kw["ruido"])
    return capas


def _que_ha_salido(modo: str, tr: Transformacion, kw: dict) -> str:
    """El paso final dicho con sus números (NX-3 b): antes ponía solo «datos del modo»."""
    d = tr.datos or {}
    if modo == "thevenin" and "vth" in d:
        return (f"desde {kw['polo_a']} y {kw['polo_b']} la red es una fuente de {_cifras(d['vth'], 'V')} en serie con "
                f"{_cifras(d['rth'], 'Ω')}; comprobado con {d['cargas']} cargas")
    if modo == "dos_puertos":
        partes = d.get("partes") or {}
        familia_ = str(d.get("matriz", "")).lower()[:1]
        lista = "; ".join(f"{familia_}{k[1:]} = {_complejo(*partes[k])}" if k in partes else f"{familia_}{k[1:]} no existe"
                          for k in ("a11", "a12", "a21", "a22"))
        return f"matriz {d.get('matriz', '')} (en unidades SI) a {d.get('f', '')}: {lista}"
    if modo == "laplace_simbolico":
        return f"red transformada en s, con cada elemento por su símbolo; {d.get('comprobacion', '')}".rstrip("; ")
    if modo == "laplace":
        return f"red transformada en s = {d['s']} s⁻¹; el motor la resuelve"
    if modo == "fasores":
        nodos = "; ".join(f"V({n}) = {_fasor(*v)}" for n, v in (d.get("nodos") or {}).items() if str(n).upper() not in ("0", "GND"))
        return f"fasores a {d.get('f', '')} ({d.get('convenio', '')})" + (f": {nodos}" if nodos else "")
    if modo == "pequena_senal":
        return f"circuito incremental a {d.get('f', '')}, comprobado en alterna contra el original"
    if modo == "media_banda":
        return "circuito de media banda, comprobado contra el completo"
    if modo in ("transitorio", "conmutacion"):
        c = d.get("condiciones") or {}
        return "red en el instante inicial" + (": " + "; ".join(f"{k} = {v}" for k, v in c.items()) if c else ", con las condiciones iniciales a cero")
    return ""


def _complejo(re_: Decimal, im: Decimal) -> str:
    from academic_core.domain.circuits.circuits.lectura_respuesta import numero
    if not im:
        return numero(re_)
    return (numero(re_) + (" + " if im > 0 else " − ") if re_ else "" if im > 0 else "−") + f"j{numero(abs(im))}"


def _fasor(re_: Decimal, im: Decimal) -> str:
    import math

    from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero
    x, y = float(re_), float(im)
    return f"{magnitud(math.hypot(x, y), 'V')} ∠ {numero(math.degrees(math.atan2(y, x)))}°"


def pasos(circuito: Circuit, modo: str, **kw) -> tuple:
    """La transformación como estados completos y reversibles.

    Paso 0 es el original; cada paso siguiente aplica UNA sustitución y
    lleva su título, su regla, su motivo y qué refs resalta (para el
    resaltado «esto sustituye a aquello», §6.8.2). El recorrido se puede
    verificar: el último estado debe ser el resultado certificado por el
    motor, o ``pasos`` lo denuncia en vez de dibujar algo mentiroso.
    """
    modo = (modo or "").strip().lower()
    if modo not in MODOS:
        raise EntradaInvalida(f"modo: uno de {MODOS}")
    col = _Colector(circuito, modo)
    tr = _transforma(circuito, modo, col=col, **kw)
    salida = list(col.pasos)
    # en los modos que colapsan sin pasos intermedios (thévenin, 2 puertos) el
    # paso final declara igualmente las refs nuevas que crea la sustitución
    t_origen, t_destinos = "", ()
    if len(salida) == 1 and len(tr.sustituciones) == 1:
        t_origen = tr.sustituciones[0].ref
        t_destinos = tuple(tr.sustituciones[0].destinos)
    if not tr.aplicable:
        salida.append(Paso(len(salida), "No aplicable",
                           _REGLA.get(modo, ""), tr.circuito, None,
                           tr.motivo_no,
                           capas={"hipotesis": [f"⚠ {tr.motivo_no}"]}))
    elif salida[-1].circuito.to_storage() != tr.circuito.to_storage():
        # el camino didáctico no llegó (p. ej. el resultado renombra o pega
        # nodos flotantes): se cierra con el estado certificado
        salida.append(Paso(len(salida), "Resultado", _REGLA.get(modo, ""),
                           tr.circuito, None,
                           _que_ha_salido(modo, tr, kw) or "estado final verificado por el motor",
                           (), dict(tr.datos or {}),
                           capas=_capas_resultado(modo, tr, kw),
                           origen=t_origen, destinos=t_destinos))
    elif tr.datos:
        # mismo circuito: el paso final solo añade lo que el modo calculó
        salida.append(Paso(len(salida), "Resultado", _REGLA.get(modo, ""),
                           tr.circuito, None, _que_ha_salido(modo, tr, kw) or "sin más cambios en la red", (),
                           dict(tr.datos),
                           capas=_capas_resultado(modo, tr, kw),
                           origen=t_origen, destinos=t_destinos))
    if salida[-1].circuito.to_storage() != tr.circuito.to_storage():
        raise EntradaInvalida(
            "la secuencia de pasos no termina en el resultado certificado")
    return tuple(salida)


__all__ = ["MODOS", "LEYENDAS", "Sustitucion", "Transformacion", "Paso",
           "Pregunta", "pregunta",
           "a_continua", "a_media_banda", "a_transitorio", "a_conmutacion",
           "a_pequena_senal", "a_thevenin", "a_fasores", "a_laplace",
           "a_laplace_simbolico",
           "a_dos_puertos",
           "a_diodo_tramos", "transformacion", "pasos",
           "familia", "grafo", "ruido_de"]
