# SPDX-License-Identifier: MIT
"""Cuántos hay en cada trozo cuando los grupos se pisan: «de 30, 18 estudian inglés, 15 francés y 8 los dos; ¿cuántos ninguno?».

Dos o tres grupos parten el total en trozos que no se pisan (solo A, A y B…, ninguno). Cada dato es la suma de unos trozos; se resuelve ese sistema y
solo se contesta lo que los datos fijan. Los recuentos tienen que salir enteros y no negativos. Spec: MATH_LAB §5.3 (`docs/labs/MATH_LAB.md`).
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _malo(t: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + t)


def _lista(nombres: list[str]) -> str:
    return " y ".join(filter(None, (", ".join(nombres[:-1]), nombres[-1])))


class _Trozos:
    def __init__(self, grupos: list[str]) -> None:
        self.grupos, self.n = grupos, 1 << len(grupos)
        self.filas: dict[int, list[Fraction]] = {}               # columna del pivote → fila reducida, con el valor al final

    def nombre(self, k: int) -> str:
        dentro = [g for i, g in enumerate(self.grupos) if k >> i & 1]
        return "Ninguno" if not dentro else f"Solo {dentro[0]}" if len(dentro) == 1 else ("Los dos" if len(self.grupos) == 2 else "Los tres") if len(dentro) == len(self.grupos) else f"Solo {_lista(dentro)}"

    def lee(self, texto: str) -> set[int]:
        """Los trozos de «inglés», «inglés y francés», «inglés o francés», «solo inglés», «inglés y no francés», «ninguno», «alguno», «solo uno», «dos o más», «todos», «total»."""
        t = re.sub(r"\s+", " ", str(texto)).strip().lower()
        cuantos = {k: k.bit_count() for k in range(self.n)}
        fijo = {"total": lambda c: True, "ninguno": lambda c: c == 0, "alguno": lambda c: c > 0, "solo uno": lambda c: c == 1, "dos o más": lambda c: c > 1, "solo dos": lambda c: c == 2, "todos": lambda c: c == len(self.grupos)}
        if t in fijo:
            return {k for k, c in cuantos.items() if fijo[t](c)}
        solo, t = t.startswith("solo "), t.removeprefix("solo ")
        if " o " in t:
            if solo:
                raise _malo(f"no se entiende «{texto}»")
            return set().union(*(self.lee(p) for p in t.split(" o ")))
        si, no = 0, 0
        for p in t.split(" y "):
            fuera, p = p.startswith("no "), p.removeprefix("no ").strip()
            if p not in (nombres := [g.lower() for g in self.grupos]):
                raise _malo(f"«{p}» no es ninguno de los grupos: {_lista(self.grupos)}")
            if fuera:
                no |= 1 << nombres.index(p)
            else:
                si |= 1 << nombres.index(p)
        if solo:
            no |= (self.n - 1) & ~si
        return {k for k in range(self.n) if k & si == si and not k & no}

    def _reduce(self, trozos: set[int], v: Fraction) -> list[Fraction]:
        fila = [Fraction(k in trozos) for k in range(self.n)] + [v]
        for c, otra in self.filas.items():
            if f := fila[c]:
                fila = [a - f * b for a, b in zip(fila, otra, strict=True)]
        return fila

    def dato(self, trozos: set[int], v: Fraction, texto: str) -> bool:
        fila = self._reduce(trozos, v)
        c = next((i for i, a in enumerate(fila[:-1]) if a), None)
        if c is None:
            if fila[-1]:
                raise _malo(f"los datos se contradicen: «{texto}» no cuadra con los anteriores")
            return False
        fila = [a / fila[c] for a in fila]
        self.filas = {k: [a - o[c] * b for a, b in zip(o, fila, strict=True)] for k, o in self.filas.items()} | {c: fila}
        return True

    def valor(self, trozos: set[int]) -> Fraction | None:
        fila = self._reduce(trozos, Fraction(0))
        return None if any(fila[:-1]) else -fila[-1]


def _cuenta(texto: str, v: object) -> Fraction:
    try:
        n = Fraction(str(v).strip())
    except (ValueError, ZeroDivisionError):
        raise _malo(f"«{texto}» tiene que ser un número") from None
    if n < 0 or n.denominator != 1:
        raise _malo(f"«{texto}» cuenta cosas: tiene que ser un número entero, y no negativo")
    return n


def calcula(grupos: list[str], datos: list[str], pide: list[str], trace: Trace) -> dict[str, str]:
    grupos = [re.sub(r"\s+", " ", str(g)).strip() for g in grupos]
    if len(grupos) not in (2, 3) or len({g.lower() for g in grupos}) != len(grupos) or any(not g or re.search(r"\b(?:y|o|no|solo|total|ninguno|todos)\b", g.lower()) for g in grupos):
        raise _malo("hacen falta dos o tres grupos con nombres distintos")
    m = _Trozos(grupos)
    trace.metodo("grupos.trozos", f"Se parte el total en {m.n} trozos que no se pisan: {', '.join(m.nombre(k)[0].lower() + m.nombre(k)[1:] for k in range(m.n))}", why="sumando los grupos, los que están en dos se contarían dos veces")
    leidos = []
    for d in datos:
        texto, _, v = str(d).rpartition("=")
        if not texto:
            raise _malo(f"no se entiende el dato «{d}»")
        leidos.append((m.lee(texto), _cuenta(texto.strip(), v), str(d).strip()))
        m.dato(*leidos[-1])
        trace.regla("grupos.dato", f"Dato: {str(d).strip()}")
    valores = {k: m.valor({k}) for k in range(m.n)}
    if any(v is not None and v < 0 for v in valores.values()):
        k = next(k for k, v in valores.items() if v is not None and v < 0)
        raise _malo(f"los datos no pueden ser: «{m.nombre(k).lower()}» saldría {valores[k]}")
    if any(v is not None and v.denominator != 1 for v in valores.values()):
        raise _malo("los datos no pueden ser: algún trozo no saldría entero")
    out: dict[str, str] = {}
    for p in pide:
        if (v := m.valor(m.lee(p))) is None:
            raise UnsupportedError(f"UNSUPPORTED: con esos datos no se sabe cuántos hay en «{p}»: falta algún dato")
        if v < 0 or v.denominator != 1:
            raise _malo(f"los datos no pueden ser: «{p}» saldría {v}")
        suelto = m.lee(p)
        out[m.nombre(next(iter(suelto))) if len(suelto) == 1 else p[0].upper() + p[1:]] = str(v)
    for k in [*range(1, m.n), 0]:
        if valores[k] is not None:
            trace.regla("grupos.trozo", f"{m.nombre(k)}: {valores[k]}")
            if m.nombre(k) not in out:
                out[m.nombre(k)] = str(valores[k])
    if None not in valores.values():
        for trozos, v, texto in leidos:
            if sum(valores[k] for k in trozos) != v:             # type: ignore[misc]
                raise ValidationError(f"DISCREPANT: con los trozos no sale «{texto}»")
        total = sum(valores.values())                            # type: ignore[arg-type]
        dentro = 0                                               # sumar los grupos, quitar los pares, volver a poner el trío
        for s in range(1, m.n):
            dentro += (-1) ** (s.bit_count() + 1) * sum(valores[k] for k in range(m.n) if k & s == s)      # type: ignore[misc]
        if dentro + valores[0] != total:                         # type: ignore[operator]
            raise ValidationError("DISCREPANT: sumando los grupos y quitando los repetidos no sale el total")
        trace.verificacion("grupos.comprobacion", f"Se vuelven a sumar los trozos: sale cada dato, y entre todos {total}")
        out["En total"] = str(total)
    return out


__all__ = ["calcula"]
