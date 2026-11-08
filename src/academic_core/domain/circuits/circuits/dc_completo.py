# SPDX-License-Identifier: MIT
"""CI-2 (L1, 2026-11-08): DC sin rechazos salvo lo que no tiene solución.

`resolver_dc` (la tubería §4.2 con sus 7 métodos y su sello) sigue igual: rehúsa
reactivos, no lineales y sistemas singulares, y muchas partes del motor cuentan con
ese rechazo (los estados de los diodos, el LCP). `resuelve_dc_completo` es la
entrada que no rehúsa:

* **reactivos**: el punto de trabajo DC, con las C abiertas y las L en corto (una V
  de 0 V con el nombre de la L; su corriente es la de la L);
* **no lineales** (D, Q, M, J): el Newton amortiguado de CI-9
  (`mna.nonlinear.solve_nonlinear_dc`), **numérico** y rotulado como tal;
* **singular y compatible** (una malla de fuentes de tensión iguales, un corte de
  fuentes de corriente, una parte que flota): el **conjunto** de soluciones exacto
  (`Fraction`): lo que queda determinado, una solución particular y una base de las
  direcciones libres;
* **incompatible**: no hay solución; se da un **certificado** (Fredholm: `y` con
  `yᵀA = 0` e `yᵀb ≠ 0`, como combinación de ecuaciones con nombre) y se rehúsa.

El sistema es el MNA de `mna.problem` (las mismas estampas). Una parte que flota no
llega a montarse ahí (`FloatingCircuitError`): se ata a masa con una V de 0 V por
grupo y luego se quitan su fila y su columna, que es el MNA de la red sin atar.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import Quantity, parse_unit

__all__ = ["ConjuntoDC", "resuelve_dc_completo"]

_NO_LINEALES = ("D", "Q", "M", "J")


@dataclass
class ConjuntoDC:
    """El resultado. `estado`: "unica" | "familia" | "numerica" (no lineal)."""

    estado: str
    #: lo determinado: "V(n)" / "I(ref)" → valor (Fraction; Decimal si numérico)
    determinadas: dict = field(default_factory=dict)
    #: una solución particular (las libres a 0) de todas las incógnitas
    particular: dict = field(default_factory=dict)
    #: base de las direcciones libres: lista de {incógnita: coeficiente}
    libres: list = field(default_factory=list)
    traza: Traza = field(default_factory=Traza)
    detalle: str = ""

    def valor(self, coeficientes: dict):
        """Σ c·x de una combinación de incógnitas («V(p)»: 1, «V(q)»: −1) si la red la
        fija (es ortogonal a todas las direcciones libres); None si no."""
        for v in self.libres:
            if sum(Fraction(c) * v.get(k, 0) for k, c in coeficientes.items()) != 0:
                return None
        return sum(Fraction(c) * self.particular[k] for k, c in coeficientes.items())

    def tension(self, nodo: str):
        return self.determinadas.get(f"V({nodo})")

    def corriente(self, ref: str):
        return self.determinadas.get(f"I({ref.upper()})", self.determinadas.get(f"I({ref})"))


class SinSolucionDC(EntradaInvalida):
    """El sistema es incompatible: el certificado va en `certificado`."""

    def __init__(self, mensaje: str, certificado: dict):
        super().__init__(mensaje)
        self.certificado = certificado


def resuelve_dc_completo(circuito: Circuit, traza: Traza | None = None) -> ConjuntoDC:
    traza = Traza() if traza is None else traza
    tipos = {c.type.upper() for c in circuito.components}
    if tipos & set(_NO_LINEALES):
        return _no_lineal(circuito, traza)
    dc, cortos = _equivalente_dc(circuito, traza)
    return _conjunto(dc, cortos, traza)


def _equivalente_dc(circuito: Circuit, traza: Traza):
    """C abiertas, L en corto (V de 0 V); `cortos`: ref de la V → ref de la L."""
    hay = [c.ref for c in circuito.components if c.type.upper() in ("C", "L")]
    if not hay:
        return circuito, {}
    dc = Circuit(f"{circuito.name} [DC]")
    usados = {c.ref.upper() for c in circuito.components}
    cortos = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            continue
        if t == "L":
            k = 9600
            while f"V{k}" in usados:
                k += 1
            usados.add(f"V{k}")
            cortos[f"V{k}"] = c.ref.upper()
            dc.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")),
                             {"+": c.pins["1"], "-": c.pins["2"]}))
            continue
        dc.add(c)
    dc.nets.update(circuito.nets)
    traza.anade("ASSUME", "DC", f"punto de trabajo con {', '.join(hay)}",
                motivo="en DC una C es un circuito abierto y una L un corto (su "
                       "corriente es la de una V de 0 V en su sitio)")
    return dc, cortos


def _no_lineal(circuito: Circuit, traza: Traza) -> ConjuntoDC:
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    dc, cortos = _equivalente_dc(circuito, traza)
    r = solve_nonlinear_dc(dc)
    if r.status != NonlinearStatus.CONVERGED:
        raise EntradaInvalida(f"el Newton de CI-9 no converge ({r.status.value}: "
                              f"{'; '.join(r.diagnostics)})")
    det = {f"V({nv.node})": nv.voltage.to_base() for nv in r.node_voltages}
    for bc in r.branch_currents:
        det[f"I({cortos.get(bc.ref.upper(), bc.ref.upper())})"] = bc.current.to_base()
    traza.anade("SOLVE", "DC", "no lineal: Newton amortiguado (CI-9)",
                despues=f"KCL {r.conservation_checks.kcl_max_residual if r.conservation_checks else '?'}",
                motivo="D, Q, M o J: no hay solución exacta; numérico y rotulado")
    return ConjuntoDC("numerica", det, dict(det), [], traza,
                      "numérico (Newton de CI-9), no exacto")


def _grupos_flotantes(circuito: Circuit) -> list:
    from academic_core.domain.circuits.mna.errors import MissingReferenceError
    from academic_core.domain.circuits.mna.problem import _connected_nets, _reference_net
    try:
        tierra = _reference_net(circuito)
    except MissingReferenceError:
        tierra = "0"            # sin masa: flota todo; la referencia es artificial
    grupos = _connected_nets(circuito)
    return tierra, [sorted(g) for g in grupos.values() if tierra not in g]


def _conjunto(circuito: Circuit, cortos: dict, traza: Traza) -> ConjuntoDC:
    from academic_core.domain.circuits.mna.problem import build_mna_problem, unknown_labels
    tierra, flotan = _grupos_flotantes(circuito)
    atado = circuito
    ataduras = []
    if flotan:
        atado = Circuit(circuito.name)
        for c in circuito.components:
            atado.add(c)
        usados = {c.ref.upper() for c in circuito.components}
        k = 9700
        for g in flotan:
            while f"V{k}" in usados:
                k += 1
            usados.add(f"V{k}")
            ataduras.append(f"V{k}")
            atado.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")),
                                {"+": g[0], "-": tierra}))
        atado.nets.update(circuito.nets)
    p = build_mna_problem(atado)
    etiquetas = list(unknown_labels(p))
    fuera = {p.vsource_index[r] for r in ataduras}
    quedan = [i for i in range(p.size) if i not in fuera]
    A = [[Fraction(p.matrix[i][j]) for j in quedan] for i in quedan]
    b = [Fraction(p.rhs[i]) for i in quedan]
    nombres = [etiquetas[i] for i in quedan]
    filas = [_nombre_fila(p, i) for i in quedan]
    renombra = {f"I({v})": f"I({l})" for v, l in cortos.items()}
    nombres = [renombra.get(n, n) for n in nombres]
    n = len(nombres)
    rango, piv, R, T = _rref(A, b)
    # compatibilidad: una fila nula de A con b ≠ 0
    for i in range(rango, len(R)):
        if R[i][-1] != 0:
            y = T[i]
            usadas = {filas[j]: y[j] for j in range(len(y)) if y[j] != 0}
            texto = " + ".join(f"({v})·[{f}]" for f, v in usadas.items())
            raise SinSolucionDC(
                f"el sistema DC es incompatible: {texto} da 0 = {R[i][-1]} (Fredholm: "
                f"yᵀA = 0 e yᵀb ≠ 0); no hay ninguna solución", usadas)
    libres_idx = [j for j in range(n) if j not in piv]
    particular = [Fraction(0)] * n
    for i, j in enumerate(piv):
        particular[j] = R[i][-1]
    base = []
    for f in libres_idx:
        v = [Fraction(0)] * n
        v[f] = Fraction(1)
        for i, j in enumerate(piv):
            v[j] = -R[i][f]
        base.append(v)
    det = {nombres[j]: particular[j] for j in range(n)
           if all(v[j] == 0 for v in base)}
    if tierra in circuito.nets:
        det[f"V({tierra})"] = Fraction(0)
    if flotan:
        for g in flotan:
            traza.anade("ASSUME", "DC", f"{', '.join(g)} no llegan a masa",
                        motivo="flotan: su potencial no lo fija la red (solo las "
                               "diferencias, si las fija)")
    out = ConjuntoDC("unica" if not base else "familia", det,
                     {**{nombres[j]: particular[j] for j in range(n)},
                      **({f"V({tierra})": Fraction(0)} if tierra in circuito.nets else {})},
                     [{nombres[j]: v[j] for j in range(n) if v[j] != 0} for v in base],
                     traza)
    if base:
        indet = sorted({k for v in out.libres for k in v})
        out.detalle = (f"singular y compatible: {len(base)} grado(s) de libertad; sin "
                       f"determinar {', '.join(indet)}")
        traza.anade("SOLVE", "DC", "conjunto de soluciones (exacto)",
                    despues=out.detalle,
                    motivo=f"rango {rango} de {n}: x = particular + Σ λ·base")
    else:
        traza.anade("SOLVE", "DC", "solución única (exacta)", motivo=f"rango {n}")
    return out


def _nombre_fila(p, i) -> str:
    for net, k in p.node_index.items():
        if k == i:
            return f"KCL en {net}"
    for key, k in p.vsource_index.items():
        if k == i:
            return f"ecuación de {key}"
    return f"fila {i}"


def _rref(A: list, b: list):
    """Forma escalonada reducida exacta de [A | b], con la matriz de operaciones `T`
    (filas de T = combinaciones de las ecuaciones de partida). `(rango, columnas
    pivote, R, T)`."""
    m, n = len(A), len(A[0]) if A else 0
    R = [list(A[i]) + [b[i]] for i in range(m)]
    T = [[Fraction(int(i == j)) for j in range(m)] for i in range(m)]
    piv = []
    fila = 0
    for col in range(n):
        p = next((i for i in range(fila, m) if R[i][col] != 0), None)
        if p is None:
            continue
        R[fila], R[p] = R[p], R[fila]
        T[fila], T[p] = T[p], T[fila]
        f = R[fila][col]
        R[fila] = [v / f for v in R[fila]]
        T[fila] = [v / f for v in T[fila]]
        for i in range(m):
            if i != fila and R[i][col] != 0:
                g = R[i][col]
                R[i] = [a - g * c for a, c in zip(R[i], R[fila])]
                T[i] = [a - g * c for a, c in zip(T[i], T[fila])]
        piv.append(col)
        fila += 1
        if fila == m:
            break
    return fila, piv, R, T
