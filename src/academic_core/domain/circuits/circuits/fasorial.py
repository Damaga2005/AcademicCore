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

* **Lazos fundamentales** (ola 25): con cualquier topología, un árbol
  generador de las redes y una cuerda por lazo dan la base de lazos; en cada
  uno, las caídas punta con cola cierran en el **cierre** (la caída del último
  elemento cambiada de signo; si el lazo tiene una fuente de tensión, es ella,
  recorrida de − a +). El **residuo** ``|Σ caídas|`` es KVL comprobada sobre
  los fasores del motor, no un supuesto. Solo entran los elementos de dos
  terminales y los devanados de los transformadores ideales; si hay otros, se
  avisa (sus ramas no forman parte de la base).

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
    lazos: tuple = ()                    # (Lazo, ...) base de lazos fundamentales


@dataclass(frozen=True)
class Lazo:
    nombre: str
    elementos: tuple                     # ((ref, signo), ...) en el sentido del recorrido
    pasos: tuple                         # ((ref, re_acum, im_acum), ...) sin el último
    cierre: tuple                        # (re, im): −(caída del último)
    residuo: Decimal                     # max(|Re Σ|, |Im Σ|) de todas las caídas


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


def _ramas(circuito) -> tuple:
    """Las ramas de dos terminales tal como las nombra el motor AC: cada
    componente de dos pines, y cada devanado de un transformador ideal
    (``T1:1`` = pines 1→2, ``T1:2`` = pines 3→4). ``(ramas, ignorados)``."""
    from types import SimpleNamespace
    ramas, ignorados = [], []
    for c in circuito.components:
        if len(c.pins) == 2:
            ramas.append(c)
        elif c.type.upper() == "T" and len(c.pins) == 4:
            for pata, (pa, pb) in (("1", ("1", "2")), ("2", ("3", "4"))):
                ramas.append(SimpleNamespace(
                    ref=f"{c.ref}:{pata}", type="T",
                    pins={pa: c.pins[pa], pb: c.pins[pb]}))
        else:
            ignorados.append(c.ref)
    return tuple(ramas), tuple(ignorados)


def _orienta(c, x):
    """Signo de la caída de ``c`` recorrida desde la red ``x``."""
    (_pa, ra), (_pb, _rb) = list(c.pins.items())
    return Decimal(1) if ra == x else Decimal(-1)


def lazos_fundamentales(circuito) -> tuple:
    """Base de lazos de los elementos de dos terminales: ``(lazos, ignorados)``.

    Cada lazo es ``[(ref, signo), ...]`` en el sentido del recorrido, con el
    signo de la caída ``V(pin a) − V(pin b)`` en ese sentido. Si el lazo
    contiene una fuente de tensión, se recorre de modo que la fuente vaya la
    última y de − a +.
    """
    ramas, ignorados = _ramas(circuito)
    padre: dict = {}                      # red -> (red_padre, componente) o None
    arbol = set()
    cuerdas = []
    adyacentes: dict = {}
    for c in ramas:
        (_pa, ra), (_pb, rb) = list(c.pins.items())
        adyacentes.setdefault(ra, []).append((c, rb))
        adyacentes.setdefault(rb, []).append((c, ra))
    for c in ramas:                       # bosque generador por anchura
        for raiz in c.pins.values():
            if raiz in padre:
                continue
            padre[raiz] = None
            cola = [raiz]
            while cola:
                x = cola.pop(0)
                for e, y in adyacentes.get(x, ()):
                    if y not in padre:
                        padre[y] = (x, e)
                        arbol.add(e.ref)
                        cola.append(y)
    for c in ramas:
        if c.ref not in arbol:
            cuerdas.append(c)

    def camino(x):                        # [(red, componente hacia el padre), ...]
        out = []
        while padre[x] is not None:
            p, e = padre[x]
            out.append((x, p, e))
            x = p
        return out

    lazos = []
    for e in cuerdas:
        (_pa, a), (_pb, b) = list(e.pins.items())
        elementos = [(e.ref, Decimal(1), e)]           # a -> b por la cuerda
        if a != b:
            # vuelta de b a a por el árbol: sube desde b hasta el primer ancestro
            # de a (el común) y baja desde él hasta a
            ancestros_a = {a} | {p for _x, p, _c in camino(a)}
            x = b
            while x not in ancestros_a:
                p, c = padre[x]
                elementos.append((c.ref, _orienta(c, x), c))
                x = p
            comun = x
            bajada = []
            x = a
            while x != comun:
                p, c = padre[x]
                bajada.append((c.ref, _orienta(c, p), c))
                x = p
            elementos.extend(reversed(bajada))
        fuentes = [i for i, (_r, _s, c) in enumerate(elementos) if c.type.upper() == "V"]
        if fuentes:
            i = fuentes[0]
            if elementos[i][1] > 0:       # recorrida de + a −: se invierte el sentido
                elementos = [(r, -s, c) for r, s, c in reversed(elementos)]
                i = len(elementos) - 1 - i
            elementos = elementos[i + 1:] + elementos[:i + 1]
        lazos.append(tuple((r, s) for r, s, _c in elementos))
    return tuple(lazos), ignorados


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
        ramas, _ignorados = _ramas(circuito)
        otros = [c for c in circuito.components
                 if len(c.pins) != 2 and not (c.type.upper() == "T" and len(c.pins) == 4)]
        for c in list(ramas) + otros:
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
                avisos.append("no es un solo lazo: elige uno de los lazos fundamentales")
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
            avisos.append("la suma desde la fuente se dibuja con una sola fuente de "
                          "tensión: elige uno de los lazos fundamentales")
        base, ignorados = lazos_fundamentales(circuito)
        if ignorados:
            avisos.append("fuera de los lazos (no son de dos terminales): "
                          + ", ".join(ignorados))
        lazos = []
        for j, elementos in enumerate(base, 1):
            faltan = [r for r, _s in elementos if r.upper() not in tensiones]
            if faltan:
                avisos.append(f"lazo {j} sin dibujar: el motor no da la tensión de "
                              + ", ".join(faltan))
                continue
            ar = ai = Decimal(0)
            pasos = []
            for ref, signo in elementos[:-1]:
                vr, vi = tensiones[ref.upper()]
                ar += signo * vr
                ai += signo * vi
                pasos.append((ref, +ar, +ai))
            ref_u, s_u = elementos[-1]
            vr, vi = tensiones[ref_u.upper()]
            cierre = (-s_u * vr, -s_u * vi)
            residuo = max(abs(ar - cierre[0]), abs(ai - cierre[1]))
            nombre = f"lazo {j}: " + " → ".join(r for r, _s in elementos)
            lazos.append(Lazo(nombre, elementos, tuple(pasos), cierre, residuo))
        return Diagrama(frecuencia, tuple(fasores), tuple(potencias), (sp, sq),
                        pf, qf, s, cos_phi, caracter, cadena, fuente_lazo,
                        tuple(avisos), tuple(lazos))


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
