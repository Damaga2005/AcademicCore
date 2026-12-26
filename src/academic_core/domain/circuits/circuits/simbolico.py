# SPDX-License-Identifier: MIT
"""§4.11/§4.12: cálculo simbólico de circuitos — impedancias en `s` y `H(s)`.

El MNA numérico (`mna/solver.py`) resuelve con `Fraction` a partir de `Quantity`
numéricas; los exámenes, en cambio, piden **expresiones** (`R_th = R1//R2+R3`,
`H(s)`, `Z(s)`). Aquí no hay un CAS completo: se reduce la red de dos terminales
aplicando, mientras se pueda, las dos reglas (serie y paralelo) y se escribe el
resultado en el **formato estilo UPC** (paralelos con `//`). Lo que no cierre
serie/paralelo —un puente, por ejemplo— lo resuelve el **MNA simbólico**
(:mod:`.mna_simbolico`) como razón exacta de polinomios; solo si tampoco entra
en su alcance se **declara** y no se aproxima.

**Constructor transformado.** Cada elemento se lleva a su impedancia en `s`:
`R → R`, `L → s·L`, `C → 1/(s·C)`; las fuentes se **anulan** como manda Thévenin
(tensión a corto, corriente a abierto). Con eso, `Z_eq(s)` sale de la reducción y
la función de transferencia de un **divisor** sale de `H(s) = Z2/(Z1+Z2)`.

**Segundo camino independiente, exacto.** En un `s` **real** (p. ej. 1) toda
impedancia es una resistencia real: `sL` y `1/(sC)` son números. Así el circuito
transformado se vuelve resistivo y lo resuelve el motor **exacto** —Thévenin
(`analyze_thevenin`: fuente de prueba + MNA) para `Z`, o el MNA (`resolver_dc`) para
`H`— sin usar estas reglas. Se prueba en varios `s` (cerca de 0 y de ∞ incluidos);
el contraste es exacto salvo el último dígito de `Decimal` (se acepta `rel ≤ 1e-12`),
y si no coincide, el informe lo dice. No hay Qt.

**Tercer camino, a `s = jω`.** `ω = 2πf` es irracional, así que `s = jω` no cabe
ni en `Fraction` ni en `RationalComplex`: la evaluación usa el **mismo**
`DecimalComplex` y **el mismo π** que el motor de CA
(`ACOperatingPoint.from_frequency`), de modo que `H(jω)` y la respuesta del MNA
complejo (`ac.response.frequency_response`) solo puedan diferir por el **camino**
(fórmula del divisor vs sistema completo), nunca por π. Es lo que contrasta
`contraste_frecuencia`.

Sin tope de símbolos desde el 2026-11-08 (antes ≤ 12, `LIMIT_EXCEEDED`).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction
from random import Random

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import (
    FREQUENCY, Quantity, parse_quantity, parse_unit,
)

#: Puntos reales de `s` para el segundo camino (cerca de 0 y de ∞ incluidos).
#: Potencias de 10 y sus inversas: así `s·L` y `1/(s·C)` caen en decimales finitos.
PUNTOS_S = (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800))
#: Valores sembrados de los elementos: potencias de 10, por el mismo motivo.
VALORES_SEMILLA = (10, 100, 1000, 10000)
#: Tolerancia relativa del contraste: `Decimal` no da más de ~28 cifras.
TOLERANCIA = Fraction(1, 10 ** 12)
#: Tolerancia relativa del contraste a `s = jω` (§4.12): los dos caminos son
#: `Decimal` de precisión de trabajo (50 cifras), así que 1e-12 sobra.
TOLERANCIA_FASOR = Decimal("1e-12")
_SEMILLA = 20261016
_OHM = None


def _ohm_unit():
    global _OHM
    if _OHM is None:
        _OHM = parse_unit("ohm")
    return _OHM


# --------------------------------------------------------------------------- #
# Expresiones (el álgebra mínima que necesitan estas reglas)
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Valor:
    """Un valor: un símbolo (``R1``, ``s``) o un número (``2 kΩ``)."""

    texto: str
    numero: Fraction | None = None


@dataclass(frozen=True)
class Serie:
    izq: object
    der: object


@dataclass(frozen=True)
class Paralelo:
    izq: object
    der: object


@dataclass(frozen=True)
class Producto:
    izq: object
    der: object


@dataclass(frozen=True, init=False)
class Suma:
    """Suma simbólica de dos ganancias/expresiones: ``izq + der``."""

    izq: object
    der: object

    def __init__(self, izq=None, der=None, *, left=None, right=None):
        if left is not None:
            izq = left
        if right is not None:
            der = right
        object.__setattr__(self, "izq", izq)
        object.__setattr__(self, "der", der)

    @property
    def left(self):
        return self.izq

    @property
    def right(self):
        return self.der


@dataclass(frozen=True)
class Cociente:
    num: object
    den: object

@dataclass(frozen=True)
class Neg:
    """El opuesto de una expresión: las sumas con signo del MNA simbólico."""

    x: object


def texto(expr) -> str:
    """Escribe la expresión en formato UPC: ``R1//R2+R3``, ``s*L1``, ``1/(s*C1)``."""
    return texto_de(expr, 0)


