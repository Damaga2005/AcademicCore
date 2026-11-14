# SPDX-License-Identifier: MIT
"""Plantilla ``bode-sintesis``: dibujo asintótico y H(s) a partir de polos y ceros (§15.3).

Hacia atrás: se eligen los quiebros (separados al menos una década), cuáles
son polos y cuáles ceros, y la ganancia en continua K0. La pregunta es la
asintótica (quiebros y pendientes) y la H(s) mónica (polos, ceros, K).
Segundo camino, con ``cmath`` y sin tocar la clave: (1) |H(jω)| de la forma
factorizada K0·Π(1+jω/ωz)/Π(1+jω/ωp) y de la mónica de la clave coinciden en
20 frecuencias; (2) la pendiente numérica de |H| en dB/década, medida en el
punto medio geométrico de cada tramo, está a menos de 5 dB/década de la clave.
Las frecuencias van en rad/s (los polos son −ω exactos).
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import Plantilla, registra

N_QUIEBROS = {1: (1, 2), 2: (2, 2), 3: (2, 3), 4: (3, 4), 5: (4, 4)}
K0S = {1: [1], 2: [1, 2], 3: [2, 5, 10], 4: [Fraction(1, 2), 5, 10], 5: [Fraction(1, 5), 20, 100]}


def _quiebros(rng, n: int) -> list:
    out = []
    exp = rng.randint(1, 2)
    for _ in range(n):
        m = rng.choice([1, 2, 5])
        out.append(m * 10 ** exp)
        exp += rng.randint(2, 3)           # ≥ 1 década de margen aunque cambie la mantisa
    return out


def _genera(rng, nivel, trampas):
    lo, hi = N_QUIEBROS[nivel]
    n = rng.randint(lo, hi)
    qs = _quiebros(rng, n)
    tipos = []
    for i in range(n):
        # nivel 1–2: solo polos; después se mezclan ceros, pero nunca dos seguidos iguales a un
        # par que deje la pendiente en +20 antes de haber un polo (se admite: es válido)
        tipos.append(-1 if nivel <= 2 else rng.choice((-1, -1, 1)))
    pend = [0]
    for t in tipos:
        pend.append(pend[-1] + 20 * t)
    k0 = Fraction(rng.choice(K0S[nivel]))
    wp = [q for q, t in zip(qs, tipos) if t == -1]
    wz = [q for q, t in zip(qs, tipos) if t == 1]
    k = k0
    for w in wp:
        k *= w
    for w in wz:
        k /= w
    from decimal import Decimal
    kd = Decimal(k.numerator) / Decimal(k.denominator)
    assert Fraction(kd) == k, "K no es decimal exacto"   # ceros 1/2/5·10^n: siempre lo es
    return {"enunciado": "Una función de transferencia tiene ganancia en continua "
                         f"K0 = {k0} y los quiebros indicados. Dibuja su Bode asintótico "
                         "(quiebros y pendientes por tramo) y escribe H(s) en forma mónica "
                         "K·Π(s−z)/Π(s−p).",
            "datos": {},
            "objetivos": [
                {"id": "asint", "tipo": "grafica-asintotica", "puntos": 5, "unidad": "rad/s",
                 "quiebros": [str(q) for q in qs], "pendientes": pend,
                 "pista": "Cada polo resta 20 dB/década y cada cero la suma."},
                {"id": "hs", "tipo": "funcion-transferencia", "puntos": 5,
                 "polos": [str(-w) for w in wp], "ceros": [str(-w) for w in wz],
                 "ganancia": format(kd, "f"), "tol": "2%", "tol_k": "1%",
                 "pista": "H(s) = K0·Π(1+s/ωz)/Π(1+s/ωp) = K·Π(s+ωz)/Π(s+ωp) con K = K0·Πωp/Πωz."}],
            "solucion": {"k0": str(k0), "tipos": tipos},
            "dificultad": nivel, "bloque": "CI-FE-BODE"}


def _h_factorizada(w, k0, wp, wz):
    s = 1j * w
    h = complex(k0)
    for z in wz:
        h *= 1 + s / z
    for p in wp:
        h /= 1 + s / p
    return h


def _verifica(ej, crudo):
    meta = crudo["solucion"]
    asint = ej.objetivo("asint")
    hs = ej.objetivo("hs")
    k0 = float(Fraction(meta["k0"]))
    wp = [-float(r[0]) for r in hs.polos]
    wz = [-float(r[0]) for r in hs.ceros]
    # (1) la forma mónica de la clave y la factorizada dan el mismo módulo
    if True:
        kmon = float(hs.ganancia)
        for i in range(20):
            w = 10 ** (-1 + i * 0.4)
            s = 1j * w
            hm = kmon
            for z in wz:
                hm *= s + z
            for p in wp:
                hm /= s + p
            hf = _h_factorizada(w, k0, wp, wz)
            assert abs(abs(hm) - abs(hf)) <= 1e-9 * abs(hf), f"módulo en ω={w}"
        # (2) pendientes numéricas en el punto medio de cada tramo
        qs = [float(q) for q in asint.quiebros]
        bordes = [qs[0] / 10] + qs + [qs[-1] * 10]
        for tramo, pen in enumerate(asint.pendientes):
            w = math.sqrt(bordes[tramo] * bordes[tramo + 1])
            a, b = w / 1.05, w * 1.05
            db = lambda x: 20 * math.log10(abs(_h_factorizada(x, k0, wp, wz)))   # noqa: E731
            pend = (db(b) - db(a)) / math.log10(b / a)
            assert abs(pend - pen) <= 5, f"tramo {tramo}: pendiente numérica {pend:.1f}, clave {pen}"


registra(Plantilla("bode-sintesis", 1, (), _genera, _verifica,
                   "n.º de quiebros (1–2 a 4), mezcla de ceros desde el nivel 3 y rango de K0"))
