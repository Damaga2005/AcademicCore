# SPDX-License-Identifier: MIT
"""Diodos y BJT a tramos en el mismo circuito, con estados comprobados (2026-12-08).

Amplía ``tramos`` (que solo admite diodos) al modelo a tramos del BJT que usan los
enunciados de Dispositivos Electrónicos: ``V_BE,on``, ``β`` y ``V_CE,sat`` (sin ``I_s``
ni Ebers-Moll). Cada BJT tiene tres estados:

* ``CORTE``: sin corrientes; exige ``V_BE ≤ V_BE,on`` y ``V_BC ≤ V_BC,on``;
* ``ACTIVA``: ``V_BE = V_BE,on`` e ``I_C = β·I_B``; exige ``I_B ≥ 0`` y ``V_CE ≥ V_CE,sat``;
* ``SATURACION``: ``V_BE = V_BE,sat`` y ``V_CE = V_CE,sat``; exige ``I_B ≥ 0``,
  ``I_C ≥ 0`` e ``I_C ≤ β·I_B``.

Para el PNP las mismas relaciones con ``V_EB``, ``V_EC`` y las corrientes que salen de
base y colector. ``V_BE,sat`` vale ``V_BE,on`` si no se da, y ``V_BC,on`` vale
``V_BE,sat − V_CE,sat`` (la tensión de la unión colector-base en saturación) si no se
da. La activa inversa no se modela: si el circuito la necesita, ningún estado cuadra y
se dice (``ModeloInconsistente``), no se muestra un estado violado.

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
* la característica de transferencia (``caracteristica_bjt``) no admite MOS: ya no es afín
  por tramos y se rechaza.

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

    def __post_init__(self):
        if self.polaridad not in ("NPN", "PNP"):
            raise EntradaInvalida(f"{self.ref}: polaridad {self.polaridad!r}; es NPN o PNP")
        if Fraction(self.beta) <= 0:
            raise EntradaInvalida(f"{self.ref}: β debe ser > 0")
        if Fraction(self.vbe_on) < 0 or Fraction(self.vce_sat) < 0:
            raise EntradaInvalida(f"{self.ref}: V_BE,on y V_CE,sat no son negativas")
        if self.vbe_sat is not None and Fraction(self.vbe_sat) < 0:
            raise EntradaInvalida(f"{self.ref}: V_BE,sat no es negativa")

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


def _equivalente(circuito: Circuit, diodos: dict, bjts: dict, estado: dict):
    """El circuito lineal del estado y las fuentes sustitutas de cada elemento."""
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
            vbe = Fraction(mod.vbe_on) if e == "ACTIVA" else mod.vbe_s
            # la sustituta de la unión de emisor va + en B (NPN) o en E (PNP):
            # su corriente +→− es la de base en el sentido de la polaridad
            copia.add(Component(vb, "V", _qty(vbe, "V"),
                                {"+": b, "-": em} if npn else {"+": em, "-": b}))
            entrada = {"vb": vb}
            if e == "ACTIVA":
                # I_C = β·I_B: fuente controlada por la corriente de la sustituta de
                # base (mismo estampado que bjt_asignatura, espejado en el PNP)
                f = _nuevo_ref(usados, "F")
                copia.add(Component(f, "F", _qv(Fraction(mod.beta), ""),
                                    {"+": em, "-": col} if npn else {"+": col, "-": em},
                                    {"control_ref": vb}))
                entrada["f"] = f
            else:
                vc = _nuevo_ref(usados, "V")
                copia.add(Component(vc, "V", _qty(Fraction(mod.vce_sat), "V"),
                                    {"+": col, "-": em} if npn else {"+": em, "-": col}))
                entrada["vc"] = vc
            sust[r] = entrada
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


def _holguras(circuito, diodos, bjts, estado, equiv, sust, t, i) -> list:
    """Las condiciones del estado como holguras que deben ser ≥ 0:
    ``[(elemento, descripción, valor o None si no se puede mirar), ...]``.
    En un circuito lineal por tramos cada holgura es afín en la excitación."""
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
        if e == "ACTIVA":
            vce = _tension(t, equiv, col, em)
            h.append((r, "V_CE − V_CE,sat", None if vce is None else s * vce - Fraction(mod.vce_sat)))
        else:
            ic = i.get(sust[r]["vc"])
            h.append((r, "I_C", ic))
            h.append((r, "β·I_B − I_C",
                      None if (ic is None or ib is None) else Fraction(mod.beta) * ib - ic))
    return h


def _comprueba(circuito, diodos, bjts, estado, equiv, sust, t, i, tol=Fraction(0)):
    """Condiciones de cada elemento con la solución del equivalente (``tol`` > 0 solo
    con el OP no lineal, que no es exacto)."""
    for r, desc, val in _holguras(circuito, diodos, bjts, estado, equiv, sust, t, i):
        if val is None:
            return False, f"{r} {estado[r]}: {desc} no se puede mirar (no confirmable)"
        if val < -tol:
            return False, f"{r} {estado[r]} con {desc} = {val} < 0"
    return True, ""


def _mos_de(circuito: Circuit) -> list:
    """Los MOS del circuito; cada uno debe traer parámetros de nivel 1 válidos."""
    from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
    out = []
    for c in circuito.components:
        if c.type.upper() != "M":
            continue
        try:
            p = extract_mosfet_params(c)
        except Exception as exc:
            raise EntradaInvalida(f"{c.ref}: MOS sin parámetros de nivel 1 válidos ({exc})")
        if p.model != "L1":
            raise EntradaInvalida(f"{c.ref}: solo MOS de nivel 1 (no {p.model})")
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


def _resuelve_no_lineal(equiv: Circuit):
    """OP no lineal de CI-6 del equivalente: ``(t, i, mos, n_soluciones)`` en Fraction
    (convertidos de Decimal; no exactos)."""
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    r = corre(equiv, Analisis("OP"))
    t = {str(n): Fraction(v) for n, v in r.puntos}
    i = {k.upper(): Fraction(v) for k, v in r.medidas.get("corrientes", {}).items() if ":" not in k}
    mos = {}
    for ref, d in r.medidas.get("dispositivos", {}).items():
        if d.get("tipo") == "M":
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
            ib = i[sust[r]["vb"]]
            ic = Fraction(mod.beta) * ib if e == "ACTIVA" else i[sust[r]["vc"]]
        lect_b[r] = LecturaBJT(e, ib, ic, None if vbe is None else s * vbe,
                               None if vce is None else s * vce)
    for r in diodos:
        lect_d[r] = i[sust[r]["v"]] if r in sust else Fraction(0)
    return lect_b, lect_d


def _kcl(circuito_equiv: Circuit, sol) -> None:
    """Segundo camino del estado confirmado: el informe de CI-1 viene sellado; aquí
    solo se exige que el sello no sea un fallo (``resolver_dc`` ya cruza NODAL↔MNA)."""
    if not sol.sello.ok:
        raise ModeloInconsistente(f"el equivalente no pasa su verificación: {sol.sello}", ())


def solve_piecewise_bjt(circuito: Circuit, modelos: dict, traza: Traza | None = None
                        ) -> SolucionTramosBJT:
    """Resuelve un circuito con diodos (``ModeloDiodo``) y BJT (``ModeloBJTTramos``) a
    tramos: enumera todos los estados, comprueba cada uno y devuelve el consistente."""
    traza = Traza() if traza is None else traza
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
                  if c.type.upper() in ("D", "Q", "J") and c.ref.upper() not in modelos]
    if sin_modelo:
        raise EntradaInvalida(
            "elementos no lineales sin modelo a tramos: " + ", ".join(sin_modelo)
            + " (el JFET no se admite aquí)")
    mos_refs = _mos_de(circuito)
    if not bjts and not diodos and not mos_refs:
        raise EntradaInvalida("sin diodos, BJT ni MOS no hay nada no lineal que resolver")
    tol = TOLERANCIA_NO_LINEAL if mos_refs else Fraction(0)
    refs = sorted(diodos) + sorted(bjts)
    listas = [_estados_de(diodos[r]) if r in diodos else ESTADOS_BJT for r in refs]
    combos = 1
    for lst in listas:
        combos *= len(lst)
    if combos > TOPE_COMBINACIONES:
        raise EntradaInvalida(f"{combos} combinaciones de estados: el tope de la enumeración "
                              f"exhaustiva es {TOPE_COMBINACIONES}")
    traza.anade("CLASSIFY", "TRAMOS_BJT",
                f"{len(diodos)} diodos y {len(bjts)} BJT a tramos, {combos} combinaciones"
                + (f"; {len(mos_refs)} MOS de nivel 1 por el OP no lineal" if mos_refs else ""),
                motivo="se prueban todas: así el número de estados consistentes es exacto"
                + ("; con MOS cada estado se resuelve con Newton (no exacto, tolerancia 1e-15)"
                   if mos_refs else ""))
    consistentes, refutados, sin_resolver = [], [], []
    for ts in itertools.product(*listas):
        est = dict(zip(refs, ts))
        equiv, sust = _equivalente(circuito, diodos, bjts, est)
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
            ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i, tol)
            texto = ", ".join(f"{r}={e}" for r, e in est.items())
            traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                        despues="CONFIRMADA" if ok else f"REFUTADA: {motivo}",
                        motivo="condiciones con los números del OP no lineal",
                        hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA") for r, e in est.items()))
            if ok:
                consistentes.append((est, equiv, sust, t, i, mos, nsol))
            else:
                refutados.append((dict(est), motivo))
            continue
        try:
            inf = resolver_dc(equiv)
            _kcl(equiv, inf)
            t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
            i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
            ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i)
        except ModeloInconsistente as exc:
            ok, motivo = False, str(exc)
        except Exception as exc:
            # el equivalente no tiene solución única (nodos que flotan con todo
            # apagado, lazos de fuentes): solo los apagados se pueden mirar por puerto
            if all(est[r] in ("OFF", "CORTE") for r in refs):
                ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, {}, {})
            else:
                ok, motivo = False, f"el equivalente no resuelve ({exc})"
        texto = ", ".join(f"{r}={e}" for r, e in est.items())
        traza.anade("CHECK_ASSUMPTION", "TRAMOS_BJT", "estado " + texto,
                    despues="CONFIRMADA" if ok else f"REFUTADA: {motivo}",
                    motivo="cada estado se comprueba con los números de su circuito lineal",
                    hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA") for r, e in est.items()))
        if ok:
            consistentes.append((est, equiv, sust, t, i, {}, 1))
        else:
            refutados.append((dict(est), motivo))
    if not consistentes:
        extra = f"; {len(sin_resolver)} estado(s) sin resolver por el OP no lineal" if sin_resolver else ""
        raise ModeloInconsistente(
            "ningún estado a tramos cuadra (¿activa inversa, o un modelo que no es el del "
            "enunciado?)" + extra, tuple(refutados) + tuple(sin_resolver))
    (est, equiv, sust, t, i, mos, nsol), resto = consistentes[0], consistentes[1:]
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
                             sin_resolver=tuple(sin_resolver), no_lineal=bool(mos_refs))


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
    listas = [_estados_de(modelos[grupos[r][0]]) if grupos[r][0] in diodos else ESTADOS_BJT
              for r in claves]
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
    listas = [_estados_de(diodos[r]) if r in diodos else ESTADOS_BJT for r in refs]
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
    if any(c.type.upper() == "M" for c in circuito.components):
        raise EntradaInvalida("con MOS la característica no es afín por tramos: "
                              "caracteristica_bjt no la calcula (usa solve_piecewise_bjt punto a punto)")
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
    traza.anade("VERIFY", "TRAMOS_BJT", f"{len(tramos)} tramos contrastados en su punto medio",
                motivo="se resuelve el circuito de nuevo con la enumeración de estados")
    return CaracteristicaBJT(fuente.upper(), salida, tuple(tramos), tuple(ambiguos), traza)


__all__ = ["ModeloBJTTramos", "LecturaBJT", "SolucionTramosBJT", "solve_piecewise_bjt",
           "BalancePotencias", "ConsumoEstatico", "consumo_estatico", "FanOut", "fan_out",
           "TramoBJT", "CaracteristicaBJT", "caracteristica_bjt", "NivelesLogicos",
           "niveles_logicos",
           "ESTADOS_BJT", "TOPE_COMBINACIONES", "TOLERANCIA_NO_LINEAL"]
