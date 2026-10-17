# SPDX-License-Identifier: MIT
"""§4.11/§4.12: cálculo simbólico de circuitos — impedancias en `s` y `H(s)`.

El MNA numérico (`mna/solver.py`) resuelve con `Fraction` a partir de `Quantity`
numéricas; los exámenes, en cambio, piden **expresiones** (`R_th = R1//R2+R3`,
`H(s)`, `Z(s)`). Aquí no hay un CAS completo: se reduce la red de dos terminales
aplicando, mientras se pueda, las dos reglas (serie y paralelo) y se escribe el
resultado en el **formato estilo UPC** (paralelos con `//`). Lo que no sea
reducible serie/paralelo —un puente, por ejemplo— **se declara** y no se aproxima.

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
#: Puntos reales de `s` para el segundo camino (cerca de 0 y de ∞ incluidos).
#: Potencias de 10 y sus inversas: así `s·L` y `1/(s·C)` caen en decimales finitos.
PUNTOS_S = (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800))
#: Valores sembrados de los elementos: potencias de 10, por el mismo motivo.
VALORES_SEMILLA = (10, 100, 1000, 10000)
#: Tolerancia relativa del contraste: `Decimal` no da más de ~28 cifras.
TOLERANCIA = Fraction(1, 10 ** 12)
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


@dataclass(frozen=True)
class Cociente:
    num: object
    den: object


def texto(expr) -> str:
    """Escribe la expresión en formato UPC: ``R1//R2+R3``, ``s*L1``, ``1/(s*C1)``."""
    return texto_de(expr, 0)


def texto_de(expr, prec: int) -> str:
    if isinstance(expr, Valor):
        cuerpo, p = expr.texto, 4
    elif isinstance(expr, Producto):
        cuerpo = f"{texto_de(expr.izq, 3)}*{texto_de(expr.der, 3)}"
        p = 3
    elif isinstance(expr, Cociente):
        cuerpo = f"{texto_de(expr.num, 3)}/{texto_de(expr.den, 4)}"
        p = 3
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
    if isinstance(expr, Producto):
        return evalua(expr.izq, valores) * evalua(expr.der, valores)
    if isinstance(expr, Cociente):
        d = evalua(expr.den, valores)
        if d == 0:
            raise ZeroDivisionError(f"división por cero en {texto(expr)}")
        return evalua(expr.num, valores) / d
    a = evalua(expr.izq, valores)
    b = evalua(expr.der, valores)
    if a + b == 0:
        raise ZeroDivisionError(f"paralelo de impedancia nula: {texto(expr)}")
    return a * b / (a + b)


def simbolos_de(expr) -> set:
    if isinstance(expr, Valor):
        return set() if expr.numero is not None else {expr.texto}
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

    usados = set()
    for _u, _v, e in bordes:
        usados |= simbolos_de(e)
    usados -= {"s"}
    if len(usados) > TOPE_SIMBOLOS:
        return ("LIMIT_EXCEEDED", None, pasos, reales,
                f"demasiados símbolos ({len(usados)} > {TOPE_SIMBOLOS})")

    bordes, pasos = _reduce(bordes, rp, rn, pasos)
    if len(bordes) != 1 or frozenset((bordes[0][0], bordes[0][1])) != frozenset((rp, rn)):
        return ("UNSUPPORTED", None, pasos, reales,
                f"quedan {len(bordes)} impedancias: no es serie/paralelo, no se aproxima")
    return "SOLVED", bordes[0][2], pasos, reales, ""


def equivalente_simbolico(circuito: Circuit, positivo: str, negativo: str,
                          simbolos: dict | None = None) -> InformeSimbolico:
    """Impedancia equivalente entre dos nodos (R, L, C), en `s`, formato UPC.

    ``simbolos`` asocia ``ref`` (``R1``) a su símbolo (``R1``, ``Rs``…); los
    elementos que no aparezcan llevan su valor numérico. Las fuentes se anulan y
    lo que no sea serie/paralelo (un puente) se declara `UNSUPPORTED`.
    """
    reales: dict = {}
    estado, expr, pasos, reales, detalle = _construye(circuito, positivo, negativo, simbolos)
    if estado != "SOLVED":
        return InformeSimbolico(estado, None, detalle, tuple(pasos), detalle)
    comprobacion = _comprueba_z(circuito, positivo, negativo, expr, dict(simbolos or {}))
    valor = ""
    if "s" not in simbolos_de(expr) and not (simbolos_de(expr) - set(reales)):
        try:
            valor = Quantity(_dec(evalua(expr, reales)), _ohm_unit()).format()
        except ZeroDivisionError:
            valor = ""
    return InformeSimbolico("SOLVED", expr, texto(expr), tuple(pasos), comprobacion, valor)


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
    de 1 V) comprueba que la red **es** un divisor; si no lo es, se declara.
    """
    if str(entrada).strip() == str(comun).strip() or str(salida).strip() == str(comun).strip():
        return InformeSimbolico("INVALID_INPUT", None,
                                "la entrada, la salida y el común deben ser nodos distintos")
    e1, z1, pasos1, _r1, det1 = _construye(circuito, entrada, salida, simbolos,
                                            fuentes=(entrada, comun))
    e2, z2, pasos2, _r2, det2 = _construye(circuito, salida, comun, simbolos,
                                           fuentes=(entrada, comun))
    if e1 != "SOLVED" or e2 != "SOLVED":
        malo = det1 if e1 != "SOLVED" else det2
        return InformeSimbolico("UNSUPPORTED", None,
                                f"no se reduce a un divisor: {malo}", tuple(pasos1))
    h = Cociente(z2, Serie(z1, z2))
    comprobacion = _comprueba_h(circuito, entrada, salida, comun, h, dict(simbolos or {}))
    if not comprobacion.startswith("coincide"):
        # La fórmula del divisor es una hipótesis: si el motor la desmiente, se declara.
        return InformeSimbolico("UNSUPPORTED", None,
                                f"la red no se comporta como un divisor: {comprobacion}",
                                _junta(pasos1, pasos2))
    return InformeSimbolico("SOLVED", h, texto(h), _junta(pasos1, pasos2), comprobacion)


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
# El constructor transformado, resuelto por el motor exacto
# --------------------------------------------------------------------------- #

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
            nombre = simbolos.get(c.ref)
            v = valores[nombre] if nombre in valores else _ohm(c.value)
            z = s * v if t == "L" else (Fraction(1) / (s * v) if t == "C" else v)
            n += 1
            chk.add(Component(f"R{n}", "R", Quantity(_dec(z), ohm), dict(c.pins)))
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
    from academic_core.domain.engineering.thevenin.analysis import analyze_thevenin
    from academic_core.domain.engineering.thevenin.port import TheveninPort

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
    from academic_core.domain.engineering.circuits.solver import resolver_dc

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
    "Cociente", "InformeSimbolico", "PUNTOS_S", "Paralelo", "Paso", "Producto",
    "Serie", "TOPE_SIMBOLOS", "Valor", "equivalente_simbolico", "evalua",
    "funcion_transferencia", "simbolos_de", "texto", "texto_de",
]
