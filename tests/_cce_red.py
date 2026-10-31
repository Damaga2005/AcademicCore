# SPDX-License-Identifier: MIT
"""Mini-red para transcribir los problemas resueltos de CCE (BJT, MOS, diodos).

Una lista de elementos se monta en tres versiones del MISMO circuito, todas
resueltas por el MNA exacto en fracciones (`resolver_dc`):

* ``"dc"``: punto de trabajo. Condensadores abiertos; la señal, 0 V; el BJT es
  el modelo de la asignatura en activa (``V_BE,on`` fija + ``β·I_B``).
* ``"gran"``: la misma red en gran señal a frecuencia media: cada condensador
  es una pila con la tensión que tenía en Q y la señal es una corriente ``vs``
  (en A) inyectada en su lugar. Es lineal
  mientras el BJT esté en activa, así que dos soluciones dan las rectas
  ``I_C(vs)``, ``V_CE(vs)`` y ``v_o(vs)``: los márgenes dinámicos son donde
  ``I_C = 0`` (corte) y ``V_CE = V_CE,sat`` (saturación). No usa la recta de
  carga dinámica de las resoluciones: la recta sale sola de la red.
* ``"ps"``: pequeña señal. Fuentes de continua y condensadores en
  cortocircuito; el BJT es ``r_π`` + ``g_m·v_be`` y el MOS ``g_m·v_gs``.

Elementos: ``("R", n, a, b, Ω)``, ``("V", n, +, −, V)``, ``("C", n, a, b)``,
``("S", n, +, −)`` (la señal), ``("Q", n, b, c, e, β, V_BE)`` y
``("M", n, g, d, s)`` (solo en pequeña señal).
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction as F

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q


def dec(x) -> Decimal:
    f = F(x)
    with localcontext() as c:
        c.prec = 40
        return Decimal(f.numerator) / Decimal(f.denominator)


def _qv(x, unidad: str):
    return q(f"{dec(x)} {unidad}")


class Sol:
    def __init__(self, s, refs, elems):
        self.v = {k: F(x) for k, x in s.tensiones.items()}
        self.v.setdefault("0", F(0))
        self._i = {k: F(x) for k, x in s.corrientes.items()}
        self._refs = refs
        self._q = {e[1]: e for e in elems if e[0] == "Q"}

    def i(self, nombre: str) -> F:
        return self._i[self._refs[nombre]]

    def ib(self, q_: str) -> F:
        return self._i[self._refs["VBE·" + q_]]

    def ic(self, q_: str) -> F:
        return F(self._q[q_][5]) * self.ib(q_)

    def vce(self, q_: str) -> F:
        _t, _n, _b, c, e, *_ = self._q[q_]
        return self.v[c] - self.v[e]


def resuelve(elems, modo: str = "dc", *, vs=0, pilas=None, ps=None, quitar=(), prueba=None) -> Sol:
    """``ps``: ``{Q: (r_π, g_m)}`` o ``{M: g_m}``; ``prueba``: nudo donde se mide R_o."""
    c = Circuit(f"cce-{modo}")
    refs: dict[str, str] = {}
    cuenta = {"R": 0, "V": 0, "F": 0, "G": 0}

    def ref(tipo, nombre):
        cuenta[tipo] += 1
        refs[nombre] = f"{tipo}{cuenta[tipo]}"
        return refs[nombre]

    for e in elems:
        t, n = e[0], e[1]
        if n in quitar:
            continue
        if t == "R":
            c.add(Component(ref("R", n), "R", _qv(e[4], "ohm"), {"1": e[2], "2": e[3]}))
        elif t == "V":
            val = 0 if modo == "ps" else e[4]
            c.add(Component(ref("V", n), "V", _qv(val, "V"), {"+": e[2], "-": e[3]}))
        elif t == "C":
            if modo == "dc":
                continue
            val = 0 if modo == "ps" else pilas[n]
            c.add(Component(ref("V", n), "V", _qv(val, "V"), {"+": e[2], "-": e[3]}))
        elif t == "S" and modo == "gran":
            # En gran señal la excitación es una corriente: con V_BE,on fija una tensión
            # en la base formaría un lazo de fuentes de tensión. La recta de carga solo
            # depende de la red de salida, así que da igual cómo se mueva I_B.
            cuenta.setdefault("I", 0)
            c.add(Component(ref("I", n), "I", _qv(vs, "A"), {"+": e[2], "-": e[3]}))
        elif t == "S":
            val = 0 if (modo == "dc" or prueba) else 1
            c.add(Component(ref("V", n), "V", _qv(val, "V"), {"+": e[2], "-": e[3]}))
        elif t == "Q":
            _t, _n, b, col, em, beta, vbe = e
            if modo == "ps":
                rpi, gm = ps[n]
                c.add(Component(ref("R", "rπ·" + n), "R", _qv(rpi, "ohm"), {"1": b, "2": em}))
                c.add(Component(ref("G", "gm·" + n), "G", _qv(gm, "S"), {"+": em, "-": col},
                                {"cp": b, "cn": em}))
            else:
                vb = ref("V", "VBE·" + n)
                c.add(Component(vb, "V", _qv(vbe, "V"), {"+": b, "-": em}))
                c.add(Component(ref("F", "β·" + n), "F", _qv(beta, ""), {"+": em, "-": col},
                                {"control_ref": vb}))
        elif t == "M":
            _t, _n, g, d, s = e
            c.add(Component(ref("G", "gm·" + n), "G", _qv(ps[n], "S"), {"+": s, "-": d},
                            {"cp": g, "cn": s}))
        else:
            raise ValueError(t)
    if prueba is not None:
        c.add(Component(ref("V", "prueba"), "V", _qv(1, "V"), {"+": prueba, "-": "0"}))
    return Sol(resolver_dc(c).solucion, refs, elems)


def pilas_de(elems, q_sol: Sol) -> dict:
    return {e[1]: q_sol.v[e[2]] - q_sol.v[e[3]] for e in elems if e[0] == "C"}


def margenes(elems, q_: str, salida: str, vcesat, carga: str | None = None) -> dict:
    """Márgenes dinámicos en gran señal: ``Δv_o``, ``Δi_c`` (y ``Δi_o`` si hay carga)."""
    sq = resuelve(elems, "dc")
    pil = pilas_de(elems, sq)
    s0 = resuelve(elems, "gran", vs=0, pilas=pil)
    s1 = resuelve(elems, "gran", vs=1, pilas=pil)
    ic0, dic = s0.ic(q_), s1.ic(q_) - s0.ic(q_)
    vce0, dvce = s0.vce(q_), s1.vce(q_) - s0.vce(q_)
    vo0, dvo = s0.v[salida], s1.v[salida] - s0.v[salida]
    assert abs(ic0 - sq.ic(q_)) <= abs(sq.ic(q_)) / 10 ** 20 and dic != 0   # pilas a 28 cifras
    vs_corte = -ic0 / dic
    vs_sat = (F(vcesat) - vce0) / dvce
    r = {"corte": {"dic": abs(dic * vs_corte), "dvo": abs(dvo * vs_corte)},
         "sat": {"dic": abs(dic * vs_sat), "dvo": abs(dvo * vs_sat)}}
    if carga is not None:
        R = next(e[4] for e in elems if e[1] == carga)
        for k in r:
            r[k]["dio"] = r[k]["dvo"] / F(R)
    r["MD"] = min(r["corte"]["dvo"], r["sat"]["dvo"])
    r["limita"] = "corte" if r["corte"]["dvo"] <= r["sat"]["dvo"] else "sat"
    return r