def texto_de(expr, prec: int) -> str:
    if isinstance(expr, Valor):
        cuerpo, p = expr.texto, 4
    elif isinstance(expr, Neg):
        cuerpo = f"-{texto_de(expr.x, 3)}"
        p = 3
    elif isinstance(expr, Producto):
        cuerpo = f"{texto_de(expr.izq, 3)}*{texto_de(expr.der, 3)}"
        p = 3
    elif isinstance(expr, Cociente):
        cuerpo = f"{texto_de(expr.num, 3)}/{texto_de(expr.den, 4)}"
        p = 3
    elif isinstance(expr, Paralelo):
        cuerpo = f"{texto_de(expr.izq, 2)}//{texto_de(expr.der, 2)}"
        p = 2
    elif isinstance(expr, Suma):
        cuerpo = f"{texto_de(expr.izq, 1)}+{texto_de(expr.der, 1)}"
        p = 1
    elif isinstance(expr.der, Neg):
        # suma con signo: `a-b`, con `b` parentizado si es una suma
        cuerpo = f"{texto_de(expr.izq, 1)}-{texto_de(expr.der.x, 2)}"
        p = 1
    else:
        cuerpo = f"{texto_de(expr.izq, 1)}+{texto_de(expr.der, 1)}"
        p = 1
    return f"({cuerpo})" if p < prec else cuerpo


def evalua(expr, valores: dict, convierte=Fraction):
    """Sustituye los símbolos de ``valores`` (o el número propio) y calcula.

    ``convierte`` es la coacción de cada símbolo al campo de trabajo: por
    defecto ``Fraction`` (el camino real); para `s = jω` se pasa la identidad
    (:func:`_sin_coaccion`), porque los valores ya viven en el campo de los
    fasores. Así el mismo árbol sirve para los dos campos (§4.12).
    """
    if isinstance(expr, Valor):
        if expr.numero is not None:
            return expr.numero
        try:
            return convierte(valores[expr.texto])
        except KeyError:
            raise KeyError(f"falta el valor del símbolo {expr.texto!r}") from None
    if isinstance(expr, Neg):
        return -evalua(expr.x, valores, convierte)
    if isinstance(expr, Serie):
        return evalua(expr.izq, valores, convierte) + evalua(expr.der, valores, convierte)
    if isinstance(expr, Producto):
        return evalua(expr.izq, valores, convierte) * evalua(expr.der, valores, convierte)
    if isinstance(expr, Suma):
        return evalua(expr.izq, valores, convierte) + evalua(expr.der, valores, convierte)
    if isinstance(expr, Cociente):
        d = evalua(expr.den, valores, convierte)
        if d == 0:
            raise ZeroDivisionError(f"división por cero en {texto(expr)}")
        return evalua(expr.num, valores, convierte) / d
    a = evalua(expr.izq, valores, convierte)
    b = evalua(expr.der, valores, convierte)
    if a + b == 0:
        raise ZeroDivisionError(f"paralelo de impedancia nula: {texto(expr)}")
    return a * b / (a + b)


def simbolos_de(expr) -> set:
    if isinstance(expr, Valor):
        return set() if expr.numero is not None else {expr.texto}
    if isinstance(expr, Neg):
        return simbolos_de(expr.x)
    if isinstance(expr, Cociente):
        return simbolos_de(expr.num) | simbolos_de(expr.den)
    return simbolos_de(expr.izq) | simbolos_de(expr.der)


# --------------------------------------------------------------------------- #
# El informe
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Paso:
    regla: str
    detalle: str


@dataclass(frozen=True)
class InformeSimbolico:
    """Lo que deja una reducción simbólica (§4.11/§4.12)."""

    estado: str            # SOLVED | UNSUPPORTED | LIMIT_EXCEEDED | ABIERTO | INVALID_INPUT
    expresion: object | None
    texto: str = ""
    pasos: tuple = ()
    comprobacion: str = ""
    valor: str = ""        # doble vista: valor numérico cuando no hay `s`
    num: dict | None = None    # numerador y denominador (monomio → coeficiente) si los hay
    den: dict | None = None

    def linea(self) -> str:
        if self.estado != "SOLVED":
            return f"{self.estado}: {self.comprobacion or self.texto}"
        cola = f" = {self.texto}"
        if self.valor:
            cola += f" = {self.valor}"
        return cola.strip()


@dataclass(frozen=True)
class PuntoBarrido:
    """Un punto del barrido de `H(jω)`: la frecuencia, `|H|∠φ` y si coincidió."""

    frecuencia: str
    modulo: str = ""
    fase: str = ""
    coincide: bool = False
    nota: str = ""


@dataclass(frozen=True)
class InformeBarrido:
    """El barrido de `|H(jω)|∠φ` de `H(s)` (ola 15, reutiliza el contraste a `jω`)."""

    estado: str            # SOLVED | UNSUPPORTED | INVALID_INPUT
    h_texto: str = ""      # la H(s) que se barre
    puntos: tuple = ()     # PuntoBarrido
    comprobacion: str = ""

    def linea(self) -> str:
        if self.estado != "SOLVED":
            return f"{self.estado}: {self.comprobacion}"
        return f"{len(self.puntos)} puntos · {self.comprobacion}"


_RE_SIMBOLO = None


def simbolo(sym) -> tuple:
    """``"Rx"`` → ``(1, "Rx")``; ``"2*Rx"`` → ``(2, "Rx")``; ``"Rx/3"`` → ``(1/3, "Rx")``.

    2026-11-29: un elemento puede valer un **múltiplo racional** de un símbolo (``2·Rx`` en la
    figura de un examen). Cualquier otra forma se rehúsa (``ValueError``): no se adivina.
    """
    import re
    global _RE_SIMBOLO
    if _RE_SIMBOLO is None:
        _RE_SIMBOLO = re.compile(r"^\s*(?:(\d+(?:\.\d+)?)\s*\*\s*)?([A-Za-z][A-Za-z0-9_]*)"
                                 r"\s*(?:/\s*(\d+(?:\.\d+)?))?\s*$")
    m = _RE_SIMBOLO.match(str(sym))
    if not m:
        raise ValueError(f"símbolo no reconocido: {sym!r} (se admite k*Nombre o Nombre/k)")
    k = Fraction(m.group(1) or 1) / Fraction(m.group(3) or 1)
    if k == 0:
        raise ValueError(f"coeficiente nulo en {sym!r}")
    return k, m.group(2)


