# SPDX-License-Identifier: MIT
"""CI-1 (M-MIL): Millman entre dos nudos, uno de ellos la referencia.

Todas las ramas cuelgan del mismo par (a, b) con b (o a) en referencia, y
cada rama es R sola, I sola o V+R en serie con nudo medio de grado 2.
KCL en el nudo libre da V en una línea:

    V·ΣG = Σ(caídas_V/R) + Σ(±Is)

donde cada fuente de tensión aporta su caída recorrida de a hacia b (+Vs
si se atraviesa de + a −). Después cada rama es directa por Ohm.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac, halla_ref,
)
from academic_core.domain.engineering.circuits.pasos import Traza


@dataclass
class _Rama:
    kind: str       # "R" | "I" | "VR"
    refs: tuple     # componentes implicadas
    g: Fraction     # conductancia (0 para I sola)
    drop: Fraction  # caída V recorrida a→b (solo VR)
    isrc: Fraction  # Is que ENTRA en a (solo I, con signo)


def _ramas_del_par(circuito: Circuit, a: str, b: str):
    """Clasifica las ramas entre a y b. Devuelve (ramas, motivo)."""
    comp_r = [c for c in circuito.components if c.type.upper() == "R"]
    comp_v = [c for c in circuito.components if c.type.upper() == "V"]
    comp_i = [c for c in circuito.components if c.type.upper() == "I"]
    if (len(comp_r) + len(comp_v) + len(comp_i) != len(circuito.components)):
        return None, "hay elementos que no son R, V o I"
    grado: dict[str, int] = {}
    for c in circuito.components:
        for nudo in c.pins.values():
            grado[nudo] = grado.get(nudo, 0) + 1
    ramas: list[_Rama] = []
    usadas: set[str] = set()
    for c in comp_i:
        redes = [c.pins["+"], c.pins["-"]]
        if set(redes) != {a, b}:
            return None, f"{c.ref} no cuelga del par"
        im = a_fraccion(c.value, c.ref)
        s = 1 if redes[0] == a else -1  # entra en a si el + está en a
        ramas.append(_Rama("I", (c.ref.upper(),), Fraction(0),
                           Fraction(0), s * im))
        usadas.add(c.ref.upper())
    for c in comp_r:
        if c.ref.upper() in usadas:
            continue
        redes = [c.pins["1"], c.pins["2"]]
        if set(redes) == {a, b}:
            ramas.append(_Rama("R", (c.ref.upper(),), 1 / a_fraccion(
                c.value, c.ref), Fraction(0), Fraction(0)))
            usadas.add(c.ref.upper())
    for c in comp_v:
        if c.ref.upper() in usadas:
            continue
        redes_v = [c.pins["+"], c.pins["-"]]
        # su R en serie: comparte exactamente un nudo medio de grado 2
        for r in comp_r:
            if r.ref.upper() in usadas:
                continue
            redes_r = [r.pins["1"], r.pins["2"]]
            medios = (set(redes_v) | set(redes_r)) - {a, b}
            if len(medios) != 1:
                continue
            medio = next(iter(medios))
            if grado.get(medio, 0) != 2:
                continue
            # la serie une a con b a través del medio
            if not ({redes_v[0], redes_v[1], redes_r[0], redes_r[1]}
                    == {a, b, medio}):
                continue
            # caída recorrida a→b: +Vs si se entra por el +
            ent = a if a in redes_v else medio
            vs = a_fraccion(c.value, c.ref)
            drop = vs if redes_v[0] == ent else -vs
            g = 1 / a_fraccion(r.value, r.ref)
            ramas.append(_Rama("VR", (c.ref.upper(), r.ref.upper()), g,
                               drop, Fraction(0)))
            usadas.add(c.ref.upper())
            usadas.add(r.ref.upper())
            break
        else:
            return None, (f"{c.ref} (tensión sin R en serie con nudo medio "
                          f"propio: conductancia infinita)")
    pendientes = [c.ref.upper() for c in circuito.components
                  if c.ref.upper() not in usadas]
    if pendientes:
        return None, (f"ramas fuera del par o compuestas: "
                       f"{', '.join(sorted(pendientes))}")
    if len(ramas) < 2:
        return None, "menos de dos ramas en el par"
    return ramas, ""


def _par_millman(circuito: Circuit, ref: str):
    # candidatos: pares de nudos con ≥2 componentes tocándolos
    toque: dict[tuple, int] = {}
    for c in circuito.components:
        redes = sorted(set(c.pins.values()))
        for i in range(len(redes)):
            for j in range(i + 1, len(redes)):
                par = (redes[i], redes[j])
                toque[par] = toque.get(par, 0) + 1
    ultimo = "ningún par con referencia concentra las ramas"
    for par in sorted(toque):
        if ref not in par:
            continue
        ramas, motivo = _ramas_del_par(circuito, par[0], par[1])
        if ramas is not None:
            return (par, ramas), ""
        ultimo = motivo
    return None, ultimo


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    try:
        ref = halla_ref(circuito)
    except Exception as exc:
        return False, str(exc)
    par, motivo = _par_millman(circuito, ref)
    if par is None:
        return False, motivo + "; va por NODAL o MNA"
    return True, (f"ramas en paralelo entre {par[0][0]} y {par[0][1]}: "
                  f"una línea de Millman")


def coste(perfil) -> int:
    return 1


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "MILLMAN") -> SolucionDC:
    ref = halla_ref(circuito)
    par_ramas, motivo = _par_millman(circuito, ref)
    assert par_ramas is not None, f"ejecuta sin aplicable previo: {motivo}"
    (a, b), ramas = par_ramas
    num = sum(r.drop * r.g + r.isrc for r in ramas)
    den = sum(r.g for r in ramas)
    from academic_core.domain.engineering.circuits.invariantes import (
        InvarianteRota,
    )
    if den == 0:
        raise InvarianteRota(
            "Millman sin conductancia (solo fuentes de corriente): "
            "tensión indeterminada")
    vm = num / den  # V(a) − V(b)
    traza.anade("FORMULATE", metodo, f"Millman entre {a} y {b}",
                antes="V(a)−V(b) = Σ(caídas/R) + Σ(±Is) / ΣG",
                despues=f"V({a})−V({b}) = {fmt_frac(vm, 'V')}",
                sustitucion="; ".join(
                    f"{r.refs[0]}: G={fmt_frac(r.g, 'S')}"
                    + (f" caída={fmt_frac(r.drop, 'V')}" if r.kind == "VR"
                       else "") + (f" entra={fmt_frac(r.isrc, 'A')}"
                                   if r.kind == "I" else "")
                    for r in ramas),
                motivo="todas las ramas comparten los dos nudos")
    tensiones = {ref: Fraction(0)}
    if b == ref:
        tensiones[a] = vm
    else:
        tensiones[b] = -vm
    corrientes: dict[str, Fraction] = {}
    for r in ramas:
        if r.kind == "R":
            comp = next(c for c in circuito.components
                        if c.ref.upper() == r.refs[0])
            redes = [comp.pins["1"], comp.pins["2"]]
            v = tensiones.get(redes[0], Fraction(0)) - tensiones.get(
                redes[1], Fraction(0))
            corrientes[r.refs[0]] = v * r.g
        elif r.kind == "I":
            comp = next(c for c in circuito.components
                        if c.ref.upper() == r.refs[0])
            corrientes[r.refs[0]] = -a_fraccion(comp.value, comp.ref)
        else:
            cref, rref = r.refs
            vcomp = next(c for c in circuito.components
                         if c.ref.upper() == cref)
            rcomp = next(c for c in circuito.components
                         if c.ref.upper() == rref)
            redes_v = [vcomp.pins["+"], vcomp.pins["-"]]
            redes_r = [rcomp.pins["1"], rcomp.pins["2"]]
            rval = 1 / r.g
            i_ab = (vm - r.drop) / rval  # corriente a→b por la rama
            # nudo medio por el lado que toque
            if a in redes_v:
                medio = redes_v[1] if redes_v[0] == a else redes_v[0]
                tensiones[medio] = tensiones[a] - r.drop
            else:
                medio = redes_r[1] if redes_r[0] == a else redes_r[0]
                # la R va primera en el recorrido a→b: cae i_ab·R
                tensiones[medio] = tensiones[a] - i_ab * rval
            # R en pin-orden
            v_r = (tensiones.get(redes_r[0], Fraction(0)) - tensiones.get(
                redes_r[1], Fraction(0)))
            i_r = v_r * r.g
            corrientes[rref] = i_r
            # V por KCL en el medio (grado 2: solo V y R): exacta
            sale_r = (i_r if redes_r[0] == medio else
                      -i_r if redes_r[1] == medio else None)
            assert sale_r is not None
            # V por KCL en el medio (grado 2: solo V y R): lo que sale
            # por la R tiene que entrar por la V
            if redes_v[0] == medio:
                corrientes[cref] = -sale_r  # sale por el +: pin-orden al revés
            else:
                corrientes[cref] = sale_r
    traza.anade("SOLVE", metodo, "corrientes de rama por Ohm",
                motivo="conocida la tensión del par, cada rama es directa")
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo=metodo)


__all__ = ["aplicable", "coste", "ejecuta"]
