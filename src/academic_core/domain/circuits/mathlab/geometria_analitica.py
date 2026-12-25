# SPDX-License-Identifier: MIT
"""Geometría analítica con coordenadas racionales: rectas y planos por puntos, distancias, posiciones relativas y triángulos.

Todo es exacto: las coordenadas son fracciones y lo que lleva una raíz se guarda como «a + b·√r» (:class:`Raiz`). Cada resultado se comprueba
sustituyendo los puntos en las ecuaciones, que es otra cuenta distinta de la que las ha dado. Las cónicas están en ``conicas_elementos.py``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, ValidationError

XYZ = ("x", "y", "z")
Punto = tuple[Fraction, ...]


def _mal(texto: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {texto}")


def discrepa(texto: str) -> ValidationError:
    """La comprobación no cuadra: no se da ningún valor por bueno (``con_discrepancia`` lo pone en el sello)."""
    return ValidationError(f"DISCREPANT: {texto}")


# -- números
def _cuadrado(n: int) -> tuple[int, int]:
    """n = s²·r, con r sin cuadrados (probando divisores hasta un millón)."""
    s, r, d = 1, n, 2
    while d * d <= r and d < 1_000_000:
        while r % (d * d) == 0:
            r //= d * d
            s *= d
        d += 1
    k = math.isqrt(r)
    return (s * k, 1) if k * k == r else (s, r)


@dataclass(frozen=True)
class Raiz:
    """a + b·√r, con r un entero sin cuadrados."""

    a: Fraction
    b: Fraction = Fraction(0)
    r: int = 1

    def valor(self) -> float:
        return float(self.a) + float(self.b) * math.sqrt(self.r)

    def texto(self) -> str:
        if not self.b:
            return str(self.a)
        n, d = abs(self.b.numerator), self.b.denominator
        parte = (f"{n}·" if n != 1 and self.r != 1 else "") + (f"√{self.r}" if self.r != 1 else str(n)) + (f"/{d}" if d != 1 else "")
        if not self.a:
            return ("-" if self.b < 0 else "") + parte
        return f"{self.a} {'-' if self.b < 0 else '+'} {parte}"

    def mas(self, q: Fraction) -> Raiz:
        return Raiz(self.a + q, self.b, self.r)

    def por(self, q: Fraction) -> Raiz:
        return Raiz(self.a * q, self.b * q, self.r)


def raiz(q: Fraction) -> Raiz:
    """√q con q ≥ 0."""
    s, r = _cuadrado(q.numerator * q.denominator)
    b = Fraction(s, q.denominator)
    return Raiz(b) if r == 1 else Raiz(Fraction(0), b, r)


def con_decimal(x: Raiz) -> str:
    return x.texto() if not x.b else f"{x.texto()} ≈ {x.valor():.10g}"


def punto(valor: object, que: str = "el punto") -> Punto:
    if isinstance(valor, str):
        valor = [p for p in re.split(r"[,;]", valor.strip(" ()[]")) if p.strip()]
    if not isinstance(valor, (list, tuple)) or len(valor) not in (2, 3):
        raise _mal(f"{que} necesita dos o tres coordenadas, por ejemplo 1, 2")
    try:
        return tuple(Fraction(str(v).strip().replace("−", "-")) for v in valor)
    except (ValueError, ZeroDivisionError):
        raise _mal(f"las coordenadas de {que} tienen que ser números: enteros, decimales o fracciones") from None


def escrito(p) -> str:
    return "(" + ", ".join(v.texto() if isinstance(v, Raiz) else str(v) for v in p) + ")"


# -- ecuaciones
@dataclass(frozen=True)
class Lineal:
    """n·X + c = 0: una recta del plano o un plano del espacio, con enteros sin factor común."""

    n: Punto
    c: Fraction

    def en(self, p: Punto) -> Fraction:
        return sum((a * x for a, x in zip(self.n, p, strict=True)), Fraction(0)) + self.c

    def texto(self) -> str:
        return f"{suma([*zip(self.n, XYZ, strict=False), (self.c, '')])} = 0"


def suma(terminos) -> str:
    out = ""
    for k, v in terminos:
        if not k:
            continue
        modulo = "" if abs(k) == 1 and v else str(abs(k)) + ("·" if v else "")
        out += (" - " if k < 0 else " + ") if out else "-" if k < 0 else ""
        out += modulo + v
    return out or "0"


def lineal(n, c: Fraction) -> Lineal:
    todos = [*n, c]
    m = math.lcm(*(q.denominator for q in todos))
    enteros = [int(q * m) for q in todos]
    g = math.gcd(*enteros) or 1
    primero = next((v for v in enteros[:-1] if v), 1)
    g = -g if primero < 0 else g
    return Lineal(tuple(Fraction(v, g) for v in enteros[:-1]), Fraction(enteros[-1], g))


def polinomio(texto: str) -> dict:
    """Los coeficientes de una ecuación en x, y, z: {(1, 0, 0): 2, …}."""
    lados = str(texto).replace("−", "-").split("=")
    if len(lados) > 2:
        raise _mal(f"«{texto}» tiene más de un igual")
    try:
        p = P.as_poly(mvexpr_parser.parse(f"({lados[0]})-({lados[1]})" if len(lados) == 2 else lados[0]))
    except (AcademicCoreError, ValueError, RecursionError):
        raise _mal(f"no se entiende la ecuación «{texto}»") from None
    out: dict[tuple[int, ...], Fraction] = {}
    for mono, k in p.items():
        grados = dict(mono)
        if set(grados) - set(XYZ):
            raise _mal(f"en «{texto}» solo puede haber x, y, z y números")
        out[tuple(int(grados.get(v, 0)) for v in XYZ)] = Fraction(k)
    return {m: k for m, k in out.items() if k}


def ecuacion(texto: str, dimension: int = 0) -> Lineal:
    """Una recta («2x − y + 1 = 0», «y = 2x + 1») o un plano («x + 2y − z = 3»)."""
    p = polinomio(texto)
    if any(sum(m) > 1 for m in p):
        raise _mal(f"«{texto}» no es una recta ni un plano: x, y, z tienen que ir sin elevar")
    n = [p.get(tuple(int(i == j) for i in range(3)), Fraction(0)) for j in range(3)]
    dimension = dimension or (3 if n[2] else 2)
    if n[2] and dimension == 2:
        raise _mal(f"«{texto}» es un plano, y los puntos son del plano x, y")
    if not any(n):
        raise _mal(f"«{texto}» no tiene x ni y")
    return lineal(n[:dimension], p.get((0, 0, 0), Fraction(0)))


# -- vectores
def menos(a: Punto, b: Punto) -> Punto:
    return tuple(x - y for x, y in zip(a, b, strict=True))


def escalar(a: Punto, b: Punto) -> Fraction:
    return sum((x * y for x, y in zip(a, b, strict=True)), Fraction(0))


def vectorial(a: Punto, b: Punto) -> Punto:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def entera(v: Punto) -> Punto:
    """La misma dirección con enteros pequeños."""
    m = math.lcm(*(q.denominator for q in v))
    g = math.gcd(*(int(q * m) for q in v)) or 1
    return tuple(q * m / g for q in v)


def parametricas(p: Punto, v: Punto) -> str:
    return ", ".join(f"{x} = {suma([(a, ''), (b, 't')])}" for x, a, b in zip(XYZ, p, v, strict=False))


def continua(p: Punto, v: Punto) -> str:
    if not all(v):
        return ""
    return " = ".join(f"({suma([(Fraction(1), x), (-a, '')])})/{b}" if a else f"{x}/{b}" for x, a, b in zip(XYZ, p, v, strict=False))


def explicita(r: Lineal) -> str:
    a, b = r.n
    return f"x = {-r.c / a}" if not b else f"y = {suma([(-a / b, 'x'), (-r.c / b, '')])}"


def _distintos(*ps: Punto) -> None:
    if len({len(p) for p in ps}) != 1:
        raise _mal("los puntos tienen que tener las mismas coordenadas: todos con dos o todos con tres")
    if len(set(ps)) != len(ps):
        raise _mal("hay dos puntos iguales")


def dos_puntos(a: Punto, b: Punto, trace: Trace) -> dict[str, str]:
    _distintos(a, b)
    v, d = menos(b, a), entera(menos(b, a))
    trace.regla("geometria.director", f"Vector de A a B: {escrito(v)}", why="se restan las coordenadas: B − A" + (f". Con la misma dirección y números más cómodos: {escrito(d)}" if d != v else ""))
    out: dict[str, str] = {}
    medio = tuple((x + y) / 2 for x, y in zip(a, b, strict=True))
    largo = raiz(escalar(v, v))
    if len(a) == 2:
        r = lineal((d[1], -d[0]), d[0] * a[1] - d[1] * a[0])
        if d[0]:
            m = d[1] / d[0]
            trace.regla("geometria.pendiente", f"Pendiente: m = {m}", why="lo que sube dividido entre lo que avanza")
            trace.regla("geometria.punto_pendiente", "Recta que pasa por A con esa pendiente", after=f"y - ({a[1]}) = {m}*(x - ({a[0]}))")
        else:
            trace.regla("geometria.vertical", "Los dos puntos tienen la misma x: la recta es vertical y no tiene pendiente")
        if r.en(a) or r.en(b):
            raise discrepa("la recta no pasa por los puntos")
        trace.verificacion("geometria.pasa", "Los dos puntos cumplen la ecuación")
        out |= {"Recta": explicita(r), "Ecuación general": r.texto()}
        if d[0]:
            out["Pendiente"] = str(d[1] / d[0])
        mediatriz = lineal(d, -escalar(d, medio))
        out["Mediatriz"] = mediatriz.texto()
    else:
        out["Paramétricas"] = parametricas(a, d)
        if texto := continua(a, d):
            out["Continua"] = texto
        trace.regla("geometria.parametricas", "Se sale de A y se avanza t veces el vector", after=out["Paramétricas"])
    trace.regla("geometria.distancia", f"Distancia: la longitud del vector, √({' + '.join(f'({x})²' for x in v)}) = {largo.texto()}")
    return out | {"Vector director": escrito(d), "Distancia": con_decimal(largo), "Punto medio": escrito(medio)}


def punto_pendiente(p: Punto, m: object, trace: Trace) -> dict[str, str]:
    if len(p) != 2:
        raise _mal("el punto lleva dos coordenadas")
    try:
        k = Fraction(str(m).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise _mal("la pendiente tiene que ser un número") from None
    trace.regla("geometria.punto_pendiente", "Recta que pasa por el punto con esa pendiente", after=f"y - ({p[1]}) = {k}*(x - ({p[0]}))")
    r = lineal((k, Fraction(-1)), p[1] - k * p[0])
    if r.en(p) or r.en((p[0] + 1, p[1] + k)):
        raise discrepa("la recta no pasa por el punto")
    trace.verificacion("geometria.pasa", "El punto cumple la ecuación, y al avanzar 1 en x la recta sube la pendiente")
    out = {"Recta": explicita(r), "Ecuación general": r.texto(), "Corte con el eje Y": escrito((Fraction(0), p[1] - k * p[0]))}
    return out | ({"Corte con el eje X": escrito((p[0] - p[1] / k, Fraction(0)))} if k else {})


def _esfera(o: Punto, r2: Fraction, trace: Trace) -> dict[str, str]:
    c = escalar(o, o) - r2
    general = suma([(Fraction(1), "x²"), (Fraction(1), "y²"), (Fraction(1), "z²"), *((-2 * a, x) for a, x in zip(o, XYZ, strict=True)), (c, "")]) + " = 0"
    r = raiz(r2)
    trace.regla("geometria.esfera_medidas", "Superficie 4·π·r² y volumen 4/3·π·r³")

    def con_pi(x: Raiz) -> str:
        return ("" if x.texto() == "1" else x.texto() + "·") + f"π ≈ {x.valor() * math.pi:.10g}"
    return {"Esfera": circunferencia(o, r2), "Desarrollada": general, "Radio": con_decimal(r), "Superficie": con_pi(Raiz(4 * r2)), "Volumen": con_pi(r.por(4 * r2 / 3))}


def centro_radio(o: Punto, radio: object, trace: Trace) -> dict[str, str]:
    """Circunferencia por su centro y su radio, o por su centro y un punto suyo; con tres coordenadas, la esfera."""
    if len(o) not in (2, 3) or isinstance(radio, tuple) and len(radio) != len(o):
        raise _mal("el centro lleva dos coordenadas, o tres si es una esfera, y el punto las mismas")
    if isinstance(radio, tuple):
        r2 = escalar(menos(radio, o), menos(radio, o))
        trace.regla("geometria.radio", f"El radio es la distancia del centro a {escrito(radio)}: {raiz(r2).texto()}")
    else:
        m = re.fullmatch(r"\s*(?:sqrt|√)\s*\(?\s*([\d./]+)\s*\)?\s*", str(radio))
        try:
            r2 = Fraction(m[1]) if m else Fraction(str(radio).strip().replace(",", ".")) ** 2
            if not m and str(radio).strip().startswith("-"):
                raise ValueError
        except (ValueError, ZeroDivisionError):
            raise _mal("el radio tiene que ser un número positivo o una raíz, como sqrt(5)") from None
    if r2 <= 0:
        raise _mal("el radio tiene que ser mayor que 0")
    trace.regla("geometria.circunferencia", "Todos los puntos (x, y) que están a esa distancia del centro", after=circunferencia(o, r2))
    if len(o) == 3:
        return _esfera(o, r2, trace)
    a, b = o
    c = a * a + b * b - r2
    general = suma([(Fraction(1), "x²"), (Fraction(1), "y²"), (-2 * a, "x"), (-2 * b, "y"), (c, "")]) + " = 0"
    # los puntos de los extremos cumplen las dos: (a ± r, b), con r² racional basta con sustituir
    if (a * a + r2) + b * b - 2 * a * a - 2 * b * b + c:
        raise discrepa("las dos ecuaciones no dicen lo mismo")
    trace.verificacion("geometria.pasa", "Los dos extremos del diámetro horizontal cumplen la ecuación desarrollada")
    r = raiz(r2)
    pi = lambda k, v: (f"{'' if k == '1' else k + '·'}π") + f" ≈ {v:.10g}"  # noqa: E731
    doble = raiz(4 * r2)
    return {"Circunferencia": circunferencia(o, r2), "Desarrollada": general, "Radio": con_decimal(r), "Longitud": pi(doble.texto(), math.pi * doble.valor()), "Área del círculo": pi(str(r2), math.pi * float(r2))}


def foco_directriz(f: Punto, d: Lineal, trace: Trace) -> str:
    """La ecuación de la parábola: (x − p)² + (y − q)² = (ax + by + c)²/(a² + b²), desarrollada."""
    if len(f) != 2:
        raise _mal("el foco lleva dos coordenadas")
    if not d.en(f):
        raise _mal("el foco está en la directriz: no hay parábola")
    (a, b), c, nn = d.n, d.c, escalar(d.n, d.n)
    p, q = f
    trace.regla("geometria.parabola", f"Los puntos que están a la misma distancia del foco {escrito(f)} que de la directriz {d.texto()}", why="se igualan las dos distancias, elevadas al cuadrado")
    k = [nn - a * a, -2 * a * b, nn - b * b, -2 * nn * p - 2 * a * c, -2 * nn * q - 2 * b * c, nn * (p * p + q * q) - c * c]
    menor = next(x for x in k if x)
    k = [x / menor for x in k]
    return suma([(x, v) for x, v in zip(k, ("x^2", "x*y", "y^2", "x", "y", ""), strict=True) if x]) + " = 0"


def dos_focos(f: Punto, g: Punto, dos_a2: Fraction, trace: Trace) -> str:
    """La ecuación de la elipse o la hipérbola de focos f y g con (2a)² = ``dos_a2``: (d₁² − d₂² − K)² = 4·K·d₂², que sale de d₁ ± d₂ = ±2a."""
    if len(f) != 2 or len(g) != 2:
        raise _mal("los focos llevan dos coordenadas")
    lejos = escalar(menos(f, g), menos(f, g))
    if not lejos:
        raise _mal("los dos focos son el mismo punto: sería una circunferencia, y basta el centro y el radio")
    if dos_a2 <= 0 or dos_a2 == lejos:
        raise _mal("con esos datos no hay ni elipse ni hipérbola")
    suma_ = dos_a2 > lejos
    trace.regla("geometria.dos_focos", f"Los puntos cuya {'suma' if suma_ else 'diferencia'} de distancias a {escrito(f)} y a {escrito(g)} es 2a, con (2a)² = {dos_a2}", why="se pasa una de las raíces al otro lado y se eleva al cuadrado dos veces")
    # d₁² − d₂² − K = l·x + m·y + n
    l, m = -2 * (f[0] - g[0]), -2 * (f[1] - g[1])  # noqa: E741
    n = escalar(f, f) - escalar(g, g) - dos_a2
    K4 = 4 * dos_a2
    k = [l * l - K4, 2 * l * m, m * m - K4, 2 * l * n + 2 * K4 * g[0], 2 * m * n + 2 * K4 * g[1], n * n - K4 * escalar(g, g)]
    primero = next(x for x in k if x)                       # con enteros sin factor común y el primero positivo: 16x² + 25y² − 400 = 0
    por = Fraction(math.lcm(*(x.denominator for x in k)), math.gcd(*(int(x * math.lcm(*(y.denominator for y in k))) for x in k))) * (1 if primero > 0 else -1)
    k = [x * por for x in k]
    return suma([(x, v) for x, v in zip(k, ("x^2", "x*y", "y^2", "x", "y", ""), strict=True) if x]) + " = 0"


def cuatro_puntos(a: Punto, b: Punto, c: Punto, d: Punto, trace: Trace) -> dict[str, str]:
    if {len(p) for p in (a, b, c, d)} != {3}:
        raise _mal("los cuatro puntos llevan tres coordenadas")
    u, v, w = menos(b, a), menos(c, a), menos(d, a)
    n = vectorial(u, v)
    mixto = escalar(n, w)
    trace.regla("geometria.aristas", f"Aristas desde A: {escrito(u)}, {escrito(v)}, {escrito(w)}")
    trace.regla("geometria.mixto", f"Producto mixto: {mixto}", why="el volumen del paralelepípedo que forman las tres aristas")
    if not mixto:
        return {"Volumen": "0", "Los cuatro puntos": "están en un mismo plano"}
    # segundo camino: base BCD y la altura desde A
    m = vectorial(menos(c, b), menos(d, b))
    if abs(escalar(m, menos(a, b))) != abs(mixto):
        raise discrepa("el volumen cambia al tomar otra cara como base")
    trace.verificacion("geometria.otra_base", "Con otra cara de base sale el mismo volumen")
    area = raiz(escalar(n, n) / 4)
    return {"Volumen": str(abs(mixto) / 6), "Volumen del paralelepípedo": str(abs(mixto)), "Área de la base ABC": con_decimal(area), "Altura desde D": con_decimal(raiz(mixto * mixto / escalar(n, n)))}


def tres_puntos(a: Punto, b: Punto, c: Punto, trace: Trace) -> dict[str, str]:
    _distintos(a, b, c)
    u, v = menos(b, a), menos(c, a)
    n = vectorial(u + (Fraction(0),) * (3 - len(u)), v + (Fraction(0),) * (3 - len(v)))
    trace.regla("geometria.dos_vectores", f"Dos lados desde A: AB = {escrito(u)} y AC = {escrito(v)}")
    if not any(n):
        trace.regla("geometria.alineados", "Uno es múltiplo del otro: los tres puntos están en la misma recta")
        return {"": "Los tres puntos están alineados"} | dos_puntos(a, b, trace)
    area = raiz(escalar(n, n) / 4)
    trace.regla("geometria.area", f"Área del triángulo: la mitad del módulo de AB×AC = {escrito(n)}", why="el producto vectorial mide el paralelogramo, y el triángulo es la mitad")
    centro = tuple(sum(q, Fraction(0)) / 3 for q in zip(a, b, c, strict=True))
    lados = {nombre: raiz(escalar(menos(p, q), menos(p, q))) for nombre, p, q in (("AB", a, b), ("BC", b, c), ("CA", c, a))}
    out: dict[str, str] = {}
    if len(a) == 3:
        plano = lineal(n, -escalar(n, a))
        trace.regla("geometria.plano", "El plano tiene por normal ese producto vectorial y pasa por A", after=plano.texto())
        if any(plano.en(p) for p in (a, b, c)):
            raise discrepa("el plano no pasa por los puntos")
        trace.verificacion("geometria.pasa", "Los tres puntos cumplen la ecuación del plano")
        out |= {"Plano": plano.texto(), "Vector normal": escrito(plano.n)}
    else:
        det = 2 * n[2]
        uu, vv = escalar(u, u), escalar(v, v)
        o = (a[0] + (v[1] * uu - u[1] * vv) / det, a[1] + (u[0] * vv - v[0] * uu) / det)
        r2 = escalar(menos(o, a), menos(o, a))
        if any(escalar(menos(o, p), menos(o, p)) != r2 for p in (b, c)):
            raise discrepa("la circunferencia no pasa por los puntos")
        trace.regla("geometria.circunferencia", f"El centro {escrito(o)} está a la misma distancia de los tres: es donde se cortan las mediatrices")
        trace.verificacion("geometria.pasa", f"Los tres puntos están a distancia {raiz(r2).texto()} del centro")
        out |= {"Circunferencia por los tres": circunferencia(o, r2), "Circuncentro": escrito(o), "Radio": con_decimal(raiz(r2))}
    cuadrados = sorted(escalar(menos(p, q), menos(p, q)) for p, q in ((a, b), (b, c), (c, a)))
    clase = "equilátero" if cuadrados[0] == cuadrados[2] else ("isósceles" if len(set(cuadrados)) == 2 else "escaleno") + " y " + ("rectángulo" if cuadrados[0] + cuadrados[1] == cuadrados[2] else "obtusángulo" if cuadrados[0] + cuadrados[1] < cuadrados[2] else "acutángulo")
    if len(a) == 2:                                           # O, G y H están en la recta de Euler: H = A + B + C − 2·O
        h = tuple(p + q + r - 2 * s for p, q, r, s in zip(a, b, c, o, strict=True))
        if escalar(menos(h, a), menos(b, c)) or escalar(menos(h, b), menos(a, c)):
            raise discrepa("el ortocentro no está en las alturas")
        out["Ortocentro"] = escrito(h)
    por_raiz: dict[int, Fraction] = {}                        # √5 y 3·√5 suman 4·√5
    for x in lados.values():
        for r, k in ((1, x.a), (x.r, x.b)):
            por_raiz[r] = por_raiz.get(r, Fraction(0)) + k
    perimetro = " + ".join(str(k) if r == 1 else Raiz(Fraction(0), k, r).texto() for r, k in sorted(por_raiz.items()) if k)
    if set(r for r, k in por_raiz.items() if k) != {1}:
        perimetro += f" ≈ {sum(x.valor() for x in lados.values()):.10g}"
    return out | {"Área del triángulo": con_decimal(area), "Perímetro": perimetro, "Lados": ", ".join(f"{k} = {x.texto()}" for k, x in lados.items()), "Triángulo": clase, "Baricentro": escrito(centro)}


def circunferencia(o: Punto, r2: Fraction) -> str:
    return " + ".join(f"({suma([(Fraction(1), x), (-a, '')])})²" if a else f"{x}²" for x, a in zip(XYZ, o, strict=False)) + f" = {r2}"


def punto_y_objeto(p: Punto, e: Lineal, trace: Trace) -> dict[str, str]:
    """Distancia, proyección y simétrico de un punto respecto de una recta (en el plano) o un plano (en el espacio)."""
    que = "recta" if len(p) == 2 else "plano"
    valor, nn = e.en(p), escalar(e.n, e.n)
    trace.regla("geometria.normal", f"{'La recta' if que == 'recta' else 'El plano'} {e.texto()} tiene por vector perpendicular {escrito(e.n)}", why="son los coeficientes de " + ("x e y" if que == "recta" else "x, y, z"))
    d = raiz(valor * valor / nn)
    trace.regla("geometria.distancia_punto", f"Distancia: lo que vale la ecuación en P, sin signo, entre la longitud de ese vector: |{valor}|/√{nn} = {d.texto()}")
    k = valor / nn
    pie = tuple(x - k * a for x, a in zip(p, e.n, strict=True))
    otro = tuple(x - 2 * k * a for x, a in zip(p, e.n, strict=True))
    if e.en(pie) or (d.valor() - math.sqrt(float(escalar(menos(p, pie), menos(p, pie))))) > 1e-9 * (1 + d.valor()):
        raise discrepa("la proyección no está en su sitio")
    trace.regla("geometria.proyeccion", f"Proyección: desde P se avanza en perpendicular hasta tocar {'la recta' if que == 'recta' else 'el plano'}: {escrito(pie)}")
    trace.verificacion("geometria.proyeccion", "La proyección cumple la ecuación y está a esa distancia de P")
    out = {"Distancia": con_decimal(d), "Proyección": escrito(pie), "Simétrico": escrito(otro)}
    if que == "recta":
        a, b = e.n
        out |= {"Paralela por el punto": lineal(e.n, -escalar(e.n, p)).texto(), "Perpendicular por el punto": lineal((-b, a), b * p[0] - a * p[1]).texto()}
    else:
        out |= {"Plano paralelo por el punto": lineal(e.n, -escalar(e.n, p)).texto(), "Recta perpendicular por el punto": parametricas(p, e.n)}
    return ({"": f"El punto está en {'la recta' if que == 'recta' else 'el plano'}"} if not valor else {}) | out


def _angulo(cos2: Fraction, trace: Trace, que: str) -> str:
    """El ángulo entre 0 y 90° cuyo coseno al cuadrado es ``cos2``."""
    exacto = {Fraction(0): "90°", Fraction(1, 4): "60°", Fraction(1, 2): "45°", Fraction(3, 4): "30°", Fraction(1): "0°"}.get(cos2)
    grados = math.degrees(math.acos(min(1.0, math.sqrt(float(cos2)))))
    trace.regla("geometria.angulo", f"Ángulo: el coseno es el producto escalar de {que}, sin signo, entre sus longitudes: cos α = {raiz(cos2).texto()}")
    return exacto or f"≈ {grados:.8g}°"


def dos_objetos(r: Lineal, s: Lineal, trace: Trace) -> dict[str, str]:
    """Dos rectas del plano o dos planos del espacio."""
    planos = len(r.n) == 3
    nombre = "planos" if planos else "rectas"
    rr, ss, rs = escalar(r.n, r.n), escalar(s.n, s.n), escalar(r.n, s.n)
    trace.regla("geometria.normales", f"Vectores perpendiculares: {escrito(r.n)} y {escrito(s.n)}")
    if rs * rs == rr * ss:
        if r == s:
            trace.regla("geometria.coinciden", "Las dos ecuaciones son la misma, multiplicada por un número")
            return {"Posición": "coincidentes"}
        k = s.n[next(i for i, v in enumerate(r.n) if v)] / next(v for v in r.n if v)
        d = raiz((s.c / k - r.c) ** 2 / rr)
        trace.regla("geometria.paralelos", "Uno es múltiplo del otro y las ecuaciones no: no se cortan")
        return {"Posición": f"{nombre} {'paralelos' if planos else 'paralelas'}", "Distancia": con_decimal(d)}
    out = {"Posición": ("se cortan" if rs else "se cortan en perpendicular") + (" en una recta" if planos else "")}
    if planos:
        v = entera(vectorial(r.n, s.n))
        i = max(range(3), key=lambda j: abs(v[j]))
        j, k = (q for q in range(3) if q != i)
        det = r.n[j] * s.n[k] - r.n[k] * s.n[j]
        p = [Fraction(0)] * 3
        p[j], p[k] = (-r.c * s.n[k] + r.n[k] * s.c) / det, (-r.n[j] * s.c + r.c * s.n[j]) / det
        if r.en(tuple(p)) or s.en(tuple(p)):
            raise discrepa("el punto no está en los dos planos")
        trace.regla("geometria.recta_comun", f"La recta común lleva la dirección perpendicular a las dos: {escrito(v)}; y pasa por {escrito(p)}, que cumple las dos ecuaciones")
        out["Recta común"] = parametricas(tuple(p), v)
    else:
        det = r.n[0] * s.n[1] - r.n[1] * s.n[0]
        p = ((r.n[1] * s.c - r.c * s.n[1]) / det, (r.c * s.n[0] - r.n[0] * s.c) / det)
        if r.en(p) or s.en(p):
            raise discrepa("el punto no está en las dos rectas")
        trace.regla("geometria.corte", f"Punto de corte: se resuelve el sistema, y sale {escrito(p)}")
        trace.verificacion("geometria.corte", "El punto cumple las dos ecuaciones")
        out["Punto de corte"] = escrito(p)
    return out | {"Ángulo": _angulo(rs * rs / (rr * ss), trace, "los dos vectores")}


def recta_y_plano(p: Punto, v: Punto, e: Lineal, trace: Trace) -> dict[str, str]:
    if len(p) != 3 or len(v) != 3 or len(e.n) != 3 or not any(v):
        raise _mal("hacen falta un punto y un vector de tres coordenadas, y un plano")
    nv, valor = escalar(e.n, v), e.en(p)
    trace.regla("geometria.sustituye", f"En el plano se ponen x, y, z de la recta: {parametricas(p, v)}", after=f"{suma([(nv, 't'), (valor, '')])} = 0")
    if not nv:
        if not valor:
            return {"Posición": "la recta está dentro del plano"}
        return {"Posición": "la recta es paralela al plano", "Distancia": con_decimal(raiz(valor * valor / escalar(e.n, e.n)))}
    t = -valor / nv
    corte = tuple(a + t * b for a, b in zip(p, v, strict=True))
    if e.en(corte):
        raise discrepa("el corte no está en el plano")
    trace.verificacion("geometria.corte", f"t = {t}, y el punto {escrito(corte)} cumple la ecuación del plano")
    seno2 = nv * nv / (escalar(e.n, e.n) * escalar(v, v))
    trace.regla("geometria.angulo", "El ángulo con el plano es lo que le falta hasta 90° al que forma con la perpendicular")
    return {"Posición": "la recta corta al plano", "Punto de corte": escrito(corte), "Ángulo": _angulo(1 - seno2, trace, "la recta con su sombra en el plano")}


def dos_rectas(p: Punto, u: Punto, q: Punto, v: Punto, trace: Trace) -> dict[str, str]:
    """Dos rectas del espacio, cada una con su punto y su vector."""
    if any(len(w) != 3 for w in (p, u, q, v)) or not any(u) or not any(v):
        raise _mal("cada recta del espacio necesita un punto y un vector de tres coordenadas")
    pq, n = menos(q, p), vectorial(u, v)
    mixto = escalar(pq, n)
    trace.regla("geometria.vectores", f"PQ = {escrito(pq)} y u×v = {escrito(n)}")
    if not any(n):
        if not any(vectorial(pq, u)):
            return {"Posición": "son la misma recta"}
        w = vectorial(pq, u)
        trace.regla("geometria.paralelas", "Los vectores directores van en la misma dirección y PQ no")
        return {"Posición": "paralelas", "Distancia": con_decimal(raiz(escalar(w, w) / escalar(u, u)))}
    uu, vv, uv = escalar(u, u), escalar(v, v), escalar(u, v)
    trace.regla("geometria.mixto", f"PQ·(u×v) = {mixto}", why="es el volumen que forman los tres vectores: cero si están en un mismo plano")
    det = uu * vv - uv * uv                                 # los dos puntos más cercanos: PQ + s·v − t·u, perpendicular a u y a v
    t = (escalar(pq, u) * vv - escalar(pq, v) * uv) / det
    s = (escalar(pq, u) * uv - escalar(pq, v) * uu) / det
    cerca_p, cerca_q = tuple(a + t * b for a, b in zip(p, u, strict=True)), tuple(a + s * b for a, b in zip(q, v, strict=True))
    hueco = menos(cerca_q, cerca_p)
    if escalar(hueco, u) or escalar(hueco, v) or escalar(hueco, hueco) != mixto * mixto / escalar(n, n):
        raise discrepa("los puntos más cercanos no cuadran")
    angulo = _angulo(uv * uv / (uu * vv), trace, "los dos vectores directores")
    coseno = {} if not angulo.startswith("≈") else {"Coseno del ángulo": con_decimal(raiz(uv * uv / (uu * vv)))}
    if not mixto:
        trace.verificacion("geometria.corte", f"{escrito(cerca_p)} está en las dos")
        return {"Posición": "se cortan", "Punto de corte": escrito(cerca_p), "Ángulo": angulo} | coseno
    trace.verificacion("geometria.cruce", f"Los dos puntos más cercanos, {escrito(cerca_p)} y {escrito(cerca_q)}, están a esa distancia y el segmento es perpendicular a las dos")
    return {"Posición": "se cruzan sin cortarse", "Distancia": con_decimal(raiz(mixto * mixto / escalar(n, n))), "Puntos más cercanos": f"{escrito(cerca_p)} y {escrito(cerca_q)}", "Perpendicular común": parametricas(cerca_p, entera(n)), "Ángulo": angulo} | coseno


__all__ = ["Lineal", "Raiz", "circunferencia", "con_decimal", "dos_objetos", "discrepa", "dos_puntos", "dos_rectas", "ecuacion", "escrito", "explicita", "lineal", "polinomio", "punto", "punto_y_objeto", "raiz", "recta_y_plano", "suma", "tres_puntos"]
