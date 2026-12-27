# SPDX-License-Identifier: MIT
"""Diodos y BJT a tramos en el mismo circuito, con estados comprobados (2026-12-08).

Amplía ``tramos`` (que solo admite diodos) al modelo a tramos del BJT que usan los
enunciados de Dispositivos Electrónicos: ``V_BE,on``, ``β`` y ``V_CE,sat`` (sin ``I_s``
ni Ebers-Moll). Cada BJT tiene tres estados:

* ``CORTE``: sin corrientes; exige ``V_BE ≤ V_BE,on`` y ``V_BC ≤ V_BC,on``;
* ``ACTIVA``: ``V_BE = V_BE,on`` e ``I_C = β·I_B``; exige ``I_B ≥ 0`` y ``V_CE ≥ V_CE,sat``;
* ``SATURACION``: ``V_BE = V_BE,sat`` y ``V_CE = V_CE,sat``; exige ``I_B ≥ 0``,
  ``I_C ≥ 0`` e ``I_C ≤ β·I_B``.

Activa inversa (2026-12-10), solo si el modelo trae ``beta_r`` (β inversa): un cuarto
estado ``INVERSA`` con ``V_BC = V_BC,on`` e ``I_E = −β_R·I_B`` (entra por el emisor), es
decir ``I_C = −(β_R + 1)·I_B``; exige ``I_B ≥ 0`` y ``V_BE ≤ V_BE,sat``. Para que las
regiones encajen, con ``beta_r`` la saturación admite también la saturación inversa:
``I_C ≥ −(β_R + 1)·I_B`` en vez de ``I_C ≥ 0``. ``V_BC,on`` es el mismo umbral que usa el
corte (por defecto ``V_BE,sat − V_CE,sat``, la tensión colector-base en saturación).

Para el PNP las mismas relaciones con ``V_EB``, ``V_EC`` y las corrientes que salen de
base y colector. ``V_BE,sat`` vale ``V_BE,on`` si no se da, y ``V_BC,on`` vale
``V_BE,sat − V_CE,sat`` (la tensión de la unión colector-base en saturación) si no se
da. Sin ``beta_r`` la activa inversa no se modela: si el circuito la necesita, ningún
estado cuadra y se dice (``ModeloInconsistente``), no se muestra un estado violado.

Los diodos usan ``tramos.ModeloDiodo`` (ideal, Vγ, Vγ+Rs y Zener) con las mismas
condiciones que ``tramos``.

Método: se enumeran **todas** las combinaciones de estados (el número de estados
consistentes es exacto: biestabilidad o frontera se avisan), cada una se resuelve como
circuito lineal con el MNA exacto de CI-1 (``resolver_dc``, en ``Fraction``) y sus
condiciones se comprueban con los números. Un elemento apagado cuyo borne queda
flotando se comprueba por el Thevenin de su puerto (como ``tramos`` con todos los
diodos apagados); si ni así hay tensión que mirar, el estado queda REFUTADO por no
confirmable (nunca se da por bueno sin comprobar).

MOS en el mismo circuito (2026-12-08): un ``M`` con parámetros de nivel 1 en el propio
circuito (``Kp``, ``Vto`` con signo: ``Vto ≤ 0`` es de vaciamiento) no se enumera. Pasa tal
cual al equivalente de cada estado de diodos y BJT, que entonces se resuelve con el OP no
lineal de CI-6 (``simulacion.corre(…, Analisis("OP"))``: Newton con rescates y verificación
KCL y de balance) en vez de con el MNA exacto. Diferencias honestas de ese camino:

* los números salen en ``Decimal`` (50 cifras) y no son exactos. Una holgura cuenta como
  negativa solo si baja de ``−TOLERANCIA_NO_LINEAL`` (1e-15, en V o A); entre ±1e-15 el
  estado vale y queda anotado como frontera;
* de cada estado de diodos y BJT se toma la solución que da el OP; si el OP informa de más
  de una (``n_soluciones``), se suman a ``alternativas``. Las regiones del MOS no se
  enumeran: un circuito MOS biestable puede tener soluciones que el OP no encuentra;
* un estado cuyo equivalente no se puede resolver (Newton no converge ni con rescates)
  no se da por refutado ni por bueno: se cuenta en ``sin_resolver`` y se anota en la traza;
* la característica de transferencia (``caracteristica_bjt``) con MOS ya no es afín por
  tramos y se rechaza, salvo que los MOS se puedan apartar sin cambiar el resto (2026-12-09,
  ``_aparta_mos``: sus D/S/B solo tocan masa, nodos fijados por una fuente ideal a masa o
  nodos propios, y la salida no es uno de ellos). Entonces se calcula sin ellos, exacta, y
  cada tramo se contrasta además con el circuito completo (OP no lineal, tolerancia 1e-15).
* ``tabla_verdad`` (2026-12-09): tabla de verdad de una puerta y nombre de su función;
  ``intervalos_regiones``: intervalos de la entrada con unas regiones de MOS o estados, por
  muestreo y bisección (numérico, no exhaustivo; corchetes declarados).

Límites: modelo lineal por tramos de la asignatura (sin ``I_s``, sin efecto Early, sin
temperatura); sin JFET ni op-amp en el mismo circuito; MOS solo de nivel 1; tope de 6 561
combinaciones (por ejemplo, 8 BJT) porque la enumeración es exhaustiva.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.bjt_asignatura import _qv
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Hipotesis, Traza
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo, ModeloInconsistente, _estados_de, _medio_libre, _nuevo_ref, _qty,
)

TOPE_COMBINACIONES = 6561
#: holgura mínima (V o A) por debajo de la cual un estado resuelto con el OP no lineal (MOS)
#: se refuta; entre ±este valor se acepta como frontera
TOLERANCIA_NO_LINEAL = Fraction(1, 10**15)
ESTADOS_BJT = ("CORTE", "ACTIVA", "SATURACION")
ESTADOS_BJT_CON_INVERSA = ESTADOS_BJT + ("INVERSA",)
ESTADOS_MOS_TRAMOS = ("CORTE", "CONDUCCION")
ESTADOS_OPAMP_SAT = ("LINEAL", "SAT_POS", "SAT_NEG")


@dataclass(frozen=True)
class ModeloMOSFETTramos:
    """Modelo lineal por tramos exacto (en ``Fraction``) de un MOSFET interruptor/canal:
    - ``CORTE``: canal abierto; exige ``V_GS ≤ V_th`` (NMOS) o ``V_SG ≤ |V_th|`` (PMOS).
    - ``CONDUCCION``: resistencia ``R_DS,on`` entre D y S; exige ``V_GS ≥ V_th`` (NMOS) o ``V_SG ≥ |V_th|`` (PMOS).
    """

    ref: str
    vth: Fraction
    rds_on: Fraction
    polaridad: str = "NMOS"

    def __post_init__(self):
        if self.polaridad not in ("NMOS", "PMOS"):
            raise EntradaInvalida(f"{self.ref}: polaridad {self.polaridad!r}; es NMOS o PMOS")
        if Fraction(self.rds_on) <= 0:
            raise EntradaInvalida(f"{self.ref}: R_DS,on debe ser > 0")


@dataclass(frozen=True)
class ModeloOpAmpSaturacion:
    """Modelo lineal por tramos exacto (en ``Fraction``) de un op-amp con saturación de salida:
    - ``LINEAL``: op-amp ideal ``O``; exige ``V_sat_neg ≤ V_out ≤ V_sat_pos``.
    - ``SAT_POS``: salida fijada a ``V_sat_pos``; exige ``V_+ ≥ V_-``.
    - ``SAT_NEG``: salida fijada a ``V_sat_neg``; exige ``V_+ ≤ V_-``.
    """

    ref: str
    v_sat_pos: Fraction
    v_sat_neg: Fraction

    def __post_init__(self):
        if Fraction(self.v_sat_pos) <= Fraction(self.v_sat_neg):
            raise EntradaInvalida(f"{self.ref}: V_sat_pos debe ser mayor que V_sat_neg")


def estados_bjt(mod) -> tuple:
    """Los estados que se enumeran para un BJT: con ``beta_r``, también ``INVERSA``."""
    return ESTADOS_BJT if getattr(mod, "beta_r", None) is None else ESTADOS_BJT_CON_INVERSA


@dataclass(frozen=True)
class ModeloBJTTramos:
    """El modelo a tramos de un BJT (el de los enunciados: sin ``I_s``)."""

    ref: str
    beta: Fraction
    vbe_on: Fraction = Fraction(7, 10)
    vce_sat: Fraction = Fraction(2, 10)
    polaridad: str = "NPN"
    vbe_sat: Fraction | None = None
    vbc_on: Fraction | None = None
    #: β inversa; si se da, se enumera también la activa inversa (``INVERSA``)
    beta_r: Fraction | None = None
    #: resistencia de salida por efecto Early en activa (r_o = V_A / I_C0, Ω); None = Early infinito
    ro: Fraction | None = None

    def __post_init__(self):
        if self.polaridad not in ("NPN", "PNP"):
            raise EntradaInvalida(f"{self.ref}: polaridad {self.polaridad!r}; es NPN o PNP")
        if Fraction(self.beta) <= 0:
            raise EntradaInvalida(f"{self.ref}: β debe ser > 0")
        if Fraction(self.vbe_on) < 0 or Fraction(self.vce_sat) < 0:
            raise EntradaInvalida(f"{self.ref}: V_BE,on y V_CE,sat no son negativas")
        if self.vbe_sat is not None and Fraction(self.vbe_sat) < 0:
            raise EntradaInvalida(f"{self.ref}: V_BE,sat no es negativa")
        if self.beta_r is not None and Fraction(self.beta_r) <= 0:
            raise EntradaInvalida(f"{self.ref}: β_R debe ser > 0")
        if self.ro is not None and Fraction(self.ro) <= 0:
            raise EntradaInvalida(f"{self.ref}: r_o debe ser > 0")

    @property
    def vbe_s(self) -> Fraction:
        return Fraction(self.vbe_on if self.vbe_sat is None else self.vbe_sat)

    @property
    def vbc_umbral(self) -> Fraction:
        return Fraction(self.vbc_on) if self.vbc_on is not None else self.vbe_s - Fraction(self.vce_sat)


@dataclass
class LecturaBJT:
    """Lo que se lee de un BJT en el estado confirmado (convención de la polaridad:
    en el PNP, ``vbe`` es ``V_EB``, ``vce`` es ``V_EC`` y las corrientes salen)."""

    estado: str
    ib: Fraction
    ic: Fraction
    vbe: Fraction | None
    vce: Fraction | None


@dataclass
class SolucionTramosBJT:
    estados: dict = field(default_factory=dict)       # ref -> estado
    tensiones: dict = field(default_factory=dict)     # nodo -> Fraction (las definidas)
    bjt: dict = field(default_factory=dict)           # ref -> LecturaBJT
    diodos: dict = field(default_factory=dict)        # ref -> corriente A→K (Fraction)
    refutados: tuple = ()
    alternativas: int = 0
    traza: Traza = field(default_factory=Traza)
    #: corriente de cada R, V e I del circuito original (R: del pin 1 al 2; V e I: de + a −
    #: por dentro del elemento)
    corrientes: dict = field(default_factory=dict)
    #: pines de cada elemento del circuito original
    pines: dict = field(default_factory=dict)
    #: valor de cada fuente independiente de tensión
    valores_v: dict = field(default_factory=dict)
    #: MOS (nivel 1) del circuito: ref -> {"region", "id", "vgs", "vds", "p"} del OP
    mos: dict = field(default_factory=dict)
    #: estados cuyo equivalente no se pudo resolver (solo con MOS: Newton sin convergencia)
    sin_resolver: tuple = ()
    #: True si el estado se resolvió con el OP no lineal (hay MOS): números no exactos
    no_lineal: bool = False
    #: tensiones de nodo de los otros estados también consistentes (los que cuenta
    #: ``alternativas`` salvo las soluciones de más del OP no lineal, que no se guardan)
    otras_tensiones: tuple = ()
    #: los otros estados también consistentes, en el orden de ``otras_tensiones``, y el
    #: ``reparto_indeterminado`` de cada uno (``{}`` si sus corrientes quedan fijadas)
    otros_estados: tuple = ()
    otros_repartos: tuple = ()
    #: con un lazo de fuentes compatible (p. ej. dos BJT saturados en paralelo) las tensiones
    #: quedan fijadas pero el reparto no: ``{"Q1.C": (mín, máx), ...}`` en A, ``None`` = sin
    #: cota; esas corrientes no se dan como número (``corriente`` lo rechaza)
    reparto_indeterminado: dict = field(default_factory=dict)

    def v(self, nodo: str) -> Fraction:
        if nodo in ("0", "gnd", "GND"):
            return Fraction(0)
        if nodo not in self.tensiones:
            raise KeyError(f"la tensión de {nodo} no está definida en el estado {self.estados}")
        return self.tensiones[nodo]

    def corriente(self, ref: str) -> Fraction:
        """Corriente de una R (pin 1→2), de una fuente (+→− por dentro), de un diodo
        (A→K), o de colector/base de un BJT: ``"Q1.C"``, ``"Q1.B"``."""
        r = ref.upper()
        if r in self.reparto_indeterminado or (r.endswith(".E") and (
                r[:-2] + ".C" in self.reparto_indeterminado
                or r[:-2] + ".B" in self.reparto_indeterminado)):
            mn, mx = self.reparto_indeterminado.get(r, (None, None))
            raise ModeloInconsistente(
                f"la corriente de {ref} no está determinada: el lazo de fuentes deja libre el "
                f"reparto (intervalo {mn} … {mx}; ver reparto_indeterminado)", ())
        if "." in r:
            q, terminal = r.split(".", 1)
            lec = self.bjt[q]
            if terminal == "C":
                return lec.ic
            if terminal == "B":
                return lec.ib
            if terminal == "E":
                return lec.ic + lec.ib
            raise KeyError(f"terminal {terminal!r} de {q}: son B, C o E")
        if r in self.diodos:
            return self.diodos[r]
        if r in self.mos:
            return self.mos[r]["id"]
        if r not in self.corrientes:
            raise KeyError(f"sin corriente de {ref}")
        return self.corrientes[r]

    def tension_elemento(self, ref: str) -> Fraction:
        """V(pin 1)−V(pin 2) de una R, V(+)−V(−) de una fuente, V(A)−V(K) de un diodo."""
        p = self.pines[ref.upper()]
        a, b = (p["1"], p["2"]) if "1" in p else ((p["+"], p["-"]) if "+" in p else (p["A"], p["K"]))
        return self.v(a) - self.v(b)

    def potencia_entregada(self, ref: str) -> Fraction:
        """Potencia que entrega una fuente de tensión independiente: −V·i(+→−)."""
        r = ref.upper()
        if r not in self.valores_v:
            raise KeyError(f"{ref} no es una fuente de tensión independiente")
        return -self.valores_v[r] * self.corrientes[r]

    def corriente_entregada(self, ref: str) -> Fraction:
        """Corriente que sale por el borne + de una fuente de tensión independiente."""
        r = ref.upper()
        if r not in self.valores_v:
            raise KeyError(f"{ref} no es una fuente de tensión independiente")
        return -self.corrientes[r]

    def potencia_absorbida(self, ref: str) -> Fraction:
        """Potencia que absorbe una R, un diodo, un MOS (I_D·V_DS) o un BJT
        (V_BE·I_B + V_CE·I_C)."""
        r = ref.upper()
        if r in self.mos:
            return self.mos[r]["p"]
        if r in self.bjt:
            lec = self.bjt[r]
            if lec.estado == "CORTE":
                return Fraction(0)
            self.corriente(r + ".E")       # rechaza si el reparto del lazo no la fija
            return lec.vbe * lec.ib + lec.vce * lec.ic
        return self.tension_elemento(r) * self.corriente(r)

    def balance_potencias(self) -> "BalancePotencias":
        """Potencia absorbida por cada elemento del circuito (R, fuentes V e I, diodos, BJT y
        MOS), la consumida y la aportada en total, y qué elementos aportan o consumen. Con
        el OP no lineal (MOS) los números no son exactos: un elemento con |p| ≤ 1e-15 W no
        cuenta como que aporte ni que consuma."""
        tol = TOLERANCIA_NO_LINEAL if self.no_lineal else Fraction(0)
        pe = {}
        for r, pines in sorted(self.pines.items()):
            if r in self.bjt or r in self.mos or r in self.diodos or r in self.corrientes:
                pe[r] = self.potencia_absorbida(r)
        aportan = tuple(r for r, p in pe.items() if p < -tol)
        consumen = tuple(r for r, p in pe.items() if p > tol)
        return BalancePotencias(consumida=sum((pe[r] for r in consumen), Fraction(0)),
                                aportada=sum((-pe[r] for r in aportan), Fraction(0)),
                                aportan=aportan, consumen=consumen, por_elemento=pe)


@dataclass(frozen=True)
class BalancePotencias:
    """Balance de potencias del circuito resuelto (convenio de elemento pasivo)."""

    #: potencia que consumen los elementos que absorben (Σ de las absorbidas > 0)
    consumida: Fraction
    #: potencia que aportan los elementos que entregan (Σ de −absorbida, si absorbida < 0)
    aportada: Fraction
    #: refs que aportan potencia y refs que la consumen, en orden alfabético
    aportan: tuple
    consumen: tuple
    #: potencia absorbida por cada elemento
    por_elemento: dict


def _signo(mod: ModeloBJTTramos) -> int:
    return 1 if mod.polaridad == "NPN" else -1


def _equivalente(circuito: Circuit, diodos: dict, bjts: dict, estado: dict,
                 mos_tramos: dict | None = None, opamps: dict | None = None):
    """El circuito lineal del estado y las fuentes sustitutas de cada elemento."""
    mos_tramos = mos_tramos or {}
    opamps = opamps or {}
    etiqueta = ",".join(f"{r}={e}" for r, e in sorted(estado.items()))
    copia = Circuit(f"{circuito.name} [{etiqueta}]")
    usados = {c.ref.upper() for c in circuito.components}
    sust: dict[str, dict] = {}
    for c in circuito.components:
        r = c.ref.upper()
        if r in diodos:
            mod, e = diodos[r], estado[r]
            if e == "OFF":
                continue
            a, k = c.pins["A"], c.pins["K"]
            if e == "BRK":
                pos, neg, valor = k, a, mod.vz
            elif mod.kind == "IDEAL":
                pos, neg, valor = a, k, Fraction(0)
            else:
                pos, neg, valor = a, k, mod.vgamma
            v = _nuevo_ref(usados, "V")
            if mod.rs:
                medio = _medio_libre(set(copia.nets) | {a, k}, r)
                copia.add(Component(v, "V", _qty(valor, "V"), {"+": pos, "-": medio}))
                copia.add(Component(_nuevo_ref(usados, "R"), "R", _qty(mod.rs, "ohm"),
                                    {"1": medio, "2": neg}))
            else:
                copia.add(Component(v, "V", _qty(valor, "V"), {"+": pos, "-": neg}))
            sust[r] = {"v": v}
            continue
        if r in bjts:
            mod, e = bjts[r], estado[r]
            if e == "CORTE":
                continue
            b, col, em = c.pins["B"], c.pins["C"], c.pins["E"]
            npn = mod.polaridad == "NPN"
            vb = _nuevo_ref(usados, "V")
            if e == "INVERSA":
                # la unión de colector conduce: la sustituta va + en B (NPN) o en C (PNP) y
                # su corriente +→− es la de base; I_E = −β_R·I_B, que por dentro va de E a C
                copia.add(Component(vb, "V", _qty(mod.vbc_umbral, "V"),
                                    {"+": b, "-": col} if npn else {"+": col, "-": b}))
                f = _nuevo_ref(usados, "F")
                copia.add(Component(f, "F", _qv(Fraction(mod.beta_r), ""),
                                    {"+": col, "-": em} if npn else {"+": em, "-": col},
                                    {"control_ref": vb}))
                sust[r] = {"vb": vb, "f": f}
                continue
            vbe = Fraction(mod.vbe_on) if e == "ACTIVA" else mod.vbe_s
            # la sustituta de la unión de emisor va + en B (NPN) o en E (PNP):
            # su corriente +→− es la de base en el sentido de la polaridad
            copia.add(Component(vb, "V", _qty(vbe, "V"),
                                {"+": b, "-": em} if npn else {"+": em, "-": b}))
            entrada = {"vb": vb}
            if e == "ACTIVA":
                # I_C = β·I_B (+ V_CE / r_o si se declara efecto Early): fuente controlada
                # por la corriente de la sustituta de base (mismo estampado que bjt_asignatura)
                f = _nuevo_ref(usados, "F")
                copia.add(Component(f, "F", _qv(Fraction(mod.beta), ""),
                                    {"+": em, "-": col} if npn else {"+": col, "-": em},
                                    {"control_ref": vb}))
                entrada["f"] = f
                if mod.ro is not None:
                    r_early = _nuevo_ref(usados, "R")
                    copia.add(Component(r_early, "R", _qty(Fraction(mod.ro), "ohm"),
                                        {"1": col, "2": em}))
                    entrada["ro"] = r_early
            else:
                vc = _nuevo_ref(usados, "V")
                copia.add(Component(vc, "V", _qty(Fraction(mod.vce_sat), "V"),
                                    {"+": col, "-": em} if npn else {"+": em, "-": col}))
                entrada["vc"] = vc
            sust[r] = entrada
            continue
        if r in mos_tramos:
            mod, e = mos_tramos[r], estado[r]
            if e == "CORTE":
                continue
            r_on = _nuevo_ref(usados, "R")
            copia.add(Component(r_on, "R", _qty(Fraction(mod.rds_on), "ohm"),
                                {"1": c.pins["D"], "2": c.pins["S"]}))
            sust[r] = {"rds": r_on}
            continue
        if r in opamps:
            mod, e = opamps[r], estado[r]
            if e == "LINEAL":
                copia.add(c)
                sust[r] = {}
            else:
                v_sat = Fraction(mod.v_sat_pos) if e == "SAT_POS" else Fraction(mod.v_sat_neg)
                vs = _nuevo_ref(usados, "V")
                out_pin = c.pins.get("out") or c.pins.get("OUT") or c.pins.get("o")
                copia.add(Component(vs, "V", _qty(v_sat, "V"), {"+": out_pin, "-": "0"}))
                sust[r] = {"vs": vs}
            continue
        copia.add(c)
    copia.nets.update(circuito.nets)
    return copia, sust


def _vth_puerto(equiv: Circuit, p: str, n: str) -> Fraction | None:
    """Tensión p−n del puerto en el equivalente (Thevenin): sirve cuando el borne flota
    para el MNA del circuito entero. ``None`` si tampoco hay equivalente."""
    from academic_core.domain.circuits.thevenin import TheveninPort, analyze_thevenin
    from academic_core.domain.circuits.thevenin.result import EquivalentStatus
    try:
        res = analyze_thevenin(equiv, TheveninPort(p, n))
    except Exception:
        return None
    if res.status not in (EquivalentStatus.SOLVED, EquivalentStatus.VERIFIED):
        return None
    return res._v_th_exact


def _tension(t: dict, equiv: Circuit, p: str, n: str) -> Fraction | None:
    tp = Fraction(0) if p in ("0",) else t.get(p)
    tn = Fraction(0) if n in ("0",) else t.get(n)
    if tp is not None and tn is not None:
        return tp - tn
    return _vth_puerto(equiv, p, n)


def _holguras(circuito, diodos, bjts, estado, equiv, sust, t, i,
              mos_tramos: dict | None = None, opamps: dict | None = None) -> list:
    """Las condiciones del estado como holguras que deben ser ≥ 0:
    ``[(elemento, descripción, valor o None si no se puede mirar), ...]``.
    En un circuito lineal por tramos cada holgura es afín en la excitación."""
    mos_tramos = mos_tramos or {}
    opamps = opamps or {}
    comps = {c.ref.upper(): c for c in circuito.components}
    h = []
    for r, mod in diodos.items():
        c, e = comps[r], estado[r]
        if e == "ON":
            h.append((r, "i(A→K)", i.get(sust[r]["v"])))
        elif e == "BRK":
            h.append((r, "i(K→A)", i.get(sust[r]["v"])))
        else:
            v = _tension(t, equiv, c.pins["A"], c.pins["K"])
            vg = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
            h.append((r, f"Vγ − V(A)+V(K)", None if v is None else vg - v))
            if mod.kind == "ZENER":
                h.append((r, "V(A)−V(K) + Vz", None if v is None else v + mod.vz))
    for r, mod in bjts.items():
        c, e, s = comps[r], estado[r], _signo(mod)
        b, col, em = c.pins["B"], c.pins["C"], c.pins["E"]
        if e == "CORTE":
            vbe = _tension(t, equiv, b, em)
            vbc = _tension(t, equiv, b, col)
            h.append((r, "V_BE,on − V_BE", None if vbe is None else Fraction(mod.vbe_on) - s * vbe))
            h.append((r, "V_BC,on − V_BC", None if vbc is None else mod.vbc_umbral - s * vbc))
            continue
        ib = i.get(sust[r]["vb"])
        h.append((r, "I_B", ib))
        if e == "INVERSA":
            vbe = _tension(t, equiv, b, em)
            h.append((r, "V_BE,sat − V_BE", None if vbe is None else mod.vbe_s - s * vbe))
            continue
        if e == "ACTIVA":
            vce = _tension(t, equiv, col, em)
            h.append((r, "V_CE − V_CE,sat", None if vce is None else s * vce - Fraction(mod.vce_sat)))
        else:
            ic = i.get(sust[r]["vc"])
            if mod.beta_r is None:
                h.append((r, "I_C", ic))
            else:
                h.append((r, "I_C + (β_R + 1)·I_B",
                          None if (ic is None or ib is None)
                          else ic + (Fraction(mod.beta_r) + 1) * ib))
            h.append((r, "β·I_B − I_C",
                      None if (ic is None or ib is None) else Fraction(mod.beta) * ib - ic))
    for r, mod in mos_tramos.items():
        c, e = comps[r], estado[r]
        s = Fraction(1) if mod.polaridad == "NMOS" else Fraction(-1)
        vgs = _tension(t, equiv, c.pins["G"], c.pins["S"])
        vth_eff = Fraction(mod.vth) if mod.polaridad == "NMOS" else abs(Fraction(mod.vth))
        if e == "CORTE":
            h.append((r, "V_th − V_GS", None if vgs is None else vth_eff - s * vgs))
        else:
            h.append((r, "V_GS − V_th", None if vgs is None else s * vgs - vth_eff))
    for r, mod in opamps.items():
        c, e = comps[r], estado[r]
        p_pin = c.pins.get("in+") or c.pins.get("+") or c.pins.get("vp")
        n_pin = c.pins.get("in-") or c.pins.get("-") or c.pins.get("vn")
        out_pin = c.pins.get("out") or c.pins.get("OUT") or c.pins.get("o")
        if e == "LINEAL":
            vo = _tension(t, equiv, out_pin, "0")
            h.append((r, "V_sat+ − V_out", None if vo is None else Fraction(mod.v_sat_pos) - vo))
            h.append((r, "V_out − V_sat−", None if vo is None else vo - Fraction(mod.v_sat_neg)))
        elif e == "SAT_POS":
            vdiff = _tension(t, equiv, p_pin, n_pin)
            h.append((r, "V_+ − V_-", vdiff))
        else:
            vdiff = _tension(t, equiv, n_pin, p_pin)
            h.append((r, "V_- − V_+", vdiff))
    return h


def _comprueba(circuito, diodos, bjts, estado, equiv, sust, t, i, tol=Fraction(0),
               mos_tramos: dict | None = None, opamps: dict | None = None):
    """Condiciones de cada elemento con la solución del equivalente (``tol`` > 0 solo
    con el OP no lineal, que no es exacto)."""
    for r, desc, val in _holguras(circuito, diodos, bjts, estado, equiv, sust, t, i, mos_tramos, opamps):
        if val is None:
            return False, f"{r} {estado[r]}: {desc} no se puede mirar (no confirmable)"
        if val < -tol:
            return False, f"{r} {estado[r]} con {desc} = {val} < 0"
    return True, ""


def _mos_de(circuito: Circuit, excluir: set | None = None) -> list:
    """Los MOS (nivel 1) y JFET del circuito; pasan al OP no lineal en cada estado a tramos."""
    from academic_core.domain.circuits.mna.jfet import extract_jfet_params
    from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
    excluir = excluir or set()
    out = []
    for c in circuito.components:
        if c.ref.upper() in excluir:
            continue
        t = c.type.upper()
        if t == "M":
            try:
                p = extract_mosfet_params(c)
            except Exception as exc:
                raise EntradaInvalida(f"{c.ref}: MOS sin parámetros de nivel 1 válidos ({exc})")
            if p.model != "L1":
                raise EntradaInvalida(f"{c.ref}: solo MOS de nivel 1 (no {p.model})")
            out.append(c.ref.upper())
        elif t == "J":
            try:
                extract_jfet_params(c)
            except Exception as exc:
                raise EntradaInvalida(f"{c.ref}: JFET sin parámetros válidos ({exc})")
            out.append(c.ref.upper())
    return out


def _lazo_de_fuentes(equiv: Circuit) -> str | None:
    """Un lazo formado solo por fuentes de tensión (p. ej. dos diodos en paralelo ON): KVL
    contradictoria o reparto de corriente indeterminado. El MNA lineal lo rechaza por
    singular; el camino no lineal lo detecta aquí, por la estructura, antes de Newton."""
    padre: dict = {}

    def raiz(n):
        n = "0" if n in ("0", "gnd", "GND") else n
        padre.setdefault(n, n)
        while padre[n] != n:
            padre[n] = padre[padre[n]]
            n = padre[n]
        return n
    for c in equiv.components:
        if c.type.upper() != "V":
            continue
        a, b = raiz(c.pins["+"]), raiz(c.pins["-"])
        if a == b:
            return c.ref
        padre[a] = b
    return None


def _fuentes_que_cierran_lazo(equiv: Circuit) -> list:
    """Las fuentes de tensión que cierran un lazo formado solo por fuentes de tensión
    (bosque de expansión por unión-búsqueda, en el orden del circuito)."""
    padre: dict = {}

    def raiz(n):
        n = "0" if n in ("0", "gnd", "GND") else n
        padre.setdefault(n, n)
        while padre[n] != n:
            padre[n] = padre[padre[n]]
            n = padre[n]
        return n
    out = []
    for c in equiv.components:
        if c.type.upper() != "V":
            continue
        a, b = raiz(c.pins["+"]), raiz(c.pins["-"])
        if a == b:
            out.append(c)
        else:
            padre[a] = b
    return out


class _LazoContradictorio(Exception):
    """La KVL del lazo de fuentes no cuadra: el estado se refuta."""


#: tope de corrientes libres (lazos de fuentes) que se tratan por eliminación de
#: Fourier–Motzkin; con más, el estado queda sin resolver
TOPE_LAZOS = 4
#: tope de desigualdades durante la eliminación (crece de forma cuadrática por variable)
TOPE_DESIGUALDADES = 20000


def _resuelve_con_lazo(equiv: Circuit):
    """Equivalente con lazos de fuentes de tensión **compatibles** (p. ej. dos V_CE,sat en
    paralelo, o tres diodos iguales ON): las tensiones quedan fijadas pero el reparto de
    corriente por los lazos no.

    Se quitan las fuentes que cierran lazos y se resuelve el resto (MNA exacto); la KVL de
    cada una se comprueba exacta con esas tensiones. La corriente de cada una es una
    incógnita libre ``x_j``: se sustituye por una fuente de corriente de 1 A (+→− por dentro,
    el sentido de la corriente de una fuente de tensión; el signo de esta convención lo fija
    un test) y se exige que **ninguna tensión cambie**; entonces cada corriente es
    ``i0 + Σ x_j·Δ_j``. Devuelve ``(t, i0, [Δ_j], [ref_j])`` o ``None`` si no hay lazo.
    Falla cerrado (``ModeloInconsistente``) con más de ``TOPE_LAZOS`` lazos o si una
    corriente libre mueve tensiones (fuentes controladas en el lazo);
    ``_LazoContradictorio`` si la KVL de un lazo no cuadra."""
    cierran = _fuentes_que_cierran_lazo(equiv)
    if not cierran:
        return None
    if len(cierran) > TOPE_LAZOS:
        raise ModeloInconsistente(
            f"{len(cierran)} lazos de fuentes de tensión: el tope del reparto por "
            f"eliminación es {TOPE_LAZOS}", ())
    quitadas = {id(c) for c in cierran}
    resto = [c for c in equiv.components if id(c) not in quitadas]

    def circuito(nombre, extra=()):
        cto = Circuit(equiv.name + nombre)
        for c in (*resto, *extra):
            cto.add(c)
        cto.nets.update(equiv.nets)
        inf = resolver_dc(cto)
        _kcl(cto, inf)
        return ({n: Fraction(v) for n, v in inf.solucion.tensiones.items()},
                {n: Fraction(v) for n, v in inf.solucion.corrientes.items()})
    t0, i0 = circuito(" [sin " + ", ".join(c.ref for c in cierran) + "]")
    v = lambda n: Fraction(0) if n in ("0", "gnd", "GND") else t0[n]
    for k in cierran:
        if v(k.pins["+"]) - v(k.pins["-"]) != Fraction(k.value.value):
            raise _LazoContradictorio(
                f"lazo de fuentes cerrado por {k.ref}: V(+)−V(−) = "
                f"{v(k.pins['+']) - v(k.pins['-'])} ≠ {Fraction(k.value.value)} "
                "(KVL contradictoria)")
    usados = {c.ref.upper() for c in equiv.components}
    deltas, libres = [], []
    for k in cierran:
        iu = _nuevo_ref(usados, "I")
        # convención interna de las fuentes de corriente (``parse_spice`` niega el valor de
        # SPICE): el valor sale por el borne +; −1 A es 1 A de + a − por dentro
        fuente = Component(iu, "I", _qty(Fraction(-1), "A"), {"+": k.pins["+"], "-": k.pins["-"]})
        t1, i1 = circuito(" [" + k.ref + " → 1 A]", (fuente,))
        if t1 != t0:
            raise ModeloInconsistente(
                f"la corriente del lazo de {k.ref} mueve tensiones (fuentes controladas en el "
                "lazo): el reparto no se trata como libre", ())
        d = {n: i1.get(n, Fraction(0)) - i0.get(n, Fraction(0)) for n in set(i0) | set(i1)}
        d.pop(iu, None)
        for otra in cierran:
            d[otra.ref.upper()] = Fraction(1 if otra is k else 0)
        deltas.append(d)
        libres.append(k.ref.upper())
    for k in cierran:
        i0[k.ref.upper()] = Fraction(0)
    return t0, i0, deltas, libres


def _fm_elimina(desig: list, var) -> list:
    """Fourier–Motzkin exacto: ``desig`` es una lista de ``(coef: dict, c)`` con
    ``c + Σ coef[v]·v ≥ 0``; devuelve el sistema sin ``var`` (su proyección)."""
    pos, neg, out = [], [], []
    for co, c in desig:
        a = co.get(var, Fraction(0))
        (pos if a > 0 else neg if a < 0 else out).append((co, c))
    for cp, kp in pos:
        ap = cp[var]
        for cn, kn in neg:
            an = -cn[var]
            co = {}
            for w in set(cp) | set(cn):
                if w == var:
                    continue
                x = an * cp.get(w, Fraction(0)) + ap * cn.get(w, Fraction(0))
                if x:
                    co[w] = x
            out.append((co, an * kp + ap * kn))
            if len(out) > TOPE_DESIGUALDADES:
                raise ModeloInconsistente(
                    f"más de {TOPE_DESIGUALDADES} desigualdades al eliminar: el reparto no "
                    "se trata", ())
    # normaliza (divide por el mayor |coef|) y quita repetidas
    vistas, limpio = set(), []
    for co, c in out:
        m = max((abs(x) for x in co.values()), default=Fraction(1))
        clave = (tuple(sorted((str(w), x / m) for w, x in co.items())), c / m)
        if clave not in vistas:
            vistas.add(clave)
            limpio.append(({w: x / m for w, x in co.items()}, c / m))
    return limpio


def _fm_rango(desig: list, libres: list, objetivo: tuple):
    """Rango exacto ``(mín, máx)`` de ``c0 + Σ d_j·x_j`` (``objetivo = (c0, {x_j: d_j})``)
    sobre el poliedro ``desig`` (factible); ``None`` = sin cota."""
    c0, d = objetivo
    y = ("objetivo",)
    sistema = list(desig)
    sistema.append(({y: Fraction(1), **{x: -a for x, a in d.items()}}, -c0))
    sistema.append(({y: Fraction(-1), **{x: a for x, a in d.items()}}, c0))
    for x in libres:
        sistema = _fm_elimina(sistema, x)
    lo = hi = None
    for co, c in sistema:
        a = co.get(y, Fraction(0))
        if a > 0:
            lo = -c / a if lo is None else max(lo, -c / a)
        elif a < 0:
            hi = -c / a if hi is None else min(hi, -c / a)
    return lo, hi


def _factible(desig: list, libres: list) -> bool:
    sistema = list(desig)
    for x in libres:
        sistema = _fm_elimina(sistema, x)
    return all(c >= 0 for co, c in sistema)


def _reparto(circuito, diodos, bjts, est, equiv, sust, t, i0, deltas, libres):
    """Con lazos compatibles: ``None`` si ningún reparto de las corrientes libres cumple las
    condiciones del estado; si no, ``(i, indet)``: ``i`` con las corrientes que quedan fijadas
    (no dependen de las libres, o su rango es un punto) e ``indet`` con el rango exacto
    ``(mín, máx)`` de cada una de las demás (``None`` = sin cota). Cada holgura del estado es
    afín en las corrientes libres; el rango sale por eliminación de Fourier–Motzkin."""
    claves = set(i0).union(*deltas)
    h0 = _holguras(circuito, diodos, bjts, est, equiv, sust, t, i0)
    if any(a is None for _, _, a in h0):
        return None
    desig = [({}, a) for _, _, a in h0]
    for j, d in enumerate(deltas):
        ij = {n: i0.get(n, Fraction(0)) + d.get(n, Fraction(0)) for n in claves}
        hj = _holguras(circuito, diodos, bjts, est, equiv, sust, t, ij)
        for k, ((_, _, a), (_, _, b)) in enumerate(zip(h0, hj)):
            if b is None:
                return None
            if b != a:
                desig[k][0][libres[j]] = b - a
    if not _factible(desig, libres):
        return None
    nombres = {}
    for r, dd in sust.items():
        for clave, vref in dd.items():
            nombres[vref.upper()] = {"vb": f"{r}.B", "vc": f"{r}.C", "v": r}.get(clave)
    for c in circuito.components:
        if c.type.upper() == "V":
            nombres[c.ref.upper()] = c.ref.upper()
    i, indet = {}, {}
    for n in claves:
        coef = {libres[j]: d[n] for j, d in enumerate(deltas) if d.get(n, Fraction(0))}
        c0 = i0.get(n, Fraction(0))
        if not coef:
            i[n] = c0
            continue
        lo, hi = _fm_rango(desig, libres, (c0, coef))
        if lo is not None and lo == hi:
            i[n] = lo
        elif nombres.get(n) is not None:
            indet[nombres[n]] = (lo, hi)
    return i, indet


def _resuelve_no_lineal(equiv: Circuit):
    """OP no lineal de CI-6 del equivalente: ``(t, i, mos, n_soluciones)`` en Fraction
    (convertidos de Decimal; no exactos)."""
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    r = corre(equiv, Analisis("OP"))
    t = {str(n): Fraction(v) for n, v in r.puntos}
    i = {k.upper(): Fraction(v) for k, v in r.medidas.get("corrientes", {}).items() if ":" not in k}
    mos = {}
    for ref, d in r.medidas.get("dispositivos", {}).items():
        if d.get("tipo") in ("M", "J"):
            mos[ref.upper()] = {"region": d["region"], "id": Fraction(d["Id"]),
                                "vgs": Fraction(d["Vgs"]), "vds": Fraction(d["Vds"]),
                                "p": Fraction(d["P"])}
    return t, i, mos, int(r.medidas.get("n_soluciones", 1))


def _lee(circuito, diodos, bjts, estado, equiv, sust, t, i) -> tuple[dict, dict]:
    comps = {c.ref.upper(): c for c in circuito.components}
    lect_b, lect_d = {}, {}
    for r, mod in bjts.items():
        c, e, s = comps[r], estado[r], _signo(mod)
        b, col, em = c.pins["B"], c.pins["C"], c.pins["E"]
        vbe = _tension(t, equiv, b, em)
        vce = _tension(t, equiv, col, em)
        if e == "CORTE":
            ib = ic = Fraction(0)
        else:
            ib = i.get(sust[r]["vb"])
            if e == "ACTIVA":
                if ib is None:
                    ic = None
                else:
                    ic = Fraction(mod.beta) * ib
                    if mod.ro is not None and vce is not None:
                        ic = ic + (s * vce) / Fraction(mod.ro)
            elif e == "INVERSA":
                ic = None if ib is None else -(Fraction(mod.beta_r) + 1) * ib
            else:
                ic = i.get(sust[r]["vc"])
        lect_b[r] = LecturaBJT(e, ib, ic, None if vbe is None else s * vbe,
                               None if vce is None else s * vce)
    for r in diodos:
        lect_d[r] = i.get(sust[r]["v"]) if r in sust else Fraction(0)
    return lect_b, lect_d


def _kcl(circuito_equiv: Circuit, sol) -> None:
    """Segundo camino del estado confirmado: el informe de CI-1 viene sellado; aquí
    solo se exige que el sello no sea un fallo (``resolver_dc`` ya cruza NODAL↔MNA)."""
    if not sol.sello.ok:
        raise ModeloInconsistente(f"el equivalente no pasa su verificación: {sol.sello}", ())


def solve_piecewise_bjt(circuito: Circuit, modelos: dict, traza: Traza | None = None
                        ) -> SolucionTramosBJT:
    """Resuelve un circuito con diodos (``ModeloDiodo``), BJT (``ModeloBJTTramos``),
    MOSFET a tramos (``ModeloMOSFETTramos``) y op-amp saturables (``ModeloOpAmpSaturacion``):
    enumera todos los estados, comprueba cada uno y devuelve el consistente."""
    traza = Traza() if traza is None else traza
    diodos, bjts, mos_tramos, opamps = {}, {}, {}, {}
    comps = {c.ref.upper(): c for c in circuito.components}
    for r, mod in modelos.items():
        ru = r.upper()
        c = comps.get(ru)
        if c is None:
            raise EntradaInvalida(f"no hay ningún {r} en {circuito.name}")
        if isinstance(mod, ModeloDiodo):
            if c.type.upper() != "D":
                raise EntradaInvalida(f"{r} no es un diodo (es {c.type})")
            diodos[ru] = mod
        elif isinstance(mod, ModeloBJTTramos):
            if c.type.upper() != "Q":
                raise EntradaInvalida(f"{r} no es un BJT (es {c.type})")
            bjts[ru] = mod
        elif isinstance(mod, ModeloMOSFETTramos):
            if c.type.upper() != "M":
                raise EntradaInvalida(f"{r} no es un MOSFET (es {c.type})")
            mos_tramos[ru] = mod
        elif isinstance(mod, ModeloOpAmpSaturacion):
            if c.type.upper() != "O":
                raise EntradaInvalida(f"{r} no es un op-amp (es {c.type})")
            opamps[ru] = mod
        else:
            raise EntradaInvalida(f"{r}: modelo {type(mod).__name__} no admitido")
    sin_modelo = [c.ref for c in circuito.components
                  if c.type.upper() in ("D", "Q") and c.ref.upper() not in modelos]
    if sin_modelo:
        raise EntradaInvalida(
            "elementos no lineales sin modelo a tramos: " + ", ".join(sin_modelo))
    mos_refs = _mos_de(circuito, excluir=set(mos_tramos))
    if not bjts and not diodos and not mos_tramos and not opamps and not mos_refs:
        raise EntradaInvalida("sin diodos, BJT, MOSFET ni op-amp saturable no hay nada no lineal que resolver")
    tol = TOLERANCIA_NO_LINEAL if mos_refs else Fraction(0)
    refs = sorted(diodos) + sorted(bjts) + sorted(mos_tramos) + sorted(opamps)
    listas = [
        _estados_de(diodos[r]) if r in diodos
        else estados_bjt(bjts[r]) if r in bjts
        else ESTADOS_MOS_TRAMOS if r in mos_tramos
        else ESTADOS_OPAMP_SAT
        for r in refs
    ]
    combos = 1
    for lst in listas:
        combos *= len(lst)
    if combos > TOPE_COMBINACIONES:
        raise EntradaInvalida(f"{combos} combinaciones de estados: el tope de la enumeración "
                              f"exhaustiva es {TOPE_COMBINACIONES}")
    traza.anade("CLASSIFY", "TRAMOS_BJT",
                f"{len(diodos)} diodos, {len(bjts)} BJT, {len(mos_tramos)} MOS y {len(opamps)} op-amp a tramos, {combos} combinaciones"
                + (f"; {len(mos_refs)} MOS de nivel 1 por el OP no lineal" if mos_refs else ""),
                motivo="se prueban todas: así el número de estados consistentes es exacto"
                + ("; con MOS cada estado se resuelve con Newton (no exacto, tolerancia 1e-15)"
                   if mos_refs else ""))
    consistentes, refutados, sin_resolver = [], [], []
    for ts in itertools.product(*listas):
        est = dict(zip(refs, ts))
        equiv, sust = _equivalente(circuito, diodos, bjts, est, mos_tramos, opamps)
        t, i, mos, nsol = {}, {}, {}, 1
        if mos_refs:
            lazo = _lazo_de_fuentes(equiv)
            if lazo is not None:
                refutados.append((dict(est), f"lazo de fuentes de tensión cerrado por {lazo}: "
                                  "KVL contradictoria o reparto indeterminado"))
                continue
            try:
                t, i, mos, nsol = _resuelve_no_lineal(equiv)
            except Exception as exc:
                texto = ", ".join(f"{r}={e}" for r, e in est.items())
                sin_resolver.append((dict(est), str(exc)))
                traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                            despues=f"SIN RESOLVER: {exc}",
                            motivo="el OP no lineal no da solución: ni refutado ni confirmado")
                continue
            ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i, tol, mos_tramos, opamps)
            texto = ", ".join(f"{r}={e}" for r, e in est.items())
            traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                        despues="CONFIRMADA" if ok else f"REFUTADA: {motivo}",
                        motivo="condiciones con los números del OP no lineal",
                        hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA") for r, e in est.items()))
            if ok:
                consistentes.append((est, equiv, sust, t, i, mos, nsol, {}))
            else:
                refutados.append((dict(est), motivo))
            continue
        try:
            inf = resolver_dc(equiv)
            _kcl(equiv, inf)
            t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
            i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
            ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i, Fraction(0), mos_tramos, opamps)
        except ModeloInconsistente as exc:
            ok, motivo = False, str(exc)
        except Exception as exc:
            # el equivalente no tiene solución única (nodos que flotan con todo
            # apagado, lazos de fuentes): un lazo de fuentes compatible deja libre el
            # reparto; si no, solo los apagados se pueden mirar por puerto
            lazo, motivo_lazo = None, None
            try:
                lazo = _resuelve_con_lazo(equiv)
            except _LazoContradictorio as e2:
                motivo_lazo = str(e2)
            except Exception as e2:
                # varios lazos, o fuentes controladas en el lazo: ni refutado ni confirmado
                texto = ", ".join(f"{r}={e}" for r, e in est.items())
                sin_resolver.append((dict(est), f"lazo de fuentes sin tratar: {e2}"))
                traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                            despues=f"SIN RESOLVER: {e2}",
                            motivo="lazo de fuentes que el reparto por intervalo no trata")
                continue
            if lazo is not None:
                t, i0, deltas, libres = lazo
                libre = ", ".join(libres)
                indet = _reparto(circuito, diodos, bjts, est, equiv, sust, t, i0, deltas, libres)
                texto = ", ".join(f"{r}={e}" for r, e in est.items())
                if indet is None:
                    ok, motivo = False, (f"lazo de fuentes por {libre}: ningún reparto de su "
                                         "corriente cumple las condiciones del estado")
                else:
                    i, indet = indet
                    traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                                despues="CONFIRMADA" + (" (reparto indeterminado)" if indet else ""),
                                motivo=f"lazo de fuentes compatible cerrado por {libre}: las "
                                "tensiones quedan fijadas, su corriente es libre y cada "
                                "condición es afín en ella",
                                hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA") for r, e in est.items()))
                    consistentes.append((est, equiv, sust, t, i, {}, 1, indet))
                    continue
            elif motivo_lazo is not None:
                ok, motivo = False, motivo_lazo
            elif all(est[r] in ("OFF", "CORTE") for r in refs):
                ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, {}, {})
            else:
                ok, motivo = False, f"el equivalente no resuelve ({exc})"
        texto = ", ".join(f"{r}={e}" for r, e in est.items())
        traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                    despues="CONFIRMADA" if ok else f"REFUTADA: {motivo}",
                    motivo="cada estado se comprueba con los números de su circuito lineal",
                    hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA") for r, e in est.items()))
        if ok:
            consistentes.append((est, equiv, sust, t, i, {}, 1, {}))
        else:
            refutados.append((dict(est), motivo))
    if not consistentes:
        extra = f"; {len(sin_resolver)} estado(s) sin resolver por el OP no lineal" if sin_resolver else ""
        raise ModeloInconsistente(
            "ningún estado a tramos cuadra (¿activa inversa, o un modelo que no es el del "
            "enunciado?)" + extra, tuple(refutados) + tuple(sin_resolver))
    (est, equiv, sust, t, i, mos, nsol, indet), resto = consistentes[0], consistentes[1:]
    if sin_resolver:
        traza.anade("ASSUME", "TRAMOS_BJT", f"{len(sin_resolver)} estado(s) sin resolver",
                    despues="; ".join(", ".join(f"{r}={e}" for r, e in x[0].items()) for x in sin_resolver),
                    motivo="no se sabe si alguno también sería consistente: se avisa")
    if nsol > 1:
        traza.anade("ASSUME", "TRAMOS_BJT", f"el OP da {nsol} soluciones en el estado confirmado",
                    motivo="se muestra la primera y se cuentan en alternativas")
    if resto:
        traza.anade("ASSUME", "TRAMOS_BJT", f"{len(resto)} estado(s) también consistente(s)",
                    despues="; ".join(", ".join(f"{r}={e}" for r, e in x[0].items()) for x in resto),
                    motivo="biestabilidad o frontera exacta: se muestra el primero y se avisa")
    lect_b, lect_d = _lee(circuito, diodos, bjts, est, equiv, sust, t, i)
    pines = {c.ref.upper(): dict(c.pins) for c in circuito.components}
    corr = {c.ref.upper(): i[c.ref.upper()] for c in circuito.components
            if c.type.upper() in ("R", "V", "I") and c.ref.upper() in i}
    vals = {c.ref.upper(): Fraction(c.value.value) for c in circuito.components
            if c.type.upper() == "V" and c.value is not None}
    return SolucionTramosBJT(estados=dict(est), tensiones=t, bjt=lect_b, diodos=lect_d,
                             refutados=tuple(refutados), alternativas=len(resto) + nsol - 1,
                             traza=traza, corrientes=corr, pines=pines, valores_v=vals, mos=mos,
                             sin_resolver=tuple(sin_resolver), no_lineal=bool(mos_refs),
                             otras_tensiones=tuple(dict(x[3]) for x in resto),
                             otros_estados=tuple(dict(x[0]) for x in resto),
                             otros_repartos=tuple(dict(x[7]) for x in resto),
                             reparto_indeterminado=indet)


@dataclass(frozen=True)
class PruebaEstado:
    """Lo que sale al suponer un estado, valga o no: el paso «supongo y compruebo» de clase."""

    estados: dict
    #: ``(elemento, descripción, holgura)``: el estado vale si todas son ≥ 0; ``None``: no se puede mirar
    condiciones: tuple
    bjt: dict
    diodos: dict
    tensiones: dict
    #: el circuito lineal del estado y las fuentes que hacen de cada elemento
    equivalente: Circuit
    sustitutas: dict

    @property
    def vale(self) -> bool:
        return all(h is not None and h >= 0 for _r, _d, h in self.condiciones)


def prueba_estado(circuito: Circuit, modelos: dict, estado: dict) -> PruebaEstado:
    """Resuelve el circuito con el ``estado`` supuesto ``{ref: estado}`` y da cada condición con
    su holgura. No dice qué estado es el bueno (eso es :func:`solve_piecewise_bjt`)."""
    diodos, bjts, refs, listas = _clasifica(circuito, modelos)
    est = {r.upper(): e for r, e in estado.items()}
    if set(est) != set(refs):
        raise EntradaInvalida(f"hay que suponer el estado de {', '.join(refs)}")
    for r, posibles in zip(refs, listas):
        if est[r] not in posibles:
            raise EntradaInvalida(f"{r}: el estado es uno de {', '.join(posibles)}")
    equiv, sust = _equivalente(circuito, diodos, bjts, est)
    t, i = {}, {}
    try:
        inf = resolver_dc(equiv)
        _kcl(equiv, inf)
        t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
        i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
    except ModeloInconsistente:
        raise
    except Exception as exc:
        # con todo cortado quedan nodos al aire: cada unión se mira por su puerto
        if not all(e in ("OFF", "CORTE") for e in est.values()):
            raise ModeloInconsistente(f"con ese estado el circuito no tiene solución única ({exc})", ()) from exc
    lect_b, lect_d = _lee(circuito, diodos, bjts, est, equiv, sust, t, i)
    return PruebaEstado(est, tuple(_holguras(circuito, diodos, bjts, est, equiv, sust, t, i)),
                        lect_b, lect_d, t, equiv, sust)


# --------------------------------------------------------------------------- #
# Característica de transferencia exacta por tramos: V(salida) frente a la fuente
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class TramoBJT:
    """Un tramo de la característica: en ``[desde, hasta]`` los elementos están en
    ``estados`` y ``V(salida) = pendiente·x + ordenada`` (exacto)."""

    desde: Fraction
    hasta: Fraction
    estados: tuple            # ((ref, estado), ...)
    pendiente: Fraction
    ordenada: Fraction

    def salida(self, x) -> Fraction:
        return self.pendiente * Fraction(x) + self.ordenada


@dataclass
class CaracteristicaBJT:
    fuente: str
    salida: str
    tramos: tuple
    #: puntos de la frontera donde más de un estado vale (biestabilidad o frontera exacta)
    ambiguos: tuple = ()
    traza: Traza = field(default_factory=Traza)
    #: solo con MOS apartados: los MOS que se apartaron
    mos_apartados: tuple = ()
    #: solo con MOS apartados: por tramo ``(desde, hasta, resultado)`` del contraste con el
    #: circuito completo en su punto medio: ``"coincide"`` o ``"sin contrastar: …"`` (el OP no
    #: lineal no resolvió; no cuenta como contrastado). Una discrepancia resuelta es un error.
    contraste_mos: tuple = ()

    @property
    def sin_contrastar_mos(self) -> tuple:
        """Tramos cuyo contraste con el circuito completo (MOS) no se pudo hacer."""
        return tuple(c for c in self.contraste_mos if c[2] != "coincide")

    @property
    def rupturas(self) -> tuple:
        """Los valores de la entrada donde cambia el estado."""
        return tuple(t.hasta for t in self.tramos[:-1])

    def intervalos_con(self, ref, estado: str = None) -> tuple:
        """Intervalos ``(desde, hasta)`` de la entrada en que ``ref`` está en ``estado``,
        o, si ``ref`` es un dict ``{ref: estado}``, en que se cumplen todos a la vez
        (los tramos contiguos se funden)."""
        pedido = ({k.upper(): v for k, v in ref.items()} if isinstance(ref, dict)
                  else {ref.upper(): estado})
        out = []
        for t in self.tramos:
            e = dict(t.estados)
            if all(e.get(k) == v for k, v in pedido.items()):
                if out and out[-1][1] == t.desde:
                    out[-1] = (out[-1][0], t.hasta)
                else:
                    out.append((t.desde, t.hasta))
        return tuple(out)

    def tramo_de(self, estados: dict) -> "TramoBJT":
        clave = tuple(sorted((r.upper(), e) for r, e in estados.items()))
        for t in self.tramos:
            if tuple(sorted(t.estados)) == clave:
                return t
        raise KeyError(f"ningún tramo con los estados {estados}")


@dataclass(frozen=True)
class NivelesLogicos:
    """Parámetros lógicos de un inversor a partir de su característica por tramos."""

    voh: Fraction
    vol: Fraction
    vil: Fraction
    vih: Fraction

    @property
    def nml(self) -> Fraction:
        return self.vil - self.vol

    @property
    def nmh(self) -> Fraction:
        return self.voh - self.vih

    @property
    def nm(self) -> Fraction:
        return min(self.nml, self.nmh)

    @property
    def tw(self) -> Fraction:
        """Anchura de la transición: VIH − VIL."""
        return self.vih - self.vil

    @property
    def ls(self) -> Fraction:
        """Excursión lógica: VOH − VOL."""
        return self.voh - self.vol

    def valor_logico(self, vi) -> str | None:
        """``"0"`` si ``vi ≤ VIL``, ``"1"`` si ``vi ≥ VIH`` y ``None`` en la zona de
        transición (ningún valor lógico asignable)."""
        vi = Fraction(vi)
        if vi <= self.vil:
            return "0"
        if vi >= self.vih:
            return "1"
        return None


def niveles_logicos(car: "CaracteristicaBJT") -> NivelesLogicos:
    """VOH, VOL, VIL y VIH de un inversor con característica lineal por tramos.

    Criterio (el de los enunciados con modelos a tramos): ``VOH`` y ``VOL`` son las
    salidas de los tramos planos de los extremos; ``VIL`` es la última entrada con
    salida ``VOH`` y ``VIH`` la primera con salida ``VOL`` (las rupturas de la
    transición). Se exige que la característica sea no creciente y que los dos extremos
    sean planos; si no, el criterio de los puntos de ganancia −1 haría falta y no está
    implementado (se rechaza, no se aproxima).
    """
    tr = car.tramos
    if len(tr) < 2:
        raise EntradaInvalida("una característica de un solo tramo no tiene transición")
    if any(t.pendiente > 0 for t in tr):
        raise EntradaInvalida("la característica crece en algún tramo: no es un inversor")
    if tr[0].pendiente != 0 or tr[-1].pendiente != 0:
        raise EntradaInvalida("los extremos de la característica no son planos: los niveles "
                              "necesitan el criterio de ganancia −1, que no está implementado")
    voh, vol = tr[0].ordenada, tr[-1].ordenada
    if voh <= vol:
        raise EntradaInvalida("VOH ≤ VOL: no hay inversión")
    vil = next((t.desde for t in tr if t.salida(t.desde) == voh and t.salida(t.hasta) != voh), None)
    vih = next((t.desde for t in tr if t.pendiente == 0 and t.ordenada == vol), None)
    if vil is None or vih is None:
        raise EntradaInvalida("la transición no empieza en VOH o no acaba en VOL: los niveles "
                              "por rupturas no se pueden leer")
    return NivelesLogicos(voh, vol, vil, vih)


@dataclass(frozen=True)
class ConsumoEstatico:
    """Potencia que entrega la alimentación de una puerta con la entrada a cada nivel lógico."""

    #: potencia entregada por la alimentación con la entrada a VOL (cero lógico)
    entrada_baja: Fraction
    #: potencia entregada por la alimentación con la entrada a VOH (uno lógico)
    entrada_alta: Fraction
    #: estados de los elementos en cada caso
    estados_baja: dict
    estados_alta: dict

    @property
    def media(self) -> Fraction:
        """Media de los dos estados (otra definición de uso común; no la de la UMA)."""
        return (self.entrada_baja + self.entrada_alta) / 2


def consumo_estatico(circuito: Circuit, modelos: dict, alimentacion: str, fuente: str,
                     niveles: NivelesLogicos) -> ConsumoEstatico:
    """Potencia que entrega la fuente ``alimentacion`` con la entrada ``fuente`` puesta a
    ``niveles.vol`` y a ``niveles.voh`` (la salida de una puerta idéntica en cada nivel). Las
    demás fuentes quedan como están en el circuito. Cada caso se resuelve con
    :func:`solve_piecewise_bjt`; un valor que no es decimal finito entra redondeado a 28 cifras
    (``Quantity`` es ``Decimal``)."""
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.tramos import _con_entrada
    comps = {c.ref.upper(): c for c in circuito.components}
    for r in (alimentacion, fuente):
        if r.upper() not in comps or comps[r.upper()].type.upper() != "V":
            raise EntradaInvalida(f"{r}: debe ser una fuente de tensión del circuito")
    if alimentacion.upper() == fuente.upper():
        raise EntradaInvalida("la alimentación y la entrada son la misma fuente")
    out = []
    for v in (niveles.vol, niveles.voh):
        x = Fraction(v)
        sol = solve_piecewise_bjt(
            _con_entrada(circuito, fuente, Decimal(x.numerator) / Decimal(x.denominator)), modelos)
        out.append(sol)
    return ConsumoEstatico(out[0].potencia_entregada(alimentacion), out[1].potencia_entregada(alimentacion),
                           dict(out[0].estados), dict(out[1].estados))


@dataclass(frozen=True)
class FanOut:
    """Resultado de :func:`fan_out`."""

    #: máximo número de puertas idénticas que se pueden conectar a la salida
    n: int
    #: salida alta y baja con n cargas (y con n + 1, la primera que falla)
    voh_n: Fraction
    vol_n: Fraction
    voh_n_mas_1: Fraction
    vol_n_mas_1: Fraction
    #: qué condición falla con n + 1: "VOH < VIH" o "VOL > VIL"
    falla: str


def _copia_carga(circuito: Circuit, modelos: dict, k: int, fuente: str, salida: str,
                 compartidos: set, usados: set):
    """Los componentes y modelos de la carga ``k``: la puerta sin su fuente de entrada, con su
    nodo de entrada unido a ``salida`` y los nodos de ``compartidos`` (masa y alimentación)
    comunes. Devuelve también ref original -> ref de la copia."""
    entrada = next(c.pins["+"] for c in circuito.components if c.ref.upper() == fuente.upper())

    def nodo(n):
        if n == entrada:
            return salida
        return n if n in compartidos else f"{n}_k{k}"
    comps, mods, mapa = [], {}, {}
    for c in circuito.components:
        r = c.ref.upper()
        if r == fuente.upper() or (c.type.upper() == "V" and all(v in compartidos for v in c.pins.values())):
            continue
        nuevo = _nuevo_ref(usados, c.type.upper())
        usados.add(nuevo.upper())
        mapa[r] = nuevo.upper()
        comps.append(Component(nuevo, c.type, c.value, {p: nodo(n) for p, n in c.pins.items()},
                               dict(c.parameters or {})))
        if r in modelos:
            mods[nuevo.upper()] = replace(modelos[r], ref=nuevo.upper())
    return comps, mods, mapa


def _salida_simetrica(circuito: Circuit, modelos: dict, grupos: dict, salida: str):
    """``V(salida)`` enumerando los estados con todas las copias de cada elemento en el mismo
    estado (``grupos``: ref original -> refs de sus copias). ``None`` si ningún estado vale;
    error si dos estados válidos dan salidas distintas."""
    diodos = {r: m for r, m in modelos.items() if isinstance(m, ModeloDiodo)}
    bjts = {r: m for r, m in modelos.items() if isinstance(m, ModeloBJTTramos)}
    claves = sorted(grupos)
    listas = [_estados_de(modelos[grupos[r][0]]) if grupos[r][0] in diodos
              else estados_bjt(modelos[grupos[r][0]]) for r in claves]
    salidas = set()
    for ts in itertools.product(*listas):
        est = {}
        for r, e in zip(claves, ts):
            for x in grupos[r]:
                est[x] = e
        equiv, sust = _equivalente(circuito, diodos, bjts, est)
        try:
            inf = resolver_dc(equiv)
            _kcl(equiv, inf)
        except Exception:
            continue
        t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
        i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
        ok, _m = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i)
        if ok:
            salidas.add(_tension(t, equiv, salida, "0"))
    if len(salidas) > 1:
        raise ModeloInconsistente(f"con las cargas valen estados con salidas distintas: {salidas}", ())
    return next(iter(salidas)) if salidas else None


def fan_out(circuito: Circuit, modelos: dict, fuente: str, salida: str,
            niveles: NivelesLogicos, alimentacion=(), tope: int = 4096) -> FanOut:
    """Máximo número ``n`` de puertas idénticas a ``circuito`` que puede gobernar su salida.

    Cada carga es una copia de la puerta sin su fuente de entrada ``fuente``. Su entrada se une a
    ``salida`` y comparte masa y los nodos de las fuentes ``alimentacion``. Con ``n`` cargas se
    exige:
      - con la entrada a ``VOL``, la salida alta sigue siendo ≥ ``VIH``;
      - con la entrada a ``VOH``, la baja sigue siendo ≤ ``VIL``.

    ``n`` se busca doblando y luego por bisección: la salida es monótona en ``n``, y que lo sea se
    comprueba con ``n`` y ``n + 1``. Cada punto se resuelve exacto (MNA en ``Fraction``).

    Límite declarado: las copias se enumeran todas en el **mismo estado** (simetría), así que
    una solución asimétrica de las cargas no se busca. El tope de ``n`` es ``tope``.
    """
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.tramos import _con_entrada
    comps = {c.ref.upper(): c for c in circuito.components}
    if fuente.upper() not in comps or comps[fuente.upper()].type.upper() != "V":
        raise EntradaInvalida(f"{fuente}: debe ser la fuente de tensión de la entrada")
    if comps[fuente.upper()].pins["-"] not in ("0", "gnd", "GND"):
        raise EntradaInvalida(f"{fuente}: su borne − debe ir a masa")
    if any(c.type.upper() in ("M", "J") for c in circuito.components):
        raise EntradaInvalida("fan_out solo admite diodos y BJT a tramos")
    compartidos = {"0", "gnd", "GND"}
    for a in alimentacion:
        ca = comps.get(a.upper())
        if ca is None or ca.type.upper() != "V":
            raise EntradaInvalida(f"{a}: la alimentación debe ser una fuente de tensión del circuito")
        compartidos.update(ca.pins.values())
    if not alimentacion:
        raise EntradaInvalida("indica la(s) fuente(s) de alimentación compartidas por las cargas")
    mods_u = {r.upper(): m for r, m in modelos.items()}

    def salidas(n):
        out = []
        for v in (niveles.vol, niveles.voh):
            x = Fraction(v)
            base = _con_entrada(circuito, fuente, Decimal(x.numerator) / Decimal(x.denominator))
            c = Circuit(f"{circuito.name} + {n} cargas")
            for comp in base.components:
                c.add(comp)
            usados = {comp.ref.upper() for comp in base.components}
            mods = dict(mods_u)
            # grupos de simetría: cada elemento de la puerta solo, y todas sus copias juntas
            grupos = {r: [r] for r in mods_u}
            for k in range(1, n + 1):
                cc, mm, mapa = _copia_carga(circuito, mods_u, k, fuente, salida, compartidos, usados)
                for comp in cc:
                    c.add(comp)
                mods.update(mm)
                for r in mods_u:
                    grupos.setdefault(f"{r}@carga", []).append(mapa[r])
            vo = _salida_simetrica(c, mods, grupos, salida)
            if vo is None:
                raise ModeloInconsistente(f"con {n} cargas ningún estado simétrico vale", ())
            out.append(vo)
        return out

    def cumple(n):
        voh, vol = salidas(n)
        return voh >= niveles.vih and vol <= niveles.vil, voh, vol

    ok1, _a, _b = cumple(1)
    if not ok1:
        voh0, vol0 = salidas(0)
        voh1, vol1 = salidas(1)
        return FanOut(0, voh0, vol0, voh1, vol1, "VOH < VIH" if voh1 < niveles.vih else "VOL > VIL")
    lo, hi = 1, 2
    while True:
        if hi > tope:
            raise ModeloInconsistente(f"el fan-out supera el tope de {tope}", ())
        if not cumple(hi)[0]:
            break
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        m = (lo + hi) // 2
        if cumple(m)[0]:
            lo = m
        else:
            hi = m
    _ok, voh_n, vol_n = cumple(lo)
    _ok2, voh_n1, vol_n1 = cumple(lo + 1)
    if _ok2 or not _ok:
        raise ModeloInconsistente("la salida no es monótona en el número de cargas", ())
    return FanOut(lo, voh_n, vol_n, voh_n1, vol_n1,
                  "VOH < VIH" if voh_n1 < niveles.vih else "VOL > VIL")


def _clasifica(circuito: Circuit, modelos: dict):
    diodos, bjts = {}, {}
    comps = {c.ref.upper(): c for c in circuito.components}
    for r, mod in modelos.items():
        ru = r.upper()
        c = comps.get(ru)
        if c is None:
            raise EntradaInvalida(f"no hay ningún {r} en {circuito.name}")
        if isinstance(mod, ModeloDiodo):
            if c.type.upper() != "D":
                raise EntradaInvalida(f"{r} no es un diodo (es {c.type})")
            diodos[ru] = mod
        elif isinstance(mod, ModeloBJTTramos):
            if c.type.upper() != "Q":
                raise EntradaInvalida(f"{r} no es un BJT (es {c.type})")
            bjts[ru] = mod
        else:
            raise EntradaInvalida(f"{r}: modelo {type(mod).__name__} no admitido")
    sin_modelo = [c.ref for c in circuito.components
                  if c.type.upper() in ("D", "Q", "M", "J") and c.ref.upper() not in modelos]
    if sin_modelo:
        raise EntradaInvalida("elementos no lineales sin modelo a tramos: " + ", ".join(sin_modelo)
                              + " (MOS y JFET no se admiten aquí)")
    if not bjts and not diodos:
        raise EntradaInvalida("sin diodos ni BJT no hay tramos que probar")
    refs = sorted(diodos) + sorted(bjts)
    listas = [_estados_de(diodos[r]) if r in diodos else estados_bjt(bjts[r]) for r in refs]
    combos = 1
    for lst in listas:
        combos *= len(lst)
    if combos > TOPE_COMBINACIONES:
        raise EntradaInvalida(f"{combos} combinaciones de estados: el tope de la enumeración "
                              f"exhaustiva es {TOPE_COMBINACIONES}")
    return diodos, bjts, refs, listas


def _numeros(circuito, diodos, bjts, est, salida: str):
    """Holguras y V(salida) del estado con la excitación ya puesta en ``circuito``."""
    equiv, sust = _equivalente(circuito, diodos, bjts, est)
    t, i = {}, {}
    try:
        inf = resolver_dc(equiv)
        _kcl(equiv, inf)
        t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
        i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
    except ModeloInconsistente:
        return None
    except Exception:
        if not all(e in ("OFF", "CORTE") for e in est.values()):
            return None
    h = _holguras(circuito, diodos, bjts, est, equiv, sust, t, i)
    vo = _tension(t, equiv, salida, "0")
    return h, vo


# --------------------------------------------------------------------------- #
# Tabla de verdad de una puerta y nombre de su función lógica
# --------------------------------------------------------------------------- #

#: dos salidas a menos de esto (V) son el mismo nivel lógico (el OP con MOS no es exacto)
TOLERANCIA_NIVEL = Fraction(1, 10 ** 6)


@dataclass
class TablaVerdad:
    entradas: tuple            # refs de las fuentes de entrada, la primera es el bit alto
    #: por fila: (bits de entrada, V(salida), bit de salida o None si es ambiguo)
    filas: tuple
    #: nombre de la función (BUFFER, NOT, AND, OR, NAND, NOR, XOR, XNOR) o None
    funcion: str | None
    #: criterio con que se leyó cada salida como 0 o 1
    criterio: str
    #: por qué no hay nombre, si no lo hay
    motivo: str = ""
    traza: Traza = field(default_factory=Traza)

    @property
    def bits(self) -> tuple:
        return tuple(f[2] for f in self.filas)


def _nombre_funcion(n: int, bits: tuple) -> str | None:
    filas = list(itertools.product((0, 1), repeat=n))
    unos = [sum(f) for f in filas]
    tablas = {"AND": tuple(int(u == n) for u in unos), "OR": tuple(int(u > 0) for u in unos),
              "XOR": tuple(u % 2 for u in unos)}
    tablas["NAND"] = tuple(1 - b for b in tablas["AND"])
    tablas["NOR"] = tuple(1 - b for b in tablas["OR"])
    tablas["XNOR"] = tuple(1 - b for b in tablas["XOR"])
    if n == 1:
        tablas = {"BUFFER": (0, 1), "NOT": (1, 0)}
    return next((k for k, v in tablas.items() if v == bits), None)


def tabla_verdad(circuito: Circuit, modelos: dict, entradas, salida: str, bajo, alto,
                 umbral=None, traza: Traza | None = None) -> TablaVerdad:
    """Tabla de verdad de una puerta: resuelve el circuito con cada combinación de las
    fuentes ``entradas`` a ``bajo`` (0 lógico) o ``alto`` (1 lógico) y lee ``V(salida)``.

    Lectura de la salida, en lógica positiva: con ``umbral``, 1 si ``V ≥ umbral``; sin él,
    las salidas deben formar exactamente dos niveles (a menos de ``TOLERANCIA_NIVEL`` dentro
    de cada uno) y el más alto es el 1 (el criterio de las soluciones de la UMA: «4 V es un
    1 lógico a la salida y 0,23 V un 0»). Una fila con otro estado consistente que da otro
    bit, o con soluciones de más del OP no lineal que no se pueden mirar, es ambigua (bit
    None). Con alguna fila ambigua, un solo nivel o más de dos, la función no se nombra.
    """
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.tramos import _con_entrada
    traza = Traza() if traza is None else traza
    entradas = tuple(r.upper() for r in entradas)
    if not entradas:
        raise EntradaInvalida("hace falta al menos una entrada")
    comps = {c.ref.upper(): c for c in circuito.components}
    for r in entradas:
        if r not in comps or comps[r].type.upper() not in ("V", "I"):
            raise EntradaInvalida(f"{r} no es una fuente del circuito")
    bajo, alto = Fraction(bajo), Fraction(alto)
    if not bajo < alto:
        raise EntradaInvalida("el nivel bajo debe ser menor que el alto")

    def dec(x: Fraction) -> Decimal:
        return Decimal(x.numerator) / Decimal(x.denominator)

    crudas = []    # (bits, v, [v de los otros estados], soluciones sin mirar)
    for bits in itertools.product((0, 1), repeat=len(entradas)):
        c = circuito
        for r, b in zip(entradas, bits):
            c = _con_entrada(c, r, dec(alto if b else bajo))
        sol = solve_piecewise_bjt(c, modelos)
        otras = []
        for t in sol.otras_tensiones:
            if salida in _MASA:
                otras.append(Fraction(0))
            elif salida in t:
                otras.append(Fraction(t[salida]))
        sin_mirar = sol.alternativas - len(otras)
        crudas.append((bits, sol.v(salida), otras, sin_mirar))
        traza.anade("RESULT", "TRAMOS_BJT",
                    " ".join(f"{r}={'1' if b else '0'}" for r, b in zip(entradas, bits)),
                    despues=f"V({salida}) = {float(sol.v(salida))}; estados {sol.estados}"
                            + (f"; {sol.alternativas} alternativa(s)" if sol.alternativas else ""),
                    motivo="se resuelve el circuito con esa combinación de entradas")

    motivo = ""
    if umbral is not None:
        u = Fraction(umbral)
        criterio = f"1 si V({salida}) ≥ {u}"

        def bit(v):
            return int(v >= u)
    else:
        vs = sorted(v for _b, v, ot, _s in crudas for v in [v] + ot)
        niveles = [[vs[0]]]
        for v in vs[1:]:
            if v - niveles[-1][-1] <= TOLERANCIA_NIVEL:
                niveles[-1].append(v)
            else:
                niveles.append([v])
        criterio = ("lógica positiva con dos niveles de salida: el más alto es el 1 "
                    f"(a menos de {TOLERANCIA_NIVEL} V, el mismo nivel)")
        if len(niveles) != 2:
            motivo = (f"la salida toma {len(niveles)} nivel(es) distinto(s), no dos: sin umbral "
                      "no se puede leer como 0 o 1")
            bit = None
        else:
            corte = niveles[1][0]

            def bit(v):
                return int(v >= corte)
    filas = []
    for bits, v, otras, sin_mirar in crudas:
        if bit is None:
            filas.append((bits, v, None))
            continue
        b = bit(v)
        if sin_mirar > 0 or any(bit(o) != b for o in otras):
            b = None
            motivo = motivo or "alguna fila tiene otro estado consistente con otro bit, o soluciones sin mirar"
        filas.append((bits, v, b))
    funcion = None
    bits_salida = tuple(f[2] for f in filas)
    if not motivo:
        funcion = _nombre_funcion(len(entradas), bits_salida)
        if funcion is None:
            motivo = f"la tabla {bits_salida} no es ninguna de las funciones con nombre"
    traza.anade("RESULT", "TRAMOS_BJT", f"tabla de verdad de V({salida})",
                despues=f"bits {bits_salida}: {funcion or 'sin nombre'}",
                motivo=criterio + (f"; {motivo}" if motivo else ""))
    return TablaVerdad(entradas, tuple(filas), funcion, criterio, motivo, traza)


# --------------------------------------------------------------------------- #
# Intervalos de la entrada con unas regiones dadas (MOS incluidos): muestreo y bisección
# --------------------------------------------------------------------------- #

#: anchura por defecto del corchete de cada frontera (unidad base de la fuente)
TOLERANCIA_FRONTERA = Fraction(1, 10 ** 9)


@dataclass
class IntervalosRegiones:
    fuente: str
    pedido: dict
    #: ((desde, hasta), ...): cada extremo es el centro de su corchete, o el del recorrido
    intervalos: tuple
    #: por intervalo ((lo, hi) del extremo inferior, (lo, hi) del superior); la frontera está
    #: dentro de su corchete. ``hi`` del inferior y ``lo`` del superior cumplen el pedido.
    corchetes: tuple
    muestras: int
    tolerancia: Fraction
    traza: Traza = field(default_factory=Traza)
    #: puntos de la bisección que el motor no resolvió (no cuentan ni como sí ni como no)
    puntos_sin_resolver: tuple = ()
    circuito: Circuit | None = field(default=None, repr=False)
    modelos: dict = field(default_factory=dict, repr=False)

    def soluciones_interiores(self) -> tuple:
        """Por intervalo, el circuito resuelto en sus dos puntos interiores (los extremos de
        corchete que cumplen el pedido): ``(SolucionTramosBJT, SolucionTramosBJT)``."""
        from decimal import Decimal, localcontext
        from academic_core.domain.circuits.circuits.tramos import _con_entrada
        out = []
        for par in self.puntos_interiores:
            sols = []
            for x in par:
                with localcontext() as ctx:
                    ctx.prec = 40
                    v = Decimal(x.numerator) / Decimal(x.denominator)
                sols.append(solve_piecewise_bjt(_con_entrada(self.circuito, self.fuente, v),
                                                self.modelos))
            out.append(tuple(sols))
        return tuple(out)

    @property
    def fronteras_anchas(self) -> tuple:
        """Corchetes que se quedaron más anchos que la tolerancia (por puntos sin resolver)."""
        return tuple(c for par in self.corchetes for c in par
                     if c[1] - c[0] > self.tolerancia)

    @property
    def puntos_interiores(self) -> tuple:
        """Por intervalo, los dos extremos de corchete que cumplen el pedido: (hi, lo)."""
        return tuple((ci[1], cs[0]) for ci, cs in self.corchetes)


def intervalos_regiones(circuito: Circuit, modelos: dict, fuente: str, desde, hasta,
                        pedido: dict, muestras: int = 200, tolerancia=TOLERANCIA_FRONTERA,
                        traza: Traza | None = None) -> IntervalosRegiones:
    """Intervalos del valor de ``fuente`` en ``[desde, hasta]`` en que se cumplen a la vez
    las regiones o estados de ``pedido`` (``{ref: estado}``): un MOS por su región del OP
    (``"cutoff"``, ``"triode"``, ``"saturation"``), un diodo o BJT por su estado a tramos.

    Método numérico, no exacto: se resuelve el circuito (``solve_piecewise_bjt``) en
    ``muestras`` puntos equiespaciados y, donde el pedido cambia entre dos vecinos, se biseca
    hasta que el corchete de la frontera mide ≤ ``tolerancia``. Límite declarado: un
    intervalo (o un hueco) más estrecho que el paso del muestreo puede perderse; no es una
    enumeración exhaustiva. Falla cerrado: un punto que el motor no resuelve, con estados
    sin resolver o con soluciones alternativas, es un error, no un «no». En la bisección,
    un punto así no se toma por ninguno de los dos lados: se prueban otros puntos del
    corchete y, si ninguno se resuelve, el corchete se queda como está, más ancho que la
    tolerancia (``fronteras_anchas``, ``puntos_sin_resolver``).
    """
    from decimal import Decimal, localcontext
    from academic_core.domain.circuits.circuits.tramos import _con_entrada
    traza = Traza() if traza is None else traza
    desde, hasta, tolerancia = Fraction(desde), Fraction(hasta), Fraction(tolerancia)
    if hasta <= desde:
        raise EntradaInvalida("el intervalo de la entrada debe tener desde < hasta")
    if muestras < 2 or tolerancia <= 0:
        raise EntradaInvalida("hacen falta al menos 2 muestras y una tolerancia positiva")
    if not pedido:
        raise EntradaInvalida("el pedido de regiones está vacío")
    pedido = {r.upper(): e for r, e in pedido.items()}
    if not any(c.ref.upper() == fuente.upper() for c in circuito.components):
        raise EntradaInvalida(f"no hay ninguna fuente {fuente} en {circuito.name}")
    tipos = {c.ref.upper(): c.type.upper() for c in circuito.components}
    for r, e in pedido.items():
        if r not in tipos or tipos[r] not in ("M", "D", "Q"):
            raise EntradaInvalida(f"{r} no es un MOS, diodo o BJT del circuito")
        if tipos[r] == "M" and e not in ("cutoff", "triode", "saturation"):
            raise EntradaInvalida(f"{r}: región de MOS {e!r} (cutoff, triode o saturation)")

    def cumple(x: Fraction) -> bool:
        with localcontext() as ctx:
            ctx.prec = 40
            v = Decimal(x.numerator) / Decimal(x.denominator)
        sol = solve_piecewise_bjt(_con_entrada(circuito, fuente, v), modelos)
        if sol.sin_resolver or sol.alternativas:
            raise ModeloInconsistente(
                f"en {fuente} = {float(x)} hay estados sin resolver o soluciones alternativas: "
                "no se puede decidir la región", ())
        for r, e in pedido.items():
            actual = sol.mos[r]["region"] if r in sol.mos else sol.estados.get(r)
            if actual != e:
                return False
        return True

    xs = [desde + (hasta - desde) * k / (muestras - 1) for k in range(muestras)]
    vals = [cumple(x) for x in xs]

    sin_resolver = []

    def decide(x):
        try:
            return cumple(x)
        except ModeloInconsistente:
            sin_resolver.append(x)
            return None

    def biseca(a, b, va):
        while b - a > tolerancia:
            for j in (4, 5, 3, 6, 2, 7, 1):
                m = a + (b - a) * j / 8
                vm = decide(m)
                if vm is not None:
                    break
            else:
                traza.anade("ASSUME", "TRAMOS_BJT",
                            f"frontera en [{float(a)}, {float(b)}] sin afinar",
                            motivo="el motor no resuelve ningún punto de dentro del corchete: "
                                   "se deja como está, más ancho que la tolerancia")
                break
            if vm == va:
                a = m
            else:
                b = m
        return a, b

    intervalos, corchetes = [], []
    ini = (desde, desde) if vals[0] else None
    for k in range(1, len(xs)):
        if vals[k] == vals[k - 1]:
            continue
        lo, hi = biseca(xs[k - 1], xs[k], vals[k - 1])
        if vals[k]:            # empieza un intervalo: dentro está hi
            ini = (lo, hi)
        else:                  # acaba: dentro está lo
            corchetes.append((ini, (lo, hi)))
            ini = None
    if ini is not None:
        corchetes.append((ini, (hasta, hasta)))
    for ci, cs in corchetes:
        intervalos.append(((ci[0] + ci[1]) / 2, (cs[0] + cs[1]) / 2))
    traza.anade("RESULT", "TRAMOS_BJT",
                f"{fuente} con " + ", ".join(f"{r}={e}" for r, e in pedido.items()),
                despues="; ".join(f"[{float(a)}, {float(b)}]" for a, b in intervalos) or "ninguno",
                motivo=f"{muestras} muestras y bisección de cada frontera hasta {tolerancia}: "
                       "numérico; un intervalo más estrecho que el paso puede perderse")
    return IntervalosRegiones(fuente.upper(), pedido, tuple(intervalos), tuple(corchetes),
                              muestras, tolerancia, traza, tuple(sin_resolver),
                              circuito=circuito, modelos=dict(modelos))


#: diferencia admitida entre el tramo exacto (sin MOS) y el OP no lineal del circuito completo
TOLERANCIA_MOS_APARTADOS = Fraction(1, 10 ** 15)

_MASA = ("0", "gnd", "GND")


def _aparta_mos(circuito: Circuit, salida: str) -> tuple[Circuit, tuple]:
    """Quita los MOS cuando no pueden cambiar ninguna tensión del resto del circuito.

    Vale si cada nodo que tocan por drenador, fuente o sustrato es o masa, o un nodo fijado
    por una fuente de tensión ideal a masa (su tensión no depende de la corriente que le
    entre), o un nodo que solo tocan MOS. Las puertas (corriente nula en DC en nivel 1)
    pueden ir a cualquier nodo; se apartan todos los MOS a la vez. Si no se cumple, o la salida es uno de esos
    nodos propios de los MOS, se rechaza: entonces la característica no es afín por tramos.
    """
    _mos_de(circuito)   # parámetros de nivel 1 válidos, o EntradaInvalida
    rigidos = set(_MASA)
    for c in circuito.components:
        if c.type.upper() == "V":
            p, n = c.pins["+"], c.pins["-"]
            if n in _MASA:
                rigidos.add(p)
            if p in _MASA:
                rigidos.add(n)
    mos = [c for c in circuito.components if c.type.upper() == "M"]
    propios = {c.pins[k] for c in mos for k in ("D", "S", "B")} - rigidos
    ajenos = [f"{c.ref} en {n}" for c in circuito.components if c.type.upper() != "M"
              for n in c.pins.values() if n in propios]
    if ajenos or salida in propios:
        motivo = (f"la salida {salida} es un nodo de los MOS" if salida in propios
                  else "sus D/S/B tocan " + ", ".join(ajenos))
        raise EntradaInvalida("con MOS la característica no es afín por tramos y los MOS no se "
                              f"pueden apartar ({motivo}): usa solve_piecewise_bjt punto a punto")
    resto = Circuit(f"{circuito.name} [sin MOS]")
    for c in circuito.components:
        if c.type.upper() != "M":
            resto.add(c)
    return resto, tuple(c.ref for c in mos)


def caracteristica_bjt(circuito: Circuit, modelos: dict, fuente: str, salida: str,
                       desde, hasta, traza: Traza | None = None) -> CaracteristicaBJT:
    """``V(salida)`` frente al valor de la fuente ``fuente`` en ``[desde, hasta]``, por
    tramos y en aritmética exacta.

    Cada estado es un circuito lineal, así que sus holguras y ``V(salida)`` son afines en
    la excitación: se obtienen exactas de dos soluciones (con la fuente a 0 y a 1, en su
    unidad base). El recorrido empieza en ``desde`` con el estado consistente que más
    avanza, termina el tramo donde la primera holgura que decrece llega a 0 y sigue con el
    estado que vale a partir de ahí. Segundo camino: en el punto medio de cada tramo se
    resuelve el circuito de nuevo con :func:`solve_piecewise_bjt` y se exige el mismo
    estado y el mismo ``V(salida)``.
    """
    from decimal import Decimal, localcontext
    from academic_core.domain.circuits.circuits.tramos import _con_entrada
    traza = Traza() if traza is None else traza
    desde, hasta = Fraction(desde), Fraction(hasta)
    if hasta <= desde:
        raise EntradaInvalida("el intervalo de la entrada debe tener desde < hasta")
    if not any(c.ref.upper() == fuente.upper() for c in circuito.components):
        raise EntradaInvalida(f"no hay ninguna fuente {fuente} en {circuito.name}")
    completo = circuito
    if any(c.type.upper() == "M" for c in circuito.components):
        circuito, apartados = _aparta_mos(circuito, salida)
        traza.anade("CLASSIFY", "TRAMOS_BJT",
                    f"MOS apartados: {', '.join(apartados)}",
                    despues=f"queda {len(circuito.components)} elementos sin MOS",
                    motivo="la puerta de un MOS de nivel 1 no lleva corriente en DC y sus D/S/B "
                           "solo tocan nodos propios o fijados por una fuente ideal a masa: "
                           "no cambian ninguna tensión del resto")
    diodos, bjts, refs, listas = _clasifica(circuito, modelos)
    c0 = _con_entrada(circuito, fuente, Decimal(0))
    c1 = _con_entrada(circuito, fuente, Decimal(1))
    afines = []   # (estado, [(ref, desc, a, b)], (a_vo, b_vo))
    for ts in itertools.product(*listas):
        est = dict(zip(refs, ts))
        n0 = _numeros(c0, diodos, bjts, est, salida)
        n1 = _numeros(c1, diodos, bjts, est, salida)
        if n0 is None or n1 is None:
            continue
        (h0, vo0), (h1, vo1) = n0, n1
        if vo0 is None or vo1 is None or any(x[2] is None for x in h0 + h1):
            continue
        hs = [(r, d, v1 - v0, v0) for (r, d, v0), (_r, _d, v1) in zip(h0, h1)]
        afines.append((est, hs, (vo1 - vo0, vo0)))
    traza.anade("CLASSIFY", "TRAMOS_BJT",
                f"característica V({salida}) frente a {fuente} en [{desde}, {hasta}]",
                despues=f"{len(afines)} estados con circuito lineal resoluble",
                motivo="cada estado es lineal: holguras y salida afines en la entrada")

    def limite(hs, x) -> Fraction | None:
        """Hasta dónde vale el estado a partir de x (None si no vale en x)."""
        sup = None
        for _r, _d, a, b in hs:
            v = a * x + b
            if v < 0:
                return None
            if a < 0:
                x0 = -b / a
                sup = x0 if sup is None else min(sup, x0)
        return hasta if sup is None else sup

    tramos, ambiguos = [], []
    x = desde
    for _vuelta in range(4 * len(afines) + 4):
        if x >= hasta:
            break
        cand = []
        for est, hs, vo in afines:
            lim = limite(hs, x)
            if lim is not None and lim > x:
                cand.append((min(lim, hasta), est, vo))
        if not cand:
            raise ModeloInconsistente(
                f"ningún estado vale justo a la derecha de {fuente} = {x}", ())
        mejor = max(c[0] for c in cand)
        elegidos = [c for c in cand if c[0] == mejor]
        distintos = {(c[2][0], c[2][1]) for c in elegidos}
        if len(elegidos) > 1:
            ambiguos.append(x)
            if len(distintos) > 1:
                raise ModeloInconsistente(
                    f"a partir de {fuente} = {x} valen {len(elegidos)} estados con salidas "
                    f"distintas (biestabilidad): la característica no es única", ())
        hi, est, (a_vo, b_vo) = elegidos[0]
        tramos.append(TramoBJT(x, hi, tuple(sorted(est.items())), a_vo, b_vo))
        traza.anade("RESULT", "TRAMOS_BJT",
                    f"{fuente} ∈ [{x}, {hi}]: " + ", ".join(f"{r}={e}" for r, e in est.items()),
                    despues=f"V({salida}) = {a_vo}·x + {b_vo}",
                    motivo="el tramo acaba donde la primera condición que decrece llega a 0")
        x = hi
    else:
        raise ModeloInconsistente("el recorrido no termina (demasiados tramos)", ())
    # segundo camino: cada tramo se resuelve de nuevo en su punto medio
    contraste = []
    for t in tramos:
        with localcontext() as ctx:
            ctx.prec = 30
            medio = Decimal(((t.desde + t.hasta) / 2).numerator) / Decimal(((t.desde + t.hasta) / 2).denominator)
        xm = Fraction(medio)
        sol = solve_piecewise_bjt(_con_entrada(circuito, fuente, medio), modelos)
        if tuple(sorted(sol.estados.items())) != tuple(sorted(t.estados)):
            raise ModeloInconsistente(
                f"el punto medio {xm} del tramo da el estado {sol.estados}, no {dict(t.estados)}", ())
        if sol.v(salida) != t.salida(xm):
            raise ModeloInconsistente(
                f"en {xm}: V({salida}) = {sol.v(salida)} resuelto frente a {t.salida(xm)} del tramo", ())
        if completo is not circuito:
            # tercer contraste: el circuito completo, MOS incluidos (OP no lineal, no exacto)
            try:
                sc = solve_piecewise_bjt(_con_entrada(completo, fuente, medio), modelos)
            except ModeloInconsistente as exc:
                if "sin resolver" not in str(exc):
                    raise
                contraste.append((t.desde, t.hasta, f"sin contrastar: {exc}"))
                traza.anade("VERIFY", "TRAMOS_BJT",
                            f"tramo [{t.desde}, {t.hasta}] sin contrastar con los MOS",
                            despues=str(exc), motivo="el OP no lineal no resolvió el punto medio: "
                            "no se da por contrastado")
                continue
            if tuple(sorted(sc.estados.items())) != tuple(sorted(t.estados)):
                raise ModeloInconsistente(
                    f"con los MOS, el punto medio {xm} da el estado {sc.estados}, no {dict(t.estados)}", ())
            if abs(sc.v(salida) - t.salida(xm)) > TOLERANCIA_MOS_APARTADOS:
                raise ModeloInconsistente(
                    f"con los MOS, en {xm}: V({salida}) = {float(sc.v(salida))} frente a "
                    f"{float(t.salida(xm))} del tramo", ())
            contraste.append((t.desde, t.hasta, "coincide"))
    traza.anade("VERIFY", "TRAMOS_BJT", f"{len(tramos)} tramos contrastados en su punto medio",
                motivo="se resuelve el circuito de nuevo con la enumeración de estados")
    return CaracteristicaBJT(fuente.upper(), salida, tuple(tramos), tuple(ambiguos), traza,
                             mos_apartados=apartados if completo is not circuito else (),
                             contraste_mos=tuple(contraste))


__all__ = ["ModeloBJTTramos", "LecturaBJT", "SolucionTramosBJT", "solve_piecewise_bjt",
           "BalancePotencias", "ConsumoEstatico", "consumo_estatico", "FanOut", "fan_out",
           "PruebaEstado", "prueba_estado", "TramoBJT", "CaracteristicaBJT", "caracteristica_bjt", "NivelesLogicos",
           "niveles_logicos", "TablaVerdad", "tabla_verdad", "TOLERANCIA_NIVEL",
           "IntervalosRegiones", "intervalos_regiones", "TOLERANCIA_FRONTERA",
           "ESTADOS_BJT", "ESTADOS_BJT_CON_INVERSA", "estados_bjt", "TOPE_COMBINACIONES", "TOLERANCIA_NO_LINEAL"]