def _ohm(q: Quantity) -> Fraction:
    return Fraction(q.to_base())


def _dec(v) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(v.numerator) / Decimal(v.denominator)


def _num(v: Fraction) -> str:
    """Un número para leer en un mensaje, sin notación científica rara."""
    return f"{float(v):g}"


# --------------------------------------------------------------------------- #
# El constructor transformado: cada elemento, a su impedancia en `s`
# --------------------------------------------------------------------------- #

def _nombre(c: Component, simbolos: dict, reales: dict):
    """La expresión del valor del elemento: un símbolo del circuito o su número."""
    nombre = simbolos.get(c.ref)
    if nombre:
        reales[str(nombre)] = _ohm(c.value)
        return Valor(str(nombre))
    return Valor(c.value.format(), _ohm(c.value))


def _impedancia(c: Component, t: str, simbolos: dict, reales: dict):
    nombre = _nombre(c, simbolos, reales)
    if t == "R":
        return nombre
    if t == "L":
        return Producto(Valor("s"), nombre)
    return Cociente(Valor("1", Fraction(1)), Producto(Valor("s"), nombre))  # C


def _construye(circuito: Circuit, positivo: str, negativo: str, simbolos: dict,
               fuentes=None):
    """Anula las fuentes y reduce la red a una impedancia. Devuelve el detalle.

    ``fuentes=(entrada, común)`` marca la fuente que **excita** el divisor: esa no
    se anula, se aparta (es el generador del que sale `H(s)`), y las demás sí.
    """
    positivo = str(positivo).strip()
    negativo = str(negativo).strip()
    if not positivo or not negativo or positivo == negativo:
        return "INVALID_INPUT", None, [], {}, "los dos terminales deben ser nodos distintos"
    if positivo not in circuito.nets or negativo not in circuito.nets:
        return ("INVALID_INPUT", None, {}, {},
                f"el circuito no tiene el nodo {positivo!r} o {negativo!r}")
    simbolos = dict(simbolos or {})

    padre: dict = {}

    def raiz(n: str) -> str:
        padre.setdefault(n, n)
        while padre[n] != n:
            padre[n] = padre[padre[n]]
            n = padre[n]
        return n

    def une(a: str, b: str) -> None:
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            padre[rb] = ra

    aristas: list = []      # [u, v, expr]
    pasos: list = []
    reales: dict = {}       # símbolo -> valor real del elemento que lo lleva
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t in ("R", "L", "C"):
            if c.value is None:
                return "UNSUPPORTED", None, pasos, reales, f"{c.ref}: elemento sin valor"
            aristas.append([c.pins["1"], c.pins["2"], _impedancia(c, t, simbolos, reales)])
        elif t == "V":
            if fuentes and set(c.pins.values()) == set(fuentes):
                pasos.append(Paso("excitación", f"{c.ref} excita el divisor: queda fuera de Z"))
                continue
            u, v = c.pins["+"], c.pins["-"]
            une(u, v)
            pasos.append(Paso("fuente de tensión a corto", f"{c.ref} se anula (corto): {u}≡{v}"))
        elif t == "I":
            pasos.append(Paso("fuente de corriente a abierto", f"{c.ref} se anula (abierto)"))
        else:
            return ("UNSUPPORTED", None, pasos, reales,
                    f"{c.ref}: el equivalente simbólico cubre R, L, C, V e I (tipo {t} fuera)")

    rp, rn = raiz(positivo), raiz(negativo)
    if rp == rn:
        pasos.append(Paso("corto", f"{positivo} y {negativo} están unidos: Z=0"))
        return "SOLVED", Valor("0", Fraction(0)), pasos, reales, "los terminales están en corto"

    bordes: list = []
    for u, v, e in aristas:
        ru, rv = raiz(u), raiz(v)
        if ru != rv:
            bordes.append([ru, rv, e])

    bordes = _poda(bordes, rp, rn)
    vistos = _alcanzables(bordes, rp)
    if rn not in vistos:
        return ("ABIERTO", None, pasos, reales,
                f"no hay camino entre {positivo} y {negativo}")
    bordes = [e for e in bordes if e[0] in vistos and e[1] in vistos]

    # sin tope de símbolos desde el 2026-11-08 (antes 12): la reducción es lineal en las ramas

    bordes, pasos = _reduce(bordes, rp, rn, pasos)
    if len(bordes) != 1 or frozenset((bordes[0][0], bordes[0][1])) != frozenset((rp, rn)):
        return ("UNSUPPORTED", None, pasos, reales,
                f"quedan {len(bordes)} impedancias: no es serie/paralelo, no se aproxima")
    return "SOLVED", bordes[0][2], pasos, reales, ""


def equivalente_simbolico(circuito: Circuit, positivo: str, negativo: str,
                          simbolos: dict | None = None) -> InformeSimbolico:
    """Impedancia equivalente entre dos nodos (R, L, C), en `s`, formato UPC.

    ``simbolos`` asocia ``ref`` (``R1``) a su símbolo (``R1``, ``Rs``…); los
    elementos que no aparezcan llevan su valor numérico. Las fuentes se anulan.
    Primero se reduce serie/paralelo (`R1//R2+R3`); lo que no cierre —un puente—
    lo resuelve el **MNA simbólico** (:mod:`.mna_simbolico`), y solo si tampoco
    entra en su alcance se declara `UNSUPPORTED`.
    """
    reales: dict = {}
    estado, expr, pasos, reales, detalle = _construye(circuito, positivo, negativo, simbolos)
    if estado != "SOLVED":
        alt = _mna_z(circuito, positivo, negativo, simbolos)
        if alt is not None:
            return alt
        return InformeSimbolico(estado, None, detalle, tuple(pasos), detalle)
    comprobacion = _comprueba_z(circuito, positivo, negativo, expr, dict(simbolos or {}))
    valor = ""
    if "s" not in simbolos_de(expr) and not (simbolos_de(expr) - set(reales)):
        try:
            valor = Quantity(_dec(evalua(expr, reales)), _ohm_unit()).format()
        except ZeroDivisionError:
            valor = ""
    return InformeSimbolico("SOLVED", expr, texto(expr), tuple(pasos), comprobacion, valor)


