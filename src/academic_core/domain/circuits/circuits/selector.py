# SPDX-License-Identifier: MIT
"""CI-1 (§4.5): el selector de método, determinista y explicable.

Descarta lo no aplicable con motivo, respeta el objetivo (bipolo →
Thevenin/Norton por definición; aportes → superposición) y puntúa por
incógnitas: gana el menor coste; empate → NODAL (se ejecuta en formulación
propia exacta, sin planaridad). La superposición solo sale a petición: su
coste es n fuentes × sistema.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits import (
    metodo_mallas, metodo_millman, metodo_mna, metodo_nodal,
    metodo_reduccion, metodo_superposicion, metodo_thevenin,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.mna.errors import UnsupportedElementError

METODOS = ("SERIE_PARALELO", "MILLMAN", "NODAL", "MALLAS", "MNA",
           "SUPERPOSICION", "THEVENIN", "NORTON")


@dataclass(frozen=True)
class Eleccion:
    metodo: str
    coste: int
    motivo: str
    descartados: tuple = ()  # ((metodo, motivo), ...)


def _solo_rvi(perfil) -> bool:
    return (not perfil.dependientes and not perfil.opamps
            and not perfil.trafos)


def elige(perfil, circuito: Circuit, metodo: str | None = None) -> Eleccion:
    """Aplica las reglas §4.5 en orden. Nunca adivina en silencio."""
    if perfil.reactivos:
        raise UnsupportedElementError(
            f"hay reactivos ({', '.join(perfil.reactivos)}): en DC hace "
            f"falta el transitorio o el permanente de CI-2, no un solver "
            f"resistivo")
    if perfil.nolineales:
        raise UnsupportedElementError(
            f"hay no lineales ({', '.join(perfil.nolineales)}): van por "
            f"estados a tramos (CI-9) o Newton sin pasos")
    if metodo is not None:
        if metodo not in METODOS:
            raise EntradaInvalida(
                f"método {metodo!r}; los métodos son {', '.join(METODOS)}")
        return _forzado(perfil, circuito, metodo)
    if perfil.objetivo in ("THEVENIN", "NORTON"):
        ok, motivo = metodo_thevenin.aplicable(circuito, perfil,
                                               perfil.objetivo)
        if not ok:
            raise UnsupportedElementError(motivo)
        return Eleccion(perfil.objetivo,
                        metodo_thevenin.coste_thevenin(perfil),
                        "bipolo pedido: Thevenin/Norton por definición", ())
    if perfil.objetivo == "APORTES":
        ok, motivo = metodo_superposicion.aplicable(circuito, perfil)
        if not ok:
            raise UnsupportedElementError(motivo)
        return Eleccion("SUPERPOSICION",
                        metodo_superposicion.coste(perfil),
                        "aportes pedidos: un subcircuito por fuente", ())
    descartados: list[tuple[str, str]] = []
    ok, motivo = metodo_reduccion.aplicable(circuito, perfil)
    if ok:
        return Eleccion("SERIE_PARALELO", 0, motivo,
                        tuple(descartados + [(
                            "NODAL/MALLAS/MNA",
                            "sobran: sin ecuaciones sale")]))
    descartados.append(("SERIE_PARALELO", motivo))
    ok, motivo = metodo_millman.aplicable(circuito, perfil)
    if ok:
        return Eleccion("MILLMAN", 1, motivo, tuple(descartados))
    descartados.append(("MILLMAN", motivo))
    candidatos = []
    ok, motivo = metodo_nodal.aplicable(circuito, perfil)
    if ok:
        candidatos.append(("NODAL", metodo_nodal.coste(perfil), motivo))
    else:
        descartados.append(("NODAL", motivo))
    ok, motivo = metodo_mallas.aplicable(circuito, perfil)
    if ok:
        candidatos.append(("MALLAS", metodo_mallas.coste(perfil), motivo))
    else:
        descartados.append(("MALLAS", motivo))
    ok, motivo = metodo_mna.aplicable(circuito, perfil)
    if ok:
        candidatos.append(("MNA", metodo_mna.coste(perfil), motivo))
    else:  # pragma: no cover - MNA lineal siempre aplica
        descartados.append(("MNA", motivo))
    if not candidatos:  # pragma: no cover - defensa, no camino real
        raise UnsupportedElementError("ningún método aplica: " +
                                      "; ".join(m for _m, m in descartados))
    candidatos.sort(key=lambda c: (c[1], 0 if c[0] == "NODAL" else 1))
    nombre, coste, motivo = candidatos[0]
    perdedores = "; ".join(
        f"{n} ({c} ec.)" for n, c, _m in candidatos[1:])
    motivo_full = (f"{motivo}: {coste} ecuaciones frente a {perdedores}"
                   if perdedores else f"{motivo}: {coste} ecuaciones")
    if nombre == "NODAL" and any(c == coste for _n, c, _m in candidatos[1:]):
        motivo_full += "; empate → NODAL (formulación propia, sin planaridad)"
    descartados.extend(
        (n, m) for n, _c, m in candidatos[1:])
    descartados.append(("SUPERPOSICION",
                        "coste n×sistema: solo a petición (didáctico)"))
    return Eleccion(nombre, coste, motivo_full, tuple(descartados))


def _forzado(perfil, circuito: Circuit, metodo: str) -> Eleccion:
    mods = {"SERIE_PARALELO": metodo_reduccion,
            "MILLMAN": metodo_millman, "NODAL": metodo_nodal,
            "MALLAS": metodo_mallas, "MNA": metodo_mna,
            "SUPERPOSICION": metodo_superposicion}
    if metodo in ("THEVENIN", "NORTON"):
        if perfil.objetivo not in ("THEVENIN", "NORTON"):
            raise EntradaInvalida(
                f"{metodo} necesita objetivo THEVENIN/NORTON con puerto")
        ok, motivo = metodo_thevenin.aplicable(circuito, perfil, metodo)
        if not ok:
            raise UnsupportedElementError(motivo)
        return Eleccion(metodo, metodo_thevenin.coste_thevenin(perfil),
                        f"forzado por el alumno: {motivo}", ())
    mod = mods[metodo]
    ok, motivo = mod.aplicable(circuito, perfil)
    if not ok:
        auto = elige(perfil, circuito)
        raise EntradaInvalida(
            f"{metodo} no aplica: {motivo}. Propongo {auto.metodo} "
            f"({auto.motivo})")
    return Eleccion(metodo, mod.coste(perfil),
                    f"forzado por el alumno: {motivo}", ())


__all__ = ["METODOS", "Eleccion", "elige"]
