# SPDX-License-Identifier: MIT
"""§4.11 (primera tajada): reducción simbólica serie/paralelo y formato «//».

El MNA numérico (`mna/solver.py`) resuelve con `Fraction` a partir de `Quantity`
numéricas; los exámenes, en cambio, piden **expresiones** (`R_th = R1//R2+R3`).
Aquí no hay un CAS completo: se reduce la red pasiva de dos terminales aplicando,
mientras se pueda, las dos reglas (serie y paralelo) y se escribe el resultado en
el **formato estilo UPC** (paralelos con `//`). Lo que no sea reducible
serie/paralelo —un puente, por ejemplo— **se declara** y no se aproxima.

Las fuentes se **anulan** como manda Thévenin: la de tensión, a corto; la de
corriente, a abierto.

Segundo camino independiente: el mismo valor, con datos numéricos sembrados, sale
del motor exacto de Thévenin (`thevenin.analysis.analyze_thevenin`: fuente de
prueba + MNA), que no usa estas reglas; si no coinciden, el informe lo dice. No
hay Qt.

Cap declarado: ≤ 12 símbolos (§4.11); por encima, se declara `LIMIT_EXCEEDED`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from random import Random

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import (
    Quantity, parse_quantity, parse_unit,
)

#: Tope de símbolos del §4.11: por encima, no se inventa una expresión.
TOPE_SIMBOLOS = 12
_SEMILLA = 20261016
_OHM = None


def _ohm_unit():
    global _OHM
    if _OHM is None:
        _OHM = parse_unit("ohm")
    return _OHM


# --------------------------------------------------------------------------- #
# Expresiones serie/paralelo (el álgebra mínima que necesitan estas reglas)
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Valor:
    """Un valor: un símbolo (``R1``) o un número (``2 kΩ``)."""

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


def texto(expr) -> str:
    """Escribe la expresión en formato UPC: ``R1//R2+R3`` (∥ liga más que +)."""
    return texto_de(expr, 0)


def texto_de(expr, prec: int) -> str:
    if isinstance(expr, Valor):
        cuerpo, p = expr.texto, 3
    elif isinstance(expr, Paralelo):
        cuerpo = f"{texto_de(expr.izq, 2)}//{texto_de(expr.der, 2)}"
        p = 2
    else:
        cuerpo = f"{texto_de(expr.izq, 1)}+{texto_de(expr.der, 1)}"
        p = 1
    return f"({cuerpo})" if p < prec else cuerpo


def evalua(expr, valores: dict) -> Fraction:
    """Sustituye los símbolos de ``valores`` (o el número propio) y calcula."""
    if isinstance(expr, Valor):
        if expr.numero is not None:
            return expr.numero
        try:
            return Fraction(valores[expr.texto])
        except KeyError:
            raise KeyError(f"falta el valor del símbolo {expr.texto!r}") from None
    if isinstance(expr, Serie):
        return evalua(expr.izq, valores) + evalua(expr.der, valores)
    a = evalua(expr.izq, valores)
    b = evalua(expr.der, valores)
    if a + b == 0:
        raise ZeroDivisionError(f"paralelo de resistencia nula: {texto(expr)}")
    return a * b / (a + b)


def simbolos_de(expr) -> set:
    if isinstance(expr, Valor):
        return set() if expr.numero is not None else {expr.texto}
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
    valor: str = ""        # doble vista: valor numérico cuando no hay símbolos

    def linea(self) -> str:
        if self.estado != "SOLVED":
            return f"{self.estado}: {self.comprobacion or self.texto}"
        cola = f" = {self.texto}"
        if self.valor:
            cola += f" = {self.valor}"
        return cola.strip()


def _ohm(q: Quantity) -> Fraction:
    return Fraction(q.to_base())


def _dec(v) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(v.numerator) / Decimal(v.denominator)


def _num(v: Fraction) -> str:
    """Un número para leer en un mensaje, sin notación científica rara."""
    return f"{float(v):g}"


# --------------------------------------------------------------------------- #
# La reducción
# --------------------------------------------------------------------------- #

