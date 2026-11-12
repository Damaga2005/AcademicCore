# SPDX-License-Identifier: MIT
"""CI-1 (§4.12, fila DC): verificación por segundo camino independiente.

El segundo camino nunca es el método principal: si resolvió NODAL,
verifica MNA; si resolvió otro, verifica NODAL (formulación propia con
Gauss propio) y cae a MNA si NODAL no aplica. Además KCL en todos los
nudos, KVL en los lazos sin fuentes de corriente y Tellegen, todo por
`invariantes` (las leyes no se reimplementan aquí).

Si el segundo camino discrepa, no se muestra una demostración falsa: se
informa como error interno (`InvarianteRota`).
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits import (
    metodo_mna, metodo_nodal,
)
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota, comprueba,
)
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC,
)
from academic_core.domain.circuits.circuits.pasos import Sello, Traza

#: tolerancia relativa entre método y segundo camino (ambos exactos; el
#: margen solo cubre la presentación Decimal del MNA)
TOL = Fraction(1, 10 ** 9)


#: suelo absoluto, relativo a la mayor magnitud de su clase (tensiones o
#: corrientes) en el circuito: un cero exacto que el MNA presenta en Decimal
#: de 28 cifras sale como ±1e-28·escala y no debe tumbar la solución. Muy por
#: debajo de TOL: una diferencia real (≥ 1e-15·escala) sigue rechazándose.
TOL_ABS = Fraction(1, 10 ** 20)


def _rel(a: Fraction, b: Fraction) -> Fraction:
    if a == b == 0:
        return Fraction(0)
    return abs(a - b) / max(abs(a), abs(b))


def _escala(*dicts) -> Fraction:
    return max((abs(Fraction(v)) for d in dicts for v in d.values()
                if v is not None), default=Fraction(0))


def _difiere(a, b, escala: Fraction) -> bool:
    if b is None:
        return True
    if a == b:              # dos caminos exactos que coinciden: nada que medir
        return False
    a, b = Fraction(a), Fraction(b)
    if abs(a - b) <= TOL_ABS * escala:
        return False
    return _rel(a, b) > TOL


def _segundo_camino(circuito: Circuit, perfil, metodo: str,
                    traza: Traza) -> tuple[str, SolucionDC]:
    scratch = Traza()
    if metodo != "NODAL":
        ok, _mot = metodo_nodal.aplicable(circuito, perfil)
        if ok:
            return "NODAL", metodo_nodal.ejecuta(circuito, perfil, scratch,
                                                 metodo="NODAL")
    return "MNA", metodo_mna.ejecuta(circuito, perfil, scratch, metodo="MNA")


def _patas(c, sol):
    """(pares (nudo, corriente_que_sale)) por componente, en convenio MNA:
    R 1→2; V/E/H/G/F/I +→− (valor ya informado); O solo pata de salida
    (las entradas no consumen); T por devanados T:1 (1→2) y T:2 (3→4)."""
    t = c.type.upper()
    if t == "R":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return []
        a, b = c.pins["1"], c.pins["2"]
        return [(a, i), (b, -i)]
    if t in ("V", "E", "H", "G", "F", "I"):
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return []
        a, b = c.pins["+"], c.pins["-"]
        return [(a, i), (b, -i)]
    if t == "O":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return []
        return [(c.pins["o"], i)]  # informado saliendo de o; entradas a 0
    if t == "T":
        out = []
        for leg, (pa, pb) in (("1", ("1", "2")), ("2", ("3", "4"))):
            i = sol.corrientes.get(f"{c.ref.upper()}:{leg}")
            if i is None:
                return []
            out += [(c.pins[pa], i), (c.pins[pb], -i)]
        return out
    return []


def _potencias(c, sol, circuito):
    """(absorbida, suministrada) en convenio pasivo, o None si incompleta."""
    from academic_core.domain.circuits.circuits.metodo_comun import (
        a_fraccion,
    )
    t = c.type.upper()
    if t == "R":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        p = i * i * a_fraccion(c.value, c.ref)
        return (p, Fraction(0))
    if t in ("V", "E", "H", "G", "F", "I"):
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        va = sol.tensiones.get(c.pins["+"], Fraction(0))
        vb = sol.tensiones.get(c.pins["-"], Fraction(0))
        p = (va - vb) * i
        return (p, Fraction(0)) if p >= 0 else (Fraction(0), -p)
    if t == "O":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        p = sol.tensiones.get(c.pins["o"], Fraction(0)) * i
        return (p, Fraction(0)) if p >= 0 else (Fraction(0), -p)
    if t == "T":
        tot_a, tot_s = Fraction(0), Fraction(0)
        for leg, (pa, pb) in (("1", ("1", "2")), ("2", ("3", "4"))):
            i = sol.corrientes.get(f"{c.ref.upper()}:{leg}")
            if i is None:
                return None
            va = sol.tensiones.get(c.pins[pa], Fraction(0))
            vb = sol.tensiones.get(c.pins[pb], Fraction(0))
            p = (va - vb) * i
            if p >= 0:
                tot_a += p
            else:
                tot_s += -p
        return (tot_a, tot_s)
    return None


def _invariantes(circuito: Circuit, sol: SolucionDC, ref: str):
    por_nudo: dict[str, list] = {}
    for c in circuito.components:
        for nudo, i in _patas(c, sol):
            por_nudo.setdefault(nudo, []).append(i)
    inf = comprueba(corrientes={k: v for k, v in por_nudo.items()
                               if k != ref})
    for v in _kvl_lazos(circuito, sol):
        inf.anade(v)
    absorbidas, suministradas = [], []
    for c in circuito.components:
        pot = _potencias(c, sol, circuito)
        if pot is None:
            continue
        absorbidas.append(pot[0])
        suministradas.append(pot[1])
    if absorbidas or suministradas:
        inf2 = comprueba(absorbidas=absorbidas or [Fraction(0)],
                         suministradas=suministradas or [Fraction(0)])
        for v in inf2.veredictos:
            inf.anade(v)
    return inf


def _kvl_lazos(circuito: Circuit, sol: SolucionDC):
    """KVL por caídas constitutivas en lazos sin fuentes de corriente.

    Solo lazos donde cada par consecutivo tiene UNA sola rama (sin
    ambigüedad de multigrafo): R aporta s·I·R, V aporta ±Vs según el
    recorrido, E/H aportan su caída por tensiones resueltas; I/G/F/O/T se
    saltan (su caída es incógnita o no son rama simple). Es la comprobación
    que caza un signo mal en una resistencia común.
    """
    from academic_core.domain.circuits.circuits.invariantes import (
        VeredictoInvariante,
    )
    from academic_core.domain.circuits.mna.solver import (
        fundamental_cycle_chords,
    )
    from academic_core.domain.circuits.circuits.metodo_comun import (
        a_fraccion,
    )
    por_par: dict[tuple, list] = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            redes = (c.pins["1"], c.pins["2"])
        elif t in ("V", "E", "H"):
            redes = (c.pins["+"], c.pins["-"])
        else:
            continue  # I/G/F/O/T esconden su caída o no son rama simple
        por_par.setdefault(tuple(sorted(redes)), []).append((c, redes))
    veredictos = []
    from academic_core.domain.circuits.circuits.metodo_comun import (
        halla_ref,
    )
    try:
        lazos = fundamental_cycle_chords(circuito, halla_ref(circuito))
    except Exception:
        return veredictos
    for _a, _b, lazo in lazos:
        pares = list(zip(lazo, lazo[1:]))
        caidas = []
        vale = True
        for x, y in pares:
            cands = por_par.get(tuple(sorted((x, y))), [])
            if len(cands) != 1:
                vale = False
                break
            c, redes = cands[0]
            s = 1 if redes == (x, y) else -1
            i = sol.corrientes.get(c.ref.upper())
            if i is None:
                vale = False
                break
            if c.type.upper() == "R":
                caidas.append(s * i * a_fraccion(c.value, c.ref))
            elif c.type.upper() == "V":
                caidas.append(s * a_fraccion(c.value, c.ref))
            else:  # E, H: caída por tensiones de nudo resueltas
                va = sol.tensiones.get(redes[0], Fraction(0))
                vb = sol.tensiones.get(redes[1], Fraction(0))
                caidas.append(s * (va - vb))
        if not vale or not caidas:
            continue
        total = sum(caidas)
        if not total:             # 0 exacto: el relativo es 0 sin dividir (§8.15)
            if not any(caidas):
                continue          # escala 0: lazo sin caídas
            rel = Fraction(0)
        else:
            rel = abs(total) / sum(abs(v) for v in caidas)
        if rel > Fraction(1, 10 ** 9):
            veredictos.append(VeredictoInvariante(
                "KVL", False,
                f"residuo relativo {rel} en el lazo {'→'.join(lazo)}"))
        else:
            veredictos.append(VeredictoInvariante(
                "KVL", True, f"lazo {'→'.join(lazo)} cierra"))
    return veredictos


def verifica(circuito: Circuit, perfil, sol: SolucionDC, metodo: str,
             traza: Traza) -> Sello:
    nombre_2, sol_2 = _segundo_camino(circuito, perfil, metodo, traza)
    fallos = []
    esc_v = _escala(sol.tensiones, sol_2.tensiones)
    esc_i = _escala(sol.corrientes, sol_2.corrientes)
    for k, v in sol.tensiones.items():
        v2 = sol_2.tensiones.get(k)
        if _difiere(v, v2, esc_v):
            fallos.append(f"V({k}): {v} frente a {v2} ({nombre_2})")
    for k, v in sol.corrientes.items():
        v2 = sol_2.corrientes.get(k)
        if _difiere(v, v2, esc_i):
            fallos.append(f"I({k}): {v} frente a {v2} ({nombre_2})")
    inf = _invariantes(circuito, sol, perfil.ref)
    rotas = [v.linea() for v in inf.veredictos
             if v.comprobado and not v.cumple]
    detalle = "; ".join(fallos + rotas)
    if detalle:
        traza.anade("VERIFY", metodo, f"segundo camino {nombre_2}",
                    despues=f"DIFIERE: {detalle}")
        raise InvarianteRota(
            "el segundo camino discrepa: no se muestra la solución "
            f"({detalle})")
    traza.anade("VERIFY", metodo, f"segundo camino {nombre_2}",
                despues=f"coincide ({len(sol.tensiones)} tensiones, "
                        f"{len(sol.corrientes)} corrientes); "
                        f"{inf.texto()}",
                motivo="dos formulaciones independientes no comparten error")
    return Sello("verificado", nombre_2,
                 f"{len(sol.tensiones)}V+{len(sol.corrientes)}I; invariantes ok")


__all__ = ["TOL", "verifica"]
