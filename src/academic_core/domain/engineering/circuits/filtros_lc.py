# SPDX-License-Identifier: MIT
"""CI-9 (ola 23): el filtro pasivo LC en escalera, como contraste (§10.11).

Síntesis de Darlington de una escalera **doblemente terminada** sin pérdidas
a partir del prototipo paso bajo (`Ωp = 1`, `Rs = 1`):

1. `S21 = K·P(s)/E(s)` (el prototipo normalizado a máximo 1) y
   `F(s)·F(−s) = E(s)·E(−s) − K²·P(s)·P(−s)`; `F` toma las raíces del
   semiplano izquierdo (las del eje `jω` van por pares, una de cada
   conjugada). `S11 = −F/E`.
2. `Y_in = (E + F)/(E − F)` y fracción continua de Cauer «mínimo de
   bobinas»: condensador en paralelo, bobina en serie… El resto final es la
   conductancia de la carga.
3. **Ceros de transmisión** finitos (Chebyshev II y elíptico de orden
   impar): antes de cada uno se quita una parte del condensador en paralelo
   que deja `Y(jωz) = 0` (`C = Y(jωz)/(jωz)`), y después el tanque L∥C en
   serie que resuena en `ωz` (residuo del polo de `Z` en `jωz`). El orden
   de extracción se prueba hasta que todos los elementos salen positivos.
4. **Transformación de elementos** (`Rs = R0`): paso bajo `L·R0/ωp`,
   `C/(R0·ωp)`; paso alto, banda y rechazo cambian cada bobina y cada
   condensador por su equivalente (L ↔ C, tanques serie o paralelo).

No se ofrecen: el paso todo (necesita celosía) y el Chebyshev II o el
elíptico de orden par (`|H(∞)| ≠ 0`: no hay escalera LC sin transformador).

La comprobación independiente es el MNA de alterna del netlist (`R`, `L`,
`C`): `V(out)/V(in) = H(s)·√(RL/Rs)/2`.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_sqrt

__all__ = ["Escalera", "circuito_escalera", "sintetiza_escalera"]

_CERO = Decimal(0)
_UNO = Decimal(1)


# ---------------------------------------------------------------------------
# Polinomios (coeficientes descendentes, Decimal)
# ---------------------------------------------------------------------------

def _recorta(p: tuple) -> tuple:
    i = 0
    while i < len(p) - 1 and p[i] == 0:
        i += 1
    return tuple(p[i:])


def _suma(a: tuple, b: tuple) -> tuple:
    n = max(len(a), len(b))
    a = (_CERO,) * (n - len(a)) + tuple(a)
    b = (_CERO,) * (n - len(b)) + tuple(b)
    return _recorta(tuple(x + y for x, y in zip(a, b)))


def _escala(a: tuple, k: Decimal) -> tuple:
    return tuple(x * k for x in a)


def _producto(a: tuple, b: tuple) -> tuple:
    salida = [_CERO] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            salida[i + j] += x * y
    return _recorta(tuple(salida))


def _division(a: tuple, b: tuple) -> tuple:
    """`(cociente, resto)` de `a/b`.

    Los coeficientes principales del resto que no llegan a `1e-35` veces el
    mayor del dividendo son redondeo (la división de la fracción continua es
    exacta en aritmética exacta) y se quitan.
    """
    escala = max((abs(x) for x in a), default=_CERO)
    a = list(a)
    b = _recorta(b)
    if len(a) < len(b):
        return (_CERO,), tuple(a)
    cociente = []
    for i in range(len(a) - len(b) + 1):
        coef = a[i] / b[0]
        cociente.append(coef)
        for j, y in enumerate(b):
            a[i + j] -= coef * y
    resto = list(a[len(a) - len(b) + 1:]) if len(b) > 1 else [_CERO]
    while len(resto) > 1 and abs(resto[0]) <= Decimal("1e-35") * escala:
        resto.pop(0)
    if len(resto) == 1 and abs(resto[0]) <= Decimal("1e-35") * escala:
        resto = [_CERO]
    return tuple(cociente), tuple(resto)


def _espejo(a: tuple) -> tuple:
    """`p(−s)`."""
    n = len(a) - 1
    return tuple(x if (n - i) % 2 == 0 else -x for i, x in enumerate(a))


def _evalua(a: tuple, s: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(_CERO, _CERO)
    for x in a:
        acc = acc * s + DecimalComplex(x, _CERO)
    return acc


def _de_raices(raices) -> tuple:
    """`∏(s − r)` real: raíces reales y pares conjugados (`im > 0` cuenta el par)."""
    p = (_UNO,)
    for r in raices:
        if abs(r.im) <= Decimal("1e-40") * max(_UNO, r.modulus()):
            p = _producto(p, (_UNO, -r.re))
        elif r.im > 0:
            p = _producto(p, (_UNO, Decimal(-2) * r.re, r.re * r.re + r.im * r.im))
    return p


# ---------------------------------------------------------------------------
# Síntesis
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Escalera:
    """La escalera normalizada (`Rs = 1`, `Ωp = 1`).

    `ramas`: tuplas `(posición, tipo, valores)` en orden desde la fuente:
    `("paralelo", "C", (c,))`, `("serie", "L", (l,))` o
    `("serie", "tanque", (l, c))` (bobina y condensador en paralelo en la
    rama serie). `carga` es la resistencia de carga normalizada.
    """

    ramas: tuple
    carga: Decimal
    nota: str = ""


def _f_de_darlington(e: tuple, p: tuple, k: Decimal) -> tuple:
    """`F` mónico con `F(s)F(−s) = E(s)E(−s) − K²P(s)P(−s)`."""
    q = _suma(_producto(e, _espejo(e)), _escala(_producto(p, _espejo(p)), -k * k))
    # q es par: q(s) = r(y), y = s².
    grado = len(q) - 1
    r = tuple(q[i] for i in range(0, grado + 1, 2))
    mayor = max(abs(x) for x in r)
    r = tuple(x if abs(x) > Decimal("1e-40") * mayor else _CERO for x in r)
    ceros_y = 0
    while r and r[-1] == 0:
        r = r[:-1]
        ceros_y += 1
    raices = []
    if len(r) > 1:
        resultado = durand_kerner_roots(make_polynomial(r))
        if resultado.status != "completed":
            raise EntradaInvalida("Durand-Kerner no convergió en F(s)F(−s)")
        raices = list(resultado.roots)
    f = (_UNO,) + (_CERO,) * ceros_y          # s^(ceros en y = 0)
    eje = []
    for y in raices:
        escala = max(_UNO, y.modulus())
        if abs(y.im) <= Decimal("1e-20") * escala and y.re < 0:
            eje.append(-y.re)                 # s = ±j√b: en el eje jω
            continue
        s = y.sqrt()
        if s.re > 0:
            s = -s
        if y.im > Decimal("1e-20") * escala:
            f = _producto(f, (_UNO, Decimal(-2) * s.re, s.re * s.re + s.im * s.im))
        elif abs(y.im) <= Decimal("1e-20") * escala:
            f = _producto(f, (_UNO, -s.re))
        # la raíz conjugada (y.im < 0) ya entró con su pareja
    eje.sort()
    if len(eje) % 2:
        raise EntradaInvalida("raíces de F en el eje jω sin pareja")
    derivada = _deriva(r)
    segunda = _deriva(derivada)
    for i in range(0, len(eje), 2):
        # Raíz doble de r(y): Durand-Kerner la da con la mitad de las cifras;
        # Newton sobre r'(y), que la tiene simple, devuelve las demás.
        y = -(eje[i] + eje[i + 1]) / 2
        for _ in range(8):
            d2 = _evalua_real(segunda, y)
            if d2 == 0:
                break
            paso = _evalua_real(derivada, y) / d2
            y -= paso
            if abs(paso) <= Decimal("1e-48") * max(_UNO, abs(y)):
                break
        f = _producto(f, (_UNO, _CERO, -y))
    return f


def _deriva(p: tuple) -> tuple:
    n = len(p) - 1
    if n == 0:
        return (_CERO,)
    return tuple(x * Decimal(n - i) for i, x in enumerate(p[:-1]))


def _evalua_real(p: tuple, x: Decimal) -> Decimal:
    acc = _CERO
    for c in p:
        acc = acc * x + c
    return acc


def _intenta(y_num: tuple, y_den: tuple, ceros: tuple) -> Escalera | None:
    """Fracción continua con los ceros finitos en el orden dado."""
    ramas = []
    num, den = _recorta(y_num), _recorta(y_den)
    tolerancia = Decimal("1e-25")
    for wz in ceros:
        s = DecimalComplex(_CERO, wz)
        valor = _evalua(num, s) / _evalua(den, s)
        c_p = valor.im / wz
        if c_p < -tolerancia:
            return None
        if c_p > 0:
            ramas.append(("paralelo", "C", (c_p,)))
            num = _suma(num, _escala(_producto((_UNO, _CERO), den), -c_p))
        # num tiene ahora el factor s² + wz²
        factor = (_UNO, _CERO, wz * wz)
        num1, resto = _division(num, factor)
        if any(abs(x) > tolerancia * max(abs(c) for c in num) for x in resto):
            return None
        # Z = den/(factor·num1): residuo del polo en jwz → tanque serie.
        dos_k = (_evalua(den, s) / (_evalua(num1, s) * s)).re
        if dos_k <= 0:
            return None
        ramas.append(("serie", "tanque", (dos_k / (wz * wz), _UNO / dos_k)))
        resto_num = _suma(den, _escala(_producto((_UNO, _CERO), num1), -dos_k))
        den2, resto2 = _division(resto_num, factor)
        if any(abs(x) > tolerancia * max(abs(c) for c in resto_num) for x in resto2):
            return None
        num, den = num1, den2               # Y siguiente = num1/den2
    # Resto: polos en el infinito, alternando paralelo C y serie L.
    es_y = True
    for _ in range(64):
        num, den = _recorta(num), _recorta(den)
        if len(num) == len(den) + 1:
            elemento = num[0] / den[0]
            if elemento <= 0:
                return None
            ramas.append(("paralelo", "C", (elemento,)) if es_y
                         else ("serie", "L", (elemento,)))
            escala = max(abs(x) for x in num)
            nuevo = list(_suma(num, _escala(den + (_CERO,), -elemento)))
            while len(nuevo) > 1 and abs(nuevo[0]) <= Decimal("1e-35") * escala:
                nuevo.pop(0)
            num, den = den, tuple(nuevo)
            es_y = not es_y
            continue
        if len(num) == len(den):
            g = num[0] / den[0]
            sobra = _suma(num, _escala(den, -g))
            if g <= 0 or any(abs(x) > Decimal("1e-30") * max(abs(c) for c in num)
                             for x in sobra):
                return None
            carga = _UNO / g if es_y else g
            return Escalera(tuple(ramas), carga)
        if all(x == 0 for x in den):
            return None
        # num de menor grado: se cambia de Y a Z sin elemento
        num, den = den, num
        es_y = not es_y
    return None


def sintetiza_escalera(proto) -> Escalera:
    """La escalera normalizada del prototipo paso bajo (`filtros_aprox`)."""
    e = _de_raices(proto.polos)
    ceros = tuple(proto.ceros)
    p = _de_raices(ceros) if ceros else (_UNO,)
    if len(p) - 1 >= len(e) - 1:
        raise EntradaInvalida(
            "|H(∞)| ≠ 0 (Chebyshev II o elíptico de orden par): no hay escalera "
            "LC doblemente terminada sin transformador")
    k = proto.ganancia * e[-1] / p[-1]
    f = _f_de_darlington(e, p, k)
    y_num = _suma(e, f)
    y_den = _suma(e, _escala(f, -_UNO))
    finitos = sorted({z.im for z in ceros if z.im > 0})
    for orden in itertools.permutations(finitos):
        escalera = _intenta(y_num, y_den, orden)
        if escalera is not None:
            return escalera
    raise EntradaInvalida("ningún orden de extracción da elementos positivos")


# ---------------------------------------------------------------------------
# Desnormalización y netlist
# ---------------------------------------------------------------------------

def _bipolo(tipo: str, valor: Decimal, r: str, wp: Decimal, w0, b, r0: Decimal):
    """Un elemento normalizado (`L` o `C`) ya transformado: `(forma, partes)`.

    `forma`: `L`, `C`, `serie` o `paralelo` (de dos elementos `(tipo, valor)`).
    """
    if r == "paso_bajo":
        return (tipo, valor * r0 / wp) if tipo == "L" else (tipo, valor / (r0 * wp))
    if r == "paso_alto":
        return ("C", _UNO / (valor * r0 * wp)) if tipo == "L" else ("L", r0 / (valor * wp))
    if r == "paso_banda":
        if tipo == "L":
            return ("serie", (("L", valor * r0 / b), ("C", b / (valor * r0 * w0 * w0))))
        return ("paralelo", (("C", valor / (r0 * b)), ("L", r0 * b / (valor * w0 * w0))))
    if r == "rechazo_banda":
        if tipo == "L":
            return ("paralelo", (("C", _UNO / (valor * r0 * b)),
                                 ("L", valor * r0 * b / (w0 * w0))))
        return ("serie", (("L", r0 / (valor * b)), ("C", valor * b / (r0 * w0 * w0))))
    raise EntradaInvalida(f"la escalera LC no se ofrece en {r}")


def desnormaliza(escalera: Escalera, r: str, wp: Decimal, w0, b,
                 r0: Decimal) -> tuple:
    """`(ramas, rs, rl)`: cada rama `(posición, lista de bipolos en paralelo)`."""
    ramas = []
    for posicion, tipo, valores in escalera.ramas:
        if tipo == "tanque":
            l, c = valores
            partes = (_bipolo("L", l, r, wp, w0, b, r0), _bipolo("C", c, r, wp, w0, b, r0))
        else:
            partes = (_bipolo(tipo, valores[0], r, wp, w0, b, r0),)
        ramas.append((posicion, partes))
    return tuple(ramas), r0, escalera.carga * r0


def circuito_escalera(ramas: tuple, rs: Decimal, rl: Decimal):
    """`V1 – Rs – escalera – RL`, salida en `out` (sobre `RL`)."""
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import Quantity, parse_unit

    unidades = {"R": parse_unit("ohm"), "L": parse_unit("H"), "C": parse_unit("F")}
    circuito = Circuit("escalera-lc")
    cuenta = {"R": 0, "L": 0, "C": 0}
    internos = [0]

    def nuevo() -> str:
        internos[0] += 1
        return f"x{internos[0]}"

    def elemento(tipo, valor, a, b):
        cuenta[tipo] += 1
        circuito.add(Component(f"{tipo}{cuenta[tipo]}", tipo,
                               Quantity(valor, unidades[tipo]), {"1": a, "2": b}))

    def bipolo(desc, a, b):
        forma, contenido = desc
        if forma in ("L", "C"):
            elemento(forma, contenido, a, b)
        elif forma == "serie":
            medio = nuevo()
            bipolo(contenido[0], a, medio)
            bipolo(contenido[1], medio, b)
        else:   # paralelo
            bipolo(contenido[0], a, b)
            bipolo(contenido[1], a, b)

    circuito.add(Component("V1", "V", Quantity(_UNO, parse_unit("V")),
                           {"+": "in", "-": "0"}))
    total_serie = sum(1 for posicion, _p in ramas if posicion == "serie")
    contador = [0]

    def nudo(k: int) -> str:
        return "out" if k == total_serie else f"n{k}"

    actual = nudo(0)
    elemento("R", rs, "in", actual)
    for posicion, partes in ramas:
        if posicion == "paralelo":
            for parte in partes:
                bipolo(parte, actual, "0")
        else:
            contador[0] += 1
            siguiente = nudo(contador[0])
            for parte in partes:
                bipolo(parte, actual, siguiente)
            actual = siguiente
    elemento("R", rl, actual, "0")
    return circuito


def factor_terminaciones(rs: Decimal, rl: Decimal) -> Decimal:
    """`2·√(Rs/RL)`: lo que separa `V(out)/V(in)` de `S21`."""
    return Decimal(2) * decimal_sqrt(rs / rl)