def equivalente_simbolico(circuito: Circuit, positivo: str, negativo: str,
                          simbolos: dict | None = None) -> InformeSimbolico:
    """Resistencia equivalente entre dos nodos, con valores simbólicos o numéricos.

    ``simbolos`` asocia ``ref`` (``R1``) a su símbolo (``R1``, ``Rs``…); las
    resistencias que no aparezcan llevan su valor numérico. Solo se cubren R, V
    e I: cualquier otro tipo se declara `UNSUPPORTED` (no se aproxima).
    """
    positivo = str(positivo).strip()
    negativo = str(negativo).strip()
    if not positivo or not negativo or positivo == negativo:
        return InformeSimbolico("INVALID_INPUT", None,
                                "los dos terminales deben ser nodos distintos")
    if positivo not in circuito.nets or negativo not in circuito.nets:
        return InformeSimbolico("INVALID_INPUT", None,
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
        if t == "R":
            if c.value is None:
                return InformeSimbolico("UNSUPPORTED", None,
                                        f"{c.ref}: resistencia sin valor", tuple(pasos))
            nombre = simbolos.get(c.ref)
            if nombre:
                expr = Valor(str(nombre))
                reales[str(nombre)] = _ohm(c.value)
            else:
                expr = Valor(c.value.format(), _ohm(c.value))
            aristas.append([c.pins["1"], c.pins["2"], expr])
        elif t == "V":
            u, v = c.pins["+"], c.pins["-"]
            une(u, v)
            pasos.append(Paso("fuente de tensión a corto",
                              f"{c.ref} se anula (corto): {u}≡{v}"))
        elif t == "I":
            pasos.append(Paso("fuente de corriente a abierto",
                              f"{c.ref} se anula (abierto)"))
        else:
            return InformeSimbolico(
                "UNSUPPORTED", None,
                f"{c.ref}: el equivalente simbólico cubre R, V e I (tipo {t} fuera)",
                tuple(pasos))

    rp, rn = raiz(positivo), raiz(negativo)
    if rp == rn:
        pasos.append(Paso("corto", f"{positivo} y {negativo} están unidos: R=0"))
        return InformeSimbolico("SOLVED", Valor("0", Fraction(0)), "0",
                                tuple(pasos), "los terminales están en corto")

    bordes: list = []
    for u, v, e in aristas:
        ru, rv = raiz(u), raiz(v)
        if ru != rv:
            bordes.append([ru, rv, e])

    bordes = _poda(bordes, rp, rn)
    vistos = _alcanzables(bordes, rp)
    if rn not in vistos:
        return InformeSimbolico("ABIERTO", None, "",
                                tuple(pasos), f"no hay camino entre {positivo} y {negativo}")
    bordes = [e for e in bordes if e[0] in vistos and e[1] in vistos]

    usados = set()
    for _u, _v, e in bordes:
        usados |= simbolos_de(e)
    if len(usados) > TOPE_SIMBOLOS:
        return InformeSimbolico(
            "LIMIT_EXCEEDED", None, f"{len(usados)} símbolos > tope {TOPE_SIMBOLOS}",
            tuple(pasos), f"demasiados símbolos ({len(usados)} > {TOPE_SIMBOLOS})")

    bordes, pasos = _reduce(bordes, rp, rn, pasos)

    if len(bordes) != 1 or frozenset((bordes[0][0], bordes[0][1])) != frozenset((rp, rn)):
        return InformeSimbolico(
            "UNSUPPORTED", None, "no reducible serie/paralelo (queda un puente)",
            tuple(pasos),
            f"quedan {len(bordes)} resistencias: no es serie/paralelo, no se aproxima")

    expr = bordes[0][2]
    # Doble vista: si todo símbolo tiene su valor real, se da también el número.
    valor = ""
    if not (simbolos_de(expr) - set(reales)):
        try:
            valor = Quantity(_dec(evalua(expr, reales)), _ohm_unit()).format()
        except ZeroDivisionError:
            valor = ""
    comprobacion = _comprueba(circuito, positivo, negativo, expr, simbolos)
    return InformeSimbolico("SOLVED", expr, texto(expr), tuple(pasos), comprobacion, valor)


def _poda(bordes: list, rp: str, rn: str) -> list:
    """Quita ramas que terminan en punta (no llevan corriente): no cambian R_eq."""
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
        hecho = False
        # 1) paralelo: dos ramas entre los mismos dos nudos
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
        # 2) serie: un nudo interior de grado 2 entre dos vecinos distintos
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
# Segundo camino independiente: el motor exacto de Thévenin
# --------------------------------------------------------------------------- #

def _comprueba(circuito: Circuit, positivo: str, negativo: str, expr, simbolos: dict) -> str:
    """Valora la expresión con datos sembrados y la contrasta con el motor exacto."""
    from academic_core.domain.engineering.thevenin.analysis import analyze_thevenin
    from academic_core.domain.engineering.thevenin.port import TheveninPort

    syms = sorted(simbolos_de(expr))
    rng = Random(_SEMILLA)
    # Enteros: así el circuito de comprobación no redondea al pasar por Decimal.
    valores = {s: Fraction(rng.randint(2, 900)) for s in syms}
    try:
        objetivo = evalua(expr, valores)
    except ZeroDivisionError as exc:
        return f"no comprobable: {exc}"

    # Circuito numérico: los mismos componentes con los datos sembrados; las
    # fuentes se quedan (analyze_thevenin las anula por su cuenta: otro camino).
    chk = Circuit(f"{circuito.name}·comprobación")
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            nombre = simbolos.get(c.ref)
            v = valores[nombre] if nombre else _ohm(c.value)
            chk.add(Component(c.ref, "R", Quantity(_dec(v), _ohm_unit()), dict(c.pins)))
        else:
            chk.add(c)
    if not any(n.strip().upper() in ("0", "GND") for n in chk.nets):
        chk.add(Component("V0", "V", parse_quantity("0 V"), {"+": "0", "-": negativo}))

    try:
        r = analyze_thevenin(chk, TheveninPort(positivo, negativo))
    except Exception as exc:  # el motor no cubre este caso: se declara, no se falla
        return f"no comprobable: {exc}"
    exacto = getattr(r, "_r_th_exact", None)
    if exacto is None:
        return "el motor exacto da Rth no finita (no comparable)"
    if Fraction(exacto) == objetivo:
        return f"coincide con el motor exacto (R_eq = {_num(objetivo)} Ω)"
    return (f"NO COINCIDE: simbólico {_num(objetivo)} Ω vs motor "
            f"{_num(Fraction(exacto))} Ω")


__all__ = [
    "InformeSimbolico", "Paso", "Paralelo", "Serie", "Valor", "TOPE_SIMBOLOS",
    "equivalente_simbolico", "evalua", "simbolos_de", "texto", "texto_de",
]
