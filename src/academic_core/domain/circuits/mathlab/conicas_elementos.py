# SPDX-License-Identifier: MIT
"""Los elementos de una cónica dada por su ecuación: centro, semiejes, focos, vértices, excentricidad, directriz y asíntotas.

La ecuación es A·x² + B·xy + C·y² + D·x + E·y + F = 0 con números racionales. Con los ejes en direcciones racionales todo sale exacto
(«a + b·√r»); con los ejes girados un ángulo cualquiera, los focos y los semiejes salen con decimales y se dice. La comprobación no usa esas
fórmulas: se buscan puntos de la curva en la ecuación de partida y se mide su distancia a los focos o a la directriz.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab.trace import Trace

_0 = Fraction(0)


@dataclass
class Conica:
    tipo: str
    datos: dict[str, str]
    exacta: bool = True
    #: focos como decimales, y la suma o diferencia de distancias; o el foco y la directriz
    focos: list[tuple[float, float]] = field(default_factory=list)
    eje: float = 0.0
    directriz: tuple[float, float, float] | None = None
    comprobada: int = 0


def coeficientes(texto: str) -> tuple[Fraction, ...]:
    p = G.polinomio(texto)
    if any(m[2] for m in p) or any(sum(m) > 2 for m in p):
        raise G._mal(f"«{texto}» no es una cónica: hace falta una ecuación de segundo grado en x e y")
    k = tuple(p.get(m, _0) for m in ((2, 0, 0), (1, 1, 0), (0, 2, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0)))
    if not any(k[:3]):
        raise G._mal(f"«{texto}» no tiene términos de segundo grado: es una recta")
    return k


def analiza(texto: str, trace: Trace) -> Conica:
    a, b, c, d, e, f = coeficientes(texto)
    disc = b * b - 4 * a * c
    trace.regla("conica.discriminante", f"Los términos de segundo grado deciden: B² − 4AC = {disc}", why="negativo, elipse; cero, parábola; positivo, hipérbola")
    con = _parabolica(a, b, c, d, e, f, trace) if not disc else _con_centro(a, b, c, d, e, f, disc, trace)
    if con.focos:
        _mide(con, (a, b, c, d, e, f), trace)
    else:
        _sustituye(con, (a, b, c, d, e, f), trace)
    return con


# -- con centro
def _con_centro(a, b, c, d, e, f, disc, trace: Trace) -> Conica:
    o = ((2 * c * d - b * e) / disc, (2 * a * e - b * d) / disc)
    k = f + (d * o[0] + e * o[1]) / 2                       # la ecuación en el centro
    trace.regla("conica.centro", f"Centro: donde se anulan las dos derivadas, {G.suma([(2 * a, 'x'), (b, 'y'), (d, '')])} = 0 y {G.suma([(b, 'x'), (2 * c, 'y'), (e, '')])} = 0: sale {G.escrito(o)}")
    trace.regla("conica.traslada", f"Con el origen en el centro desaparecen los términos sueltos y queda {k} de término independiente")
    raiz_delta = G.raiz((a - c) ** 2 + b * b)               # λ = (A + C ± √Δ)/2
    exacta = not raiz_delta.b
    if not k:
        return _rectas_o_punto(a, b, c, disc, o, trace)
    if disc < 0 and (a > 0) == (k > 0):
        return Conica("ningún punto", {"Tipo": "no tiene ningún punto real"})
    if a == c and not b:
        r2 = -k / a
        trace.regla("conica.radio", f"Los dos coeficientes son iguales y no hay xy: es una circunferencia, con radio² = {r2}", after=G.circunferencia(o, r2))
        con = Conica("circunferencia", {"Tipo": "circunferencia", "Ecuación": G.circunferencia(o, r2), "Centro": G.escrito(o), "Radio": G.con_decimal(G.raiz(r2)), "Área": _por_pi(r2)})
        con.focos, con.eje = [(float(o[0]), float(o[1]))] * 2, 2 * math.sqrt(float(r2))
        return con
    return (_exacta if exacta else _girada)(a, b, c, k, o, raiz_delta, disc, trace)


def _por_pi(q: Fraction | G.Raiz) -> str:
    q = q if isinstance(q, G.Raiz) else G.Raiz(q)
    texto = "π" if q == G.Raiz(Fraction(1)) else f"{q.texto()}·π"
    return f"{texto} ≈ {q.valor() * math.pi:.10g}"


def _propio(a, b, c, valor: Fraction) -> G.Punto:
    """La dirección del eje: (M − valor·I)·v = 0, con M = [[A, B/2], [B/2, C]]."""
    if not b:
        return (Fraction(1), _0) if a == valor else (_0, Fraction(1))
    v = G.entera((b / 2, valor - a))
    return v if v[0] > 0 else (-v[0], -v[1])


def _exacta(a, b, c, k, o, raiz_delta, disc, trace: Trace) -> Conica:
    s = raiz_delta.a
    valores = [(a + c + s) / 2, (a + c - s) / 2]
    cuadrados = [(-k / v, _propio(a, b, c, v)) for v in valores]                      # X²/m + Y²/n = 1
    elipse = disc < 0
    cuadrados.sort(key=lambda p: -p[0])                     # en la elipse el mayor primero; en la hipérbola, el positivo
    (a2, u), (b2, w) = cuadrados
    if b:
        trace.regla("conica.ejes", f"Hay término xy: los ejes están girados. Sus direcciones son los vectores propios: {G.escrito(u)} y {G.escrito(w)}")
    reducida = _reducida(o, a2, b2, u, bool(b))
    trace.regla("conica.reducida", "Se divide para que a la derecha quede 1", after=reducida)
    c2 = a2 - b2                                            # en la hipérbola b2 es negativo: c² = a² + b²
    trace.regla("conica.focal", f"Semidistancia focal: c² = {'a² − b²' if elipse else 'a² + b²'} = {c2}")
    uu = G.escalar(u, u)
    paso, medio = G.raiz(c2 / uu), G.raiz(a2 / uu)          # cuántas veces el vector hay que avanzar
    datos = {"Tipo": "elipse" if elipse else "hipérbola", "Ecuación reducida": reducida, "Centro": G.escrito(o), "Semiejes": f"a = {G.raiz(a2).texto()}, b = {G.raiz(abs(b2)).texto()}",
             "Focos": _dos(o, u, paso), "Vértices": _dos(o, u, medio) + ("" if not elipse else ", " + _dos(o, w, G.raiz(b2 / G.escalar(w, w)))), "Excentricidad": G.con_decimal(G.raiz(c2 / a2))}
    if elipse:
        datos["Área"] = _por_pi(G.raiz(a2 * b2))
    else:
        datos["Asíntotas"] = _cruzadas(a, b, c, disc, o)
    if b:
        datos["Eje mayor" if elipse else "Eje principal"] = f"dirección {G.escrito(u)}"
    con = Conica(datos["Tipo"], datos)
    con.focos, con.eje = [tuple(float(p) + s_ * paso.valor() * float(q) for p, q in zip(o, u, strict=True)) for s_ in (1, -1)], 2 * math.sqrt(float(a2))
    return con


def _girada(a, b, c, k, o, raiz_delta, disc, trace: Trace) -> Conica:
    s = raiz_delta.valor()
    fa, fb, fc, fk = (float(v) for v in (a, b, c, k))
    pares = []
    for v in ((fa + fc + s) / 2, (fa + fc - s) / 2):
        x, y = fb / 2, v - fa
        largo = math.hypot(x, y)
        pares.append((-fk / v, (x / largo, y / largo)))
    pares.sort(key=lambda p: -p[0])
    (a2, u), (b2, _w) = pares
    elipse = disc < 0
    trace.regla("conica.ejes", f"Hay término xy y los ejes están girados: forman {math.degrees(math.atan2(u[1], u[0])) % 180:.6g}° con el eje x", why=f"los valores propios son (A + C ± √Δ)/2 con √Δ = {raiz_delta.texto()}, que no es racional: desde aquí van con decimales")
    foco = math.sqrt(a2 - b2)
    trace.regla("conica.focal", f"Semidistancia focal: √({'a² − b²' if elipse else 'a² + b²'}) ≈ {foco:.8g}")

    def dos(t: float) -> str:
        return ", ".join("(" + ", ".join(f"{float(p) + g * t * q:.8g}" for p, q in zip(o, u, strict=True)) + ")" for g in (1, -1))
    datos = {"Tipo": "elipse" if elipse else "hipérbola", "Centro": G.escrito(o), "Semiejes": f"a ≈ {math.sqrt(a2):.8g}, b ≈ {math.sqrt(abs(b2)):.8g}", "Focos": f"≈ {dos(foco)}", "Vértices": f"≈ {dos(math.sqrt(a2))}", "Excentricidad": f"≈ {foco / math.sqrt(a2):.8g}",
             "Giro de los ejes": f"≈ {math.degrees(math.atan2(u[1], u[0])) % 180:.8g}°"}
    if elipse:
        datos["Área"] = _por_pi(G.raiz(-4 * k * k / disc))
    else:
        datos["Asíntotas"] = _cruzadas(a, b, c, disc, o)
    con = Conica(datos["Tipo"], datos, exacta=False)
    con.focos, con.eje = [(float(o[0]) + g * foco * u[0], float(o[1]) + g * foco * u[1]) for g in (1, -1)], 2 * math.sqrt(a2)
    return con


def _reducida(o, a2: Fraction, b2: Fraction, u, girada: bool) -> str:
    x, y = ("X²", "Y²") if girada else (f"(x - {o[0]})²" if o[0] > 0 else f"(x + {-o[0]})²" if o[0] else "x²", f"(y - {o[1]})²" if o[1] > 0 else f"(y + {-o[1]})²" if o[1] else "y²")

    def entre(que: str, q: Fraction) -> str:
        q = abs(q)
        return que if q == 1 else f"{que}/{q}" if q.denominator == 1 else f"{que}/({q})"
    if girada or u[0]:
        return f"{entre(x, a2)} {'+' if b2 > 0 else '-'} {entre(y, b2)} = 1"
    return f"{entre(x, b2)} + {entre(y, a2)} = 1" if b2 > 0 else f"{entre(y, a2)} - {entre(x, b2)} = 1"


def _dos(o, u, paso: G.Raiz) -> str:
    return ", ".join(G.escrito(tuple(paso.por(g * q).mas(p) for p, q in zip(o, u, strict=True))) for g in (1, -1))


def _cruzadas(a, b, c, disc, o) -> str:
    """Las dos rectas por el centro donde A·x² + B·xy + C·y² = 0."""
    rz = G.raiz(disc)
    if not c:                                               # x·(A·x + B·y) = 0
        pendientes: list[G.Raiz | None] = [None, G.Raiz(-a / b)]
    else:
        pendientes = [rz.por(g / (2 * c)).mas(-b / (2 * c)) for g in (Fraction(1), Fraction(-1))]
    return ", ".join(_por_centro(m, o) for m in pendientes)


def _por_centro(m: G.Raiz | None, o) -> str:
    if m is None:
        return f"x = {o[0]}"
    if not m.b:
        return G.explicita(G.lineal((m.a, Fraction(-1)), o[1] - m.a * o[0]))
    if o[0] or m.a:
        x = "x" if not o[0] else f"(x - {o[0]})" if o[0] > 0 else f"(x + {-o[0]})"
        fuera = f" + {o[1]}" if o[1] > 0 else f" - {-o[1]}" if o[1] else ""
        return f"y = {'(' + m.texto() + ')' if m.a else m.texto()}·{x}{fuera}"
    fuera = f" + {o[1]}" if o[1] > 0 else f" - {-o[1]}" if o[1] else ""
    return f"y = {m.texto()}·x{fuera}"


def _rectas_o_punto(a, b, c, disc, o, trace: Trace) -> Conica:
    if disc < 0:
        trace.regla("conica.punto", "Es una suma de cuadrados igualada a cero: solo la cumple el centro")
        return Conica("un punto", {"Tipo": f"un solo punto: {G.escrito(o)}"})
    trace.regla("conica.dos_rectas", "Es una diferencia de cuadrados igualada a cero: se parte en dos rectas que pasan por el centro")
    return Conica("dos rectas", {"Tipo": "dos rectas que se cortan", "Rectas": _cruzadas(a, b, c, disc, o), "Punto de corte": G.escrito(o)})


# -- sin centro
def _parabolica(a, b, c, d, e, f, trace: Trace) -> Conica:
    n = G.entera((a, b / 2) if a else (b / 2, c))           # A·x² + B·xy + C·y² = λ·(n·X)²/|n|²
    if n[0] < 0 or not n[0] and n[1] < 0:
        n = (-n[0], -n[1])
    m = (-n[1], n[0])
    nn, lam = G.escalar(n, n), a + c
    p, q = (d * n[0] + e * n[1]) / 2, (d * m[0] + e * m[1]) / 2     # λs² + 2ps + 2qt + F·N = 0 con s = n·X, t = m·X
    s = G.suma([(n[0], "x"), (n[1], "y")])
    trace.regla("conica.cuadrado", f"Los términos de segundo grado son un cuadrado: {G.suma([(lam / nn, '')])}·({s})²")
    if not q:
        return _paralelas(n, nn, lam, p, f, trace)
    s0 = -p / lam
    t0, delta = (p * p / lam - f * nn) / (2 * q), -q / (2 * lam)

    def xy(s_: Fraction, t_: Fraction) -> G.Punto:
        return ((n[0] * s_ + m[0] * t_) / nn, (n[1] * s_ + m[1] * t_) / nn)
    vertice, foco = xy(s0, t0), xy(s0, t0 + delta)
    directriz, eje = G.lineal(m, -(t0 - delta)), G.lineal(n, -s0)
    if any((a * x * x + b * x * y + c * y * y + d * x + e * y + f) for x, y in (vertice,)):
        raise G.discrepa("el vértice no está en la parábola")
    trace.regla("conica.completa", "Se completa el cuadrado: así se ve el vértice", why=f"el eje de simetría es {eje.texto()}")
    trace.regla("conica.foco", f"El foco y la directriz están a la misma distancia del vértice, |p|/2 = {G.raiz(delta * delta / nn).texto()}, uno a cada lado")
    datos = {"Tipo": "parábola"}
    if not b:                                               # (x − h)² = 4k·(y − v)
        i, j = (0, 1) if a else (1, 0)
        cuatro = 4 * delta if a else -4 * delta
        sale, otro = (G.suma([(Fraction(1), v), (-w, "")]) for v, w in ((G.XYZ[i], vertice[i]), (G.XYZ[j], vertice[j])))
        izquierda = f"({sale})²" if vertice[i] else f"{sale}²"
        derecha = (f"({otro})" if vertice[j] else otro)
        datos["Ecuación reducida"] = f"{izquierda} = {'' if cuatro == 1 else '-' if cuatro == -1 else str(cuatro) + '·' if cuatro.denominator == 1 else f'({cuatro})·'}{derecha}"
    datos |= {"Vértice": G.escrito(vertice), "Foco": G.escrito(foco), "Directriz": directriz.texto() if b else G.explicita(directriz), "Eje": eje.texto() if b else G.explicita(eje), "Distancia del foco a la directriz": G.con_decimal(G.raiz(4 * delta * delta / nn)), "Excentricidad": "1"}
    con = Conica("parábola", datos)
    con.focos = [(float(foco[0]), float(foco[1]))]
    con.directriz = (float(directriz.n[0]), float(directriz.n[1]), float(directriz.c))
    return con


def _paralelas(n, nn, lam, p, f, trace: Trace) -> Conica:
    resto = p * p - lam * f * nn                            # λs² + 2ps + F·N = 0
    trace.regla("conica.paralelas", f"No queda más que esa combinación: es una ecuación de segundo grado en {G.suma([(n[0], 'x'), (n[1], 'y')])}")
    if resto < 0:
        return Conica("ningún punto", {"Tipo": "no tiene ningún punto real"})
    if not resto:
        return Conica("una recta doble", {"Tipo": "una recta, contada dos veces", "Recta": G.lineal(n, p / lam).texto()})
    rz = G.raiz(resto)
    izquierda = G.suma([(n[0], "x"), (n[1], "y")])
    rectas = [G.lineal(n, (p - g * rz.a) / lam).texto() if not rz.b else f"{izquierda} = {rz.por(g / lam).mas(-p / lam).texto()}" for g in (Fraction(1), Fraction(-1))]
    return Conica("dos rectas paralelas", {"Tipo": "dos rectas paralelas", "Rectas": ", ".join(rectas), "Distancia": G.con_decimal(G.raiz(4 * resto / (lam * lam * nn)))})


# -- la comprobación
def _sustituye(con: Conica, k: tuple, trace: Trace) -> None:
    """Las que se quedan en rectas, en un punto o en nada: se prueban puntos en la ecuación de partida."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser

    a, b, c, d, e, f = (float(v) for v in k)

    def vale(x: float, y: float) -> float:
        return (a * x * x + b * x * y + c * y * y + d * x + e * y + f) / (sum(map(abs, (a, b, c, d, e, f))) * (1 + x * x + y * y))
    malla = [vale(o * 0.5 ** i * math.cos(t), o * 0.5 ** i * math.sin(t)) for o in (64.0,) for i in range(12) for t in (0.1 + 2 * math.pi * j / 24 for j in range(24))]
    rectas = [r for clave in ("Recta", "Rectas") for r in con.datos.get(clave, "").split(", ") if r]
    if not rectas or "Recta" in con.datos:                  # un punto, nada o una recta doble: no puede haber dos signos
        if min(malla) < -1e-12 and max(malla) > 1e-12:
            raise G.discrepa("la ecuación cambia de signo, así que hay una curva")
        con.comprobada = len(malla)
    for r in rectas:
        izquierda, derecha = (mvexpr_parser.parse(t) for t in r.split("="))

        def resta(x: float, y: float) -> float:
            return mvexpr_evaluacion_especiales.valor_real(izquierda, {"x": x, "y": y}) - mvexpr_evaluacion_especiales.valor_real(derecha, {"x": x, "y": y})
        r0 = resta(0.0, 0.0)
        u, w = resta(1.0, 0.0) - r0, resta(0.0, 1.0) - r0
        for t in (-7.3, -1.1, 0.0, 2.7, 9.4):
            x, y = (-r0 * u) / (u * u + w * w) - w * t, (-r0 * w) / (u * u + w * w) + u * t
            if abs(vale(x, y)) > 1e-9:
                raise G.discrepa(f"el punto ({x}, {y}) de {r} no cumple la ecuación")
            con.comprobada += 1
    trace.verificacion("conica.sustituye", f"{con.comprobada} puntos probados en la ecuación de partida")