def _mna_z(circuito: Circuit, positivo: str, negativo: str, simbolos):
    """El MNA simbólico, importado tarde (él importa de aquí: sin ciclo)."""
    from academic_core.domain.circuits.circuits.mna_simbolico import (
        equivalente_mna,
    )
    return equivalente_mna(circuito, positivo, negativo, simbolos)


def _junta(a: tuple, b: tuple) -> tuple:
    """Los pasos de las dos reducciones, sin repetir el mismo hecho dos veces.

    La fuente que **excita** el divisor se aparta en las dos reducciones (`Z1` y
    `Z2`), así que su paso sale idéntico en ambas y se muestra una sola vez.
    """
    out = list(a)
    for p in b:
        if p not in out:
            out.append(p)
    return tuple(out)


def funcion_transferencia(circuito: Circuit, entrada: str, salida: str, comun: str,
                          simbolos: dict | None = None) -> InformeSimbolico:
    """``H(s) = V_salida/V_entrada`` para un **divisor** (Z1 serie, Z2 a común).

    Se reduce `Z(entrada→salida)` y `Z(salida→común)` y se escribe
    `H(s) = Z2/(Z1+Z2)`. El segundo camino (motor exacto con una fuente de prueba
    de 1 V) comprueba que la red **es** un divisor; si no lo es, la red la
    resuelve el **MNA simbólico** (:mod:`.mna_simbolico`) y solo si tampoco entra
    en su alcance se declara.
    """
    if str(entrada).strip() == str(comun).strip() or str(salida).strip() == str(comun).strip():
        return InformeSimbolico("INVALID_INPUT", None,
                                "la entrada, la salida y el común deben ser nodos distintos")
    e1, z1, pasos1, _r1, det1 = _construye(circuito, entrada, salida, simbolos,
                                            fuentes=(entrada, comun))
    e2, z2, pasos2, _r2, det2 = _construye(circuito, salida, comun, simbolos,
                                           fuentes=(entrada, comun))
    if e1 != "SOLVED" or e2 != "SOLVED":
        alt = _mna_h(circuito, entrada, salida, comun, simbolos)
        if alt is not None:
            return alt
        malo = det1 if e1 != "SOLVED" else det2
        return InformeSimbolico("UNSUPPORTED", None,
                                f"no se reduce a un divisor: {malo}", tuple(pasos1))
    h = Cociente(z2, Serie(z1, z2))
    comprobacion = _comprueba_h(circuito, entrada, salida, comun, h, dict(simbolos or {}))
    if not comprobacion.startswith("coincide"):
        # La fórmula del divisor es una hipótesis: la red, si el MNA la cubre, manda.
        alt = _mna_h(circuito, entrada, salida, comun, simbolos)
        if alt is not None:
            return alt
        return InformeSimbolico("UNSUPPORTED", None,
                                f"la red no se comporta como un divisor: {comprobacion}",
                                _junta(pasos1, pasos2))
    return InformeSimbolico("SOLVED", h, texto(h), _junta(pasos1, pasos2), comprobacion)


def _mna_h(circuito: Circuit, entrada: str, salida: str, comun: str, simbolos):
    """El MNA simbólico para `H(s)`, importado tarde (sin ciclo con este módulo)."""
    from academic_core.domain.circuits.circuits.mna_simbolico import (
        transferencia_mna,
    )
    return transferencia_mna(circuito, entrada, salida, comun, simbolos)


