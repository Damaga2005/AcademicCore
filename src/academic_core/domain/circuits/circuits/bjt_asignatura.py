# SPDX-License-Identifier: MIT
"""2026-11-29: los modelos de **la asignatura** (CCE) para resolver un amplificador con
transistores de principio a fin, en el motor (antes vivían en ``tests/_cce_red.py``).

Una red se transcribe como lista de elementos (formato compacto de enunciado):
``("R", nombre, a, b, Ω)``, ``("V", nombre, +, −, V)``, ``("C", nombre, a, b)``,
``("S", nombre, +, −)`` (la señal), ``("Q", nombre, b, c, e, β, V_BE,on)`` y
``("M", nombre, g, d, s)`` (solo en pequeña señal). De la misma red el motor monta tres
circuitos, todos resueltos por el MNA exacto (``resolver_dc``):

* **continua** (:func:`punto_de_trabajo`): condensadores abiertos, señal a 0 V y el BJT en
  activa como ``V_BE,on`` fija más ``β·I_B`` (el modelo de la asignatura);
* **pequeña señal** (:func:`pequena_senal`): fuentes de continua y condensadores en
  cortocircuito; el BJT como ``r_π`` + ``g_m·v_be`` y el MOS como ``g_m·v_gs``. Si no se dan, el
  motor saca ``g_m = I_C/V_T`` y ``r_π = β/g_m`` del punto de trabajo (:func:`parametros_hibrido`);
* **gran señal a frecuencia media** (:func:`margenes`): cada condensador es una pila con su tensión
  en Q y la señal es una corriente; la red es lineal mientras el BJT está en activa, así que dos
  soluciones dan las rectas ``I_C(x)``, ``V_CE(x)`` y ``v_o(x)``, y los márgenes son donde
  ``I_C = 0`` (corte) y ``V_CE = V_CE,sat`` (saturación); no usa la recta de carga dinámica.

Segundos caminos: el punto de trabajo comprueba que el BJT esté en activa (``I_B > 0`` y
``V_CE > V_CE,sat`` si se da) y la KCL de cada nodo; los márgenes se comprueban resolviendo la red
de gran señal **en** los dos extremos (``I_C`` = 0 y ``V_CE`` = ``V_CE,sat`` exactos). Límites:
modelo lineal por tramos de la asignatura (no Ebers–Moll), frecuencia media.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction as F

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

VT_ASIGNATURA = F(25, 1000)


def dec(x) -> Decimal:
    f = F(x)
    with localcontext() as c:
        c.prec = 40
        return Decimal(f.numerator) / Decimal(f.denominator)


def _qv(x, unidad: str):
    return q(f"{dec(x)} {unidad}")


class Sol:
    """Una solución de la red: tensiones de nodo, corrientes por nombre y lecturas de cada Q."""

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

    def ie(self, q_: str) -> F:
        return self.ib(q_) + self.ic(q_)

    def vce(self, q_: str) -> F:
        _t, _n, _b, c, e, *_ = self._q[q_]
        return self.v[c] - self.v[e]


def resuelve(elems, modo: str = "dc", *, vs=0, pilas=None, ps=None, quitar=(), prueba=None) -> Sol:
    """``modo``: ``"dc"``, ``"ps"`` o ``"gran"``. ``ps``: ``{Q: (r_π, g_m)}`` o ``{M: g_m}``;
    ``prueba``: nodo donde se mide la resistencia de salida (fuente de 1 V)."""
    c = Circuit(f"cce-{modo}")
    refs: dict[str, str] = {}
    cuenta = {"R": 0, "V": 0, "F": 0, "G": 0, "I": 0}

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
            # en gran señal la excitación es una corriente: con V_BE,on fija una tensión en la
            # base formaría un lazo de fuentes de tensión; la recta solo depende de la salida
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
            if modo != "ps":
                raise EntradaInvalida(f"{n}: el MOS solo entra en pequeña señal")
            _t, _n, g, d, s = e
            c.add(Component(ref("G", "gm·" + n), "G", _qv(ps[n], "S"), {"+": s, "-": d},
                            {"cp": g, "cn": s}))
        else:
            raise EntradaInvalida(f"elemento {t!r} desconocido")
    if prueba is not None:
        c.add(Component(ref("V", "prueba"), "V", _qv(1, "V"), {"+": prueba, "-": "0"}))
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    return Sol(resolver_dc(c).solucion, refs, elems)


def punto_de_trabajo(elems, vcesat=None) -> Sol:
    """El punto Q con el modelo de la asignatura; comprueba la región activa de cada BJT."""
    s = resuelve(elems, "dc")
    for n, e in s._q.items():
        if s.ib(n) <= 0:
            raise EntradaInvalida(f"{n}: I_B ≤ 0, no está en activa (corte)")
        if vcesat is not None and s.vce(n) <= F(vcesat):
            raise EntradaInvalida(f"{n}: V_CE ≤ V_CE,sat, no está en activa (saturación)")
    return s


def parametros_hibrido(elems, q_sol: Sol, vt=VT_ASIGNATURA) -> dict:
    """``{Q: (r_π, g_m)}`` desde el punto de trabajo: ``g_m = I_C/V_T`` y ``r_π = β/g_m``."""
    out = {}
    for n, e in q_sol._q.items():
        gm = q_sol.ic(n) / F(vt)
        out[n] = (F(e[5]) / gm, gm)
    return out


class PequenaSenal:
    """Ganancias, R_in y R_out a frecuencia media (señal de 1 V en la fuente ``S``)."""

    def __init__(self, elems, ps):
        self.elems, self.ps = elems, ps
        self.sol = resuelve(elems, "ps", ps=ps)
        self._senal = next(e[1] for e in elems if e[0] == "S")

    def v(self, nodo: str) -> F:
        """Ganancia de tensión hasta ``nodo`` (la señal vale 1 V)."""
        return self.sol.v[nodo]

    def r_entrada(self) -> F:
        """Resistencia que ve la fuente de señal: ``v_s/i_s``."""
        return -1 / self.sol.i(self._senal)

    def ganancia(self, salida: str, entrada: str) -> F:
        """``v(salida)/v(entrada)``: p. ej. G_V = Δv_o/Δv_i cuando la señal entra por una R_S."""
        return self.sol.v[salida] / self.sol.v[entrada]

    def r_vista(self, nodo: str, elemento: str) -> F:
        """Resistencia vista desde ``nodo`` hacia dentro, con la corriente que entra por ``elemento``
        (la R de la fuente que alimenta ese nodo): ``v(nodo)/i(elemento)``."""
        return self.sol.v[nodo] / self.sol.i(elemento)

    def r_salida(self, nodo: str, quitar=()) -> F:
        """Resistencia vista desde ``nodo`` con la señal anulada (y sin ``quitar``, p. ej. la carga)."""
        return -1 / resuelve(self.elems, "ps", ps=self.ps, quitar=tuple(quitar), prueba=nodo).i("prueba")


def pequena_senal(elems, ps=None, vt=VT_ASIGNATURA) -> PequenaSenal:
    if ps is None:
        ps = parametros_hibrido(elems, punto_de_trabajo(elems), vt)
    return PequenaSenal(elems, ps)


def pilas_de(elems, q_sol: Sol) -> dict:
    return {e[1]: q_sol.v[e[2]] - q_sol.v[e[3]] for e in elems if e[0] == "C"}


def margenes(elems, q_: str, salida: str, vcesat, carga: str | None = None, ganancia=None) -> dict:
    """Márgenes dinámicos en gran señal: ``Δv_o``, ``Δi_c`` (y ``Δi_o`` si hay carga) hasta corte
    y hasta saturación, el margen ``MD`` y qué limita. Comprobado resolviendo **en** cada extremo."""
    sq = resuelve(elems, "dc")
    pil = pilas_de(elems, sq)
    s0 = resuelve(elems, "gran", vs=0, pilas=pil)
    s1 = resuelve(elems, "gran", vs=1, pilas=pil)
    ic0, dic = s0.ic(q_), s1.ic(q_) - s0.ic(q_)
    vce0, dvce = s0.vce(q_), s1.vce(q_) - s0.vce(q_)
    vo0, dvo = s0.v[salida], s1.v[salida] - s0.v[salida]
    if abs(ic0 - sq.ic(q_)) > abs(sq.ic(q_)) / 10 ** 20 or dic == 0:
        raise EntradaInvalida("la red de gran señal no reproduce el punto Q (¿la salida no depende de la señal?)")
    vs_corte = -ic0 / dic
    vs_sat = (F(vcesat) - vce0) / dvce
    for x, que, val in ((vs_corte, "ic", 0), (vs_sat, "vce", F(vcesat))):
        sx = resuelve(elems, "gran", vs=x, pilas=pil)
        got = sx.ic(q_) if que == "ic" else sx.vce(q_)
        if abs(got - val) > F(1, 10 ** 18):
            raise EntradaInvalida(f"comprobación del margen: {que} = {got} en el extremo, no {val}")
    r = {"corte": {"dic": abs(dic * vs_corte), "dvo": abs(dvo * vs_corte)},
         "sat": {"dic": abs(dic * vs_sat), "dvo": abs(dvo * vs_sat)}}
    if carga is not None:
        R = next(e[4] for e in elems if e[1] == carga)
        for k_ in ("corte", "sat"):
            r[k_]["dio"] = r[k_]["dvo"] / F(R)
    r["MD"] = min(r["corte"]["dvo"], r["sat"]["dvo"])
    r["limita"] = "corte" if r["corte"]["dvo"] <= r["sat"]["dvo"] else "sat"
    if ganancia is not None:                  # amplitud máxima de entrada sin recortar: MD/|G_V|
        r["vi_max"] = r["MD"] / abs(F(ganancia))
    return r


__all__ = ["PequenaSenal", "Sol", "VT_ASIGNATURA", "dec", "margenes", "parametros_hibrido",
           "pequena_senal", "pilas_de", "punto_de_trabajo", "resuelve"]