def _mide(con: Conica, k: tuple, trace: Trace) -> None:
    """Puntos de la curva, sacados de la ecuación de partida, y su distancia a los focos."""
    a, b, c, d, e, f = (float(v) for v in k)
    x0, y0 = (sum(p[i] for p in con.focos) / len(con.focos) for i in (0, 1))
    tamano = con.eje or 1 + 2 * abs(con.directriz[0] * x0 + con.directriz[1] * y0 + con.directriz[2]) / math.hypot(*con.directriz[:2])
    vistos = 0
    for i in range(48):                                     # se corta con rectas que pasan cerca del centro o del foco
        angulo = math.pi * (i + 0.37) / 48
        u, w = math.cos(angulo), math.sin(angulo)
        px, py = x0 + 0.13 * tamano, y0 - 0.07 * tamano
        q2, q1, q0 = a * u * u + b * u * w + c * w * w, 2 * a * px * u + b * (px * w + py * u) + 2 * c * py * w + d * u + e * w, a * px * px + b * px * py + c * py * py + d * px + e * py + f
        resto = q1 * q1 - 4 * q2 * q0
        if abs(q2) < 1e-6 * (abs(a) + abs(b) + abs(c)) or resto < 1e-9 * (q1 * q1 + abs(q2 * q0)):
            continue
        for g in (1, -1):
            t = (-q1 + g * math.sqrt(resto)) / (2 * q2)
            x, y = px + t * u, py + t * w
            lejos = [math.dist((x, y), p) for p in con.focos]
            if con.directriz:
                da, db, dc = con.directriz
                error, escala = abs(lejos[0] - abs(da * x + db * y + dc) / math.hypot(da, db)), lejos[0]
            else:
                medida = abs(lejos[0] - lejos[1]) if con.tipo == "hipérbola" else sum(lejos)
                error, escala = abs(medida - con.eje), sum(lejos)
            if error > 1e-7 * (1 + escala + abs(x0) + abs(y0)):
                raise G.discrepa(f"el punto ({x}, {y}) no cumple la definición")
            vistos += 1
    con.comprobada = vistos
    que = {"parábola": "están tan lejos del foco como de la directriz", "hipérbola": "tienen la misma diferencia de distancias a los focos", "circunferencia": "están a la misma distancia del centro"}.get(con.tipo, "suman la misma distancia a los dos focos")
    trace.verificacion("conica.definicion", f"{vistos} puntos sacados de la ecuación de partida {que}")