def contraste_frecuencia(circuito: Circuit, entrada: str, salida: str, comun: str,
                         frecuencia, simbolos: dict | None = None) -> InformeSimbolico:
    """Contrasta `H(s)` en `s = jω` con el motor de CA (§4.12, tercer camino).

    Toma la `H(s)` del divisor (:func:`funcion_transferencia`), la evalúa en
    `s = jω` y compara el fasor con el **MNA complejo** del motor de CA
    (``ac.response.frequency_response``) a esa frecuencia. `ω = 2πf` es
    irracional, así que `s = jω` no cabe en `Fraction` ni en `RationalComplex`:
    la evaluación usa el **mismo** `DecimalComplex` y **el mismo π** que el motor
    (``ACOperatingPoint.from_frequency``), de modo que la única diferencia
    posible sea la del **camino**, nunca la de π.

    Devuelve ``SOLVED`` con la doble vista `|H(jω)|∠φ` si los dos fasores
    coinciden (relativo ≤ ``TOLERANCIA_FASOR``); si no, `UNSUPPORTED` (o
    `INVALID_INPUT` si la frecuencia no es `f > 0` en Hz).
    """
    informe = funcion_transferencia(circuito, entrada, salida, comun, simbolos)
    if informe.estado != "SOLVED":
        motivo = informe.comprobacion or informe.texto or "no se pudo formar H(s)"
        return InformeSimbolico(informe.estado, None, informe.texto, informe.pasos,
                                f"no comparable: {motivo}")
    h = informe.expresion

    q = _a_hz(frecuencia)
    if q is None:
        return InformeSimbolico("INVALID_INPUT", h, informe.texto, informe.pasos,
                                f"la frecuencia debe ser f > 0 en Hz: {frecuencia!r}")

    chk, puerto = _excitado(circuito, entrada, comun)
    if chk is None:
        return InformeSimbolico("UNSUPPORTED", h, informe.texto, informe.pasos,
                                "no comparable: dos fuentes de tensión en la rama de "
                                "entrada (entrada/común)")

    from academic_core.domain.circuits.ac.operating_point import ACOperatingPoint
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.ac.topology import reference_net

    try:
        op = ACOperatingPoint.from_frequency(q, reference_net(chk.nets))
        definicion = ResponseDefinition(
            "transfer", (Endpoint("voltage", entrada, comun),
                         Endpoint("voltage", salida, comun), puerto))
        res = frequency_response(chk, definicion, [q])
    except Exception as exc:  # el motor no cubre este caso: se declara, no se falla
        return InformeSimbolico("UNSUPPORTED", h, informe.texto, informe.pasos,
                                f"no comparable: {exc}")
    punto = res.points[0]
    if punto.value is None or not punto.value.defined:
        return InformeSimbolico("UNSUPPORTED", h, informe.texto, informe.pasos,
                                f"no comparable: {punto.diagnostic}")

    reales = _valores_reales(circuito, simbolos)
    nuestro = _evaluar_jw(h, reales, op.omega)
    if nuestro is None:
        return InformeSimbolico("UNSUPPORTED", h, informe.texto, informe.pasos,
                                "no comparable: H(s) tiene un polo en s=jω")
    motor = _fasor_decimal(punto.value.value)
    if not (_coincide_dec(nuestro.re, motor.re) and _coincide_dec(nuestro.im, motor.im)):
        return InformeSimbolico("UNSUPPORTED", h, informe.texto, informe.pasos,
                                f"NO COINCIDE en s=jω: simbólico {_fasor(nuestro)} vs "
                                f"motor {_fasor(motor)}")
    mod, fase = nuestro.modulus(), nuestro.phase()
    return InformeSimbolico("SOLVED", h, informe.texto, informe.pasos,
                            f"coincide con el motor de CA en s=jω (f={q.format()}): "
                            f"{_corto(mod)}∠{_corto(fase)} rad",
                            f"{_corto(mod)}∠{_corto(fase)} rad")


def _a_hz(frecuencia):
    """La frecuencia como `Quantity` en Hz con `f > 0`, o `None` si no lo es.

    `float`, texto que no parsea o una magnitud con la dimensión equivocada se
    declaran fuera del dominio: no se coaccionan.
    """
    try:
        q = frecuencia if isinstance(frecuencia, Quantity) else parse_quantity(frecuencia)
    except Exception:
        return None
    if not isinstance(q, Quantity) or q.dimension != FREQUENCY or q.to_base() <= 0:
        return None
    return q


def _etiqueta_hz(q: Quantity) -> str:
    """La frecuencia para **leer** en la tabla del barrido (6 cifras significativas).

    Es una etiqueta: el punto se resuelve y se contrasta con la frecuencia exacta
    del grid; solo el texto se acorta para que una tabla de barrido se lea.
    """
    ctx = Context(prec=6, rounding=ROUND_HALF_EVEN)
    v = ctx.plus(q.to_base()).normalize(ctx)
    return f"{v:f} Hz"


def _evaluar_jw(h, reales: dict, omega: Decimal):
    """Evalúa `H(s)` en `s = jω` y lo lleva a `DecimalComplex`; `None` si hay polo.

    `ω` viene del motor (`ACOperatingPoint.from_frequency`): el mismo `DecimalComplex`
    y el mismo π que él, así la única diferencia posible es la del **camino**.
    """
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    try:
        z = evalua(h, {**reales, "s": DecimalComplex(Decimal(0), omega)},
                   convierte=_sin_coaccion)
    except ZeroDivisionError:
        return None
    return _fasor_decimal(z)


