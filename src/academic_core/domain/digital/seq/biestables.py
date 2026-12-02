# SPDX-License-Identifier: MIT
"""Biestables (§8.1): tablas características y de excitación, y latches de nivel.

Convenio: ``q`` es el estado actual, ``q⁺`` el siguiente tras el flanco activo.

- **D**: q⁺ = D.
- **T**: q⁺ = T ⊕ q.
- **JK**: q⁺ = J·q' + K'·q.
- **SR**: q⁺ = S + R'·q, con S = R = 1 **prohibido** (``caracteristica`` devuelve ``None``).

La tabla de excitación dice qué entradas llevan de q a q⁺; ``None`` = indiferente. Está
escrita a mano (la de los libros); las pruebas la contrastan invirtiendo la característica
por fuerza bruta.

Latches (sensibles a nivel, sin retardos; las carreras y oscilaciones son de DL-5):
SR con NOR (S = R = 1 → Q = Q' = 0, se marca), SR con NAND (entradas activas a 0) y D con
habilitación G.
"""

from __future__ import annotations

from collections.abc import Mapping

from academic_core.errors import ValidationError

TIPOS = ("D", "T", "JK", "SR")
PINES = {"D": ("D",), "T": ("T",), "JK": ("J", "K"), "SR": ("S", "R")}

#: (q, q⁺) → entradas; None = indiferente.
_EXCITACION = {
    "D": {(0, 0): {"D": 0}, (0, 1): {"D": 1}, (1, 0): {"D": 0}, (1, 1): {"D": 1}},
    "T": {(0, 0): {"T": 0}, (0, 1): {"T": 1}, (1, 0): {"T": 1}, (1, 1): {"T": 0}},
    "JK": {(0, 0): {"J": 0, "K": None}, (0, 1): {"J": 1, "K": None},
           (1, 0): {"J": None, "K": 1}, (1, 1): {"J": None, "K": 0}},
    "SR": {(0, 0): {"S": 0, "R": None}, (0, 1): {"S": 1, "R": 0},
           (1, 0): {"S": 0, "R": 1}, (1, 1): {"S": None, "R": 0}},
}


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_FLIPFLOP: {msg}")


def _bit(x, que: str) -> int:
    if isinstance(x, bool) or x not in (0, 1):
        raise _bad(f"{que} tiene que ser 0 o 1 (es {x!r})")
    return int(x)


def tipo_valido(tipo: str) -> str:
    t = str(tipo).upper()
    if t not in TIPOS:
        raise _bad(f"biestable desconocido {tipo!r}: {', '.join(TIPOS)}")
    return t


def caracteristica(tipo: str, q: int, entradas: Mapping[str, int]) -> int | None:
    """q⁺ del biestable; ``None`` si la combinación está prohibida (SR con S = R = 1)."""
    t = tipo_valido(tipo)
    q = _bit(q, "q")
    faltan = [p for p in PINES[t] if p not in entradas]
    if faltan:
        raise _bad(f"faltan entradas del biestable {t}: {', '.join(faltan)}")
    v = {p: _bit(entradas[p], p) for p in PINES[t]}
    if t == "D":
        return v["D"]
    if t == "T":
        return v["T"] ^ q
    if t == "JK":
        return (v["J"] & (1 - q)) | ((1 - v["K"]) & q)
    if v["S"] and v["R"]:
        return None
    return v["S"] | ((1 - v["R"]) & q)


def excitacion(tipo: str, q: int, q_sig: int) -> dict[str, int | None]:
    """Entradas que llevan de ``q`` a ``q_sig`` (``None`` = indiferente)."""
    t = tipo_valido(tipo)
    return dict(_EXCITACION[t][(_bit(q, "q"), _bit(q_sig, "q⁺"))])


def tabla_caracteristica(tipo: str) -> list[tuple[dict[str, int], int, int | None]]:
    """Filas (entradas, q, q⁺) en orden binario de (entradas, q)."""
    t = tipo_valido(tipo)
    pines = PINES[t]
    filas = []
    for i in range(1 << len(pines)):
        ent = {p: (i >> (len(pines) - 1 - k)) & 1 for k, p in enumerate(pines)}
        for q in (0, 1):
            filas.append((ent, q, caracteristica(t, q, ent)))
    return filas


def tabla_excitacion(tipo: str) -> list[tuple[int, int, dict[str, int | None]]]:
    t = tipo_valido(tipo)
    return [(q, qs, excitacion(t, q, qs)) for q in (0, 1) for qs in (0, 1)]


def latch_sr_nor(s: int, r: int, q: int) -> tuple[int, int, bool]:
    """(Q, Q', prohibida) estable del latch SR de dos NOR (entradas activas a 1)."""
    s, r, q = _bit(s, "S"), _bit(r, "R"), _bit(q, "Q")
    if s and r:
        return 0, 0, True
    nq = 1 if s else 0 if r else q
    return nq, 1 - nq, False


def latch_sr_nand(s_n: int, r_n: int, q: int) -> tuple[int, int, bool]:
    """(Q, Q', prohibida) del latch S'R' de dos NAND (entradas activas a 0)."""
    s_n, r_n, q = _bit(s_n, "S'"), _bit(r_n, "R'"), _bit(q, "Q")
    if not s_n and not r_n:
        return 1, 1, True
    nq = 1 if not s_n else 0 if not r_n else q
    return nq, 1 - nq, False


def latch_d(g: int, d: int, q: int) -> int:
    """Latch D transparente: con G = 1 sigue a D; con G = 0 conserva."""
    g, d, q = _bit(g, "G"), _bit(d, "D"), _bit(q, "Q")
    return d if g else q