def trazo(con: Conica, n: int = 160) -> list[tuple[list[float], list[float]]]:
    """La curva para dibujarla, a partir de los focos: una rama por lista."""
    if not con.focos:
        return []
    if con.directriz:
        a, b, c = con.directriz
        largo = math.hypot(a, b)
        fx, fy = con.focos[0]
        lejos = (a * fx + b * fy + c) / largo               # con signo: hacia dónde queda el foco
        u, p = (a / largo * math.copysign(1, lejos), b / largo * math.copysign(1, lejos)), abs(lejos)
        vx, vy = fx - u[0] * p / 2, fy - u[1] * p / 2
        ts = [p * 3 * (2 * i / n - 1) for i in range(n + 1)]
        return [([vx + u[0] * t * t / (2 * p) - u[1] * t for t in ts], [vy + u[1] * t * t / (2 * p) + u[0] * t for t in ts])]
    (x1, y1), (x2, y2) = con.focos
    ox, oy, c, a = (x1 + x2) / 2, (y1 + y2) / 2, math.dist(*con.focos) / 2, con.eje / 2
    u = ((x1 - x2) / (2 * c), (y1 - y2) / (2 * c)) if c else (1.0, 0.0)
    b = math.sqrt(abs(a * a - c * c))

    def rama(ps: list[tuple[float, float]]) -> tuple[list[float], list[float]]:
        return [ox + u[0] * s - u[1] * t for s, t in ps], [oy + u[1] * s + u[0] * t for s, t in ps]
    if con.tipo != "hipérbola":
        return [rama([(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n + 1)])]
    ts = [2.0 * (2 * i / n - 1) for i in range(n + 1)]
    return [rama([(g * a * math.cosh(t), b * math.sinh(t)) for t in ts]) for g in (1, -1)]


__all__ = ["Conica", "analiza", "coeficientes", "trazo"]