def barrido_frecuencia(circuito: Circuit, entrada: str, salida: str, comun: str,
                       frecuencias, simbolos: dict | None = None) -> InformeBarrido:
    """Barre `|H(jω)|∠φ` de `H(s)` sobre una lista de frecuencias (ola 15, §4.12).

    **Reutiliza el contraste a `s = jω`** de la ola 12: la misma `H(s)`, el mismo
    `DecimalComplex` y el mismo π que el motor, y una sola llamada al motor de CA
    (`ac.response.frequency_response`) con **toda** la lista. Cada punto se compara
    fasor a fasor; el barrido es `SOLVED` solo si **todos** coinciden (estricto).

    Las frecuencias se pasan **explícitas** (el grid logarítmico lo arma el
    servicio con `ac.bode.log_frequencies`): así el dominio no inventa puntos. Una
    frecuencia que no sea `f > 0` en Hz → `INVALID_INPUT`; una `H(s)` que no se
    forme, o dos fuentes en la rama de entrada → el `UNSUPPORTED` del contraste.
    """
    informe = funcion_transferencia(circuito, entrada, salida, comun, simbolos)
    h = informe.expresion
    if informe.estado != "SOLVED":
        motivo = informe.comprobacion or informe.texto or "no se pudo formar H(s)"
        return InformeBarrido(informe.estado, informe.texto, (),
                              f"no comparable: {motivo}")
    qs = []
    for f in frecuencias:
        q = _a_hz(f)
        if q is None:
            return InformeBarrido("INVALID_INPUT", informe.texto, (),
                                  f"cada frecuencia debe ser f > 0 en Hz: {f!r}")
        qs.append(q)
    if not qs:
        return InformeBarrido("INVALID_INPUT", informe.texto, (), "sin frecuencias que barrer")

    chk, puerto = _excitado(circuito, entrada, comun)
    if chk is None:
        return InformeBarrido("UNSUPPORTED", informe.texto, (),
                              "no comparable: dos fuentes de tensión en la rama "
                              "de entrada (entrada/común)")

    from academic_core.domain.circuits.ac.operating_point import ACOperatingPoint
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.ac.topology import reference_net

    ref = reference_net(chk.nets)
    definicion = ResponseDefinition(
        "transfer", (Endpoint("voltage", entrada, comun),
                     Endpoint("voltage", salida, comun), puerto))
    try:
        res = frequency_response(chk, definicion, qs)
    except Exception as exc:  # el motor no cubre este caso: se declara, no se falla
        return InformeBarrido("UNSUPPORTED", informe.texto, (), f"no comparable: {exc}")

    reales = _valores_reales(circuito, simbolos)
    puntos, fallos = [], 0
    for q, punto in zip(qs, res.points):
        etiqueta = _etiqueta_hz(q)
        if punto.value is None or not punto.value.defined:
            puntos.append(PuntoBarrido(etiqueta, nota=f"punto no resuelto: {punto.diagnostic}"))
            fallos += 1
            continue
        nuestro = _evaluar_jw(h, reales,
                              ACOperatingPoint.from_frequency(q, ref).omega)
        if nuestro is None:
            puntos.append(PuntoBarrido(etiqueta, nota="H(s) tiene un polo en s=jω"))
            fallos += 1
            continue
        motor = _fasor_decimal(punto.value.value)
        coincide = (_coincide_dec(nuestro.re, motor.re)
                    and _coincide_dec(nuestro.im, motor.im))
        mod, fase = nuestro.modulus(), nuestro.phase()
        puntos.append(PuntoBarrido(
            etiqueta, _corto(mod), _corto(fase), coincide,
            "" if coincide else f"NO COINCIDE: simbólico {_fasor(nuestro)} vs "
                                f"motor {_fasor(motor)}"))
        if not coincide:
            fallos += 1
    rango = f"{_etiqueta_hz(qs[0])}–{_etiqueta_hz(qs[-1])}"
    if fallos:
        return InformeBarrido(
            "UNSUPPORTED", informe.texto, tuple(puntos),
            f"{fallos} de {len(qs)} puntos no coinciden con el motor de CA ({rango})")
    return InformeBarrido(
        "SOLVED", informe.texto, tuple(puntos),
        f"coincide con el motor de CA en los {len(qs)} puntos ({rango})")


def _sin_coaccion(v):
    """Deja el valor como está: sus símbolos ya viven en el campo de trabajo."""
    return v


def _excitado(circuito: Circuit, entrada: str, comun: str):
    """Copia lista para el motor de CA: la entrada excitada con 1 V (fase 0).

    Fuerza la fuente de tensión entre ``entrada`` y ``común`` a 1 V —el cociente
    no depende de la amplitud, pero así no hay fuente nula ni desfase que entren
    en él— y garantiza un nodo de referencia ``0``. R, L y C se conservan tal
    cual: el motor las lleva a `R`, `jωL` y `1/(jωC)` con su propio `ω`.

    Devuelve ``(circuito, ref_fuente)``; ``(None, None)`` si la rama de entrada
    lleva **dos** fuentes de tensión (sería ambiguo: una quedaría a 0 V = corto).
    """
    chk = Circuit(f"{circuito.name}·jω")
    puerto = None
    for c in circuito.components:
        if c.type.upper() == "V" and set(c.pins.values()) == {entrada, comun}:
            if puerto is not None:
                return None, None
            chk.add(Component(c.ref, "V", parse_quantity("1 V"), dict(c.pins)))
            puerto = c.ref
        else:
            chk.add(c)
    if puerto is None:
        puerto = _ref_libre(chk, "V")
        chk.add(Component(puerto, "V", parse_quantity("1 V"),
                          {"+": entrada, "-": comun}))
    if not any(nn.strip().upper() in ("0", "GND") for nn in chk.nets):
        chk.add(Component(_ref_libre(chk, "V"), "V", parse_quantity("0 V"),
                          {"+": "0", "-": comun}))
    return chk, puerto


def _valores_reales(circuito: Circuit, simbolos: dict | None) -> dict:
    """Símbolo -> valor (``Fraction`` en base) de R/L/C, ganancias E/G/H/F y razón de T."""
    por_ref = {str(ref): simbolo(sym) for ref, sym in (simbolos or {}).items()}
    reales = {}
    for c in circuito.components:
        ref = str(c.ref)
        if (ref in por_ref and c.value is not None
                and c.type.upper() in ("R", "L", "C", "E", "G", "H", "F", "T")):
            k, nombre = por_ref[ref]
            reales[nombre] = _ohm(c.value) / k
    return reales


def _fasor_decimal(z):
    """Lleva un real exacto o un fasor a ``DecimalComplex`` de trabajo (§4.12).

    ``RationalComplex`` se promociona una sola vez (exacto → aproximado, en el
    único sentido permitido); un ``Fraction``/``int`` real se convierte bajo el
    contexto de trabajo.
    """
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    from academic_core.domain.circuits.math.rational import RationalComplex
    from academic_core.domain.circuits.math.trig import make_context

    if isinstance(z, DecimalComplex):
        return z
    if isinstance(z, RationalComplex):
        return z.to_decimal()
    if isinstance(z, int) and not isinstance(z, bool):
        return DecimalComplex(Decimal(z), Decimal(0))
    if isinstance(z, Fraction):
        ctx = make_context()
        return DecimalComplex(
            ctx.divide(Decimal(z.numerator), Decimal(z.denominator)), Decimal(0))
    raise TypeError(f"no es un fasor ni un real exacto: {type(z).__name__}")


def _coincide_dec(a: Decimal, b: Decimal) -> bool:
    """Igualdad exacta o relativa ≤ ``TOLERANCIA_FASOR`` (los dos son `Decimal`)."""
    from academic_core.domain.circuits.math.trig import make_context

    if a == b:
        return True
    m = max(a.copy_abs(), b.copy_abs())
    if m == 0:
        return False
    ctx = make_context()
    return ctx.divide(ctx.subtract(a, b).copy_abs(), m) <= TOLERANCIA_FASOR


def _corto(d: Decimal) -> str:
    """Un `Decimal` para leer, con 6 cifras significativas."""
    return format(d, ".6g")


def _fasor(z) -> str:
    """Un fasor cartesiano (`DecimalComplex`) para leer."""
    signo = "+" if z.im >= 0 else "−"
    return f"{_corto(z.re)} {signo} j{_corto(z.im.copy_abs())}"


def _poda(bordes: list, rp: str, rn: str) -> list:
    """Quita ramas que terminan en punta (no llevan corriente): no cambian Z_eq."""
    cambio = True
    while cambio:
        cambio = False
        grado: dict = {}
        for u, v, _e in bordes:
            grado[u] = grado.get(u, 0) + 1
            grado[v] = grado.get(v, 0) + 1
        guarda = []
        for e in bordes:
            u, v = e[0], e[1]
            if (grado[u] == 1 and u not in (rp, rn)) or (grado[v] == 1 and v not in (rp, rn)):
                cambio = True
                continue
            guarda.append(e)
        bordes = guarda
    return bordes


def _alcanzables(bordes: list, rp: str) -> set:
    vecinos: dict = {}
    for u, v, _e in bordes:
        vecinos.setdefault(u, set()).add(v)
        vecinos.setdefault(v, set()).add(u)
    vistos, pila = {rp}, [rp]
    while pila:
        n = pila.pop()
        for m in vecinos.get(n, ()):
            if m not in vistos:
                vistos.add(m)
                pila.append(m)
    return vistos


def _pinta(bordes: list) -> str:
    return " · ".join(f"{texto(e)}[{u}↔{v}]" for u, v, e in bordes) or "—"


def _reduce(bordes: list, rp: str, rn: str, pasos: list):
    """Aplica serie/paralelo hasta una sola rama o hasta que ya no se pueda."""
    while True:
        bordes = _poda(bordes, rp, rn)   # tras cada fusión pueden quedar puntas
        if len(bordes) <= 1:
            return bordes, pasos
        hecho = False
        # 1) paralelo: dos ramas entre los mismos dos nodos
        for i in range(len(bordes)):
            for j in range(i + 1, len(bordes)):
                if frozenset((bordes[i][0], bordes[i][1])) == \
                        frozenset((bordes[j][0], bordes[j][1])):
                    e = Paralelo(bordes[i][2], bordes[j][2])
                    a = f"{texto(bordes[i][2])}//{texto(bordes[j][2])}"
                    bordes[i][2] = e
                    bordes.pop(j)
                    pasos.append(Paso("paralelo", f"{a} = {texto(e)}  →  {_pinta(bordes)}"))
                    hecho = True
                    break
            if hecho:
                break
        if hecho:
            continue
        # 2) serie: un nodo interior de grado 2 entre dos vecinos distintos
        grado: dict = {}
        for u, v, _e in bordes:
            grado[u] = grado.get(u, 0) + 1
            grado[v] = grado.get(v, 0) + 1
        for n, g in grado.items():
            if n in (rp, rn) or g != 2:
                continue
            inc = [k for k, (u, v, _e) in enumerate(bordes) if u == n or v == n]
            if len(inc) != 2:
                continue

            def otro(k, nodo=n):
                u, v, _e = bordes[k]
                return v if u == nodo else u

            k1, k2 = inc
            n1, n2 = otro(k1), otro(k2)
            if n1 == n2:
                continue  # sería paralelo: lo coge la regla de arriba
            e = Serie(bordes[k1][2], bordes[k2][2])
            a = f"{texto(bordes[k1][2])}+{texto(bordes[k2][2])}"
            for k in sorted((k1, k2), reverse=True):
                bordes.pop(k)
            bordes.append([n1, n2, e])
            pasos.append(Paso("serie", f"{a} = {texto(e)} (por {n})  →  {_pinta(bordes)}"))
            hecho = True
            break
        if not hecho:
            return bordes, pasos


# --------------------------------------------------------------------------- #
# El constructor transformado, resuelto por el motor exacto
# --------------------------------------------------------------------------- #

def _valor_sembrado(c: Component, simbolos: dict, valores: dict) -> Fraction:
    """El valor de ``c`` en la comprobación: ``k·valor`` de su símbolo, o su número."""
    if simbolos.get(c.ref):
        k, nombre = simbolo(simbolos[c.ref])
        if nombre in valores:
            return k * valores[nombre]
    return _ohm(c.value)


def _resistivo(circuito: Circuit, simbolos: dict, valores: dict, s: Fraction,
               referencia: str, test=None):
    """El circuito transformado en un `s` real: resistencias, y las fuentes anuladas.

    ``test=(entrada, común)`` deja el circuito excitado por una fuente de prueba
    de 1 V (para `H(s)`); sin ella, las fuentes se quedan y las anula el motor.
    Devuelve ``(circuito, signo)``: el signo relaciona la fuente con la entrada.
    """
    ohm = _ohm_unit()
    chk = Circuit(f"{circuito.name}·comprobación")
    signo = None
    n = 0
    for c in circuito.components:
        t = c.type.upper()
        if t in ("R", "L", "C"):
            v = _valor_sembrado(c, simbolos, valores)
            z = s * v if t == "L" else (Fraction(1) / (s * v) if t == "C" else v)
            n += 1
            chk.add(Component(f"R{n}", "R", Quantity(_dec(z), ohm), dict(c.pins)))
        elif t in ("E", "G", "H", "F", "T"):
            # Fuente dependiente o transformador: se conserva el control y la
            # ganancia (razón de espiras, en T) pasa a ser el número sembrado
            # (o su valor), en su unidad base (1, S u ohm).
            g = _valor_sembrado(c, simbolos, valores)
            chk.add(Component(c.ref, t, Quantity(_dec(g), parse_unit(c.value.unit.base)),
                              dict(c.pins), dict(c.parameters)))
        elif t == "O":
            chk.add(c)                       # op-amp ideal: ni valor ni parámetros
        elif t == "V":
            puerto = test is not None and set(c.pins.values()) == {test[0], test[1]}
            if puerto:
                signo = 1 if c.pins.get("+") == test[0] else -1
                chk.add(Component(c.ref, "V", parse_quantity("1 V"), dict(c.pins)))
            elif test is not None:
                chk.add(Component(c.ref, "V", parse_quantity("0 V"), dict(c.pins)))
            else:
                chk.add(c)
        elif t == "I":
            if test is not None:
                chk.add(Component(c.ref, "I", parse_quantity("0 A"), dict(c.pins)))
            else:
                chk.add(c)
    if test is not None and signo is None:
        chk.add(Component(_ref_libre(chk, "V"), "V", parse_quantity("1 V"),
                          {"+": test[0], "-": test[1]}))
        signo = 1
    if not any(nn.strip().upper() in ("0", "GND") for nn in chk.nets):
        chk.add(Component(_ref_libre(chk, "V"), "V", parse_quantity("0 V"),
                          {"+": "0", "-": referencia}))
    return chk, signo


def _ref_libre(chk: Circuit, letra: str) -> str:
    """La primera referencia ``V1``, ``V2``… que no choque con las ya usadas."""
    usados = {c.ref.upper() for c in chk.components}
    n = 1
    while f"{letra}{n}" in usados:
        n += 1
    return f"{letra}{n}"


def _coincide(a: Fraction, b: Fraction) -> bool:
    """Igualdad exacta o dentro de la tolerancia (el motor pasa por `Decimal`)."""
    if a == b:
        return True
    m = max(abs(a), abs(b))
    return m != 0 and abs(a - b) / m <= TOLERANCIA


def _comprueba_z(circuito: Circuit, positivo: str, negativo: str, expr,
                 simbolos: dict) -> str:
    """Contrasta Z(s) con el motor exacto en varios `s` reales (red resistiva)."""
    from academic_core.domain.circuits.thevenin.analysis import analyze_thevenin
    from academic_core.domain.circuits.thevenin.port import TheveninPort

    syms = sorted(simbolos_de(expr) - {"s"})
    rng = Random(_SEMILLA)
    # Potencias de 10: el circuito de comprobación no redondea al pasar por Decimal.
    valores = {s: Fraction(rng.choice(VALORES_SEMILLA)) for s in syms}
    tiene_s = "s" in simbolos_de(expr)
    puntos = PUNTOS_S if tiene_s else (Fraction(1),)
    vistos = 0
    for s in puntos:
        vals = {**valores, "s": s} if tiene_s else valores
        try:
            objetivo = evalua(expr, vals)
        except ZeroDivisionError:
            continue
        chk, _ = _resistivo(circuito, simbolos, valores, s, negativo)
        try:
            r = analyze_thevenin(chk, TheveninPort(positivo, negativo))
        except Exception as exc:  # el motor no cubre este caso: se declara, no se falla
            return f"no comprobable: {exc}"
        exacto = getattr(r, "_r_th_exact", None)
        if exacto is None:
            return "el motor exacto da Z no finita (no comparable)"
        if not _coincide(objetivo, Fraction(exacto)):
            return (f"NO COINCIDE en s={_num(s)}: simbólico {_num(objetivo)} Ω vs motor "
                    f"{_num(Fraction(exacto))} Ω")
        vistos += 1
    return f"coincide con el motor exacto en {vistos} punto(s) reales de s"


def _comprueba_h(circuito: Circuit, entrada: str, salida: str, comun: str, h,
                 simbolos: dict) -> str:
    """Contrasta H(s) con el MNA exacto excitado por una fuente de prueba de 1 V."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc

    syms = sorted(simbolos_de(h) - {"s"})
    rng = Random(_SEMILLA)
    valores = {s: Fraction(rng.choice(VALORES_SEMILLA)) for s in syms}
    tiene_s = "s" in simbolos_de(h)
    puntos = PUNTOS_S if tiene_s else (Fraction(1),)
    vistos = 0
    for s in puntos:
        vals = {**valores, "s": s} if tiene_s else valores
        try:
            objetivo = evalua(h, vals)
        except ZeroDivisionError:
            continue
        chk, signo = _resistivo(circuito, simbolos, valores, s, comun, test=(entrada, comun))
        try:
            sol = resolver_dc(chk).solucion.tensiones
        except Exception as exc:  # el motor no cubre este caso: se declara, no se falla
            return f"no comprobable: {exc}"
        num = signo * (sol.get(salida, Fraction(0)) - sol.get(comun, Fraction(0)))
        if not _coincide(objetivo, num):
            return (f"NO COINCIDE en s={_num(s)}: simbólico {_num(objetivo)} vs motor "
                    f"{_num(num)} (¿no es un divisor?)")
        vistos += 1
    return f"coincide con el motor exacto (MNA) en {vistos} punto(s) reales de s"


__all__ = [
    "Cociente", "InformeBarrido", "InformeSimbolico", "Neg", "PUNTOS_S",
    "Paralelo", "Paso", "Producto", "PuntoBarrido", "Serie", "Suma",
    "TOLERANCIA_FASOR", "Valor", "barrido_frecuencia",
    "contraste_frecuencia", "equivalente_simbolico", "evalua",
    "funcion_transferencia", "simbolo", "simbolos_de", "texto", "texto_de",
]
